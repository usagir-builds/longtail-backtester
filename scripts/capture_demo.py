#!/usr/bin/env python3
"""Capture CLI output and report interactions using Playwright and FFmpeg."""
import html
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
POOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"


def run_cli(directory, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "run_backtest.py"), *args],
        cwd=directory, capture_output=True, text=True, check=True,
    )


def run_mint_check(directory, attempts=8):
    """Run the live mint check until it returns real labelled results.

    PublicNode occasionally drops a cold call, which degrades every mint to
    "unknown". That footage is not acceptable for the demo, so retry until
    the output carries both a present and a revoked authority plus a slot.
    """
    last = None
    for attempt in range(attempts):
        result = subprocess.run(
            [sys.executable, str(ROOT / "run_backtest.py"),
             "--pool", "RAY", "--live", "--mint-check", "--out", "mint.html"],
            cwd=directory, capture_output=True, text=True,
        )
        last = result
        output = result.stdout + result.stderr
        if (result.returncode == 0 and "authority present" in output
                and "authority revoked" in output and "slot" in output
                and " unknown" not in output):
            return result
        print(f"mint-check attempt {attempt + 1} degraded; retrying", flush=True)
        sleep(5)
    raise RuntimeError("mint check never returned labelled results: "
                       + (last.stdout + last.stderr if last else ""))


def show_terminal(page, output, *args):
    command = " ".join(("python3", "run_backtest.py", *args))
    page.set_content(f"""<!doctype html><title>LongTail Backtester CLI</title>
<style>
body {{background: #0e1718; color: #eff5f1; padding: 24px}}
pre {{font: 15px/1.55 monospace; white-space: pre-wrap; overflow-wrap: anywhere}}
</style>
<pre>{html.escape('$ ' + command + chr(10) + output)}</pre>""")


def pool_section(page):
    return page.locator(f'[id="{POOL}"]')


def screenshots(browser, report, mint_report, mint_output, directory):
    page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
    show_terminal(page, mint_output,
                  "--pool", "RAY", "--live", "--mint-check", "--out", "mint.html")
    page.screenshot(path=directory / "cli-run.png")
    page.goto(mint_report)
    page.screenshot(path=directory / "report-summary.png")
    page.goto(report)
    section = pool_section(page)
    section.locator("details summary").click()
    section.screenshot(path=directory / "report-charts.png")
    page.close()


def timestamp(seconds):
    minutes, milliseconds = divmod(round(seconds * 1000), 60_000)
    return f"00:{minutes:02d}:{milliseconds // 1000:02d},{milliseconds % 1000:03d}"


def record(browser, report, mint_report, offline, live, mint, directory):
    viewport = {"width": 1280, "height": 720}
    context = browser.new_context(
        viewport=viewport, record_video_dir=directory, record_video_size=viewport,
    )
    page = context.new_page()
    video = page.video
    start = monotonic()
    captions = []

    def hold(message, milliseconds):
        begin = monotonic() - start
        page.wait_for_timeout(milliseconds)
        end = monotonic() - start
        captions.append(f"{len(captions) + 1}\n{timestamp(begin)} --> {timestamp(end)}\n{message}\n")

    try:
        show_terminal(page, offline)
        hold("Run the offline snapshot to compare eight Solana pools.", 5000)
        show_terminal(page, live.stderr + live.stdout,
                      "--pool", "SOL/USDC", "--live", "--out", "live.html")
        if "using snapshot" in live.stderr + live.stdout:
            hold("The live request failed. The CLI labels the snapshot fallback.", 5000)
        else:
            hold("Request current SOL/USDC candles and check the reported data source.", 5000)
        show_terminal(page, mint.stderr + mint.stdout,
                      "--pool", "RAY", "--live", "--mint-check", "--out", "mint.html")
        hold("Add --mint-check: one batched Solana RPC call labels each mint by pool and side.", 8000)
        page.goto(mint_report)
        heading = page.get_by_text("Mint authority check (Solana mainnet RPC)", exact=True)
        heading.evaluate("element => element.scrollIntoView({block: 'start'})")
        page.wait_for_timeout(400)
        hold("The report shows the same check: RAY revoked, USDC authorities present, with slot and supply.", 7000)
        page.goto(report)
        hold("Compare net returns and drawdowns in the generated report.", 5000)
        page.get_by_text("Compare a scenario on the bundled snapshot", exact=True).click()
        form = page.locator("#scenario-form")
        for field, value in (("fast", "5"), ("slow", "20"), ("slippage", "100"), ("capital", "2500")):
            form.locator(f'[name="{field}"]').fill(value)
        form.get_by_role("button", name="Run scenario").click()
        page.locator("#scenario-results").scroll_into_view_if_needed()
        hold("Try faster moving averages, 100 bps of slippage, and $2,500 in capital.", 6500)
        page.get_by_role("link", name="SOL/USDC", exact=True).click()
        section = pool_section(page)
        section.locator("h2").scroll_into_view_if_needed()
        hold("Compare the equity curves and the higher-slippage result.", 5000)
        audit = section.locator("details summary")
        audit.click()
        audit.scroll_into_view_if_needed()
        hold("Open the fill audit to see each strategy trade and its cost.", 5500)
    finally:
        context.close()

    (directory / "captions.srt").write_text("\n".join(captions), encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", Path(video.path()).name,
        "-vf", "subtitles=captions.srt:force_style='FontSize=16,MarginV=15,BorderStyle=3,Outline=4'",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "demo.mp4",
    ], cwd=directory, check=True, timeout=120)


def main():
    # The sandboxed Chromium used for capture cannot read the system temp
    # directory, so stage the run inside the checkout and clean up after.
    with TemporaryDirectory(prefix=".capture-", dir=ROOT) as temporary:
        directory = Path(temporary)
        offline = run_cli(directory)
        live = run_cli(directory, "--pool", "SOL/USDC", "--live", "--out", "live.html")
        mint = run_mint_check(directory)
        report = (directory / "report.html").as_uri()
        mint_report = (directory / "mint.html").as_uri()
        with sync_playwright() as playwright, playwright.chromium.launch(
            executable_path=os.environ.get("LONGTAIL_CHROMIUM"),
        ) as browser:
            screenshots(browser, report, mint_report, mint.stdout, directory)
            record(browser, report, mint_report, offline.stdout, live, mint, directory)

        target = ROOT / "docs" / "screenshots"
        target.mkdir(exist_ok=True)
        for name in ("cli-run.png", "report-summary.png", "report-charts.png"):
            (target / name).write_bytes((directory / name).read_bytes())
        (ROOT / "docs" / "demo.mp4").write_bytes((directory / "demo.mp4").read_bytes())


if __name__ == "__main__":
    main()

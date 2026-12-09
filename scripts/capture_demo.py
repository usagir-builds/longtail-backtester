#!/usr/bin/env python3
"""Capture CLI output and report interactions using Playwright and FFmpeg."""
import html
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
POOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"


def run_cli(directory, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "run_backtest.py"), *args],
        cwd=directory, capture_output=True, text=True, check=True,
    )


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


def screenshots(browser, report, output, directory):
    page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
    show_terminal(page, output)
    page.screenshot(path=directory / "cli-run.png")
    page.goto(report)
    page.screenshot(path=directory / "report-summary.png")
    section = pool_section(page)
    section.locator("details summary").click()
    section.screenshot(path=directory / "report-charts.png")
    page.close()


def timestamp(seconds):
    minutes, milliseconds = divmod(round(seconds * 1000), 60_000)
    return f"00:{minutes:02d}:{milliseconds // 1000:02d},{milliseconds % 1000:03d}"


def record(browser, report, offline, live, directory):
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
    with TemporaryDirectory(prefix="longtail-capture-") as temporary:
        directory = Path(temporary)
        offline = run_cli(directory)
        live = run_cli(directory, "--pool", "SOL/USDC", "--live", "--out", "live.html")
        report = (directory / "report.html").as_uri()
        with sync_playwright() as playwright, playwright.chromium.launch(
            executable_path=os.environ.get("LONGTAIL_CHROMIUM"),
        ) as browser:
            screenshots(browser, report, offline.stdout, directory)
            record(browser, report, offline.stdout, live, directory)

        target = ROOT / "docs" / "screenshots"
        target.mkdir(exist_ok=True)
        for name in ("cli-run.png", "report-summary.png", "report-charts.png"):
            (target / name).write_bytes((directory / name).read_bytes())
        (ROOT / "docs" / "demo.mp4").write_bytes((directory / "demo.mp4").read_bytes())


if __name__ == "__main__":
    main()

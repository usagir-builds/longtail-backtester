# Demo video and screenshots

The checked-in media shows the default snapshot run, a live SOL/USDC run, a
real `--live --mint-check` run, and interactions with the generated reports.
The terminal views use output from actual CLI runs. The report views show the
pool comparison, the mint authority check, scenario controls, the equity
curve, the fill audit, and attribution.

The walkthrough (54 seconds, no audio, burned-in English captions with a dark
background box) runs in this order:

1. Offline snapshot run comparing the eight bundled Solana pools.
2. Live SOL/USDC run (`--pool SOL/USDC --live`) with its data-source label.
3. Live mint check (`--pool RAY --live --mint-check`): one batched Solana
   mainnet RPC call labels each mint by pool and side. In the checked-in
   capture the RAY base mint shows both authorities revoked, while the USDC
   quote mint shows both authorities present, with decimals, raw supply, the
   observed slot, and the UTC check time.
4. The generated HTML report's "Mint authority check (Solana mainnet RPC)"
   section showing the same labelled results.
5. The snapshot report's pool comparison, an interactive scenario
   (SMA 5/20, 100 bps slippage, $2,500 capital), the SOL/USDC equity curves,
   and the strategy fill audit.

The screenshots match the video: `cli-run.png` is the live mint-check
terminal output, `report-summary.png` is that run's report (pool comparison
plus the mint authority check section), and `report-charts.png` is the
SOL/USDC section of the snapshot report with its fill audit expanded.

## Capture a new walkthrough

Install Playwright and its Chromium browser, and have FFmpeg with subtitle
filter support on your PATH.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 scripts/capture_demo.py
```

Set `LONGTAIL_CHROMIUM` to use a compatible Chromium executable already on
your system. The script runs the default backtest, requests live SOL/USDC
candles, and runs the live mint check against the RAY pool. The mint check
retries until PublicNode returns real labelled results (both a present and a
revoked authority plus a slot); footage where every mint degrades to
"unknown" is rejected. The script shows each CLI run's data-source label,
including the snapshot fallback if a live request fails. It uses headless
Chromium to capture the terminal output and report interactions, then uses
FFmpeg to add English captions with a background box. The recording has no
audio. Capture staging happens in a temporary directory inside the checkout
because a sandboxed Chromium may not be able to read the system temp
directory; the directory is removed when the script finishes.

The script writes `docs/demo.mp4` and the three README screenshots in
`docs/screenshots/`. Play through the video to check the captions, text and
browser interactions. Confirm the duration with FFprobe.

```sh
ffprobe -v error -show_entries format=duration -of csv=p=0 docs/demo.mp4
```

# Demo video and screenshots

The checked-in media shows the default snapshot run, a custom SOL/USDC
scenario, and interactions with the generated report. The terminal views use
output from actual CLI runs. The report views show the pool comparison,
scenario controls, equity curve, fill audit, and attribution.

## Capture a new walkthrough

Install Playwright and its Chromium browser, and have FFmpeg with subtitle
filter support on your PATH.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 scripts/capture_demo.py
```

Set `LONGTAIL_CHROMIUM` to use a compatible Chromium executable already on your
system. The script runs the default backtest and requests live SOL/USDC candles.
It shows the CLI's data-source label, including the snapshot fallback if the
request fails. It uses headless Chromium to capture the terminal output and
report interactions, then uses FFmpeg to add English captions with a background
box. The recording has no audio.

The script writes `docs/demo.mp4` and the three README screenshots in
`docs/screenshots/`. Play through the video to check the captions, text and
browser interactions. Confirm the duration with FFprobe.

```sh
ffprobe -v error -show_entries format=duration -of csv=p=0 docs/demo.mp4
```

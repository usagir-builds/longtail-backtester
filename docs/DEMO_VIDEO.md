# Demo video (target: under 3 minutes)

A captioned walkthrough cut is in `docs/demo.mp4` (no narration).
If re-recording with voice, use this script (about 2:30 at normal pace):

1. (0:00) "This is LongTail Backtester. It backtests trading strategies on
   real Solana DEX pools, using CoinGecko API data — and it refuses to hide
   the two things that kill real trading: costs, and risk."
2. (0:20) Terminal: `python3 run_backtest.py`. "One command, no installs,
   no API key. It runs on a bundled snapshot of real CoinGecko onchain
   history for eight Solana pools."
3. (0:45) The results table. "Every number ships with its assumptions:
   25 bps fee plus 50 bps slippage on every position change. The strategy
   beats buy-and-hold on SOL/USDC and RAY, loses on BONK and JTO — and the
   drawdown columns show what each result cost in risk."
4. (1:20) Equity curves. "Green is the strategy, dashed is buy-and-hold.
   Signals come from yesterday's close — no lookahead."
5. (1:50) Long-tail pools. "CLAUDIA and CATE are thin, young pools that
   later went quiet. They are in the dataset on purpose: no survivorship
   filter. CoinGecko keeps the dead pools, so the backtest has to face
   them."
6. (2:15) `--live` flag + README. "With an Analyst key it pulls fresh data
   from the CoinGecko Pro API; without one it uses the public GeckoTerminal
   API. Setup is three lines in the README."
7. (2:30) Close: "LongTail Backtester. Data by CoinGecko API."

Storyboard for docs/demo.mp4 (as cut):
title card → CLI run → report summary → equity charts → closing card.

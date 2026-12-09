# LongTail Backtester

**A Solana DEX strategy backtester built on the CoinGecko API** — built for
the *Long Tail: Trading & Financial Markets with CoinGecko Data* track of the
Long Tail hackathon (Superteam Earn × CoinGecko API), December 2026.

Most backtesters quietly assume away the two things that kill real Solana
trading: **costs** and **dead pools**. This one does the opposite:

- **Fees and slippage are printed next to every result** (default: 25 bps
  swap fee + 50 bps slippage on every position change, both configurable).
- **No survivorship filter.** The bundled dataset is real CoinGecko onchain
  history for 8 Solana pools — SOL/USDC next to thin, young long-tail pools
  (CLAUDIA, CATE) that later went quiet. History is whatever the pool
  actually has.
- **Risk is a first-class output**: max drawdown, volatility, Sharpe and
  time-in-market are reported for the strategy *and* for buy & hold, so a
  "winning" strategy that took terrifying drawdowns is visible at a glance.
- **No lookahead.** Signals use yesterday's close and execute at today's.

It runs with **zero setup**: the repo bundles a real-data snapshot, and the
code is pure Python 3 standard library — no `pip install`, no API key needed
to try it.

![CLI run](docs/screenshots/cli-run.png)
![Report summary](docs/screenshots/report-summary.png)
![Equity curves](docs/screenshots/report-charts.png)

## Quick start

```bash
git clone https://github.com/usagir-builds/longtail-backtester
cd longtail-backtester
python3 run_backtest.py            # uses the bundled snapshot, writes report.html
open report.html                   # or: python3 -m http.server
```

A pre-generated report is also in [`docs/index.html`](docs/index.html)
(enable GitHub Pages on the `docs/` folder to serve it as the live demo).

## Usage

```
python3 run_backtest.py [--pool SOL/USDC] [--fast 10] [--slow 30]
                        [--fee-bps 25] [--slippage-bps 50]
                        [--capital 10000] [--live] [--out report.html]
```

- Strategy: SMA(fast)/SMA(slow) crossover, long-or-flat, on daily closes.
- `--live` fetches fresh OHLCV instead of the snapshot: the CoinGecko Pro
  API when `COINGECKO_API_KEY` is set (see `.env.example`), otherwise the
  public GeckoTerminal API. If a live fetch fails, that pool falls back to
  the snapshot and says so.
- The free public API returns ~6 months of daily candles; an Analyst key
  unlocks deeper history, which matters for slower strategies.

## How CoinGecko API is used

CoinGecko data is the product's only market-data source:

- **Pool OHLCV** (daily open/high/low/close/volume, USD) per Solana pool —
  GeckoTerminal API `GET /networks/solana/pools/{address}/ohlcv/day`, and
  the same resource on the CoinGecko Pro API
  (`pro-api.coingecko.com/api/v3/onchain/...`) when a key is configured.
- **Pool metadata** (pair name, reserve in USD, creation time) from
  `GET /networks/solana/pools/{address}` and token pool discovery via
  `GET /networks/solana/tokens/{address}/pools`.
- The bundled snapshot in `data/snapshot/` was captured from these
  endpoints on 2026-12-09 (see `data/snapshot/manifest.json` for the exact
  provenance of every pool).

All signals, scores and metrics in the output are computed by this tool from
that price data — they are not CoinGecko fields, and the report says so.

## How Solana is used

Every data point describes **Solana onchain markets**: all pools live on
`network = solana` (Raydium/Orca-style AMM pools), are addressed by their
Solana pool addresses, and the backtest simulates swapping in and out of
those exact pools with Solana-DEX-realistic fee/slippage assumptions. No
wallet or transaction signing is needed for a backtesting workflow; mainnet
historical data is the subject.

## Data attribution

Data by CoinGecko API. See CoinGecko's
[attribution guide](https://brand.coingecko.com/resources/attribution-guide).

## Built during the hackathon

This project was designed and built from scratch during the Long Tail build
window (1–15 Dec 2026). Nothing in it predates 9 Dec 2026.

## Files

- `run_backtest.py` — CLI entry point
- `src/data_source.py` — snapshot loading + live CoinGecko fetching
- `src/strategy.py` — SMA crossover with the cost model
- `src/metrics.py` — returns, drawdown, volatility, Sharpe
- `src/report.py` — static HTML report with inline SVG equity curves
- `data/snapshot/` — real pool OHLCV snapshot + manifest
- `docs/` — screenshots, demo page, demo video script

## License

MIT. Not financial advice; backtests describe the past, with costs, and
that is all they do.

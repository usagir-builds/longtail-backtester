# LongTail Backtester

Compare a long-or-flat moving-average strategy with buy and hold on eight Solana DEX pools. Built for traders who want to see how drawdowns and execution costs change a strategy before sizing a position.

## Quick start

Use Python 3.10 or newer. From the checkout root, run:

```sh
python3 run_backtest.py
```

Open the generated `report.html` directly in a browser. The default run needs no packages, network, wallet, or API key. Open [the prebuilt report](https://usagir-builds.github.io/longtail-backtester/) to try a scenario on the bundled snapshot. Expand **Compare a scenario on the bundled snapshot** to adjust the SMA windows, fee, slippage and capital.

<!-- demo captures start -->
![CLI run](docs/screenshots/cli-run.png)

![Pool comparison](docs/screenshots/report-summary.png)

![SOL/USDC equity curve and fill audit](docs/screenshots/report-charts.png)

Demo video: [watch on Loom](https://www.loom.com/share/3b8fb97ca5c047d8988df427c3f8cc16) (54 seconds, captioned); the file is also in this repo at [docs/demo.mp4](docs/demo.mp4).
<!-- demo captures end -->

## Explore a scenario

```sh
python3 run_backtest.py --pool SOL/USDC --fast 5 --slow 20 --capital 2500 --fee-bps 25 --slippage-bps 100 --out scenario.html
python3 run_backtest.py --pool SOL/USDC --live
python3 run_backtest.py --help
```

The daily strategy defaults to SMA(10)/SMA(30) and $10,000 per pool. A signal from completed closes can fill at the next observed open, with a 25 bps fee and 50 bps slippage per fill by default. Both paths share the warm-up period and cost rate. Buy and hold enters once. Open positions are marked at the last close with no hypothetical exit charge.

Each pool shows both paths’ return, closing-mark drawdown, volatility, and Sharpe alongside the assumptions. Pool details include a higher-slippage scenario, coverage, exposure, and a strategy fill ledger with costs and trade size relative to that day’s volume. That volume ratio is retrospective. The simulator does not model market depth, quote-token conversion, network fees, or intraday drawdowns. Missing dates suppress annualized metrics and zero-volume candles cannot fill orders.

To research a pool outside the bundled set, pass its pool address directly. An exclusive UTC date lets you request an earlier window where your plan supports historical access:

```sh
python3 run_backtest.py --live --address Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE --before 2026-12-01
```

## How CoinGecko API is used

The app computes every signal and result from daily Solana pool OHLCV in USD. The default run uses the GeckoTerminal responses preserved in [the snapshot](data/snapshot/manifest.json). The snapshot also includes metadata and uses the recorded capture time to exclude the unfinished UTC day. It contains six longer histories and two younger pools, CLAUDIA and CATE. Pool selection is illustrative and the dataset does not establish inactivity, closure, or market-wide survivorship coverage.

Live mode requests `/networks/solana/pools/{address}/ohlcv/day` on GeckoTerminal, or `/onchain/networks/solana/pools/{address}/ohlcv/day` on CoinGecko Pro. Each OHLCV request asks for up to 180 daily candles. A custom address also requests the pool resource for the pair name and current USD reserve. The reserve is current even when using a historical date cursor. With an Analyst key, copy [the environment example](.env.example), fill it in privately, and run the CLI. `run_backtest.py` automatically loads `.env` from the repository root. Existing environment variables take precedence.

```sh
cp .env.example .env
# Set COINGECKO_API_KEY in .env using your editor.
python3 run_backtest.py --pool SOL/USDC --live
```

A failed standard live request uses the snapshot and identifies that fallback in the CLI and report. Custom addresses and dated requests fail explicitly if the selected history is unavailable. A metadata error is reported separately and still allows a custom backtest when candles are available.

Data by [CoinGecko API](https://www.coingecko.com/en/api/). [Attribution guide](https://brand.coingecko.com/resources/attribution-guide).

## How Solana is used

The source markets are Solana mainnet DEX pools. Each report links the specific Solana pool address to GeckoTerminal and compares two simulated ways to hold exposure to that pool’s base token. Runs are paper simulations.

Run `python3 run_backtest.py --pool SOL/USDC --live --mint-check` to inspect the current mint and freeze authorities for both tokens. The CLI resolves the mints from the pool resource and sends one batched `getMultipleAccounts` request to PublicNode on Solana mainnet. Both the CLI and the HTML report label each mint by pool and side, show decimals and raw supply, and flag risk-relevant Token-2022 extensions. Each result shows whether either authority is still present, its address when present, the observed slot, and the UTC check time. Failed mint reads appear as “unknown”. This check describes current authority even for a historical backtest.

## Built during the hackathon

The repository’s initial project commit is dated 9 December 2026, inside the 1–15 December Long Tail build window. This project is intended for the Trading & Financial Markets track.

## Verification and submission

Run `python3 -m unittest discover -s tests` for accounting and data-path checks. See [the submission summary](docs/SUBMISSION.md) for the project overview and demo links.

MIT license.

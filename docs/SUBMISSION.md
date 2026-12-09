# Superteam Earn submission — prepared copy

Track: **Long Tail: Trading & Financial Markets with CoinGecko Data**
Listing: https://superteam.fun/earn/listing/long-tail-trading-and-financial-markets-with-coingecko-data/
Deadline: 2026-12-15 23:59 UTC (= 2026-12-16 07:59 Asia/Shanghai)

## Fields

- **Project name:** LongTail Backtester
- **GitHub repo (public):** https://github.com/usagir-builds/longtail-backtester
- **Live demo:** https://usagir-builds.github.io/longtail-backtester/
  (GitHub Pages serving `docs/index.html`, a pre-generated report;
  the tool itself runs locally from the README)
- **Demo video:** `docs/demo.mp4` in the repo (37 s, captioned) — upload to
  YouTube or Loom with a public/unlisted link and paste the URL into the form.
- **Team members on X:** *(form field reported by third-party coverage of
  this hackathon — fill with the entrant's X handle, or check whether the
  field is optional in the live form.)*

## What does your project do? (short description)

LongTail Backtester backtests trading strategies on real Solana DEX pool
history from the CoinGecko API. Unlike typical backtesters, it prints its
fee and slippage assumptions next to every result and applies no
survivorship filter: thin, young, since-died long-tail pools are in the
dataset alongside SOL/USDC. Every run reports strategy vs buy-and-hold
returns, max drawdown, Sharpe and time-in-market, so the risk behind a
number is always visible. It runs with one command, zero dependencies, and
no API key (bundled real-data snapshot); with an Analyst key it fetches
fresh data from the CoinGecko Pro API.

## How is the CoinGecko API used?

CoinGecko is the project's only market-data source. Pool OHLCV (daily
open/high/low/close/volume in USD) and pool metadata (pair, reserves,
creation time) come from the CoinGecko onchain API — the GeckoTerminal API
surface and the same resources on the CoinGecko Pro API
(/onchain/networks/solana/pools/{address}/ohlcv/day) when an Analyst key is
configured. Token pool discovery uses /networks/solana/tokens/{address}/pools.
The bundled snapshot in data/snapshot/ was captured from these endpoints on
2026-12-09 with full provenance in its manifest. All signals and metrics
are computed locally from that price data; they are not CoinGecko fields.
Data is attributed ("Data by CoinGecko API") wherever it is shown.

## How is Solana used?

Every market studied is a Solana onchain market: all pools are on
network=solana, addressed by their Solana pool addresses, and the backtest
simulates entering and exiting those exact AMM pools with Solana-DEX
fee/slippage assumptions (25 bps fee + 50 bps slippage by default). The
dataset deliberately mixes the flagship SOL/USDC pool with long-tail
Solana pools (JUP, BONK, WIF, JTO, RAY, CLAUDIA, CATE pairs). No wallet
signing is required for a historical backtesting workflow; Solana mainnet
market history is the subject of the tool.

## CoinGecko Analyst access form (separate from project submission)

Form: https://tally.so/r/4arjxO — deadline 2026-12-12 23:59 UTC.
Reported fields: email, Superteam Earn profile, country of residence.
Use the work email usagir@muse.ai. The key arrives by email; store it
outside the repo (see task notes) and never commit it.

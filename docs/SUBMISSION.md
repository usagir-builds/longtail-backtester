# Superteam Earn submission

**LongTail Backtester** · Long Tail Trading & Financial Markets with CoinGecko Data

LongTail Backtester helps Solana DEX traders see how trading costs and drawdowns affect a moving-average strategy. One command runs all eight pools offline. The report compares strategy and buy-and-hold results over the same window and shows fill costs, adverse slippage, coverage and risk. The browser demo can recalculate a scenario from the bundled daily USD OHLCV. The data comes from CoinGecko’s onchain API via GeckoTerminal or CoinGecko Pro, keyed by Solana mainnet pool address.

Repository: [usagir-builds/longtail-backtester](https://github.com/usagir-builds/longtail-backtester)

Live demo: [LongTail Backtester](https://usagir-builds.github.io/longtail-backtester/)

With `--live --mint-check`, the CLI verifies current mint and freeze authorities on Solana mainnet via RPC and includes the labelled results, raw supply, decimals, and extension risk markers in the HTML report.

## Try it

- Run the default backtest or request current candles using the [README instructions](../README.md).
- Open the [interactive report](https://usagir-builds.github.io/longtail-backtester/) to compare the eight pools and try a different SMA, cost, or capital assumption.
- Watch the [captioned walkthrough](https://www.loom.com/share/3b8fb97ca5c047d8988df427c3f8cc16) for the command-line workflow, scenario controls, and fill audit. (The same file is hosted in this repo as [demo.mp4](demo.mp4).)

#!/usr/bin/env python3
"""LongTail Backtester — Solana DEX strategy backtester (CoinGecko API).

Runs out of the box on a bundled real-data snapshot:

    python3 run_backtest.py

Options:
    --pool SOL/USDC     only run one pool (label from the snapshot)
    --fast 10 --slow 30 SMA windows
    --fee-bps 25 --slippage-bps 50   cost assumptions, printed in results
    --capital 10000     starting capital per pool (USD)
    --live              fetch fresh OHLCV instead of the snapshot
                        (CoinGecko Pro API if COINGECKO_API_KEY is set,
                        otherwise the public GeckoTerminal API)
    --out report.html   where to write the HTML report

No third-party dependencies: Python 3.10+ standard library only.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src import data_source, metrics, report, strategy

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser(description="Solana DEX SMA backtester")
    ap.add_argument("--pool", default=None)
    ap.add_argument("--fast", type=int, default=10)
    ap.add_argument("--slow", type=int, default=30)
    ap.add_argument("--fee-bps", type=float, default=25.0)
    ap.add_argument("--slippage-bps", type=float, default=50.0)
    ap.add_argument("--capital", type=float, default=10_000.0)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "report.html"))
    args = ap.parse_args()

    snap_dir = os.path.join(HERE, "data", "snapshot")
    pools, manifest = data_source.load_snapshot(snap_dir)

    if args.live:
        use_cg = bool(os.environ.get("COINGECKO_API_KEY"))
        for p in pools:
            try:
                p["candles"] = (
                    data_source.fetch_live_cg(p["address"])
                    if use_cg else data_source.fetch_live_gt(p["address"])
                )
            except Exception as e:  # keep snapshot data for that pool
                print(f"  live fetch failed for {p['label']}: {e} "
                      f"(using snapshot)")
        manifest = dict(manifest or {})
        manifest["fetched_at_utc"] = "live fetch (partial snapshot fallback)"

    if args.pool:
        pools = [p for p in pools if p["label"] == args.pool]
        if not pools:
            print(f"No pool labelled {args.pool!r} in the snapshot.")
            return 1

    params = {"fast": args.fast, "slow": args.slow, "fee_bps": args.fee_bps,
              "slippage_bps": args.slippage_bps, "capital": args.capital}
    print(f"SMA({args.fast})/SMA({args.slow}) · costs "
          f"{args.fee_bps + args.slippage_bps:.0f} bps per position change "
          f"(fee {args.fee_bps:.0f} + slippage {args.slippage_bps:.0f})")
    print(f"{'Pool':<12} {'Days':>5} {'Strategy':>10} {'Buy&Hold':>10} "
          f"{'MaxDD':>8} {'Sharpe':>7} {'Trades':>7}")

    results = []
    for p in pools:
        if len(p["candles"]) <= args.slow + 2:
            print(f"{p['label']:<12} skipped — only {len(p['candles'])} "
                  f"daily candles (need > {args.slow + 2})")
            continue
        bt = strategy.run_backtest(
            p["candles"], fast=args.fast, slow=args.slow,
            fee_bps=args.fee_bps, slippage_bps=args.slippage_bps,
            capital=args.capital)
        sm = metrics.summarize(bt["equity"], trades=bt["trades"],
                               days_in_market=bt["days_in_market"],
                               days=bt["days"])
        bm = metrics.summarize(bt["benchmark"])
        print(f"{p['label']:<12} {bt['days']:>5} "
              f"{sm['total_return'] * 100:>9.1f}% "
              f"{bm['total_return'] * 100:>9.1f}% "
              f"{sm['max_drawdown'] * 100:>7.1f}% "
              f"{sm['sharpe']:>7.2f} {sm.get('trades', 0):>7}")
        results.append({
            "label": p["label"], "name": p["name"], "address": p["address"],
            "reserve_usd": p["reserve_usd"], "days": bt["days"],
            "start": report.date_of(p["candles"][0]["ts"]),
            "end": report.date_of(p["candles"][-1]["ts"]),
            "equity": bt["equity"], "benchmark": bt["benchmark"],
            "strategy_metrics": sm, "benchmark_metrics": bm,
        })

    if results:
        report.render(results, params, manifest, args.out)
        print(f"\nHTML report written to {args.out}")
        print("Data by CoinGecko API (GeckoTerminal / CoinGecko onchain API), "
              "network: solana.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

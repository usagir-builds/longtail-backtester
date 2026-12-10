import argparse
import os
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import URLError
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src import data_source, metrics, mint_check, report, strategy

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_env():
    try:
        lines = (Path(HERE) / ".env").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return
    for line in lines:
        key, sep, value = line.strip().partition("=")
        key = key.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if "\0" not in value:
            os.environ.setdefault(key, value)


def _print_mint_checks(pools):
    print("\nMint authority check")
    mints = {}
    for pool in pools:
        try:
            for side, mint in zip(("base", "quote"), data_source.fetch_pool_tokens(pool["address"])):
                mints.setdefault(mint, []).append(f"{pool['label']} {side}")
        except Exception as exc:
            print(f"{pool['label']}: mint check unavailable ({type(exc).__name__})")
    if not mints:
        return []
    try:
        rows = mint_check.fetch_mint_checks(list(mints))
    except Exception as exc:
        rows = [{"mint": mint, "status": "unknown", "reason": type(exc).__name__}
                for mint in mints]
    for row in rows:
        row["associations"] = mints[row["mint"]]
        prefix = f"{', '.join(row['associations'])} {row['mint']}"
        if row["status"] == "unknown":
            print(f"{prefix}: unknown ({row['reason']})")
            continue
        details = [f"{field.replace('_', ' ')} {mint_check.authority_label(row, field)}"
                   for field in ("mint_authority", "freeze_authority")]
        details.extend([f"decimals {row['decimals']}", f"raw supply {row['supply']:,}",
                        f"slot {row['slot']}", row["checked_at"]])
        if row.get("extensions"):
            details.append(mint_check.extension_labels(row))
        print(f"{prefix}: {', '.join(details)}")
    return rows


@data_source.pool_resource_cache()
def main():
    _load_env()
    ap = argparse.ArgumentParser(description="Solana DEX SMA backtester")
    ap.add_argument("--pool", default=None)
    ap.add_argument("--fast", type=int, default=10)
    ap.add_argument("--slow", type=int, default=30)
    ap.add_argument("--fee-bps", type=float, default=25.0)
    ap.add_argument("--slippage-bps", type=float, default=50.0)
    ap.add_argument("--capital", type=float, default=10_000.0)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--mint-check", action="store_true", help="check current mint and freeze authorities (requires --live)")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("--address", help="custom Solana pool address (requires --live)")
    ap.add_argument("--before", type=date.fromisoformat,
                    help="exclusive UTC date for live history")
    args = ap.parse_args()
    if not 1 <= args.fast < args.slow:
        ap.error("expected 1 <= fast < slow")
    if not math.isfinite(args.capital) or args.capital <= 0:
        ap.error("capital must be finite and positive")
    costs = args.fee_bps, args.slippage_bps
    if not all(math.isfinite(c) and c >= 0 for c in costs) or sum(costs) >= 10000:
        ap.error("costs must be finite, nonnegative and total less than 10000 bps")
    if (args.address or args.before) and not args.live:
        ap.error("--address and --before require --live")
    if args.mint_check and not args.live:
        ap.error("--mint-check requires --live")
    if args.address and (args.pool or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", args.address)):
        ap.error("use a Solana pool address without --pool")
    before = int(datetime.fromisoformat(str(args.before)).replace(
        tzinfo=timezone.utc).timestamp()) if args.before else None

    if args.live and not os.environ.get("COINGECKO_API_KEY", "").strip():
        print("No CoinGecko API key found. Using the public GeckoTerminal tier with snapshot fallback where available.")

    snap_dir = os.path.join(HERE, "data", "snapshot")
    if args.address:
        pools = [{"label": args.address, "name": "Custom pool",
                  "address": args.address, "reserve_usd": None, "reserve_label": "Live reserve"}]
    else:
        pools = data_source.load_snapshot(snap_dir)
    if args.pool:
        pools = [p for p in pools if p["label"] == args.pool]
        if not pools:
            ap.error(f"unknown pool label {args.pool!r}")

    skipped = []
    if args.live:
        available = []
        for p in pools:
            try:
                p["candles"], p["source"] = data_source.fetch_live(p["address"], before)
            except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
                message = f"{p['label']}: live data unavailable ({type(exc).__name__})"
                if args.address or args.before:
                    skipped.append(message)
                    continue
                p["source"] += " (live fetch failed)"
                print(message + "; using snapshot")
            if args.address:
                try:
                    p["name"], p["reserve_usd"] = data_source.fetch_pool_metadata(p["address"])
                    p["label"] = p["name"]
                except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
                    print(f"{p['address']}: live pool metadata unavailable ({type(exc).__name__})",
                          file=sys.stderr)
            available.append(p)
        pools = available

    print("Data by CoinGecko API | https://www.coingecko.com/en/api/ | Solana")
    params = {"fast": args.fast, "slow": args.slow, "fee_bps": args.fee_bps,
              "slippage_bps": args.slippage_bps, "capital": args.capital}
    print(f"SMA({args.fast})/SMA({args.slow}) · costs "
          f"{args.fee_bps + args.slippage_bps:g} bps per position change "
          f"(fee {args.fee_bps:g} + slippage {args.slippage_bps:g})")
    print(f"{'Pool':<12} {'Bars':>5} {'Strategy':>10} {'Buy&Hold':>10} "
          f"{'MaxDD':>8} {'Sharpe':>7} {'Trades':>7}")

    results = []
    for p in pools:
        candles = p["candles"]
        if len(candles) <= args.slow or not any(c["volume"] > 0 for c in candles[args.slow:]):
            skipped.append(f"{p['label']}: needs {args.slow} warm-up candles and a trading day after warm-up")
            continue
        bt = strategy.run_backtest(candles, **params)
        daily = not bt["missing_days"]
        sm = metrics.summarize(bt["equity"], daily=daily)
        bm = metrics.summarize(bt["benchmark"], daily=daily)
        sharpe = f"{sm['sharpe']:.2f}" if sm["sharpe"] is not None else "—"
        label = p["label"]
        if len(label) > 12:
            label = label[:11] + "…"
        print(f"{label:<12} {bt['days']:>5} "
              f"{sm['total_return'] * 100:>9.1f}% "
              f"{bm['total_return'] * 100:>9.1f}% "
              f"{sm['max_drawdown'] * 100:>7.1f}% "
              f"{sharpe:>7} {len(bt['trades']):>7}  {p['source']}")
        stress_cap = args.slippage_bps + (10_000 - sum(costs)) / 2
        stress_bps = min(max(args.slippage_bps * 2, 50), stress_cap)
        if args.fee_bps + stress_bps >= 10_000:
            stress_bps = args.slippage_bps
        stressed = dict(params, slippage_bps=stress_bps)
        stress_curve = strategy.run_backtest(candles, **stressed)["equity"]
        results.append({**p, **bt, "strategy_metrics": sm, "benchmark_metrics": bm,
                        "stress_bps": stressed["slippage_bps"],
                        "stress_return": stress_curve[-1] / stress_curve[0] - 1})

    mint_checks = _print_mint_checks(pools) if args.mint_check else None
    for message in skipped:
        print(message, file=sys.stderr)
    if not results:
        return 1
    report.render(results, params, skipped, Path(args.out),
                  scenario_pools=pools if not args.live else None, mint_checks=mint_checks)
    print(f"HTML report written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

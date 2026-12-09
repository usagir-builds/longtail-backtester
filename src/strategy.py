"""Long-or-flat SMA strategy with next-open fills and explicit costs."""
from math import fsum

DAY = 86400


def sma(values, window):
    return [None] * (window - 1) + [
        fsum(values[i - window:i]) / window for i in range(window, len(values) + 1)
    ]


def run_backtest(candles, fast=10, slow=30, fee_bps=25.0, slippage_bps=50.0,
                 capital=10_000.0):
    """Warm up both paths, then pay the same per-side cost on every fill."""
    closes = [c["close"] for c in candles]
    fast_ma, slow_ma = sma(closes, fast), sma(closes, slow)
    cost_rate = (fee_bps + slippage_bps) / 10_000
    equity, benchmark = [capital], [capital]
    position = benchmark_long = False
    trades = []
    days_in_market = 0

    for t in range(slow, len(candles)):
        candle = candles[t]
        opening, close, volume = candle["open"], candle["close"], candle["volume"]
        previous_close = closes[t - 1]
        eq, bench = equity[-1], benchmark[-1]
        if position:
            eq *= opening / previous_close
        if benchmark_long:
            bench *= opening / previous_close

        if volume > 0:
            if not benchmark_long:
                bench *= 1 - cost_rate
                benchmark_long = True
            desired = fast_ma[t - 1] > slow_ma[t - 1]
            if desired != position:
                trades.append({"ts": candle["ts"], "side": "BUY" if desired else "SELL",
                               "price": opening, "cost_usd": eq * cost_rate,
                               "notional_usd": eq, "day_volume_usd": volume})
                eq *= 1 - cost_rate
                position = desired

        if position:
            eq *= close / opening
            days_in_market += 1
        if benchmark_long:
            bench *= close / opening
        equity.append(eq)
        benchmark.append(bench)

    evaluated = candles[slow - 1:]
    missing_days = sum((b["ts"] - a["ts"]) // DAY - 1
                       for a, b in zip(evaluated, evaluated[1:]))
    return {
        "equity": equity, "benchmark": benchmark, "trades": trades,
        "days_in_market": days_in_market, "days": len(evaluated) - 1,
        "missing_days": missing_days,
        "zero_volume_days": sum(c["volume"] == 0 for c in candles[slow:]),
        "timestamps": [c["ts"] for c in evaluated],
        "open_position": position,
    }

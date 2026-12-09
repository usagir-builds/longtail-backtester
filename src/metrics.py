"""Performance and risk metrics. All metrics are computed by this tool
from CoinGecko price data; they are not CoinGecko fields."""
import math


def _returns(curve):
    return [curve[i] / curve[i - 1] - 1.0 for i in range(1, len(curve))]


def max_drawdown(curve):
    peak = curve[0]
    worst = 0.0
    for v in curve:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1.0)
    return worst


def summarize(curve, daily=True):
    total_return = curve[-1] / curve[0] - 1.0
    rets = _returns(curve)
    if len(rets) > 1 and daily:
        mean = sum(rets) / len(rets)
        var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
        vol_daily = math.sqrt(var)
        sharpe = (mean / vol_daily * math.sqrt(365)) if vol_daily > 0 else None
    else:
        vol_daily, sharpe = None, None
    out = {
        "total_return": total_return,
        "final_equity": curve[-1],
        "max_drawdown": max_drawdown(curve),
        "vol_annual_pct": vol_daily * math.sqrt(365) * 100 if vol_daily is not None else None,
        "sharpe": sharpe,
    }
    return out

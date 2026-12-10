"""Standalone HTML report with per-pool provenance and a fill audit."""
from base64 import b64encode
import datetime
import json
from pathlib import Path
from html import escape

from .mint_check import authority_label, extension_labels

CREDIT = 'Data by <a href="https://www.coingecko.com/en/api/">CoinGecko API</a>'


def _brand_credit():
    logo = Path(__file__).with_name("geckoterminal.png")
    if not logo.is_file():
        return CREDIT
    image = b64encode(logo.read_bytes()).decode("ascii")
    return (
        'On-chain data powered by <a href="https://www.coingecko.com/en/api/">'
        f'<img class="provider-logo" src="data:image/png;base64,{image}" alt="GeckoTerminal">'
        '</a>'
    )


def date_of(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat()


def _chart(result):
    width, height = 800, 180
    strategy, hold = result["equity"], result["benchmark"]
    lo, hi = min(strategy + hold), max(strategy + hold)
    pad = (hi - lo) * .08 or hi * .01
    timestamps = result["timestamps"]
    elapsed = timestamps[-1] - timestamps[0]

    def points(curve):
        return " ".join(
            f"{(ts - timestamps[0]) / elapsed * width:.2f},"
            f"{height * (hi + pad - value) / (hi - lo + 2 * pad):.2f}"
            for ts, value in zip(timestamps, curve)
        )

    return (
        f'<p class="small">Equity range &#36;{lo:,.0f}–&#36;{hi:,.0f} · '
        f'{date_of(timestamps[0])} to {date_of(timestamps[-1])} UTC</p>'
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        f'aria-label="Strategy and buy-and-hold equity over time">'
        f'<polyline class="hold" points="{points(hold)}"/>'
        f'<polyline class="strategy" points="{points(strategy)}"/></svg>'
        '<p class="small"><span class="green">Solid · SMA strategy</span> &nbsp; '
        'Dashed · Buy &amp; hold</p>'
    )


def _risk_row(label, stats):
    vol, sharpe = stats["vol_annual_pct"], stats["sharpe"]
    volatility = f"{vol:.1f}%" if vol is not None else "—"
    sharpe_text = f"{sharpe:.2f}" if sharpe is not None else "—"
    return (
        f"<tr><th scope='row'>{label}</th><td>{stats['total_return']:+.1%}</td>"
        f"<td>{stats['max_drawdown']:.1%}</td><td>{volatility}</td><td>{sharpe_text}</td>"
        f"<td>&#36;{stats['final_equity']:,.2f}</td></tr>"
    )


def _pool_section(result, params):
    label, address = escape(result["label"]), escape(result["address"])
    title = label
    if result["name"] != result["label"]:
        title += f' <span class="small">· {escape(result["name"])}</span>'
    reserve = result["reserve_usd"]
    reserve_text = f"&#36;{float(reserve):,.0f}" if reserve is not None else "unavailable"
    trades = "".join(
        f"<tr><td>{date_of(t['ts'])}</td><td>{t['side']}</td>"
        f"<td>&#36;{t['price']:.8g}</td><td>&#36;{t['notional_usd']:,.2f}</td>"
        f"<td>&#36;{t['cost_usd']:,.2f}</td>"
        f"<td>{t['notional_usd'] / t['day_volume_usd']:.2%}</td></tr>"
        for t in result["trades"]
    )
    exposure = result["days_in_market"] / result["days"]
    return f"""
<section id="{address}">
<h2>{title}</h2>
<p class="small"><a href="https://www.geckoterminal.com/solana/pools/{address}">{address}</a>
· {escape(result['source'])}</p>
<p>{result.get("reserve_label", "Snapshot reserve")} {reserve_text} · {result['days']} evaluated candles ·
{result['missing_days']} missing UTC days · {result['zero_volume_days']} zero-volume candles</p>
<p>Fee {params['fee_bps']:g} bps + slippage {params['slippage_bps']:g} bps per fill.
Strategy at {result['stress_bps']:g} bps slippage: {result['stress_return']:+.1%}.</p>
<div class="scroll"><table><thead><tr><th>Path</th><th>Net return</th><th>Max drawdown</th>
<th>Annual volatility</th><th>Sharpe</th><th>End equity</th></tr></thead><tbody>
{_risk_row("Strategy", result["strategy_metrics"])}
{_risk_row("Buy &amp; hold", result["benchmark_metrics"])}
</tbody></table></div>
<p class="small">Strategy exposure {exposure:.0%} of observed closing marks ·
Final position {"long" if result['open_position'] else "cash"}.</p>
{_chart(result)}
<details><summary>Strategy fill audit ({len(result["trades"])})</summary>
<div class="scroll"><table><thead><tr><th>UTC</th><th>Side</th><th>Open price</th>
<th>USD notional</th><th>USD cost</th><th>Share of day volume</th></tr></thead>
<tbody>{trades or '<tr><td colspan="6">No strategy fills.</td></tr>'}</tbody></table></div>
<p class="small">Day volume is a retrospective liquidity indicator. It does not determine
how much could have filled at the open.</p></details>
</section>"""


def _scenario_panel(pools, params):
    payload = json.dumps([
        {"label": pool["label"], "candles": [
            {key: candle[key] for key in ("open", "close", "volume")}
            for candle in pool["candles"]
        ]}
        for pool in pools
    ], separators=(",", ":")).replace("<", r"\u003c")
    fields = (
        ("fast", "Fast SMA", "1", "1", params["fast"]),
        ("slow", "Slow SMA", "2", "1", params["slow"]),
        ("fee", "Fee (bps)", "0", "any", params["fee_bps"]),
        ("slippage", "Slippage (bps)", "0", "any", params["slippage_bps"]),
        ("capital", "Capital (USD)", "0", "any", params["capital"]),
    )
    inputs = "".join(
        f'<label>{label}<input name="{name}" type="number" min="{minimum}" '
        f'step="{step}" value="{value}" required></label>'
        for name, label, minimum, step, value in fields
    )
    script = Path(__file__).with_name("scenario.js").read_text(encoding="utf-8")
    return f"""
<details class="panel" hidden><summary>Compare a scenario on the bundled snapshot</summary>
<p>Recalculate returns and drawdowns using the same next-open fill model.
The original run and its fill audit remain below.</p>
<form id="scenario-form">{inputs}<button>Run scenario</button></form>
<p id="scenario-status" role="status"></p>
<div class="scroll"><table id="scenario-results" hidden>
<thead><tr><th>Pool</th><th>Candles</th><th>Strategy</th><th>Buy &amp; hold</th>
<th>Strategy DD</th><th>Hold DD</th><th>Strategy end equity</th><th>Fills</th></tr></thead>
<tbody></tbody></table></div>
</details>
<script id="scenario-data" type="application/json">{payload}</script>
<script>{script}</script>"""


def _mint_section(checks):
    if not checks:
        return ""
    rows = []
    for row in checks:
        cells = [row["mint"], authority_label(row, "mint_authority"),
                 authority_label(row, "freeze_authority"), row.get("slot"), row.get("checked_at"),
                 f"{row['supply']:,}" if "supply" in row else None, row.get("decimals"),
                 extension_labels(row) or "—"]
        associations = "<br>".join(escape(label) for label in row["associations"])
        values = "".join(f"<td>{escape(str(value)) if value is not None else '—'}</td>"
                         for value in cells)
        rows.append(f"<tr><th scope='row'>{associations}</th>{values}</tr>")
    return f"""<section><h2>Mint authority check (Solana mainnet RPC)</h2>
<p>Current account state at check time. Supply is in raw on-chain units.</p>
<div class="scroll"><table><thead><tr><th>Pool / side</th><th>Mint address</th>
<th>Mint authority</th><th>Freeze authority</th><th>Slot</th><th>Checked at (UTC)</th>
<th>Raw supply</th><th>Decimals</th><th>Token-2022 extensions</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></section>"""


def render(results, params, skipped, out_path, scenario_pools=None, mint_checks=None):
    rows = "".join(
        f"<tr><th scope='row'><a href='#{escape(r['address'])}'>{escape(r['label'])}</a></th>"
        f"<td>{r['days']}</td><td>{r['strategy_metrics']['total_return']:+.1%}</td>"
        f"<td>{r['benchmark_metrics']['total_return']:+.1%}</td>"
        f"<td>{r['strategy_metrics']['max_drawdown']:.1%}</td>"
        f"<td>{r['benchmark_metrics']['max_drawdown']:.1%}</td></tr>"
        for r in results
    )
    sections = "".join(_pool_section(result, params) for result in results)
    omissions = "".join(f"<li>{escape(reason)}</li>" for reason in skipped)
    scenario = _scenario_panel(scenario_pools, params) if scenario_pools else ""
    out_path.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LongTail Backtester | Solana DEX strategy report</title>
<style>
* {{ box-sizing:border-box; }}
body {{ background:#0e1718;color:#eff5f1;font:16px/1.5 system-ui,sans-serif;margin:0; }}
main {{ max-width:980px;margin:auto;padding:32px 20px 64px; }}
h1,h2 {{ line-height:1.1; margin:.45em 0; }}
h1 {{ font-size:clamp(2rem,5vw,3.5rem);letter-spacing:-.05em; }}
a,.green {{ color:#7cf2bd; }} a:hover {{ color:white; }}
section,.panel {{ background:#172526;border:1px solid #324745;border-radius:12px;padding:20px;margin:20px 0; }}
.small {{ color:#b4c9c3;font-size:.86rem;overflow-wrap:anywhere; }}
.provider-logo {{ height:24px;width:auto;vertical-align:middle; }}
.scroll {{ overflow-x:auto; }}
table {{ width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums; }}
td,th {{ padding:.55rem;text-align:right;white-space:nowrap;border-bottom:1px solid #324745; }}
th:first-child,td:first-child {{ text-align:left; }}
svg {{ background:#111d1e;border-radius:6px; }}
polyline {{ fill:none;vector-effect:non-scaling-stroke; }}
.hold {{ stroke:#b4c9c3;stroke-dasharray:5 5;stroke-width:1.5; }}
.strategy {{ stroke:#7cf2bd;stroke-width:2; }}
summary {{ cursor:pointer;color:#7cf2bd; }}
#scenario-form {{ display:flex;flex-wrap:wrap;gap:12px;align-items:end; }}
#scenario-form label {{ display:grid;font-size:.86rem;gap:4px; }}
#scenario-form input,#scenario-form button {{
  background:#111d1e;color:inherit;border:1px solid #63817a;border-radius:5px;padding:7px;
}}
#scenario-form input {{ width:100px; }}
#scenario-form button {{ color:#7cf2bd;cursor:pointer; }}
</style></head><body><main>
<p class="small">SOLANA MAINNET · {_brand_credit()}</p>
<h1>LongTail Backtester</h1>
<p>SMA({params['fast']}) / SMA({params['slow']}) strategy vs. buy &amp; hold ·
&#36;{params['capital']:,.2f} per pool</p>
<div class="panel">
<h2>Pool comparison</h2>
<p>{params['fee_bps']:g} bps fee + {params['slippage_bps']:g} bps slippage per fill.
Windows can differ by pool.</p>
<div class="scroll"><table><thead><tr><th>Pool</th><th>Candles</th><th>Strategy</th>
<th>Buy &amp; hold</th><th>Strategy DD</th><th>Hold DD</th></tr></thead>
<tbody>{rows}</tbody></table></div>
{f'<ul>{omissions}</ul>' if omissions else ''}
</div>
<details class="panel"><summary>How fills and risk are modeled</summary>
<p>Signals use completed closes and fill at the following observed session’s open.
Zero-volume candles cannot fill orders. Both paths start after the same SMA warm-up.
Buy &amp; hold pays one entry cost. Open positions finish marked to the last close.</p>
<p>Drawdown uses closing marks. Volatility and zero-risk-free-rate Sharpe use 365-day
annualization and sample standard deviation for continuous daily marks with at least two returns.
Sharpe uses the arithmetic average daily return, so it can be positive even when compounded
returns are negative. Missing dates suppress annualized metrics.
SMA windows count available candles. Missing days carry no estimated fills.</p>
<p>The simulation uses USD values for the base token. Fixed costs omit changing pool depth,
quote-token conversion, network fees and other execution effects. Illiquid pools may
be impossible to trade near the quoted price. The selected pools are illustrative and
cannot establish a survivorship-free market-wide result.</p>
</details>
{_mint_section(mint_checks)}{scenario}
{sections}
<p class="small">Long Tail Trading &amp; Financial Markets · {CREDIT}</p>
</main></body></html>
""", encoding="utf-8")

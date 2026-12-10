"""Read the bundled snapshot or fetch daily USD OHLCV for Solana pools."""
from contextlib import contextmanager
from contextvars import ContextVar
import datetime
import json
import math
import os
from pathlib import Path
import urllib.request

GT_BASE = "https://api.geckoterminal.com/api/v2"
CG_BASE = "https://pro-api.coingecko.com/api/v3/onchain"
DAY = 86400


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _get_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as response:
        return json.load(response)


def _completed_candles(rows, as_of):
    candles = {}
    for timestamp, opening, high, low, close, volume in rows:
        if type(timestamp) is not int or timestamp % DAY:
            raise ValueError("expected UTC daily candles")
        if timestamp + DAY > as_of:
            continue
        opening, high, low, close, volume = map(float, (opening, high, low, close, volume))
        if (not all(map(math.isfinite, (opening, high, low, close, volume)))
                or not 0 < low <= min(opening, close) <= max(opening, close) <= high
                or volume < 0 or timestamp in candles):
            raise ValueError("invalid or duplicate OHLCV candle")
        candles[timestamp] = {"ts": timestamp, "open": opening, "high": high,
                              "low": low, "close": close, "volume": volume}
    return [candles[ts] for ts in sorted(candles)]


def load_snapshot(snapshot_dir):
    directory = Path(snapshot_dir)
    manifest = json.loads((directory / "manifest.json").read_text())
    captured = manifest["fetched_at_utc"]
    as_of = datetime.datetime.fromisoformat(captured).timestamp()
    pools = []
    for entry in manifest["pools"]:
        raw = json.loads((directory / entry["file"]).read_text())
        rows = raw["ohlcv"]["attributes"]["ohlcv_list"]
        if len(rows) != entry["daily_candles"] or raw["pool"]["attributes"]["address"] != entry["pool_address"]:
            raise ValueError(f"snapshot manifest mismatch for {entry['label']}")
        pools.append({
            "label": entry["label"], "name": entry["name"],
            "address": entry["pool_address"], "reserve_usd": entry.get("reserve_in_usd"),
            "candles": _completed_candles(rows, as_of),
            "source": f"Bundled GeckoTerminal snapshot · {captured[:10]} UTC",
        })
    return pools


def _live_config():
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    headers = {"Accept": "application/json"}
    if key:
        headers["x-cg-pro-api-key"] = key
    base, provider = (CG_BASE, "CoinGecko Pro") if key else (GT_BASE, "GeckoTerminal")
    return base, provider, headers


_pool_cache = ContextVar("pool_cache", default=None)


@contextmanager
def pool_resource_cache():
    token = _pool_cache.set({})
    try:
        yield
    finally:
        _pool_cache.reset(token)


def _pool_resource(pool_address):
    base, _, headers = _live_config()
    key = (base, pool_address)
    cache = _pool_cache.get()
    if cache is not None and key in cache:
        return cache[key]
    data = _get_json(f"{base}/networks/solana/pools/{pool_address}", headers)
    if cache is not None:
        cache[key] = data
    return data


def fetch_pool_metadata(pool_address):
    data = _pool_resource(pool_address)
    attrs = data["data"]["attributes"]
    name = attrs["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("invalid pool name")
    reserve = attrs.get("reserve_in_usd")
    if reserve is not None:
        reserve = float(reserve)
        if not math.isfinite(reserve) or reserve < 0:
            raise ValueError("invalid pool reserve")
    return name, reserve


def fetch_pool_tokens(pool_address):
    data = _pool_resource(pool_address)
    relationships = data["data"]["relationships"]
    mints = []
    for field in ("base_token", "quote_token"):
        token_id = relationships[field]["data"]["id"]
        if not isinstance(token_id, str) or not token_id.startswith("solana_") or not token_id[7:]:
            raise ValueError("invalid Solana token id")
        mints.append(token_id[7:])
    return tuple(mints)


def fetch_live(pool_address, before=None):
    base, provider, headers = _live_config()
    now = datetime.datetime.now(datetime.timezone.utc)
    url = (f"{base}/networks/solana/pools/{pool_address}/ohlcv/day"
           "?aggregate=1&limit=180&currency=usd&token=base")
    if before is not None:
        url += f"&before_timestamp={before - 1}"
    data = _get_json(url, headers)
    candles = _completed_candles(data["data"]["attributes"]["ohlcv_list"],
                                 min(now.timestamp(), before) if before is not None else now.timestamp())
    if not candles:
        raise ValueError("no completed candles returned for this window")
    return candles, f"{provider} live · {now.date()} UTC"

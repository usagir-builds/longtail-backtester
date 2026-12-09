import unittest
from unittest.mock import patch

from src import data_source, metrics, strategy


class BacktestTests(unittest.TestCase):
    def test_next_open_fills_and_cost_matched_hold(self):
        ohlc = [(90, 90), (100, 100), (200, 180), (150, 120)]
        candles = [{"ts": i * 86400, "open": op, "close": close, "volume": 1000}
                   for i, (op, close) in enumerate(ohlc)]
        # Force an exit using a declining entry-day close, without changing its open.
        candles[2]["close"] = 80
        result = strategy.run_backtest(candles, fast=1, slow=2, fee_bps=100,
                                       slippage_bps=0, capital=1000)
        self.assertEqual([t["price"] for t in result["trades"]], [200, 150])
        self.assertAlmostEqual(result["equity"][1], 396)
        self.assertAlmostEqual(result["equity"][2], 735.075)
        self.assertAlmostEqual(result["benchmark"][-1], 594)
        self.assertAlmostEqual(result["trades"][1]["cost_usd"], 7.425)

    def test_no_volume_means_no_fill_and_gaps_suppress_sharpe(self):
        candles = [
            {"ts": day * 86400, "open": close, "close": close, "volume": volume}
            for day, close, volume in [(0, 10, 1), (1, 11, 1), (2, 11, 0), (4, 12, 1)]
        ]
        result = strategy.run_backtest(candles, fast=1, slow=2)
        self.assertEqual(result["trades"], [])
        self.assertEqual(result["benchmark"][1], 10_000)
        self.assertLess(result["benchmark"][2], 10_000)
        self.assertEqual(result["missing_days"], 1)
        self.assertIsNone(metrics.summarize(result["benchmark"], daily=False)["sharpe"])


class DataTests(unittest.TestCase):
    def test_unfinished_day_excluded(self):
        rows = [[ts, 1, 1, 1, 1, 5] for ts in [86400, 0]]
        candles = data_source._completed_candles(rows, 86401)
        self.assertEqual([c["ts"] for c in candles], [0])

    def test_date_cursor_and_pro_header(self):
        payload = {"data": {"attributes": {"ohlcv_list": [[0, 1, 1, 1, 1, 1]]}}}
        with patch.dict("os.environ", {"COINGECKO_API_KEY": "test-placeholder"}):
            with patch.object(data_source, "_get_json", return_value=payload) as request:
                _, source = data_source.fetch_live("pool-for-test", before=86400)
        url, headers = request.call_args.args
        self.assertIn("/onchain/networks/solana/pools/pool-for-test/ohlcv/day", url)
        self.assertIn("before_timestamp=86399", url)
        self.assertEqual(headers["x-cg-pro-api-key"], "test-placeholder")
        self.assertIn("CoinGecko Pro", source)

    def test_metadata_and_provider_selection(self):
        payload = {"data": {"attributes": {"name": "SOL / USDC", "reserve_in_usd": "1234.50"}}}
        for key, base in [("", data_source.GT_BASE), ("test-placeholder", data_source.CG_BASE)]:
            with self.subTest(base=base), patch.dict("os.environ", {"COINGECKO_API_KEY": key}):
                with patch.object(data_source, "_get_json", return_value=payload) as request:
                    self.assertEqual(data_source.fetch_pool_metadata("pool"), ("SOL / USDC", 1234.5))
                url, headers = request.call_args.args
                self.assertEqual(url, f"{base}/networks/solana/pools/pool")
                self.assertEqual(headers.get("x-cg-pro-api-key"), key or None)


class MetricsTests(unittest.TestCase):
    def test_volatility_and_sharpe_use_sample_standard_deviation(self):
        stats = metrics.summarize([100, 110, 110])
        self.assertAlmostEqual(stats["vol_annual_pct"], (.005 * 365) ** .5 * 100)
        self.assertAlmostEqual(stats["sharpe"], .05 / .005 ** .5 * 365 ** .5)

    def test_one_return_has_no_sample_volatility(self):
        stats = metrics.summarize([100, 110])
        self.assertIsNone(stats["vol_annual_pct"])
        self.assertIsNone(stats["sharpe"])

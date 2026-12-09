import contextlib
import io
from pathlib import Path
import run_backtest
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_zero_slippage_stress_and_relative_default_output(self):
        with TemporaryDirectory() as directory:
            output = subprocess.check_output([
                sys.executable, str(ROOT / "run_backtest.py"), "--pool", "SOL/USDC",
                "--slippage-bps", "0",
            ], cwd=directory, text=True)
            html = (Path(directory) / "report.html").read_text()
        self.assertTrue(output.endswith("HTML report written to report.html\n"))
        self.assertIn("Strategy at 50 bps slippage", html)
        self.assertEqual(html.count(">CoinGecko API</a>"), 2)
        self.assertIn('id="scenario-data"', html)

    def run_live_address(self):
        address = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"
        candles = [{"ts": i * 86400, "open": 10, "close": 10, "volume": 1000}
                   for i in range(31)]
        with TemporaryDirectory() as directory:
            out = Path(directory) / "sample.html"
            args = ["run_backtest.py", "--live", "--address", address, "--out", str(out)]
            with (patch.object(sys, "argv", args),
                  patch("src.data_source.fetch_live", return_value=(candles, "GeckoTerminal live")),
                  patch("src.data_source.fetch_pool_metadata",
                        return_value=("Long pool pair name", 1234.50)) as fetch,
                  contextlib.redirect_stdout(io.StringIO()) as stdout):
                self.assertEqual(run_backtest.main(), 0)
            html = out.read_text()
        fetch.assert_called_once_with(address)
        return html, stdout.getvalue(), address

    def test_live_address_has_one_pool_title(self):
        html, _, _ = self.run_live_address()
        self.assertIn("<h2>Long pool pair name</h2>", html)

    def test_live_address_uses_metadata_and_keeps_cli_columns_aligned(self):
        html, stdout, address = self.run_live_address()
        self.assertIn("Long pool pair name", html)
        self.assertIn("Live reserve &#36;1,234", html)
        self.assertIn(address, html)
        self.assertIn("Long pool p…     1", stdout)

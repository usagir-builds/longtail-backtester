import base64
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run_backtest
from src import data_source, mint_check


PUBKEY = bytes(range(32))
ADDRESS = "1thX6LZfHDZZKUs92febYZhYRcXddmzfzF2NvTkPNE"


def fixture(mint_tag=1, freeze_tag=0):
    return struct.pack("<I32sQBBI32s", mint_tag, PUBKEY, 123456, 6, 1,
                       freeze_tag, bytes(32))


class MintTests(unittest.TestCase):
    def test_classic(self):
        mint = mint_check.parse_mint_account(fixture())
        self.assertEqual(mint["mint_authority"], "present")
        self.assertEqual(mint["mint_authority_address"], ADDRESS)
        self.assertEqual(mint["freeze_authority"], "revoked")
        self.assertIsNone(mint["freeze_authority_address"])
        self.assertEqual((mint["supply"], mint["decimals"], mint["extended"]), (123456, 6, False))

    def test_revoked(self):
        mint = mint_check.parse_mint_account(fixture(0))
        for field in ("mint_authority", "freeze_authority"):
            self.assertEqual(mint[field], "revoked")
            self.assertIsNone(mint[field + "_address"])

    def test_extended(self):
        extension = bytes(83) + b"\x01" + struct.pack("<HH", 3, 32) + bytes(32)
        mint = mint_check.parse_mint_account(fixture(1, 1) + extension)
        self.assertTrue(mint["extended"])
        self.assertEqual(mint["mint_authority_address"], ADDRESS)
        self.assertEqual(mint["freeze_authority"], "present")
        self.assertEqual(mint["freeze_authority_address"], "1" * 32)

    def test_invalid_layout(self):
        for data in (fixture()[:-1], fixture(2), fixture(1, 256),
                     fixture()[:45] + b"\0" + fixture()[46:]):
            with self.assertRaises(ValueError):
                mint_check.parse_mint_account(data)

    def test_batch_failure(self):
        for response in (TimeoutError(), {"error": {}},
                         {"result": {"context": {"slot": 1}, "value": []}}):
            with patch.object(mint_check, "_rpc", side_effect=[response]) as rpc:
                rows = mint_check.fetch_mint_checks(["a", "b"])
            rpc.assert_called_once_with(["a", "b"])
            self.assertEqual([r["status"] for r in rows], ["unknown", "unknown"])
            self.assertTrue(all(r["reason"] and r["slot"] is None for r in rows))

    def test_rpc_request_and_mixed_response(self):
        mints = ["a", "b", "c"]
        accounts = [{"data": [base64.b64encode(fixture()).decode(), "base64"]},
                    None, {"data": ["!", "base64"]}]
        response = {"result": {"context": {"slot": 42}, "value": accounts}}
        with patch("urllib.request.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value = io.BytesIO(json.dumps(response).encode())
            rows = mint_check.fetch_mint_checks(mints)
        transport.assert_called_once()
        request, = transport.call_args.args
        self.assertEqual(request.full_url, mint_check.RPC_ENDPOINT)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data)["method"], "getMultipleAccounts")
        self.assertEqual(json.loads(request.data)["params"], [mints, {"encoding": "base64"}])
        self.assertEqual([r["mint"] for r in rows], mints)
        self.assertEqual([r["status"] for r in rows], ["ok", "unknown", "unknown"])
        self.assertTrue(all(r["slot"] == 42 and r["checked_at"].endswith("+00:00") for r in rows))
        self.assertEqual(rows[0]["mint_authority_address"], ADDRESS)

    def test_pool_tokens(self):
        relationships = {side + "_token": {"data": {"id": "solana_" + side}}
                         for side in ("base", "quote")}
        with (patch.dict(os.environ, {}, clear=True),
              patch.object(data_source, "_get_json",
                           return_value={"data": {"relationships": relationships}}) as get):
            self.assertEqual(data_source.fetch_pool_tokens("pool"), ("base", "quote"))
        get.assert_called_once_with(data_source.GT_BASE + "/networks/solana/pools/pool",
                                    {"Accept": "application/json"})


class CliTests(unittest.TestCase):
    def test_env_file(self):
        with (TemporaryDirectory(dir=run_backtest.HERE) as directory,
              patch.object(run_backtest, "HERE", directory),
              patch.dict(os.environ, {"EXISTING": "original"}, clear=True)):
            (Path(directory) / ".env").write_text(
                "# ignored\n\n EXISTING=unused\n QUOTED = 'a=b' \n OTHER=\"x y\"\n")
            run_backtest._load_env()
            self.assertEqual(dict(os.environ), {"EXISTING": "original", "QUOTED": "a=b", "OTHER": "x y"})

    def test_mint_check_requires_live(self):
        with (patch.object(sys, "argv", ["run_backtest.py", "--mint-check"]),
              patch.object(run_backtest, "_load_env"),
              contextlib.redirect_stderr(io.StringIO()) as stderr,
              self.assertRaises(SystemExit) as exit_status):
            run_backtest.main()
        self.assertEqual(exit_status.exception.code, 2)
        self.assertIn("--mint-check requires --live", stderr.getvalue())

    def test_live_failures_preserve_report(self):
        with TemporaryDirectory(dir=run_backtest.HERE) as directory:
            out = Path(directory) / "report.html"
            args = ["run_backtest.py", "--live", "--mint-check", "--out", str(out)]
            tokens = [ValueError()] + [("shared", "another")] * 7
            with (patch.object(sys, "argv", args), patch.object(run_backtest, "_load_env"),
                  patch.dict(os.environ, {}, clear=True),
                  patch.object(data_source, "fetch_live", side_effect=OSError),
                  patch.object(data_source, "fetch_pool_tokens", side_effect=tokens),
                  patch.object(mint_check, "fetch_mint_checks", side_effect=TimeoutError) as check,
                  contextlib.redirect_stdout(io.StringIO()) as stdout):
                self.assertEqual(run_backtest.main(), 0)
            self.assertTrue(out.is_file())
        check.assert_called_once_with(["shared", "another"])
        output = stdout.getvalue()
        self.assertEqual(output.count("No CoinGecko API key found"), 1)
        self.assertIn("Mint authority check", output)
        self.assertIn("mint check unavailable (ValueError)", output)
        self.assertEqual(output.count("unknown (TimeoutError)"), 2)


class ReportMintTests(unittest.TestCase):
    def test_extensions_and_truncated_tail(self):
        entries = struct.pack("<HH", 12, 32) + PUBKEY + struct.pack("<HH", 1, 2) + b"ab"
        entries += struct.pack("<HH", 777, 0)
        for padding in (b"", bytes(83)):
            for tail in (b"", b"x", struct.pack("<HH", 14, 5) + b"x"):
                parsed = mint_check.parse_mint_account(fixture() + padding + b"\x01" + entries + tail)
                self.assertEqual(parsed["extensions"],
                                 ["PermanentDelegate", "TransferFeeConfig", "Extension(777)"])

    def test_report_without_checks(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / "report.html"
            params = dict(fast=10, slow=30, capital=10000, fee_bps=25, slippage_bps=50)
            run_backtest.report.render([], params, [], out)
            self.assertNotIn("Mint authority check", out.read_text())

    def test_labelled_cli_and_report_from_one_pool_request(self):
        address = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"
        candles = [dict(ts=i * 86400, open=10, close=10, volume=1000) for i in range(31)]
        relationships = {s + "_token": {"data": {"id": "solana_" + s}} for s in ("base", "quote")}
        pool = {"data": {"attributes": {"name": "BONK"}, "relationships": relationships}}
        encoded = base64.b64encode(fixture() + b"\x01" + struct.pack("<HH", 12, 32) + PUBKEY)
        rpc = {"result": {"context": {"slot": 42}, "value": [
            {"data": [encoded.decode(), "base64"]}, None]}}
        with TemporaryDirectory() as directory:
            out = Path(directory) / "report.html"
            args = ["run_backtest.py", "--live", "--mint-check", "--address", address, "--out", str(out)]
            with (patch.object(sys, "argv", args), patch.object(run_backtest, "_load_env"),
                  patch.dict(os.environ, {}, clear=True),
                  patch.object(data_source, "fetch_live", return_value=(candles, "fixture")),
                  patch.object(data_source, "_get_json", return_value=pool) as get,
                  patch.object(mint_check, "_rpc", return_value=rpc),
                  contextlib.redirect_stdout(io.StringIO()) as stdout):
                self.assertEqual(run_backtest.main(), 0)
            html = out.read_text()
        get.assert_called_once_with(data_source.GT_BASE + "/networks/solana/pools/" + address,
                                    {"Accept": "application/json"})
        self.assertIn("BONK base base: mint authority present: " + ADDRESS, stdout.getvalue())
        self.assertIn("decimals 6, raw supply 123,456", stdout.getvalue())
        self.assertIn("Mint authority check (Solana mainnet RPC)", html)
        for value in ("BONK base", "BONK quote", ADDRESS, "unknown (account missing)",
                      "123,456", "PermanentDelegate (risk-relevant)"):
            self.assertIn(value, html)
            self.assertIn(value, stdout.getvalue())

"""Offline check of the final WebSocket URL and headers of every source. Values are placeholders.

websockets is replaced by a stand-in, so nothing is installed or opened:

    python -m unittest
"""
import importlib
import os
import sys
import types
import unittest
from unittest import mock


def load(env):
    """main.py imported with exactly these env vars."""
    client = types.ModuleType("websockets.asyncio.client")
    client.connect = None
    fakes = {
        "websockets": types.ModuleType("websockets"),
        "websockets.asyncio": types.ModuleType("websockets.asyncio"),
        "websockets.asyncio.client": client,
    }
    with mock.patch.dict(sys.modules, fakes), mock.patch.dict(os.environ, env, clear=True):
        sys.modules.pop("main", None)
        main = importlib.import_module("main")
        return [(name, url, headers) for name, url, headers, _ in main.sources()]


class WebSocketUrl(unittest.TestCase):
    def test_every_source(self):
        env = {
            "X_API_KEY": "normal",
            "X_ULTIMATE_API_KEY": "ultimate",
            "TRUTH_WS_PATH": "/truth_0a1b2c",
            "TRUTH_WS_KEY": "truth-ws-key",
            "BINANCE_WS_PATH": "/ws/0a1b2c",
            "BINANCE_WS_KEY": "ws_binance",
        }
        self.assertEqual(
            load(env),
            [
                ("x", "wss://ws.normal.1322.io/ws/normal", {"X-API-Key": "normal"}),
                ("x-ultimate", "wss://ws.ultimate.1322.io/ws/ultimate", {"X-API-Key": "ultimate"}),
                ("truth", "wss://truth.1322.io/truth_0a1b2c?key=truth-ws-key", {}),
                ("binance", "wss://binance.1322.io/ws/0a1b2c?key=ws_binance", {}),
            ],
        )

    def test_a_source_without_its_ws_key_is_skipped(self):
        self.assertEqual(load({"TRUTH_WS_PATH": "truth_0a1b2c", "BINANCE_WS_PATH": "ws/0a1b2c"}), [])


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch

import app as market_app


def sample_candles(count=60):
    return [
        {
            "time": index * 60_000,
            "open": 100 + index,
            "high": 102 + index,
            "low": 99 + index,
            "close": 101 + index,
            "volume": 10 + index,
        }
        for index in range(count)
    ]


class MarketApiTests(unittest.TestCase):
    def setUp(self):
        market_app.app.config["TESTING"] = True
        self.client = market_app.app.test_client()

    def test_homepage_renders_dashboard(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("بازار رمزارزها".encode(), response.data)

    def test_rejects_unsupported_chart_symbol(self):
        response = self.client.get("/api/klines?symbol=UNKNOWNUSDT")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_rejects_invalid_interval(self):
        response = self.client.get("/api/klines?symbol=BTCUSDT&interval=3m")
        self.assertEqual(response.status_code, 400)

    def test_rejects_invalid_search(self):
        response = self.client.get("/api/markets?q=BTC%21")
        self.assertEqual(response.status_code, 400)

    @patch.object(market_app, "_get_market_data", return_value=[
        {"symbol": "BTCUSDT", "price": 65000.0, "changePercent": 1.2, "high": 66000.0, "low": 64000.0, "quoteVolume": 1000.0},
        {"symbol": "ETHUSDT", "price": 3000.0, "changePercent": -0.5, "high": 3100.0, "low": 2900.0, "quoteVolume": 500.0},
    ])
    def test_market_search_filters_symbols(self, _get_market_data):
        response = self.client.get("/api/markets?q=ETH")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["symbol"] for item in response.get_json()], ["ETHUSDT"])

    @patch.object(market_app, "_get_klines", return_value=sample_candles(1))
    def test_chart_returns_ohlcv_candles(self, _get_klines):
        response = self.client.get("/api/klines?symbol=BTCUSDT&interval=1d")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()[0]["close"], 101)
        self.assertEqual(response.get_json()[0]["volume"], 10)

    @patch.object(market_app, "_get_klines", return_value=sample_candles())
    def test_analysis_includes_moving_averages_and_market_context(self, _get_klines):
        response = self.client.get("/api/analysis?symbol=BTCUSDT&interval=1d")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["trend"], "up")
        self.assertAlmostEqual(result["sma20"], 150.5)
        self.assertAlmostEqual(result["sma50"], 135.5)
        self.assertEqual(result["rsi14"], 100)
        self.assertLess(result["support"], result["resistance"])

    @patch.object(market_app, "_get_klines", return_value=sample_candles(30))
    def test_analysis_requires_enough_history_for_sma50(self, _get_klines):
        response = self.client.get("/api/analysis?symbol=BTCUSDT&interval=1d")
        self.assertEqual(response.status_code, 502)

    def test_rsi_handles_flat_and_falling_series(self):
        self.assertEqual(market_app._calculate_rsi([10] * 15), 50)
        self.assertEqual(market_app._calculate_rsi(list(range(30, 15, -1))), 0)

    def test_analysis_classifies_downtrend(self):
        candles = [
            {"close": float(200 - index), "low": float(199 - index), "high": float(201 - index)}
            for index in range(60)
        ]
        result = market_app._analyze_candles("BTCUSDT", "1d", candles)
        self.assertEqual(result["trend"], "down")


if __name__ == "__main__":
    unittest.main()

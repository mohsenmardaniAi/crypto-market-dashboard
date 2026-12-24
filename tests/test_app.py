import unittest
from unittest.mock import patch

import app as market_app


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

    @patch.object(market_app, "_binance_get", return_value=[[1700000000000, "1", "3", "0.5", "2"]])
    def test_chart_returns_timestamp_and_close_price(self, _binance_get):
        response = self.client.get("/api/klines?symbol=BTCUSDT&interval=1d")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [{"time": 1700000000000, "close": 2.0}])


if __name__ == "__main__":
    unittest.main()

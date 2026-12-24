import json
import os
import re
import threading
import time

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

API_BASE = os.environ.get("BINANCE_API_BASE", "https://api.binance.com/api/v3")
SYMBOLS = (
    "BTCUSDT",
    "ETHUSDT",
    "BNBUSDT",
    "SOLUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "DOGEUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "DOTUSDT",
    "TRXUSDT",
    "LTCUSDT",
)
INTERVALS = {"1h", "4h", "1d", "1w"}
_market_cache = {"expires_at": 0.0, "data": None}
_cache_lock = threading.Lock()


def _binance_get(path, params):
    response = requests.get(f"{API_BASE}/{path}", params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def _get_market_data():
    now = time.monotonic()
    with _cache_lock:
        if _market_cache["data"] is not None and now < _market_cache["expires_at"]:
            return _market_cache["data"]

        payload = _binance_get(
            "ticker/24hr",
            {"symbols": json.dumps(SYMBOLS)},
        )
        markets = [
            {
                "symbol": item["symbol"],
                "price": float(item["lastPrice"]),
                "changePercent": float(item["priceChangePercent"]),
                "high": float(item["highPrice"]),
                "low": float(item["lowPrice"]),
                "quoteVolume": float(item["quoteVolume"]),
            }
            for item in payload
            if item.get("symbol") in SYMBOLS
        ]
        _market_cache.update(expires_at=now + 15, data=markets)
        return markets


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/markets")
def markets():
    query = request.args.get("q", "").strip().upper()
    if len(query) > 20 or not re.fullmatch(r"[A-Z0-9]*", query):
        return jsonify({"error": "عبارت جست‌وجو معتبر نیست."}), 400
    try:
        data = _get_market_data()
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        app.logger.warning("Market data request failed: %s", exc)
        return jsonify({"error": "دریافت قیمت‌ها از Binance ناموفق بود. کمی بعد دوباره تلاش کنید."}), 502

    return jsonify([item for item in data if query in item["symbol"]])


@app.get("/api/klines")
def klines():
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    interval = request.args.get("interval", "1d")
    if symbol not in SYMBOLS:
        return jsonify({"error": "این رمزارز پشتیبانی نمی‌شود."}), 400
    if interval not in INTERVALS:
        return jsonify({"error": "بازهٔ زمانی معتبر نیست."}), 400

    try:
        payload = _binance_get(
            "klines",
            {"symbol": symbol, "interval": interval, "limit": 60},
        )
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.warning("Candlestick request failed: %s", exc)
        return jsonify({"error": "دریافت نمودار از Binance ناموفق بود. کمی بعد دوباره تلاش کنید."}), 502

    return jsonify(
        [
            {"time": candle[0], "close": float(candle[4])}
            for candle in payload
        ]
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)

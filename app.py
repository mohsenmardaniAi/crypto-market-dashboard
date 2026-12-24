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
_kline_cache = {}
_kline_cache_lock = threading.Lock()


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


def _get_klines(symbol, interval):
    now = time.monotonic()
    cache_key = (symbol, interval)
    with _kline_cache_lock:
        cached = _kline_cache.get(cache_key)
        if cached and now < cached["expires_at"]:
            return cached["data"]

        payload = _binance_get(
            "klines",
            {"symbol": symbol, "interval": interval, "limit": 100},
        )
        candles = [
            {
                "time": int(item[0]),
                "open": float(item[1]),
                "high": float(item[2]),
                "low": float(item[3]),
                "close": float(item[4]),
                "volume": float(item[5]),
            }
            for item in payload
        ]
        _kline_cache[cache_key] = {"expires_at": now + 60, "data": candles}
        return candles


def _moving_average(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def _calculate_rsi(values, period=14):
    if len(values) < period + 1:
        return None

    changes = [current - previous for previous, current in zip(values[-period - 1 :], values[-period:])]
    average_gain = sum(max(change, 0) for change in changes) / period
    average_loss = sum(max(-change, 0) for change in changes) / period
    if average_loss == 0:
        return 100.0 if average_gain else 50.0
    return 100 - 100 / (1 + average_gain / average_loss)


def _analyze_candles(symbol, interval, candles):
    closes = [candle["close"] for candle in candles]
    latest = closes[-1]
    sma20 = _moving_average(closes, 20)
    sma50 = _moving_average(closes, 50)
    rsi14 = _calculate_rsi(closes)
    previous = closes[-2] if len(closes) > 1 else latest
    momentum = ((latest / previous) - 1) * 100 if previous else 0.0

    if latest > sma20 and latest > sma50:
        trend, trend_label = "up", "قیمت بالاتر از میانگین‌های ۲۰ و ۵۰ کندلی است."
    elif latest < sma20 and latest < sma50:
        trend, trend_label = "down", "قیمت پایین‌تر از میانگین‌های ۲۰ و ۵۰ کندلی است."
    else:
        trend, trend_label = "mixed", "جایگاه قیمت نسبت به میانگین‌های ۲۰ و ۵۰ کندلی یکدست نیست."

    if rsi14 >= 70:
        rsi_label = "RSI در محدودهٔ بالای ۷۰ است؛ مومنتوم اخیر قوی بوده و احتمال نوسان یا اصلاح را هم در نظر بگیرید."
    elif rsi14 <= 30:
        rsi_label = "RSI زیر ۳۰ است؛ فشار فروش اخیر زیاد بوده، اما این به‌تنهایی نشانهٔ برگشت قیمت نیست."
    else:
        rsi_label = "RSI در بازهٔ میانی ۳۰ تا ۷۰ است."

    recent = candles[-20:]
    return {
        "symbol": symbol,
        "interval": interval,
        "price": latest,
        "sma20": sma20,
        "sma50": sma50,
        "rsi14": rsi14,
        "momentumPercent": momentum,
        "trend": trend,
        "trendLabel": trend_label,
        "rsiLabel": rsi_label,
        "support": min(candle["low"] for candle in recent),
        "resistance": max(candle["high"] for candle in recent),
        "insights": [
            trend_label,
            rsi_label,
            "میانگین‌ها و RSI از کندل‌های انتخاب‌شده محاسبه شده‌اند؛ از آن‌ها به‌تنهایی برای تصمیم مالی استفاده نکنید.",
        ],
    }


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
        candles = _get_klines(symbol, interval)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.warning("Candlestick request failed: %s", exc)
        return jsonify({"error": "دریافت نمودار از Binance ناموفق بود. کمی بعد دوباره تلاش کنید."}), 502

    return jsonify(candles)


@app.get("/api/analysis")
def analysis():
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    interval = request.args.get("interval", "1d")
    if symbol not in SYMBOLS:
        return jsonify({"error": "این رمزارز پشتیبانی نمی‌شود."}), 400
    if interval not in INTERVALS:
        return jsonify({"error": "بازهٔ زمانی معتبر نیست."}), 400

    try:
        candles = _get_klines(symbol, interval)
        if len(candles) < 51:
            return jsonify({"error": "برای تحلیل این بازه، دادهٔ تاریخی کافی دریافت نشد."}), 502
        return jsonify(_analyze_candles(symbol, interval, candles))
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.warning("Technical analysis request failed: %s", exc)
        return jsonify({"error": "دریافت دادهٔ تحلیل از Binance ناموفق بود. کمی بعد دوباره تلاش کنید."}), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)

"""Generate synthetic OHLCV candle CSV for smoke-testing the bot.

This is NOT real market data. Use real historical data for Phase 0 analysis.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    # fallback: IST fixed offset (+5:30) if tzdata not installed
    TZ = timezone(timedelta(hours=5, minutes=30))


def generate(path: str, symbol: str = "NIFTY", days: int = 20, start_price: float = 22000.0):
    random.seed(42)
    tz = TZ
    dt = datetime.now(tz).replace(hour=9, minute=15, second=0, microsecond=0) - timedelta(days=days)
    price = start_price
    rows = []
    for _ in range(days):
        # skip weekends
        if dt.weekday() >= 5:
            dt = (dt + timedelta(days=1)).replace(hour=9, minute=15)
            continue
        for m in range(75):  # 5-min candles ~6h15m
            ts = dt.replace(hour=9, minute=15) + timedelta(minutes=5 * m)
            drift = random.uniform(-0.0015, 0.0018)
            open_ = price
            close = max(1, price * (1 + drift))
            high = max(open_, close) * (1 + random.uniform(0, 0.001))
            low = min(open_, close) * (1 - random.uniform(0, 0.001))
            vol = random.randint(10000, 200000)
            rows.append({
                "datetime": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "open": round(open_, 2),
                "high": round(high, 2),
                "low": round(low, 2),
                "close": round(close, 2),
                "volume": vol,
            })
            price = close
        dt = (dt + timedelta(days=1)).replace(hour=9, minute=15)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["datetime","open","high","low","close","volume"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} candles to {path}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/sample_nifty_5min.csv")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--start", type=float, default=22000)
    args = ap.parse_args()
    generate(args.out, days=args.days, start_price=args.start)

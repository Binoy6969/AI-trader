"""Convert Parquet/Excel/CSV market data to the bot's CSV format.

Output columns: datetime,open,high,low,close,volume

Examples:
  python scripts/convert_to_bot_csv.py --input data/NIFTY.parquet --out data/nifty_5min.csv --timeframe 5min
  python scripts/convert_to_bot_csv.py --input data/options.xlsx --sheet Sheet1 --out data/opt.csv
  python scripts/convert_to_bot_csv.py --input data/raw.csv --datetime-col date --symbol NIFTY24JAN21000CE --out data/ce.csv

Notes:
- For options-buying backtests, use actual option premium candles (CE/PE), not underlying index candles.
- This script does not modify the input file.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


DT_CANDIDATES = ["datetime", "timestamp", "date", "time", "dt", "Datetime", "Date", "Time"]
COL_ALIASES = {
    "open": ["open", "Open", "o", "OPEN"],
    "high": ["high", "High", "h", "HIGH"],
    "low": ["low", "Low", "l", "LOW"],
    "close": ["close", "Close", "c", "CLOSE", "ltp", "last", "Last"],
    "volume": ["volume", "Volume", "v", "VOL", "qty", "quantity", "traded_qty"],
}


def _pick(cols: list[str], candidates: list[str], explicit: str | None = None) -> str | None:
    if explicit:
        if explicit in cols:
            return explicit
        raise ValueError(f"Column '{explicit}' not found. Available: {cols[:30]}")
    lower = {c.lower(): c for c in cols}
    for cand in candidates:
        if cand in cols:
            return cand
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def load_input(path: str, sheet: str | None = None) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    suf = p.suffix.lower()
    if suf == ".parquet":
        return pd.read_parquet(p)
    if suf in {".xlsx", ".xls"}:
        return pd.read_excel(p, sheet_name=sheet if sheet is not None else 0)
    if suf == ".csv":
        return pd.read_csv(p)
    raise ValueError(f"Unsupported input format: {suf} (use .parquet/.xlsx/.xls/.csv)")


def convert(
    df: pd.DataFrame,
    *,
    datetime_col: str | None = None,
    symbol: str | None = None,
    symbol_col: str | None = None,
    timeframe: str | None = None,
    session_start: str | None = None,
    session_end: str | None = None,
    tz: str = "Asia/Kolkata",
) -> pd.DataFrame:
    cols = df.columns.tolist()

    dt_col = _pick(cols, DT_CANDIDATES, datetime_col)
    if not dt_col:
        raise ValueError(f"No datetime column found. Pass --datetime-col. Columns: {cols[:30]}")

    # optional symbol filter
    sym_col = _pick(cols, ["symbol", "tradingsymbol", "instrument", "ticker", "Symbol"], symbol_col)
    if symbol and sym_col:
        df = df[df[sym_col].astype(str) == str(symbol)].copy()
    elif symbol and not sym_col:
        print(f"Warning: --symbol given but no symbol column found; ignoring filter.")

    out = pd.DataFrame()
    out["datetime"] = pd.to_datetime(df[dt_col], errors="coerce")
    # keep only datetime column in out to avoid overlap issues

    # normalize tz
    if out["datetime"].dt.tz is None:
        try:
            out["datetime"] = out["datetime"].dt.tz_localize(tz)
        except Exception:
            pass
    else:
        try:
            out["datetime"] = out["datetime"].dt.tz_convert(tz)
        except Exception:
            pass

    def get(name: str, required: bool = True):
        c = _pick(cols, COL_ALIASES[name])
        if not c:
            if required:
                raise ValueError(f"Missing required column for '{name}'. Columns: {cols[:30]}")
            return None
        return pd.to_numeric(df[c], errors="coerce").reset_index(drop=True)

    res = pd.DataFrame({
        "datetime": out["datetime"].reset_index(drop=True),
        "open": get("open"),
        "high": get("high"),
        "low": get("low"),
        "close": get("close"),
    })
    vol = get("volume", required=False)
    res["volume"] = vol if vol is not None else 0

    res = res.dropna(subset=["datetime", "open", "high", "low", "close"]).sort_values("datetime")

    # session filter
    if session_start or session_end:
        s = session_start or "00:00"
        e = session_end or "23:59"
        tmp = res.set_index("datetime")
        try:
            res = tmp.between_time(s, e).reset_index()
        except Exception:
            res = tmp.reset_index()

    # resample
    if timeframe:
        r = res.set_index("datetime")
        agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
        res = r.resample(timeframe).agg(agg).dropna(subset=["open", "high", "low", "close"]).reset_index()

    # format datetime as naive/local string for bot CSV loader
    res["datetime"] = res["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return res[["datetime", "open", "high", "low", "close", "volume"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Input file (.parquet/.xlsx/.xls/.csv)")
    ap.add_argument("--out", required=True, help="Output CSV path")
    ap.add_argument("--sheet", help="Excel sheet name (optional)")
    ap.add_argument("--datetime-col", help="Datetime column name (auto-detected if omitted)")
    ap.add_argument("--symbol", help="Filter to this symbol/instrument value")
    ap.add_argument("--symbol-col", help="Symbol column name (auto-detected)")
    ap.add_argument("--timeframe", help="Resample timeframe, e.g. 1min, 5min, 15min")
    ap.add_argument("--session-start", help="Session start HH:MM (e.g. 09:15)")
    ap.add_argument("--session-end", help="Session end HH:MM (e.g. 15:30)")
    ap.add_argument("--tz", default="Asia/Kolkata")
    args = ap.parse_args()

    df = load_input(args.input, sheet=args.sheet)
    print(f"Loaded {len(df)} rows, columns={list(df.columns)[:12]}")
    out = convert(
        df,
        datetime_col=args.datetime_col,
        symbol=args.symbol,
        symbol_col=args.symbol_col,
        timeframe=args.timeframe,
        session_start=args.session_start,
        session_end=args.session_end,
        tz=args.tz,
    )
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)
    print(f"Wrote {len(out)} rows -> {args.out}")
    print(out.head().to_string(index=False))


if __name__ == "__main__":
    main()

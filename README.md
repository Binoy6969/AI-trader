# NSE Options Algo Bot (India) — CE/PE Buying (Paper + Live)

A modular, config-driven **intraday options-buying** algo bot for the Indian NSE market (indices + liquid F&O stocks). It uses indicator confluence, % based SL/TP with trailing, and strict risk controls.

> **Important:** This project is for educational/technical use. **Not financial advice.** Options buying is risky (theta decay, slippage, gaps). Test thoroughly in paper mode before any live use.

## What it does
- **Instruments:** NSE Index options (NIFTY/BANKNIFTY/FINNIFTY/SENSEX) + liquid F&O stock options (configurable).
- **Direction:** **CE/PE buying only** (no option selling).
- **Signal engine (confluence):** EMA(9/21/50) + VWAP, RSI(14), ADX(14) strength filter, MACD(12,26,9), Bollinger(20,2), Supertrend(10,3), plus India VIX / liquidity filters. Entry requires **N-of-5 confirmations** on candle close.
- **Risk:** position sizing by risk-per-trade, max trades/day, daily max loss kill switch, daily profit lock.
- **SL/TP:** % of premium SL/TP (backtest-optimized), TP1/TP2 partial booking, breakeven move, trailing SL, mandatory square-off.
- **Modes:** `paper` (default) and `live` (safety-gated).
- **Broker-agnostic:** Paper broker included. Broker adapters present: Zerodha, Dhan, Angel One, Groww, INDmoney.
  - **Fully usable now:** `paper`
  - **API skeletons (require API creds + instrument/data-feed wiring):** `zerodha`, `dhan`, `angelone`
  - **Best-effort placeholders (official/public trading API wiring required):** `groww`, `indmoney`

## Folder structure
```text
nse-options-algo-bot/
  config/config.yaml          # all parameters (capital, SL/TP, indicators, broker)
  .env.example                # API keys / mode env vars
  run_backtest.py             # backtest runner (CSV candles)
  run_paper.py                # paper runner (simulated from CSV)
  run_live.py                 # live runner (safety-gated, needs real data feed wiring)
  src/
    utils.py
    data/                     # candle loading
    indicators/               # EMA/RSI/ADX/MACD/ATR/VWAP/BB/Supertrend
    strategy/                 # confluence signal engine
    risk/                     # sizing + daily limits/kill switch
    broker/                   # paper + zerodha + factory
    execution/                # SL/TP/trailing trade manager
    backtest/                 # backtester + report
    alerts/                   # console/telegram alerts
  data/                       # put CSV historical data here
  logs/                       # runtime logs
  reports/                    # backtest outputs
```

## Setup
```bash
cd nse-options-algo-bot
python3 -m venv .venv
source .venv/bin/activate   # (Linux/macOS)  Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

## Configure (custom capital & risk)
Edit `config/config.yaml`:
- `capital.allocated`: **set your custom amount** (INR). There is no bot-enforced minimum; set what you can afford to risk.
- `capital.risk_per_trade_pct` / `capital.daily_max_loss_pct` / `max_trades_per_day`
- `exit.sl_pct`, `exit.tp1_pct`, `exit.tp2_pct`, trailing settings
- `broker.name` and broker order type

You can also override capital via env var:
```bash
export CAPITAL_AMOUNT=25000
```

## Run backtest (Phase 0 - use previous years data)
Prepare CSV with columns: `datetime,open,high,low,close,volume` (1-min or 5-min candles).
```bash
python run_backtest.py --config config/config.yaml --data data/your_data.csv --symbol NIFTY
```
Outputs: `reports/backtest_report_<SYMBOL>.json` and `reports/backtest_trades_<SYMBOL>.csv`.

**Phase 0 recommendation:** test 2–5 years of data across NIFTY/BANKNIFTY and liquid F&O stocks, compare SL/TP % and indicator thresholds, then lock the best config (net P&L after costs, profit factor, max drawdown, expectancy, regime stability).

## Run paper mode
```bash
python run_paper.py --config config/config.yaml --data data/your_data.csv --symbol NIFTY
```

## Run live mode (REAL ORDERS — gated)
Live mode is blocked unless all safety gates are set:
```bash
export BOT_MODE=live
export LIVE_CONFIRM=YES_I_UNDERSTAND_LIVE_TRADING
export BROKER=zerodha
# also set broker API keys in .env
python run_live.py --config config/config.yaml
```
`run_live.py` contains a safe placeholder loop — you must wire a real broker data feed (LTP/candles/option chain) before using it live.

## Broker/API support (honest)
- `paper`: works for simulation/backtests.
- `zerodha` / `dhan` / `angelone`: adapter skeletons added (auth/order/positions/square-off basics mapped), but you must install broker SDK, set env keys, and wire instrument tokens/security IDs + candle/LTP/option-chain feeds.
- `groww` / `indmoney`: added as adapters but **not end-to-end tradable** here because official/public retail trading API + stable Python SDK/integration details are not wired; they require official API access and method mapping.
- `run_live.py` is still a safety-gated placeholder; real live loop needs broker data feed + order mapping.

## Safety / go-live checklist
- [ ] Backtest on 2–5 years of data (indices + stocks), include charges/slippage.
- [ ] Paper trade for multiple sessions; verify SL/TP/trailing/square-off.
- [ ] Set `CAPITAL_AMOUNT` / config capital to an amount you can afford to lose.
- [ ] Confirm `daily_max_loss_pct` kill switch and manual kill switch work.
- [ ] Verify broker API credentials, order types (SL-M/SL-L), and lot sizes.
- [ ] Keep `PAPER_TRADING=true` default; enable live only with explicit confirmation.
- [ ] Never hardcode secrets; use `.env`.
- [ ] Monitor logs/alerts; have a manual broker app fallback.

## Notes
- This is a reference implementation. The Zerodha adapter is a skeleton and Dhan/Angel/Fyers adapters need to be implemented in `src/broker/`.
- For real option trading you must map underlying signals to the correct option symbol/strike/expiry and use broker option-chain/LTP feeds.
- Backtest uses candle-close premium proxy; real option premium behavior differs (IV, theta, spreads). Validate with real option historical data where possible.

## Data sources (GitHub) for backtesting
Useful GitHub sources for NSE/options data or pipelines (download separately; check license/size):
- https://github.com/rajmaurya0904/bhav (NSE options backtesting engine + data workflow)
- https://github.com/QuantDev-stack/OptionVault (large Indian market dataset incl. options)
- https://github.com/darshkale/nse-options-data-pipeline (NSE options data download/enrichment pipeline)
- https://github.com/VaibhavYDev/NSE-Options-Backtester
- https://github.com/vikassharma545/PgcBacktest

## Convert data for this bot
This bot expects CSV columns: `datetime,open,high,low,close,volume`.
Use the converter (does not modify input):
```bash
python scripts/convert_to_bot_csv.py --input NIFTY.parquet --out data/nifty_5min.csv --timeframe 5min --session-start 09:15 --session-end 15:30
python run_backtest.py --config config/config.yaml --data data/nifty_5min.csv --symbol NIFTY
```
For options-buying accuracy, convert **actual CE/PE option premium candles**, not underlying index candles.

# Strategy Logic (Plain Language)

## Goal
Intraday **options buying only** (CE/PE) on NSE indices and liquid F&O stocks. Capture momentum moves; avoid choppy/theta-decay conditions.

## Instrument selection
- Indices: NIFTY, BANKNIFTY, FINNIFTY, SENSEX (pick best 1–2 by liquidity/backtest).
- Stocks: top liquid NSE F&O stocks (high OI/volume, tight spreads) selected by Phase 0 analysis.
- Option: ATM or 1-strike ITM, weekly expiry preferred (configurable), minimum OI/volume required.

## Entry (confluence)
Enter only on **candle close** (5-min/15-min) when at least **3 of 5** confirmations align:

1. **Trend (EMA + VWAP):** CE when EMA9>EMA21>EMA50 and price above VWAP/EMA21; PE when EMA9<EMA21<EMA50 and price below VWAP/EMA21.
2. **Momentum (RSI 14):** CE when RSI 55–70; PE when RSI 30–45.
3. **Strength (ADX 14):** ADX >= 20/25 required (hard filter). +DI>-DI for CE, -DI>+DI for PE.
4. **Trigger (MACD 12,26,9):** CE when MACD above signal & histogram rising; PE when below & falling.
5. **Breakout/confirm (Supertrend 10,3 / BB 20,2):** Supertrend direction matches and price on correct side of BB mid.

**Vetoes:** ADX below threshold, VWAP/EMA conflict, RSI no-momentum zone, illiquid strike, VIX out of range, RR < 1.5, or risk limits hit.

## SL / TP / Trailing (default starting values; finalize by backtest)
- **SL:** 25% of option premium (configurable 20–30%). Hard cap = min(1% capital, SL amount). No widening SL.
- **TP1:** +30% premium (RR ~1:1+). Book 50%, move SL to breakeven + buffer.
- **TP2:** +50% premium. Book 50% of remaining.
- **Runner:** trail remaining qty.
- **Trailing (after TP1):** fixed points / fixed % / ATR / Supertrend / swing (configurable). Example: trail by 10 points per 10-point move.
- **Exit also on:** trailing SL hit, signal reversal, ADX chop, max time in trade, or 3:15 PM IST square-off.
- **Same-candle ambiguity:** backtest treats as SL (conservative); live uses actual broker order status.

## Risk
- Risk per trade: 1% of capital (custom capital amount supported).
- Daily max loss: 2.5% (kill switch). Daily profit lock: 4%.
- Max trades/day: 3. Max concurrent: 1.
- Position size = risk budget / SL distance per unit, rounded down to lot size.
- No averaging down / no martingale.

## Phase 0 (must do before live)
Backtest 2–5 years of data for indices/stocks. Compare SL/TP % and indicator params. Select final defaults by net P&L after costs, profit factor, max drawdown, expectancy, and regime stability.

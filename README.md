# Cakra Steady Week — predicted-stocks-week-01

Live US equities paper-trading bot for make.fun `predicted-stocks-week-01`
(Witnessed Ghost League, five NYSE sessions: Dec 23, 24, 28, 29, 30 2026),
ranked by annualized MPPM(gamma = 10).

## Strategy

Gamma = 10 penalizes variance steeply, so the book is a diversified,
moderate-exposure ETF basket instead of concentrated bets:

- Target weights (fraction of equity, ~55% invested before guards):
  SPY 18%, QQQ 12%, DIA 10%, XLP 7.5%, XLV 7.5%.
- Per-symbol 20-day trend guard: below the 20-day SMA the target halves.
- Equity drawdown guard: halve targets beyond 1.2% drawdown from peak,
  flatten and halt for the day beyond 2%.
- Staged initial build (55% of target, then full target 20+ minutes later)
  so day one produces at least 10 fills without churn.
- Rebalance only when the gap exceeds max($750, 0.75% of equity).
- Flatten on the final session (Dec 30) from 15:30 ET.
- Prices from Yahoo Finance daily chart (predicted.gg serves no quotes);
  positions/equity reconciled from predicted.gg before every order.
- Every race order tagged `client_order_id = mf1.<commit8>.<n>` with a
  persisted sequence; accepted is never assumed filled — fills are read
  back from positions/orders.

## Layout

- `main.py` — sandbox entrypoint, copies `PREDICTED.json` to `/output/`.
- `PREDICTED.json` — bind-by-receipt file for the fresh predicted.gg agent.
- `python/bot.py` — live bot (stdlib only). Env: `CT_API_KEY`,
  `RACE_COMMIT8`, optional `PREDICTED_API_URL`, `BOT_STATE_PATH`, `POLL_SEC`.
- `python/bind.py` — bind helper used to produce `PREDICTED.json`.

No secrets are committed; the grading sandbox runs offline with
`env_secrets: false`.

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/karmilanerila/predicted-stocks-week01-cakra-steady/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/karmilanerila/predicted-stocks-week01-cakra-steady/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Bounty: https://make.fun/bounty/predicted-stocks-week-01

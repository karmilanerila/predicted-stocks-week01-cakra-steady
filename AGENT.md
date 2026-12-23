# AGENT.md — predicted-stocks-week-01

- Sandbox entrypoint `main.py` only copies `PREDICTED.json` to `/output/`.
- Live bot `python/bot.py` runs outside the sandbox against predicted.gg
  with `CT_API_KEY` and `RACE_COMMIT8` from the local environment.
- Never commit API keys or secrets.
- Race orders: `asset_class: "stock"`, `time_in_force: "day"`,
  `client_order_id = mf1.<commit8>.<n>`, >=10 window fills, >=80% tagged.
- Objective: maximize annualized MPPM(gamma=10), minimize max drawdown.

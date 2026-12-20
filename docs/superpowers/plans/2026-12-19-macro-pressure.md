# Daily macro-pressure watch

- Add a small stdlib evaluator (macro_pressure.py) with fixture tests: calendar alignment, two distinct dates, pressure/relief transitions, stale/missing feeds, and redacted public state. No change to scoring or strategy.
- Run the evaluator in a scheduled InvestorAce GitHub Actions workflow. Persist only the dated public state to a separate data branch; no raw ICE values/deltas in logs or Git. Retain the last event across outages; mark the current reading unavailable until verified. Do not schedule a second calculation in Tradingdesk.
- Publish a DE/EN/ES card on the InvestorAce Market Monitor. Tradingdesk independently renders the same JSON from its market tab. Both expire a stale reading in the browser. Do not emit GitHub issues, mail, or trades. Private ChatGPT alerts remain independent.
- Verify fixtures, site integration and GitHub changes separately. After merging, check the first default-branch run and both live cards; a PR alone cannot start the schedule.

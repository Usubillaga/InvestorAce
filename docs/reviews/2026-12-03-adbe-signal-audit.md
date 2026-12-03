# Adobe: automatic Buy vs. independently valued Hold Positive

Audit cutoff: 2026-12-03 UTC. Committed report generation
`20261202T235340813164-912f69cf4d4b4ed89d93591accde6f50`; Nasdaq close
2026-12-02, $222.81. This is a replay, not an investment approval.

| Result | Amount / status |
|---|---:|
| Opportunity v18.1 | Buy, 8.3061332139 / 10 |
| Legacy composite (not the same rubric) | 8.50, Strong Buy model band |
| Analyst-approved rating / portfolio eligibility | None / no |
| Automatic model ceiling for Buy or better | $365.74 |
| Automatic model ceiling for Strong Buy | $188.01 |
| Reported cash flow from operations / capex / stock-based compensation (TTM) | $10.806bn / $0.214bn / $2.071bn |
| Valuation cash flow (before acquisitions) | $8.521bn |
| Shares outstanding per issuer, 18 Sep | 389.2m |
| InvestorAce NGV / reverse-DCF implied growth | $188.68 / 0.97% |
| InvestorAce displayed DCF (not the score) | $390.01, 15% five-year growth, 11.60% equity rate, 2% terminal |
| Same model DCF rate/input, changing **only** five-year growth to 0% | $214.00 |
| Independent card base DCF | $241.42, 0% five-year growth, 10.5% equity rate, 2% terminal |
| Independent card Buy or better | $205, 15% below scenario base rounded down |

The annual reported FCF growth feeding the 15% scenario cap is +25.14%,
FY25 vs FY24, before stock compensation. It is not a forecast of the growth
of sustainable FCF after stock compensation. The independent $241.42 is
also a scenario, not a verified value. Semrush integration, working capital,
AI competition and paid adoption remain material. The archived dynamic
inputs use a month-end alias (Aug 31 vs issuer Aug 28) and did not store
a publication date or dated share provenance, although the numerators
and the 389.2m denominator used here reconcile to the linked reports.

Quality contributes 4.02 score points. Valuation contributes 2.2967 points
(FCF yield 0.7435, P/E 0.9024, reverse DCF 0.6508), regime 0.8295, growth
0.70 and shareholder returns/dilution 0.46. No value-trap cap was binding.
A valuation FCF shock, with earnings and non-cash assumptions fixed, returned
Buy at -20% (7.98), -30% (7.79) and -50% (7.35). This is a sensitivity, not
evidence of a robust expected return: a deterioration in operations can
change several inputs jointly. Model ceilings are score boundaries, not
purchase prices with a margin of safety.

## Scope and corrected findings

- Replayed all 158 opportunity labels and scores from the hash-verified input
  packet; no label mismatches and no score discrepancy above 1e-10.
- All 18 Buy/Strong Buy automatic signals in this generation were unapproved
  for new entry. That is by design, not missing portfolio orders.
- The scanner detail header previously highlighted the legacy Strong Buy band
  above the current Adobe opportunity Buy. It now leads with the current
  automatic label and separately shows the lack of approved entry.
- Adobe's previous note cited the old fixed 7.88 score. The replacement is
  dated and records the sources, scenarios and open normalization objection.
- 44 persisted threshold values rounded upward when rendered to cents. A
  ceiling rendered with a ≤ sign must not round up. Display now floors to
  cents; input and full-precision boundaries are unchanged.
- JavaScript projection now clears stale threshold fields immediately, just
  as Python already did. No changes to the existing 96-hour age rule, scores,
  portfolio rules, archived data or the pending cyclical shadow-score PR.
- This is not a full data-quality audit of every market candidate outside the
  InvestorAce universe or a backtest validating the opportunity score.

Primary sources: [Q3 FY26 10-Q](https://www.sec.gov/Archives/edgar/data/796343/000079634326000156/adbe-20260828.htm)
and [Q4 FY25 release](https://www.sec.gov/Archives/edgar/data/796343/000079634325000135/adbeex991q425.htm).
Current TTM cash bridge uses nine-month FY26 plus standalone Q4 FY25.

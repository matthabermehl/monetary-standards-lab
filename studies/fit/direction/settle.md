# Did rates surprise survey respondents or futures holders?

The January 2, 2027 run recorded six future [survey](https://www.bankofcanada.ca/2026/11/market-participants-survey-third-quarter-of-2026/) targets and three December 31 futures quotes. **No forward outcome has matured.** The October and December decisions were already public and are excluded. The January survey median is 2.50% for the [January 27 decision](https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/). January COA implied 2.780% for compounded overnight funding with zero reported volume. These numbers cover different rates and time intervals. Their spread cannot measure a policy surprise.

## What qualifies for a score?

1. Save the first fresh observation for each survey issue or exchange session and target month before fetching outcomes. Record both source retrieval and ledger capture times. Later edits to the same issue or session cannot change its forecast. Each new session has its own record. Multiple quotes and surveys can share an outcome and their errors are dependent.
2. Compare each survey median with the announced overnight target, including holds. Require a unique decision in that month, matching publication date and rate in both the Bank table and the dated announcement. The ledger must predate the announcement in Toronto calendar days. A daily series of rate changes would miss holds.
3. Compare COA with annualized compounded [CORRA](https://www.bankofcanada.ca/rates/interest-rates/corra/). Require capture before the first index business day in the reference month. Eligibility can remain provisional over a holiday. The first index date of the following month must match the quoted expiry. Divide the closing index by the opening index, subtract one and multiply by 36,500 divided by calendar days. Cross-check daily changes against fixings as in the [historical analysis](../pulse/pricing.md). This measures realized funding cost. Exchange cash settlement can differ.
4. A positive surprise means the outcome exceeded the forecast. Multiply the percentage point difference by 100 for basis points. Settle once on verified data. Retain skipped records with reasons, including expiry mismatches and missing outcomes overtaken by later observations. Only settled records enter prospective comparisons.

The Bank’s rolling table yielded 12 verified decisions through December 9, 2026, including the [September hold](https://www.bankofcanada.ca/2026/09/fad-press-release-2026-09-02/). The index through December 31 yielded 16 complete months through November. These historical checks are separate from forward scores.

## Reproduce

Run from the project root with a persistent private directory outside the checkout. Reuse the same directory to retain capture times and results.

```sh
python -m unittest studies.fit.direction.test_settle
python - "$dest" <<'PY'
from pathlib import Path
import sys
from studies.fit.direction import sources, settle
root = Path(sys.argv[1])
print(settle.refresh(root/'settle', sources.refresh(root/'sources'))['counts'])
PY
```

Inspect `settle/report.json` for source and outcome IDs, dates and per-record dispositions. Archived inputs and hashes live under the respective source directories. An unchanged policy table reuses verified announcements. The index request covers 550 days. Failed or stale feeds retain the prior snapshot and suspend grading for that feed. Checks within an hour reuse cached results. Pass `offline=True` to both calls to inspect existing records without registering or grading. This is an observation ledger, with no changes to the annual forecast.

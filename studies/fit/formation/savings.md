# Household deposit composition and term renewal

The [continuity evidence](../continuity/savings.md) measures Canadian chartered-bank personal deposits against nominal household final consumption expenditure over 68 quarters from 1997 Q1 to 2013 Q4. The median term share is 56.63%. Chequable deposits cover 0.624 quarters of spending. Chequable and notice deposits together cover 1.055 quarters, term deposits 1.421 quarters, and total personal deposits 2.443 quarters. These are separate medians of quarterly ratios. The component medians can therefore differ from the median total. Household consumption includes imputed expenditure. The banking data give sector totals and provide no household-level liquidity needs, term maturity schedule or renewal choices.

The alternative uses the measured term share as a ceiling and the measured **chequable** coverage as protection for purchases when opening or renewing a term deposit. Both values use the personal deposit series in the continuity capture. Notice deposits remain available for purchases within the model. For each spending bucket, reference quarterly spending remains 18% or 40% of nominal potential. Given that reference spending `S` and the bucket's own settled deposits `D`, its term target is `min(floor(term_share × D), max(0, D − ceil(chequable_coverage × S)))`. If existing terms exceed the target after purchases, they continue to mature on schedule and the household makes no additional term deposit that quarter.

At the opening, the model inherits household balances from its existing bank book. Reclassifying them by relative share leaves the overall coverage gap visible. The frozen uniform Continuity opening illustrates the trade-off using each system's opening deposits and the same nominal purchases.

| Opening deposit measure | Historical median | Existing control | Renewal alternative |
| --- | ---: | ---: | ---: |
| Total deposits, quarters of spending | 2.443 | 1.361 | 1.361 |
| Accessible deposits, quarters of spending | 1.055 | 1.055 | 0.666 |
| Term deposits, quarters of spending | 1.421 | 0.306 | 0.695 |
| Term share | 56.63% | 22.51% | 51.05% |

The alternative leaves a total gap of 1.082 quarters of spending. It shifts some of the inherited gap to accessible deposits as the term share moves closer to the historical median. The model would need another economic source of household deposits or a different spending perimeter to close the overall coverage gap. The existing bank and household accounts supply no funds for such a change here. During a run, use `coverage` with the actual closing household deposits, locked balances and same-quarter nominal household purchases. The diagnostic returns modeled values, the historical medians and signed model-minus-historical gaps. Ratios with a zero denominator are undefined.

The opening classification uses the existing four-way stagger in integer ticks. At the start of each quarter, the due tranche becomes accessible. Wages and bank distributions less tax determine net cash flows before purchases. Purchases can use matured principal. Firm dividends arrive at close. The household may use an amount up to matured principal plus positive net cash flow after purchases and the closing dividend to fill remaining room below its term target. The target uses the actual closing deposit balance, so the amount renewed falls when purchases use cash needed for the purchase buffer. Any tranche renewed at close falls due four quarters later. No term interest, fees, or early withdrawal are modeled. Voluntary renewal, the four-quarter schedule and the assumption that only mature principal and fresh savings may fund terms after opening are modeling choices. The comparator retains the observed nonterm coverage floor and allows only fresh savings at close.

The bank ledger records the same kinds of payments in both cases. Closing household deposits equal opening deposits plus net cash flows and dividends less purchases. Maturity and renewal only change the partition of the household deposit. The rules can change subsequent orders, purchases and deposits through the usual transactions. In the constant-balance synthetic test, the four tranches keep renewing over 68 quarters while the control's existing terms run off after four. A purchase shock can still reduce renewal to zero. Neither result establishes how long restrictions persist on the historical training path.

Run from the checkout root using an existing capture outside Git.

```sh
../.venv/bin/python -B -m studies.fit.continuity.savings ../continuity-inputs/savings --offline
../.venv/bin/python -B -m unittest studies.fit.formation.test_savings studies.fit.continuity.test_savings studies.fit.renewal.test_household -v
```

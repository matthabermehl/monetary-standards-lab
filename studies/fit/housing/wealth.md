# Housing, mortgage debt and the distribution of wealth

**In the uniform comparison the lower group holds a similar gross share of assets in both economies. The debt against those assets accounts for the difference in net wealth.** The experiment assumes that the higher group owns all units of the mortgage fund. The fund and the borrowers hold opposite claims on each other. The groups are fixed at opening.

## What changes on the balance sheet?

For each completed history at 2019 Q3, divide the lower group's balances by total resident net wealth in this model. Then average the 128 ratios. The denominator includes both groups' resident deposits and completed housing. The fund asset and the mortgage liability cancel. All three cases below have no closing mortgage arrears. Rounding can affect the last digit.

| Uniform shocks | Lower group's deposits and gross housing | Less mortgage principal | Lower group's net share |
|---|---:|---:|---:|
| Fiat | 43.69% | 9.16% | 34.54% |
| Bitcoin | 45.62% | 41.59% | 4.02% |
| Bitcoin with the fiat expectations anchor | 51.69% | 25.87% | 25.82% |

The primary Bitcoin replay assumes a persistent −2% inflation anchor. The common-anchor experiment sets this to +2% and leaves the fixed base in place. The difference in wealth shares is highly sensitive to that assumption. The experiments also omit business equity, pensions and other assets and use a representative mortgage for an entire income group. These shares cannot represent Canadian inequality.

When the fund can still originate purchase loans but cannot lend against accumulated equity, the lower group's uniform Bitcoin wealth share rises from 4.02% to 13.41%. Removing new purchase loans as well gives 14.34%. The corresponding fiat figures are 34.54%, 34.94% and 34.49%. Turning off equity withdrawals changes both the borrowers' access to liquidity and their eventual debt burden.

A home can gain value relative to consumption while falling in the unit in which its mortgage is due. Under uniform Bitcoin draws, average nominal home prices fall about 20% from 2014 Q4 to 2019 Q3. A fixed cash balance buys 28% more of the consumption basket. Homes gain about 2.17% relative to that basket. The loan balance remains denominated in money. Existing loans can exceed the 80% limit applied at origination.

In uniform world 143056 the lower group's mortgage principal relative to its gross housing mark starts at 64.82% in both systems. At 2014 Q4 it is 26.94% in fiat and 84.38% in Bitcoin. It ends at 22.01% and 92.04%, respectively. The group ends with 47.19% and 47.98% of lots. The paths differ in earlier equity withdrawals as well as prices. A deflating domestic price level, new borrowing and the distribution of the lender claims all matter.

## Reproduce the decomposition

Use the path archive from the [main replay](methods.md#reproduction). Each row represents a completed arm or records a failure. The calculation checks for arrears before treating principal as the whole claim.

```sh
python3 -B - "$scratch/housing-worlds.jsonl" <<'PY'
import json, sys
from statistics import fmean

cases = {("housing", "F"): {}, ("housing", "B"): {}, ("common_prior", "B"): {}}
with open(sys.argv[1]) as stream:
    for line in stream:
        r = json.loads(line)
        key = (r["scenario"], r.get("arm"))
        if key in cases and r["law"] == "uniform" and r["window"] == "development":
            m = r["metrics"]
            assert not m["mortgage_arrears_end"]
            total = m["low_net_wealth"] + m["high_net_wealth"]
            debt = 100 * m["mortgage_principal_end"] / total
            net = 100 * m["low_net_wealth"] / total
            cases[key][r["world"]] = (net+debt, debt, net)
for key, rows in cases.items():
    assert rows.keys() == set(range(143001, 143129))
    print(key, [round(fmean(column), 3) for column in zip(*rows.values())])
PY
```

[Canadian reference measures](distribution.md) · [Mortgage funding](mortgage.md) · [Report](report.json)

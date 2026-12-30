# Where the 2015–16 investment decline goes

The simulated economy reproduces the direction of Canada's first-year decline. It rebounds in the second year. The deepest two-year losses in the 128 main fiat paths under each shock law are 5.48% and 7.14%. Canada recorded a 10.84% decline. Sample extremes from an unsuccessful fit give no bound on the losses a model could produce.

## Buyers

The [opening comparison](opening.md) changes the supplier network that remains available in 2014. Holding the uniform parameters and random inputs fixed, aggregate investment per worker rises 1.24% with eight survivors and 5.50% with all ten firms under the payroll alternative. Restoring the old replacement schedule or the old supplier response separately changes the result by less than 0.2 percentage points in either shock law.

| Change in investment per worker from 2014 to 2016 | Uniform | Downturn |
|---|---:|---:|
| Full revision | +1.24% | +0.57% |
| Previous opening, new rules | +5.16% | +5.48% |
| Previous replacement rule | +1.08% | +0.53% |
| Previous expansion exposure | +1.28% | +0.62% |
| Remove asset-specific demand | +1.27% | +0.57% |
| Previous term-deposit treatment throughout | −1.02% | −0.30% |
| Canadian broad measure | −10.84% | −10.84% |

Extraction firms install 38.57% fewer lots in 2016 than in 2014 in the uniform run, compared with 49.10% less real Canadian extraction investment. These are aggregate buyer changes. The model's extraction share of 2014 investment is only 5.82% after the early supplier failures. Extraction alone cannot drive the required aggregate decline at this starting share. With payroll-based opening cash the share is 18.59% and the simulated decline is 10.59%. The empirical industry measure covers nonresidential investment. The broad comparison also includes housing, government and nonprofit spending. [Definitions and coverage](../continuity/assets.md)

Here is the quantity ledger in the main uniform fiat histories. Each entry is the mean annual sum of physical lots across worlds, rounded individually. A supplier in this table is a non-extraction firm with positive opening sales to extraction buyers. Its own capital purchases are counted in that group. The two failed firms stay in the original group.

| Buyer | 2014 replacement | 2014 expansion | 2015 replacement | 2015 expansion | 2016 replacement | 2016 expansion |
|---|---:|---:|---:|---:|---:|---:|
| Extraction | 22,389 | 0 | 15,783 | 0 | 13,751 | 0 |
| Exposed suppliers | 336,663 | 1,296 | 334,882 | 2,419 | 348,308 | 8,239 |
| Other buyers | 24,581 | 0 | 24,715 | 0 | 24,115 | 0 |

Exposed buyers increase both replacement and expansion in the second year. Installation goes to outstanding wear first, so expansion can be zero even when firms propose it. The missed maintenance stock at the end of 2019 Q3 averages 3.77 million lots under the revenue opening and about 39,788 with the payroll opening. The [supplier check](routing.md) traces how much funded investment can actually be delivered.

## What are buyers trying to install?

Relative to the Canadian series, simulated structures and equipment spending moves in the wrong direction. The five lagged demand responses explain only 1.7% to 14.4% of the variation in the corresponding training regressions. Their influence is restricted to positive fresh expansion and the allocation of actual deliveries. Replacements dominate this experiment. The sector mix and the common investment good constrain the changes that the [asset calculation](assets.md) can represent.

| Real change per worker, 2014–16 | Canada | Uniform | Downturn |
|---|---:|---:|---:|
| Residential | +6.47% | +0.24% | −0.48% |
| Business structures and equipment | −23.25% | +2.61% | +1.98% |
| Business intellectual property | −14.19% | −0.70% | −1.38% |
| Government | +0.01% | −0.04% | −0.69% |
| Nonprofit institutions serving households | −34.00% | −10.84% | −12.15% |

The model allocates one physical stock at one price. These results therefore concern intended uses. A distinct housing market, government budget for investment or equipment-specific depreciation schedule would require additional structure. The observed chained series need not add exactly.

## Checks on frequency and denominator

In the main case all 128 fiat histories under each law have a positive 2014 investment base. The two-year change is negative in 42 uniform and 58 downturn histories. Both individual years have negative changes in only 3 uniform and 4 downturn histories. The main annual averages are −2.55% and +3.90% under uniform shocks and −2.99% and +3.68% under downturn shocks. Percentage changes here are averaged across worlds. Compounding two means can differ from averaging the compounded changes.

The historical broad change is −10.75% using the model's lagged worker denominator instead of −10.84% using contemporaneous employment. The earlier narrow nonresidential change is −18.58%. Switching the denominator or scope cannot repair the positive mean simulated change.

Recount the annual declines after the [replay](methods.md#reproduce).

```sh
python3 -B - "$scratch/formation-worlds.jsonl" <<'PY'
import json, sys
groups = {"uniform": [], "downturn": []}
with open(sys.argv[1]) as source:
    for line in source:
        row = json.loads(line)
        if (row['scenario'], row['window'], row.get('arm')) == ('formation', 'development', 'F'):
            groups[row['law']].append(row['metrics'])
for law, rows in groups.items():
    assert len(rows) == 128 and all(r['I_2014_16'] is not None for r in rows)
    print(law, sum(r['I_2014_16'] < 0 for r in rows),
          sum(r['I_2015'] < 0 and r['I_2016'] < 0 for r in rows),
          min(r['I_2014_16'] for r in rows))
PY
```

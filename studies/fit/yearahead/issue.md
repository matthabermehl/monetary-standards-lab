# Issue a year-ahead forecast from one snapshot

From the repository root with Python and NumPy, set `scratch` to a directory outside the checkout and supply one UTF-8 JSON file. The command prints one JSON record. Save each record separately so a later revision cannot replace an earlier call.

```sh
python3 -B -m studies.fit.yearahead.issue "$scratch/snapshot.json"
python3 -B -m unittest studies.fit.yearahead.test_issue -v
```

For a complete **synthetic** input, run this before the first command in a directory where `snapshot.json` is unused.

```sh
python3 -B -c 'import json; from studies.fit.yearahead.test_issue import snapshot; print(json.dumps(snapshot(), indent=2))' > "$scratch/snapshot.json"
```

Use exactly five fields.

| Field | Meaning |
|---|---|
| `issue` | Quarter *q* from `2015Q1` onward |
| `as_of` | Last calendar day of *q*, for example `2015-03-31` |
| `release` | Date the complete snapshot through *q* − 1 became available, after that quarter ended and by `as_of`, for example `2015-03-03` |
| `source` | Nonempty description identifying the data and vintage |
| `history` | Object keyed by every quarter from `1997Q1` through *q* − 1. Each row contains exactly `Y C B H G GI X M CPI` as positive finite numeric levels. |

Use [one national accounts vintage and quarterly CPI means](accounts.md#measurement). The command checks dates and structure. The caller must verify provenance, including that revisions were available on the stated date. Omit staff data, outcomes, current-quarter estimates and partial observations.

The ten point forecasts cover annual growth from *q* to *q* + 4, five quarters beyond the last level. Rates are percentages. The gap is consumption growth less GDP growth in percentage points. The equations selected in 2015Q1 stay fixed. Each issue refits the means and import regression. CPI stays at 2%. The investment and inflation watches flag conditions for review. Their check dates are deadlines, separate from publication dates.

**These are the core forecasts.** The [integrated replay](design.md) also uses dated signals and released errors. Here the 80% and 95% ranges use only [44 rolling-mean proxy errors](intervals.md) for targets ending in 2004–14, rebuilt from the supplied vintage. They give no assurance of coverage. No observed forecast errors enter the command.

Across 19 development snapshots, all 190 point values agreed with the replay core within 10⁻¹² percentage points. For example, the 2015Q1 snapshot implied 2.52% real GDP growth to 2016Q1. The 2019Q3 snapshot implied 2.35% to 2020Q3, an unscored target. The command flags issues after 2019Q3 as unvalidated. Only synthetic levels exercised later issues.

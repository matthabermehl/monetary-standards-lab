# H1 study definitions

Proposed interpretation of the [study settings](../study.json) and the [inference protocol](../../docs/INFERENCE.md). An [independent AI economic review](../../docs/REVIEWS.md#a01--study-definitions) approved the eligibility rule, synthetic priority and [historical split](split.json) for internal implementation. The fixture uses invented values.

## Who enters the cohort

At the common quarter-zero opening, take synthetic Canadian households aspiring to occupy an owned home with one outstanding purchase financing need per household. Exclude households that already have a mortgage for the [focal transaction](../../docs/INSTITUTIONS.md#first-credit-experiment). A mortgage on another property does not disqualify a buyer. Determine the need from the opening housing opportunity and contribution before quotes or lender screens. A purchase that can be covered entirely by the opening contribution has no financing need. Freeze household, need and original person IDs across all four arms. Include discouraged households that never apply. Lender eligibility, refusal, take-up, subsequent displacement and exit can change outcomes within this cohort. Follow the original people through the horizon and describe later entrants separately.

Count people explicitly in the simulation. Equal person weights for welfare and one initial need per household for access are separate choices. Survey weights may inform sampling and fitting. They create no settlement funds.

## Denominators and units

| Outcome | Numerator and denominator within a world and arm | Units and timing |
|---|---|---|
| Essential shortfall S | For each original person, sum the frozen local basket weights times the fraction of each positive need left unmet. Average over all original people and quarters, including those whose household never borrowed. | Dimensionless share across quarters 1–60 with equal quarter weights. Record service quantities in their own units before computing fractions. |
| Access A | Number of approved advances actually settled by the focal pool against the original needs, divided by all original needs. Each need counts once. Report quotes and take-up separately. | Fraction at origination in quarter 0. |
| Investor value V | Pool investor flows net of costs, consolidated across funding layers, less custody of identical starting funds on the same price path. Divide by original eligible households. To form the H1 statistic, divide again by the fixed positive training mean requested principal. | Real reference baskets per eligible household before normalization. Count liquidation proceeds once at quarter 60. |
| Binding obligations I | Indicator for at least one missed binding settlement in the focal pool. Average indicators over complete independent worlds when reporting probabilities. | Binary outcome from commitment in quarter 0 through quarter 60. Monetary differences are probability points. |

Record monetary claims in integer ticks of their stated currency. Convert flows into a dated reference basket for real comparisons. Use one equal-weight observation per complete four-arm world for inference. People, loans and quarters supply within-world information.

## Timing and creditor priority

| Time | Treatment and information available |
|---|---|
| Quarter 0 before quotes | Freeze opening facts, cohorts, expected opportunities and permissible vintage-specific information. |
| Quarter 0 origination | Compare offers and outside options. Count credit only when the funded advance settles. Same-round borrowing cannot be used to cure an old arrear outside an explicit refinance. |
| Quarters 1–60 | Follow service and hardship for original people. Service old claims with cleared income and available cash before the next financing round. |
| End of quarter 60 | Value realized liquidation once, record open estates separately and subtract accrued binding costs. Assign zero proceeds to unsold claims in the main specification. |

The fixture assumes a protected nominal cash amount, then a secured instalment in the first rank and two ordinary instalments sharing the next rank. Take the rank from a dated rule common to all arms. Within a rank allocate in proportion to due amounts. Protected cash and the needs basket are independently defined. For collateral resolution, deduct documented sale costs, then apply lien and estate priority under the chosen recourse rule. The fixture establishes the arithmetic for the specified servicing ranks. Legal priority and rounding for a calibrated setting require separate review.

### Worked case

[The synthetic inputs](microcase.json) specify two people in one eligible household and one person in another. A third household has no outstanding financing need. A fourth already has a mortgage for the focal transaction despite a remaining need. The two eligible households contribute welfare weights of 2/3 and 1/3. When a tighter screen excludes the second eligible applicant, access falls from 2/2 to 1/2. Both original needs and all three original people stay in the cohort. The fixture accepts only its two defined statuses, settled and declined. Full model outcomes will distinguish additional states such as discouraged applicants and abandoned offers.

The first household has 100 ticks of cleared cash and 40 protected ticks. From the 60 available for debt service, pay the 30-tick senior claim first. The junior claims are due 40 and 20, so they receive 20 and 10 respectively, leaving unpaid amounts of 20 and 10. The household retains 40 ticks. The result must hold with the claims in any row order.

Run the arithmetic and the test for an omitted declined applicant from the repository root.

```sh
python3 -B tools/plan.py verify A01
```

## Admissible claims

| Class | Permitted conclusion | Required label or evidence |
|---|---|---|
| Identity | Given the fixture's assumptions, dropping a declined household overstates access and the stated priority allocates exactly 60 ticks. | Synthetic worked case and independent arithmetic. |
| Measured | A named Canadian series describes its covered population in its observed periods. | Source, vintage, coverage, unit, revision and missingness. |
| Conditional | Under frozen modelling assumptions a specified contract changed a defined outcome in the paired comparison. | Simulator version, treatment arms, fixed cohort, diagnostics and uncertainty. A directional H1 claim requires the full prespecified gates. |
| Speculative | A policy or institution might behave differently under monetary adoption. | Explicit scenario and evidentiary limits. |

## Historical split and review decision

The [implementation split](split.json) uses 1997–2014 for fitting, 2015–2019 for development choices, 2020–2021 for pandemic stress and 2022–2025 for one locked evaluation where coverage permits. Record reference period, first release, vintage, unit, population, transformation and permitted role for every observation. At each forecast origin, only already released inputs may update state. Keep forecast targets and evaluation scores outside fitting and model selection. Record known prior inspection and retrospective series separately. The scoring rule assigns a forecast to a window only when its origin and every forecast quarter through the target fall within that window. A forecast made from quarter (t) reaches (t+1) or (t+4). With a 2022 Q1 to 2025 Q4 evaluation window, the last eligible origin is 2025 Q3 for one quarter and 2024 Q4 for four quarters, before any common coverage exclusions. Apply the equivalent boundary to development and stress. A four-quarter forecast from 2019 Q2 crosses into 2020 and is excluded from development scores. The rule restricts target scoring. Released observations from earlier windows can still update frozen model states as of each origin.

The approval covers the split and boundary rule for development. Freeze model choices, record prior exposure and date the common coverage exclusions before seeking separate authorization to open any evaluation scores.

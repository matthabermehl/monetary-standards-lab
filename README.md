# Monetary Standards Lab

**Would a Bitcoin standard improve life for households, and which institutions would make the difference?**

Assume reliable everyday payments on a capable second layer. Start the investigation where an abstract monetary rule becomes concrete. A family loses income just as a loan payment comes due. Who takes the loss, who still gets credit tomorrow, and does the answer change if the settlement asset cannot expand?

This is a **research design and planning toolkit**. It includes independently checkable financial examples and a work queue. The economic simulator, calibrated estimates and preregistered tests are future work. Nothing in this repository establishes that either monetary standard improves welfare.

[Read the full plan](PLAN.md) · [Inspect the scientific protocol](docs/RESEARCH.md) · [Start an implementation task](AGENTS.md)

## An example that changes the conclusion

A zero-interest loan of 1,000 calls for 25 each quarter. In a specified synthetic downturn, a lender who writes off the balance after three instalments' worth of arrears collects 320. A cap and longer term recover the full 1,000. Change the conventional lender's default threshold from three to four instalments. It too recovers 1,000. This [worked example](docs/CREDIT.md) shows why repayment timing, business viability and real hardship need separate tests.

## Run the planning checks

From the project root with Python 3.11 or later, no external packages or GPU required.

```sh
python3 -B tools/plan.py check
python3 -B tools/plan.py next
python3 -B tools/plan.py show A01
python3 -B tools/oracle.py
python3 -B -m unittest discover -s tests -v
```

## Reading guide

| Question | Where to look |
|---|---|
| What counts as better for humanity? | [Welfare, institutions and falsifiers](docs/RESEARCH.md) |
| How do money, governments and trade work? | [Balance sheets, policy, transition and exit](docs/INSTITUTIONS.md) |
| Can lenders afford flexible repayment? | [Credit, banks and risk capital](docs/CREDIT.md) |
| Will goods last longer and use fewer resources? | [Households, housing, manufacturers and lifecycle accounting](docs/REAL-ECONOMY.md) |
| What has already been modelled? | [Pinned upstream baseline and independent comparisons](docs/UPSTREAM.md) |
| Where will observations come from? | [Public data, coverage and identification](docs/EVIDENCE.md) |
| What would justify a conclusion? | [Statistical design and precision](docs/INFERENCE.md) and [draft settings](protocol/study.json) |
| How will code be delivered and checked? | [Implementation](docs/ENGINEERING.md), [reproducibility and scaling](docs/COMPUTE.md), [work items](protocol/work.json) |
| How might we explain it? | [Six-minute storyboard](docs/EXPLAINER.md) |

The design uses Canadian evidence as a starting point and an unmodified Italian model as a separate benchmark. A mature single-currency union, a changeover and the existing multi-currency world are different comparisons. Costs of living, exclusion, conflict over losses, adaptation, energy, market power and uncertainty stay visible throughout.

**Reuse status.** No blanket project licence has been selected for this planning draft. Upstream software and data remain subject to their own terms. No external codebase or raw dataset is bundled.

# Implementation reviews

The decisions below are internal AI reviews of specific revisions. They support implementation only. External economic and legal review, empirical validation, preregistration and access to evaluation outcomes remain separate decisions. The [register](../protocol/reviewed.json) links reviewed code to each decision. Reproduce an acceptance suite with `python3 -B tools/plan.py verify ID` from the repository root, substituting the task ID.

## 26 December 2026

## A01 · Study definitions

Reviewed by `economic-methods-ai` on `213765daf9`.

The independent GPT-6.3 Astra reviewer reproduced an erroneous inclusion of an applicant with a mortgage on the focal purchase. The revised fixture excludes that applicant and retains buyers with an unrelated mortgage. All 10 acceptance tests passed. Independent checks covered 16 eligibility combinations, 96 cohort and screen cases and 966 creditor allocation cases.

The reviewer approved the person and need weights, synthetic priority, cap-plus-extension interpretation and temporal split for implementation. The evaluation window contains 15 one-quarter and 12 four-quarter origins before common coverage exclusions. No outcomes were opened. The synthetic priority rule does not establish a legal order for any jurisdiction.

# Implementation reviews

The decisions below are internal AI reviews of specific revisions. They support implementation only. External economic and legal review, empirical validation, preregistration and access to evaluation outcomes remain separate decisions. The [register](../protocol/reviewed.json) links reviewed code to each decision. Reproduce an acceptance suite with `python3 -B tools/plan.py verify ID` from the repository root, substituting the task ID.

Review date • 26 December 2026

## A01 · Study definitions

Reviewed by `economic-methods-ai` on `213765daf9`.

The independent GPT-6.3 Astra reviewer reproduced an erroneous inclusion of an applicant with a mortgage on the focal purchase. The revised fixture excludes that applicant and retains buyers with an unrelated mortgage. All 10 acceptance tests passed. Independent checks covered 16 eligibility combinations, 96 cohort and screen cases and 966 creditor allocation cases.

The reviewer approved the person and need weights, synthetic priority, cap-plus-extension interpretation and temporal split for implementation. The evaluation window contains 15 one-quarter and 12 four-quarter origins before common coverage exclusions. No outcomes were opened. The synthetic priority rule does not establish a legal order for any jurisdiction.

## A02 · Source and rights inventory

Reviewed by `data-steward-ai` on `8dcecd846e`.

The independent GPT-6.3 Astra reviewer showed that incomplete provenance, contradictory units, unapproved batch entries and nested observations could pass the original exporter. After correction, all 12 acceptance tests and 64 independent CLI checks passed. Both clean reports covered 23 sources. Confidential SFS returned access instructions only. The exporter denied observation requests.

The reviewer reproduced 13 Statistics Canada table metadata records, the CPI and policy series identities, four response digests and 60 unique development-month CPI keys from 2015–2019. See the [catalog](../evidence/catalog/README.md) for attribution, methods and limits. Member-level history, as-of vintages, calibration, confidential access and redistribution remain outside this decision.

## B01 · Typed state and event schema

Reviewed by `ledger-schema-ai` on `fe605855be`.

The first state reader accepted a partial order and an active cash hold before the buyer entered the economy. The corrected reader rejects pre-entry orders, pre-entry locks and holds surviving exit. It permits future registry entries and keeps historical fulfilled orders. The independent reviewer reran the failed case and all 11 tests. Checks also cover mixed units, repeated IDs, unconfirmed cash, elapsed holds and future releases.

A separate Python 3.12 round trip retained the maximum unsigned 64-bit world ID, balances above 10²⁴ ticks and all records for 100, 1,000 and 10,000 synthetic households. The largest JSON file was 7.22 MB and the sample took about 0.62 seconds to construct, write and reload locally. This measures snapshot handling only.

## C01 · As-of ingestion

Reviewed by `data-steward-ai` on `485c4c791b`.

The independent GPT-6.3 Astra steward reproduced the five metadata records and all three response digests through the [live metadata command](../evidence/ingest/README.md). Six acceptance tests and 34 independent synthetic checks passed. Two quarterly reconstructions gave 10% annual inflation in each quarter and nominal flows of CAD 100 million and 120 million. A later revision left the earlier view intact. Unemployment was zero in one quarter and unavailable in the other because of suppression.

This decision covers metadata and synthetic replay. The series still need historical release records, observation coverage, complete business-day weighting and empirical checks.

## B02 · Independent draw streams

Reviewed by `draw-replication-ai` on `2c7f2df39c`.

All seven tests passed with NumPy 2.3.5. An independent replication reproduced actor 42’s raw value 7952242816061143944. Reversing a 27-address sequence, removing actors and batching at sizes 1, 2, 4 and 17 preserved each remaining draw. The full plan rejected a duplicate address, and 27 boundary combinations produced distinct entrant IDs in the reserved high half.

Validate the entire draw plan for each arm before splitting it into batches. Stateless replays reuse the same addresses intentionally across arms.

## C02 · Household finance moments

Reviewed by `data-steward-ai` on `b4ce2d21b2`.

The independent steward checked six acceptance tests, 21 CLI cases and 192 loan pairs. In a fictional Ontario quarter, one of two mortgages was 90 days late and carried one quarter of the balance. The other was 89 days late. An earlier vintage with missing dates preserved the denominators and reported bounds in place of point estimates.

The separate crosswalk required an exclusive owner-only file. Reports excluded loan IDs. The CMHC series remains unavailable. These checks cover synthetic measurement functions only.

## C03 · Assemble weighted households

Reviewed by `household-methods-ai` on `81f329aca9`.

An independent methods review reproduced all eight tests. Both weighted populations have identical margins. The share with secured debt and no liquid buffer is 5/12 in one and zero in the other. Their departures from independence are +5/24 and −5/24. Whole profiles are drawn once with survey weights and sampled actors have unit weight.

Tests used synthetic inputs only. The optional adapter checks authorization declarations, survey years, vintages and disclosed imputation. It cannot confer rights, establish empirical fit or recover original respondent counts from grouped cells.

## B03 · Atomic financial ledger

Reviewed by `economic-methods-ai` on `01a95a1886`.

The first ledger double-counted equity on funded principal transfers and allowed an unfunded reserve-to-deposit loop. Generated liability postings and future recipients could also bypass availability checks. The corrected implementation passed nine tests. The independent Astra economic reviewer reconstructed balances and checked 128 transfer combinations across outside and issuer-backed money, including concurrent spending, custody, failed delivery, principal, collateral and scheduled issuance.

A separate 1,000-request synthetic exercise settled 634 and refused 366. Reversing draw generation reproduced the exact journal. All final balances were rebuilt from postings. This in-memory ledger tracks financial equity. The clock must cancel expired holds. Capital rules, impairment and interest belong to later work.

## C04 · Reference forecasts and exhibits

Reviewed by `forecast-replication-ai` on `ba8e3d975f`.

Five checks and a separate forecast review covered a late training revision, future seasonal factors, stale inputs, first-vintage targets and horizons crossing the development boundary. The trend and constant fixtures exercise persistence and AR(1). Historical performance, interval calibration and behavioral validation remain open.

The integration owner independently read three national all-items CPI entries in each of [six archived releases](../evidence/baselines/README.md). The live comparison matched all 18 selected months from 2015–2019 against the resulting digest. The public report omits observation values. This limited check establishes agreement at those dates only.

## H01 · Estimands and uncertainty

Reviewed by `statistical-replication-ai` on `79ee4ea88c`.

All 15 checks passed. Independent enumeration over small paired samples found a worst noncoverage of 0.003087 on the tested grid, below 0.00625. Separate binomial sums reproduced the 16.495% upper bound for zero discordance in 32 worlds and projected precision distances of 0.259 and 0.183 percentage points at 65,536 and 131,072 worlds. These are analytical examples. No large run was made.

The reviewer checked signs, equal world weighting with unequal cohort sizes, complete-world uncertainty and missing-pair rejection. The numerical checks assume an externally justified support for V and a frozen world plan. Feasibility, calibration and permission for confirmation remain separate.

## D01 · Fixed and capped schedules

Reviewed by `economic-methods-ai` on `6f571202db`.

Quarterly rounding originally erased fractional arrears and a final share payment overstated forgone service. Carrying the memo separately and limiting forgone service to the outstanding debt corrected both examples. The independent Astra reviewer checked 450 schedules, 5,004 live quarters and 12 partial-cure paths. After nine additional unpaid quarters a memo of 40 ticks reached 44 at +1% and 37 at −1%. A full cure cleared its carry.

All nine tests passed, including comparison to the separate 60-quarter oracle. At the three-instalment threshold the synthetic loan collected 320 and lost 680. At four, it recovered 1,000. Zero-recovery charge-off is an explicit pilot assumption. Ordinary expiry leaves unpaid balances for resolution.

## B04 · Quarter clock and audit log

Reviewed by `clock-replication-ai` on `b82f0c5afd`.

The initial clock allowed an order to exceed a machine’s capacity. Competing bids could also try to deliver the same title twice. The revised clock verifies the quantity up front, settles one sale and records the other bid as unfilled. Five tests passed on independent replay, including torn writes, stale writers, mismatched inputs and duplicate commits. The integration check interrupted each of two quarters at five points and resumed twice. Every final trace was byte-identical.

The employer pays five of eight wage ticks. Both sides retain the claim for three, and total base stock closes at 20 in each quarter. This is a serial POSIX fixture. Recovery replays from opening and has no large-run performance guarantee.

## D02 · Workout and housing disposition

Reviewed by `economic-methods-ai` on `1dbc76469b`.

The original recourse calculation could take protected cash if verified earnings exceeded cleared wages. The correction applies protection to the lesser of verified and cleared earnings and rejects a borrower as its own creditor. All nine tests passed. The Astra reviewer checked 1,170 recovery and allowance scenarios, 120 auction orderings, nine default and unsold paths, ten recourse cases and a partial cure.

A sale at 80 ticks less costs of five pays 75 on a 100-tick claim. A 10-tick allowance leaves 15 of additional loss on discharge. The calculation concerns one synthetic estate. Ledger settlement and replacement housing require further integration.

## F01 · Real production bridge

Reviewed by `macro-replication-ai` on `0d1c03879f`.

Eight checks passed against the locked Julia comparator. Python reproduced the five-quarter trace for two firms. The independent reviewer confirmed that BeforeIT compares entire vectors when planning labour and investment while materials and production use individual limits. The original headcount and materials disagreements are documented in the [production example](../lab/production/README.md) and the [ordering check](UPSTREAM.md#when-the-order-of-firms-matters).

The no-demand example retains one worker. Zero employment combined with zero demand produces undefined upstream wages and output. Python rejects this case. Agreement is limited to the stated inputs and aggregate matching rounds.

## D03 · Term funds and custody

Reviewed by `pool-accounting-ai` on `454ae33613`.

The first implementation could recycle a loan into subscription capital, change payout priority at liquidation and count a self-paid fee as an investor gain. The correction limits subscription to opening resources before commitment, preserves the priority of declared payouts and separates operating counterparties from investors for matched valuation.

All ten tests passed. An independent GPT-6.3 Astra reviewer checked 441 prefunding cases, 96 terminal cash cases and 486 matched real-value paths. Four 60-quarter runs agreed across equivalent monetary labels. In the full noncollection case, an 80-tick loss did not trigger a missed binding commitment. These are synthetic calculations with supplied valuations, service events and counterparties.

## D04 · Needs, buffers and rental option

Reviewed by `household-economics-ai` on `3f9d32697b`.

All nine tests passed. An independent GPT-6.3 Astra reviewer reconciled 2,841 budgets and rejected 972 excessive claims. With earnings of 70, a basket costing 56 and half protected, a collection of 28 left a shortfall of 3/10. Collecting 14 or adding 14 ticks of liquidity removed it. Full coverage eliminated the service effect in 200 cases.

Tests distinguished a listing from a completed sale, a queue from a move, and lost work from zero required hours. The reviewer retained all eight person-quarters in a mixed example and detected all eight deliberate faults. The rule floors protection to a whole tick. Finer ticks can change fractional entitlements. The cohort study must supply every original person-quarter, including exits.

## B02 · Durable failure channel

Reviewed by `draw-registry-ai` on `5ef9ac5e20`.

The integration owner reserved channel 3 for the occurrence and cause of a machine failure. An independent GPT-6.3 Astra reviewer reproduced all six original vectors, checked 54 addresses across three channels and confirmed that a change of owner or policy name preserved the two draws for a machine. The draw algorithm and existing allocations are unchanged. All seven B02 and five B04 tests passed. The checkpoint manifest includes the revision and channel map, so resume an older run with its original code.

## E03 · Deposit bank and settlement

Reviewed by `bank-accounting-ai` on `5af183e2c1`.

All 12 checks passed. The independent GPT-6.3 Astra reviewer uncovered an interbank lending floor bypass, an unavailable liability accepted during netting, missing household account categories and insufficient checks on workouts and interest. The corrected version passed 6,144 origination cases, 1,458 settlement waves, 120 priority permutations, 2,688 facility cases and 25 mapped workouts. Journal replay of 1,000 transfers under each base representation reconciled 878 settlements and 122 refusals in both cases.

The external advance leaves 20 reserves against 100 deposits. An additional tick is refused. A separate loss of 15 leaves equity at −5 and another customer's 100 intact. These are serial accounting checks. The caller must authenticate payments and authorize estate proceeds. A line competes for funding at draw time.

## D05 · Reference cohort replay

Reviewed by `cohort-replication-ai` on `da2d7cc4de`.

The first version labelled some borrowers as denied after their loans closed. It also omitted the opening custody offset from a valuation check. The corrected replay passed all five tests and preserves the three original needs over 60 quarters. An independent GPT-6.3 Astra reviewer checked ten variations, including 2,400 person-quarters, 600 denied household-quarters and 528 funded household-quarters after exit. The audit covered 610 fund dates and 5,434 pool and custody cash movements.

Under the longer cap, unit-weight investor value relative to custody is −6.325 baskets. Discounting at 1% per quarter makes it +4.5497 because distributions arrive earlier. The 22,240 ticks still outstanding at expiry are face value. Neither valuation establishes that anyone would subscribe voluntarily. All opportunities and prices here are synthetic. The independent reconstruction also caught a changed moving delay outside the original assertions. The cash verifier alone cannot detect arbitrary edits to status fields or offsetting reclassifications.

## I01 · Durables and service

Reviewed by `durable-economics-ai` on `114485419d`.

The independent GPT-6.3 Astra reviewer found that a replaced machine could be stranded outside retirement, a working unit could evade exposure and a provider could shift its own warranty obligation to the household. All 12 tests passed after correction. A separate check followed 1,000 machines for five quarters. Reversing submission order and multiplying all settlement quantities by 23 preserved physical results. Cash and installed cycles reconciled. The reviewer also matched 1,000 component-failure draws and the exact replacement cost of 1,903.9207968.

The cases use supplied plans, one possible fault per installed unit per quarter and exogenous repair capacity. They distinguish possession, disposal and delivered laundry. They do not estimate service lifetimes or environmental effects.

### I01 follow-up on `fcf8004688`

Automated review raised a question about sales of absent inventory. An unlisted machine gives the buyer a no-offer outcome. A seller listing a missing serial fails opening validation. Both cases already behaved as intended. The new test and explicit lookup preserve that distinction. The independent `durable-economics-ai` reviewer passed all 13 tests and found identical outcomes and exceptions across 576 combinations before and after the change.

## E04 · Runs and resolution

Reviewed by `prudential-review-ai` on `c0920e0f61`.

All 12 checks passed. The independent GPT-6.3 Astra reviewer found that excessive requests could trigger an unnecessary sale or freeze and an empty reserve could bypass a restriction on its issuer liability. The corrected code passed 224 sale and replay cases, 252 liquidation and insurance cases and a 1,000-depositor queue in both orders.

A withdrawal request of 30 against 20 leaves 10 unpaid. Selling a claim carried at 12 for 10 covers the residual and costs owners 2. Another example assigns losses of 10 to equity, 6 to junior creditors and 9 to depositors. The resolution is a single-wave branch. The caller must adopt a single outcome, post subsequent operations and enforce any lending hold.

## E01 · Participation and pricing

Reviewed by `pricing-economics-ai` on `1c797c6ba6`.

The independent GPT-6.3 Astra reviewer checked all 129 grid points and 72 viable prices. A 12% ceiling gives no offer. The first viable price of 12.25% yields 0.025 baskets on the pricing sample and loses 11.20 on the separate recheck. Changing the composition of borrowers makes 12.50% lose 101 in another example. This rules out a monotonic search for these cases.

The draft admitted negative hurdles, ambiguous capacity labels, mutable continuation inputs and a draw dated before the corresponding quote. All seven tests passed after correction. The valuation also matched each D05 schedule under both sets of weights. This benchmark has a single investor. Disjoint identifiers alone cannot establish independence of the underlying scenarios.

## F02 · Fiscal and rate operations

Reviewed by `policy-economics-ai` on `7261ca8eef`.

All eight tests passed. The independent GPT-6.3 Astra reviewer found stranded collateral on 38 of 398 repayment paths. None remained after the correction. The reviewer also checked 720 release orders, 720 bid permutations, 120 shortfall priorities, 200 bond maturities and eight allowance paths. Corrected bids no longer permit an unsupported bank asset or a partial posting on malformed input.

The lagged rule moves from 3% to 3.375% on the example shock. The issuer pays 2 reserve-interest ticks from designated funds and remits 8. Impairment reduces issuer carrying value and distributable income separately from legal principal. Buyers of government bonds are nonbanks. Service all due obligations before reporting the quarter close.

## K01 · Reproducible research note

Reviewed by `replication-editor-ai` on `c14b506f83`.

An uninvolved GPT-6.3 Astra reviewer used a clean export containing only the proposed public materials. The integration owner verified the tree against the builder's commit. The documented replay regenerated the figure byte for byte with Python 3.12.16 and the standard library. All 29 K01, C04, D05 and H01 checks passed. The reviewer reconstructed all six loan comparisons and 12 plotted values, the four score rows and 13 planning steps. The note catches a change to the moving delay that the original cohort tests missed.

Of 80 forecast rows, 21 could be scored in pairs, 49 lacked targets and 10 were outside the window. The 32-world synthetic fixture failed all eight joint margin and precision requirements. The independent reviewer confirmed eight versioned claims and six exclusions. The [methods note](../release/benchmark/README.md) remains a draft with no empirical or monetary-standard verdict.

## B02 · Independent draw streams follow-up

Reviewed by `draw-registry-ai` on `c5b516d0a9`.

The independent Astra reviewer checked the additional equal-risk credit lottery channel. All 864 sampled prior draws remained unchanged. Direct reconstruction of eight scores and all 256 subsets preserved the relative order of surviving applicants, even with reversed submissions. B02, B04 and I01 all passed. This verifies rank stability only.

## C04 · Reference forecasts and exhibits follow-up

Reviewed by `replication-editor-ai` on `91b27c955f`.

The first replication found a fixed range for jointly carrying secured debt and having no cash buffer. Changing only the population weights left the endpoints unchanged at 0 and 5/12. The exhibit now computes both endpoints from household weights. The original example remains unchanged. The new test requires 1/6 and 2/6 for the altered weights. An independent GPT-6.3 Astra reviewer reproduced the failure against the prior implementation. All six C04 tests and all four K01 tests passed on the corrected input calculation.

## K01 · Reproducible research note follow-up

Reviewed by `replication-editor-ai` on `a1334ebd64`.

The same independent replication editor regenerated draft 0.1.1 from a second clean export after the C04 correction. All 30 focused tests passed in integration. The four source revisions match the register, the figure is byte-identical, and all eight claims and six exclusions remain unchanged. Changes to the generated JSON are limited to version and revision metadata and the representation of zero.

## E03 · Deposit bank and settlement follow-up

Reviewed by `paired-balance-review-ai` on `42a81ce064`.

An issuer-side hold could allow an advance with 19 spendable reserves against a floor of 20. It could also abort a wave instead of reporting the unpaid balance. The revised calculation uses both sides of the claim and their release dates. A shared hold counts once. The independent Astra reviewer verified 961 restriction pairs and atomic refusal of underfunded transfers. All 15 bank tests passed.

## F02 · Fiscal and rate operations follow-up

Reviewed by `paired-balance-review-ai` on `42a81ce064`.

A first bid could take up the entire auction target with unavailable cash. A maturing advance could abort instead of leaving the unpaid principal outstanding. Fiscal and issuer calculations now use the bank’s dated spending capacity. Ten tests and independent checks of 144 auctions, 121 maturities and six delayed sources passed. The corrected examples allocate 9 and 1 across bidders and pay 1 coupon plus 99 principal while retaining a lien on the last tick.

## K01 · Reproducible research note follow-up

Reviewed by `replication-editor-ai` on `f8519535a1`.

The synthetic pilot belongs to the note and first appeared in c14b506. The manifest now distinguishes that fixture from the H01 implementation. An independent clean replay confirmed the same figure and numerical results. The reviewer verified all 15 upstream paths against their recorded Git blobs and checked the note fixture separately.

## E04 · Runs and resolution follow-up

Reviewed by `paired-balance-review-ai` on `2936e553ef`.

With an empty withdrawal queue, an expired issuer left 20 book reserves incorrectly available for the prudential test. The corrected bank remains on hold with zero spendable reserves. The reviewer confirmed that the issuer is active through its exit quarter. A completed sale adds spendable proceeds before the next payout. All 13 tests, 576 empty-wave cases and 400 projected sales passed. The original ledger remains unchanged across alternative resolution branches.

## E02 · Market clearing and strategic response

Reviewed by `market-strategy-ai` on `a0f41e780c`.

All ten tests passed. The independent GPT-6.3 Astra reviewer found mismatched lender lottery addresses, priority and capacity errors after displacement and repricing order driven by segment names. The corrected implementation matched 516 price rows and 7,232 trajectories across 3,616 synthetic games. Six games gave different fixed points from low and high starts. Sixteen trajectories cycled.

The reviewer enumerated all 81 assignments in each of 400 further examples. Of these, 394 supported lending, three supported no lending and three cycled without a stable assignment. An unresolved result has no executable intents. An allocation still needs funded ledger settlement before it counts as an origination. The model takes the forecasts and private willingness to borrow as inputs.

## F03 · Settlement regimes

Reviewed by `monetary-ledger-ai` on `cd46370438`.

The independent GPT-6.3 Astra reviewer found paths that bypassed the emergency limit, drew reserves outside the policy book and sent emergency funds to the treasury without a fiscal entry. The corrections passed all 12 tests. B and K matched at six full checkpoints and nine refused events in each of four orderings. Independent probes covered 35 subsidy boundaries, 120 quarters of uniform transfers, 12 asymmetric funding cases and ten resolution cases.

In the loss example, 5 ticks became inaccessible. A separate funded response provided 3 and a repeat above the limit failed. The reference uses a fixed channel network and supplied block counts. Withdrawal waves are live. The caller must select and adopt a resolution outcome and authenticate event purposes before continuation.

## E02 · Market clearing and strategic response follow-up

Reviewed by `market-strategy-ai` on `e8d7710cf0`.

A stopped price search returned no settlement instructions but still reported provisional allocations and new exposure. Those positions now stay in the diagnostic sweeps. The public clearing retains the original needs and opening commitments. Prior exposure remains on the lender input. The reviewer reproduced the issue and checked 35 unresolved cases across price and allocation cycles and iteration limits. All 11 market tests passed.

## F03 · Settlement regimes follow-up

Reviewed by `monetary-ledger-ai` on `b7b537bc5c`.

A future bill to a reserve account could block valid benefits when it came due. Ordinary payments could also change Treasury and issuer balances without corresponding entries in their policy books. Both failures were reproduced. The corrected ledger rejected 42 unauthorized wallet operations, 102 mixed declarations with protected destinations and 12 deferred reserve bills. Valid replacements settled with the original identifiers. The reviewer traced a five-tick authorized remittance through both books and checked resolution previews, taxes and official advances. All 15 F03, 15 E03, 13 E04 and 10 F02 tests passed. This check covers serial settlement in the synthetic branches.

## F04 · Coupled single-country engine

Reviewed by `macro-closure-ai` on `87c7455b2c`.

Two independent reviews covered the fixed-stock B/K country and its accounts. All ten tests passed, including a binding credit freeze, independent feedback changes, a labour-limited productivity shock and exact nominal scaling. The macro reviewer reconciled 240 seven-quarter paths at scales 1 and 17. Moving opening reserves from 339 to 340 ticks allowed the firm to borrow 340 and produce nine units. Removing the offer cut first-quarter production to zero. An unposted tick and a missing public bill both broke reconciliation.

A second reviewer, `national-accounts-ai`, inspected 100 twelve-quarter stress paths and replayed the 216 control pairs in `tools/check_country.py` at `a152fd6`. Restoring either of two assembly errors failed the replay. Inventory and construction perturbations also broke the GDP identity. The example carries 424 ticks of public arrears by quarter six. Its fixed-base treatment, single quote, input prices and missing transaction CPI in quarters four to six limit interpretation.

## Synthetic recovery exercise · partial G01

Reviewed by `recovery-methods-ai` on `6dfd2f9acc` for the [exercise](../studies/fit/README.md) only.

The reviewer independently reconstructed the draws and compared material use, wages plus tax and payments for goods and housing. All 27 candidates and the conditional replay decisions agreed. Twelve of 24 initial CPI observations and ten of 24 replay observations were missing. Changing the availability of an observation failed the joint comparison in all 24 positions. Six candidates matched output in the initial search and four still matched on fresh inputs. Only one matched output, payroll and available prices in both batches. Three tests passed. The Canadian fit, fiat policy comparison and historical gate remain open. No G01 receipt was issued.

## H02 · Performance and restart

Reviewed by `numerical-replay-ai` on `f5716de56e`.

All five tests passed. The reviewer matched four paired runs to independent country calls, including 522 journal entries, 1,512 postings, 252 money events and 172 fiscal entries. Worker and submission order preserved the traces. Three genuine process exits left previously completed pairs intact. A stale pair from a different reserve configuration formerly passed its own checksum. The revised reader binds each pair to its configuration. Two concurrent recoveries and a later resume also left the original files byte-identical.

An independent cold run and five warmed repetitions per mode reproduced the [profile](../benchmarks/speed/README.md). The largest shared rental queue had 18,792 of 34,128 person-quarters without housing. A 2,139-household counterexample missed both rounding tolerances. These observations cover pair-level process restart and rental rationing. They leave full-country population convergence and confirmation feasibility open.

## J01 · Bilateral settlement

Reviewed by `international-accounts-ai` on `d9dc724eea`.

All seven tests passed. The reviewer checked 144 shipments, 36 funding and default paths, 12 three-party orderings, 2,286 region-quarters and ten split comparisons. Splitting one importer into two, three, four, six or twelve regions preserved cash, escrow, goods and external positions on delivery and interruption. Separate checks reconciled 3,200 events in 40 four-region cases. Corrections distinguish user credit identifiers from generated payment identifiers and reject changed delivery quantities, ownership, missing loan postings and goods moved without a shipment.

The F04 partition holds matching fixed. The single-currency trade exercise uses its own synthetic endowments, exogenous orders and zero-interest credit. It does not estimate international effects.

## I02 · Producer power and warranty

Reviewed by `industrial-economics-ai` on `77f333236f`.

Nine tests passed. The reviewer reconciled 372 sales and 186 faults in 320 synthetic fixtures, including repair labour, parts, escrow, failed promises and household service. An alternate menu reproduced a saving of zero at a 6% covered failure rate, eight ticks at 10% and a 12-tick cost with hidden quality and household-paid repairs. With equal aggregate funds, independent parents charged 700 and the consolidated producer charged 760. A parts shortage left a 40-tick obligation and 10 kg of unmet laundry. A further 192 combinations reconciled each account. The result covers a finite menu, prescribed faults, a single service period and one-way resource limits from the country.

## I04 · Projects and risk capital

Reviewed by `venture-finance-ai` on `1729df9598`.

Eleven venture tests and 40 prerequisite checks passed. Independent calculations covered 5,796 exit waterfalls, 361 dilution paths and 216 funding decisions. Investing 20 at a pre-money valuation of 80 paid 10 on common or 20 on preferred at a 50-tick exit. The reviewer traced four funding methods, 240 time and stock cases, 32 staged investments, 24 shared-account orderings, 200 liquidations and 72 spillover cases. The draft lost rounding records on 47 of 75 early exits and maturities. The corrected code retained all 75 and rejected mutable resource requirements that could enable unfunded success. The exercise imposes forecasts, technical shocks and resource availability. It supports one preferred lot and a single currency.

## Isolated one-asset benchmark · partial G02

Reviewed by `outside-replication-ai` on `ceb11e55a6` for the [standalone calculation](../benchmarks/independent/README.md) only.

The reviewer checked the cited upstream revision and solved the equilibrium conditions independently using the upstream household derivatives. The first four output and consumption responses agreed within 8.4 × 10⁻¹⁷ in reported units. A symmetric nonlinear check agreed within 1.32 × 10⁻⁶ percentage points. A fixed-intercept nominal rule gave an unstable inflation path when applied to the flexible-price real allocation. That allocation excludes the unstable rule.

The initial wrong-source test failed in an export without Git metadata. Both tests now pass in the checkout and a clean export. Missing numerical dependencies remain distinguishable from incompatible upstream source. Reproduction needs a separate Python environment and the cited upstream checkout. These tests run separately from the regular CI jobs. A matched coupled fiat experiment and a separate stock-flow benchmark remain outstanding.

## I03 · Resource accounts

Reviewed by `lifecycle-accounts-ai` on `29a5dfff7f`.

The reviewer checked 324 service and material cases, ten acceptance tests and an independent input-output calculation. Moving 800 grams of recovered material to another region initially counted the recovery twice. It now counts once. Removing electricity, dropping households or counting exported waste as processed failed the checks. Losing service for one buyer blocked a saving claim even at unchanged total service. A separate 400 input-output calculations matched known production, energy, emissions and imported inputs.

Changing additional infrastructure emissions from 39,999 to 40,000 to 40,001 grams changed the first case's net saving from +1 to 0 to −1 gram. With imposed consumption and electricity inputs, the two rebound examples move from 60% and 120% before the payment increment to 100% and 160% including it. The two-quarter window leaves washers installed and cannot establish a sustainability ranking.

## J02 · Currency and regional evidence

Reviewed by `regional-fx-ai` on `6612fbc2f0`.

Eight acceptance tests passed. The independent reviewer checked 2,048 funded exchange windows, including 624 stale quotes, 556 marginal allocations and 409 trades in 100 consecutive windows. Both currencies, wallet balances and corresponding issuer liabilities reconciled. A further 800 shuffled auctions matched a separate calculation of feasible volumes. The corrected debt path starts revaluation at the draw quote and includes unpaid assessed coupons in both positions. Missing policy periods cannot be skipped while servicing the loan.

The six comparisons covered deliveries and interrupted routes under national fiat, common fiat and a fixed base. Nine invalid vintage and geography cases failed as expected. The three regions, prices and common production table are synthetic. Delivery is simultaneous and separate from the earlier transit example. No world estimate is supported.

## J02 · Currency and regional evidence follow-up

Reviewed by `regional-fx-ai` on `04d8c5adce`.

The reviewer checked the date of the valuation in the regional table. Eight contract ticks at the end of quarter one were worth 16, 8 and 8 quote ticks under N, F and B. After service in quarter two, 8, 3 and 2 contract ticks remained. The revised heading identifies the first valuation. All eight tests passed with the same implementation.

## J03 · Adoption and exit

Reviewed by `transition-economics-ai` on `4e8d4c2e4c`.

All ten tests passed. The transition reviewer classified 1,050 redemption cases. Of these, 346 faced a reserve constraint, 434 lacked a funded executable tender and 270 settled fully. The reviewer also traced 1,920 conversion and loan paths, 624 IOU and exit cases, 168 competing inheritances and 400 mixed paths. The exit exercise kept the later-born household and the merchant's write-off. Rescaling, renaming currencies and shuffling inputs preserved the real outcomes.

An independent accounting reviewer, `national-accounts-ai`, reconciled 1,875 quarters across 250 paths plus scaled replicas. A duplicate credit failed the stock test. The corrected empty path retains opening wallets and claims. A further 500 paired cases preserved both currency stocks, balances at the new scale, household outcomes and exit decisions. Official conversion terms can differ from private exchange marks. Inheritance here transfers existing balances. Succession of liabilities, insolvency law and real voting preferences remain outside the example.

## G02 · Local monetary comparisons, 28 December 2026

The independent GPT-6.3 Astra reviewers `fiat-economics-ai`, `credit-accounting-ai` and `independent-replicator-ai` approved the reduced comparison. The integrated replication covers `ffa99d1600`. All six G02 acceptance tests passed against the isolated one-asset source at `eb4ac4c315`.

The economic reviewer reconstructed eight 160-quarter paths without settlement rounding. The maximum level difference was below 5.0 × 10⁻¹¹. The reviewer verified cash changes against postings in ten runs. Redirecting any of five payment waves to the wrong party triggered rejection. The corrected report distinguishes the quarter-four order decomposition from a change to the entire path. The fourth-quarter sign disagreement in the flexible case remains visible.

The credit reviewer independently checked 960 event rows under 96 variants. The reviewer reproduced 58 reserve refusals, 38 settlements and two additional capital-floor refusals. The comparison verifies an independent financial benchmark against bank events. It leaves physical delivery imposed.

The replicator ran both external models at an additional 120-quarter horizon across all five shock sizes. The first four quarterly consumption and output responses matched the 80-quarter nonlinear run to within 10⁻⁹ percentage points. The 20 standard nonlinear paths had a maximum level residual below 6.5 × 10⁻⁹.

These results apply to a reduced one-good production economy with a real public note, two households, wages, purchases, taxes and cash settlement. The full F04 housing and credit economy remains unmatched. See [differences in policy, asset trading and information](../benchmarks/independent/README.md#a-common-shock-in-the-coupled-fiat-model). No validation of Canadian behaviour, large defaults or a monetary transition follows.

## G01 · Interim review, 28 December 2026

No pass is recorded. The independent GPT-6.3 Astra econometrics reviewer found two cases in `9c4575b`. A flat profile could be reported as identified, and a constrained search could miss a better admissible point already in its own archive. After correction, the first example signals underidentification despite full local rank. The second reports the available minimum of 0.28125. The reviewer checked both cases, all 140 dated training changes and the 1,172 simulated paths in the integrated exercise. All 136 candidate vectors failed the original historical screen. An independent check of all 1,088 candidate-world paths reproduced the post-fit trend sensitivity. This [negative result](../studies/fit/README.md) blocks supported counterfactuals.

The data steward independently reconstructed the 3,360 overlapping growth entries, the 184 revised-only debt-service ratios and 198 forecasts from 66 scored series-origin pairs across three models. Separate checks covered input-order changes, missing releases and changes of price base. These are retrospective development results.

The release review found that multiline headings and footnotes concealed 72 quarterly growth observations and additional checks in older issues of *The Daily*. The revised extraction keeps all 838 earlier entries and produces 910 dated rows, with 480 comparisons of printed rates to volume ratios. It narrows the exception for a changing delivery-network footer and rejects conflicting geography, consumption concept or vintage before comparing the two sources.

## G01 · Shared growth model and Canadian prices, 28 December 2026

Independent GPT-6.3 Astra reviews covered the [sources](../studies/fit/cpi/README.md), [credit and prices](../studies/fit/growing/model.py), matched monetary operations and [econometrics](../studies/fit/growing/report.json). These are internal implementation reviews. G01 remains open.

- The source reviewer reconstructed the national CPI from the training PDF and 57 monthly tables. All 115 overlapping levels and 114 rounded changes agreed. A separate calculation reproduced all 12 current-price share summaries from 284 observations in the November 2014 release.
- The accounting review caught a rebate missing from income, coupon timing and a one-tick error near a rounding boundary. The current rule prices opening debt at the previous quote and compares integer fourth powers. On `2c6f349` the reviewer checked 10,000 random coupons, 50 ties, 53,760 matched quarters from the selected specifications and 8,400 quarters on extended paths. Retained earnings matter in the longer runs. The training runs do not identify a capital policy.
- The parity review checked 23,040 synthetic arm-quarters, recomputed both cross-price baskets and verified equal traces when interest terms and issuer funding were made identical. The reserve scarcity assumption is consequential. Removing that term from expectations reverses the sign of simulated Bitcoin inflation. No preferred calibration of that response follows from the fiat fit.
- The econometrics reviewer checked all 700 candidate scores and eligibility decisions. At `7637627` independent computation of 896 selected paths reproduced the period statistics, simulation errors and development percentiles within 10⁻¹¹. The 280-quarter report now labels quarter 70 and terminal shares separately. The growth-gap mean is derived from two other means. Broad profiles, the relative-price assumption and the later inflation misses limit interpretation.

## Sequential development grid, 29 December 2026 UTC

Independent GPT-6.3 Astra agents checked the methods in the [grid study](../studies/grid/README.md) and the ordered outputs of 7cdd926. These internal checks support the synthetic comparisons only.

- The bank and currency review identified a missing borrower payment, a misplaced Treasury redemption and an omitted grant in the holder's alternative. In the corrected insured case the bank receives 787 from the borrower and 263 from insurance before redemption. A 2.5% pro-rata issue credits the 1,000-token holding alternative with 25 tokens. The lending gain is 24 BTC ticks.
- The contract review reproduced 40 declining payments, the lower payment cap and the closing loss. The cross-currency review caught understatement of downside when cash could be held in BTC. Repricing against the best accessible cash position changed two fiat candidates' risk-adjusted margins from positive to negative. The posted competitive comparison and binding budget were replayed independently.
- The feedback review checked policy data timing and matched fixed-base histories. The final design crosses common learning with a separate fixed-fiat control. Review caught a missing venture liquidation bid. The funded failure now returns 7 on a claim of 20. The resource cases report the matched rail difference separately.
- The population review checked the stationary pension budget, year-50 assets, an extreme shrinking workforce, and identical mobility under common price assumptions. A mature fund cannot be inferred from a comparison that varies contribution rates or inherited claims.
- Independent streaming inspection verified every identifier, case order, input, family hash and denominator. All 312 credit pairs and 460 bank pairs matched the conventional fixed-base twin. The 14 incomplete settings represent 148 case–world stops, all at parameter bounds. A world can recur across settings. The review confirmed 18,558 higher and 882 lower fixed mortgage shares for BTC relative to fiat across all fertility levels.

## Linked population and credit, 29 December 2026 UTC

Independent GPT-6.3 Astra reviews covered [model design and interpretation](../studies/linked/METHOD.md), quarterly accounting, estimation and the [linked results](../studies/linked/README.md). The checks are internal and synthetic.

- The design review verified the lags from births to workers and retiree cohorts. The macroeconomic review reproduced a no-shock pilot failure before worker counts changed. The revised grid preserves current-income spending and undamped learning separately and jointly alongside a smoothed reference.
- The accounting review caught an audit that allowed an affordability deficit to be relabelled a goods shortage, a changed pension claim and a changed issuer advance. The closing checks now reconstruct each category. The lending review identified the distribution policy that can leave credit constrained after a loss. The 12.5% retention sensitivity retains all bank failures.
- A streaming audit checked 982,140 quarterly fiat and Bitcoin observations, including every available prefix, and all 3,840 path summaries from the main run at `ee108f9`. It reconciled ownership, monetary and physical flows, age transitions, pension claims, loan servicing and shortage denominators. A missing production window is preserved as an interruption. Its rejected postings require a replay.
- The statistical review reconstructed 51,200 quarterly records for the 0.8 and 1.6 cases and confirmed the endpoint versus cumulative comparison. All 960 follow-up summaries were checked, including each within-regime birth interaction and each fixed-base label twin. With no income shock the birth response alone changed outcomes only in history 53012.

## Canadian labour and productivity, 29 December 2026 UTC

Independent GPT-6.3 Astra reviews examined the [conditional replay](../studies/fit/labour/README.md). The sources were integrated at `67b7e12` and the results at `8744948`. These are internal implementation and economic checks. They provide no external endorsement or historical acceptance.

- Stewardship replayed the 1,833 historical observations and confirmed the reference-period boundaries. The review flagged different vintages and GDP price bases for productivity, the use of business hours per job with national employment, and the lag in the worker denominator. The study quantifies these differences and retains a second denominator calculation. A lag alone cannot restore a historical vintage.
- Economics flagged double counting between measured productivity and the household conversion, residual shocks, and wage normalization. The revised engine adjusts for the opening Fisher basket and reports one-price and zero-residual sensitivities. Across 69,120 arm-quarters of the main development comparison, the reviewer reconciled both household balances, bank deposits and equity, taxes, inventory and capital. The unused opening inflation field now agrees with each prior. Tests cover missing price lags and the first full year.
- Replication rebuilt supply inputs from the raw vectors, reran 2,304 development fiat histories, and checked all 36 result groups, 72 dated errors, annual capital comparisons and paired estimates. Reconstructed numbers agreed within 1e−10. An injected failure revealed that the private history file omitted failed pairs even though the summary withheld the full cell. A failing regression test now requires a failure record in both. No historical simulation failed to execute. The main fiat specification failed five of the eight economic tolerances under each shock law.

## Canada’s investment decline, 29 December 2026 UTC

Independent GPT-6.3 Astra agents reviewed [the investment study](../studies/fit/investment/README.md) and its implementation at `0728e0d`. The checks are internal. They cannot supply external economic endorsement or clear the historical acceptance gate.

- **Data stewardship.** A second delivery format confirmed 144 observations in the long industry series, 60 in the three-year industry breakdown and 54 in the regional and asset partitions. All 24 national investment totals matched the earlier capital study. The geography residual remains explicit. Review clarified the effect of rounding in an early WTI cross-check. Removing post-cutoff inputs left the estimated oil response and training supply unchanged.
- **Economics.** The reviewer reconstructed the price signal from monthly observations and the sector coefficient using a triangular weighting of lagged quarters. Checks covered funding, goods and capital balances, fixed-base twins and both priors across 17,280 synthetic arm-quarters. The calibration output now distinguishes recheck status from passing both batches. The reviewer checked the interpretation of flat prices versus disabling the response from opening and the absence of a separate extraction sector.
- **Replication.** The reviewer audited 2,899 candidate records, reran 512 selected search and recheck histories, 1,536 training checks and 4,096 development histories with independent signal and annual growth calculations. All 448 checked estimates and Monte Carlo errors agreed within 2e−14 points. The annual contributions reconciled in all 16,384 observations. Independent calculations for 192 paths reproduced 2,304 contributions within 6e−14 points. All 5,000 summary records matched the history archive. No candidate passed both calibration batches.

## Canadian industry investment and supplier orders, 30 December 2026 UTC

Three independent GPT-6.3 Astra agents reviewed the [industry extension](../studies/fit/network/README.md). The code was integrated at `9618089`. The work is an internal check of an exploratory specification. The historical gate remains open.

- **Data stewardship.** An independent comparison with Statistics Canada's SDMX responses matched all 168 observations of industry history and all 510 asset entries, including 12 blanks. Fourteen malformed inputs were rejected. The review confirmed the pre-2014 shares, volatility ratios and 87 quarterly price and collateral signals. The provider keeps the missing building observations in its capture and describes the zero allocation assumption. Purchaser assets cannot identify actual contractors.
- **Economics.** The review reconciled 69,120 arm-quarters at the preceding study's parameters. A separate final-fit audit checked 38,912 development arm-quarters across the primary and three temporary experiments. It verified pre-intervention states, plan persistence, queues, capital, goods, wages, deposits and the two distinct credit constraints. The reviewer identified collateral as the binding project ceiling during the fiat episode. Aggregate loan funding remained available. Synthetic tests deliberately impose rationing, production shortages and failure to fund.
- **Numerical replication.** The reviewer independently scored 1,419 candidate records and reran the four selected search and recheck batches. The 96,288 calibration histories include extra finite-difference runs. The audit replayed all 7,680 primary fiat and Bitcoin histories across 30 cells, checked 6,212 summaries including paired differences and verified that the three additional experiments preserved all original results. Reproduction used common production code, with independent aggregation, intervention calculations and timing checks. The production replay also compared each Bitcoin history with its fixed-base twin.

Automated review raised a zero-denominator risk. A new reporting fixture postpones all fresh plans without releasing any. It first exposed an invalid growth calculation and then reproduced the denial-rate division by zero. The report now distinguishes zero deliveries, a zero comparison base and no applications. A release from the backlog counts as an application even without a new proposal.

## Project cancellation, firm settlement and bank losses, 30 December 2026 UTC

Four independent GPT-6.3 Astra agents reviewed the [firm study](../studies/fit/firms/README.md), including the implementation at `92fb915` and the stress and timing extension at `481ad67`. These are internal checks. No G01 acceptance receipt was issued.

- **Economic mechanisms.** The reviewer found false rationing when debt exceeded a falling target and a rounding error at the strict cancellation boundary. New tests reproduced both. The corrected rule distinguishes excess debt from unmet demand and compares annual margins at twelve decimal places. Independently replacing cancellation with deferral reproduced the same three-quarter supplier failure. The reviewer checked the timing and limits of the two supplementary experiments.
- **Accounting.** Independent reconstructions covered 3,498 completed synthetic quarters including 12 defaults and 1,068 inactive firm-quarters. Tests now reject six types of corrupted ledger entries and a one-tick issuer advance with insufficient collateral. The reviewer checked 4,000 generated credit books including explicit failures, plus 90 firm records in the paired stress. Under both regimes bank capital constrained a healthy borrower after the supplier failed.
- **Data and comparisons.** The review found an invalid comparison of a buyer cash shortage with a credit authorization limit. A synthetic example now yields a difference of −27 credit-denied lots instead of −4,705. The report separates these constraints, pairs like anchors across structures and orders matched fields deterministically. The review also checked historical input boundaries, the lagged employment denominator, attribution and training decisions. The earlier [source review](#canadian-industry-investment-and-supplier-orders-30-december-2026-utc) covers the unchanged observations.
- **Numerical replication.** The reviewer independently scored both batches for all 559 candidate records and regenerated 384 selected calibration and fresh training histories. The final audit covered all 8,448 logged records and regenerated 72 development histories with the shared transition and independent aggregation. All 6,912 records in the earlier run retained their common metrics and trajectories after adding two scenarios. No parameter setting met the historical tolerances. Label equality and numerical agreement cannot establish empirical validity.

Automated review found undefined scarcity pricing for a zero-reserve bank. A synthetic opening reproduced division by zero in all three arms. A separate test reproduced a positive-sales supplier with zero opening capital after integer allocation. The firm model now records a terminal failure before either rate rule on zero reserves and rejects an undefined initial plant normalization. The Canadian opening has positive reserves and capital in every industry, and the reserve endowment stays fixed.

## Adaptive expectations and financial vulnerability, 30 December 2026 UTC

Five independent GPT-6.3 Astra reviews covered the [adaptive study](../studies/fit/adaptive/README.md). These are internal implementation checks. Historical acceptance remains open.

- **Sources.** The reviewer independently reconstructed 3,320 corporate observations, 570 expenditure cells, 297 FX months and 63 retained business insolvency cells. Changing later data left training summaries unchanged. Source checks preserved balance-sheet discrepancies, the January 2017 FX splice and the 2015 filing denominator break. The archived filing slice cannot reconstruct the entire original HTML.
- **Economic rules.** Budgeting a coupon with floating-point interest could reduce affordable purchases by a lot. The contractual invoice now sets the line. The reviewer checked revised settlement across 2,680 synthetic firm-quarters. Distributions after sales preserve line repayment and buffers. They can include residual term borrowing. Payout amounts follow rounded behavioral targets. In five of 670 synthetic firm-quarters an exact rational 35% tie would move one tick compared with the floating-point target. Each actual transfer balances. Synthetic searches distinguished dual passes, failed rechecks and no complete candidate.
- **Accounting.** Across 96 synthetic stress cases per arm the reviewer verified stock and flow identities, including 39 unpaid lines followed by default when another quarter was observed. New tests first reproduced spurious coverage cuts attributed to failed borrowers and acceptance of an impossible line. Failed firms now have no coverage cuts and validation checks actual issuance and repayment priority.
- **Discrepancy investigation.** The reviewer reproduced the previous uniform fiat experiment, then ran 128 fiat histories for each new shock distribution. The [diagnosis](../studies/fit/adaptive/diagnosis.md) traces the common return threshold, collapse of proposed orders after zero completions, exposure to the prior bill, reserve feedback, conversion-factor provenance and zero-base problem. Exploratory changes to operating lines and the reserve term produced bank failures. No successful-path comparison was substituted for a failed experiment.
- **Numerical replication.** All 459 search and profile candidates, 10,752 replay records and 9,828 aggregate cells were independently checked against the archives for source revision `7652af3`. A legacy decomposition incorrectly reconstructed the fixed-stock forecast with the fiat prior. A no-cost-shock example exposed a 3.08 log point residual. Using the opening arm’s own prior corrected the price components in 1,024 legacy fixed-stock histories without changing any trajectories. All accounting totals agreed to within 4 × 10⁻¹⁴ absolute error. Both fixed-stock labels matched. This establishes computational consistency only.

Automated review found that a fully undefined interest-coverage series reached numeric validation with a missing median. Regression tests reproduced failures in all four financial inputs, including the two ratios scaled before validation. Initialization now identifies the missing ratio and industry. Direct construction also rejects an undefined balance profile. A second source review found that one undefined year could shorten a 15-year ratio series silently. Each statistic now requires all years for its own ratio. Removing the unsupported seasonal label from the unit field leaves the amounts unchanged. The complete historical calibration basis is unchanged.

## Canadian project renewals and working capital, 30 December 2026 UTC

Four independent GPT-6.3 Astra reviews examined the [renewal study](../studies/fit/renewal/README.md). These are internal checks on an exploratory implementation. Historical acceptance remains open.

- **Economics.** The reviewer reconstructed forecasts, plant stocks and maintenance flows under alternative credit, project and reserve assumptions. This prompted a rotation of firm return differences to prevent a permanent industry advantage, and a correction to reported project returns. The reviewer isolated the [opening financing contraction](../studies/fit/renewal/diagnosis.md) on the corrected settings, including a four-way comparison and a bound on GDP volatility.
- **Accounting.** Independent checks covered 20,480 synthetic firm-quarters, 66 defaults and 13 episodes of bank-wide rationing. The reviewer found that a fully funded payroll could produce one lot too few. A regression first reproduced 126,354 lots when the cash paid for 126,355. After correction all three arms produced 126,355 and 5,400 affordability checks passed. The preliminary search was discarded and both laws were recalibrated. Another example showed why the stressed service forecast can exceed the actual bill even when the firm pays in full. The replay separates forecasts, bills, payments and missed installments.
- **Data.** A separate reconstruction checked 22 source fingerprints, 272 household ratios and all 134 quarterly efficiency changes across the two training calendars. Removing later inputs left the training paths unchanged. The quarterly conversion estimate and investment denominators matched. The [banking source](../studies/fit/renewal/household.md) reports monthly averages during the sample. Even a one-year lag can use information published later. Statistics Canada released [2012 productivity on April 23, 2014](https://www150.statcan.gc.ca/n1/daily-quotidien/140423/dq140423g-eng.htm).
- **Replication.** The reviewer checked the historical targets and independently rescored both batches for all 510 candidates. No candidate passed either batch. All 128 selected search and recheck histories reproduced their means, residuals and Monte Carlo standard errors within 5 × 10⁻¹¹. With all new features reversed, 67 quarters of every inherited state field and transaction matched the prior implementation under both shock laws and all three monetary labels. All 11,520 scheduled arm histories reconciled. The reviewer verified the aggregate and paired statistics, dated errors, conditional denominators and log decompositions, then regenerated 134 complete histories and 10 failures across the 24 law and scenario combinations. A separate economic replay of all 128 uniform fixed-stock paths verified that firms declined to request any projects before underwriting in every scoring quarter.

## Canadian operating credit and production timing, 30 December 2026 UTC

Four independent GPT-6.3 Astra reviews examined the [continuity study](../studies/fit/continuity/README.md). They check internal consistency, economic interpretation and numerical reproduction. The historical acceptance criteria remain unmet.

- **Economics.** The reviewer tested all four financing combinations under both shock laws and all monetary arms. The review prompted revisions to the ceiling after senior commitments and the pricing of incremental credit. The reviewer reconciled 1,608 simulated arm-quarters in the training probe and traced the [opening rebound](../studies/fit/continuity/diagnosis.md) to cash retained and invoices collected by construction and manufacturing firms. The first three changes alone force GDP volatility above tolerance at both selected settings. The review also distinguished the persistent monetary anchor from initial learning and identified which projects stop before a credit decision.
- **Accounting.** Across 64 combinations of financing, production, learning and savings rules, 4,608 completed synthetic transitions reconciled. A separate 192 scheduled histories ended at the expected first-quarter bank failure. With all changes off, 72 histories matched the previous model. The review exposed weaknesses in validation of trade balances, operating lines and restricted savings. All 12 deliberate alterations failed the strengthened checks. No commitment exceeded its allowance in 2,131 increases in borrowing eligibility.
- **Data.** The reviewer checked 12 source fingerprints, the personal deposit identity for 202 months, 68 quarterly deposit ratios and 10,000 independent rational calculations of the restriction. All 24 annual investment comparisons matched within 10⁻¹⁰ percentage points. An independent survey optimizer matched the losses at all 20 gains within 2.68 × 10⁻¹² nats. The fitted anchor weight changes from 0.511 to 0.851 with a further quarter of CPI lag and to zero when six crisis responses are left out. These observations do not identify the corresponding behaviour in a fixed-stock economy.
- **Replication.** The reviewer rescored both batches of 501 candidates and reproduced the 128 selected calibration histories. Both settings have zero random shock amplitudes. The different drifts came from the search paths. The reviewer checked all 13,824 primary histories and 34,752 summary cells, including dated errors, denominators, log contributions and paired comparisons. A separate simulation of 132 histories covered all 15 scenarios and both laws. The additional shock sensitivity produced 3,072 complete histories with 128 distinct GDP trajectories per arm in each case. The reviewer verified 546 supplemental cells against the archive. The integration rerun reproduced both complete archives and summaries with independently recaptured additional sources.

## Canadian opening activity and capital formation, 30 December 2026 UTC

Four independent GPT-6.3 Astra reviews covered the [formation study](../studies/fit/formation/README.md). These are model and reproduction checks. They confer no external economic endorsement.

- **Economics** — An initial probe found an issuer advance crossing the monetary split and a survey projection inconsistent with quarterly learning. Both were corrected. The reviewer verified the immediate retirement of the advance, earlier-quarter invariance to later hours, and the forecast conversion. The independent [opening trace](../studies/fit/formation/opening.md) identified the customer cash shortfall preceding construction defaults. The reviewer also checked the one-time change to supplier weights in underwriting and trade, including the increase in possible self-supply.
- **Accounting** — The review reconciled payroll, investment, outstanding invoices, debt, reserves, wear and term deposits across all three arms. Stress cases included five failed estates, a trade loss and an incomplete run-in. The review led to separate prehistory failure timing and a test that checks the new project rule actually runs. The prior engine reproduced its settlements when the new rules were switched off.
- **Sources** — Independent calculations reproduced 136 activity fields, the five 66-pair demand regressions, all 202 monthly deposit totals and four survey responses. The review checked historical releases, 14 response hashes and 28 altered request or file cases. It identified differences in the source populations, the CPI basket timing and the distinction between a survey estimation lag and the learning calendar.
- **Replication** — The reviewer independently reconstructed all 604 search proposals and losses, selection, 40,672 search histories counted from the design, 19,200 replay records and 99,894 standalone and paired summary cells. Dated errors, eligibility, annual changes and 6,400 fixed-stock comparisons matched. The candidate archives store batch summaries. Separate fresh simulation of the 128 selected search and confirmation histories reproduced the means, errors and Monte Carlo standard errors. The reviewer reconciled the main and payroll order counts and checked the additional supplier scenario's aggregate balances. The supplemental switch has no independent per-world audit. A second clean simulation reproduced the entire supplemental report.

## Canadian working capital and business recovery, 30 December 2026 UTC

Four independent GPT-6.3 Astra reviews covered the [transition study](../studies/fit/transition/README.md). These reviews test economic consistency and numerical reproduction. They confer no external endorsement or empirical admission.

- **Economics** — Review exposed an artificial jump in confidence when a successor's first sale was compared with zero, and returned principal entering household income. The revised engine keeps successor confidence neutral at the first close, uses principal in the liquid balance and uses only interest as income. Independent checks covered seven synthetic scenarios in all three arms. The reviewer also reconstructed the 2,144 household order pairs for the selected uniform search batch and verified every training target. The household order multiplier remains an economic concern.
- **Accounting** — Recovery initially repriced coupons already due. The inherited spread is now preserved until service. The reviewer reconciled 1,664 synthetic quarters across 48 paths, including 12 defaults and reentries, 9,928 diverted orders in lots, 500 setup lots and 208 quarters of arrears. All 18 disabled-control paths matched formation, including six prehistory failures. Additional tests covered 1,000 supplier plans, 25,000 mortgage periods and 10,000 physical capital transitions.
- **Sources** — An apparent services child exceeded its parent in the production account. The calculation now uses the published parent. An independent reconstruction checked 813 finance values, 476 household observations, 876 savings observations and 300 capital observations. Eight altered dates, scales, status codes or precision values were rejected. Three finance archives and six household and capital responses matched across captures. Imputed payroll and the hypothetical mortgage intermediary remain assumptions.
- **Replication** — The reviewer reconstructed 750 candidate settings, both scoring batches and the path counts, checked 1,500 eligibility decisions and independently reproduced the five wear rates and common-variance calculations. The matched replay had 19,968 complete records with no duplicates. Independent calculations checked 52,164 standalone and 98,772 paired summaries, 504 dated trajectory and error groups, 256 full fiat training histories and all fixed-base label comparisons.

## Canadian housing, population and monetary savings, 30 December 2026 UTC

Four independent GPT-6.3 Astra reviews examined the [housing study](../studies/fit/housing/README.md). These checks cover economic logic, source interpretation, internal accounting and reproducibility. The model is underidentified and has no external empirical endorsement.

- **Economic interpretation** — A review identified overseas rental receipts entering resident spending decisions, and the difference between the foreign outlook and the preference for property. The integration excludes earmarked rental income from current orders, separates resident coverage from foreign ownership and isolates the preference change against shared expectations. The reviewer checked 27 synthetic paths, reconstructed the household wealth decomposition in 128 uniform histories and tested the [slower portfolio response](../studies/fit/housing/portfolio.md) in three matched histories. Those three histories exhibited alternating trade directions and price growth under the original timing.
- **Accounting** — The review prompted corrections to foreclosure cash, title availability, valuation of pooled collateral, investor rents, opening failures, the reserve for business reentry and omitted bank and issuer transfers in the income measure. The reviewer reconciled 5,400 synthetic quarter closes across monetary arms and checked the corrected income flows at 270 closes. Realized losses in the elevated external funding runs came from defaults on business credit in the inspected histories. The stress changes the availability of funds for domestic purchases as well as foreign property demand.
- **Data** — An independent reconstruction covered all 91 population dates, 273 regional market quarters and 69 vacancy observations. A second capture matched the ten response fingerprints. All five distribution responses matched after ordering the 57 series metadata objects by vector ID. The reviewer independently reconstructed the wealth and payment measures, checked the five CRTC income inputs and identified the 2016 income denominator for the 2017 payments. The [survey note](../studies/fit/housing/distribution.md) retains the vintage and ranking differences.
- **Replication** — The reviewer reconstructed the scores, counts and decisions for 641 settings spanning 43,040 calibration paths. Both shock laws pass the eight training criteria for multiple settings. The integration replayed all 128 selected search and confirmation histories independently of the archived summaries. The reviewer reconciled the 1,536 supplemental efficiency histories, 1,884 arm summaries and 2,826 contrasts, and re-simulated 24 histories to verify the timing and measurement of the intervention. The independent checks also covered 19,968 main histories, 19,862 arm estimates and 41,126 contrasts. Ten main fiat failures remained visible. In the slower trading experiment the reviewer matched 3,454 estimates and 5,024 contrasts across 3,840 scheduled histories, including 199 failed pairs. All affected comparisons were withheld. Separately, 5,348 adjustments in 30 histories matched the quarter-gap rule. The reviewer reproduced the named cases and the ownership, price and turnover arithmetic.

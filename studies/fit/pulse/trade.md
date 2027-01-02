# What the US export rebound missed

**2 January 2027 · Canada.** In January–October 2026, domestic goods exports to the US rose **4.42%** in current Canadian dollars year over year. Excluding energy, they **fell 1.22%**. Motor vehicles and parts shipped to the US fell 9.14%. The US bought 91.74% of Canadian domestic vehicle and parts exports in those ten months. This is a concentration measure. Customs coverage, origin and US content govern which shipments bear a duty.

## October 2026, released December 8

[Statistics Canada, table 12-10-0175-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210017501) reports domestic exports separately from re-exports. Of C$71.59 billion shipped worldwide, C$47.95 billion went to the US. Shares use each row's own worldwide total. Growth compares October with October 2025. The final column divides the change in US sales by **all Canadian domestic goods exports worldwide in October 2025**, giving percentage points of growth in that total.

| Product group | US share, full 2024 | US share, Oct 2026 | US growth | Other markets | Worldwide growth | US contribution |
|---|---:|---:|---:|---:|---:|---:|
| All goods | 75.80% | 66.98% | +13.39% | +14.06% | +13.61% | +8.99 |
| Energy | 87.95% | 81.82% | +40.09% | +21.15% | +36.22% | +7.78 |
| Vehicles and parts | 94.05% | 90.64% | −8.20% | +48.43% | −4.80% | −0.87 |
| Metal and non-metallic mineral products | 56.55% | 34.83% | +17.45% | +11.19% | +13.29% | +1.02 |
| Forestry, building and packaging | 81.84% | 82.91% | +0.11% | −12.83% | −2.36% | +0.01 |

October vehicle exports to other markets reached C$636 million, against C$6.17 billion to the US. Their growth could only partly offset the US decline. Metal products include precious metals and forestry includes packaging. Neither series isolates a tariff list. Exchange rates, oil and gold prices, production schedules, inventories, US demand and shifts between destinations can change these nominal values. No GDP, real output, welfare or duty estimate follows directly.

## When the rules changed

The replay records 23 selected actions with links to the primary documents. Announcement and legal start are separate fields. An empty announcement date means only the start was coded. Orders overlap, can grant remissions and can exclude goods in transit. Never add their headline rates across product groups.

* **2025.** The [February pause](https://www.whitehouse.gov/presidential-actions/2025/02/progress-on-the-situation-at-our-northern-border/) delayed broad US duties to March 4. The [March 7 CUSMA exemption](https://www.whitehouse.gov/presidential-actions/2025/03/amendment-to-duties-to-address-the-flow-of-illicit-drugs-across-our-northern-border-0c3c/) sharply narrowed them. Separate measures reached steel and aluminum March 12, vehicles April 3, and selected parts May 3. [Canada](https://www.canada.ca/en/department-finance/programs/international-trade-finance-policy/canadas-response-us-tariffs.html) responded March 4, March 13 and April 9, then removed most March measures September 1 while retaining steel, aluminum and vehicle measures. Canadian retaliation affects Canadian import costs directly.
* **2026.** February and July brought changes of US legal authority and continued CUSMA exceptions. April and June changed the metals base and lists. [Section 338](https://www.whitehouse.gov/presidential-actions/2026/10/further-modifying-the-scope-of-products-of-canada-subject-to-the-additional-duties-imposed-to-offset-canadian-discrimination-against-the-commerce-of-the-united-states-with-respect-to-motor-vehicles/) took effect August 22 following a pause. [Canadian countermeasures](https://www.canada.ca/en/department-finance/news/2026/08/list-of-products-from-the-united-states-subject-to-counter-tariffs-effective-september-8-2026.html) began September 8. US lists shifted September 15 and October 30, with [selected bans](https://international.canada.ca/en/global-affairs/corporate/reports/chief-economist/quarterly/fall-2026) September 29.
* **After the data window.** The [December 31 order, clauses 1–4](https://www.whitehouse.gov/presidential-actions/2026/12/strengthening-actions-taken-to-adjust-imports-of-automobiles-and-their-parts-into-the-united-states/) sets 35% for listed Canadian passenger vehicles and core parts, with US content deductions for qualifying CUSMA shipments. A Federal Register notice must set implementation, within a week of its publication. No start date was verified by this review. October cannot measure this change.

## Timing check and next observation

US-bound vehicle sales grew 2.08% year over year in June–July 2026, then 4.45% in August, −4.01% in September and −8.20% in October. July includes the Section 338 announcement and August is only partly exposed. September–October together fell 6.18%, while other destinations rose 34.89%. Even before these policies, September–October 2024 US vehicle exports fell 11.08% while other destinations rose 2.28%. That earlier divergence and the changing product lists defeat a simple causal reading. Section 338 covered selected goods across sectors. Its timing alone does not establish coverage of vehicle exports.

On [January 6](https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf), compare November with November 2025 using a **new** archive and report revisions to October separately. November is the first full month after the October 30 changes. Track US vehicles against other destinations and all US goods excluding energy. Then check the implementation notice and match covered tariff lines to quantities, origin claims, US content, factory output and US demand before estimating a vehicle response.

## Replay

Use the December 8 archive in a private directory. The [live ZIP](https://www150.statcan.gc.ca/n1/tbl/csv/12100175-eng.zip) changes with revisions. The replay checks its SHA-256, section sums, units and both destinations. No network access is needed with the original file.

```sh
export TRADE_RUN=/path/to/private/trade
python -m studies.fit.pulse.trade "$TRADE_RUN"
python -m unittest studies.fit.pulse.test_trade -v
```

The input is 12100175-eng.zip. The generated trade.json contains the source digest, policy sources, all 12 sections and total for 34 months, matched calendar windows for 2024–26 and separate ex-energy results. All dollar inputs are unadjusted customs values in thousands. Other destinations equal world less US. Period comparisons use sums, with 2023 providing the first denominators. The 2024 share is a fixed descriptive reference. This December snapshot includes revisions and cannot represent earlier information sets. No forecast, grade or monetary comparison uses it.

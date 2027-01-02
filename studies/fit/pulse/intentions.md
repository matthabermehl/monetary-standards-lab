# How much did companies spend compared with their plans?

Canadian private capital plans beat carrying the previous year forward in five of seven years. Average absolute error fell from C$14.63 billion to C$9.39 billion. The plans still missed the 2020 fall by C$26.43 billion. **The gap measures a miss against a spending plan. Analyst consensus and the surprise to investors remain unknown.**

## What a reader could know on release day

Take the first annual intentions release for year *t*. Compare its plan with the preliminary amount for *t*−1 printed beside it. Both predict the following annual release’s preliminary estimate for *t*. A positive surprise means spending exceeded the plan. Record the next annual revision separately. Preliminary amounts are survey estimates, sometimes collected before year-end. Survey coverage changes and estimation error can move these numbers even if no business changes a decision.

For example, the [February 2018 private total](https://www150.statcan.gc.ca/n1/daily-quotidien/180228/t001b-eng.htm) implied a decline from 150,120.7 to 148,428.2 in nominal C$ millions. [February 2019](https://www150.statcan.gc.ca/n1/daily-quotidien/190228/t001c-eng.htm) reported 157,227.6, a positive miss of 8,799.4. [February 2020](https://www150.statcan.gc.ca/n1/daily-quotidien/200227/t001b-eng.htm) raised that estimate a further 14,976.2. Using the later figure as the first outcome would more than double the miss.

| Survey series and first outcomes | Years | Flat MAE, C$ millions | Plan MAE | Plan wins |
|---|---|---:|---:|---:|
| Canada, private sector | 2015–21 | 14,627 | 9,393 | 5/7 |
| Manufacturing | 2015–25 | 3,012 | 2,201 | 8/11 |
| Oil and gas extraction | 2015–25 | 6,635 | 3,659 | 8/11 |

MAE averages absolute errors equally by year within a row. On the six private years with both outcomes, plan MAE rose from 9,515 to 12,917 after revision. Flat rose from 14,216 to 17,011. Plan wins fell from four to three. The [2015](https://www150.statcan.gc.ca/n1/daily-quotidien/150706/t001a-eng.htm) and [2016](https://www150.statcan.gc.ca/n1/daily-quotidien/160510/t001a-eng.htm) releases came in July and May. Keeping only February calls from 2017 reduces the private advantage to 11,732 versus 13,990. The 2015 extraction plan also carries Statistics Canada’s caution flag E. The February-only extraction comparison gives 3,697 versus 4,444.

The [private total](https://www150.statcan.gc.ca/n1/daily-quotidien/220225/dq220225a-eng.htm) spans private organizations and excludes government-controlled enterprises. It cannot isolate incorporated businesses. The [2023 table](https://www150.statcan.gc.ca/n1/daily-quotidien/230228/t001c-eng.htm) switches to geography, so leave the 2022 private plan unscored. [Real-time table 34-10-0278-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3410027801) supports a longer replay of Canadian capital expenditures by industry across ownership types. Use manufacturing (31–33) and oil and gas extraction (211) separately. Neither isolates private corporations. They overlap the national sample. The archive’s Release field identifies the original Daily date, even when the archive itself updated later. Exclude [August 2020](https://www150.statcan.gc.ca/n1/daily-quotidien/200811/dq200811b-eng.htm) updates from February calls. None of these current-year surveys can be used at the preceding December.

## One issuer with an earlier forecast

Reuse [Air Canada’s dated Q3 plans and financial statements](../execution/flexibility.md#a-buyers-spending-plan) for next calendar year’s gross cash additions including intangibles. The sample covers the consolidated business including foreign activity. These amounts differ from domestic tangible investment. The six 2013–18 plans missed by C$224 million on average in absolute terms, compared with 654 for trailing cash purchases and 736 for annualized nine-month purchases. For 2015–18 the panel also contains the last published full year at Q3, two calendar years before the target. On those same four calls the plan averaged 204, trailing purchases 649, annualized purchases 818 and last full year 901. Using the immediately preceding full year would introduce future data.

These are management forecasts at a fixed reporting quarter. Earlier guidance may exist. A [September 2015 analyst report](https://www.rbcdirectinvesting.com/_assets-custom/pdf/Qualitative-Equity-Research%20Report-Canada.pdf) discussing a five-year company plan cannot establish a dated consensus for that next-year cash measure. Generalizing beyond one issuer needs comparable plan definitions, statement dates and equivalent outcomes for more buyers. The industry archive scales across sectors, but supplies no company identifiers. This retrospective comparison changes no forecast or calibration.

## Replay

From the repository root choose an external output directory. The compact input panel runs offline.

```sh
python3 -B -m studies.fit.pulse.intentions "$OUTPUT"
python3 -B -m unittest studies.fit.pulse.test_intentions
```

`survey.csv` contains release dates, values, gaps and source URLs. `issuer.csv` includes issuer PDF pages. `scores.csv` compares arms within identical samples. The first arm is the control. Signed errors subtract forecast from outcome. Blank revisions remain unknown.

To check the survey transcription against the publisher, download the eight Daily tables as 2015.htm through 2022.htm and the [full archive](https://www150.statcan.gc.ca/n1/tbl/csv/34100278-eng.zip) as 34100278.zip into an external directory.

```sh
mkdir -p "$RAW"
for stamp in 150706a 160510a 170228c 180228b 190228c 200227b 210226b 220225a
do
  curl -fsSL "https://www150.statcan.gc.ca/n1/daily-quotidien/${stamp%?}/t001${stamp#??????}-eng.htm" -o "$RAW/20${stamp%?????}.htm"
done
curl -fsSL https://www150.statcan.gc.ca/n1/tbl/csv/34100278-eng.zip -o "$RAW/34100278.zip"
python3 -B -m studies.fit.pulse.intentions "$OUTPUT" --verify "$RAW"
```

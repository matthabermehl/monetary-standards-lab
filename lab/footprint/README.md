# I03 resource and footprint accounts

Run the synthetic two-region ledger from the repository root.

```sh
python3 -B -m lab.footprint
python3 -B tools/plan.py verify I03
```

The quantities and terms are invented. The comparison keeps I02 household liquidity, the two-quarter window, the 10% quoted failure probability and the same realized bearing fault. The benchmark offers sealed washers and the engineering case offers modular washers. A bill of materials and explicit energy intensities put physical quantities on their cleared sales, repairs and use. Manufacturing a sealed unit uses 60 kWh and a modular unit uses 10 kWh. Two units deliver 40 kg of laundry over the observation window in both cases. The baseline and engineering cases hold other consumption and payment infrastructure fixed.

| Scenario | Laundry delivered | Nonfinancial CO₂e change from baseline | Added infrastructure CO₂e | Whole-system CO₂e saving |
|---|---:|---:|---:|---:|
| Engineering case | 40 kg | −100 kg | 0 kg | 100 kg |
| 60% nonfinancial rebound | 40 kg | −40 kg | 40 kg | 0 kg |
| 120% nonfinancial rebound | 40 kg | +20 kg | 40 kg | −60 kg |
| Realized parts shortage | 30 kg | −101 kg | 40 kg | Withheld for service loss |
| Exported waste awaiting treatment | 40 kg | −101 kg | 40 kg | Withheld for pending waste |

The two rebound cases impose 60 and 120 additional units of final demand for imported goods. The linked IO table contributes 1 kg CO₂e per unit at the average factor. The whole-system rebound rates are 100% and 160% once the additional infrastructure is included. The first case breaks even on CO₂e and still uses more electricity, water and raw-material equivalents than the baseline. The CLI retains those impacts separately. Rebound is computed for each impact with a positive comparable engineering saving. When the engineering saving is zero or negative, its absolute change remains available.

## Service and physical stocks

The service account reads both I02 service windows, including refused or unaffordable purchases. It checks each window against the original buyer cohort and checks energy against the installed machine, delivered cycles and device intensity. Each buyer-period records requested, delivered and unmet kilograms at five kilograms per cycle. The comparator checks the cohort and each buyer-period, so a buyer losing service cannot be hidden by another buyer's gain. A comparison at zero delivered kilograms has no per-kilogram ratio.

The physical ledger records metal and electronics in grams by region, material and stock pool. Opening raw stocks are the explicitly committed material inputs for the fixture. The replay converts them to new goods or parts before moving them between regions. Two new washers each contain 30 kg steel and 1 kg copper. A paid repair installs 0.5 kg of new steel and removes the same amount of spent bearing material. A separate 4 kg legacy steel unit retires in both arms. The household region exports 4.5 kg of product waste in the full-repair case. The producer region recovers 3.5 kg and disposes of 1 kg. Another 2 kg of infrastructure equipment is discarded and recorded separately. Each cross-border transfer records reciprocal quantities on one movement. Local stocks and global mass close independently. Recovered material stays in secondary stock and earns no assumed credit for avoided extraction. A secondary shipment records trade and preserves the original recovery quantity.

The washer recipe, installed state and mining-equipment schedule supply independent closing inventory checks. Bottom-up material feed and stock movements remain separate from IO upstream raw-material equivalents. The timing leaves the two washer stocks installed, so eventual scrappage and replacement service are outside this window. Exporting material moves responsibility to a destination, and an incomplete treatment chain leaves pending waste and blocks the comparative claim.

## Electricity, IO and payment coverage

The average factors in the household and producer regions are 0 and 1,000 grams CO₂e per kWh. The corresponding marginal factors are 50 and 1,500. They are synthetic settings, with a common factor basis for every comparison. Activity meters feed electricity once. Separate non-electric emissions, water, virgin-material equivalents and discarded mass can be entered as physical extensions. The product trace records one kWh of freight and one kWh of waste treatment when treatment happens. The assumed repair process uses one kWh per delivered repair. The attributed I02 laundry use was 4.8 kWh with the sealed machines and 4.4 kWh with modular machines.

The exact IO system solves `x = A x + y` at declared basic-price units. Rows are suppliers and columns are buyers. There are two sectors with cross-region input coefficients of 1/4 and 1/2. The fixture requires positive value added in every column and checks the solved quantities and origin totals. Final-demand rows already measured bottom-up carry an explicit activity key. Each bought washer has its own exclusion. The replay also excludes the equipment item covered by the infrastructure ledger. Duplicate keys, incompatible attribution and missing exclusion targets stop the account. IO reports final imports, traded intermediates and origin impacts. These indirect extraction and waste estimates are distinct from the explicitly tracked products and equipment.

The fiat and Bitcoin infrastructure scenarios provide the same two-household payment service over the same two quarters. Shared banking consumes 10 kWh in each. Separate fiat settlement, cash, terminals, processing, custody and equipment consume 8 kWh. Bitcoin nodes, custody, layer-two and equipment consume the same 8 kWh before mining. A real subsidy of 30 and fee revenue of 10 at an electricity share and tariff of 1/2 yield 40 kWh. One 1 kW machine operating for 40 hours with cooling multiplier 1 independently yields the same amount. The receiver is the producer-region grid. Equipment acquisition, turnover and disposal are counted with the respective infrastructure. Varying payment count alone leaves modeled mining electricity unchanged. The replay assigns no surplus-power, recovered-heat or recycling credit.

Switching the payment overlay on the same modular fixture keeps product service, stocks and IO consumption fixed and adds 40 kWh and 40 kg CO₂e. The break-even threshold is the positive realized nonfinancial CO₂e saving before this increment. The CLI shows treatment minus baseline emissions for every case and reports whether a comparable climate saving is eligible. Mismatched payment services, lost laundry and pending waste make the difference ineligible. These arithmetic fixtures do not estimate impacts for any observed monetary system, washer market or region.

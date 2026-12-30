# Regional housing market

The market takes physical residential lots already recorded by the transition
model, a national nominal quote, regional household-formation indices and
funded investor order flows. It reports completed homes, starts awaiting
completion, household access, quotes and the next construction signal. The
same rules apply to each monetary arm.

## Opening state and calibration

| Region | Opening stock weight | Relative starting capacity per opening lot | Relative opening land premium |
| --- | ---: | ---: | ---: |
| Vancouver | 7% | 0.80 | 1.50 |
| Toronto | 17% | 0.90 | 1.30 |
| Rest of Canada | 76% | 1.00 | 0.85 |

These weights are illustrative model assumptions. Their geographic shares,
capacity and premiums have no empirical fit. Stock weights sum to one and
integer lots are assigned by largest remainder, with table order used for
ties. Starting weights are proportional to stock weight times capacity. The
land premiums are normalized so their completed-stock-weighted opening mean
is one before rounding. No 2015 or later observations enter this module.

The caller supplies three opening vacancy fractions, ordered as in the table,
and a national land value to structure value ratio `land_ratio`. The caller
can set these using training observations. Completed stock less opening
vacancies determines opening household need. Each region's household index
scales that need to count current households seeking one lot each. An index
of one reproduces opening need. A caller can use an opening-normalized
population index with a stated assumption about household size or supply a
separate household-formation series. The module reads no observations.

At opening, the national quote is split into a common per-lot structure
component and an aggregate land component, using the supplied ratio. The
fixed land endowment in each region is measured in opening-lot equivalents.
Additional homes share this endowment through higher density. If completed
stock falls below the opening lot count, vacant building land retains its
value outside the completed-home collateral mark.

## Quarterly sequence

1. Complete the prior quarter's starts. Depreciation first retires older
   completed lots. Any wear above that opening stock applies to maturing
   projects. Allocate wear by largest remainder against each eligible regional
   stock. Current financed installations enter a one-quarter queue, allocated
   by regional starting weights and the **prior** quarter's construction
   factors. Additions to pipeline require actual delivered lots. Aggregate
   completed stock plus pipeline always changes by installations less wear.
2. Compare regional household need with completed stock. Occupied lots equal
   the lesser count. Vacancy is completed stock without a household.
   Shortage is household need without a completed lot. Real tightness measures
   households above or below the occupancy that would maintain the opening
   vacancy fraction on current stock. The gap is scaled by the larger of
   opening and current stock and limited to one in either direction.
3. Update the land asset mark and quarterly rental quote. A bid is signed
   financed net demand in equivalent purchases per regional stock, including
   any domestic and foreign buyers recognized by the caller. A flow received
   in quarter t first contributes to quote pressure in t+1. Pressure retains
   65% of its previous value and adds the prior bid, limited to 6% of regional
   stock in either direction. Higher annual rates lower real land values and
   dampen the capitalization of financed bids. Greater shelter tightness
   increases both real rents and land values, and can amplify bid pressure.
   Bids affect asset demand. Occupancy comes from household need and completed
   supply.
4. Compute the next construction factors from tightness, carrying rates and
   financed net purchases, bounded from 0.4 to 2. The national factor is
   the mean of the regional factors weighted by starting capacity. The
   upstream investment and delivery system determines how many starts are
   financed and physically possible.

Land and rent adjust by 40% of the gap to their target log marks each
quarter. The real mark targets are bounded between −0.8 and 0.9 in logs for
land and ±0.45 for rent. These anchors limit self-reinforcing markups when
flows persist. The neutral annual rate is an illustrative 4%. The opening
quarterly rent reference is 1% of each region's opening-equivalent structure
and land cost at the current national nominal quote. Rent then responds to
local shelter tightness, with its own adjustment and independent of the
land sale mark. Structure marks follow the national nominal quote directly.
These rules are reduced-form. They omit cross-region moves in response to
price, building-type differences, separate vacancy markets for owners and
tenants, and an estimated construction-capacity schedule.

## Output and reproduction

`Market.stock`, `pending`, `occupied` and each region's `vacant` and
`shortage` are integer physical lots. `Market.price` is the completed-stock
weighted home value per lot, in nominal ticks including land and structure.
`Market.rent` is a quarterly nominal-tick quote per occupied lot, weighted by
current occupancy. With no completed homes the aggregate price uses the
structure quote as a reference. With no occupancy the aggregate rent is zero.
The structure and regional rent quote each have a minimum of one tick.
`Market.value` sums the integer collateral values, with land apportioned
before per-lot rounding. Rounding a per-lot price and multiplying by stock
can give a different mark. The market produces no monetary settlement or
trade entries.

Run the synthetic physical and pricing checks from the repository root
with `python -B -m unittest discover -s studies/fit/housing -v`. These checks
establish chronology, accounting and response direction under the illustrative
settings. Empirical fit and cash settlement require the upstream runner.

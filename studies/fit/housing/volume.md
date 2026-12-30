# Housing and quarterly volume measures

The accounting uses the completed dwelling stock and the closing occupied
quantity in each region. One occupied lot delivers one dwelling service during
the quarter. The regional quarterly rental quote values both actual rental
services and the services that owners receive from occupying their own dwellings.
Vacancy delivers no dwelling service. Dwelling sale prices, loan principal,
and other asset transfers do not price this flow. Residential construction
belongs to investment when delivered. Its physical lots enter the inherited
investment basket at the production quote.

The expenditure account puts the housing flow on both the household and GDP
sides. Household purchases take domestic deliveries less educational exports
plus imported consumer lots. The model prices imports at the local consumer lot
price. The household conversion factor applies to the domestic, imported and
exported consumer lots equally. The education export is a proxy based on
delivered purchases financed by nonresidents. All modeled occupants, including
students, are treated as locally resident for the shelter account. Funding
source is an approximation to the education export boundary. It does not
establish the residency of the purchaser under official accounts or identify
exports of accommodation.

At current prices, household spending plus public use, investment, signed
inventory changes and exports, less imports, equals the value of domestic lot
production less intermediate setup use plus regional occupied rents. Gross
output and final uses must reconcile exactly in integer lots before any price
valuation. The initial row uses the inventory entry implied by that balance
because there is no preceding recorded stock. Business output in this module
drops all occupied dwelling services. It retains construction, public goods
and the same net production ledger. It uses no industry classification.

For each adjacent pair of quarters, the Fisher volume factor is the geometric
mean of two quantity relatives, one valued at the earlier quarter's prices and
one at the later quarter's prices. Each region's earlier and later rent is
applied to the same region's earlier and later occupied lots. Consumer goods
are converted into delivered service units, priced at the production quote
divided by that quarter's conversion factor. Other final lots are priced at
the production quote. The chain spans the opening and every subsequent row.
The first levels value the baskets at opening prices and express them in
opening goods-price units for consumption and production-quote units for GDP
and business output. Each series supplies its own growth rates. Chained levels
are unsuitable for adding or subtracting components.

The price series starts at the opening consumer goods price. Its quarterly
relative divides nominal household expenditure growth by Fisher household
volume growth. This is a consumption deflator with rental-equivalent shelter.
A comparison with all-items CPI is a diagnostic because the model uses current
and prior expenditure weights and values owner-occupied shelter as an imputed
service. The series has no separate mortgage-interest, replacement-cost or
other homeowner-expense component.

Run from the repository root with `../.venv/bin/python -B -m unittest
studies.fit.housing.test_volume -v`. The tests use independent synthetic
basket valuations and the existing growing model without shelter or trade.

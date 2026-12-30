# Quarterly consumption and GDP in the public study

The accounts use settled quarterly flows. Gross domestic lot production less
intermediate setup use equals purchases, procurement, delivered fixed
investment and the change in inventories. The first row provides the dated
opening basket. Its inventory entry comes from the opening flow balance.
Later rows reconcile the difference between two closing inventory stocks
against final sales and net production in physical lots. A liquidation enters
GDP with a negative sign.

Household consumption includes resident purchases from domestic producers,
settled household imports and regional occupied dwelling services. The
domestic goods conversion multiplies physical lots into service units.
Dividing the producer quote by the same factor gives the domestic consumer
price per service unit and preserves actual nominal spending. The import
price uses the settled domestic-currency quote and imports retain their
physical quantities. Exports use domestic producer prices and physical lots.
Regional rents value actual and imputed owner-occupied housing services.
Closing occupied dwellings supply the regional service volumes. Property
resales, land revaluations and mortgage payments are financial or asset
transactions outside these flows.

Government consumption includes delivered procurement, compensation of
public employees and consumption of government fixed capital. Funded hours
weighted by opening compensation determine the volume of public labour
and can yield fractions of a service lot.
Its implicit price is current gross compensation per service unit. The
positive offer-based price when no hours clear can value the other quarter's
hours. Public capital depreciation uses replacement cost at the producer
quote. Government fixed investment is recorded when the capital is delivered
and is included alongside private investment. Procurement and capital
purchases are already part of domestic market production. The production
account adds only public compensation, public depreciation and dwelling
services to net domestic lot production. Taxes, transfers and debt service
enter the financing ledger. They contribute no additional measured output.
The business proxy includes deliveries to government and excludes occupied
dwelling services and government nonmarket value added.

Each pair of quarters supplies the four valuations for a Fisher change. The
quantity relatives use the earlier and later quarter's prices and the Fisher
factor is their geometric mean. The series start from the opening valuation
in opening consumer-price units for consumption and opening producer-quote
units for GDP and business output. The consumption price index starts at
the opening consumer goods price. Its quarterly relative divides nominal
household consumption growth by Fisher consumption volume growth. The result
is a consumption deflator with rental-equivalent shelter, used here as an
all-items CPI proxy.

The `nominal` breakdown gives values in ticks. Imports appear positively in
`imported_goods` and negatively in `imports` at equal values. The
`contribution` breakdown allocates the adjacent-quarter Fisher GDP change
using the Canadian contribution to percentage change formula. For a
component, it weights the quantity change valued at earlier prices by the
nominal GDP relative and the change valued at later prices by the Fisher GDP
relative. The common denominator is current nominal GDP plus the Fisher
relative times prior GDP valued at current prices. The output fields give
decimal contributions. Multiply by 100 for percentage points. The opening
row has zero contributions and each later row's component contributions sum
to its Fisher GDP growth. Chained levels are unsuitable for adding or
subtracting components. Public nonmarket value added is available in both
breakdowns as `public_value_added`. [Statistics Canada's contribution to
percentage change formula](https://www.statcan.gc.ca/en/statistical-programs/document/1303_D10_V2)

Run the synthetic verification from the repository root.

```sh
python3 -B -m unittest studies.fit.public.test_volume -v
```

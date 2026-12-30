# Capital services and project eligibility

The model records integer physical lots in five categories for each purchasing establishment. Installed stock closes at its opening lots less that category's wear plus that category's delivered lots. Wear continues in estates. The replacement queue preserves the underlying maintenance requirement until a delivery restores stock or the establishment exits. Project starts, approvals, credit and delivery are separate events.

## Services and collateral

Business production normalizes each establishment to its imposed opening sales. Tangible business structures and equipment provide one service unit per lot, and installed business intellectual property provides half a unit per lot. The quarter's business capacity multiplies opening sales by the shared labour and efficiency scale and by the fourth root of the establishment's business service ratio relative to opening. An estate supplies zero operating capacity. Residential structures provide housing services through the housing ledger. Government and nonprofit stocks each provide a separate measure of potential service in stock-lot equivalents. These two measures describe capital capacity, because the economy has no separate institutional delivery or utilization observations.

Firm lending uses the tangible business lots as eligible plant. The underwriting quote applies the cash-flow and extraction valuation rules to those eligible lots. A residential title belongs on the housing side and land is tracked separately from installed lots. IP provides an operating service without an assigned resale value for loan collateral. Public and nonprofit capital cannot secure establishment debt. A stock-lot service index is an assumption about relative usefulness within this simulator. The [training source](../transition/capital.md) measures capital stocks and accounting depreciation and does not estimate these service or pledge weights.

## Intentions, queues and deliveries

Each establishment carries its previous expansion plans and the original project cohorts separately by category. A current expansion proposal adds a share of aggregate normal growth to the inherited category plan, adjusts for that category's installed stock plus unpaid maintenance, and uses the existing real producer financing gap. Lagged asset signals scale positive new expansion. Residential plans also use the housing demand factor from the caller. Public and nonprofit orders respond to their own dated demand proxies. A positive relative price change for equipment reduces new tangible business starts only.

Direct extraction business starts use the lagged oil planning impulse times the longer-dated weakness ratio. The supply-side multiplier adjusts other establishments' business starts by the opening share of sales to extraction buyers and the opening share of those buyers' orders designated for business equipment or IP. A supplier with zero exposure receives no adjustment. Extraction residence and institutional portfolios follow their own category demand. The [opening supplier exposure](../formation/projects.md) comes from the model's source-based shipment allocation. Its business split uses the imposed opening investment composition. These model flows identify a first-round channel and do not estimate indirect or import exposure.

The real producer financing gap enters the existing return hurdle along with a quarter of the difference between annual geometric wear for that category and annual wear under the former uniform rate. This is a structural pass-through assumption. It distinguishes the hurdle for faster-wearing IP from tangible assets. Housing demand adds a return adjustment equal to 0.04 times the logarithm of its lagged demand factor. When the replacement deferral control is enabled, business replacements use the buyer's dated sales confidence, and extraction equipment also uses longer-dated oil weakness. Residential and institutional replacements use their respective demand factors. The existing half-start lower bound applies to newly eligible replacement lots. Physical depreciation posts in full even when replacement starts are deferred. Existing cohorts retain the original deadlines and receive the current category hurdle when screened.

The buyer order ceiling retains the opening scale of the existing rule by expressing pledgeable equipment relative to its opening stock. The sales ceiling, bank underwriting, cash settlement and supplier availability remain separate constraints. Approved and delivered lots go to replacement before expansion. Within each priority, largest remainder apportions a partial delivery against approved category amounts. Suppliers settle fungible lots by buyer, so the installed category reflects the buyer's approved use of those goods. Dedicated input recipes, asset-specific prices and delivery lead times would require additional market state. The renewal queue already represents return-dependent deferral and expiry.

The aggregate portfolio reconciles to the common trade and physical ledgers and category plans retain the original assignments for future quarters. Crossing from an earlier engine allocates inherited aggregate cohorts to categories using opening investment weights and carries each cohort's age and deadline. The split also carries the maintenance requirement outside those cohorts.

## Reproduction

From the study checkout, run:

```sh
../.venv/bin/python -B -m unittest studies.fit.housing.test_production -v
```

The synthetic checks exercise category capacity and collateral, the response to an extraction decline and a housing or equipment cost change, partial delivery, queue aging, estate cancellation and exact stock conservation.

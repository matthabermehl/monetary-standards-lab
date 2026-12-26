"""Independent expenditure and industry accounts for the closed country."""

from dataclasses import dataclass
from fractions import Fraction

BASE_GOODS_PRICE = 100
BASE_MATERIAL_PRICE = 20
BASE_ASSEMBLY_WAGE = 120


@dataclass(frozen=True, slots=True)
class NationalAccounts:
    household_goods_ticks: int
    rental_services_ticks: int
    public_goods_ticks: int
    inventory_investment_ticks: int
    construction_investment_ticks: int
    manufacturing_value_added_ticks: int
    construction_value_added_ticks: int
    expenditure_ticks: int
    value_added_ticks: int
    real_expenditure: int
    real_value_added: int

    @property
    def gap_ticks(self):
        return self.expenditure_ticks - self.value_added_ticks

    @property
    def real_gap(self):
        return self.real_expenditure - self.real_value_added

    @property
    def deflator(self):
        if self.real_value_added > 0:
            return Fraction(self.value_added_ticks, self.real_value_added)


def national_accounts(*, entries, public_ticks, factory, price, input_price,
                      housing_goods, housing_started, investment_ticks, public_goods, households):
    """Prices are ticks per good; real flows are valued at opening reference prices."""
    cash = {
        kind: sum(row.paid_ticks for entry in entries if entry.event.kind == kind
                  for row in entry.settlements)
        for kind in ('rent', 'household-goods', 'assembly-wage')
    }
    # Expenditure comes from settled final uses and the change in owned stocks.
    inventory_delta = factory.inventory_close - factory.inventory_open
    material_delta = factory.materials_close - factory.materials_open
    inventory = inventory_delta * price + material_delta * input_price
    investment = investment_ticks
    expenditure = cash['household-goods'] + cash['rent'] + public_ticks + inventory + investment

    # Industry output uses F01 volume and assembly costs observed in the period.
    manufacturing = factory.output * price - factory.materials_used * input_price
    assembly_output = housing_goods * price + cash['assembly-wage']
    assembly = assembly_output - housing_goods * price
    value_added = manufacturing + assembly + cash['rent']

    goods = sum(row.delivered[1].quantity for row in households)
    rentals = sum(row.delivered[0].quantity for row in households)
    real_investment = housing_goods * BASE_GOODS_PRICE + housing_started * BASE_ASSEMBLY_WAGE
    real_expenditure = (
        (goods + public_goods + inventory_delta + rentals) * BASE_GOODS_PRICE
        + material_delta * BASE_MATERIAL_PRICE + real_investment
    )
    real_value_added = (
        (factory.output + rentals) * BASE_GOODS_PRICE
        - factory.materials_used * BASE_MATERIAL_PRICE + housing_started * BASE_ASSEMBLY_WAGE
    )
    result = NationalAccounts(cash['household-goods'], cash['rent'], public_ticks, inventory,
                              investment, manufacturing, assembly, expenditure, value_added,
                              real_expenditure, real_value_added)
    if result.gap_ticks or result.real_gap:
        raise ValueError(f'GDP gap: {result.gap_ticks} ticks, {result.real_gap} base-price units')
    return result

"""Print balanced absolute impacts and the conditional synthetic comparisons."""

from . import example


def main():
    result = example()
    print('case,requested_kg,delivered_kg,unmet_kg,electricity_kwh,co2e_kg,co2e_kg_per_delivered_kg,'
          'water_litres,virgin_equivalent_kg,discarded_kg')
    for label, row in (('baseline', result.baseline), ('equal_service', result.engineering),
                       ('rebound_60', result.realized_60), ('rebound_120', result.realized_120)):
        print(','.join(map(str, (
            label, row.product.requested_kg, row.product.delivered_kg, row.product.unmet_kg,
            row.whole.electricity_kwh, row.whole.co2e_kg, row.per_delivered_kg.co2e_kg,
            row.whole.water_litres, row.whole.virgin_equivalent_grams / 1000, row.whole.discarded_grams / 1000,
        ))))
    print('case,nonfinancial_rebound,whole_system_rebound,break_even_extra_co2e_kg,'
          'whole_system_co2e_change_kg_treatment_minus_baseline,climate_saving_eligible,limits')
    for label, row in (
        ('rebound_60', result.rebound_60), ('rebound_120', result.rebound_120),
        ('parts_shortfall', result.supply_shortfall), ('waste_pending', result.waste_shortfall),
    ):
        threshold = row.break_even_grams_co2e
        print(','.join(map(str, (
            label, row.rebound if row.rebound is not None else '',
            dict(row.whole_system_rebound).get('co2e_grams', ''), threshold / 1000 if threshold is not None else '',
            -row.net_saving.co2e_kg, str(row.net_saving_claimable).lower(), '+'.join(row.limits),
        ))))


if __name__ == '__main__':
    main()

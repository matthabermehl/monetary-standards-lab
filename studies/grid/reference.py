"""Replay the earlier, deliberately simpler 80 single-age cohort illustration."""
from itertools import product


def cases():
    for fertility, productivity, rule, years in product(
        (1.4, 2., 2.4), (0., .01), ('fixed_spending', 'target_200', 'target_250'), (40, 80)
    ):
        yield dict(fertility=fertility, productivity=productivity, rule=rule, years=years)


def run(fertility, productivity, rule, years):
    cohorts = [1.] * 80
    for _ in range(years):
        cohorts = [sum(cohorts[25:35]) * fertility / 20, *cohorts[:-1]]
    workers, retired = sum(cohorts[20:65]), sum(cohorts[65:])
    efficiency = (1 + productivity)**years
    output = workers * efficiency
    cpi = 45 / output if rule == 'fixed_spending' else (1 + {'target_200': .02, 'target_250': .025}[rule])**years
    return dict(population=sum(cohorts), workers=workers, retirees=retired,
                output_index=output/45, per_person_index=output/45*80/sum(cohorts),
                workers_per_retiree=workers/retired, pension_cost_share=.5*retired/workers,
                cpi_index=cpi, inherited_payment_share=.2/(cpi*efficiency))

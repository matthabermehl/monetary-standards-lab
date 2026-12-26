"""Print the booked six-quarter synthetic country."""

from . import run


def main():
    print('quarter,output,factory_workers,housing_starts,housing_deliveries,inventory,good_price,'
          'cpi,loan_draw,loan_service,treasury_cash,public_arrears,nominal_gdp,real_gdp,cash_gap,gdp_gap')
    for row in run().quarters:
        print(','.join(map(str, (
            row.quarter, row.factory.output, len(row.factory.employed), row.housing_started,
            row.housing_delivered, row.factory.inventory_close, row.price_ticks,
            row.transaction_cpi_ticks if row.transaction_cpi_ticks is not None else '',
            row.credit.draw_ticks, row.credit.service_ticks, row.fiscal.closing_cash_ticks,
            row.fiscal.public_arrears_ticks, row.accounts.value_added_ticks, row.accounts.real_value_added,
            row.cash_gap_ticks, row.accounts.gap_ticks,
        ))))


if __name__ == '__main__':
    main()

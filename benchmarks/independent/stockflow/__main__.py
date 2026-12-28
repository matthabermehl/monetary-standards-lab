"""Print exact event rows and optionally verify the production financial replay."""
import argparse
from dataclasses import asdict
import json

from .model import compare, replay, scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=('default', 'repay', 'internal'), default='default')
    parser.add_argument('--compare', action='store_true', help='compare all financial rows with E03')
    args = parser.parse_args()
    case = scenario(default=args.case != 'repay', external_credit=args.case != 'internal')
    rows = replay(case)
    if args.compare:
        from .adapter import production_replay

        compare(rows, production_replay(case))
    for row in rows:
        report = asdict(row)
        report['household_credit_ticks'] = row.household_credit
        report['real_household_credit_baskets'] = str(row.real_household_credit)
        print(json.dumps(report, sort_keys=True, default=str))
    if args.compare:
        print(json.dumps({'matched_e03_financial_rows': len(rows)}))


if __name__ == '__main__':
    main()

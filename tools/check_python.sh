#!/bin/sh
# Run from the repository root with the reference Python dependencies installed.
set -eu
python3 -B tools/plan.py check
python3 -B tools/oracle.py
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.replay_transfers
for suite in checks/test_*.py; do
  task=$(basename "$suite" .py)
  task=${task#test_}
  case "$task" in
    A03|F01|G02) continue ;; # isolated Julia and HANK environments
    G01) continue ;; # full historical replay needs the external Canadian archives
  esac
  python3 -B tools/plan.py verify "$task"
done
python3 -B -m tools.check_country
python3 -B -m unittest studies.fit.test_recovery -v
python3 -B -m unittest studies.fit.search.test_search studies.fit.canada.test_panel \
  studies.fit.canada.test_experiment studies.fit.origins.test_score studies.fit.vintages.test_daily -v
python3 -B -m unittest benchmarks.independent.fiat.test_fiat \
  benchmarks.independent.stockflow.test_stockflow -v
python3 -B -m unittest studies.fit.cpi.test_archive studies.fit.shares.test_nominal \
  studies.fit.growing.test_credit studies.fit.growing.test_model studies.fit.growing.test_fit \
  studies.fit.growing.test_development -v
GROWTH_SOURCE="$PWD" python3 -B -m unittest discover -s studies/grid -t . -v
python3 -B -m unittest discover -s studies/linked -t . -v
python3 -B -m unittest discover -s studies/fit/labour -t . -v
python3 -B -m unittest discover -s studies/fit/investment -t . -v
python3 -B -m unittest discover -s studies/fit/network -t . -v
python3 -B -m unittest discover -s studies/fit/firms -t . -v
python3 -B -m unittest discover -s studies/fit/adaptive -t . -v
python3 -B -m unittest discover -s studies/fit/renewal -t . -v
python3 -B -m unittest discover -s studies/fit/continuity -t . -v
python3 -B -m unittest discover -s studies/fit/formation -t . -v
python3 -B -m unittest discover -s studies/fit/transition -t . -v
python3 -B -m unittest discover -s studies/fit/housing -t . -v
python3 -B -m unittest discover -s studies/fit/public -t . -v
python3 -B -m unittest discover -s studies/fit/fiscal -t . -v
python3 -B -m unittest discover -s studies/fit/rolling -t . -v
python3 -B -m unittest discover -s studies/fit/yearahead -t . -v
python3 -B -m unittest discover -s studies/fit/signals -t . -v
python3 -B -m unittest discover -s studies/fit/disclosure -t . -v
python3 -B -m unittest discover -s studies/fit/execution -t . -v
python3 -B -m unittest discover -s studies/fit/pulse -t . -v
python3 -B -m unittest discover -s studies/fit/direction -t . -v

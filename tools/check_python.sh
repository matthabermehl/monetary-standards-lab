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
  if [ "$task" != A03 ] && [ "$task" != F01 ]; then
    python3 -B tools/plan.py verify "$task"
  fi
done
python3 -B -m tools.check_country
python3 -B -m unittest studies.fit.test_recovery -v

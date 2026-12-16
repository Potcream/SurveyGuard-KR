#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python -B -m unittest discover -s toolkit -v
node toolkit/test_studio.cjs
node toolkit/test_ime_harness.cjs
node mock-survey/test_r2_redteam.cjs
python -B -m unittest discover -s benchmark -v
python -B -m unittest discover -s benchmark/trackz -v
python -B -m unittest discover -s benchmark/trackb -v
python -B -m unittest discover -s benchmark/trackc -v
python -B -m unittest discover -s benchmark/trackc2 -v
python -B -m unittest discover -s benchmark/trackd -v
python -B -m unittest discover -s field-study -v
python -B -m unittest discover -s detector -v
python -B -m unittest discover -s auditor -v
python -B benchmark/bench.py analyze \
  mock-survey/sample.csv templates/sample.csv datasets/survey.csv \
  datasets/reversal.csv benchmark/fixture/common.csv benchmark/local/common.csv \
  benchmark/subscription/common.csv benchmark/browser/common.csv benchmark/defense/common.csv

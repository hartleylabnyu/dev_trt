#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 analysis/model_comparison/build_figureS7.py
python3 - <<'PY'
import pandas as pd
from pandas.testing import assert_frame_equal
actual = pd.read_csv('outputs/figures/figureS7_model_comparison.csv')
reference = pd.read_csv('analysis/model_comparison/reference_figureS7_model_comparison.csv')
assert_frame_equal(actual, reference, check_exact=True)
assert actual.groupby('task').size().to_dict() == {'RISK': 7, 'PIT': 6, 'Two-step': 5}
print('PASS: all 18 S7 rows exactly match the saved comparison table.')
PY

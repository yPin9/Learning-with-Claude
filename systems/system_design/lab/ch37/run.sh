#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }

echo "--- luck"; py ch37/luck.py
echo "--- questions"; py ch37/calibration.py
echo "--- sample"; py ch37/calibration.py ch37/sample.csv
echo "--- blind"; py ch37/review.py --blind
echo "--- review"; py ch37/review.py
echo "--- tripwires"; py ch37/tripwires.py
echo "--- adr"; py -m ch32.adr_lint --today 2027-01-04 ch37/adr
echo "--- teeth"; py ch37/teeth.py
if [ -f ch37/mine.csv ]; then echo "--- mine"; py ch37/calibration.py ch37/mine.csv; fi

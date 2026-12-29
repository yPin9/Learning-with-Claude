#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch00/doctor.ts
node ch00/three-tools.ts
node tools/repro.ts FE-12

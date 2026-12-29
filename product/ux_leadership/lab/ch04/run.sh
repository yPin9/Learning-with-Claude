#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch04/talk_ratio.py
uv run --quiet python ch04/lint_questions.py --score data/interviews/I0*.md
uv run --quiet python ch04/lint_questions.py ch04/i05_rewritten.md
uv run --quiet python ch04/lint_questions.py ch04/passes_but_bad.md

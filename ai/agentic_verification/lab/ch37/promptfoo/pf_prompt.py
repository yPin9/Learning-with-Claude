"""promptfoo 的提示函式：依測試的 vars.task 組出 Ch 35 那一題的提示（和 Inspect 用同一個 build_prompt）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness_common import TASKS, build_prompt  # noqa: E402


def create_prompt(context: dict) -> str:
    return build_prompt(TASKS / context["vars"]["task"])

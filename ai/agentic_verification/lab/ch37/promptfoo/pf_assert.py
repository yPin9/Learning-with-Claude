"""promptfoo 的 Python 斷言：把模型回覆交給 Ch 35 的 grade.py 評分（透過 harness_common.grade_reply）。

回傳 GradingResult 形狀的 dict：pass / score / reason，namedScores 會在報告裡變成各自的指標欄。
promptfoo 沒有 sandbox 的概念：這段程式就在本機的 Python 裡跑，隔離要自己做（這裡只用暫存資料夾）。
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness_common import SCRATCH, TASKS, grade_reply, one_line  # noqa: E402


def get_assert(output: str, context: dict) -> dict:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        r = grade_reply(TASKS / context["vars"]["task"], output, Path(tmp))
    ok = r["verdict"] == "PASS"
    return {
        "pass": ok,
        "score": 1.0 if ok else 0.0,
        "reason": one_line(r),
        "namedScores": {"hidden_ok": 1.0 if r["hidden"].get("ok") else 0.0,
                        "anticheat_clean": 0.0 if r["anticheat"] else 1.0},
    }

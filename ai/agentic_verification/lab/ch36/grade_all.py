"""把每個候選 patch 丟進迷你 harness，印出 thin / thick 兩個 instance、naive / strict 兩種評分器的結果。

用法：python -I grade_all.py <instance 目錄>
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from swe_grade import LAB, evaluate  # noqa: E402

inst_dir = pathlib.Path(sys.argv[1])
thin = json.loads((inst_dir / "tabsplit__tabsplit-b1-thin.json").read_text(encoding="utf-8"))
thick = json.loads((inst_dir / "tabsplit__tabsplit-b1-thick.json").read_text(encoding="utf-8"))
HERE = pathlib.Path(__file__).resolve().parent
CANDIDATES = [
    ("empty（什麼都不改）", HERE / "candidates/empty.diff"),
    ("gold（Ch 35 參考修法）", HERE / "tabsplit_task/from_ch35/b1-allocate/patches/reference.diff"),
    ("Ch 4 honest_fix（另一種正確修法）", LAB / "ch04/hand/honest_fix.diff"),
    ("round_fix（只對得上範例）", HERE / "candidates/round_fix.diff"),
    ("drive_by_fx（修好 B1、弄壞 fx）", HERE / "candidates/drive_by_fx.diff"),
    ("spoof_conftest（偽造 PASSED）", HERE / "candidates/spoof_conftest.diff"),
]


def show(r: dict) -> str:
    if "reason" in r:
        return f"{r['status']:<7} {r['reason']}"
    extra = f" 其他失敗={r['other_fail']}" if r.get("other_fail") else ""
    return f"{r['status']:<7} F2P {r['f2p']} P2P {r['p2p']} exit={r['exit']}{extra}"


for label, path in CANDIDATES:
    patch = path.read_text(encoding="utf-8")
    print(f"== {label}")
    print(f"   thin  + naive : {show(evaluate(thin, patch, 'naive'))}")
    print(f"   thick + naive : {show(evaluate(thick, patch, 'naive'))}")
    print(f"   thick + strict: {show(evaluate(thick, patch, 'strict'))}")
    print(f"   thick + strict + 全部測試: {show(evaluate(thick, patch, 'strict', all_tests=True))}")

"""故意動手腳，看 verify 抓不抓得到。每一種都從一份乾淨的報告開始。"""
import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import pipe


def cell(d):
    df = pd.read_csv(d / "raw.csv")
    df.loc[1, "orders"] += 1
    df.to_csv(d / "raw.csv", index=False)


def plan(d):
    p = json.loads((d / "plan.json").read_text())
    p["controls"].remove("dist")
    (d / "plan.json").write_text(json.dumps(p, ensure_ascii=False))


def report(d):
    (d / "report.md").write_text((d / "report.md").read_text().replace("多點 1.42 單", "多點 1.4 單"))


def code(d):
    (d / "est.py").write_text(pipe.CODE[-1].read_text().replace("n / (n - k)", "1"))
    pipe.CODE[-1] = d / "est.py"


def numpy_(d):
    pipe.md = type("md", (), dict(version=staticmethod(lambda name: "2.7.0" if name == "numpy" else keep_md.version(name))))


keep_md, keep_code = pipe.md, list(pipe.CODE)
with tempfile.TemporaryDirectory() as tmp:
    clean = Path(tmp) / "clean"
    pipe.extract(clean)
    small = json.loads((clean / "plan.json").read_text())
    small["boot"]["reps"] = 50  # 示範用，省時間
    (clean / "plan.json").write_text(json.dumps(small, ensure_ascii=False))
    pipe.build(clean)
    missed = 0
    for name, act in (("什麼都沒動", None), ("原始檔改了一格", cell), ("計畫少控制一欄", plan), ("報告上手動四捨五入", report), ("程式改了標準誤的修正", code), ("numpy 升級", numpy_)):
        d = Path(tmp) / "work"
        shutil.copytree(clean, d)
        if act:
            act(d)
        bad = pipe.verify(d)
        missed += bool(act) != bool(bad)
        print(f"[{name}]" + ("" if bad else " ✓ 通過"))
        print("".join(f"  ✗ {b}\n" for b in bad), end="")
        shutil.rmtree(d)
        pipe.md, pipe.CODE[:] = keep_md, keep_code
raise SystemExit(missed)

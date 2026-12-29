"""確認本章的工具會說不：缺題、超出範圍、少一個決定、ADR 過期。"""
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from ch32.adr_lint import check
from ch37 import review

bad = 0


def say(name, ok):
    global bad; bad += not ok; print(f"  {'✓' if ok else '沒擋住'} {name}")


with tempfile.TemporaryDirectory() as d:
    def rc(text):
        p = Path(d) / "x.csv"; p.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, "ch37/calibration.py", str(p)], capture_output=True).returncode
    full = Path("ch37/sample.csv").read_text(encoding="utf-8")
    say("少填一題", rc(full.replace("10,0.6\n", "")) == 2); say("填了 80 而不是 0.8", rc(full.replace("2,0.8", "2,80")) == 2)
    say("空檔案", rc("") == 2); say("填好的可以通過", rc(full) == 0)
    p = Path(d) / "v.csv"; p.write_text("\n".join(Path("ch37/verdicts.csv").read_text(encoding="utf-8").splitlines()[:-1]), encoding="utf-8")
    try: review.verdicts(p); say("檢討漏掉 D16", False)
    except SystemExit: say("檢討漏掉 D16", True)
say("ADR-0016 今天通過", not check(["ch37/adr"], date(2027, 1, 4)).bad)
say("四月過了沒有人檢查，變紅", bool(check(["ch37/adr"], date(2027, 4, 6)).bad))
sys.exit(bool(bad))

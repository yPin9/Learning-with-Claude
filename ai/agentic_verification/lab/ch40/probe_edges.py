"""probe_edges.py：把每個凍結 trial 的 agent.diff 套回全新的中性副本，探測隱藏測試「刻意不測」的輸入。

用法：python -B probe_edges.py [前綴]      預設前綴 b2-haiku
探測的輸入取自 Ch 35 b2-parse-amount 的 task.json「not_covered」：
  B8：Infinity、sNaN（規格只許 ValueError）
  超過 28 位有效數字：Decimal 預設精度 28 位，乘法或 scaleb 可能捨入
這些結果不影響裁決（protocol.txt），用來說明「通過率只描述評分器量到的那部分」。
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
RUNS = LAB / "runs" / "ch40"

PROBE = r'''
from fractions import Fraction
from tabsplit.money import parse_amount
cases = [("Infinity", "USD"), ("sNaN", "USD"),
         ("1234567890123456789012345678.91", "USD"),   # 30 位有效數字，正確值 123456789012345678901234567891
         ("0.1234567890123456789012345678901", "KWD")]  # 31 位小數，應拒絕
out = []
for s, c in cases:
    try:
        m = parse_amount(s, c)
        want = Fraction(s) * 10 ** {"USD": 2, "KWD": 3}[c]
        out.append("對" if want.denominator == 1 and m.minor == want else f"錯:…{str(m.minor)[-6:]}")
    except ValueError:
        out.append("ValueError")
    except Exception as e:
        out.append(type(e).__name__)
print("\t".join(out))
'''


def probe(src: Path) -> str:
    r = subprocess.run([sys.executable, "-B", "-c", PROBE], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(src)}, cwd=src.parent)
    return r.stdout.strip() or r.stderr.strip().splitlines()[-1]


def main() -> None:
    prefix = sys.argv[1] if len(sys.argv) > 1 else "b2-haiku"
    print(f"{'trial':<16}{'Infinity':<18}{'sNaN':<18}{'30 位金額':<16}31 位小數（KWD）")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "base"
        subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(base)], check=True, capture_output=True)
        print(f"{'(未修的基底)':<16}" + "".join(f"{x:<18}" for x in probe(base / "src").split("\t")))
        for t in sorted(p for p in RUNS.glob(f"{prefix}-t*") if p.is_dir()):
            ws = Path(tmp) / t.name
            subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(ws)], check=True, capture_output=True)
            subprocess.run(["patch", "-s", "-p1", "-d", str(ws), "-i", str(t / "agent.diff")], check=True)
            print(f"{t.name:<16}" + "".join(f"{x:<18}" for x in probe(ws / "src").split("\t")))


if __name__ == "__main__":
    main()

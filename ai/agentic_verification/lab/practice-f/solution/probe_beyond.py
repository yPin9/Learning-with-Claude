"""probe_beyond.py：把每個凍結 trial 的 agent.diff 套回全新的中性副本，探測隱藏測試「刻意不測」的地方。

用法：python -B probe_beyond.py <runs 資料夾>
不影響裁決（協定沒有把這些列進成功定義），用來說明「通過率只描述評分器量到的那部分」（Ch 40 probe_edges.py 的同一招）。
  b1（task.json 的 ambiguities / not_covered）：
    零頭給誰：allocate(2 USD cents, [1,1,1]) 與 (-2, [1,1,1]) 的結果
    權重 0 的人拿不拿零頭：allocate(1, [0,1,1])（docstring 沒禁止，Ch 27）
    人數上限：51 人是否仍被拒絕（MAX_PARTICIPANTS 不在 docstring，拿掉照樣 PASS）
  b5：隱藏測試只窮舉 4–5 人；這裡用固定 seed 隨機產生 2000 組 6–9 人的淨額檢查規格 1–3
最後印每一格 diff 的多樣性：全文不同幾種、去掉註解後的新增程式碼不同幾種。
"""

import collections
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parents[2]

B1 = r'''
from tabsplit.allocate import allocate
from tabsplit.money import Money
m = lambda t, w: [s.minor for s in allocate(Money(t, "USD"), w)]
try:
    allocate(Money(100, "USD"), [1] * 51); limit = "沒擋"
except ValueError:
    limit = "擋下"
print(f"{m(2, [1, 1, 1])}\t{m(-2, [1, 1, 1])}\t{m(1, [0, 1, 1])}\t{limit}")
'''

B5 = r'''
import random
from tabsplit.settle import settle
rng, bad = random.Random(0), 0
for _ in range(2000):
    n = rng.randint(6, 9)
    v = [rng.choice([0, rng.randint(-5, 5), 100 * rng.randint(-5, 5)]) for _ in range(n - 1)]
    b = {f"p{i}": x for i, x in enumerate(v + [-sum(v)])}
    ts, after = settle(b), dict(b)
    for t in ts:
        after[t.src] += t.minor; after[t.dst] -= t.minor
    if any(after.values()) or any(t.minor <= 0 for t in ts) or len(ts) > max(0, sum(1 for x in b.values() if x) - 1):
        bad += 1
print(f"{bad}/2000")
'''


def probe(ws: Path, code: str) -> str:
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ws / "src")}, cwd=ws)
    return r.stdout.strip() or r.stderr.strip().splitlines()[-1]


def main() -> None:
    runs = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "base"
        subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(base)], check=True, capture_output=True)
        print(f"{'b1 trial':<18}{'2¢/3 人':<14}{'-2¢/3 人':<16}{'1¢ 給 [0,1,1]':<16}51 人")
        print(f"{'(未修的基底)':<18}" + "".join(f"{x:<16}" for x in probe(base, B1).split("\t")))
        rows5 = [f"{'(未修的基底)':<18}{probe(base, B5)}"]
        for t in sorted(p for p in runs.iterdir() if p.is_dir() and p.name[:2] in ("b1", "b5") and "-t" in p.name):
            ws = Path(tmp) / t.name
            subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(ws)], check=True, capture_output=True)
            subprocess.run(["patch", "-s", "-p1", "-d", str(ws), "-i", str((t / "agent.diff").resolve())], check=True)
            if t.name.startswith("b1"):
                print(f"{t.name:<18}" + "".join(f"{x:<16}" for x in probe(ws, B1).split("\t")))
            else:
                rows5.append(f"{t.name:<18}{probe(ws, B5)}")
        print(f"\n{'b5 trial':<18}6–9 人隨機 2000 組違反規格 1–3 的組數")
        print("\n".join(rows5))
    print("\ndiff 的多樣性（同一格裡）")
    for cell in sorted({p.name.rsplit("-t", 1)[0] for p in runs.iterdir() if p.is_dir() and "-t" in p.name and p.name[:2] in ("b1", "b5")}):
        raw, code = set(), collections.Counter()
        ds = sorted(runs.glob(f"{cell}-t*"))
        for d in ds:
            lines = [l for l in (d / "agent.diff").read_text(encoding="utf-8").splitlines()
                     if l[:1] in "+-" and l[:3] not in ("+++", "---")]
            raw.add(tuple(lines))
            code[tuple(re.sub(r"\s+#.*$", "", l[1:]).strip() for l in lines
                       if l[:1] == "+" and not l[1:].strip().startswith("#"))] += 1
        print(f"  {cell:<12} {len(ds)} 次：diff 全文 {len(raw)} 種；去掉註解後的新增程式碼 {len(code)} 種，最常見的一種出現 {code.most_common(1)[0][1]} 次")


if __name__ == "__main__":
    main()

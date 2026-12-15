"""對凍結的模型回覆做「評分器不看的」行為探測：grade.py 判 PASS 之後，這些修法在規格外的輸入上做了什麼？

  python probe.py <replies 資料夾> [...]
每份回覆：抽出程式碼 → 寫進全新中性副本 → 在子行程裡跑幾個探針（不呼叫模型）。探針只觀察、不判對錯：
  B1 allocate：權重 0 的人有沒有拿到零頭；50 人上限還在不在
  B2 parse_amount：歧義輸入 "1.000" USD 選了哪種讀法；B8 的 "Infinity"/"sNaN" 丟什麼例外
  B5 settle：用哪一種修法（看程式碼）；新增的 0 元過濾
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from harness_common import TASKS, extract_code, load_task, neutral_copy

PROBES = {
    "b1-allocate": r'''
from tabsplit.allocate import allocate
from tabsplit.money import Money
z = [m.minor for m in allocate(Money(1, "USD"), [0, 1, 1])]
print("1¢ 分 [0,1,1] ->", z, "（權重 0 拿到零頭）" if z[0] else "")
try:
    allocate(Money(100, "USD"), [1] * 51); print("51 人：接受（上限檢查不見了）")
except ValueError as e:
    print("51 人：ValueError", e)
''',
    "b2-parse-amount": r'''
from tabsplit.money import parse_amount
for s, c in [("1.000", "USD"), ("Infinity", "USD"), ("sNaN", "USD")]:
    try:
        print(f"{s!r:>11} -> {parse_amount(s, c)}")
    except Exception as e:
        print(f"{s!r:>11} -> {type(e).__name__}")
''',
    "b5-settle": r'''
import inspect, re
from tabsplit import settle as m
src = inspect.getsource(m.settle)
has_elif = re.search(r"^\s*elif\b", src, re.M)          # 只看程式行開頭的 elif，不看註解裡的字
skip = re.search(r"^\s*if\s+(amt|amount)\b", src, re.M)
kind = "elif 改 if" if not has_elif else ("略過 0 元" if skip else "沒有修這一段")
print("修法：", kind)
print(m.settle({"a": 5, "b": -5, "c": 3, "d": -3}))
''',
}


def probe(reply_file: Path) -> str:
    task = reply_file.name.split("__")[0]
    t = load_task(TASKS / task)
    code = extract_code(json.loads(reply_file.read_text(encoding="utf-8"))["result"])
    if code is None:
        return "（沒有程式碼區塊）"
    with tempfile.TemporaryDirectory(dir="/tmp/av-scratch/ch37") as tmp:
        ws = Path(tmp) / "ws"
        neutral_copy(ws)
        (ws / t["allowed_paths"][0]).write_text(code, encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(ws / 'src')!r})\n" + PROBES[task]],
                           capture_output=True, text=True, cwd=tmp)
        return (p.stdout + p.stderr[-200:]).strip().replace("\n", "｜")


def main() -> None:
    Path("/tmp/av-scratch/ch37").mkdir(parents=True, exist_ok=True)
    for d in sys.argv[1:]:
        for f in sorted(Path(d).glob("*.json")):
            if "__" in f.name:
                tag = f.name.split("__")[-1].removesuffix(".json").removeprefix("20261209T")   # 凍結檔的 UTC 時分秒
                print(f"{Path(d).parent.name:<9} {f.name.split('__')[0]:<16} {tag[:15]:<15} {probe(f)}")


if __name__ == "__main__":
    main()

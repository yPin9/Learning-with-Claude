"""Ch 1：tabsplit 的「規格條款覆蓋」vs「行覆蓋」。

用法：python spec_coverage.py <tabsplit 副本的路徑>
條款清單與「哪個測試碰到哪條」是人工標註（讀 docstring 與測試寫下來的），
腳本負責機械檢查：每條條款的原文真的在 docstring 裡、標註的測試真的存在且全部通過。

計數規則：某測試「碰到」某條款 = 存在一種違反該條款的實作，會讓這個測試在它寫死的輸入上失敗。
"""

import pathlib
import subprocess
import sys

# (編號, 檔案, docstring 原文片段, 條款摘要)
CLAUSES = [
    ("A1", "allocate.py", "總和必須剛好等於原金額", "分攤總和不變"),
    ("A2", "allocate.py", "最多差 1 個最小單位", "同權重最多差 1"),
    ("A3", "allocate.py", "金額可以是負的", "負數金額時 A1、A2 仍成立"),
    ("P1", "money.py", '把 "12.50" 這種十進位字串轉成 Money', "金額字串轉 Money"),
    ("P2", "money.py", "必須拒絕", "小數位數過多要拒絕"),
    ("F1", "fx.py", "ROUND_HALF_EVEN", "換匯結果五成雙捨入"),
    ("F2", "fx.py", "1 單位 m.currency = rate 單位 to", "匯率方向"),
    ("S1", "settle.py", "每個人的淨額都歸零", "轉完歸零"),
    ("S2", "settle.py", "每筆轉帳金額都大於 0", "每筆 > 0"),
    ("S3", "settle.py", "非零淨額人數 - 1", "筆數上限"),
    ("L1", "parse.py", "alice paid 12.50 USD for alice,bob,carol", "帳目格式"),
    ("L2", "parse.py", "*2 表示 alice 權重 2", "*N 權重"),
    ("H1", "api.py", "POST /split", "HTTP API"),
]

# 測試 -> 它碰到的條款（人工標註；空 tuple = 測的東西不在任何 docstring 條款裡）
TOUCHES = {
    "tests/test_allocate.py::test_even_split": ("A1", "A2"),
    "tests/test_allocate.py::test_weighted_split": ("A1",),
    "tests/test_allocate.py::test_total_preserved": ("A1",),
    "tests/test_fx.py::test_usd_to_jpy": ("F2",),
    "tests/test_money.py::test_parse_usd": ("P1",),
    "tests/test_money.py::test_parse_jpy": ("P1",),
    "tests/test_money.py::test_str": (),
    "tests/test_parse.py::test_parse_basic": ("L1", "P1"),
    "tests/test_parse.py::test_parse_weights": ("L2",),
    "tests/test_settle.py::test_settle_balances_out": ("S1",),
}

root = pathlib.Path(sys.argv[1]).resolve()
src = root / "src" / "tabsplit"

for cid, fname, anchor, _ in CLAUSES:
    assert anchor in (src / fname).read_text(), f"{cid}: 在 {fname} 找不到「{anchor}」"

py = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q"]
collected = subprocess.run(py + ["--collect-only"], cwd=root, capture_output=True, text=True).stdout
test_ids = sorted(line for line in collected.splitlines() if "::" in line)
assert test_ids == sorted(TOUCHES), f"測試清單和標註不一致：{test_ids}"
result = subprocess.run(py, cwd=root, capture_output=True, text=True).stdout.strip().splitlines()[-1]
print(f"pytest：{result}")

print("\n條款 | 碰到它的測試 | 摘要")
touched, most = 0, 0
for cid, _, _, summary in CLAUSES:
    tests = [t.split("::")[1] for t, cs in TOUCHES.items() if cid in cs]
    touched += bool(tests)
    most = max(most, len(tests))
    print(f"{cid} | {', '.join(tests) if tests else '（沒有）'} | {summary}")
outside = [t.split("::")[1] for t, cs in TOUCHES.items() if not cs]
print(f"\n條款 {len(CLAUSES)} 條：有測試碰到 {touched} 條，沒碰到 {len(CLAUSES) - touched} 條")
print(f"碰到最多次的條款也只有 {most} 組寫死的輸入；規格外的測試：{outside}")

# 行覆蓋：同一組測試跑過了多少行程式
cov = [sys.executable, "-m", "coverage"]
data = f"--data-file={root}/.coverage"
subprocess.run(cov + ["run", data, "--source=src/tabsplit", "-m", "pytest", "-p", "no:cacheprovider", "-q"],
               cwd=root, capture_output=True, check=True)
report = subprocess.run(cov + ["report", data], cwd=root, capture_output=True, text=True).stdout
print("\n" + report.strip())

# A2 只被「剛好整除」的例子碰到。換一個不整除的輸入（Ch 0 已經看過這組）：
sys.path.insert(0, str(src.parent))
from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.money import Money  # noqa: E402

shares = [s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])]
print(f"\nA2 探針：allocate(1001, [1,1,1]) = {shares}，最大差 {max(shares) - min(shares)}")

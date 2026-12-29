"""證據 × 診斷的矩陣：找出什麼都沒分開的證據，和從來沒有被為難過的診斷。
用法：python ch03/matrix.py [證據表.csv]    空表、缺格、寫錯字都會失敗"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("evidence.csv")
rows = list(csv.DictReader(open(path, encoding="utf-8")))
if not rows: sys.exit(f"{path.name} 沒有任何證據，矩陣不成立")
D = [k for k in rows[0] if k not in ("id", "evidence")]
bad = [f"{r['id']}/{d}" for r in rows for d in D if r[d] not in ("合", "不合", "無關")]
if len(D) < 2 or bad: sys.exit(f"至少要兩個診斷，每格要填 合／不合／無關；有問題的格子：{'、'.join(bad) or '診斷太少'}")
def use(r):
    v = {r[d] for d in D}
    return "分不開任何人" if len(v) == 1 else "能淘汰" if "不合" in v else "只替一邊加分"
table([[f"{r['id']} {r['evidence']}", *[r[d] for d in D], use(r)] for r in rows], ["證據", *D, "用處"])
for d in D:
    no = [r["id"] for r in rows if r[d] == "不合"]
    print(f"{d}：合 {sum(r[d] == '合' for r in rows)} 件；不合 {'、'.join(no) if no else '0 件 ← 還沒有任何證據為難過它'}")

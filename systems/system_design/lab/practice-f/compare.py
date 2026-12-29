"""把你的第一輪和示範比：只列出差兩分以上的格子。不同不算錯，列出來是為了回去看那一句。打完分再跑。
用法：uv run python practice-f/compare.py practice-f/mine"""
import sys
from pathlib import Path

sys.path[:0] = [".", "practice-f"]
from check import DIM, WHO, grade
from sdlab import doc


def first(folder): return {(x["候選人"], x["面向"]): x for t in doc.tables((Path(folder) / "score.md").read_text(encoding="utf-8")) if "為什麼是這一級" in t[0] for x in t}


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("用法：給一個資料夾")
    a, b = first(sys.argv[1]), first("practice-f/solution"); both = [(w, k) for w in WHO for k in DIM if grade(a.get((w, k), {}).get("分數"))]
    if not both: sys.exit("還沒有任何分數可以比")
    far = [k for k in both if abs(grade(a[k]["分數"]) - grade(b[k]["分數"])) >= 2]
    print(f"[和示範比] {len(both)} 格，差兩分以上 {len(far)} 格")
    for k in far: print(f"  {k[0]} {k[1]}：你 {a[k]['分數']} 分，看第 {a[k]['行號']} 行；示範 {b[k]['分數']} 分，看第 {b[k]['行號']} 行")

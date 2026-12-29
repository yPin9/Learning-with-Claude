"""讓步清單的檢查：每一樣給出去的，有沒有換到東西、有沒有人負責、有沒有日期。"""
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd


def check(path):
    d = pd.read_csv(path, keep_default_na=False)
    if d.empty: return ["清單是空的"], 0, 0
    bad = [f"第 {k} 組只有給、沒有拿：{'、'.join(g.item)}" for k, g in d.groupby("pair") if set(g.side) == {"給"}]
    for r in d.itertuples():
        if r.side not in ("給", "拿"): bad.append(f"{r.item}：side 只能寫給或拿")
        if not r.owner.strip(): bad.append(f"{r.item}：沒有人負責")
        try: date.fromisoformat(r.due)
        except ValueError: bad.append(f"{r.item}：日期「{r.due}」不是日期")
    return bad, (d.side == "給").sum(), (d.side == "拿").sum()


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：give_get.py 清單.csv ...")
    failed = 0
    for f in sys.argv[1:]:
        bad, g, t = check(f); failed += bool(bad); print(f"[{Path(f).name}] 給 {g} 樣、拿 {t} 樣：" + (f"不通過，{len(bad)} 個問題" if bad else "通過")); print("".join(f"  - {b}\n" for b in bad), end="")
    sys.exit(1 if failed else 0)

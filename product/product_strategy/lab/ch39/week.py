"""把一週的行事曆照「這一小時產出什麼」分類。分類不出來的要列出來，不可以悄悄算進別類。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pslib.fmt import table

UNITS = ["項目", "回答", "證據", "選擇", "說明", "人", "制度", "對外", "留白", "雜務"]; HERE = Path(__file__).parent / "weeks"


def read(name):
    w = pd.read_csv(HERE / f"{name}.csv", keep_default_na=False)
    if w.empty: raise ValueError(f"{name} 是空的")
    w["hours"] = w.hours.astype(float); bad = set(w.unit) - {*UNITS, ""}
    if bad: raise ValueError(f"{name} 有不認得的分類：{bad}")
    return w


def lag(w, q=.5):
    """依時數加權的中位數：一半的時間，要多少天以後才看得出做得好不好。"""
    k = w[~w.unit.isin(["", "雜務", "留白"])].copy(); k["d"] = k.lag_days.astype(int); k = k.sort_values("d"); return int(k.d[(k.hours.cumsum() >= q * k.hours.sum()).idxmax()])


def mine(w): return w[w.who == "你"]


if __name__ == "__main__":
    W = {n: mine(read(n)) for n in ("2026-10", "2027-02", "2027-04-final")}; T = {n: w.groupby("unit").hours.sum() for n, w in W.items()}
    print("[你的一週，小時]"); table([[u, *[f"{t.get(u, 0):.0f}" if t.get(u, 0) else "—" for t in T.values()]] for u in UNITS] + [["分不出來", *[f"{t.get('', 0):.0f}" if t.get("", 0) else "—" for t in T.values()]], ["合計", *[f"{t.sum():.0f}" for t in T.values()]]], ["產出", "2026-10 產品負責人", "2027-02 兩份工作", "2027-04 打算這樣"])
    print("[一半的時間，要幾天後才知道做得好不好] " + "；".join(f"{n[:7]} {lag(w)} 天" for n, w in W.items()))
    x = W["2027-02"]; print("[分不出來的] " + "、".join(f"「{r.title}」{r.hours:.0f} 小時" for r in x[x.unit == ""].itertuples()) + "：去問自己，這段時間結束時，多了什麼東西？")

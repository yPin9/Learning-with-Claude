"""重看的登記表：每一條要有日期、數字、一個負責的人和做得到的動作；再算一年會誤響幾次。"""
import re
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from pslib.fmt import pct, table

HERE = Path(__file__).parent; LEVELS = ["戰術", "配置", "方針"]; VAGUE = ("視情況", "再討論", "持續關注", "加強"); CLEAR = re.compile(r"\d|[兩三四五六七八九十]|沒有|^有")


def load(name):
    t = pd.read_csv(HERE / name, dtype=str, keep_default_na=False)
    if t.empty: raise SystemExit(f"{name} 一條都沒有")
    return t


def check(t):
    bad = []
    for r in t.itertuples():
        try: date.fromisoformat(r.date)
        except ValueError: bad.append(f"{r.id} 沒有看結果的日期")
        if not CLEAR.search(r.line): bad.append(f"{r.id} 的線「{r.line}」沒辦法判斷有沒有過")
        if r.level not in LEVELS: bad.append(f"{r.id} 不知道要改哪一層")
        if not r.action or any(v in r.action for v in VAGUE): bad.append(f"{r.id} 的動作「{r.action}」等於沒有寫")
        if r.owner in ("", "團隊", "大家"): bad.append(f"{r.id} 沒有一個負責的人")
    return bad


def fires(n, p, rho, need, sims=100_000):
    """n 條線各有 p 的機會響，彼此相關 rho；至少 need 條響的機會。"""
    rng = np.random.default_rng(3); z = np.sqrt(rho) * rng.standard_normal((sims, 1)) + np.sqrt(1 - rho) * rng.standard_normal((sims, n))
    return ((z < np.quantile(rng.standard_normal(1_000_000), p)).sum(1) >= need).mean()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        b = check(load(sys.argv[1])); print(f"[{sys.argv[1]}] " + ("通過" if not b else f"{len(b)} 個問題")); print("".join(f"  - {x}\n" for x in b), end=""); sys.exit(bool(b))
    t = load("triggers.csv"); b = check(t)
    if b: sys.exit("\n".join(b))
    t = t.sort_values("date"); print("[重看登記表]"); table([[r.id, r.date[5:], r.look, r.line, r.level, r.owner] for r in t.itertuples()], ["", "日期", "看什麼", "響的條件", "會動到", "誰"])
    n = len(t); print(f"[會動到哪一層] " + "、".join(f"{k} {int((t.level == k).sum())} 條" for k in LEVELS))
    print(f"[策略其實沒錯，至少響一次] {n} 條，每條誤響 5／10／20%：" + "／".join(pct(1 - (1 - p) ** n, 0) for p in (.05, .1, .2)))
    print("[幾條響才重看方針] 誤響每條 10%，策略真的錯時每條 50%（都是假設）")
    table([[f"{k} 條以上", *[pct(fires(n, p, r, k), 0) for r in (0, .4) for p in (.1, .5)]] for k in (1, 2, 3, 4)], ["", "沒錯也響", "錯了會響", "沒錯也響（互相有關）", "錯了會響（互相有關）"])

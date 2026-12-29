"""名單該放幾家：同一張表、三種動作、不同的名單規則。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "solution"))
from factory import ACTIONS, LINE, MISS, est, mine, np, shops, txt  # noqa: E402
from reports import chance_over, warn  # noqa: E402

REPS = 100
df = mine()[1]
P = np.sort(chance_over(df))[::-1]                      # 把店照「超標的機率」從高排到低
print("[名單越長，期望代價怎麼變] 單位：萬元")
rows = []
for n in (0, 10, 20, 30, 43, 60, 80, 120, 160, 223, 300, 800):
    rows.append([f"{n} 家", f"{P[n - 1]:.0%}" if n else "—", *[f"{((1 - P[:n]).sum() * w + P[n:].sum() * MISS) / 1e4:.1f}" for w in ACTIONS.values()]])
print(txt.table(rows, ["放幾家", "最後一家的機率", *ACTIONS]))
print("[照機率門檻]")
for name, w in ACTIONS.items():
    o = warn(df, w, MISS)
    print(f"  {name}：門檻 {w}÷({w}＋{MISS}) ＝ {w / (w + MISS):.0%}，放 {len(o['shops'])} 家，預期錯怪 {o['wrong']:.0f} 家、漏掉 {o['missed']:.0f} 家")

got = {k: [] for k in ("什麼都不做", "報表超過 20%", "滿 50 單，報表超過 20%", "收縮後超過 20%", "固定最差 20 家", "照機率門檻")}
seen = []
for s in range(REPS):
    d, p = shops(1_000 + s)
    k, n, bad = d.late.to_numpy(), d.orders.to_numpy(), p > LINE
    post = est.beta_binom(k, n)[2]
    top = np.zeros(len(d), bool)
    top[np.argsort(-post)[:20]] = True
    c = chance_over(d)
    fixed = dict(zip(got, (np.zeros(len(d), bool), k / n > LINE, (n >= 50) & (k / n > LINE), post > LINE, top)))
    for name in got:
        on = [fixed.get(name, c > w / (w + MISS)) for w in ACTIONS.values()]
        got[name].append([((o & ~bad).sum() * w + (~o & bad).sum() * MISS) / 1e4 for o, w in zip(on, ACTIONS.values())])
    for o, w in zip(on, ACTIONS.values()):             # 最後一輪的 on 就是「照機率門檻」
        seen.append([o.sum(), (o & ~bad).sum(), (~o & bad).sum(), bad.sum(), (1 - c[o]).sum(), c[~o].sum()])
print(f"[換 {REPS} 個月，用真正的遲到率結帳] 平均每月代價，萬元")
print(txt.table([[k, *[f"{v:.1f}" for v in np.mean(r, 0)]] for k, r in got.items()], ["名單規則", *ACTIONS]))
v = np.array(seen, float).reshape(REPS, 3, 6).mean(0)
print("[照機率門檻的名單，說的和實際的]")
print(txt.table([[k, f"{r[0]:.0f}", f"{r[4]:.1f}", f"{r[1]:.1f}", f"{r[1] / r[0]:.0%}", f"{r[5]:.1f}", f"{r[2]:.1f}", f"{r[2] / r[3]:.0%}"] for k, r in zip(ACTIONS, v)],
                ["", "放幾家", "說會錯怪", "實際錯怪", "錯怪率", "說會漏掉", "實際漏掉", "漏抓率"]))

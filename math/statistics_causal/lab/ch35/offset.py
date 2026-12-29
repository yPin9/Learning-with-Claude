"""進階：允許一個固定的落差（去平均版），以及它救得了什麼、救不了什麼。"""
from common import GROW, START as S, city, did, gap, np, pilot, rms, sim, txt

TRUE = GROW.mean()


def shifted(Y):
    """先讓每一區減掉自己上線前的平均，再算權重。"""
    return gap(Y - Y[:S].mean(0))[0]


Y, _ = pilot()
print(f"[小灶的試辦區] 原版 {gap(Y)[0][S:].mean() * 100:+.0f} 單，允許固定落差 {shifted(Y)[S:].mean() * 100:+.0f} 單")
print("[典型誤差，單] 每種 1,000 座城市；括號是平均偏掉")
rows = []
for kind, title in (("mix", "真的是三區的混合"), ("alike", "和其他區同一種來歷"), ("big", "比誰都大、比誰都敏感")):
    def once(g):
        Y = city(g, kind)
        return [c[S:].mean() - TRUE for c in (did(Y), gap(Y)[0], shifted(Y))]
    r = sim.repeat(once, 1000, seed=39)
    rows.append([title] + [f"{rms(r[:, j]) * 100:.0f}（{r[:, j].mean() * 100:+.0f}）" for j in range(3)])
print(txt.table(rows, ["試辦區", "減平均", "合成控制", "允許固定落差"]))

"""三重差異：同一區裡還有一群不能辦卡的人。12 區上線、8 區沒有；真值 12，各 4,000 次。"""
from common import np, txt, wobble

REPS, T, ON = 4000, 24, 12
g, t = np.random.default_rng(313), np.arange(T)
z = (np.arange(20) < 12)[:, None] * 1.0
post = t >= ON


def change(y):
    c = y[:, :, post].mean(2) - y[:, :, ~post].mean(2)
    return c[:, :12].mean(1) - c[:, 12:].mean(1)


rows = []
for name, both, only in (("一切平行", 0.0, 0.0), ("上線區整區成長較快", 0.9, 0.0), ("只有能辦卡的人成長較快", 0.0, 0.9)):
    town = wobble(g, (REPS, 20, T))                                  # 同一區兩種人共同的起伏
    can = town + wobble(g, (REPS, 20, T), sd=4.0) + z * ((both + only) * t + 12.0 * post)
    cannot = town + wobble(g, (REPS, 20, T), sd=4.0) + z * both * t
    a, b = change(can), change(cannot)
    rows.append([name, f"{a.mean():+.1f}（{a.std():.1f}）", f"{b.mean():+.1f}（{b.std():.1f}）", f"{(a - b).mean():+.1f}（{(a - b).std():.1f}）"])
print(txt.table(rows, ["情境（括號是每次的晃動）", "能辦卡的人 DiD", "不能辦的人 DiD", "三重差異"]))

"""四個故事，同一套 DiD：比較基準取「上線前四週」或「更早的四到十五週前」，答案差多少？40 區，每種 4,000 次。"""
from common import np, txt, wobble

REPS, G, T, ON = 4000, 40, 32, 20                                   # 20 週上線前、12 週上線後
g, t = np.random.default_rng(311), np.arange(T)


def make(story):
    noise = wobble(g, (REPS, G, T))
    y = noise + g.normal(0, 18, (REPS, G, 1))
    z = np.zeros((REPS, G), bool)
    z[:, :12] = True
    if story == "挑最近掉最多的":                                    # 營運看上線前兩週比自己平常的水準低多少，挑最低的 12 區
        z = np.argsort(np.argsort(noise[:, :, ON - 2:ON].mean(2), axis=1), axis=1) < 12
    true = 0.0 if story in ("挑最近掉最多的", "本來就漲得快") else 12.0
    y = y + true * (z[:, :, None] & (t >= ON))
    if story == "本來就漲得快":
        y = y + 0.4 * z[:, :, None] * t
    if story == "提前四週公布":                                      # 大家等開卡，先少點
        y = y - 10 * (z[:, :, None] & (t >= ON - 4) & (t < ON))
    return y, z, true


def gap(y, z):
    return (y * z).sum(1) / z.sum(1) - (y * ~z).sum(1) / (~z).sum(1)


rows = []
for story in ("一切正常", "本來就漲得快", "挑最近掉最多的", "提前四週公布"):
    y, z, true = make(story)
    seg = lambda a, b: gap(y[:, :, a:b].mean(2), z)
    after, near, far = seg(ON, T), seg(ON - 4, ON), seg(ON - 16, ON - 4)
    path = " ".join(f"{(seg(a, a + 4) - far).mean():+5.1f}" for a in range(0, ON, 4))
    rows.append([story, path, f"{true:+.1f}", f"{(after - near).mean():+.1f}", f"{(after - far).mean():+.1f}"])
print(txt.table(rows, ["故事", "上線前五段，每段四週（對更早的平均）", "真值", "基期：前四週", "基期：更早 12 週"]))

# 先配對再相減：處理區平常 550、對照區平常 500，都沒有趨勢、沒有效果；替每一個處理區挑上線前最接近的對照區
level = np.concatenate([g.normal(550, 25, (REPS, 12)), g.normal(500, 25, (REPS, 28))], axis=1)
y = level[:, :, None] + wobble(g, (REPS, G, 16), sd=14.0)             # 起伏加大一倍，四週前、十二週後
before, after = y[:, :, :4].mean(2), y[:, :, 4:].mean(2)
twin = 12 + np.abs(before[:, :12, None] - before[:, None, 12:]).argmin(2)
move = after - before
plain = move[:, :12].mean(1) - move[:, 12:].mean(1)
paired = (move[:, :12] - np.take_along_axis(move, twin, axis=1)).mean(1)
print(f"[先配對上線前的單數，再做 DiD] 真值 0：不配對 {plain.mean():+.1f}、配對後 {paired.mean():+.1f}；"
      f"被挑中的對照區，上線前 {np.take_along_axis(before, twin, 1).mean():.0f}、上線後 {np.take_along_axis(after, twin, 1).mean():.0f}")

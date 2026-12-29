"""三年總成本：不做、全自建、全採用、逐項混合。單位是人日，所有參數都是假設值，請換成你自己的。"""
import numpy as np

YEARS, DAY_NTD = 3, 8000
# 元件: (不靠系統時每處做到合格要幾人日, 自建一次, 三年內會用到幾處, 市面上有沒有合用的)
PARTS = {
    "按鈕": (0.25, 3, 90, True), "欄位": (0.5, 6, 80, True), "對話框": (1.5, 8, 15, True), "表格": (2.0, 15, 12, True),
    "日期選擇器": (6.0, 30, 6, True), "會議室時間軸": (12.0, 25, 3, False)}
UPKEEP = 0.20                        # 自建元件每年維護＝建置成本的 20%
USE_OWN, USE_ADOPT, SKIN = 0.10, 0.15, 1.5   # 每處套用、每種元件調外觀與包裝
FIX_OWN, FIX_ADOPT = (10, 8), (10, 6)        # 固定成本：(一次性, 每年)。自建是文件、發版、支援；採用是評估、整合、升級
GOVERN = 16                                  # 治理每年人日：主責兩人每月各半天，五人每月開會 30 分鐘；任何一種系統都要付


def costs(p, k=None):
    k = np.ones(9) if k is None else k
    each, build, uses, ok = p
    none = each * k[0] * uses * k[1]
    own = build * k[2] * (1 + UPKEEP * k[3] * YEARS) + USE_OWN * uses * k[1]
    adopt = SKIN * k[4] + USE_ADOPT * k[5] * uses * k[1] if ok else np.inf
    return none, own, adopt


def total(choice, k=None):
    k = np.ones(9) if k is None else k
    t = sum(costs(PARTS[n], k)[c] for n, c in choice.items())
    if 1 in choice.values(): t += (FIX_OWN[0] + FIX_OWN[1] * YEARS) * k[6] * (0.4 if 2 in choice.values() else 1)  # 混合時自建的少，固定成本打四折
    if 2 in choice.values(): t += (FIX_ADOPT[0] + FIX_ADOPT[1] * YEARS) * k[7]
    if set(choice.values()) - {0}: t += GOVERN * YEARS * k[8]
    return t


print("[逐項] 三年人日（不含固定成本）；損益平衡＝用到幾處以上，做成元件才划算")
print("元件｜用到幾處｜不做｜自建｜採用｜自建的平衡點｜採用的平衡點")
for n, p in PARTS.items():
    a, b, c = costs(p)
    be_own = p[1] * (1 + UPKEEP * YEARS) / (p[0] - USE_OWN)
    be_ad = SKIN / (p[0] - USE_ADOPT) if p[3] else np.nan
    print(f"{n}｜{p[2]}｜{a:.0f}｜{b:.0f}｜{'沒有合用的' if np.isinf(c) else f'{c:.0f}'}｜{np.ceil(be_own):.0f} 處｜{'—' if np.isnan(be_ad) else f'{np.ceil(be_ad):.0f} 處'}")

S = {"不做系統": {n: 0 for n in PARTS}, "全部自建": {n: 1 for n in PARTS},
     "採用現成": {n: 2 if p[3] else 0 for n, p in PARTS.items()}, "採用＋自建時間軸": {n: 2 if p[3] else 1 for n, p in PARTS.items()}}
CAP = 6 * 220 * YEARS
print(f"[合計] 含固定成本，「採用現成」的時間軸各做各的；前端 6 人三年約 {CAP} 人日")
for n, ch in S.items():
    t = total(ch)
    print(f"  {n}：{t:.0f} 人日，NT${t * DAY_NTD / 1e4:.0f} 萬，占前端產能 {t / CAP:.1%}")

rng = np.random.default_rng(20261228)
N = 20000
T = np.empty((N, len(S)))
for i in range(N):
    k = rng.uniform(0.5, 1.5, 9)
    T[i] = [total(ch, k) for ch in S.values()]
best = np.bincount(T.argmin(1), minlength=len(S)) / N
print(f"[敏感度] 每個參數各自在 ±50% 內亂動 {N} 次，誰最便宜")
for n, b in zip(S, best): print(f"  {n}：{b:.0%}")
own_vs_none = (T[:, 1] < T[:, 0]).mean()
print(f"  全部自建贏過不做：{own_vs_none:.0%}")

print("[公司更小或更大] 所有用量乘上倍數，其他不變")
for m in (0.1, 0.25, 0.5, 1, 3):
    k = np.ones(9); k[1] = m
    r = {n: total(ch, k) for n, ch in S.items()}
    print(f"  ×{m}：" + "、".join(f"{n} {v:.0f}" for n, v in r.items()) + f" → {min(r, key=r.get)}")

print("[被迫搬家] 採用的元件庫中途停止維護，要把每一處換掉")
for days in (0.1, 0.3, 0.6):
    uses = sum(p[2] for p in PARTS.values() if p[3])
    print(f"  每處 {days} 人日 × {uses} 處 = {uses * days:.0f} 人日 → 「採用現成」變成 {total(S['採用現成']) + uses * days:.0f}")

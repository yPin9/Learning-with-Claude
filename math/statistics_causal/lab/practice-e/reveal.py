"""打開答案。寫完、檢查過再跑。"""
from case import FEE, MARGIN, SHIP, data, txt
from check import PER, load

S = load("practice-e/solution")
p, a = data("people")
q, b = data("letters")
_, c = data("gift")
_, r = data("panel")
h, k = a.hidden, b.hidden
rows = [["持卡人（people）", "0.72 與 1.42", a["ATT"], h.y1[p.card == 1].mean(), FEE], ["持卡人（panel 換算）", "0.72", r["ATT"] * PER, S.HOLD, FEE],
        ["收到信才辦的人", "0.63", b["LATE"], k.y1[k.complier].mean(), FEE], ["剛滿門檻的人", "1.07", c["effect_at_cutoff"], S.EDGE, 0],
        ["第三批的持卡人", "0.20", r["by_cohort"]["late"] * PER, S.THIRD, FEE]]
print(txt.table([[n, g, f"{e:.2f}", f"{(SHIP * y - f) / MARGIN:.2f}", f"{f - SHIP * y + MARGIN * e:+.0f}"] for n, g, e, y, f in rows], ["", "量到", "真值", "打平點", "真正的 NT$"]))
print(f"[選擇偏誤] 直接相減 2.82 ＝ {a['ATT']:.2f} ＋ {a['selection_bias']:.2f}；調整之後還剩 {1.42 - a['ATT']:.2f}")

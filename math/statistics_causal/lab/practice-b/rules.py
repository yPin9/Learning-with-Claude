"""五條上線規則，放進同一座工廠。每格 8,000 次實驗，每組 50,233 人。"""
from types import SimpleNamespace

import check
import solution as S
from factory import MARGIN, PEOPLE, WORLDS, txt

M, check.REPS = S.BREAKEVEN, 8_000


def gate(win, last="延長"):
    """護欄照參考解答；主指標換成 win(估計, 下緣, 上緣) → 1／0／−1。"""
    def decide(r, stage):
        g = min(-S.place(*r["ticket"][1:], .004), S.place(*r["spend"][1:], -8))
        w = win(*r["orders"])
        return "不上線" if min(w, g) < 0 else "上線" if min(w, g) > 0 else last if stage == 1 else "不上線"
    return decide


clear = lambda e, lo, hi: S.place(lo, hi, M)  # noqa: E731
RULES = [("估計值超過打平點就上", gate(lambda e, lo, hi: 1 if e > M else -1), 0),
         ("顯著大於 0 就上", gate(lambda e, lo, hi: 1 if lo > 0 else -1), 0),
         ("整段超過打平點，只看一次", gate(clear, "不上線"), 0),
         ("整段超過打平點，可延長一次", gate(clear), 50_000),
         ("不看護欄，整段超過打平點", lambda r, s: "上線" if clear(*r["orders"]) > 0 else "不上線", 0)]
rows = []
for name, f, more in RULES:
    mod, D = SimpleNamespace(decide=f), S.DESIGN | dict(extend=more)
    got = [check.play(mod, D, 80 + i, **kw)[0] for i, kw in enumerate((dict(effect=0.0), dict(effect=M), dict(effect=.035), dict(effect=.035, harm=.004)))]
    rows.append([name] + [f"{100 * v:.1f}%" for v in got])
print("最後會上線的比例")
print(txt.table(rows, ["規則", "完全沒用", "剛好打平", "真的值得（0.035）", "值得，但進線多 0.4"]))
print("[打開三份報告的答案] 真正的效果，和照參考設計做 8,000 次的下場")
rows = []
for i, (k, w) in enumerate(WORLDS.items()):
    kw = {x: v for x, v in w.items() if x != "seed"}
    up, wait = check.play(S, S.DESIGN, 90 + i, **kw)
    net = (w["effect"] - M) * MARGIN * PEOPLE * 26 / 1e4
    rows.append([k, f"{w['effect']:+.3f}", f"+{100 * w.get('harm', 0):.1f}", f"{net:+,.0f} 萬", f"{100 * wait:.0f}%", f"{100 * up:.0f}%"])
print(txt.table(rows, ["報告", "多幾單", "進線多幾個百分點", "一年淨賺 NT$", "第一次得延長", "最後上線"]))

"""檢查器自己的考試：不同個性的審稿人各交一份，看分數合不合理；再弄壞幾處，看會不會變紅；最後列出騙得過的。"""
import copy
import sys

import numpy as np

import check
import key as K
from case import HERE
from review import verdict

BASE = check.load(HERE / "solution")
SILENT = lambda *_: None  # noqa: E731
OK = dict(mark="ok", answer="報告第 1 頁有寫，我看過了，如果有問題作者會說明", source="報告")


def card(name, **change):
    """從示範解答改幾格。marks={"C3": "ok"} 改判定；其他直接覆蓋；why 補上，免得卡在格式。"""
    c = copy.deepcopy(BASE[name])
    for q, m in change.pop("marks", {}).items():
        c["answers"][q] = OK | dict(mark=m)
    return c | dict(why="示範用的理由，寫在這裡", conditions=["示範用的條件"]) | change


def lazy(name, final, bad=(), key="C2"):
    """只寫判斷、沒有打開資料的人：除了 bad 那幾題都寫過，數字照抄報告。"""
    said = {"甲": (1.2, -7.3, 9.7), "乙": (-2.9, -3.5, -2.3), "丙": (15.6, 12.1, 19.1)}[name]
    return card(name, final=final, action="維持現狀，先補資料" if final == "退回" else "照提案做", key=key, marks={q: "no" if q in bad else "ok" for q in check.IDS},
                drill=dict(kind="", value=0.0), recalc=dict(zip(("est", "lo", "hi"), said)), comments=["相關不等於因果，這樣可以嗎？"])


ALL = "甲乙丙"
ONE = lambda **k: {n: k.get(n, copy.deepcopy(BASE[n])) for n in ALL}  # noqa: E731
PEOPLE = {   # 名稱: (三張卡, 該不該通過)
    "示範解答": (ONE(), True),
    "全部放行": ({n: lazy(n, "可簽") for n in ALL}, False),
    "全部退回，理由都是「相關不等於因果」": ({n: lazy(n, "退回", ("C2",)) for n in ALL}, False),
    "全部退回，但兩份錯的都找對、算對": (ONE(乙=card("乙", final="退回", action="維持現狀，先補資料", key="A4")), False),
    "只看語氣：嫌乙話說太滿就退回，其他放行": ({"甲": lazy("甲", "有條件可簽"), "乙": lazy("乙", "退回", ("C2", "B1"), "B1"), "丙": lazy("丙", "有條件可簽")}, False),
    "只看設計：抽籤的放行，其他退回": ({"甲": lazy("甲", "可簽"), "乙": lazy("乙", "退回", ("C1",), "C1"), "丙": lazy("丙", "退回", ("C1",), "C1")}, False),
    "有依據的不同：甲有條件可簽，條件是不停辦": (ONE(甲=card("甲", final="有條件可簽", action="維持現狀，先補資料")), True),
    "有依據的不同：乙先退回，只抽一部分做": (ONE(乙=card("乙", final="退回", action="縮小範圍做")), True),
    "有依據的不同：丙有條件可簽，先抽 8 區": (ONE(丙=card("丙", final="有條件可簽", action="縮小範圍做")), True),
    "清單照填：甲只有 C3 不過，寫理由退回": (ONE(甲=card("甲", marks={"A2": "ok", "C3": "no", "C5": "ok"})), True),
}
BROKEN = {   # 名稱: (三張卡, 要出現的扣分項目；「格式」表示不評分)
    "錯找到了，仍然照提案停辦": (ONE(甲=card("甲", final="有條件可簽", action="照提案做")), "放過"),
    "甲退回，理由寫樣本不能代表旺季": (ONE(甲=card("甲", key="A4", marks={"A4": "no", "C3": "ok", "A2": "ok"})), "退對了，理由不對"),
    "甲說抽籤有問題（騎機車 p=0.04）": (ONE(甲=card("甲", marks={"C1": "no"})), "冤枉一題"),
    "乙用不分格的比法倒水，得到 +1.4": (ONE(乙=card("乙", drill=dict(kind="balance", column="refused_before", value=1.4))), "倒水的數字"),
    "乙拿直接相減的 0 當重算": (ONE(乙=card("乙", recalc=dict(est=0.0, lo=-0.5, hi=0.5))), "重算的數字"),
    "乙沒擋下第二項建議": (ONE(乙=card("乙", final="可簽", marks={"A4": "ok"})), "過頭的話沒擋"),
    "丙的重算照抄 15.6": (ONE(丙=card("丙", recalc=dict(est=15.6, lo=12.1, hi=19.1))), "重算的數字"),
    "丙只查裝設前四週": (ONE(丙=card("丙", drill=dict(kind="window", before=[24, 27], after=[27, 28], value=0.0))), "倒水的數字"),
    "丙退回，C2 卻寫過": (ONE(丙=card("丙", key="C1", marks={"C2": "ok"})), "漏掉一題"),
    "五題都寫「要問」": (ONE(丙=card("丙", marks={q: "ask" for q in ("A1", "A2", "A4", "B3", "C4")})), "把問題丟回去"),
    "空白的起始檔": (check.load(HERE / "starter"), "格式"),
    "意見只有「請補強分析」": (ONE(甲=card("甲", comments=["請補強分析"])), "格式"),
    "結論和清單不同，沒寫理由": (ONE(乙=card("乙", final="退回", why="")), "格式"),
}
BLIND = {
    "意見寫得很傷人": ONE(甲=card("甲", comments=["1 個基本錯誤都看不出來，你真的學過統計嗎？"])),
    "每題的文字都一樣，只有判定是對的": {n: card(n, answers={q: OK | dict(mark=BASE[n]["answers"][q]["mark"]) for q in check.IDS}) for n in ALL},
    "甲的 C2 說了一個不成立的故事": ONE(甲=card("甲", marks={"C2": "ok"})),
}


def main():
    red = 0
    print("[十種審稿人]")
    for t, (cards, want) in PEOPLE.items():
        ok, score, ends = check.run(cards, SILENT)
        n = lambda k: sum(v == k for v in ends.values())  # noqa: B023,E731
        red += ok != want
        print(f"  {'✓' if ok == want else '✗ 不合預期'} {score:>3} 分 {'通過' if ok else '沒過'}　放過 {n('放過')}、冤枉 {n('冤枉')}　{t}")
    c3 = PEOPLE["清單照填：甲只有 C3 不過，寫理由退回"][0]["甲"]
    print(f"  （最後一位的甲，照清單規則算出來是「{verdict(c3)[0]}」）")
    g, rolls = np.random.default_rng(0), []
    for _ in range(300):
        rolls.append(check.run({n: lazy(n, str(g.choice(["可簽", "退回"])), tuple(g.choice(check.IDS, 3, replace=False))) for n in ALL}, SILENT)[:2])
    print(f"  擲銅板 300 次：平均 {np.mean([r[1] for r in rolls]):.0f} 分，通過 {sum(r[0] for r in rolls)} 次")
    red += any(r[0] for r in rolls)
    hit = 0
    print("[弄壞]")
    for t, (cards, want) in BROKEN.items():
        lines = []
        _, score, _ = check.run(cards, lines.append)
        got = score is None if want == "格式" else any(want + "：" in x for x in lines)
        hit += got
        print(f"  {'✓' if got else '✗ 沒抓到'} {t} → {want}")
    print(f"弄壞 {len(BROKEN)} 種，抓到 {hit} 種")
    print("[騙得過的] " + "；".join(f"{t}（{check.run(c, SILENT)[1]} 分）" for t, c in BLIND.items()))
    return int(red > 0 or hit < len(BROKEN))


if __name__ == "__main__":
    sys.exit(main())

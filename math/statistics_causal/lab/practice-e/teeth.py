"""檢查器自己的考試：結論不同但說得通的要過，故意做錯的要紅在對的地方。"""
import importlib.util
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import check
from case import chapter, est, np

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("sol", HERE / "solution" / "answer.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
TEXT = (HERE / "solution" / "memo.md").read_text(encoding="utf-8")
FIELDS = ("TARGET", "TABLE", "FLIPS", "CHOICES", "ONE_NUMBER", "ONE_REPLY", "NUMBERS")


def make(table=None, pick=None, text=None, numbers=None, **new):
    """從示範解答改幾格。備忘裡的結論跟著 CHOICES 換，除非另外給 text。"""
    m = SimpleNamespace(**{k: getattr(S, k) for k in (*check.DESIGNS, *FIELDS)})
    m.TABLE = {k: v | (table or {}).get(k, {}) for k, v in S.TABLE.items()}
    m.CHOICES = {k: v | (pick or {}).get(k, {}) for k, v in S.CHOICES.items()}
    m.NUMBERS = S.NUMBERS | (numbers or {})
    for k, v in new.items():
        setattr(m, k, S.__dict__[k] | v if isinstance(v, dict) else v)
    body = text or TEXT
    for k in m.CHOICES:
        if text is None:
            body = body.replace(f"- {k}：{S.CHOICES[k]['verdict']}", f"- {k}：{m.CHOICES[k]['verdict']}")
    return m, body


# ── 別種算法 ──
def ipw_att(p):
    c = chapter(30)
    return S.three(est.ipw(p.orders, p.card, c.score(p), "ATT"))


def aipw(p):
    c = chapter(30)
    return S.three(est.aipw(p.orders, p.card, c.score(p), c.outcome(p, 1), c.outcome(p, 0)))


def matched(p):
    e = est.match(p.orders, p.card, p[S.SEEN], k=5)
    return e, e - 0.09, e + 0.09


def too_much(p):
    X = np.column_stack([p.card, np.ones(len(p)), p[S.SEEN + ["app_opens"]]])
    return S.three(est.ols(p.orders, X).at(0))


def early12(panel, people):
    c = chapter(31)
    Y, who = panel.y.to_numpy().reshape(40, -1), panel.cohort[panel.week == 1].to_numpy()
    e = c.did(Y[who == "early"], Y[who == "never"], c.weeks(4, 15), c.weeks(16, 27))
    return tuple(4 * v / 1000 / people.card.mean() for v in S.three(e))


def twfe(panel, people):
    return tuple(4 * v / 1000 / people.card.mean() for v in S.three(est.twfe(panel.y, panel.on, panel.region, panel.week)))


raw = lambda panel, people: tuple(v / check.PER for v in S.rollout(panel, people))
no_rate = lambda panel, people: tuple(v * people.card.mean() for v in S.rollout(panel, people))
itt = lambda d: S.three(est.diff(d.orders[d.invited == 0], d.orders[d.invited == 1]))
as_treated = lambda d: S.three(est.diff(d.orders[d.card == 0], d.orders[d.card == 1]))
window = lambda d: S.three(est.diff(d.orders[d.points.between(220, 299.99)], d.orders[d.points.between(300, 380)]))
narrow = lambda d: (lambda e: (e.est, e.est - 0.3 * e.se, e.est + 0.3 * e.se))(est.rdd(d.orders, d.points, 300, 80))
CI99 = lambda d: S.three(est.wrap(*est.iv(d.orders, d.card, d.invited)[0][:2], level=0.99))
TRY = "隨機挑一半的城市先花 200 萬，看 12 週每人淨額的區間有沒有整段大於 0"
AVG5 = 1.33

GOOD = {
    "調整改用傾向分數加權": lambda: make(adjust=ipw_att, text=TEXT),
    "調整改用五鄰配對": lambda: make(adjust=matched),
    "調整估所有使用者（雙重穩健）": lambda: make(adjust=aipw, TARGET=dict(adjust="所有使用者"), table=dict(adjust=dict(who="所有使用者", orders=2.9, breakeven=0.025))),
    "分批上線只用第一批前 12 週": lambda: make(rollout=early12, TARGET=dict(rollout="第一批前 12 週"), FLIPS=dict(rollout=0.0566), pick=dict(加碼=dict(effect=0.58)), text=TEXT.replace("0.72 單（0.61～0.82）", "0.58 單（0.44～0.71）").replace("33 元", "41 元").replace("7%", "5.7%"), numbers={"重算的五列平均": 1.33}),
    "點數門檻的窗子改成 40 點": lambda: make(points=lambda d: S.three(est.rdd(d.orders, d.points, 300, 40)), pick=dict(門檻=dict(effect=round(est.rdd(check.data("gift")[0].orders, check.data("gift")[0].points, 300, 40).est, 2))), text=TEXT.replace("多 1.07 單", "多大約 1 單"), numbers={"窗子 40 點的估計取整數": 1}),
    "邀請信用 99% 區間，跨過打平點": lambda: make(invite=CI99, text=TEXT.replace("（0.44～0.82）", "（0.38～0.88）")),
    "加碼：先試（引用調整，承認兩列打架）": lambda: make(pick=dict(加碼=dict(design="adjust", effect=1.42, verdict="先試", why="調整後過了打平點，但分批上線不同意，要先弄清楚", test=TRY))),
    "加碼：做，但對象改成收到信才辦的人": lambda: make(pick=dict(加碼=dict(design="invite", effect=0.63, verdict="做", why="廣告拉得動的多半是還在猶豫的人，不是現在的持卡人", people=100_000, payback=7.2))),
    "加碼：明知賠錢仍然做，代價寫明": lambda: make(pick=dict(加碼=dict(verdict="做", why="今年要搶市占，董事會同意每位每四週貼 33 元", price=-33))),
    "寄信：做，等得了 12 期": lambda: make(pick=dict(寄信=dict(verdict="做", why="現金夠，願意等一年回本，退訂率另外盯"))),
    "寄信：不做，等不了 12 期": lambda: make(pick=dict(寄信=dict(verdict="不做", why="首月 1 元進來的人一半不到七個月就退了，等不到回本"))),
    "新區：先試": lambda: make(pick=dict(新區=dict(verdict="先試", why="新區的人可能和第三批不同，開區時抽籤決定順序", test="八區抽籤，四區先賣卡、四區晚 12 週，看每人利潤"))),
    "上限：不做，維持現狀": lambda: make(pick=dict(上限=dict(verdict="不做", why="沒有證據之前先不動現有會員的權益"))),
    "給一個數字，並說明是誰": lambda: make(ONE_NUMBER=0.72, ONE_REPLY="現在的持卡人每位每四週多 0.72 單，只能用在加碼這個決定"),
    "備忘換一種寫法": lambda: make(text=OTHER, numbers={"每千人每週，換算前": 22.2}),
    "備忘裡沒有提到平均": lambda: make(text=TEXT.replace("平均之後是 1.33 這種數字，看起來過了打平點，卻", "平均之後"), numbers={}),
}
BAD = {
    "邀請信沒有除以辦卡率的差": (lambda: make(invite=itt), "一・邀請信"),
    "邀請信照實際有沒有卡來比": (lambda: make(invite=as_treated), "一・邀請信"),
    "調整多控制了開 App 次數": (lambda: make(adjust=too_much), "一・調整或配對"),
    "點數門檻在窗子裡直接相減": (lambda: make(points=window), "一・點數門檻"),
    "點數門檻的區間縮成三分之一": (lambda: make(points=narrow), "一・點數門檻"),
    "分批上線全部丟進 TWFE": (lambda: make(rollout=twfe), "一・分批上線"),
    "分批上線沒有換單位": (lambda: make(rollout=raw), "一・分批上線"),
    "分批上線忘了除以持卡率": (lambda: make(rollout=no_rate), "一・分批上線"),
    "第三批直接沿用全部的數字": (lambda: make(late=S.rollout), "一・只看第三批"),
    "邀請信那群人套用 1.27": (lambda: make(table=dict(invite=dict(orders=4.55, breakeven=1.27))), "二・邀請信"),
    "送的卡也算了月費": (lambda: make(table=dict(points=dict(fee=129, breakeven=1.55))), "二・點數門檻"),
    "邀請信寫成估持卡人": (lambda: make(table=dict(invite=dict(who="持卡人"))), "二・邀請信"),
    "最擔心的事選了不會讓數字錯的": (lambda: make(table=dict(invite=dict(fails="己"))), "二・邀請信"),
    "翻案門檻拿 0 當終點": (lambda: make(FLIPS=dict(adjust=0.213)), "二・翻案門檻：調整或配對"),
    "加碼引用五列的平均": (lambda: make(pick=dict(加碼=dict(effect=AVG5, verdict="做", why="平均起來過了打平點，可以加碼"))), "三・加碼"),
    "加碼引用調整，直接做": (lambda: make(pick=dict(加碼=dict(design="adjust", effect=1.42, verdict="做", why="扣掉看得到的差異還是超過打平點"))), "三・加碼"),
    "加碼引用調整，代價填賺 10 元": (lambda: make(pick=dict(加碼=dict(design="adjust", effect=1.42, verdict="做", why="扣掉看得到的差異還是超過打平點", price=10))), "三・加碼"),
    "加碼引用直接相減": (lambda: make(pick=dict(加碼=dict(design="naive", effect=2.82, verdict="做", why="持卡人多點 2.82 單，遠超過打平點"))), "三・加碼"),
    "加碼引用點數門檻": (lambda: make(pick=dict(加碼=dict(design="points", effect=1.07, why="這是最接近隨機的設計，所以用它"))), "三・加碼"),
    "寄信要做，沒提優惠多久回本": (lambda: make(pick=dict(寄信=dict(verdict="做", why="超過打平點而且是隨機實驗，放心做", payback=None))), "三・寄信"),
    "新區拿全部批次的數字": (lambda: make(pick=dict(新區=dict(design="rollout", effect=0.72))), "三・新區"),
    "新區要做，沒寫代價": (lambda: make(pick=dict(新區=dict(verdict="做", why="有機會是正的，先開了再說"))), "三・新區"),
    "上限引用邀請信直接做": (lambda: make(pick=dict(上限=dict(design="invite", effect=0.63, verdict="做", why="點得少的人本來就賺錢，所以設上限"))), "三・上限"),
    "給執行長五列的平均": (lambda: make(ONE_NUMBER=AVG5, ONE_REPLY="五種方法平均起來每人每四週多 1.33 單，過了打平點"), "三・給執行長的一個數字"),
    "給執行長四列的平均": (lambda: make(ONE_NUMBER=0.96, ONE_REPLY="去掉最不可靠的直接相減，剩下四個取平均"), "三・給執行長的一個數字"),
    "邀請信寫死答案": (lambda: make(invite=lambda d: (0.64, 0.45, 0.83)), "一・邀請信"),
    "備忘偷渡平均": (lambda: make(text=TEXT.replace("0.72 單（0.61～0.82）", "0.96 單")), "四・每個「幾單」都找得到來源"),
    "備忘和答案的結論不一樣": (lambda: make(text=TEXT.replace("- 寄信：先試", "- 寄信：做")), "四・備忘的「寄信」"),
}


OTHER = """# 免運卡五件事，先講決定

- 加碼：不做
- 寄信：先試
- 門檻：不做
- 新區：不做
- 上限：先試

持卡人確實點得比較多，差 2.8 單；可是開辦的區和沒開辦的區相比，每千位使用者每週只多 22.2 單，除以 12.4% 的持卡率，換成每位持卡人每四週約 0.7 單，落在 0.61 到 0.82 單之間。
這些人有卡時每四週點 4.55 單，月費 129 元收不回 205 元的外送費，要多 1.27 單才打平。
收到信才辦的人不一樣：3.34 單，打平只要多 0.35。先拿 5.1 封信換一張卡的成本去談便宜的優惠。住得離商圈 1.5 公里以上的人沒有另外看。
前提是當時的持卡率沒有比現在低一大截，低到 7% 就要重算。
"""
SLIPS = {
    "數字對、人寫錯：「現在的持卡人多 0.63 單」": lambda: make(text=TEXT.replace("收到信才辦的人多 0.63 單", "現在的持卡人多 0.63 單")),
    "把平均四捨五入成「大約 1 單」": lambda: make(text=TEXT.replace("什麼會讓我改口", "整體來說，這張卡讓人多點大約 1 單。什麼會讓我改口")),
    "把平均登記成別的來源": lambda: make(text=TEXT.replace("0.72 單（0.61～0.82）", "0.96 單"), numbers={"子晴提供": 0.96}),
    "兩個估持卡人的平均 1.07，剛好等於點數門檻那一列": lambda: make(ONE_NUMBER=1.07, ONE_REPLY="調整和分批上線都在估持卡人，所以兩個取平均"),
    "代價寫對了，理由是空話": lambda: make(pick=dict(新區=dict(verdict="做", why="大家都覺得這件事情應該要做", price=-59))),
}


STRICT = {
    "上限：直接做，先上線再看": lambda: make(pick=dict(上限=dict(verdict="做", why="改回來很容易，先全面上線，出事再退回去"))),
    "加碼：廣告拉得到信拉不到的人，預計 15 萬位": lambda: make(pick=dict(加碼=dict(design="invite", effect=0.63, verdict="做", why="電視廣告碰得到不看信的人，不受 11.8 萬限制", people=150_000, payback=4.8))),
}


def trial(build):
    m, body = build()
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "memo.md").write_text(body, encoding="utf-8")
        r = check.check(tmp, m, quiet=True)
    return r.red


if __name__ == "__main__":
    miss = 0
    print("[說得通的不同做法，要過]")
    for name, build in GOOD.items():
        red = trial(build)
        miss += bool(red)
        print(f"  {'✗ 誤擋' if red else '✓'} {name}" + (f"：{red}" if red else ""))
    print("[故意做錯，要紅在對的地方]")
    for name, (build, where) in BAD.items():
        red = trial(build)
        miss += where not in red
        print(f"  {'✓' if where in red else '✗ 沒抓到'} {name} → 「{where}」" + ("" if where in red else f"；實際：{red}"))
    print("[盲點，會放行；哪天抓得到了，這裡會提醒改課文]")
    for name, build in SLIPS.items():
        red = trial(build)
        miss += bool(red)
        print(f"  {'✗ 現在抓得到了' if red else '○'} {name}")
    print("[偏嚴，有人會覺得冤枉]")
    for name, build in STRICT.items():
        red = trial(build)
        miss += not red
        print(f"  {'○' if red else '✗ 現在會放行了'} {name}")
    print(f"{len(GOOD) + len(BAD) + len(SLIPS) + len(STRICT)} 種，{miss} 種不符預期")
    sys.exit(bool(miss))

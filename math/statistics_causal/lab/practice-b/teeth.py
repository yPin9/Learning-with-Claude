"""檢查器自己的考試：合理但和參考解答不同的設計要過，常見的錯要紅在對的地方。"""
import contextlib
import copy
import io
import sys
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace

import check
import solution as S
from factory import est, history, np, stats

check.REPS = 8_000  # 正式檢查用 15,000 次；這裡要跑二十幾種，少做一點
M, place = S.BREAKEVEN, S.place


def make(rule=None, analyse=None, verdicts=None, honest=True, **design):
    """從參考解答改幾個地方。honest：承諾照改過的規則重新量一次（換種子），不沿用參考解答的數字。"""
    D = copy.deepcopy(S.DESIGN) | design
    mod = SimpleNamespace(DESIGN=D, analyse=analyse or S.analyse, decide=rule or S.decide, VERDICTS=S.VERDICTS | (verdicts or {}))
    if honest:
        (good, wait), (tie, _), (harm, _) = (check.play(mod, D, 50 + i, **kw) for i, kw in enumerate(
            (dict(effect=D["worth"]), dict(effect=M), dict(effect=D["worth"], harm=.004))))
        D["promise"] = dict(值得時上線=good, 打平時上線=tie, 護欄破時上線=harm, 第一次就得延長=wait)
    return mod


def rule(unknown_first="延長", unknown_last="不上線", srm=True, guard=None, win=None):
    """參考規則的可調版本。"""
    def decide(r, stage):
        if srm and r["srm"] < 0.001:
            return "查資料"
        w = win(r) if win else place(r["orders"][1], r["orders"][2], M)
        g = guard(r) if guard else min(-place(*r["ticket"][1:], .004), place(*r["spend"][1:], -8))
        return "不上線" if min(w, g) < 0 else "上線" if min(w, g) > 0 else unknown_first if stage == 1 else unknown_last
    return decide


def seen_by(level, skip=False, wald=False, flip=False, order=None):
    def analyse(df):
        a, b = (df[df.arm == i] for i in ((1, 0) if flip else (0, 1)))
        out = dict(srm=est.srm([len(a), len(b)]))
        for c in S.COLS:
            x, y = (a[c].dropna(), b[c].dropna()) if skip else (a[c].fillna(0), b[c].fillna(0))
            e = est.diff(x, y, level)
            if wald:
                e = est.wrap(e.est, e.se, level=level)
            out[c] = tuple(e)[:3] if order else (e.est, e.lo, e.hi)
        return out
    return analyse


def need(worth=.035, level=.95, power=.8, sd=S.SD, first=None):
    gap = dict(orders=first or worth - M, ticket=.004, spend=8)
    return {c: est.n_per_arm(gap[c], sd[c], 1 - level, power) for c in S.COLS}


GOOD = {
    "不延長，跨過去就不上": lambda: make(rule("不上線"), extend=0, verdicts=dict(乙="不上線")),
    "99% 區間，懊惱的效果 0.043，不延長": lambda: make(rule("不上線"), seen_by(.99), dict(乙="不上線"), level=.99, worth=.043, need=need(.043, .99), extend=0),
    "90% 區間（單側 5%），不延長": lambda: make(rule("不上線"), seen_by(.90), dict(乙="不上線"), level=.90, need=need(level=.90), extend=0),
    "檢定力 90%，延長只加兩萬人": lambda: make(power=.9, need=need(power=.9), extend=20_000),
    "懊惱的效果 0.030，每組不到算出來的人數": lambda: make(worth=.030, need=need(.030)),
    "開放 21 天": lambda: make(n=52_000, enroll_days=21, total_days=35),
    "只開放 10 天": lambda: make(n=40_000, enroll_days=10, total_days=24),
    "區間用 1.96，不用 t": lambda: make(analyse=seen_by(.95, wald=True)),
}
SKIP_SD = history()[list(S.COLS)].std()
BAD = {  # 名稱: (做法, 一定要紅的那一項)
    "主指標用結帳成功率": (lambda: make(honest=False, primary="success"), "主指標"),
    "成本沒換成 14 天": (lambda: make(honest=False, breakeven=.02), "打平點"),
    "人數只算到大於 0": (lambda: make(honest=False, need=need(first=M)), "人數：orders"),
    "標準差跳過空值": (lambda: make(honest=False, need=need(sd=SKIP_SD)), "人數：orders"),
    "忘記等最後一個人看滿 14 天": (lambda: make(honest=False, total_days=14), "總天數"),
    "每組填 10 萬人": (lambda: make(honest=False, n=100_000), "進得來這麼多人"),
    "平均跳過空值": (lambda: make(honest=False, analyse=seen_by(.95, skip=True)), "orders 的估計與區間"),
    "標準誤當成下緣": (lambda: make(honest=False, analyse=seen_by(.95, order=1)), "orders 的估計與區間"),
    "新舊相減的方向反了": (lambda: make(honest=False, analyse=seen_by(.95, flip=True)), "orders 的估計與區間"),
    "護欄沒說清楚時沒有答案": (lambda: make(lambda r, s: None if r["ticket"][1] <= .004 <= r["ticket"][2] else S.decide(r, s), honest=False), "180 格"),
    "可以一直延長": (lambda: make(rule(unknown_last="延長")), "180 格"),
    "人數異常照樣判": (lambda: make(rule(srm=False)), "180 格"),
    "金額護欄的方向反了": (lambda: make(rule(guard=lambda r: -max(place(*r["ticket"][1:], .004), place(*r["spend"][1:], -8)))), "180 格"),
    "估計值超過打平點就上": (lambda: make(rule(win=lambda r: 1 if r["orders"][0] > M else -1 if r["orders"][2] < M else 0)), "打平時最多"),
    "證明大於 0 就上": (lambda: make(rule(win=lambda r: 1 if r["orders"][1] > 0 else -1 if r["orders"][2] < M else 0)), "打平時最多"),
    "護欄沒有顯著變差就放行": (lambda: make(rule(guard=lambda r: 1 if r["ticket"][1] <= 0 and r["spend"][2] >= 0 else -1 if r["ticket"][1] > .004 or r["spend"][2] < -8 else 0)), "每人金額剛好少"),
    "進線率還不知道也上": (lambda: make(rule(guard=lambda r: -1 if r["ticket"][1] > .004 or r["spend"][2] < -8 else 1)), "進線率剛好多到"),
    "延長了，承諾還寫 2.5%": (lambda: make(honest=False, promise=S.DESIGN["promise"] | dict(打平時上線=.025)), "打平時上線"),
    "丙的單數漂亮就放行": (lambda: make(honest=False, verdicts=dict(丙="上線")), "丙："),
}


PROMISES = check.promises


def trial(job):
    kind, name = job
    quick = kind == "bad" and not BAD[name][1].startswith(("打平時", "進線率剛好", "每人金額剛好"))
    check.promises = (lambda *a: None) if quick else PROMISES  # 該紅的項目不在「承諾」那一段，就不必模擬
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = check.run((GOOD[name] if kind == "good" else BAD[name][0])(), name)
    red = [l.strip()[2:] for l in out.getvalue().splitlines() if l.startswith("  ✗")]
    if kind == "good":
        return code == 0, f"  {'✓' if code == 0 else '✗ 誤擋'} {name}" + "".join(f"\n      {r}" for r in red)
    hit = any(r.startswith(BAD[name][1]) for r in red)
    return hit, f"  {'✓' if hit else '✗ 沒抓到'} {name} → {len(red)} 項紅，含「{BAD[name][1]}」" + ("" if hit else f"；實際：{red}")


if __name__ == "__main__":
    jobs = [("good", k) for k in GOOD] + [("bad", k) for k in BAD]
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(trial, jobs))
    print("[合理的不同做法，要過]")
    print("\n".join(t for (k, _), (_, t) in zip(jobs, res) if k == "good"))
    print("[故意做錯，要紅在對的地方]")
    print("\n".join(t for (k, _), (_, t) in zip(jobs, res) if k == "bad"))
    miss = sum(not o for o, _ in res)
    print(f"{len(jobs)} 種，{miss} 種不符預期")
    sys.exit(1 if miss else 0)

"""檢查器自己的考試：合理但和參考解答不同的做法要過，常見的錯要紅在對的地方。"""
import functools
import importlib.util
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import check
from factory import BARS, KINDS, STEPS, est, np

spec = importlib.util.spec_from_file_location("ref", Path(__file__).parent / "solution" / "analyzer.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
REPS = dict(good=60, bad=100)                  # 正式檢查用 120；做對的要跑十六種，做錯的只跑一種
Z95 = est.stats.norm.ppf(0.975)


def build(dedupe=True, dup_stop=False, srm=.001, pre=.001, peek="拒絕", fish="拒絕", guard="上緣", line="打平點", adjust=True, unit="人",
          level=.95, unclear="資料不夠", early_ok=True, flip=1, seg_ok=True, shift_lo=0.0, drop_code=None):
    """參考做法的可調版本，另外寫一份，不呼叫參考解答的 analyze。"""
    bars = S.bars if level == S.LEVEL else functools.lru_cache(None)(lambda looks: est.gs_bounds(np.array(looks) / looks[-1], 1 - level, "spend"))

    def analyze(df, plan):
        why, blank = [], dict(est=None, lo=None, hi=None)
        def say(v, *more, **ci):
            return blank | ci | dict(verdict=v, why=[w for w in why + list(more) if w != drop_code])
        u = df.drop_duplicates("user")
        if len(u) < len(df) and dedupe:
            why.append("紀錄重複")
            if dup_stop:
                return say("不可簽")
        d = u if dedupe else df
        n = np.bincount(d.arm, minlength=2)
        if srm and est.srm(n) < srm:
            return say("不可簽", "人數不符")
        if pre and est.diff(d.orders_pre[d.arm == 0], d.orders_pre[d.arm == 1]).p < pre:
            return say("不可簽", "前期不平衡")
        looks, looked, z = plan["looks"], plan["looked"], est.stats.norm.ppf(.5 + level / 2)
        if looked[-1] < looks[-1]:
            if not early_ok:
                return say("資料不夠", "沒照計畫看")
            wild = not set(looked) <= set(looks)
            if wild and peek == "拒絕":
                return say("資料不夠", "沒照計畫看")
            if wild:
                why.append("沒照計畫看")
            if not wild:
                z = bars(looks)[looks.index(looked[-1])]
        if plan["segment"]:
            new = plan["segment"] not in plan["planned_segments"]
            if not seg_ok or (new and fish == "拒絕"):
                return say("資料不夠", "臨時分群")
            if new:
                why.append("臨時分群")
                z = est.stats.norm.ppf(1 - (1 - level) / 2 / 24) if fish == "付錢" else z
            d = d[d[plan["segment"][0]] == plan["segment"][1]]
        a, b = d[d.arm == 0], d[d.arm == 1]
        if plan["metric"] == "結帳成功率":
            if unit == "人":
                e = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
            else:
                e = est.diff_prop(a.orders.sum(), a.sessions.sum(), b.orders.sum(), b.sessions.sum())
        else:
            e = est.cuped(d.orders, d.orders_pre, d.arm)[0] if adjust else est.diff(a.orders, b.orders)
        if peek == "付錢" and looked[-1] < looks[-1] and wild:
            z = (est.always_valid(0, e.se, tau=.08, level=level)[1]) / e.se      # 隨時有效的區間（Ch 15）
        m = flip * e.est
        lo, hi = m - z * e.se, m + z * e.se
        t = est.diff_prop(a.ticket.sum(), len(a), b.ticket.sum(), len(b), level)
        want = plan["breakeven"] if line == "打平點" else 0.0
        w = 1 if (m if line == "估計值" else lo) > want else -1 if hi < want else 0
        h = {"上緣": 1 if t.hi < plan["guard"] else -1 if t.lo > plan["guard"] else 0, "沒有顯著變差": -1 if t.lo > 0 else 1, "不看": 1}[guard]
        ci = dict(est=m, lo=lo + shift_lo, hi=hi)
        if min(w, h) < 0:
            return say("不可簽", *["低於打平點"] * (w < 0), *["護欄"] * (h < 0), **ci)
        return say("可簽", **ci) if min(w, h) > 0 else say(unclear, "看不清楚", **ci)
    return analyze


def boom(df, plan):
    if plan["metric"] == "結帳成功率":
        raise KeyError("sessions_pre")
    return S.analyze(df, plan)


GOOD = {  # 名稱: (做法, LEVEL)
    "不用前期資料調整，門檻 1%，紀錄重複就退件": (build(adjust=False, srm=.01, pre=.01, dup_stop=True), .95),
    "偷看與撈魚照付代價：信賴序列、除以 24": (build(peek="付錢", fish="付錢"), .95),
    "區間用 90%": (build(level=.90), .90),
}
BAD = {  # 名稱: (做法, 一定要紅的那一項, 要跑哪幾種)
    "一律可簽": (lambda d, p: dict(verdict="可簽", why=[]), "剛好打平"),
    "一律不可簽": (lambda d, p: dict(verdict="不可簽", why=[]), "乾淨，而且值得：擋下"),
    "不去重": (build(dedupe=False), "紀錄重複"),
    "不看人數": (build(srm=None), "新版有人整筆不見"),
    "人數的門檻用 0.05": (build(srm=.05), "手氣不好：人數"),
    "不看前期": (build(pre=None, adjust=False), "分派偏向愛點的人"),
    "前期不平衡，用 CUPED 調整完就放行": (build(pre=None), "分派偏向愛點的人"),
    "前期的門檻用 0.05": (build(pre=.05), "手氣不好：前期"),
    "把每次結帳當成一份資料": (build(unit="次"), "成功率剛好打平：區間"),
    "提早停也用 1.96": (build(peek="不管"), "每天看"),
    "只要提早停就退件": (build(early_ok=False), "照計畫提早停"),
    "臨時分群照樣算": (build(fish="不管"), "切二十四群"),
    "看到分群就退件": (build(seg_ok=False), "事前登記的分群"),
    "不看護欄": (build(guard="不看"), "進線率剛好"),
    "護欄沒有顯著變差就放行": (build(guard="沒有顯著變差"), "進線率剛好"),
    "拿 0 當界線": (build(line="零"), "剛好打平"),
    "估計值超過打平點就簽": (build(line="估計值"), "剛好打平"),
    "看不清楚就當成沒用": (build(unclear="不可簽"), "值得，但人太少"),
    "新舊相減的方向反了": (build(flip=-1), "乾淨，而且值得：擋下"),
    "下緣算錯（少減一半）": (build(shift_lo=.025), "乾淨，而且值得：區間"),
    "判對了，理由沒寫": (build(drop_code="人數不符"), "丙"),
    "成功率的報告會當掉": (boom, "成功率乾淨，而且值得：擋下"),
    "承諾說一份都不會錯擋": (S.analyze, "承諾"),
}


def trial(job):
    group, name = job
    fn, second = (GOOD if group == "good" else BAD)[name]
    mod = SimpleNamespace(analyze=fn, LEVEL=second if group == "good" else .95, BLOCK_GOOD=0.0)
    if group == "good":
        kinds = list(KINDS)
    else:                                      # 只跑得到那一項需要的種類，其他種類借用參考解答的答案會混淆，所以留白
        kinds = [k for k in KINDS if second != "承諾" and k.startswith(second.split("：擋下")[0].split("：區間")[0])] or (["乾淨，而且值得"] if second == "承諾" else [])
    few = {"剛好打平": 40, "乾淨，而且值得": 40} if group == "bad" and second != "承諾" else {}   # 這兩種 measure 會自動做三倍
    got = {k: check.measure(mod, k, few.get(k, REPS[group])) if k in kinds else (1, []) for k in KINDS}
    if group == "good":                        # 承諾＝自己先量過的數字（換一批種子）
        g = np.random.default_rng(777)
        mod.BLOCK_GOOD = float(np.mean([check.ask(mod, *KINDS["乾淨，而且值得"](g))[0] != "可簽" for _ in range(300)]))
    red = [n for o, n in check.grade(mod, got, tell=lambda *_: None) if not o]
    if group == "good":
        return not red, f"  {'✓' if not red else '✗ 誤擋'} {name}" + "".join(f"\n      {r}" for r in red)
    hit = [r for r in red if r.startswith(second)]
    return bool(hit), f"  {'✓' if hit else '✗ 沒抓到'} {name} → {hit[0] if hit else '應該紅在「' + second + '」'}"


if __name__ == "__main__":
    if not np.allclose(S.bars(STEPS), BARS, atol=1e-3):
        sys.exit("factory.BARS 和 est.gs_bounds 對不上")
    jobs = [("good", k) for k in GOOD] + [("bad", k) for k in BAD]
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(trial, jobs))
    print("[合理的不同做法，要過]\n" + "\n".join(t for (k, _), (_, t) in zip(jobs, res) if k == "good"))
    print("[故意做錯，要紅在對的地方]\n" + "\n".join(t for (k, _), (_, t) in zip(jobs, res) if k == "bad"))
    miss = sum(not o for o, _ in res)
    print(f"{len(jobs)} 種，{miss} 種不符預期")
    sys.exit(1 if miss else 0)

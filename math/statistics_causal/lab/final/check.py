"""檢查一份決策包：uv run python final/check.py final/mine（加 --plan 只看計畫）
看結構、數字算不算得出來、各份文件有沒有自相矛盾；不規定要選哪個設計或結論。結束碼：0 全過、1 有紅字、2 讀不到。"""
import importlib.util
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import factory
import pipe
from case import ACTIONS, ACTIVE, DESIGNS, HERE, KINDS, SEED, STATUS, TARGETS, dag, est, load, np

import key  # isort: skip

SEEDS = range(901, 921)                                               # 二十份沒看過的資料
FIVE = dict(who="對誰", versus="和什麼比", outcome="看什麼結果", horizon="多久", summary="怎麼摘要")
FIT = {"隨機通知信": {"complier", "notified"}, "營運的前後比較": {"region"}, "區的差異中的差異": {"region"}, "店家門檻的斷點": {"shop_gap"}, "啟用的減沒啟用的": {"complier"}}
CONST = {"4", "8", "9", "10", "12", "28", "40", "50", "60", "95", "1,000", "42", "100"}   # 題目給的常數，備忘裡可以直接寫


def borrow(path, name):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.pop(0)
    return m


say, review = borrow(HERE.parent / "ch40" / "say.py", "say40"), borrow(HERE.parent / "ch41" / "review.py", "review41")


class Red(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Red(why)


def near(a, b, tol):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tol


def words(s, n):
    return isinstance(s, str) and len(s.strip()) >= n


# ── 一、計畫 ─────────────────────────────────────────────────
def five(P, **_):
    e = P["plan"].get("estimand", {})
    lack = [v for k, v in FIVE.items() if not words(e.get(k), 2)]
    need(not lack, f"估計目標缺：{'、'.join(lack)}")
    t, d = P["plan"].get("target"), P["plan"].get("design")
    need(t in TARGETS, f"target 要是 {'、'.join(TARGETS)} 之一")
    need(d in DESIGNS, f"design 要是 {'、'.join(DESIGNS)} 之一")
    need(t in FIT[d], f"「{d}」估不出「{TARGETS[t]}」")
    return f"{d}，估{TARGETS[t]}"


def graph(P, **_):
    n = P["plan"].get("nodes", {})
    try:
        pa = dag.parse(P["plan"].get("graph", ""))
    except ValueError as e:
        raise Red(str(e)) from None
    z, d, y, unseen = n.get("z"), n.get("d"), n.get("y"), n.get("unseen") or []
    need(d and y, "nodes 的 d（做了什麼）和 y（結果）還沒填")
    lost = [v for v in ([z] if z else []) + [d, y, *unseen] if v not in pa]
    need(not lost, f"nodes 裡的「{'、'.join(map(str, lost))}」不在圖上")
    need(d in dag.ancestors(pa, [y]), f"圖上「{d}」到不了「{y}」，那還要估什麼")
    if P["plan"]["design"] == "隨機通知信":
        need(z, "用推力的設計，nodes 要填 z（推的是什麼）")
        need(d in dag.descendants(pa, z), f"「{z}」推不動「{d}」")
        need(dag.backdoor(pa, z, y)[0], f"有箭頭讓「{z}」和「{y}」有共同原因，那它就不是擲銅板決定的")
        side = [p for p in dag.paths(pa, z, y) if "<-" not in p and d not in p.split()]
        need(not side or P["plan"]["target"] == "notified", f"旁路：{'；'.join(side)}。照這張圖，除以啟用率會算錯")
    free = dag.adjustment_sets(pa, d, y, unseen)
    need(not free, f"照這張圖，控制{'、'.join(free[0]) or '零個變數'}就能直接比「{d}」有沒有，那為什麼不直接比？看不到的原因還沒畫" if free else "")
    return f"{len(pa)} 個節點，直接比「{d}」有沒有，後門關不上"


def rule(P, **_):
    r, b = P["plan"].get("rule", {}), P["plan"].get("breakeven", "")
    need(words(b, 15) and re.search(r"\d", b), "breakeven 要寫出算法，不能只有一個詞")
    need(all(words(r.get(k), 8) for k in ("above", "across", "below")), "rule 要寫三種結果各做什麼：above、across、below")
    need(len({r[k] for k in ("above", "across", "below")}) == 3, "三種結果做的事都一樣，那就不用分析了")
    return "三種結果，三種做法"


def plans(P, **_):
    c, chk = P["plan"].get("cleaning", []), P["plan"].get("checks", [])
    need(len(c) >= 2 and all(words(x, 8) for x in c), "cleaning 至少兩條：誰留下、重送的列怎麼辦")
    need(len(chk) >= 2 and all(words(x.get(k), 4) for x in chk for k in ("what", "expect", "else")), "checks 至少兩個，每個要有 what、expect、else（沒過的話怎麼辦）")
    return f"清理 {len(c)} 條、檢查 {len(chk)} 個"


def locked(P, folder, **_):
    log = json.loads((folder / "out" / "lock.json").read_text())
    need(log[-1]["plan"] == pipe.sha(folder / "plan.json"), "計畫在鎖住之後改過，沒有登記理由")
    if len(log) > 1:
        need("改過計畫" in P["memo"], f"計畫改過 {len(log) - 1} 次，備忘要說「改過計畫」和原因")
    return f"第 {len(log)} 版" + ("，備忘有說明" if len(log) > 1 else "")


# ── 二、數字 ─────────────────────────────────────────────────
def rerun(P, folder, num, **_):
    bad = pipe.verify(folder, num)
    need(not bad, "；".join(bad[:3]))
    need({"main", "main_lo", "main_hi", "breakeven"} <= set(num), "analyze 要回傳 main（三個數字）與 breakeven")
    return f"{len(num)} 個數字，重算相同"


def heads(P, num, **_):
    if P["plan"]["design"] != "隨機通知信":
        return "沒有用通知信，略過"
    a, b = num.get("control"), num.get("sent")
    need(a and b, "analyze 要回傳 control、sent 兩組的人數")
    p = est.srm([a, b])
    need(p > 0.0005, f"{a:,.0f} 比 {b:,.0f}，SRM p={p:.1g}：有人不見了")
    need(a <= key.facts()["sent"][0] and b <= key.facts()["sent"][1], f"{a:,.0f} 與 {b:,.0f} 比抽籤名單的人還多，重送的列算了兩次")
    return f"{a:,.0f} 比 {b:,.0f}，SRM p={p:.2f}"


@lru_cache(None)
def answer(seed, target):
    return factory.make(seed)[1][target]


def aim(P, mod, **_):
    t = P["plan"]["target"]
    try:
        got = np.array([[pipe.run(mod, load(s))[k] for k in ("main", "main_lo", "main_hi")] for s in SEEDS])
    except Exception as e:  # noqa: BLE001  讀者的程式可能丟任何錯
        raise Red(f"換一份資料就跑不動，{type(e).__name__}: {e}") from None
    true = np.array([answer(s, t) for s in SEEDS])
    half, off = (got[:, 2] - got[:, 1]).mean() / 2, (got[:, 0] - true).mean()
    hit = int(((got[:, 1] <= true) & (true <= got[:, 2])).sum())
    need(len(set(got[:, 0])) > 1, "不管餵什麼資料都回傳同一個數字")
    need(half > 0 and (got[:, 1] < got[:, 0]).all() and (got[:, 0] < got[:, 2]).all(), "main 要是（估計, 下緣, 上緣）")
    need(abs(off) <= 0.4 * half, f"換 20 份資料，平均偏掉 {off:+.2f}，區間半寬才 {half:.2f}。不是手氣，是估錯東西")
    need(hit >= 16, f"換 20 份資料，95% 區間只套中 {hit} 次")
    return f"換 20 份資料，平均偏掉 {off:+.3f}，區間套中 {hit} 次"


def line(P, num, **_):
    t = P["plan"]["target"]
    need(t != "shop_gap", "店家多幾 % 和每單毛利不是同一個單位，也沒有扣掉從別家搬來的單，算不出公司的打平點")
    lo, hi = sorted((key.breakeven(t), key.breakeven(t, always=t != "region")))
    b = num["breakeven"]
    need(0.96 * lo <= b <= 1.04 * hi, f"打平點 {b:.3f}，照規格的成本應該在 {lo:.3f}～{hi:.3f} 之間")
    return f"{b:.3f}，估計 {num['main']:.3f}（{num['main_lo']:.3f}～{num['main_hi']:.3f}）{side(num)}"


def side(num):
    return "整段在它上面" if num["main_lo"] > num["breakeven"] else "整段在它下面" if num["main_hi"] < num["breakeven"] else "跨過它"


# ── 三、取捨、敏感度、決定 ──────────────────────────────────────
def designs(P, **_):
    D = P["after"].get("designs", {})
    lack = [k for k in DESIGNS if k not in D]
    need(not lack, f"還沒交代：{'、'.join(lack)}")
    for k in DESIGNS:
        need(D[k].get("status") in STATUS, f"「{k}」的 status 要是 {'、'.join(STATUS)} 之一")
        need(words(D[k].get("answers"), 8), f"「{k}」要寫 answers：它回答的是哪一題")
        need(words(D[k].get("why"), 12) and re.search(r"\d", D[k]["why"]), f"「{k}」的 why 要有一個你查過的數字")
    main = [k for k in DESIGNS if D[k]["status"] == "主要"]
    need(main == [P["plan"]["design"]], f"計畫寫的主要設計是「{P['plan']['design']}」，這裡是「{'、'.join(main) or '沒有'}」")
    return f"主要：{main[0]}；" + "；".join(f"{s}：{'、'.join(k for k in DESIGNS if D[k]['status'] == s)}" for s in STATUS[1:] if any(D[k]["status"] == s for k in DESIGNS))


def flips(P, num, **_):
    f, t = key.facts(), P["plan"]["target"]
    m, b = num["main"], num["breakeven"]
    want = dict(bypass=(m - b) * (f["push"] if t == "complier" else 1), always=key.breakeven(t, True) if t != "region" else None, fade=b / m, drift=(m - b) / 12)
    must = "drift" if t == "region" else "bypass"
    S = P["after"].get("sensitivity", [])
    need(len(S) >= 2 and must in [x.get("kind") for x in S], f"至少兩項，其中一項要是主要設計最怕的 {must}（{KINDS[must]}）")
    for x in S:
        k = x.get("kind")
        need(k in KINDS, f"kind 要是 {'、'.join(KINDS)} 之一")
        need(want[k] is not None, f"{k} 不適用於這個估計目標")
        need(near(x.get("value"), want[k], max(0.03 * abs(want[k]), 0.0006)), f"{k}：填 {x.get('value')}，用你自己的估計算出來是 {want[k]:.4f}（{KINDS[k]}）")
        need(words(x.get("actual"), 12), f"{k} 要寫 actual：實際上可能有多強，你怎麼查的")
    return "；".join(f"{x['kind']} {x['value']}" for x in S)


def decide(P, num, **_):
    D, t = P["after"].get("decision", {}), P["plan"]["target"]
    act, where = D.get("action"), side(num)
    need(act in ACTIONS, f"action 要是 {'、'.join(ACTIONS)} 之一")
    need(words(D.get("reason"), 15), "reason 沒有寫")
    mid, low = key.money(t, num["main"]), key.money(t, num["main_lo"])
    cash = lambda k, v, what: need(near(D.get(k), v, max(0.05 * abs(v), 1)), f"{act}要寫 {k}：{what}，用你的數字算是每四週 {v:.0f} 萬，填的是 {D.get(k)}")  # noqa: E731
    if act == "全台上線":
        need(where != "整段在它下面", "區間整段低於打平點，卻要全台上線")
        if where == "跨過它":
            cash("price", low, "真值在下緣時的虧損")
        r = D.get("recheck", {})
        need(isinstance(r.get("week"), int) and 0 < r["week"] <= 52 and all(words(r.get(k), 4) for k in ("metric", "line", "compare")), "只量了四週就全台上線，要寫 recheck：第幾週（week）、看什麼（metric）、和誰比（compare）、多少就停（line）")
        return f"{act}；第 {r['week']} 週重看；{where.replace('它', '打平點')}"
    if act == "抽籤試辦":
        return trial(D.get("trial", {}))
    if act == "停辦":
        need(where != "整段在它上面", "區間整段高於打平點，卻要停辦")
    if mid > 0:
        cash("regret", mid, "估計值如果是對的，放棄了多少")
    need(words(D.get("until"), 10), f"{act}要寫 until：看到什麼會改變決定")
    return f"{act}；放棄的期望值每四週 {max(mid, 0):.0f} 萬；{where.replace('它', '打平點')}"


def trial(T):
    unit, n, se, ln = T.get("unit"), T.get("each"), T.get("se"), T.get("line")
    need(unit in ("人", "區"), "trial.unit 要寫籤抽在哪一層：人 或 區")
    need(isinstance(n, int) and 2 <= n <= (210_000 if unit == "人" else 14), "trial.each 每組幾個單位；還沒上線的只有 28 區、42 萬人")
    need(isinstance(T.get("weeks"), int) and T["weeks"] > 4, "trial.weeks 要超過 4 週，否則和已經有的資料答的是同一題")
    lo, hi = key.trial_se(unit, n)
    need(isinstance(se, (int, float)) and lo <= se <= hi, f"每組 {n:,} {unit}，標準誤大約在 {lo:.4f}～{hi:.4f} 之間，填的是 {se}")
    f = key.facts()
    full = (50 * f["c1"] + 1) / 60 * (1 if unit == "人" else 250)
    need(near(ln, full, 0.05 * full), f"過關線：試辦的人連自己會啟用的都算進去，每{'人' if unit == '人' else '千人每週'}的打平點是 {full:.3f}，填的是 {ln}")
    need(2.8 * se <= ln, f"看得到的最小效果是 {2.8 * se:.3f}，比打平點 {ln} 還大，試完還是不知道")
    need(words(T.get("rule"), 15), "trial.rule 要寫三種結果各做什麼")
    return f"抽{unit}，每組 {n:,}，{T['weeks']} 週；看得到的最小效果 {2.8 * se:.3f}，過關線 {ln}"


# ── 四、給人看的 ──────────────────────────────────────────────
def memo(P, folder, **_):
    text, D = (folder / "out" / "memo.md").read_text(encoding="utf-8"), P["after"]
    raw = re.sub(r"\{[^}]*\}", "", P["memo"])
    stray = [x for x in re.findall(r"\d[\d,]*(?:\.\d+)?", raw) if x not in CONST and x not in D.get("numbers", {})]
    need(not stray, f"手抄的數字：{'、'.join(stray)}。用 {{名稱}} 從結果帶進來，或在 after.json 的 numbers 登記出處")
    need(re.search(r"\{\w+_lo\b", P["memo"]) and re.search(r"\{\w+_hi\b", P["memo"]), "備忘沒有範圍：至少一個數字要帶 _lo 與 _hi")
    need(D["decision"]["action"][:2] in text, f"備忘沒有寫出決定「{D['decision']['action']}」")
    need("四週" in text, "備忘沒有說這個數字量了多久")
    need("改口" in text or "改變決定" in text, "備忘要有一句：什麼會讓我改口")
    size = len(re.sub(r"\s", "", text))
    need(size <= 650, f"{size} 字，一頁放不下（上限 650）")
    bad = say.check(text)
    need(not bad, f"Ch 40 的文字檢查：{'、'.join(bad)}")
    return f"{size} 字，數字都從結果帶進來"


def card(P, **_):
    c = P["card"]
    bad = review.problems(c)
    need(not bad, "；".join(bad[:3]))
    v, stop, rest = review.verdict(c)
    final = c.get("final", v)
    need(final == v or words(c.get("why"), 10), f"清單算出來是「{v}」，你寫「{final}」，要在 why 說明")
    need(not (final == "退回" and P["after"]["decision"]["action"] == "全台上線"), "自己審成「退回」，決定卻是全台上線")
    open_ = stop + rest
    return f"{final}" + (f"；自己承認還沒答好的：{'、'.join(open_)}" if open_ else "")


STEPS = [("計畫", [("估計目標", five), ("因果圖", graph), ("決定規則", rule), ("清理與檢查", plans), ("有沒有偷改", locked)]),
         ("數字", [("重算", rerun), ("人數", heads), ("瞄準", aim), ("打平點", line)]),
         ("取捨與決定", [("五種做法", designs), ("敏感度", flips), ("決定", decide)]),
         ("給人看的", [("一頁備忘", memo), ("自我審查", card)])]


def grade(folder, quiet=True, plan_only=False):
    """回傳紅字清單 [(項目, 原因)]。plan_only：資料還沒碰，只看計畫。"""
    folder, talk = Path(folder), (lambda s: None) if quiet else print
    P = {k: json.loads((folder / f"{k}.json").read_text(encoding="utf-8")) for k in ("plan", "after", "card")} | dict(memo=(folder / "memo.md").read_text(encoding="utf-8"))
    if plan_only:
        return walk([("計畫", STEPS[0][1][:-1])], P, folder, None, None, talk)
    try:
        mod = pipe.module(folder)
        num = pipe.run(mod, load())
        for f in ("lock.json", "numbers.json", "memo.md"):
            need((folder / "out" / f).exists(), f"沒有 out/{f}：先跑 pipe.py 的 lock 與 build")
    except Exception as e:  # noqa: BLE001
        why = "analyze 還沒寫" if isinstance(e, NotImplementedError) else str(e) if isinstance(e, Red) else f"{type(e).__name__}: {e}"
        talk(f"✗ 分析跑不起來：{why}")
        return [("分析", why)]
    return walk(STEPS, P, folder, num, mod, talk)


def walk(parts, P, folder, num, mod, talk):
    red = []
    for part, steps in parts:
        talk(f"[{part}]")
        for name, fn in steps:
            try:
                talk(f"  ✓ {name}　{fn(P, folder=folder, num=num, mod=mod)}")
            except Red as e:
                red.append((name, str(e)))
                talk(f"  ✗ {name}　{e}")
            except (KeyError, TypeError, AttributeError, IndexError) as e:
                red.append((name, f"格式不對，{type(e).__name__}: {e}"))
                talk(f"  ✗ {name}　{red[-1][1]}")
    return red


if __name__ == "__main__":
    only = "--plan" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--plan"]
    folder = Path(args[0]) if args else HERE / "mine"
    try:
        red = grade(folder, quiet=False, plan_only=only)
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR 讀不到決策包：{e}")
        sys.exit(2)
    print(f"FAIL：{len(red)} 項沒過" if red else "PASS：計畫寫齊了，可以鎖了" if only else "PASS：結構齊全，數字算得出來，沒有自相矛盾。決定對不對，要你自己負責")
    sys.exit(bool(red))

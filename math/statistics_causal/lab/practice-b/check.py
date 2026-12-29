"""練習 B 檢查器：uv run python practice-b/check.py practice-b/mine.py
結束碼 0＝全過、1＝有沒過的、2＝沒有檢查到東西。它看不出來的事列在教材「檢查器看不到的」。"""
import functools
import importlib.util
import itertools
import sys
from pathlib import Path

from factory import ARRIVE, COSTS, MARGIN, MAX_SHARE, PAST, PEOPLE, TOL, arms, est, experiment, history, np, report, stats

REPS = 15_000
ANSWERS = ("不上線", "延長", "上線", "查資料")
M = sum(t * 2 / w for _, t, w in COSTS) / MARGIN / PEOPLE
COLS = ("orders", "ticket", "spend")
SPOTS = dict(
    orders={"整段低於 0": (-.030, -.045, -.015), "整段低於打平點": (.001, -.007, .009), "跨過，估計在下": (.006, -.008, .020), "跨過，估計在上": (.018, .004, .033), "整段高於打平點": (.038, .024, .053)},
    ticket={"破了": (.011, .009, .014), "還不知道": (.003, .001, .005), "過關": (.000, -.002, .002)},
    spend={"破了": (-15., -20., -10.), "還不知道": (-5., -10., 0.), "過關": (6., 1., 11.)})
log = []
experiment, history, report = (functools.lru_cache(None)(f) for f in (experiment, history, report))  # 同一份資料不重造


def ok(cond, name, why=""):
    log.append(bool(cond))
    print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond or not why else f"：{why}"))
    return bool(cond)


def near(x, want, rel):
    return isinstance(x, (int, float, np.number)) and np.isfinite(x) and abs(x - want) <= rel * abs(want)


def design(D):
    print("[一] 設計書")
    for k in ("對誰", "改動", "結果", "多久", "摘要"):
        ok(len(str(D.get(k, "")).strip()) >= 4, f"估計目標：{k}", "還沒寫")
    ok(D["unit"] == "user", "分派單位", "同一個人這次看到外送費、下次看不到，兩版會互相影響；整區分派只有 40 個單位")
    why = {"success": "分母是結帳次數，新版會改變它（Ch 12 第五節）", "orders_per_buyer": "分母是下過單的人，新版會改變這群人是誰", "spend": "成本表給的是每單毛利，金額換不成打平點"}
    ok(D["primary"] == "orders", "主指標", why.get(D["primary"], "要能用成本表換成錢"))
    ok(near(D["breakeven"], M, 0.01), "打平點", f"填的是 {D['breakeven']}；檢查週數有沒有對齊、分母是不是全部沒有卡的人")
    ok(D["worth"] is not None and M < D["worth"] <= max(PAST), "懊惱的效果", f"要大於打平點，而且不能超過歷史上最大的 {max(PAST)}")
    if not ok(D["level"] and .90 <= D["level"] <= .99 and .70 <= D["power"] <= .99, "區間與檢定力", "level 用 0.90～0.99，power 用 0.70～0.99"):
        return False
    sd, gap = history()[list(COLS)].fillna(0).std(), dict(orders=(D["worth"] or 0) - M, ticket=TOL["ticket"], spend=-TOL["spend"])
    for c in COLS:
        want = est.n_per_arm(gap[c], sd[c], 1 - D["level"], D["power"]) if gap[c] > 0 else np.nan
        ok(near(D["need"].get(c), want, 0.02), f"人數：{c}", f"填 {D['need'].get(c)}，用你的 worth、level、power 重算對不上。檢查標準差（空值怎麼算？）與距離（離 0 還是離打平點？）")
    e = D["enroll_days"] or 0
    room = PEOPLE * MAX_SHARE * np.interp(e, [0, *ARRIVE], [0, *ARRIVE.values()]) / 2
    fine = ok(D["n"] and 1_000 <= D["n"] <= room * 1.001, "進得來這麼多人", f"開放 {e} 天、兩成流量，每組最多 {room:,.0f} 人")
    ok(e and D["total_days"] == e + 14, "總天數", "最後進來的人也要看滿 14 天")
    fine &= ok(D["extend"] is not None and 0 <= D["extend"] <= 50_300, "延長的人數", "下個月最多再借到每組 50,300 人；不延長填 0")
    ok(D["explore"] and not set(D["explore"]) & {"orders", "ticket", "spend"}, "探索清單", "列出只看不決定的，而且不能和主指標、護欄重複")
    return fine


def analysis(mod, D):
    print("[二] analyse：兩份沒看過的資料")
    good = experiment(20_000, effect=0.03, harm=0.002, seed=501)
    lost = experiment(50_000, effect=0.03, drop=0.10, seed=502)
    r, a, b = mod.analyse(good.copy()), *(good[good.arm == i].fillna(0) for i in (0, 1))
    for c in COLS:
        w = est.diff(a[c], b[c], D["level"])
        got = tuple(r[c])[:3]
        ok(all(abs(x - y) < 0.15 * w.se for x, y in zip(got, (w.est, w.lo, w.hi))), f"{c} 的估計與區間", f"你的 {got[0]:+.4f}（{got[1]:+.4f}～{got[2]:+.4f}），重算是 {w.est:+.4f}（{w.lo:+.4f}～{w.hi:+.4f}）。依序是估計、下緣、上緣嗎？分母是全部分派到的人嗎？level 有沒有用上？")
    ok(abs(np.log(r["srm"] / est.srm([len(a), len(b)]))) < 0.2, "人數正常時的 srm")
    ok(mod.analyse(lost.copy())["srm"] < 1e-4, "有人消失時的 srm", "兩組人數差很多，p 值應該很小")


def table(mod, D):
    print("[三] decide：每一格都要有答案")
    bad, seen = [], {}
    for srm, p, t, s, stage in itertools.product((1e-6, 0.4), *(SPOTS[c] for c in COLS), (1, 2)):
        r = dict(srm=srm, orders=SPOTS["orders"][p], ticket=SPOTS["ticket"][t], spend=SPOTS["spend"][s])
        d = seen[srm, p, t, s, stage] = mod.decide(r, stage)
        if srm < 0.01:
            want = {"查資料"}
        elif "破了" in (t, s) or p.startswith("整段低於"):
            want = {"不上線"}
        elif p == "整段高於打平點" and t == s == "過關":
            want = {"上線"}
        else:
            want = {"上線", "不上線"} | ({"延長"} if stage == 1 and D["extend"] else set())
        if d not in want:
            bad.append(f"人數{'異常' if srm < .01 else '正常'}、單數{p}、進線{t}、金額{s}、第 {stage} 次 → {d!r}，可以的是 {'／'.join(sorted(want))}")
    ok(not bad, f"{len(seen)} 格", f"{len(bad)} 格不行，前三格：" + "；".join(bad[:3]))
    flip = []
    for (srm, p, t, s, stage), d in seen.items():
        for i, c in enumerate(COLS):
            names, here = list(SPOTS[c]), (p, t, s)
            k = names.index(here[i])
            if srm > .01 and k + 1 < len(names) and d in ANSWERS:
                up = list(here)
                up[i] = names[k + 1]
                d2 = seen[(srm, *up, stage)]
                if d2 in ANSWERS and ANSWERS.index(d2) < ANSWERS.index(d):
                    flip.append(f"{c} 從「{here[i]}」變成「{names[k + 1]}」，判定從{d}退成{d2}")
    ok(not flip and not bad, "結果變好，判定不會變差", "；".join(flip[:2]) or "先補滿上一項")
    return not bad


def play(mod, D, seed, **kw):
    """把 decide 放進做了 REPS 次的實驗。回傳（最後上線、第一次就延長）的比例。"""
    g, z = np.random.default_rng([99, seed]), stats.norm.ppf(0.5 + D["level"] / 2)
    n1, n2 = int(D["n"]), int(D["extend"])

    def one(kws, n):
        return arms(n, REPS, g, **kws)

    def look(a, b, n):
        out = {}
        for c in COLS:
            ma, mb = a[c][0] / n, b[c][0] / n
            se = np.sqrt((a[c][1] / n - ma ** 2 + b[c][1] / n - mb ** 2) / n)
            out[c] = np.stack([mb - ma, mb - ma - z * se, mb - ma + z * se], 1).tolist()
        return [dict(srm=0.5, orders=o, ticket=t, spend=s) for o, t, s in zip(*(out[c] for c in COLS))]

    a, b = one({}, n1), one(kw, n1)  # 對照組、新版
    first = np.array([mod.decide(r, 1) for r in look(a, b, n1)])
    last = first.copy()
    if n2 and (first == "延長").any():
        a2, b2 = one({}, n2), one(kw, n2)
        plus = lambda u, v: {c: (u[c][0] + v[c][0], u[c][1] + v[c][1]) for c in COLS}  # noqa: E731
        second = look(plus(a, a2), plus(b, b2), n1 + n2)
        for i in np.flatnonzero(first == "延長"):
            last[i] = mod.decide(second[i], 2)
    return np.mean(last == "上線"), np.mean(first == "延長")


def promises(mod, D):
    print(f"[四] 承諾：每種真相各做 {REPS:,} 次實驗")
    price = 230 * np.exp(0.55 ** 2 / 2)
    thin = (0.8739 * price + TOL["spend"]) / ((0.8739 + D["worth"]) * price)  # 單數有增加，每人金額卻剛好少 NT$8
    good, wait = play(mod, D, 1, effect=D["worth"])
    tie, _ = play(mod, D, 2, effect=M)
    harm, _ = play(mod, D, 3, effect=D["worth"], harm=TOL["ticket"])
    cheap, _ = play(mod, D, 4, effect=D["worth"], basket=thin)
    P = D["promise"]
    for k, got, tol in (("值得時上線", good, .03), ("打平時上線", tie, .01), ("護欄破時上線", harm, .01), ("第一次就得延長", wait, .03)):
        v = P.get(k)
        ok(v is not None and abs(v - got) <= tol, f"{k}：量到 {100 * got:.1f}%", "還沒填" if v is None else f"你承諾 {100 * v:.1f}%")
    ok(good >= .75, "值得時至少 75% 會上線", f"只有 {100 * good:.0f}%")
    for name, got in (("打平時", tie), ("進線率剛好多到容忍上限時", harm), ("每人金額剛好少 NT$8 時", cheap)):
        ok(got <= .055, f"{name}最多 5% 會上線", f"量到 {100 * got:.1f}%")  # 0.5 個百分點留給模擬誤差


def verdicts(mod):
    print("[五] 三份報告")
    for k in "甲乙丙":
        mine, rule = mod.VERDICTS.get(k), mod.decide(mod.analyse(report(k)), 1)
        ok(mine == rule, f"{k}：你判{mine or '（空白）'}，你的規則判{rule}", "眼睛和規則不一致，改的是哪一個？為什麼？")


def run(mod, name):
    log.clear()
    D, ready = mod.DESIGN, True
    for title, step in (("設計書", lambda: design(D)), ("analyse", lambda: analysis(mod, D)), ("decide", lambda: table(mod, D)),
                        ("承諾", lambda: promises(mod, D)), ("三份報告", lambda: verdicts(mod))):
        if title == "承諾" and not ready:
            print("[四] 承諾")
            ok(False, "沒有模擬", "先修好人數、延長與決策表")
            continue
        try:
            ready &= step() is not False
        except Exception as e:
            ready = False
            ok(False, f"{title} 這一段跑不完", f"{type(e).__name__}: {e}")
    print(f"{'PASS' if all(log) else 'FAIL'} {name}：{len(log)} 項檢查，{log.count(False)} 項沒過")
    return 0 if all(log) else 1


def main(path):
    if not Path(path).is_file():
        print(f"ERROR 沒有這個檔案：{path}")
        return 2
    spec = importlib.util.spec_from_file_location("mine", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        mod.DESIGN, mod.analyse, mod.decide, mod.VERDICTS  # 四樣都要有
    except Exception as e:
        print(f"ERROR 讀不進來：{type(e).__name__}: {e}")
        return 2
    return run(mod, Path(path).name)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else print("用法：check.py mine.py") or 2)

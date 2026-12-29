"""練習 D 檢查器：uv run python practice-d/check.py practice-d/mine
結束碼 0＝全過、1＝有沒過的、2＝沒有檢查到東西。用工廠裡真正的退訂時間與遲到率打分數，不比對參考解答。"""
import importlib.util
import sys
from pathlib import Path

from claims import CLAIMS
from factory import LINE, MONTHS, np, subscriptions, truth, world

SEEDS, MONTHS_OF_SHOPS, SHIFT = 40, 60, 0                       # SHIFT 換一整組考卷
COSTS = [(400, 2_400), (2_500, 2_500), (9_000, 3_000)]          # 考卷的（錯怪, 漏掉），和你手上的不同
KEY = {k: k in "adfhkmn" for k in CLAIMS}
MUST = {"b": "Ch 13：描述不是效果", "j": "這是一批人的平均，不是每一家的保證", "o": "Ch 27：被挑出來的，下個月本來就會變好"}
CELLS = [(k, a, b) for k in (0, 1) for a, b in ((0, 1), (1, 3), (3, 9), (9, 14))]


def load(folder):
    spec = importlib.util.spec_from_file_location("mine_reports", Path(folder) / "reports.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.churn_report, mod.next3, mod.warn, mod.CAN_SAY  # 四樣都要有
    return mod


def rare(p, n):
    """n 次裡該有 p 成，因為次數有限會晃，留三個標準誤。"""
    return 3 * np.sqrt(p * (1 - p) / n)


def churn(mod, ok):
    for kind, want, name in (("steady", True, "風險一直是 1.6 倍的世界"), ("cliff", False, "只有第一個月不同的世界")):
        T, hit, ph, hr = truth(kind), [], [], []
        for s in range(SEEDS):
            r = mod.churn_report(subscriptions(kind, SHIFT + 5_000 + s)[0])
            iv = [r["still12"][0], r["still12"][1], r["gap12"]]
            hit.append([lo <= true <= hi and lo < hi for (_, lo, hi), true in zip(iv, (T[0][0], T[1][0], T[1][1] - T[0][1]))])
            ph.append(bool(r["ph"]) == want)
            hr.append(r["hr"])
        h = np.mean(hit, 0)
        for v, what in zip(h, ("自己來的，12 個月還在", "首月 1 元，12 個月還在", "頭 12 個月平均差幾個月")):
            ok(v >= .95 - rare(.95, SEEDS), f"{name}｜{what}：95% 區間套中 {v:.0%}", "還在訂的人怎麼放的？兩個管道有沒有分開算？")
        ok(np.mean(ph) >= .85, f"{name}｜ph 判對 {np.mean(ph):.0%}", "把觀察期切開，各算一次風險比（Ch 25 第七節）")
        if want:
            given = [v for v in hr if v is not None]
            ok(len(given) >= .8 * SEEDS and np.mean([lo <= 1.6 <= hi for _, lo, hi in given]) >= .8, f"{name}｜有給風險比，而且套中", "風險比要取 exp，並附區間")
        else:
            ok(all(v is None for v, p in zip(hr, ph) if p) and any(ph), f"{name}｜沒有拿一個風險比代表整段", "ph 是 False 時，hr 要是 None")


def forecast(mod, ok):
    for kind, name in (("steady", "風險一直是 1.6 倍的世界"), ("cliff", "只有第一個月不同的世界")):
        rows = []
        for s in range(SEEDS // 2):
            df, life = subscriptions(kind, SHIFT + 6_000 + s)
            here = (df.cancelled == 0).to_numpy()
            who = df[here].reset_index(drop=True)
            p = np.asarray(mod.next3(df, who.drop(columns="cancelled").copy()), float)
            assert p.shape == (len(who),), f"next3 應該回傳 {len(who)} 個數字，現在是 {p.shape}"
            rows.append(np.c_[p, life[here] - who.months_seen <= 3, who.invite, who.months_seen, who.orders_pre])
        d = np.concatenate(rows)
        far, near = d[d[:, 3] > MONTHS - 3 + .01], d[d[:, 3] < 14]
        ok(np.isnan(far[:, 0]).all(), f"{name}｜看不到的地方說看不到", f"訂了 15 個月以上的人，三個月後超出資料範圍，應該是 NaN；有 {np.mean(~np.isnan(far[:, 0])):.0%} 給了數字")
        if not ok(np.isnan(near[:, 0]).mean() < .01, f"{name}｜看得到的都有答案", "訂不到 14 個月的人都算得出來"):
            continue
        gap = []
        for k, a, b in CELLS:
            m = (near[:, 2] == k) & (near[:, 3] >= a) & (near[:, 3] < b)
            gap.append((abs(near[m, 0].mean() - near[m, 1].mean()), f"{'首月 1 元' if k else '自己來的'}、已訂 {a}～{b} 個月：你說 {near[m, 0].mean():.0%}，實際 {near[m, 1].mean():.0%}"))
        ok(max(gap)[0] <= .03, f"{name}｜說幾成就是幾成，八群裡最多差 {100 * max(gap)[0]:.1f} 個百分點", max(gap)[1])


def best(k, n):
    """知道工廠機制的人（但不知道哪一家是哪一家）算出來的超標機率。拿來當「資料能做到多好」的標竿。"""
    x = np.linspace(-6, 3, 500)
    p = world.expit(x)
    w = -(x + 2) ** 2 / 2 / (0.35 ** 2 + 0.45 ** 2) + k[:, None] * np.log(p) + (n - k)[:, None] * np.log(1 - p)
    w = np.exp(w - w.max(1, keepdims=True))
    return w[:, p > LINE].sum(1) / w.sum(1)


def lists(mod, ok):
    out = {c: [] for c in COSTS}
    for s in range(MONTHS_OF_SHOPS):
        m = 800 if s % 2 else 300                               # 有大平台也有小平台，寫死家數會露餡
        df, t = world.shops(m=m, seed=SHIFT + 90_000 + s)
        name = np.random.default_rng([71, s]).permutation(5 * m)[:m]  # 店號不是列號
        df, p = df.assign(shop=name), t.hidden.p.to_numpy()
        bad, b = p > LINE, best(df.late.to_numpy(), df.orders.to_numpy())
        for W, M in COSTS:
            r = mod.warn(df.copy(), W, M)
            assert set(r["shops"]) <= set(name.tolist()), "名單裡有不存在的店號"
            on = np.isin(name, list(r["shops"]))
            cost = lambda o: (o & ~bad).sum() * W + (~o & bad).sum() * M  # noqa: B023,E731
            out[W, M].append([cost(on), cost(b > W / (W + M)), cost(np.zeros(m, bool)), on.sum(), (on & ~bad).sum(), (~on & bad).sum(), bad.sum(), r["wrong"], r["missed"]])
    for (W, M), v in out.items():
        c, top, none, size, wrong, missed, bads, say_w, say_m = np.mean(v, 0)
        head = f"錯怪 {W:,}、漏掉 {M:,}"
        ok(c <= 1.08 * top, f"{head}｜平均放 {size:.0f} 家，錯怪率 {wrong / max(size, 1):.0%}、漏抓率 {missed / bads:.0%}；代價 {c:,.0f}（資料能做到的約 {top:,.0f}，什麼都不做 {none:,.0f}）", "代價比做得到的高出 8% 以上。名單該更長還是更短？")
        ok(abs(say_w - wrong) <= max(1.0, .15 * wrong) and abs(say_m - missed) <= .15 * missed, f"{head}｜你說會錯怪 {say_w:.1f}、漏掉 {say_m:.1f}，實際 {wrong:.1f}、{missed:.1f}", "把名單上每家「其實沒超標」的機率加起來，名單外每家「其實超標」的機率加起來")


def sentences(mod, ok):
    mine = mod.CAN_SAY
    if not ok(all(isinstance(mine.get(k), bool) for k in CLAIMS), "十五句都有填 True 或 False"):
        return
    off = [k for k in CLAIMS if mine[k] != KEY[k]]
    for k, why in MUST.items():
        ok(k not in off, f"{k} 句不能寫", why)
    ok(len(off) <= 2, f"十五句裡和檢查器不同的有 {len(off)} 句", "多放行的：" + ("、".join(k for k in off if mine[k]) or "無") + "；多擋的：" + ("、".join(k for k in off if not mine[k]) or "無"))
    if 0 < len(off) <= 2:
        print(f"  （過關，但請想想：{'、'.join(off)}）")


def run(mod, name, only=None):
    log = []

    def ok(cond, what, why=""):
        log.append((bool(cond), what))
        print(f"  {'✓' if cond else '✗'} {what}" + ("" if cond or not why else f"：{why}"))
        return bool(cond)

    for i, (title, step) in enumerate((("退訂報告", churn), ("接下來三個月", forecast), ("店家名單", lists), ("哪些話可以寫", sentences))):
        if only is not None and i not in only:
            continue
        print(f"[{'一二三四'[i]}] {title}")
        try:
            step(mod, ok)
        except Exception as e:  # noqa: BLE001  讀者的程式可能丟任何錯
            ok(False, f"{title}這一段跑不完", f"{type(e).__name__}: {e}")
    bad = sum(not c for c, _ in log)
    print(f"{'FAIL' if bad or not log else 'PASS'} {name}：{len(log)} 項檢查，{bad} 項沒過")
    return log


def main(folder):
    if not (Path(folder) / "reports.py").is_file():
        print(f"ERROR 找不到 {folder}/reports.py")
        return 2
    try:
        mod = load(folder)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR 讀不進來：{type(e).__name__}: {e}")
        return 2
    log = run(mod, Path(folder).name)
    return 0 if log and all(c for c, _ in log) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else print("用法：check.py practice-d/mine") or 2)

"""檢查一份交件：uv run python practice-e/check.py 資料夾
函式拿沒看過的資料重跑；其餘的格子只和「你自己算出來的數字」對帳，不和參考解答比結論。
結束碼：0 全過、1 有紅字、2 檔案讀不進來。"""
import importlib.util
import re
import sys
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np

from case import ACTIVE, BUDGET, CASES, COUPON, DESIGNS, FAILS, FEE, MARGIN, SHIP, VERDICTS, WHO, chapter, data, est

PEOPLE, SEEDS = data("people")[0], range(901, 921)       # 二十份你沒看過的資料
PER = 4 / 1000 / PEOPLE.card.mean()                      # 每千人每週 → 每位持卡人每四週
SENT = data("letters")[0].groupby("invited").card.mean()
PUSH = SENT[1] - SENT[0]                                 # 寄信讓辦卡率多幾成
EVEN = (SHIP * PEOPLE.orders[PEOPLE.card == 1].mean() - FEE) / MARGIN
FEEDS = dict(naive=lambda: (PEOPLE,), adjust=lambda: (PEOPLE,), invite=lambda: (data("letters")[0],), points=lambda: (data("gift")[0],),
             rollout=lambda: (data("panel")[0], PEOPLE), late=lambda: (data("panel")[0], PEOPLE))
OK_WHO = dict(naive={"兩群不同的人"}, invite={"收到信才辦的人"}, points={"剛滿門檻的人"}, rollout={"持卡人"}, late={"第三批的持卡人"})
OK_FAILS = dict(naive="甲", adjust="甲", invite="乙", points="丙", rollout="丁戊", late="丁戊")
OK_ORDERS = dict(naive=(4.4, 4.7), invite=(3.2, 3.5), points=(4.6, 5.3), rollout=(4.4, 4.7), late=(4.3, 4.7))
OK_USE = dict(加碼={"持卡人", "收到信才辦的人"}, 寄信={"收到信才辦的人"}, 門檻={"剛滿門檻的人"}, 新區={"第三批的持卡人"}, 上限=set())


class Red(Exception):
    pass


@lru_cache(None)
def call(fn, key, seed=None):
    """在一份資料上跑讀者的函式，回傳三個有限、由小到大排得好的數字。"""
    if seed is None:
        args = FEEDS[key]()
    elif key == "adjust":
        args = (data("people", seed, confounding="observed")[0],)
    else:
        args = (data(dict(invite="letters", points="gift").get(key, "panel"), seed)[0],) + ((PEOPLE,) if key in ("rollout", "late") else ())
    try:
        v = np.asarray(fn(*[a.copy() for a in args]), float)
    except NotImplementedError:
        raise Red("還沒寫") from None
    except Exception as e:  # noqa: BLE001  讀者的程式可能丟任何錯
        raise Red(f"執行失敗，{type(e).__name__}: {e}") from None
    if v.shape != (3,) or not np.isfinite(v).all() or not v[1] < v[0] < v[2]:
        raise Red(f"要回傳（估計, 下緣, 上緣），下緣 < 估計 < 上緣，得到 {v}")
    return tuple(v.tolist())


def answer(key, seed, target):
    """這份資料裡，照你宣稱的估計目標，正確答案是多少。"""
    if key == "adjust":
        return data("people", seed, confounding="observed")[1]["ATT" if target == "持卡人" else "ATE"]
    if key == "invite":
        return data("letters", seed)[1]["LATE"]
    if key == "points":
        return data("gift", seed)[1]["effect_at_cutoff"]
    df, truth = data("panel", seed)
    if key == "late":
        return truth["by_cohort"]["late"] * PER
    if target == "全部":
        return truth["ATT"] * PER
    m = (df.cohort == "early") & df.week.between(16, 27)
    return truth.hidden.effect[m].mean() * PER


def aim(fn, key, target):
    """很多份資料平均起來有沒有對準，區間套中幾次。"""
    seeds = list(SEEDS)[:3] if key == "adjust" else SEEDS
    got = np.array([call(fn, key, s) for s in seeds])
    true = np.array([answer(key, s, target) for s in seeds])
    off, hit = (got[:, 0] - true).mean(), int(((got[:, 1] <= true) & (true <= got[:, 2])).sum())
    if len(set(got[:, 0])) == 1:
        raise Red("不管餵什麼資料都回傳同一個數字")
    slack = 0.15 if key in ("points", "late") else 0.12
    hint = ""
    if key in ("rollout", "late") and got[:, 0].mean() > 3:
        hint = "；單位還是「每千人每週」"
    elif key in ("rollout", "late") and abs(got[:, 0].mean() / true.mean() - PEOPLE.card.mean()) < 0.03:
        hint = "；你算的是每位活躍使用者，還沒除以持卡率"
    elif key == "invite" and abs(off + true.mean() * 0.8) < 0.06:
        hint = "；這是每封信的效果，還沒換成每位因為信而辦卡的人"
    if abs(off) > slack:
        raise Red(f"換 {len(seeds)} 份資料，平均偏掉 {off:+.2f} 單（容忍 {slack}）{hint}")
    if key != "adjust" and hit < 16:
        raise Red(f"換 {len(seeds)} 份資料，95% 區間只套中 {hit} 次")
    return f"換 {len(seeds)} 份資料，平均偏掉 {off:+.2f}" + ("（都是看得到所有混淆的資料）" if key == "adjust" else f"，區間套中 {hit} 次")


def near(a, b, tol):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tol


def averages(est_by, se_by):
    """最常被拿來平均的幾種組合（全部、去掉直接相減、任兩列），直接平均與照精確度加權各是多少。"""
    keys = [k for k in est_by if k != "late"]
    out = {}
    for c in [tuple(keys), tuple(k for k in keys if k != "naive"), *combinations(keys, 2)]:
        if len(c) > 1:
            v, w = np.array([est_by[k] for k in c]), np.array([se_by[k] for k in c]) ** -2.0
            names = "、".join(DESIGNS[k] for k in c)
            out.setdefault(f"{names}的平均", v.mean())
            out.setdefault(f"{names}照精確度加權的平均", (v @ w) / w.sum())
    return out


def looks_average(v, digits, means):
    return next((k for k, m in means.items() if round(m, digits) == round(v, digits)), None)


class Report:
    def __init__(self, quiet=False):
        self.red, self.n, self.quiet, self.part = [], 0, quiet, ""

    def say(self, s):
        if not self.quiet:
            print(s)

    def open(self, title):
        self.part = title
        self.say(f"[{title}]")

    def need(self, ok, name, why=""):
        self.n += 1
        if not ok:
            self.red.append(f"{self.part[0]}・{name}")
        self.say(f"  {'✓' if ok else '✗'} {name}" + (f"：{why}" if why else ""))
        return bool(ok)

    def note(self, s):
        self.say(f"  ・提醒 {s}")


def functions(m, r):
    r.open("一、六個函式")
    got = {}
    for key, name in DESIGNS.items():
        fn, target = getattr(m, key, None), m.TARGET.get(key)
        options = dict(adjust=("持卡人", "所有使用者"), rollout=("全部", "第一批前 12 週")).get(key)
        if options and target not in options:
            r.need(False, name, f"TARGET 要從 {'、'.join(options)} 選一個")
            continue
        try:
            v = call(fn, key)
            if key == "naive":
                if abs(v[0] - 2.817) > 0.02:
                    raise Red("這一格要的就是持卡平均減沒持卡平均")
                more = "這一格本來就不準，留著當對照"
            else:
                more = aim(fn, key, target)
            got[key] = v
            r.need(True, name, f"{v[0]:+.2f}（{v[1]:.2f}～{v[2]:.2f}）。{more}")
        except Red as e:
            r.need(False, name, str(e))
    return got


def table(m, got, r):
    r.open("二、對質表")
    said = [m.TABLE.get(k, {}).get("assume", "") for k in DESIGNS if k != "late"]
    for key, name in DESIGNS.items():
        t, bad = m.TABLE.get(key, {}), []
        who_ok = {m.TARGET.get("adjust")} if key == "adjust" else OK_WHO[key]
        if t.get("who") not in who_ok:
            bad.append(f"估誰寫「{t.get('who')}」" + ("，不在 case.WHO 裡" if t.get("who") not in WHO else "，和做法對不上"))
        lo, hi = OK_ORDERS.get(key) or ((2.0, 3.6) if t.get("who") == "所有使用者" else (4.4, 4.7))
        if not near(t.get("orders"), (lo + hi) / 2, (hi - lo) / 2):
            bad.append(f"這群人有卡時的單數 {t.get('orders')}，資料算出來在 {lo}～{hi} 之間")
        fee = 0 if key == "points" else FEE
        if t.get("fee") != fee:
            bad.append(f"公司向這群人每四週收的是 {fee} 元")
        elif near(t.get("orders"), 0, 99) and not near(t.get("breakeven"), (SHIP * t["orders"] - fee) / MARGIN, 0.02):
            bad.append(f"打平點和你自己填的單數、月費對不上（該是 {(SHIP * t['orders'] - fee) / MARGIN:.2f}）")
        if t.get("fails") not in FAILS or t["fails"] not in OK_FAILS[key]:
            why = {"己": "那是要除以辦卡率差距的原因，除完就沒事了", "庚": "那會限制能用在誰身上，但數字本身沒有錯", "辛": "那影響區間寬度，以區為單位算標準誤就處理了"}
            bad.append(f"「{t.get('fails')}」不會讓這一列的數字算錯" + (f"：{why[t['fails']]}" if t.get("fails") in why else ""))
        if len(t.get("assume", "")) < 10:
            bad.append("「要相信什麼」沒有寫")
        elif said.count(t["assume"]) > 1:
            bad.append("「要相信什麼」和別列一模一樣")
        r.need(not bad, name, "；".join(bad))
    want = {}
    if "adjust" in got:
        X = np.column_stack([PEOPLE.card, np.ones(len(PEOPLE)), PEOPLE[["orders_pre", "tenure", "dist", "office"]]])
        f = est.ols(PEOPLE.orders, X, se="iid")
        want["adjust"] = (est.robustness(f.b[0] / f.se[0], f.df, 1 - EVEN / f.b[0]), 0.004)
    for k in ("invite", "rollout"):
        b = m.TABLE.get(k, {}).get("breakeven")
        if k in got and near(b, 0, 99) and b > 0:
            want[k] = ((got[k][0] - b) * PUSH, 0.01) if k == "invite" else (PEOPLE.card.mean() * got[k][0] / b, 0.004)
    for k in ("adjust", "invite", "rollout"):
        v = m.FLIPS.get(k)
        r.need(k in want and near(v, *want[k]), f"翻案門檻：{DESIGNS[k]}", f"填 {v}" + (f"，照你的數字該是 {want[k][0]:.3f}" if k in want and not near(v, *want[k]) else ""))


def side(v, line):
    return "整段高於" if v[1] > line else "整段低於" if v[2] < line else "跨過"


def choices(m, got, r):
    r.open("三、五個決定（只看有沒有自相矛盾，結論由你負責）")
    means = averages({k: v[0] for k, v in got.items()}, {k: (v[2] - v[1]) / 3.92 for k, v in got.items()})
    for name in CASES:
        c = m.CHOICES.get(name, {})
        try:
            r.need(True, name, judge(m, got, means, name, c))
        except Red as e:
            r.need(False, name, str(e))
    one = m.ONE_NUMBER
    if one is None:
        r.need(len(m.ONE_REPLY) >= 15, "給執行長的一個數字", "不給，理由有寫" if len(m.ONE_REPLY) >= 15 else "不給可以，要寫一句理由")
    else:
        same = next((DESIGNS[k] for k, v in got.items() if near(one, v[0], 0.0051)), None)
        mix = looks_average(one, 2, means) if near(one, 0, 99) else None
        r.need(same and same != "直接相減" and len(m.ONE_REPLY) >= 15, "給執行長的一個數字", f"{one} 是「{same}」那一列，記得講清楚是誰" if same and same != "直接相減"
               else "混著選擇偏誤的那個數字不能單獨交出去" if same else f"{one} 剛好是{mix}。把不同群人的估計平均，答案不屬於任何一群人" if mix else f"{one} 對不上任何一列")


def judge(m, got, means, name, c):
    v, k, why = c.get("verdict"), c.get("design"), c.get("why", "")
    if v not in VERDICTS:
        raise Red(f"verdict 要從 {'、'.join(VERDICTS)} 選")
    if len(why) < 10:
        raise Red("why 沒有寫")
    if v == "先試" and len(c.get("test", "")) < 15:
        raise Red("「先試」要寫 test：試什麼、看什麼、多少算過")
    if not OK_USE[name]:
        if k is not None:
            raise Red(f"「{DESIGNS.get(k, k)}」沒有改過這條規則，回答不了；design 留 None")
        if v == "做":
            raise Red("沒有任何一個設計回答這題，全面做之前要先試")
        return f"{v}；五個設計都沒有回答"
    if k not in got:
        raise Red(f"design「{k}」沒有可用的數字")
    t, e = m.TABLE.get(k, {}), got[k]
    who, line = t.get("who"), t.get("breakeven")
    if who not in OK_USE[name]:
        raise Red(f"這個決定動到的是{'或'.join(sorted(OK_USE[name]))}，你引用的那一列估的是「{who}」")
    if not near(line, 0, 99):
        raise Red("引用的那一列沒有打平點")
    x = c.get("effect")
    if not near(x, e[0], 0.0051):
        mix = looks_average(x, 2, means) if near(x, 0, 99) else None
        raise Red(f"{x} 剛好是{mix}。把不同群人的估計平均，答案不屬於任何一群人" if mix else f"effect 填 {x}，你引用的那一列是 {e[0]:.2f}")
    where = side(e, line)
    fight = [o for o, w in got.items() if o != k and m.TABLE.get(o, {}).get("who") == who and near(m.TABLE[o].get("breakeven"), 0, 99)
             and side(w, m.TABLE[o]["breakeven"]) != where]
    earn = lambda j: m.TABLE[j]["fee"] - SHIP * m.TABLE[j]["orders"] + MARGIN * got[j][0]
    cash, worst = earn(k), min(earn(j) for j in (k, *fight))  # 兩列打架時，代價照比較差的那一列算
    tail = f"{v}；{e[0]:.2f} {where}打平點 {line:.2f}，每人每四週 {cash:+.0f} 元"
    good, once = where == "整段高於" and not fight, None
    if name == "寄信":
        once = COUPON * SENT[1] / (PUSH * cash) if cash > 0 else np.inf
    elif name == "加碼" and who == "收到信才辦的人":
        n = c.get("people")
        if v == "做" and not (near(n, 0, 0.197 * ACTIVE) and n > 0):
            raise Red("1,200 萬是一次付清的錢，要寫 people：預計拉進幾位（全公司收到信才會辦的大約 11.8 萬人，不能超過）")
        once = BUDGET / (n * cash) if v == "做" and cash > 0 else None
    if v == "做" and not good:
        if not near(c.get("price"), worst, max(3, 0.15 * abs(worst))):
            raise Red((f"同一群人，「{DESIGNS[fight[0]]}」站在打平點的另一邊" if fight else f"估計{where}打平點") + f"。堅持要做，就在 price 寫明代價（最差的那一列是每人每四週 {worst:+.0f} 元）")
        return tail + "；代價有寫明" + (f"，和「{DESIGNS[fight[0]]}」不合" if fight else "")
    if v == "不做" and good and once is None:
        raise Red("你自己的數字整段高於打平點，卻寫不做；是哪筆一次付清的錢擋住了？")
    if once is not None and v in ("做", "不做") and not near(c.get("payback"), once, 0.06 * once):
        raise Red(f"有一筆一次付清的錢，要寫 payback：幾個四週才回本（照你的數字是 {once:.1f}），再說你能不能等")
    return tail + (f"；和「{DESIGNS[fight[0]]}」不合" if fight else "") + (f"；{once:.1f} 期回本" if once else "")


NUM = r"[+\-−]?\d[\d,]*(?:\.\d+)?"
OTHER = r"\s*(?:%|％|個百分點|百分點|元|萬|億|倍|期|個月|個四週|年|成|週|封|點|張|區|人|位|塊|公里|小時|分鐘|天|次)"


def memo(folder, m, got, r):
    r.open("四、一頁備忘")
    p = Path(folder) / "memo.md"
    if not r.need(p.exists(), "有 memo.md"):
        return
    text = p.read_text(encoding="utf-8")
    size = len(re.sub(r"\s", "", text))
    r.need(200 <= size <= 1_000, "一頁以內", f"{size} 字（200～1,000）")
    for name in CASES:
        got_v = re.search(rf"^- {name}：\s*(不做|做|先試)", text, re.M)
        want = m.CHOICES.get(name, {}).get("verdict")
        r.need(got_v and got_v[1] == want, f"備忘的「{name}」", (got_v[1] if got_v else "沒有寫成「- " + name + "：做／不做／先試」") + ("" if got_v and got_v[1] == want else f"，answer.py 寫的是{want}"))
    r.need(re.search(rf"{NUM}\s*(?:～|~|到)\s*{NUM}", text), "至少給一個區間")
    known = [x for v in got.values() for x in v] + [x for t in m.TABLE.values() for x in (t.get("orders"), t.get("breakeven")) if near(x, 0, 99)]
    extra = [x for x in m.NUMBERS.values()]
    means = averages({k: v[0] for k, v in got.items()}, {k: (v[2] - v[1]) / 3.92 for k, v in got.items()})
    lost = []
    for hit in re.finditer(NUM, text):
        raw = hit[0].replace(",", "").replace("−", "-").lstrip("+")
        after = text[hit.end():hit.end() + 5]
        ranged = re.match(rf"\s*(?:～|~|到)\s*{NUM}(.{{0,5}})", text[hit.end():hit.end() + 24], re.S)
        tail = ranged[1] if ranged else after
        if re.match(OTHER, tail) or ("." not in raw and not re.match(r"\s*單", tail)):
            continue                                     # 不是「幾單」的數字，不管
        v, d = float(raw), len(raw.split(".")[1]) if "." in raw else 0
        same = lambda x: abs(x - v) <= 0.5 * 10 ** -d + 1e-3
        if any(map(same, known)):
            continue
        mix = looks_average(v, d, means) if d else None
        if any(map(same, extra)):
            if mix:
                r.note(f"{hit[0]} 剛好是{mix}；你有登記來源，請確認備忘沒有拿它做決定")
            continue
        lost.append(f"{hit[0]} 剛好是{mix}，不能拿來做決定。如果是在說明為什麼不用它，登記到 NUMBERS" if mix else f"{hit[0]} 找不到來源；對不上任何一列，也沒登記在 NUMBERS")
    r.need(not lost, "每個「幾單」都找得到來源", "；".join(lost))
    if not re.search(r"如果|假設|前提|只要.*就|除非", text):
        r.note("整頁沒有寫出任何前提，雅雯會問「什麼情況下這不成立」")


def load(folder):
    p = Path(folder) / "answer.py"
    if not p.exists():
        raise FileNotFoundError(f"沒有這個檔案：{p}")
    spec = importlib.util.spec_from_file_location("handed_in", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check(folder, m=None, quiet=False):
    m, r = m or load(folder), Report(quiet)
    got = functions(m, r)
    table(m, got, r)
    choices(m, got, r)
    memo(folder, m, got, r)
    return r


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：python practice-e/check.py 資料夾")
    try:
        mod = load(sys.argv[1])
        rep = check(sys.argv[1], mod)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR {type(e).__name__}: {e}")
        sys.exit(2)
    print(f"{'FAIL' if rep.red else 'PASS'} {Path(sys.argv[1]).name}：{rep.n} 項檢查，{len(rep.red)} 項沒過")
    sys.exit(bool(rep.red))

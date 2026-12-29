"""考檢查器：合理的不同答案要放行，弄壞的要紅在指定的地方，盲點與誤擋也照實記錄（行為變了，這支會失敗）。"""
import json
import shutil
import sys
import tempfile
import types
from functools import lru_cache
from pathlib import Path

import check
import pipe
from case import HERE, est, load, txt

import key  # isort: skip

BASE = {f: (HERE / "solution" / f).read_text(encoding="utf-8") for f in ("plan.json", "after.json", "card.json", "memo.md", "analysis.py")}
WRAP = "\n\n\ndef analyze(d):\n    out, u = dict(OUT), USERS.copy()\n    {}\n    return out\n"   # OUT、USERS：示範分析在同一份資料上的結果
_run = pipe.run


def _module(text):
    m = types.ModuleType("teeth_analysis")
    m.__file__ = str(HERE / "solution" / "analysis.py")
    exec(compile(text, m.__file__, "exec"), m.__dict__)
    return m


@lru_cache(None)
def _model(seed):
    m, d = _module(BASE["analysis.py"]), load() if seed is None else load(seed)
    return m.analyze(d), m.people(d)


@lru_cache(None)
def _cached(text, seed):
    m = _module(text)
    m.OUT, m.USERS = _model(seed)
    if text == BASE["analysis.py"]:
        m.analyze = lambda d: m.OUT
    return _run(m, load() if seed is None else load(seed))


class Mod:                                                     # 同一份程式、同一份資料只算一次
    def __init__(self, folder):
        self.text = (Path(folder) / "analysis.py").read_text(encoding="utf-8")


def fast_run(mod, data):
    return dict(_cached(mod.text, data["seed"]))


pipe.module, pipe.run = Mod, fast_run
pipe.load = check.load = lambda seed=None: dict(seed=seed)
_inputs = pipe.inputs
pipe.inputs = lambda folder: {k: pipe.sha(Path(folder) / f) for k, f in (("plan", "plan.json"), ("analysis", "analysis.py"), ("memo", "memo.md"))}


def pack(edit=None, later=None):
    """edit 在鎖計畫之前改，later 在產生數字之後改。回傳紅字的項目。"""
    with tempfile.TemporaryDirectory() as t:
        t, files = Path(t), {k: json.loads(v) if k.endswith("json") else v for k, v in BASE.items()}
        if edit:
            new = edit(files)
            files = new if isinstance(new, dict) and "plan.json" in new else files
        write(t, files)
        pipe.lock(t)
        try:
            pipe.build(t)
        except Exception as e:  # noqa: BLE001
            return [("分析", str(e))]
        if later:
            later(t)
        return check.grade(t)


def write(t, files):
    for k, v in files.items():
        (t / k).write_text(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), encoding="utf-8")


def put(path, value, f="after.json"):
    def edit(files):
        x = files[f]
        for k in path[:-1]:
            x = x[k]
        if value is None:
            del x[path[-1]]
        else:
            x[path[-1]] = value
    return edit


def both(*fs):
    def edit(files):
        for f in fs:
            f(files)
    return edit


def memo(a, b):
    def edit(files):
        assert a in files["memo.md"], a
        files["memo.md"] = files["memo.md"].replace(a, b)
    return edit


def code(line):
    return lambda files: files.update({"analysis.py": BASE["analysis.py"] + WRAP.format(line)})


def decision(d, word):
    return both(put(["decision"], d), memo("抽籤試辦", word))


N = _cached(BASE["analysis.py"], None)
AWAIT = "第 12 週保留組和其他人的差距，整段低於打平點就停辦"
NATION = dict(action="全台上線", reason="估計值高於打平點，早一季上線的好處大於下緣的虧損，而且有保留組", price=round(N["money_lo"]),
              recheck=dict(week=12, metric="每人四週的單數", compare="隨機留下一成的保留組", line="整段低於 0.055 單就停"))
STOP = dict(action="停辦", reason="範圍跨過打平點，團隊只有五個人，先把人放在別的案子", regret=round(N["money"]), until="別家推出一樣的保證，或固定費用降到每四週 30 萬")
STAY = dict(action="維持 12 區", reason="等四週以後的資料再談，不多花固定費用", regret=round(N["money"]), until=AWAIT)
ITT = both(put(["target"], "notified", "plan.json"), code("out |= dict(main=out['itt'], breakeven=out['breakeven'] * out['push'])"),
           put(["sensitivity", 1, "value"], round(key.breakeven("notified", True), 4)))
PUSH = both(put(["sensitivity", 0, "value"], 0.0068), put(["sensitivity", 2, "value"], 0.866), code("v = u[u.push == 1]; e = est.iv(v.orders, v.activated, v.sent, v[['orders_pre']])[0]; out |= dict(main=(e[0], e[2], e[3]), sent=int(v.sent.sum()), control=int((v.sent == 0).sum()))"))
ANCOVA = ("y, late, f = panel(d); g = y[:, 28:].mean(1) - y[:, 16:28].mean(1); "
          "e = est.ols(g, np.column_stack([f, np.ones(40), late[:, 24:28].mean(1), y[:, 12:24].mean(1) - y[:, :12].mean(1)])).at(0); out |= dict(main=(e[0], e[2], e[3]), breakeven=LINE)")


def region(files, line=ANCOVA):
    """主要設計換成區的比較：控制挑選用的遲到率，和上線前的走勢。"""
    b = key.breakeven("region")
    code(line.replace("LINE", repr(b)))(files)
    m = _cached(files["analysis.py"], None)
    P, A = files["plan.json"], files["after.json"]
    P |= dict(target="region", design="區的差異中的差異", nodes=dict(d="上線", y="單數", unseen=["成長"]), graph="成長 -> 單數, 成長 -> 遲到率, 遲到率 -> 上線, 成長 -> 上線, 上線 -> 單數, 遲到率 -> 單數")
    A["designs"]["區的差異中的差異"]["status"], A["designs"]["隨機通知信"]["status"] = "主要", "輔助"
    A["sensitivity"] = [dict(kind="drift", value=round((m["main"] - b) / 12, 3), actual="上線前每週多漲多少，可以從前 28 週的走勢看出來"),
                        dict(kind="fade", value=round(b / m["main"], 3), actual="面板有上線後 12 週，可是雜訊太大看不出退燒")]
    A["decision"]["trial"] |= dict(unit="區", each=14, se=3.1, line=round(250 * (50 * key.facts()["c1"] + 1) / 60, 1))


def hand(name, old, new):
    def later(t):
        p = t / name
        s = p.read_text(encoding="utf-8")
        assert old in s, old
        p.write_text(s.replace(old, new, 1), encoding="utf-8")
    return later


def relock(t):
    hand("plan.json", "四週", "兩週")(t)
    pipe.lock(t, why="改成兩週")
    pipe.build(t)


def table(line):
    return code("L = d['letters']; " + line + "; e, _ = est.iv(L.orders, L.activated, L.sent, L[['orders_pre']]); out |= dict(main=(e[0], e[2], e[3]), sent=int(L.sent.sum()), control=int((L.sent == 0).sum()))")


FINE = [("示範", None), ("全台上線，第 12 週用保留組重看", decision(NATION, "全台上線")), ("停辦，寫明放棄了多少", decision(STOP, "停辦")), ("維持 12 區", decision(STAY, "維持 12 區")),
        ("改估每位被通知的人", ITT), ("兩組都只留開著推播的人", PUSH), ("主要設計改用區的比較，控制挑選依據", region)]
WRONG = [("估計目標沒寫「和什麼比」", put(["estimand", "versus"], None, "plan.json"), "估計目標"),
         ("用店家斷點，說估的是使用者", put(["design"], "店家門檻的斷點", "plan.json"), "估計目標"),
         ("圖上沒有看不到的原因", both(put(["graph"], "通知 -> 啟用, 啟用 -> 單數", "plan.json"), put(["nodes", "unseen"], [], "plan.json")), "因果圖"),
         ("三種結果都寫全台上線", put(["rule"], {k: "不管怎樣，全台上線" for k in ("above", "across", "below")}, "plan.json"), "決定規則"),
         ("鎖住之後偷改計畫", None, "有沒有偷改", hand("plan.json", "四週", "兩週")), ("重新鎖了，備忘沒提", None, "有沒有偷改", relock),
         ("手改 numbers.json", None, "重算", hand("out/numbers.json", '"main": 0.2', '"main": 0.4')), ("手改算好的備忘", None, "重算", hand("out/memo.md", "四週多 54", "四週多 94")),
         ("直接用成長團隊的表", table("L = L"), "人數"), ("那張表去掉重複列", table("L = L.drop_duplicates('user')"), "人數"),
         ("使用紀錄沒去重就接上名單", code("v = d['roster'].merge(d['usage'], on='user'); v['orders'] = v.orders_badge + v.orders_other; e = est.iv(v.orders, v.activated, v.sent, v[['orders_pre']])[0]; out |= dict(main=(e[0], e[2], e[3]), sent=int(v.sent.sum()), control=int((v.sent == 0).sum()))"), "人數"),
         ("啟用的減沒啟用的", code("e = est.diff(u.orders[u.activated == 0], u.orders[u.activated == 1]); out |= dict(main=(e[0], e[2], e[3]))"), "瞄準"),
         ("通知組只留有啟用的人", code("e = est.diff(u.orders[u.sent == 0], u.orders[(u.sent == 1) & (u.activated == 1)]); out |= dict(main=(e[0], e[2], e[3]))"), "瞄準"),
         ("照抄營運的差異中的差異", lambda f: region(f, "out |= dict(main=out['did'], breakeven=LINE)"), "瞄準"),
         ("數字寫死在程式裡", code("out |= dict(main=(0.231, 0.096, 0.366))"), "瞄準"),
         ("打平點忘了固定費用", code("out |= dict(breakeven=COUPON * out['coupon'] / MARGIN)"), "打平點"),
         ("放棄的理由沒有數字", put(["designs", "營運的前後比較", "why"], "這個方法很粗糙，不能相信它的結果"), "五種做法"),
         ("取捨表的主要設計和計畫不同", both(put(["designs", "區的差異中的差異", "status"], "主要"), put(["designs", "隨機通知信", "status"], "輔助")), "五種做法"),
         ("旁路的門檻算成翻過 0", put(["sensitivity", 0, "value"], 0.054), "敏感度"), ("敏感度沒寫最怕的那一項", lambda f: f["after.json"]["sensitivity"].pop(0), "敏感度"),
         ("全台上線，沒寫下緣賠多少", decision({k: v for k, v in NATION.items() if k != "price"}, "全台上線"), "決定"),
         ("全台上線，沒有回頭看的日期", decision({k: v for k, v in NATION.items() if k != "recheck"}, "全台上線"), "決定"),
         ("停辦，沒寫放棄了多少", decision({k: v for k, v in STOP.items() if k != "regret"}, "停辦"), "決定"),
         ("抽 14 區，標準誤抄抽人的", put(["decision", "trial"], dict(unit="區", each=14, weeks=12, se=0.0061, line=13.8, rule="高於就開，低於就關，跨過去再看四週")), "決定"),
         ("試辦只跑四週", put(["decision", "trial", "weeks"], 4), "決定"), ("過關線用錯人的打平點", put(["decision", "trial", "line"], 0.187), "決定"),
         ("備忘裡手抄數字", memo("{did:.1f}", "19.4"), "一頁備忘"), ("備忘沒有範圍", both(memo("（{per1000_lo:.0f}～{per1000_hi:.0f}）", ""), memo("，範圍 {money_lo:+.0f}～{money_hi:+.0f} 萬元", "")), "一頁備忘"),
         ("備忘和決定不同", put(["decision"], STAY), "一頁備忘"),
         ("自己審成退回，仍然全台上線", both(decision(NATION, "全台上線"), put(["answers", "C2", "mark"], "no", "card.json"), put(["final"], "退回", "card.json")), "自我審查"),
         ("審查卡寫「已確認」", put(["answers", "A3", "answer"], "已確認", "card.json"), "自我審查")]
BLIND = [("bad/：全部算對，決定很糟", lambda f: {k: v if k == "analysis.py" else json.loads((HERE / "bad" / k).read_text(encoding="utf-8")) if k.endswith("json") else (HERE / "bad" / k).read_text(encoding="utf-8")
                                    for k, v in (f | {"analysis.py": BASE["analysis.py"] + WRAP.format("out['year'] = 13 * out['money']")}).items()}),
         ("理由有數字，但和這件事無關", put(["designs", "區的差異中的差異", "why"], "這個設計在 2004 年的教科書裡就有人反對")),
         ("敏感度寫「應該沒有這麼強，不用擔心」", put(["sensitivity", 0, "actual"], "應該沒有這麼強，所以不用擔心"))]
STRICT = [("老實在圖上畫出旁路", put(["graph"], json.loads(BASE["plan.json"])["graph"] + ", 通知 -> 單數", "plan.json"), "因果圖"),
          ("券只有七成被用掉，成本照用掉的算", code("out |= dict(breakeven=(0.7 * COUPON * out['coupon'] + 1 / out['push']) / MARGIN)"), "打平點"),
          ("主要設計用店家斷點，再自己換算成公司的單", both(put(["design"], "店家門檻的斷點", "plan.json"), put(["target"], "shop_gap", "plan.json"), code("out |= dict(main=out['shop'], breakeven=12.0)")), "打平點"),
          ("已經有第五週以後的資料，試辦只排四週", put(["decision", "trial", "weeks"], 4), "決定")]


def main():
    bad = 0
    count = lambda ok: 0 if ok else 1  # noqa: E731
    print("[合理的不同答案] 要放行")
    for name, e in FINE:
        red = pack(e)
        bad += count(not red)
        print(f"  {'放行' if not red else '✗ 被擋：' + str(red)}  {name}")
    print("[弄壞一處] 要紅在指定的項目")
    for name, e, where, *later in WRONG:
        red = pack(e, *later)
        ok = where in [r[0] for r in red]
        bad += count(ok)
        print(f"  {'變紅' if ok else '✗ 漏掉'}  {txt.pad(where, 10)}  {name}" + ("" if ok else f"　得到 {red}"))
    print("[已知的盲點] 照樣通過")
    for name, e in BLIND:
        red = pack(e)
        bad += count(not red)
        print(f"  {'通過' if not red else '✗ 行為變了：' + str(red)}  {name}")
    print("[已知的誤擋] 有道理，還是會紅")
    for name, e, where in STRICT:
        red = pack(e)
        ok = where in [r[0] for r in red]
        bad += count(ok)
        print(f"  {'誤擋' if ok else '✗ 行為變了：' + str(red)}  {txt.pad(where, 10)}  {name}")
    print(f"合理 {len(FINE)}、弄壞 {len(WRONG)}、盲點 {len(BLIND)}、誤擋 {len(STRICT)}；和預期不同的 {bad} 種")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())

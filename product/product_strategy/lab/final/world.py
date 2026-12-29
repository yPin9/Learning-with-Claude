"""Final 的世界：400 萬、66 人週、提前的標單、甲的免費公告。check.py 與 facts.py 共用，數字都從這裡重算。
借用 Ch 25 的抽樣、Ch 34 的現金模型、練習 D 的「選項 → 項目」對照。金額單位是萬元，另外註明的除外。"""
import csv, importlib.util, sys
from datetime import date
from functools import lru_cache
from pathlib import Path
HERE = Path(__file__).resolve().parent; LAB = HERE.parent; sys.path[:0] = [str(LAB), *[str(LAB / d) for d in ("ch25", "ch38")]]
import numpy as np
import plan as ch25
import metrics
from pslib import data

END, LOST, SLOW = date(2027, 3, 26), "沒有連鎖新客", "第四季速度"     # 一季的最後一天；主攻別人時要多算的情況；新增月費停在 2026 第四季
BUDGET, CAP, MOVE_FROM = 400, 66, date(2027, 2, 15)          # M1 的額度；M4 的人週（不含徵才兩位）與最早換手日
WEEK = float(metrics.FIN.rd.iloc[-1]) * 3 / data.CAPACITY / 1e4   # 一人週的研發費用，6.9 萬（Ch 25、34）
CARE = ["RM-07", "RM-11", "RM-15"]                            # 維運：整季平均做，不排先後（Ch 25）
FIRST = {"RM-01b": date(2027, 3, 9)}                          # 要先看到客戶用匯出檔發過一次薪水（Ch 28）
OFF = {d.item() for d in ch25.OFF}; rest = lambda d: d.weekday() > 4 or d in OFF
SEG = {"B1": "單店", "B2": "連鎖", "B3": "連鎖", "B4": "診所", "B5": "連鎖", "B6": "日本", "B7": "多店", "B8": "徵才", "B9": "徵才"}


def module(path):
    """照路徑載入另一個資料夾的同名檔（好幾個練習都有 facts.py、world.py）。"""
    spec = importlib.util.spec_from_file_location("x_" + "_".join(Path(path).parts), LAB / path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


@lru_cache
def items():
    out = {r.Index: (r.title, (float(r.weeks_low), float(r.weeks_mid), float(r.weeks_high))) for r in ch25.items.itertuples()}
    return out | {r["item_id"]: (r["title"], tuple(float(r[f"weeks_{k}"]) for k in ("low", "mid", "high"))) for r in csv.DictReader((HERE / "scenario/items.csv").open(encoding="utf-8"))}


@lru_cache
def commits():
    """七筆承諾；C-07 的期限照 M3 提前。C-07 的薪資串接是加分項，不算必要。"""
    out = {r.commit_id: dict(form=r.form, need=r.item_id.split(";"), due=date.fromisoformat(r.due), what=r.promised, who=r.who_promised) for r in ch25.promises.itertuples()}
    out["C-07"] |= dict(due=date(2027, 3, 19), need=["RM-14"]); return out


def moved(n, day):
    """徵才 n 位從 day 起轉過來，到 3/26 多出幾人週：剩幾個日曆週 × n × 50%。"""
    return n * max(0, (END - day).days + day.weekday() + 3) // 7 * .5


def simulate(order, extra=None, move=None, stretch=1.0, n=4000):
    """照 order 的先後做，回傳每個項目第幾個工作天做完（n 次抽樣）。extra：{X1: (低, 中, 高)}；move：(幾位, 日期)。"""
    info = {k: v[1] for k, v in items().items()} | (extra or {}); w = ch25.draw(order, n=n, weeks={k: info[k] for k in order if k not in ch25.items.index})
    todo = [i for i in order if i not in CARE]; care = sum(info[i][1] for i in order if i in CARE) * stretch
    left = {i: w[i] * stretch for i in todo}; done = {i: np.full(n, np.inf) for i in todo}; go = ch25.workday(move[1]) if move else 10**6
    for d in range(1, 200):
        pool = np.full(n, (CAP - care) / 60 + (move[0] * .1 if d >= go else 0))
        for i in todo:
            if i in FIRST and d < ch25.workday(FIRST[i]): continue
            use = np.minimum(np.minimum(left[i], ch25.LIMIT / 5), pool); left[i] = left[i] - use; pool = pool - use; done[i][(left[i] <= 1e-9) & np.isinf(done[i])] = d
        if all(np.isfinite(x).all() for x in done.values()): break
    return done


def chance(done, ids, day):
    return 0.0 if not ids or any(i not in done for i in ids) else float((np.max([done[i] for i in ids], axis=0) <= ch25.workday(day)).mean())


@lru_cache
def model():
    metrics.single()                                          # Ch 34 的腳本一載入就印表，借 Ch 38 的安靜載入
    import model as m, scenarios as s
    return m, s


@lru_cache
def jia():
    """甲的三種反應，全部是假設：連鎖新客少幾成、其他新客少幾成、現有連鎖的月費走掉幾成。"""
    return {r["case"]: tuple(float(r[k]) for k in ("chain_new", "other_new", "chain_lost")) for r in csv.DictReader((HERE / "scenario/jia.csv").open(encoding="utf-8"))}


@lru_cache
def mrr():
    """2026-12 各區隔的月費（元），加上全部。"""
    s = metrics.CUST.set_index("customer_id").segment; g = metrics.MRR[data.LAST].groupby(s).sum(); return {**g.to_dict(), "全部": float(g.sum())}


@lru_cache
def chain_share():
    """2026 年新客月費裡連鎖占幾成（不含開年半價）。"""
    n = metrics.NEW[metrics.NEW.month >= "2026-01"]; return float(n[n.segment == "連鎖"].mrr_delta.sum() / n.mrr_delta.sum())


def cash(extra, case="照舊", cut=None, levers=()):
    """2027 每個月底的現金（萬元）。extra：多花的現金；cut：(區隔, 幾成, 第幾月起)；levers：{遇缺不補, 廣告減三成} → 第幾月起。
    甲從三月起影響新客，折成全年平均；走掉的連鎖假設都是年繳、六月到期。LOST：二月起一家新連鎖都沒有。SLOW：新增月費停在 2026 第四季的 8.8 萬，不是模型中間值的 10 萬。"""
    m, s = model(); a, b, lost = {"照舊": (0, 0, 0), SLOW: (0, 0, 0), LOST: (1.1, 0, 0)}.get(case) or jia()[case]; k = chain_share(); p = {**m.BASE, "投資的額外現金": extra * 1e4}
    if case == SLOW: p["每月新增月費"] = metrics.lookup("新增月費@2026-12")[1] * 1e4
    # 1.1 × 10/12 ＝ 11/12，也就是少了二到十二月
    p["每月新增月費"] *= 1 - 10 / 12 * (k * a + (1 - k) * b); gone = lost * mrr()["連鎖"]; more = np.zeros(18)
    if cut: more[cut[2] - 1:] -= mrr()[cut[0]] * cut[1]
    for name, month in dict(levers).items(): more += {"遇缺不補": s.hire, "廣告減三成": s.ads}[name](month - 1)
    return m.run(p, 12, [(5, gone, gone * 12)] if gone else (), more) / 1e4

"""練習 D：通知服務的總成本，沿用 Ch 27 的六格。前四個有供應商的選項取自 data/vendors.csv（測試會比對）；「先不動」與「剩下的客服單」是練習的設定。
簡化：量不成長、不折現；email、LINE、簡訊的通道費每個選項都要付，所以不列；拆開匯入與通知的 8 人日（ADR-0018）每個選項都要做，也不列。"""
import csv
import math
import random
import sys

sys.path[:0] = [".", "practice-d"]
from sdlab import case, costs
from sdlab.stats import table

PARTS = ("建置", "固定月費", "照量計費", "維運人力", "離開", "剩下的客服單")
SENDS = ("無", "簡訊", "全部")                            # 哪些通知會經過它、被它按則數收費
BASE = {"客服單": 120, "大象": 0, "人日": 1, "建置": 1, "維運": 1, "甲價": 1, "月數": 36}   # 客服單：每月「我沒收到通知」幾張（假設）；大象：0 或 1；其餘是倍數
NUM = ("setup_days", "monthly_fixed", "ntd_per_1000", "ops_days_per_month", "exit_days", "tickets_left")
E = case.ELEPHANT


def load(path="practice-d/options.csv"):
    with open(path, encoding="utf-8", newline="") as f: rows = [{**r, **{k: float(r[k]) for k in NUM}} for r in csv.DictReader(f)]
    for v in costs.read("vendors.csv"):                  # 供應商的數字只有一個出處
        o = next(r for r in rows if r["option"] == v["option"])
        if any(o[k] != float(v[k]) for k in NUM[:5]) or o["data_region"] != v["data_region"]: raise ValueError(f"{v['option']} 和 vendors.csv 不一致")
    return rows


def world(**kw):
    if set(kw) - set(BASE): raise KeyError(f"不認得的設定：{set(kw) - set(BASE)}")
    return {**BASE, **kw}


def monthly_notices(sends, elephant):
    ours, theirs = (n * case.NOTICES_PER_PARCEL for n in (case.PARCELS_PER_MONTH, E["parcels_per_month"] * elephant))
    return {"無": 0, "簡訊": ours * case.NOTICE_MIX["sms"] + theirs * E["sms_share"], "全部": ours + theirs}[sends]


def parts(o, w=BASE):
    """六格，單位是元。"""
    m, day = w["月數"], case.PERSON_DAY * w["人日"]; up = w["甲價"] if o["short"] == "甲" else 1
    tickets = w["客服單"] * (1 + w["大象"] * E["parcels_per_month"] / case.PARCELS_PER_MONTH)
    return dict(zip(PARTS, (o["setup_days"] * w["建置"] * day, o["monthly_fixed"] * up * m, monthly_notices(o["sends"], w["大象"]) * o["ntd_per_1000"] * up / 1000 * m,
                            o["ops_days_per_month"] * w["維運"] * m * day, o["exit_days"] * day, tickets * o["tickets_left"] * case.TICKET_COST * m)))


def total(o, w=BASE): return sum(parts(o, w).values()) / 1e4        # 萬元


def ranking(opts, w=BASE): return sorted((total(o, w), o["short"]) for o in opts)


def shake(opts, n=4000, seed=case.SEED):
    """每個選項的建置、維運，以及客服單、甲價各自乘 0.5～2 倍，大象有一半機會加入。回傳 {選項: (最便宜的比例, 平均多付 萬)}。"""
    rng = random.Random(seed); win = dict.fromkeys((o["short"] for o in opts), 0); regret = dict.fromkeys(win, 0.0)
    x = lambda: math.exp(rng.uniform(math.log(.5), math.log(2)))
    for _ in range(n):
        w = world(客服單=BASE["客服單"] * x(), 大象=rng.randint(0, 1), 甲價=x())
        t = {o["short"]: total(o, {**w, "建置": x(), "維運": x()}) for o in opts}; b = min(t.values())
        for k, v in t.items(): win[k] += v == b; regret[k] += v - b
    return {k: (win[k] / n, regret[k] / n) for k in win}


def turning(opts, me, key, values):
    """從小到大找第一個讓 me 不再最便宜的值；沒有就回傳 None。"""
    for v in values:
        t, who = ranking(opts, world(**{key: v}))[0]
        if who != me: return v, who
    return None


def show(opts, w=BASE):
    table([(o["short"], *(f"{p / 1e4:.0f}" for p in parts(o, w).values()), f"{total(o, w):.0f}") for o in opts], ["選項", *PARTS, "合計"], right=range(1, 8))


def main():
    w = world(**{k: float(v) for k, v in (a.split("=") for a in sys.argv[1:])}); opts = load()
    print("[三年總成本，萬元]" + ("" if w == BASE else " " + "、".join(f"{k}={w[k]:g}" for k in w if w[k] != BASE[k]))); show(opts, w)


if __name__ == "__main__": main()

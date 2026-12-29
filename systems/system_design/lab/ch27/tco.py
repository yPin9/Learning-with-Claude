"""三年總成本，含離開與「沒解決完的部分」。題目是虛構的「地址正規化」，人日與單價全是示範用的假設。
簡化：量不成長、沒有折現、人日單價固定、沒算晚做的損失與店家重寄的運費。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

YEARS, TICKETS = 3, 150                      # 現在每月約 150 張客服單因為地址看不懂（假設）
NUM = ("setup_days", "monthly_fixed", "ntd_per_1000", "called", "ops_days_per_year", "exit_days", "tickets_left")
PARTS = ("建置", "固定月費", "照量計費", "維運人力", "離開", "剩下的客服單")


def load(path="ch27/options.csv"):
    with open(path, encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    if not rows: raise ValueError("沒有任何選項")
    if not any(r["kind"] == "不做" for r in rows): raise ValueError("選項裡沒有「不做」")
    return [{**r, **{k: float(r[k]) for k in NUM}} for r in rows]


def parts(o, volume=1.0, day=case.PERSON_DAY, years=YEARS, tickets=TICKETS, leave=True):
    """volume 是量的倍數：照量計費與客服單跟著長，人日不會。"""
    m = years * 12
    return dict(zip(PARTS, (o["setup_days"] * day, o["monthly_fixed"] * m, case.PARCELS_PER_MONTH * volume * o["called"] * o["ntd_per_1000"] / 1000 * m,
                            o["ops_days_per_year"] * years * day, o["exit_days"] * day if leave else 0, tickets * volume * o["tickets_left"] * case.TICKET_COST * m)))


def total(o, **kw): return sum(parts(o, **kw).values())
def best(opts, **kw): return min(opts, key=lambda o: total(o, **kw))
def wan(x): return f"{x / 1e4:.0f}"


def crossings(opts):
    """量從 0.1 倍到 20 倍，最便宜的選項在哪裡換人。"""
    out, last = [], None
    for i in range(1, 2001):
        v = i / 100
        if (b := best(opts, volume=v)["option"]) != last: out.append((v, b)); last = b
    return out


def main():
    opts = load(); print(f"[三年總成本，萬元] 人日 {case.PERSON_DAY:,}；每月 {case.PARCELS_PER_MONTH / 1e4:.0f} 萬件")
    table([(o["option"], o["kind"], *(wan(p) for p in parts(o).values()), wan(total(o))) for o in opts], ["選項", "種類", *PARTS, "合計"], right=range(2, 9))
    api, own = opts[2], opts[4]
    print(f"[只比報價和薪水] 會議上的版本：API 三年 {wan(parts(api)['照量計費'])} 萬，自己寫 {wan(parts(own)['建置'])} 萬、之後「免費」")
    print("[量變大，最便宜的換誰] " + "；".join(f"{v:g} 倍起 {n}" for v, n in crossings(opts)))
    whole = {**api, "called": 1.0}; print(f"[同一個 API，每一件都送] 三年 {wan(total(whole))} 萬；只送看不懂的 3% 是 {wan(total(api))} 萬")
    kept = case.parcels_kept() * api["called"]; redo = kept * api["ntd_per_1000"] / 1000
    print("[離開要多少，看今天怎麼接]")
    table([("存原文＋我們的欄位，供應商只在轉接層", f"{api['exit_days']:.0f}", "0", wan(api["exit_days"] * case.PERSON_DAY)),
           ("只存供應商的地址代碼，三十個檔案直接呼叫", "45", f"{redo:,.0f}", wan(45 * case.PERSON_DAY + redo))], ["接法", "人日", "舊資料重跑 NT$", "合計 萬"], right=(1, 2, 3))


if __name__ == "__main__": main()

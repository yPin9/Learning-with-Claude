"""Final 用的數字都從這裡來。用法：uv run python final/facts.py
全部沿用前面章節的模型；這裡新增的只有信件一的離島與跨境、請假少掉的人日、和 backlog.csv 裡標明的假設。
沒有算：人力以外的一次性支出、客服、違約打折、匯率。"""
import csv
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "practice-b", "practice-e"]
import flow
import sizes
from ch28.cuts import cuts
from ch29.elephant import CLOUD, N, PRICE
from ch29.steps import SLOT
from sdlab import case
from sdlab.stats import table

CROSS = dict(share=.05, events=20, notices=5)            # 信件一：5% 的件數；20 筆狀態；5 則通知是假設
CAPACITY = {"Q1": 120, "Q2": 109, "Q3": 120}              # 第二季：120 由 7 位後端平分，一人請假兩個月約少 11
UP = 16 * SLOT                                           # 主庫從 16 換到 32 個位置，每月多付
SMS = case.NOTICE_PRICE["sms"]
DESIGN = json.loads(Path("practice-b/reference/design.json").read_text(encoding="utf-8"))
FACTS = {"index_weight": 2.12, "covered": True, "raw_in_row": False}                       # 練習 B 參考解答的索引
WAYS = {"16 個位置": (16, 0), "16 個位置＋查詢頁快取": (16, 300), "32 個位置": (32, 0)}      # (位置, 快取秒數)


def backlog():
    with open("final/backlog.csv", encoding="utf-8") as f: return {r["id"]: {**r, "days": float(r["days"]), "after": r["after"].split(), "ships": r["ships"] == "1"} for r in csv.DictReader(f)}


def used(way, factor, scene="檔期，加上大象"):
    """主庫最忙一小時的占用。factor＝加了索引之後，查詢時間剩幾成。"""
    have, ttl = WAYS[way]; hit = flow.stale(ttl, True)[0]; return flow.slots(flow.rates(scene, DESIGN, FACTS, hit, factor)) / have


def money(簡訊=.2, 則數=3, 跨境=0, 簡訊誰付="我們", 升級=0):
    """(每件成本, 每月剩多少元, 打平的簡訊占比)。升級：0 只算變動成本，1 加上主庫換大，2 主庫與副本都換大。"""
    per = 則數 + 跨境 * (CROSS["notices"] - case.NOTICES_PER_PARCEL); cloud = CLOUD * (1 + 跨境 * (CROSS["events"] / case.EVENTS_PER_PARCEL - 1)) + 升級 * UP / N
    ours = 簡訊誰付 == "我們"; cost = per * (case.notice_cost(簡訊) - (0 if ours else 簡訊 * SMS)) + cloud
    base = case.notice_cost(0); even = ((PRICE - cloud) / per - base) / (SMS - base)
    return cost, (PRICE - cost) * N, even if ours else None


CASES = [("附件第 2 版", {}), ("第 3 版，含跨境", dict(跨境=.05)), ("簡訊費另計，不含跨境", dict(簡訊誰付="大象")), ("簡訊費另計，含跨境", dict(簡訊誰付="大象", 跨境=.05)),
         ("簡訊上限 12%，不含跨境", dict(簡訊=.12)), ("每件 4 則，沒有上限", dict(則數=4))]


def main():
    B = backlog(); must = [t for t in B if t not in ("T20", "T21", "T22", "T23", "T24", "T29", "T31", "T14", "T15", "T16", "T17", "T18")]
    old = [t for t in must if t not in ("T25", "T26", "T27", "T28")]; s = lambda x: sum(B[t]["days"] for t in x)
    print("[四月一日前想做的，人日]"); table([("前面各章排進去的", f"{s(old):g}"), ("＋離島、交接、每月報告", f"{s(must) - 14:g}"), ("＋跨境", f"{s(must):g}"), ("這一季總共有", f"{CAPACITY['Q1']}")], ["", "人日"], right=(1,))
    print("[六月檔期最多晚幾分鐘]"); table([(n, a or "同步", b or "－", *(f"{x:.0f}" for x in sizes.lag(n, a, b))) for n in ("六月自己", "六月加大象") for a, b in ((None, None), (1, 1), (3, 3))], ["情境", "匯入", "發送", "狀態最多晚 分", "收到通知最多晚 分"], right=(1, 2, 3, 4))
    print("[主庫最忙一小時的占用，六月加上大象] 索引實測剩幾成，還沒有人給你數字"); table([(w, *(f"{used(w, f):.0%}" for f in (.4, .5))) for w in WAYS], ["做法", "剩四成", "剩五成"], right=(1, 2))
    print(f"  只有自己的客戶，16 個位置：{used('16 個位置', .4, '檔期，現在的客戶'):.0%}／{used('16 個位置', .5, '檔期，現在的客戶'):.0%}")
    rows = [(n, f"{money(**k)[0]:.3f}", *(f"{money(**k, 升級=u)[1] / 1e4:+.0f}" for u in (0, 1, 2)), "－" if money(**k)[2] is None else f"{money(**k)[2]:.1%}") for n, k in CASES]
    print("[大象每月剩多少，萬元] 每件收 0.6 元；沒有算人力與客服"); table(rows, ["條件", "每件成本", "只算變動", "＋主庫換大", "＋副本也換大", "打平的簡訊占比"], right=range(1, 6))
    save = {n: m for n, m, _ in cuts()}; raw, two = save["原始訊息搬到物件儲存"], save["測試環境只在上班時間開"] + save["除錯日誌換成存取紀錄"]
    print(f"[延後一個月] 舊的那一份晚一個月刪，多付 {raw:,.0f} 元；帳單的兩刀晚一個月做，少省 {two:,.0f} 元")
    per_s = N * CROSS["share"] * (CROSS["events"] - 8) / case.DAYS * case.ELEPHANT["peak_day"] * case.PEAK_HOUR_SHARE / 3600
    print(f"[跨境] 每月多 {N * CROSS['share'] * (CROSS['events'] - 8) / 1e4:.0f} 萬筆事件，檔期最忙時每秒多 {per_s:.1f} 筆，主庫多 {per_s * flow.write_ms(FACTS) / 1000:.2f} 個位置")


if __name__ == "__main__": main()

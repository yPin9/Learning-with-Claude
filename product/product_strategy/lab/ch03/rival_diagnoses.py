"""三個互相競爭的診斷，各推出兩個可以檢查的預測，逐一對資料。
用法：python ch03/rival_diagnoses.py [--cut 0.5]    --cut 是 A1 的門檻，用來看改門檻會發生什麼"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pct

p = argparse.ArgumentParser(); p.add_argument("--cut", type=float, default=0.5); cut = p.parse_args().cut
c = data.customers(); u = data.load("usage_monthly").sort_values("month").groupby("customer_id").head(1).set_index("customer_id")
c["first"] = c.customer_id.map(u.weeks_published)
one = c[(c.segment == "單店") & (c.promo == 0)]; S = cohorts.survival(one, 12)
km12 = lambda g: cohorts.survival(g, 12)[12]
snap = unit.snapshot(); total = sum(v["mrr"] for v in snap.values()); rev = {k: v["mrr"] / total for k, v in snap.items()}
cac = unit.allocate_cac("2026-01", data.LAST); n = c[c.start_month >= "2026-01"].segment.value_counts()
paid = {k: cac[k] * n[k] for k in cac}; paid = {k: v / sum(paid.values()) for k, v in paid.items()}
nrr = {k: cohorts.revenue_retention(c[c.segment == k].customer_id)["nrr"] for k in ("單店", "連鎖")}

early = (1 - S[3]) / (1 - S[12]); good, bad = one[one["first"] >= 3], one[one["first"] <= 1]; spend = data.load("acquisition_spend")
aimed = [x for x in ("segment", "industry", "target") if x in spend.columns] or [x for x in spend["item"].unique() if "診所" in x]
# 每一列：編號、預測、量到什麼、成立嗎（None＝沒有資料可以判斷）
CHECKS = {
    "A 單店上手太差": [
        ("A1", f"一年內離開的單店，至少 {pct(cut, 0)} 在頭三個月就走", f"{pct(early)}（每個月走一樣多的話是 25%）", early >= cut),
        ("A2", "第一個月用起來的單店，留得明顯比較久（差 20 個百分點以上）", f"發布 3–4 週 {pct(km12(good), 0)}（{len(good)} 家）、0–1 週 {pct(km12(bad), 0)}（{len(bad)} 家）", km12(good) - km12(bad) >= .2)],
    "B 我們是連鎖產品，卻照單店在花錢": [
        ("B1", "連鎖占獲客支出的比例，不到它占收入比例的一半", f"占支出 {pct(paid['連鎖'])}、占收入 {pct(rev['連鎖'])}", paid["連鎖"] < rev["連鎖"] / 2),
        ("B2", "一年前的客戶，連鎖的月費長大、單店縮小", f"連鎖 {pct(nrr['連鎖'], 0)}、單店 {pct(nrr['單店'], 0)}", nrr["連鎖"] > 1 > nrr["單店"])],
    "C 沒有替診所做過任何事": [
        ("C1", "診所占獲客支出的比例，不到它占收入比例的一半", f"占支出 {pct(paid['診所'])}、占收入 {pct(rev['診所'])}", paid["診所"] < rev["診所"] / 2),
        ("C2", "主動去找診所的那幾個月，來的診所比較多", f"獲客支出的欄位是 {'、'.join(spend.columns)}，分不出哪一筆是為了診所", bool(aimed) or None)],
}
for name, rows in CHECKS.items():
    print(f"[{name}]")
    for k, claim, got, ok in rows:
        print(f"  {k} {claim}\n     量到：{got}\n     → {'看不出來' if ok is None else '成立' if ok else '不成立'}")

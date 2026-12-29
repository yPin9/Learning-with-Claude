"""產生全課共用的合成資料（固定種子，重跑結果相同）。用法：uv run python data/gen_data.py [輸出目錄]
全部是合成資料：參數由作者設定，不能當成真實使用者的證據。訪談稿在 data/interviews/，是手寫的，不由本檔產生。"""
import csv
import sys
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
rng = np.random.default_rng(20261228)


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"{name:26} {len(rows):>6} 列")


# 1. 易用性測試：現行版 v1、改版 v2，各 8 位不同的參與者 × 4 個任務
TASKS = {  # 任務: (v1 成功率, v1 秒數中位, v2 成功率, v2 秒數中位)
    "T1 找出能坐 10 人又有視訊的會議室": (0.62, 95, 0.95, 30),
    "T2 訂下週一上午一小時的會議室": (0.45, 210, 0.92, 70),
    "T3 想訂的時段被佔了，改訂別的": (0.35, 240, 0.85, 80),
    "T4 取消自己的一筆預約": (0.80, 60, 0.95, 25),
}
rows = []
for v, off in (("v1", 0), ("v2", 2)):
    for i in range(1, 9):
        pid = f"{'P' if v == 'v1' else 'Q'}{i:02d}"
        for t, p in TASKS.items():
            ok = rng.random() < p[off]
            sec = float(np.exp(rng.normal(np.log(p[off + 1]), 0.35))) * (1 if ok else 1.5)
            errs = int(rng.poisson(0.4 if ok else 2.2) + (v == "v1" and not ok))
            seq = int(np.clip(round(rng.normal(5.8 if ok else 2.8, 0.9)), 1, 7))
            rows.append([v, pid, t[:2], int(ok), round(sec), errs, seq])
write("usability_sessions.csv", ["version", "participant", "task", "success", "seconds", "errors", "seq_1to7"], rows)

# 2. SUS：每版 20 份問卷，10 題各 1–5 分（奇數題正向、偶數題反向）
rows = []
for v, base in (("v1", 0.50), ("v2", 0.76)):
    for i in range(1, 21):
        lv = np.clip(rng.normal(base, 0.13), 0.05, 0.98)
        c = np.clip(np.round(rng.normal(lv * 4, 0.7, 10)), 0, 4).astype(int)
        rows.append([v, f"{v}-S{i:02d}", *[int(x + 1 if k % 2 == 0 else 5 - x) for k, x in enumerate(c)]])
write("sus.csv", ["version", "respondent", *[f"q{k}" for k in range(1, 11)]], rows)

# 3. 訂房漏斗事件：2026-11-02 起四週；一次嘗試（attempt）最多走到 book_success
rows = []
aid = 0
for day in range(28):
    if day % 7 >= 5:
        continue
    date = str(np.datetime64("2026-11-02") + day)
    for _ in range(int(rng.poisson(120))):
        aid += 1
        user = f"U{int(rng.integers(1, 801)):04d}"
        device = "mobile" if rng.random() < 0.28 else "desktop"
        tenure = "new" if rng.random() < 0.22 else "returning"
        k = (0.85 if device == "mobile" else 1.0) * (0.85 if tenure == "new" else 1.0)
        t = 0
        def ev(name, detail=""):
            rows.append([date, f"A{aid:05d}", user, device, tenure, name, detail, t])
        ev("form_open")
        if rng.random() > 0.90 * k:
            continue
        t += int(rng.gamma(4, 18)); ev("form_submit")
        done = rng.random() < 0.55 * k
        tries = 0
        while not done and tries < 3:
            ev("form_error", str(rng.choice(["E-4012", "E-4090"], p=[0.72, 0.28])))
            tries += 1
            if rng.random() > 0.62:
                break
            t += int(rng.gamma(4, 15)); ev("form_submit")
            done = rng.random() < 0.60 * k
        if done:
            ev("book_success")
write("events.csv", ["date", "attempt", "user", "device", "tenure", "event", "detail", "t_seconds"], rows)

# 4. A/B 測試：訂房表單 11 欄（control）對 5 欄（variant），以使用者為單位，14 天
rows = []
for i in range(1, 4001):
    g = "variant" if rng.random() < 0.5 else "control"
    n = 1 + int(rng.poisson(1.6))
    p = np.clip(rng.normal(0.62 if g == "control" else 0.67, 0.16), 0.02, 0.99)
    s = int(rng.binomial(n, p))
    rows.append([f"X{i:04d}", g, n, s, int(rng.binomial(s, 0.060 if g == "control" else 0.085))])
write("ab_booking_form.csv", ["user", "group", "attempts", "successes", "cancelled_24h"], rows)

# 5. 客服單：2026-09～11，標上造成它的 UX 編號（NA＝與 UX 無關）
MIX = {"UX-03": 21, "UX-05": 34, "UX-04": 13, "UX-10": 18, "UX-07": 15, "UX-01": 24, "UX-09": 11, "UX-02": 9, "UX-12": 3, "UX-15": 7, "NA": 85}
TEXT = {"UX-03": "出現 E-4012，不知道哪裡錯", "UX-05": "日期怎麼填都說驗證失敗", "UX-04": "送出失敗後資料全不見", "UX-10": "時段被佔但沒說哪個時段可以訂",
        "UX-07": "不小心按到叉叉，預約不見了", "UX-01": "找不到在哪裡訂會議室", "UX-09": "訂完才發現房間坐不下", "UX-02": "按了送出沒反應，多按幾次",
        "UX-12": "沒辦法用鍵盤選會議室", "UX-15": "帳單多了優先客服的費用", "NA": "帳號、發票或其他問題"}
tags = [k for k, n in MIX.items() for _ in range(n)]
rng.shuffle(tags)
days = np.sort(rng.integers(0, 91, len(tags)))
rows = [[f"TK-{i + 1:03d}", str(np.datetime64("2026-09-01") + int(d)), f"T{int(rng.integers(1, 401)):03d}", t, TEXT[t], int(np.clip(rng.gamma(3, 5), 3, 60))]
        for i, (t, d) in enumerate(zip(tags, days))]
write("support_tickets.csv", ["ticket", "date", "tenant", "ux_id", "summary", "handle_minutes"], rows)

# 6. backlog：功能、UX 債、技術債混在一起，給 Part 4 排序用（人日與價值是作者設定的估計值）
write("backlog.csv", ["id", "type", "title", "ux_ids", "effort_days", "note"], [
    ["BL-01", "feature", "一句話訂會議室（NLB）", "", 25, "業務已對兩家客戶口頭提過"],
    ["BL-02", "ux_debt", "訂房表單縮成 5 欄並保留輸入", "UX-04 UX-17", 6, ""],
    ["BL-03", "ux_debt", "日期選擇器與可讀的錯誤訊息", "UX-03 UX-05", 5, ""],
    ["BL-04", "ux_debt", "導覽改用使用者的詞", "UX-01 UX-16", 4, "要改說明文件與教育訓練教材"],
    ["BL-05", "ux_debt", "取消預約可以復原", "UX-07", 3, ""],
    ["BL-06", "ux_debt", "時段被佔時提供替代時段", "UX-10", 8, "需要後端新的查詢"],
    ["BL-07", "ux_debt", "表單直接顯示容量與設備", "UX-09", 3, ""],
    ["BL-08", "compliance", "訂房流程可以只用鍵盤完成", "UX-06 UX-11 UX-12", 7, "一家公部門客戶的標案條件"],
    ["BL-09", "feature", "Google 行事曆雙向同步", "", 30, "流失訪談裡提到兩次"],
    ["BL-10", "tech_debt", "前端換成元件庫", "UX-08", 20, "多張 UX 債會因此變便宜"],
    ["BL-11", "ux_debt", "空間檢索頁的效能與版面位移", "UX-13 UX-14", 5, ""],
    ["BL-12", "ethics", "移除預先勾選的加購", "UX-15", 1, "業務反對：加購收入約每月 3 萬元"],
    ["BL-13", "ux_debt", "送出中的狀態與空狀態", "UX-02 UX-18", 2, ""],
    ["BL-14", "feature", "管理員用量報表", "", 12, "三家大客戶要求"],
])

# data：晴班案例的合成資料

全部由 `gen_data.py` 產生（固定種子，重跑一模一樣），`voices.md` 是手寫的。公司、客戶、數字都是虛構的。資料到 2026-12 月底，案例裡的今天是 2027-01-04。

| 檔案 | 一列是什麼 | 要小心 |
|---|---|---|
| `customers.csv` | 一家客戶 | `stores`、`plan`、`billing` 是簽約當時的值；`churn_month` 空白＝還在 |
| `mrr_events.csv` | 一次月費變動 | `cause` 說明擴張來自加店、加購或優惠到期 |
| `usage_monthly.csv` | 一家客戶的一個月 | `weeks_published` 是當月有發布班表的週數，0–4 |
| `acquisition_spend.csv` | 一個月、一個通路、一個項目 | 薪資與獎金都在裡面，不是只有廣告 |
| `deals.csv` | 一筆連鎖商機 | `reason_by_sales` 是業務自己選的；`reason_by_customer` 只有電訪過的才有 |
| `price_survey.csv` | 一份四問價格問卷 | 單位是每店每月；有順序矛盾的答卷 |
| `conjoint.csv` | 一位受訪者的一題 | 每人 8 題，`choice` 0 是「都不要」 |
| `pmf_survey.csv` | 一份問卷 | 只寄給最近 14 天登入過的客戶 |
| `ai_usage.csv` | 一家客戶一個月的 AI 助理用量 | 功能從 2026-07 起免費開放 |
| `launch_attendance.csv` | 一個開始週 × 之後第幾週 | 出勤加購 2025-04 上線後 26 週；前兩週是事先邀請的試用名單 |
| `japan_pilot.csv` | 一家試行客戶 | 看 `hq_country` |
| `bets.csv` | 一個投資選項 | 單位萬元；機率與金額是團隊估的範圍 |
| `roadmap.csv`、`commitments.csv` | 一個項目、一筆承諾 | 單位人週 |
| `market_firms.csv` | 行業 × 規模 | 仿官方統計的格式，數字是虛構的，不能拿來估真實市場 |
| `finance_monthly.csv` | 一個月 | `mrr` 是月底值，本課拿它當當月收入；`net_cash_flow` 是現金，兩者不同 |
| `attendance_mrr.csv`、`direct_costs.csv` | 產品損益用的拆分 | `mrr` 已包含出勤；直接成本不含研發人力 |

"""六個人各拿一個真的數字進會議室。加 --ask 再多問一句。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data
from pslib.fmt import pct

ask = "--ask" in sys.argv
c = data.customers(); f = data.load("finance_monthly").set_index("month"); L = f.loc[data.LAST]
y = lambda a: c[c.start_month.str[:4] == a]
chain = cohorts.revenue_retention(c[c.segment == "連鎖"].customer_id)
h = f["2026-07":]; burn = -h.net_cash_flow.mean()
cost = L[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum(); real = cost - L.mrr - L.jobs_revenue
ai = data.load("ai_usage"); r = ai.groupby("month").requests.sum(); last = ai[ai.month == data.LAST].sort_values("requests", ascending=False)
j = data.load("japan_pilot"); jp = j[j.hq_country == "日本"]
p = data.load("pmf_survey"); d = p[p.segment == "診所"]; sick = (d.if_gone == "非常失望").mean()
rows = [
    ("行銷", f"2026 年新客戶 {len(y('2026'))} 家，前一年 {len(y('2025'))} 家，多了 {pct(len(y('2026')) / len(y('2025')) - 1, 0)}", "加碼廣告，攻單店",
     f"多出來的 {len(y('2026')) - len(y('2025'))} 家裡，{int(y('2026').promo.sum())} 家是開年半價，其中 {int((y('2026').promo.astype(bool) & y('2026').churned).sum())} 家已經離開"),
    ("業務", f"連鎖客戶一年後的月費是原來的 {pct(chain['nrr'], 0)}", "再請業務，攻連鎖",
     f"期初只有 {chain['base']} 家連鎖客戶，一家的去留就會改變這個數字"),
    ("客戶成功", f"診所有 {pct(sick, 0)} 說不能用了會非常失望", "做診所專用版",
     f"只有 {len(d)} 份問卷，而且只寄給最近登入過的人"),
    ("產品", f"AI 助理的使用次數半年成長 {r[data.LAST] / r['2026-07']:.0f} 倍", "全力投入 AI",
     f"目前免費；使用次數前 {max(1, len(last) // 20)} 家占了 {pct(last.requests[:max(1, len(last) // 20)].sum() / last.requests.sum(), 0)}"),
    ("執行長", f"日本試行 {len(j)} 家，半年後 {int(j.active_after_6m.sum())} 家還在用", "進日本",
     f"總部在日本的只有 {len(jp)} 家，還在用的 {int(jp.active_after_6m.sum())} 家"),
    ("財務", f"最近半年平均每月淨流出 {burn / 1e4:.0f} 萬，現金能撐 {L.cash_end / burn:.0f} 個月", "不急，多試幾條路",
     f"11 月把明年的年費先收了進來；照 12 月的收入與費用算，每月短少 {real / 1e4:.0f} 萬，能撐 {L.cash_end / real:.0f} 個月"),
]
for who, fact, road, more in rows:
    print(f"{who}：{fact}\n  → {more if ask else road}")

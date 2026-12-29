"""排班工具乙降價，誰真的會受影響？先數一數過去有多少人是在兩家之間選。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch06"))
from ci import ci
from pslib import data
from pslib.fmt import pct, table

RIVAL = "排班工具乙"
c = data.customers(); gone = c[(c.churn_month >= "2026-01")]; d = data.load("deals"); done = d[d.result != "進行中"]; q = data.load("pmf_survey"); new = c[c.start_month >= "2026-01"]
if gone.empty or done.empty: sys.exit("沒有資料可以數")
rows = []
for s in data.SEGMENTS:
    g, a, k = gone[gone.segment == s], (c.segment == s) & ~c.churned, q[q.segment == s]; sw = int((g.churn_reason == "換別家").sum()); alt = int((k.would_use_instead == "別的系統").sum()); lo, hi = ci(alt, len(k))
    rows.append([s, int(a.sum()), len(g), sw, f"{alt}/{len(k)}（{lo:.0%}–{hi:.0%}）"])
print("[現有客戶] 2026 年離開的原因是客服填的；最後一欄是「不能用晴班的話會改用別的系統」"); table(rows, ["", "現有", "2026 離開", "其中換別家", "會改用別的系統"])
n = len(done); b = int((done.competitor == RIVAL).sum()); print(f"[連鎖商機] 結案 {n} 筆：輸給乙 {b}（{pct(b / n, 0)}）、輸給人資套裝甲 {int((done.competitor == '人資套裝甲').sum())}、沒有決定 {int((done.result == '沒有決定').sum())}、贏 {int((done.result == '贏').sum())}")
x = done[done.competitor == RIVAL]; print(f"  輸給乙的 {b} 筆，業務填價格太高 {int((x.reason_by_sales == '價格太高').sum())}；打過電話 {int(x.interviewed.sum())} 通，客戶說價格的 {int((x.reason_by_customer == '價格').sum())} 通")
op = d[d.result == "進行中"]; print(f"[還沒結案] 進行中 {len(op)} 筆，知道對手是誰的 {int((op.competitor != '').sum())} 筆")
p = c[(c.channel == "夥伴") & ~c.churned]; m = data.mrr_matrix()[data.LAST]; print(f"[另一個對手在通路裡] 2026 新客從夥伴來的 {int((new.channel == '夥伴').sum())}/{len(new)}；現有客戶裡夥伴帶來的 {len(p)} 家，占月費 {pct(m[p.customer_id].sum() / m.sum(), 0)}（資料沒有記是哪一個夥伴）")

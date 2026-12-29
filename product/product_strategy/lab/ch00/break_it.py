"""把資料弄壞一格，看檢查會不會叫。只動暫存目錄裡的複本。"""
import shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data

with tempfile.TemporaryDirectory() as d:
    shutil.copytree(data.DATA, d, dirs_exist_ok=True); p = Path(d) / "mrr_events.csv"; raw = p.read_text(encoding="utf-8")
    line = "1331,2026-07,new,34560,"; assert raw.count(line) == 1
    p.write_text(raw.replace(line, "1331,2026-07,new,345600,"), encoding="utf-8")       # 多打一個 0
    data.DATA = Path(d); m = data.mrr_matrix()[data.LAST]; f = data.load("finance_monthly").set_index("month").mrr[data.LAST]
    n = (m > 0).sum()
    print(f"[多打一個 0] 平均月費變成 {m.sum() / n:,.0f} 元；客戶加總 {m.sum():,.0f}，財務表 {f:,}，差 {m.sum() - f:,.0f}")
    print("對帳結果：" + ("不一致，先不要用這份資料" if abs(m.sum() - f) > 2 else "一致"))
    if abs(m.sum() - f) <= 2: sys.exit("檢查沒有抓到弄壞的資料")

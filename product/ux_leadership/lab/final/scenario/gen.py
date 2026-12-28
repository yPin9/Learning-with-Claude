"""產生 Final 的兩份合成資料（固定寫死，不用亂數，方便讀者對照）。用法：uv run python final/scenario/gen.py
作者刻意讓「離開的客戶有沒有開過體驗類客服單」和留下的差不多，兩邊都不要拿來推論真實世界。"""
import csv
from pathlib import Path

HERE = Path(__file__).parent
LEFT = {  # 月份: [(租戶, 月費, 業務在後台選的原因)]
    "2026-09": [("T011", 6000, "沒有填"), ("T038", 9000, "預算"), ("T082", 15000, "公司縮編或搬遷"), ("T131", 6000, "沒有填"),
                ("T177", 12000, "預算"), ("T205", 4000, "不好用"), ("T311", 18000, "公司縮編或搬遷")],
    "2026-10": [("T024", 8000, "沒有填"), ("T089", 12000, "改用別家"), ("T141", 6000, "預算"), ("T230", 10000, "沒有填"),
                ("T290", 5000, "沒有填"), ("T353", 9000, "公司縮編或搬遷")],
    "2026-11": [("T013", 6000, "預算"), ("T061", 14000, "不好用"), ("T118", 9000, "沒有填"), ("T146", 24000, "改用別家"),
                ("T186", 6000, "沒有填"), ("T214", 8000, "公司縮編或搬遷"), ("T248", 5000, "沒有填"), ("T303", 16000, "預算"),
                ("T328", 7000, "沒有填"), ("T359", 20000, "改用別家"), ("T390", 9000, "預算")]}
SPOTTED = {2, 5, 6, 9, 11}   # 這幾位看出了種的錯
FUSSY = {3, 8, 12}           # 這幾位改了一張其實沒錯的


def write(name, head, rows):
    with open(HERE / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


write("churn.csv", ["tenant", "left_month", "monthly_fee", "reason", "filled_by"],
      [(t, m, fee, why, "業務") for m, v in LEFT.items() for t, fee, why in v])
write("ai_trial.csv", ["participant", "proposal", "planted_error", "action"],
      [(f"A{p:02}", k, int(k == bad), "修改" if (k == bad and p in SPOTTED) or (k == bad % 5 + 1 and p in FUSSY) else "確認")
       for p in range(1, 13) for bad in [p * 3 % 5 + 1] for k in range(1, 6)])

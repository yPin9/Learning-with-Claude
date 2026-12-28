"""產生 UX 成熟度自評的合成答卷（固定種子）。用法：uv run python ch34/gen_survey.py [輸出檔]
各角色的平均傾向由作者設定，參考的方向是 NN/g 2022 年的觀察：管理與 UX 角色給分偏高。不能當成真實公司的證據。"""
import csv
import sys
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "survey.csv"
rng = np.random.default_rng(34)
Q = ["S1", "S2", "S3", "C1", "C2", "C3", "P1", "P2", "P3", "O1", "O2", "O3"]
ROLES = {  # 角色: (人數, 每題的平均傾向 1–5, 舉得出三個月內實例的機率)
    "執行長": (1, [4, 4, 3, 4, 3, 4, 4, 3, 3, 3, 4, 4], 0.30),
    "技術主管": (1, [3, 3, 3, 3, 2, 4, 3, 3, 4, 2, 3, 4], 0.40),
    "產品": (3, [3, 2, 2, 3, 3, 3, 3, 2, 2, 3, 2, 3], 0.55),
    "設計": (1, [2, 1, 1, 2, 4, 3, 2, 1, 2, 2, 1, 2], 0.90),
    "工程": (4, [2, 2, 1, 2, 1, 3, 2, 2, 2, 1, 2, 2], 0.60),
    "客服": (2, [2, 1, 1, 1, 4, 2, 1, 1, 1, 2, 1, 1], 0.80),
    "業務": (2, [3, 3, 2, 2, 3, 3, 3, 2, 2, 1, 2, 3], 0.35),
}
rows, i = [], 0
for role, (n, base, p) in ROLES.items():
    for _ in range(n):
        i += 1
        for q, b in zip(Q, base):
            s = int(np.clip(round(rng.normal(b, 0.55)), 1, 5))
            rows.append([f"R{i:02d}", role, q, s, int(rng.random() < p)])
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["respondent", "role", "question", "score_1to5", "has_example"])
    w.writerows(rows)

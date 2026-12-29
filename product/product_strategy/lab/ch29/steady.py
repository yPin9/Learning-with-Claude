"""總量為什麼會自己變平：每週補進固定的新店、每批照同一條曲線流失。產品沒有任何改變。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data
from pslib.fmt import table

u = data.load("launch_attendance"); g = u[u.source == "一般"]; k = g.groupby("weeks_since")[["active_stores", "started"]].sum(); seen = (k.active_stores / k.started)[:21].to_numpy()
tail = (seen[20] / seen[8]) ** (1 / 12); leaky = np.concatenate([seen, seen[20] * tail ** np.arange(1, 60)])       # 一般客戶的真實曲線；20 週以後照 8–20 週的速度外推
sticky = np.maximum(.55, .8 * .985 ** np.arange(80)); sticky[0] = 1                                              # 對照：留得住的產品（假設）


def total(new, curve, weeks): return [sum(new(s) * curve[t - s] for s in range(t + 1)) for t in weeks]


W = (4, 8, 12, 16, 20, 24, 28, 32, 40)
keep = total(lambda s: 15, leaky, W); stop = total(lambda s: 15 if s < 24 else 0, leaky, W); good = total(lambda s: 7, sticky, W)
print("[三種情況的每週使用店數] 曲線照出勤的一般客戶；第 24 週起停止新增是假設的情境")
table([[n, *[f"{x:.0f}" for x in v]] for n, v in (("會漏，每週補 15 家", keep), ("會漏，第 24 週起不補", stop), ("留得住，每週補 7 家", good))], ["", *[f"{w} 週" for w in W]])
print(f"[第 8 週還在用] 會漏的 {leaky[8]:.0%}、留得住的 {sticky[8]:.0%}")

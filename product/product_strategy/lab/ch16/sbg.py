"""用前 12 個月猜第 24 個月：固定流失率，對上允許客戶不一樣的模型（sBG）。配不出來的時候要說出來。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); K = 12

def predict(g):
    x = g.copy(); x["churned"] = x.churned & (x.age <= K); x["age"] = x.age.clip(upper=K)     # 假裝只看得到前 12 個月
    h = x.churned.sum() / x.age.sum(); flat = pct((1 - h) ** 24)
    try: a, b = cohorts.fit_sbg(x)
    except ValueError as e: return flat, str(e), "—"
    if a + b > 1e4: return flat, pct(cohorts.sbg_survival(a, b, 24)[24]), "參數衝到極大：退化成固定流失率"
    return flat, pct(cohorts.sbg_survival(a, b, 24)[24]), f"a={a:.1f}、b={b:.0f}"
np_ = c[c.promo == 0]; groups = {"月繳": np_[np_.billing == "月繳"], "月繳＋年繳": np_, "診所": c[c.segment == "診所"], "連鎖": c[c.segment == "連鎖"]}; rows = []
for n, g in groups.items():
    flat, s, note = predict(g); real = cohorts.survival(g, 24)[24]
    rows.append([n, len(g), int((g.churned & (g.age <= K)).sum()), int((g.age >= 24).sum()), pct(real), flat, s, note])
print("[用前 12 個月猜滿 24 個月還在] 前兩列不含開年半價"); table(rows, ["", "家數", "前 12 月離開", "觀察到 24 月", "實際", "固定流失率", "sBG", "sBG 的狀況"])

"""把授權表套回 2026 年談成的 36 筆：會擋下幾筆、留住多少錢、擋掉幾筆就白做；以及把折扣加進獲客成本。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, unit
from pslib.fmt import pct, table, wan

LIST = {"入門": 890, "標準": 1490, "連鎖": 1200}; TIERS = [(.10, "業務自己"), (.20, "業務主管，要換到東西"), (1.0, "執行長與財務，寫理由")]


def tier(x):
    if not 0 <= x < 1: raise ValueError(f"折扣 {x} 不合理")
    return next(who for top, who in TIERS if x <= top + 1e-9)


c = data.customers(); b = c[(c.channel == "業務") & (c.start_month >= "2026-01")].copy(); b["list"] = b.plan.map(LIST) * b.stores; b["who"] = b.discount.map(tier); b["over"] = b["list"] * (b.discount - .1).clip(lower=0)
if b.empty: sys.exit("沒有成交紀錄")
print(f"[授權表套回 2026 年談成的 {len(b)} 家] 每月，元"); table([[w, len(g), f"{(g['list'] * g.discount).sum():,.0f}", f"{g.over.sum():,.0f}"] for _, w in TIERS for g in [b[b.who == w]]], ["誰能點頭", "家數", "讓掉", "其中超過一成的部分"])
hit = b[b.over > 0]; net = sum(unit.margin(l * (1 - x), s) for l, x, s in zip(hit["list"], hit.discount, hit.segment)) / len(hit)
keep = hit.over.sum() * (1 - data.PAY_RATE)
print(f"  這 {len(hit)} 家如果都停在九折，每月多留 {keep:,.0f} 元，一年 {wan(keep * 12)}；平均一家每月貢獻 {net:,.0f} 元")
print(f"  只要因此少談成 {keep / (net + keep / len(hit)):.1f} 家以上，就不划算（{pct(keep / (net + keep / len(hit)) / len(hit), 0)}）")
ch = b[b.segment == "連鎖"]; cac = unit.allocate_cac("2026-01", data.LAST)["連鎖"]; n = ch.stores.mean()
print(f"[折扣也是獲客成本] 一家 {n:.0f} 店的連鎖，分攤的獲客成本 {cac:,.0f} 元；折扣看 24 個月，不計加店"); table([[f"{x:.0%}", f"{n * 1200 * x:,.0f}", f"{n * 1200 * x * 24:,.0f}", f"{cac + n * 1200 * x * 24:,.0f}", f"+{n * 1200 * x * 24 / cac:.0%}"] for x in (.1, .2, .3)], ["折扣", "每月讓", "24 個月讓", "獲客成本加折扣", "多"])
try: tier(1.2)
except ValueError as e: print("[邊界] " + str(e))

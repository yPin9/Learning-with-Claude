"""門要怎麼設：請幾家才分得出來；每一道門前，繼續的門檻是多少；沒過關之後該不該停。"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from scipy.stats import binom
from pslib.fmt import table
from staged import CARE, COST, GAIN, P0, SIGNALS, WAIT, YEARS, staged, update

GOOD, BAD = .75, .35                  # 真的有用／其實沒用時，一家連鎖會拿匯出檔去發薪水的機率（假設）
print("[請幾家] 每家各自決定；有用時 75% 會用，沒用時也有 35% 會用（假設）")
rows = []
for n, k in ((1, 1), (3, 2), (5, 3), (5, 2), (8, 5)):
    hit, false = binom.sf(k - 1, n, GOOD), binom.sf(k - 1, n, BAD)
    _, up, down = update(P0, hit, false)
    rows.append([f"{n} 家裡至少 {k} 家", f"{hit:.0%}", f"{false:.0%}", f"{up:.0%}", f"{down:.0%}"])
table(rows, ["過關的標準", "有用而過關", "沒用也過關", "過關後的成功率", "沒過關後的成功率"])

print("[每一道門前] 只看以後的錢，萬元；成了可以拿回", f"{GAIN * (YEARS - WAIT / 12):.0f}")
rows = []
for i, name in enumerate(("第一段之前", "第一道門（做完第一段）", "第二道門（做完第二段）")):
    left = sum(COST[i:]) + CARE
    rows.append([name, sum(COST[:i]), left, f"{left / (GAIN * (YEARS - WAIT / 12)):.0%}"])
table(rows, ["", "已經花掉", "做到底還要花", "一路做到底要多高的成功率"])

print("[沒過關，該停嗎] 只看以後的錢；期望值小於零才停。括號裡是繼續的期望值，萬元")
word = lambda v: "停" if v <= 0 else f"繼續（{v:.0f}）"
rows = []
for name, s in SIGNALS.items():
    _, up, down = update(P0, *s[0])
    late = update(up, *s[1])[2]                                  # 過了第一道，卻沒過第二道
    rows.append([name, f"{down:.0%}", word(staged(down, s, stage=1)[0]), f"{late:.0%}", word(staged(late, s, stage=2)[0])])
table(rows, ["", "第一道沒過：成功率", "決定", "第二道沒過：成功率", "決定"])

ONE = 18_449 * 12 / 1e4                                          # 一家連鎖一年的毛利（第 15 章，現有客戶平均）
NEW = 13_843 * .9 * 12 / 1e4                                     # 新簽的連鎖，照起始月費
print(f"[換成幾家連鎖] 每年要因為薪資串接而多簽或多留的家數；一家一年毛利 {ONE:.1f} 萬（新簽的 {NEW:.1f} 萬）")
table([[n, f"{y:.0f}", f"{y / ONE:.0f} 家", f"{y / NEW:.0f} 家"] for n, y in (("估計的中間值", 470), ("估計的下限", 240), ("把 555 萬拿回來", (sum(COST) + CARE) / YEARS), ("只看第三段的 180 萬", COST[2] / YEARS))], ["", "一年毛利，萬元", "照現有客戶", "照新客戶"])

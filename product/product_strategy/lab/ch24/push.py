"""把徵兆當成目標：叫每一家新客戶第一個月都發布四週，會發生什麼事。因果占幾成是假設，資料分不出來。"""
import sys
import numpy as np
from star import AHEAD, panel
from pslib import data
from pslib.fmt import pct, table

u = panel(); f = u[(u.month == u.start_month) & u.kept.notna()].copy(); f["kept"] = f.kept.astype(float); r = f.groupby("weeks_published").kept.mean(); full = r[4]
print(f"[推動之前] {len(f):,} 家新客戶，第一個月發布四週的占 {pct((f.weeks_published == 4).mean(), 0)}；半年後還在：全部 {pct(f.kept.mean(), 0)}、發布四週的 {pct(full, 0)}")
print("[推動之後] 每一家第一個月都發布四週"); rows = []
for c in (1, .5, .2, 0): now = f.kept + c * (full - f.weeks_published.map(r)); rows.append([f"{c:.0%}", "100%", pct(now.mean(), 0), f"{(now.mean() - f.kept.mean()) * 100:+.0f}"])
table(rows, ["差距裡有幾成是因果", "發布四週的占", "半年後還在", "多留住（點）"])
lo, hi = f[f.weeks_published <= 1], f[f.weeks_published == 4]; mix = np.concatenate([lo.kept, hi.kept]).mean()
print(f"[警報失效] 只推 0–1 週的 {len(lo)} 家（半年後還在 {pct(lo.kept.mean(), 0)}），如果一點因果都沒有：「發布四週」這一群的留存從 {pct(full, 0)} 變成 {pct(mix, 0)}，而且再也找不到誰需要打電話")
z = f[f.weeks_published <= 1].kept.mean(); new = u[(u.month == u.start_month) & (u.start_month >= "2026-07")]; per = (new.weeks_published <= 1).sum() / 6
if per <= 0: sys.exit("沒有這種新客戶，不能做實驗")
print(f"[要多久才驗得出來] 2026 下半年平均每月有 {per:.1f} 家第一個月只發布 0–1 週；隨機一半協助、一半不協助，95% 信心、八成檢定力")
for d in (.1, .2, .3): n = 7.84 * (z * (1 - z) + (z + d) * (1 - z - d)) / d ** 2; print(f"  多留住 {d * 100:.0f} 點：每組 {np.ceil(n):.0f} 家，收滿要 {2 * n / per:.0f} 個月，再等 {AHEAD} 個月看結果")

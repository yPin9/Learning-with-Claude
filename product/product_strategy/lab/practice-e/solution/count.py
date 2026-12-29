"""示範解答的計算：損益、關掉或縮編各少賠多少、年底情境、退款。數字都從 facts.py 的函式來，不另外手抄。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from facts import STAFF, W, base, facts, monthly, refund
from pslib.fmt import table

F = facts(); v = lambda k: F[k][0]; s = lambda x: f"{x:+.1f}"; b = base()
print("[同一條產品線，三種損益] 2026 下半年每月平均，萬元")
print(f"  收入 {v('損益.收入'):.1f} － 直接成本 {v('損益.直接成本'):.1f} － 研發 {v('損益.研發'):.1f} ＝ 貢獻 {s(v('損益.貢獻'))}；按收入分攤 {s(v('損益.按收入分攤'))}；按人力分攤 {s(v('損益.按人力分攤'))}")
rate = (0, .25, .5, .75, 1); m = b["rev"] - b["direct"]; p = b["person"]
print("[公司每月變好多少] 用 2026-12 單月，萬元；欄是空出來的薪水有幾成換得掉")
table([["下架（空出 2.5 人）", *[s((r * STAFF * p - m) / W) for r in rate]], ["縮成一人（空出 1.5 人）", *[s(r * (STAFF - 1) * p / W) for r in rate]]], ["", *[f"{r:.0%}" for r in rate]])
print(f"  下架要換掉 {v('關掉.打平'):.0f}% 才打平。養得起一個人要 {v('店數.養得起一人'):.0f} 店，養得起 2.5 人要 {v('店數.養得起現在的人'):.0f} 店；現在 {v('店數.付費'):.0f} 店")
print("[2027 年底] 每月貢獻，萬元")
table([[k, f"{v('情境.' + k):.0f}", s(v(f"情境.{k}・現在的人")), s(v(f"情境.{k}・一個人"))] for k in ("照近一年", "照近三個月", "停在現在", "續約時拿掉")], ["", "付費店", "2.5 個人", "一個人"])
own = b["own"]; print(f"[買出勤的是誰] {len(own)} 家、{own.now.sum()} 店，每月付給公司 {own.mrr.sum():,.0f} 元，占全公司 {v('客戶.占公司月費'):.0f}%")
g = own.groupby("segment").agg(n=("now", "size"), st=("now", "sum"), mrr=("mrr", "sum")).loc[["單店", "多店", "連鎖", "診所"]]; table([[k, r.n, r.st, f"{r.mrr:,.0f}"] for k, r in g.iterrows()], ["", "客戶", "店", "每月全部月費"])
print("[三月公告，哪個月底停] 年繳客戶要退的出勤費，萬元"); ms = ("2027-05", "2027-06", "2027-08", "2027-10", "2027-12"); table([["退款", *[f"{refund('2027-03', x) / W:.1f}" for x in ms]]], ["", *ms])
print(f"[三個月少了多少] 每月新增付費店：近一年平均 {v('店數.近一年每月多'):.0f}，近三個月 {v('店數.近三個月每月多'):.0f}；十二月只多 {b['paid'].iloc[-1] - b['paid'].iloc[-2]:.0f}")

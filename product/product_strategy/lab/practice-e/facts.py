"""出勤加購的事實表：名稱、算法、重算的值。check.py 用它核對你寫的數字。
用法：python practice-e/facts.py --menu        只印名稱與算法，不印數字
      python practice-e/facts.py [關鍵字]       印出數字（自己算過再看）
      python practice-e/facts.py --refund 公告月 停止月    例：2027-03 2027-06"""
import sys
from functools import lru_cache
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch12")]
import numpy as np
import repackage
from pslib import data, pnl, unit
from stores import ATT, live

W = 1e4; STAFF = pnl.PEOPLE["出勤"]


@lru_cache
def base():
    f = data.load("finance_monthly").set_index("month"); d = data.load("direct_costs")
    L = live(); own = L[L.att]
    return dict(L=L, own=own, rev=float(own.now.sum() * ATT), direct=float(d[(d["product"] == "出勤") & (d.month == data.LAST)].amount.sum()),
                person=float(f.rd.iloc[-1]) / sum(pnl.PEOPLE.values()), paid=data.load("attendance_mrr").set_index("month").mrr / ATT)


def monthly(stores, people):
    """一個月的貢獻，元。直接成本固定在 2026-12 的水準，薪水不調。"""
    b = base(); return stores * ATT - b["direct"] - people * b["person"]


def refund(announce, close):
    """年繳客戶已經付到停止之後的錢。公告當月起續約的，只收到停止那個月為止，不必退。"""
    ix = lambda m: int(m[:4]) * 12 + int(m[5:7]) - 1; a, c = ix(announce), ix(close); total = 0
    if c < a: raise ValueError("停止月不能早於公告月")
    for _, r in base()["own"][base()["own"].billing == "年繳"].iterrows():
        last = a - 1 - (a - 1 - ix(r.start_month)) % 12                       # 公告前最近一次續約（或簽約）的月份
        total += max(0, last + 11 - c) * ATT * r.now
    return float(total)


@lru_cache
def facts():
    b = base(); L, own, p = b["L"], b["own"], b["paid"]; H = {a: pnl.product_pnl(a)["出勤"] for a in ("不分攤", "收入", "人力")}; h = H["不分攤"]; now = own.now.sum()
    person, margin = b["person"], b["rev"] - b["direct"]; yr = own[own.billing == "年繳"]; ch = own[own.segment == "連鎖"]
    u = data.load("launch_attendance"); u = u.assign(cal=u.start_week + u.weeks_since); w8 = u[(u.weeks_since == 8) & (u.cal <= 25)].groupby("source")[["active_stores", "started"]].sum(); w8 = w8.active_stores / w8.started
    regular = float(w8[[i for i in w8.index if i != "試用名單"]].iloc[0]); up = {"近一年": (p.iloc[-1] - p.iloc[-13]) / 12, "近三個月": (p.iloc[-1] - p.iloc[-4]) / 3}
    S = {"照近一年": now + 12 * up["近一年"], "照近三個月": now + 12 * up["近三個月"], "停在現在": now, "續約時拿掉": now - yr.now.sum() * (1 - regular)}
    _, B = repackage.bills(); new = B[next(k for k in B if k.startswith("丙"))]; more, _, _, d, be = repackage.compare(L, new); L26 = L[(L.segment == "連鎖") & (L.start_month >= "2026-01")]
    need = {k: sum(L[L.plan == k].att * L[L.plan == k].now) * ATT / (L[L.plan == k].now * (1 - L[L.plan == k].discount)).sum() for k in ("標準", "連鎖")}
    chain = np.mean([unit.margin(r.mrr - ATT * r.now, "連鎖") for r in ch.itertuples()]); T = {}
    def put(name, v, u, how, sign=False): T[name] = (float(v), u, how, sign)
    for n, k in (("收入", "revenue"), ("直接成本", "direct"), ("研發", "rd"), ("貢獻", "contribution")): put(f"損益.{n}", h[k] / 6 / W, "萬", f"2026 下半年每月平均的{n}" + ("＝收入－直接成本－研發" if n == "貢獻" else ""), n == "貢獻")
    put("損益.按收入分攤", H["收入"]["profit"] / 6 / W, "萬", "貢獻再扣共用成本，照收入分，同一段期間", True); put("損益.按人力分攤", H["人力"]["profit"] / 6 / W, "萬", "同上，照研發人數分", True)
    put("現在.收入", b["rev"] / W, "萬", "2026-12 單月"); put("現在.直接成本", b["direct"] / W, "萬", "2026-12 單月"); put("現在.一個人", person / W, "萬", "2026-12 研發費用 ÷ 17 人"); put("現在.貢獻", (margin - STAFF * person) / W, "萬", "2026-12 單月，2.5 個人", True)
    for r in (0, .5, 1): put(f"關掉.換掉{r:.0%}薪水", (r * STAFF * person - margin) / W, "萬", f"公司每月變好多少；空出來的薪水有 {r:.0%} 真的省下，或換掉本來要付的錢", True)
    put("關掉.打平", margin / (STAFF * person) * 100, "%", "上面那個比例要到多少，關掉才不吃虧"); put("關掉.走幾家連鎖就白做", (STAFF * person - margin) / chain, "家", "換掉 100% 的那一格，除以買出勤的連鎖每家月貢獻（不含出勤）")
    for r in (.5, 1): put(f"縮成一人.換掉{r:.0%}薪水", r * (STAFF - 1) * person / W, "萬", f"出勤繼續賣，1.5 個人空出來，其中 {r:.0%} 換得掉；公司每月變好多少", True)
    put("縮成一人.貢獻", monthly(now, 1) / W, "萬", "2026-12 的收入，只掛一個人的薪水", True)
    put("店數.付費", now, "店", "2026-12 付出勤費的店"); put("店數.占全部的店", now / L.now.sum() * 100, "%", "÷ 現有客戶全部的店"); put("店數.養得起一人", (b["direct"] + person) / ATT, "店", "（直接成本＋一個人）÷ 300"); put("店數.養得起現在的人", (b["direct"] + STAFF * person) / ATT, "店", "（直接成本＋2.5 個人）÷ 300")
    for k, v in up.items(): put(f"店數.{k}每月多", v, "店", f"{k}付費店數平均每月增加")
    note = {"照近一年": "每月增加的店數照近一年", "照近三個月": "照近三個月", "停在現在": "不增不減", "續約時拿掉": "年繳的店今年續約時，只有 35% 繼續買（借 2025 年一般客戶第 8 週的比例，假設）；月繳不變"}
    for k, v in S.items():
        put(f"情境.{k}", v, "店", f"2027-12 付費店數：{note[k]}")
        for who, n in (("現在的人", STAFF), ("一個人", 1)): put(f"情境.{k}・{who}", monthly(v, n) / W, "萬", f"那時候的每月貢獻，掛 {n:g} 個人", True)
    put("客戶.買出勤", len(own), "家", "2026-12"); put("客戶.連鎖", len(ch), "家", "其中連鎖"); put("客戶.年繳", len(yr), "家", "其中付款方式是年繳（不含十一月活動，那份名單在財務）"); put("客戶.年繳的店", yr.now.sum(), "店", "同上，店數")
    put("客戶.全部月費", own.mrr.sum() / W, "萬", "這些客戶每月付給公司的全部，含排班"); put("客戶.占公司月費", own.mrr.sum() / L.mrr.sum() * 100, "%", "同上 ÷ 全公司月費")
    cal = u.groupby("cal").active_stores.sum(); put("用量.2025年第25週在用", cal[25], "店", "2025-04 上市後第 25 週，那一週有用的店"); put("用量.2025年9月付費", p["2025-09"], "店", "同一個月付費的店")
    put("用量.一般客戶第8週", regular * 100, "%", "2025 年，開始用之後第 8 週還在用，不含試用名單，看到第 25 週為止"); put("用量.試用名單第8週", w8["試用名單"] * 100, "%", "同上，只看試用名單")
    put("內含.多付", more.sum(), "家", "出勤放進標準與連鎖、兩個方案每店 +100 元（第 12 章丙案）之後，帳單變多的客戶"); put("內含.每月多收", d.sum() / W, "萬", "同上，假設沒有人離開"); put("內含.走幾家就白做", be * more.sum(), "家", "帳單變多的客戶裡走掉幾家，多收的就賠回去")
    for k in need: put(f"內含.{k}每店要加", need[k], "元", f"{k}方案牌價加多少，才和現在賣加購收一樣多")
    put("內含.連鎖沒買", (~L[L.plan == "連鎖"].att).sum(), "家", "連鎖方案裡還沒有買出勤的"); put("內含.新連鎖有買", L26.att.mean() * 100, "%", f"2026 年簽約、還在的 {len(L26)} 家連鎖裡有買的")
    return T


def show(v, u, sign=False, digits=None):
    n = {"萬": 1, "%": 0, "店": 0, "家": 0, "元": 0}[u] if digits is None else digits; s = f"{v:+,.{n}f}" if sign else f"{v:,.{n}f}"; return s + u


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--refund"]:
        if len(a) != 3: sys.exit(__doc__)
        print(f"[退款.年繳 {show(refund(a[1], a[2]) / W, '萬')}] {a[1]} 公告、{a[2]} 月底停止"); sys.exit()
    menu = "--menu" in a; key = [x for x in a if x != "--menu"]; hit = {k: v for k, v in facts().items() if not key or key[0] in k}
    if not hit: sys.exit(f"沒有名稱含「{key[0]}」的事實")
    for k, (v, u, how, sign) in hit.items(): print(f"  {k}（{u}）｜{how}" if menu else f"  [{k} {show(v, u, sign)}]")
    if menu and not key: print("  退款.年繳（萬）｜隨你的日期變：--refund 公告月 停止月")

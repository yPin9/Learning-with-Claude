"""把 954 家現有客戶套進四種新方案：誰多付、誰少付、總額差多少、走掉幾家就白做。價格是示範用的假設。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
import numpy as np
from pslib import data, unit
from pslib.fmt import pct, table
from stores import ATT, LIST, live


def bills():
    """回傳 (客戶表, {方案: 新的每月帳單})。員工數只有簽約當時的，假設每店人數不變。"""
    L = live(); L["list"] = L.plan.map(LIST); L["people"] = L.staff / L.stores * L.now; keep = 1 - L.discount; addon = ATT * L.att * L.now
    u = data.load("ai_usage"); L["draft"] = u[u.month == data.LAST].set_index("customer_id").requests.reindex(L.index).fillna(0)
    old = L.list * keep * L.now + addon
    if abs(old - L.mrr).max() > 2: sys.exit("照方案重算的帳單和實際月費對不上")
    p = (L.mrr - addon).sum() / L.people.sum(); big = L.plan == "連鎖"; full = L.plan != "入門"; ai = big & (L.draft > 0)
    return L, {f"甲 按人（每人 {p:.0f} 元）": p * L.people + addon,
               "乙 連鎖和標準同價（1,490）": np.where(big, LIST["標準"], L.list) * keep * L.now + addon,
               "丙 出勤內含，標準與連鎖 +100": np.where(full, (L.list + 100) * keep * L.now, L.mrr),
               "丁 連鎖加購 AI（每店 200）": L.mrr + ai * (200 * L.now + 5 * (L.draft - 60 * L.now).clip(lower=0))}


def compare(L, new):
    d = new - L.mrr; up = d > 1; jump = d > .2 * L.mrr
    m = np.array([unit.margin(x, s) for x, s in zip(new, L.segment)]); gain = d.sum() * (1 - data.PAY_RATE)
    be = gain / m[up].mean() / up.sum() if up.any() and gain > 100 else None      # 漲價的人裡走掉多少比例，多收的就全部賠回去
    return up, d < -1, jump, d, be


if __name__ == "__main__":
    L, B = bills(); rows = []; share = []
    for k, new in B.items():
        up, dn, jump, d, be = compare(L, new); rows.append([k, up.sum(), dn.sum(), (~up & ~dn).sum(), f"{d.sum():+,.0f}", jump.sum(), pct(L.mrr[jump].sum() / L.mrr.sum(), 0), "總額沒變多" if be is None else f"{pct(be, 0)}（{be * up.sum():.0f} 家）"])
        share.append([k, *[f"{(new - L.mrr)[L.segment == s].sum() / L.mrr[L.segment == s].sum():+.0%}" for s in data.SEGMENTS]])
    print(f"[套到現有 {len(L)} 家，月費合計 {L.mrr.sum():,.0f}] 假設沒有人離開")
    table(rows, ["", "多付", "少付", "不變", "每月總額", "漲超過兩成", "占收入", "多付的走幾成就白做"])
    print("[每個區隔的月費變化]"); table(share, ["", *data.SEGMENTS])
    new = B[next(iter(B))]; x = (new / L.mrr)[L.segment == "單店"]; p = float(next(iter(B)).split("每人 ")[1].split(" ")[0])
    print("[按人計價，三種單店] 現在買入門是 890 元"); table([[n, f"{n * p:,.0f}", f"{n * p / LIST['入門'] - 1:+.0%}"] for n in (4, 8, 18)], ["員工", "按人的月費", "比入門"])
    print(f"  單店裡月費變成兩倍以上的 {(x >= 2).sum()} 家、少一半以上的 {(x <= .5).sum()} 家")

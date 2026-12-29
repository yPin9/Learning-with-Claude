"""讀提案裡的牌價、舊客戶做法與假設，重算十二個月的影響與跑道。用法：python practice-b/impact.py 提案.md [提案.md ...] [--table]
全部是「比維持現在多多少」；新客戶照 2026 年原價客戶的來客速度，舊客戶照過去一年的速度自然離開。"""
import re, sys
from datetime import date
from functools import lru_cache
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch09")]
import numpy as np
from pslib import cohorts, data, unit
from pslib.fmt import pct, table
from one_percent import allowed
from stores import ATT, LIST, live

START, H, FAR = date(2027, 2, 1), 12, 48                      # 影響看 2027-02～2028-01；跑道最多往後推 48 個月
HOW, CASES = ("一起改", "續約才改", "先寫明再分批", "永久保留"), ("好", "中", "壞")


def month(d): return (d.year - START.year) * 12 + d.month - START.month


def fields(text):
    """## 段落 → {欄位: 值}；同名欄位留第一個。"""
    out, now = {}, None
    for ln in text.splitlines():
        if ln.startswith("## "): now = out.setdefault(ln[3:].strip(), {})
        elif now is not None and (m := re.match(r"- ([^：]+)：\s*(.+)", ln)): now.setdefault(m[1].strip(), m[2].strip())
    return out


def plan(text):
    """把文字變成可以算的設定；讀不懂的欄位用 ValueError 說清楚是哪一格。"""
    f = fields(text); p, d, o, a = (f.get(k, {}) for k in ("牌價", "折扣", "舊客戶", "假設"))
    def num(s, k, lo, hi, need=True):
        x = s.get(k, "")
        if not x and not need: return None
        m = re.match(r"(-?[\d,]+(?:\.\d+)?)\s*(%?)", x)
        if not m: raise ValueError(f"「{k}」要以數字開頭")
        v = float(m[1].replace(",", "")) / (100 if m[2] else 1)
        if not lo <= v <= hi: raise ValueError(f"「{k}」{x} 不在合理範圍")
        return v
    def day(s, k):
        try: return date.fromisoformat(s.get(k, "")[:10])
        except ValueError: raise ValueError(f"「{k}」要寫 2027-05-01 這種日期") from None
    if p.get("單位", "")[:1] not in ("店", "人"): raise ValueError("「單位」要寫店或人；按用量沒有足夠的紀錄可以算")
    r = dict(unit=p["單位"][0], price={k: num(p, k, 1, 100000) for k in LIST}, clinic=num(p, "診所版", 1, 100000, False), new=day(p, "新客生效日"))
    r["how"] = next((h for h in HOW if o.get("做法", "").startswith(h)), None)
    if not r["how"]: raise ValueError("「舊客戶」沒有寫做法，要是" + "、".join(HOW) + "其中一種")
    keep = r["how"] == "永久保留"; r["old"], r["tell"] = (None, None) if keep else (day(o, "生效日"), day(o, "通知日"))
    r["cap"] = num(o, "漲幅上限", 0, 10, False); r["skip"] = [s for s in data.SEGMENTS if s in o.get("不調", "")]; r["self"], r["boss"] = num(d, "業務自決", 0, 1), num(d, "主管上限", 0, 1)
    r["leave"], r["fewer"] = {}, {}
    for s in data.SEGMENTS:
        x = [int(n) / 100 for n in re.findall(r"(-?\d+)%", a.get(s, "0% 0% 0% 0% 0% 0%"))]
        if len(x) != 6: raise ValueError(f"「假設」的{s}要有六個百分比：離開 好／中／壞；少簽 好／中／壞")
        r["leave"][s], r["fewer"][s] = x[:3], x[3:]
    return r


@lru_cache
def base():
    """現有客戶、2026 年原價新客、每群的自然流失與存活曲線。"""
    L, c = live(), data.customers().set_index("customer_id"); L["people"] = L.staff / L.stores * L.now; n = c[(c.start_month >= "2026-01") & (c.promo == 0)].copy()
    n["now"], n["people"], n["att"] = n.stores, n.staff, False; lam, S = {}, {}
    for s in data.SEGMENTS:
        g = c[(c.segment == s) & (c.promo == 0)]; q = cohorts.monthly_churn(g).tail(12); lam[s] = q.lost.sum() / q.start.sum(); k = cohorts.survival(g, 24); S[s] = np.r_[k, k[-1] * (1 - lam[s]) ** np.arange(1, FAR)]
    m = data.load("finance_monthly").iloc[-1]; short = m[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum() - m.mrr - m.jobs_revenue
    return L, n, lam, S, float(short), float(m.cash_end)


def bill(g, r):
    """照新牌價算出每家的月費；折扣照舊，出勤每店 300 元不動。"""
    p = g.plan.map(r["price"]).where((g.segment != "診所") | (r["clinic"] is None), r["clinic"] or 0)
    return p * (g.people if r["unit"] == "人" else g.now) * (1 - g.discount) + ATT * g.att * g.now


def renewal(g, r):
    """每家舊客戶在第幾個月看到新價；看不到是 FAR。"""
    if r["how"] == "永久保留": return np.full(len(g), FAR)
    at, w = month(r["old"]), (g.start_month.str[5:].astype(int).to_numpy() - r["old"].month) % 12; w = np.where((g.billing == "月繳") | (r["how"] == "一起改"), 0, w)
    if r["how"] == "先寫明再分批":                               # 通知日到生效日之間續約的，新約已經寫好生效日
        gap = (r["old"].year - r["tell"].year) * 12 + r["old"].month - r["tell"].month; w = np.where((w > 0) & (12 - w <= gap), 0, w)
    return w + at


def flow(r, k):
    """第 k 種情況（0 好、1 中、2 壞）每個月比現在多多少貢獻毛利，長度 FAR。"""
    L, n, lam, S, *_ = base(); out = np.zeros(FAR); gm = lambda m, s: m * (1 - data.PAY_RATE) - data.SERVICE[s]
    old, new = after(r); w = renewal(L, r); t = np.arange(FAR); first = month(r["new"])
    for s in data.SEGMENTS:
        i = (L.segment == s).to_numpy(); a, b, x = L.mrr.to_numpy()[i], old.to_numpy()[i], w[i]; q = np.full(i.sum(), r["leave"][s][k])
        if r["how"] == "一起改": q = np.where(L.billing.to_numpy()[i] == "年繳", np.minimum(1, q * 2), q)      # 合約還沒到期就改，假設離開加倍
        d = np.where(b != a, (1 - q) * gm(b, s) - gm(a, s), 0); out += np.array([d[x <= j].sum() * (1 - lam[s]) ** j for j in t])
        g = n[n.segment == s]; o = gm(g.plan.map(LIST) * g.now * (1 - g.discount), s).sum() / 12; v = gm(new[g.index], s).sum() / 12
        if abs(o - v) > .01 or r["fewer"][s][k]: out += np.array([S[s][:max(0, j - first + 1)].sum() for j in t]) * ((1 - r["fewer"][s][k]) * v - o)
    return out


def after(r):
    """(舊客戶調整後的月費, 新客戶的月費)"""
    L, n, *_ = base(); b = bill(L, r)
    if r["cap"] is not None: b = np.minimum(b, L.mrr * (1 + r["cap"]))
    return b.where(~L.segment.isin(r["skip"]) & (r["how"] != "永久保留") & ((b - L.mrr).abs() > 2), L.mrr), bill(n, r)


def runway(extra):
    """現金撐幾個月：照 12 月的收支，每月短少固定，再加上 extra。撐過 FAR 個月就回 None。"""
    *_, short, cash = base(); left = cash - short                     # 2027 年 1 月還是照舊
    for j in range(FAR):
        if left < 0: return j + 1
        left += extra[j] - short
    return None


def impact(r):
    L, n, *_ = base(); old, new = after(r); up = old / L.mrr - 1; f = {"影響.舊客換完每月": f"{(old - L.mrr).sum() / 1e4:+.1f}萬", "影響.舊客漲超過兩成": f"{(up > .2).sum()}家"}
    for k, name in enumerate(CASES): x = flow(r, k); m = runway(x); f |= {f"影響.{name}": f"{x[:H].sum() / 1e4:+.0f}萬", f"跑道.{name}": f"{m}個月" if m else f"{FAR}個月以上"}
    for s in data.SEGMENTS:
        i = L.segment == s; g = old[i].sum() / L.mrr[i].sum() - 1
        if g > .001: f |= {f"舊客.{s}漲幅": f"{g:.1%}", f"舊客.{s}打平": f"{allowed(L.mrr[i].mean(), s, g):.1%}"}
        v = new[n.segment == s].sum() / (n.plan.map(LIST) * n.now * (1 - n.discount))[n.segment == s].sum() - 1
        if abs(v) > .001: f[f"新客.{s}漲幅"] = f"{v:+.1%}"
    return f


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--table"]
    if not a: sys.exit(__doc__)
    for file in a:
        try: r = plan(Path(file).read_text(encoding="utf-8")); f = impact(r)
        except (ValueError, FileNotFoundError) as e: sys.exit(f"{Path(file).name} 算不出來：{e}")
        group = {}; print(Path(file).name)
        for k, v in f.items(): group.setdefault(k.split(".")[0], []).append(f"[{k} {v}]")
        for g in group.values(): print("  " + " ".join(g))
        if "--table" in sys.argv: t = (0, 2, 4, 6, 8, 11); table([[n, *[f"{flow(r, k)[j] / 1e4:+.1f}" for j in t]] for k, n in enumerate(CASES)], ["每月，萬元", *[f"{(j + 1) % 12 + 1} 月" for j in t]])

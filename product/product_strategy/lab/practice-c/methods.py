"""每一種算法一個名字。寫完自己的再打開：這裡有全部答案。
--menu 只印名字與說明，不印數字。"""
import sys
import numpy as np
from ring import DISCOUNT, FIRST, KINDS, LAST, load, margin, churn
from pslib import cohorts, unit

DECK = {"成長": "2.1倍", "留存": "73%", "淨留存": "112%", "比值": "12.7倍", "回本": "9個月", "失望": "48%", "AI": "94%"}      # 和 deck.md 相同，run.sh 會核對
FLAWED = {"留存.現在還在÷累計", "留存.撐過12個月÷累計", "淨留存.只算倖存者", "比值.月費÷流失率÷廣告", "比值.毛利÷流失率÷廣告",
          "回本.現有客戶毛利", "失望.使用滿一年的", "AI.成本÷加購客戶全部月費"}                                                       # 有說得出名字的毛病，不能拿來當改寫後的數字


def methods(d=None):
    d = d or load(); c, m, sp, sv, ai = (d[k] for k in ("c", "m", "spend", "survey", "ai")); out = {}
    def put(name, value, unit_, about): out[name] = (f"{value * 100:.0f}%" if unit_ == "%" else f"{value:.1f}倍" if unit_ == "倍" else f"{value}{unit_}", about)
    a, b = m[FIRST], m[LAST]; gb = c.channel == "公會團購"; new = c[c.start_month >= "2026-01"]; live = c[~c.churned]
    put("成長.十二月月費÷去年十二月", b.sum() / a.sum(), "倍", "月費合計，兩個十二月相除")
    put("成長.不含團購", b[~gb].sum() / a.sum(), "倍", "同上，拿掉公會團購那批客戶")
    put("成長.增加的月費裡新客占", b[new.index].sum() / (b.sum() - a.sum()), "%", "2026 年才來的客戶付的月費 ÷ 全部增加的月費；超過 100% 代表老客戶合起來變少")
    k12 = lambda g: cohorts.survival(g, 12)[12]; old = c[c.start_month <= FIRST]
    put("留存.現在還在÷累計", (~c.churned).mean(), "%", "目前付費家數 ÷ 開業以來所有客戶")
    put("留存.撐過12個月÷累計", (c.age - c.churned >= 12).mean(), "%", "看得到滿 12 個月還在的家數 ÷ 開業以來所有客戶")
    put("留存.滿12個月存活曲線", k12(c), "%", "Kaplan–Meier，全部客戶")
    put("留存.滿12個月存活曲線不含團購", k12(c[~gb]), "%", "同上，拿掉合約還沒到期的團購客戶")
    put("留存.只看來滿一年的", ((old.age > 12) | ~old.churned).mean(), "%", "2025-12 以前來的客戶，滿 12 個月還在的比例")
    for k in KINDS: put(f"留存.{k}滿12個月", k12(c[(c.kind == k) & ~gb]), "%", f"存活曲線，{k}，不含團購")
    R = lambda ids=None, mm=m: cohorts.revenue_retention(ids, FIRST, LAST, mm); r = R()
    put("淨留存.只算倖存者", r["survivors_only"], "%", "分子分母都只放現在還在的客戶")
    put("淨留存.期末÷期初", r["nrr"], "%", "2025-12 的那批客戶，一年後的月費 ÷ 當時的月費，離開的算 0")
    put("淨留存.毛留存", r["grr"], "%", "同上，每家最多算到期初的金額")
    put("淨留存.不含最大一家", R(mm=m.drop(b.idxmax()))["nrr"], "%", "期末÷期初，拿掉月費最高的客戶")
    for k in KINDS: put(f"淨留存.{k}", R(c[c.kind == k].index)["nrr"], "%", f"期末÷期初，只看{k}")
    s26 = sp[sp.month >= "2026-01"]; full = s26.amount.sum() / len(new); ad = s26[s26.item == "廣告"].amount.sum() / len(new); q = churn(c, m.columns)
    now = b[b > 0]; mar = np.mean([margin(x, c.kind[i]) for i, x in now.items()]); first = np.mean([margin(m.loc[i, s], k) for i, s, k in zip(new.index, new.start_month, new.kind)])
    put("比值.月費÷流失率÷廣告", now.mean() / q / ad, "倍", "平均月費 ÷ 2026 月流失率，再除以（廣告費 ÷ 全部新客）")
    put("比值.毛利÷流失率÷廣告", mar / q / ad, "倍", "同上，月費換成貢獻毛利")
    put("比值.毛利÷流失率÷完整成本", mar / q / full, "倍", "獲客成本用 2026 年全部獲客支出 ÷ 全部新客")
    put("比值.新客毛利÷流失率÷完整成本", first / q / full, "倍", "毛利改用 2026 新客第一個月的月費去算")
    s = cohorts.survival(c[~gb], 24); disc = (1 + DISCOUNT) ** (np.arange(24) / 12)
    put("比值.只算24個月÷完整成本", (s[:-1] * first / disc).sum() / full, "倍", "新客毛利乘存活曲線（不含團購），折現，只加 24 個月")
    put("回本.現有客戶毛利", round(full / mar), "個月", "完整獲客成本 ÷ 現有客戶平均貢獻毛利")
    put("回本.新客起始毛利", unit.payback(full, first), "個月", "完整獲客成本 ÷ 新客第一個月的貢獻毛利")
    put("回本.新客起始毛利計入流失", unit.payback(full, first, s), "個月", "同上，每個月乘上撐到那時候的比例（不含團購的曲線）")
    y = sv.answer == "非常失望"; senior = sv.months_used >= 12; rate = {k: y[sv.kind == k].mean() for k in KINDS}
    put("失望.使用滿一年的", y[senior].mean(), "%", "只算使用滿 12 個月的回覆")
    put("失望.全部", y.mean(), "%", "全部回覆")
    put("失望.照現有家數加權", sum(rate[k] * (live.kind == k).mean() for k in KINDS), "%", "三種客戶的比例，照現有家數加權")
    for k in KINDS: put(f"失望.{k}", rate[k], "%", f"只看{k}的回覆")
    cost, fee = ai.model_cost.sum(), ai.addon_fee.sum(); lose = int((ai.model_cost > ai.addon_fee).sum())
    put("AI.成本÷加購客戶全部月費", 1 - cost / b[ai.customer_id].sum(), "%", "1 − 模型成本 ÷ 加購客戶付的主產品月費")
    put("AI.成本÷加購費", 1 - cost / fee, "%", "1 − 模型成本 ÷ 加購費收入")
    put("AI.成本超過加購費的家數", f"{lose}/{len(ai)}", "", "模型成本比加購費高的客戶數")
    n = dict(累計=len(c), 現有=len(live), 團購=int(gb.sum()), 期初=r["base"], 新客=len(new), 問卷=len(sv), 滿一年問卷=int(senior.sum()), AI加購=len(ai), **{k: int((live.kind == k).sum()) for k in KINDS})
    for k, v in n.items(): put(f"家數.{k}", v, "家" if "問卷" not in k else "份", "期初＝2025-12 付費家數；新客＝2026 年開始" if k in ("期初", "新客") else "資料裡數得出來")
    put("錢.每家獲客成本", round(full), "元", "2026 年全部獲客支出 ÷ 全部新客")
    put("錢.最大一家占月費", b.max() / b.sum(), "%", "2026-12")
    return out


if __name__ == "__main__":
    if "--menu" in sys.argv: print("\n".join(f"  {k}｜{v[1]}" for k, v in methods().items()))
    elif "--answers" in sys.argv: print("\n".join(f"  [{k} {v[0]}]" for k, v in methods().items()))
    else: sys.exit("用法：methods.py --menu（算法名稱）或 --answers（全部答案，寫完再看）")

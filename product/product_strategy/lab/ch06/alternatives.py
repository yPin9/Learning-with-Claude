"""三種人的替代方案：還在用的、已經離開的、談過沒買的。三個來源都有看不到的人。"""
from ci import closed
from pslib import data
from pslib.fmt import pct, table

s = data.load("pmf_survey"); W = ["LINE 群組", "試算表", "紙本", "別的系統", "不知道"]
print(f"[還在用的] 不能用晴班的話會改用什麼，{len(s)} 份問卷")
table([[g, len(x), *[pct((x.would_use_instead == w).mean(), 0) for w in W]] for g, x in [(k, s[s.segment == k]) for k in data.SEGMENTS] + [("全部", s)]], ["", "份數", *W])
c = data.customers(); g = c[c.churned]; print(f"[已經離開的] {len(g)} 家裡，客服選「換別家」的 {int((g.churn_reason == '換別家').sum())} 家（{pct((g.churn_reason == '換別家').mean())}）；沒有欄位記換去哪裡")
d = closed(); r = d[d.result == "輸給競品"]; print(f"[談過沒買的連鎖] {int((d.result != '贏').sum())} 筆裡，沒有決定 {int((d.result == '沒有決定').sum())}、輸給競品 {len(r)}：" + "、".join(f"{a} {x}" for a, x in r.competitor.value_counts().items()))

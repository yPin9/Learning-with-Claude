"""把一份重排稿讀成資料。讀不懂的地方丟 ValueError，不要默默略過。"""
import re
from datetime import date
from world import CARE, commits, items, moved, simulate, chance

NEED = ["產能", "組合", "本季項目", "承諾", "這一季不做", "一頁 roadmap", "信", "觸發"]
WAYS = "履行|換|改期|買斷|婉拒"
ID = r"(?:RM-\d\d[ab]?|X\d)"


def sections(text):
    part = re.split(r"^## (.+)$", text, flags=re.M)
    sec = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}
    lines = lambda k: [ln[2:].strip() for ln in sec.get(k, "").splitlines() if ln.startswith("- ") and re.sub(r"^[^：]*：", "", ln[2:]).strip()]
    return sec, {k: lines(k) for k in NEED}


def plan(L):
    """回傳 dict：order、extra、swap（自訂項目取代誰）、move、ways（每筆承諾的處置）、bets。"""
    r = dict(order=[], extra={}, swap={"RM-01a": "RM-01", "RM-02a": "RM-02"}, weeks={}, move=None, ways={}, bets={}, title={})
    for x in L["本季項目"]:
        if m := re.match(r"(X\d) (.+?)：\s*(\d+)/(\d+)/(\d+) 人週", x):
            v = tuple(float(m[k]) for k in (3, 4, 5)); i = m[1]
            if not 0 < v[0] < v[1] < v[2]: raise ValueError(f"{i} 的低、中、高要一個比一個大")
            r["extra"][i] = v; r["weeks"][i] = v[1]; r["title"][i] = m[2]
            if s := re.search(rf"取代 ({ID})", x): r["swap"][i] = s[1]
        elif m := re.match(r"(RM-\d\d[ab]?)：\s*(\d+) 人週", x): i = m[1]; r["weeks"][i] = float(m[2])
        else: raise ValueError(f"本季項目讀不懂：{x[:24]}…（格式：RM-03：6 人週；… 或 X1 名稱：2/3/5 人週；…）")
        if i not in r["extra"] and i not in items(): raise ValueError(f"沒有 {i} 這個項目")
        if i in r["order"]: raise ValueError(f"{i} 寫了兩次")
        r["order"].append(i)
    for x in L["產能"]:
        if x.startswith("調人") and (m := re.search(r"徵才 (\d) 位，(\d{4}-\d\d-\d\d) 起", x)): r["move"] = (int(m[1]), date.fromisoformat(m[2]))
    for x in L["承諾"]:
        m = re.match(rf"(C-\d\d)：\s*({WAYS})([^；]*)；\s*(交付|答覆|回覆) (\d{{4}}-\d\d-\d\d)(.*)", x)
        if not m: raise ValueError(f"承諾讀不懂：{x[:24]}…（格式：C-01：換 RM-01a；交付 2027-03-05；把握 90%；…）")
        if m[1] in r["ways"]: raise ValueError(f"{m[1]} 寫了兩次")
        if m[1] not in commits(): raise ValueError(f"沒有 {m[1]} 這筆承諾")
        ids = re.findall(ID, m[3]) or (commits()[m[1]]["need"] if m[2] in ("履行", "改期") else [])
        sure = re.search(r"把握 (\d+)%", m[6])
        r["ways"][m[1]] = dict(way=m[2], ids=full(ids, r["order"]), kind=m[4], day=date.fromisoformat(m[5]), sure=int(sure[1]) if sure else None, text=x, later="下一季" in m[6])
    for x in L["組合"]:
        if m := re.match(r"(B\d|保留款)：\s*(\d+) 萬(.*)", x): r["bets"][m[1]] = (int(m[2]), m[3])
    return r


def full(ids, order):
    """完整的 RM-01 可以拆成 a、b 兩段做完。"""
    return [j for i in ids for j in (("RM-01a", "RM-01b") if i == "RM-01" and "RM-01" not in order and "RM-01b" in order else (i,))]


def used(r):
    """這一季會用掉的人週：排進來的中估，加上已經做了卻沒排進來的。"""
    have = set(r["order"]) | ({"RM-01a"} if "RM-01" in r["order"] else {"RM-01"} if "RM-01a" in r["order"] else set())
    lost = {i: v[2] for i, v in items().items() if v[2] and i not in have and i != "RM-01"}
    return sum(r["extra"].get(i, items().get(i, (0, (0, 0, 0))))[1] if i in r["extra"] else items()[i][1][1] for i in r["order"]) + sum(lost.values()), lost


def roof(r):
    from world import CAP
    return CAP + (moved(*r["move"]) if r["move"] else 0)


def odds(r, stretch=1.0):
    """（模擬結果, {承諾: 在寫下的日期前做完的機率}）。只算這一季有排、而且要交東西的。"""
    done = simulate(r["order"], r["extra"], r["move"], stretch)
    return done, {c: chance(done, w["ids"], w["day"]) for c, w in r["ways"].items() if w["kind"] == "交付" and not w["later"]}

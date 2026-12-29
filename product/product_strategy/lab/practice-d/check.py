"""檢查重排稿：人週加得起來、先後接得起來、每筆承諾都有處置、錢和人說同一個故事、信和表對得上。
選哪一條路都可以通過。用法：python practice-d/check.py 稿子.md [稿子.md ...]    ✗ 不通過，· 只是提醒"""
import re, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from world import BETS, CARE, END, MOVE_FROM, PEOPLE, TODAY, ch25, commits, items
from parse import ID, NEED, odds, plan, roof, sections, used
from pslib import data, portfolio

VAGUE = r"因故|盡快|儘快|視情況|再評估|持續觀察|滾動|敬請見諒"
SECRET = r"把握|\d+ ?%|人週|RM-\d|(?<![A-Za-z])B\d|(?:別|其他|另一)[的家]?客戶"
NO = r"不做|不會做|不會有|做不到|沒辦法|不提供|不投|收回|不會交"
LIMIT = 2600
OFF = {d.item() for d in ch25.OFF}            # Ch 25 的放假日，只列到四月底
rest = lambda d: d.weekday() > 4 or d in OFF
says = lambda d: rf"(?<!\d)(?:{d.month} 月 {d.day} 日|{d.month}/{d.day}(?!\d)|{d.isoformat()})"


def check(path):
    """回傳 (不通過的理由, 提醒)。"""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text.strip(): return ["檔案不存在或是空的"], []
    bad, tip = [], []; err = bad.append; sec, L = sections(text); K = commits(); get = lambda s, k: next((x.split("：", 1)[1].strip() for x in L[s] if x.startswith(k + "：")), "")
    bad += [f"「{s}」是空的" for s in NEED if s != "信" and not L[s]]
    try: r = plan(L)
    except ValueError as e: return [*bad, str(e)], tip
    if not r["order"]: return bad or ["本季項目是空的"], tip
    order, ways, bets = r["order"], r["ways"], r["bets"]

    # 人：加得起來、先後接得起來
    for i in order:
        if i not in r["extra"] and r["weeks"][i] != items()[i][1][1]: err(f"本季項目：{i} 的中估是 {items()[i][1][1]:.0f} 人週，你寫 {r['weeks'][i]:g}。要重估就用 X1 自訂一項，並說明為什麼")
        if i in r["extra"] and not re.search(r"假設|重估|猜", next(x for x in L["本季項目"] if x.startswith(i))): err(f"本季項目：{i} 的人週是你估的，要寫明是假設")
    if r["move"]:
        n, d = r["move"]
        if "B9" not in bets: err("產能：徵才的人轉過來了，組合裡卻沒有 B9（下架徵才）")
        if n > 2 or not MOVE_FROM <= d <= END: err(f"產能：徵才只有兩位工程師，最早 {MOVE_FROM} 才能轉")
        elif rest(d): err(f"產能：{d} 是假日，那天沒有人上班")
        elif not re.search(r"如果|前提", get("產能", "調人")): err("產能：調人要寫前提，以及前提不成立時少做哪一件")
    u, lost = used(r); top = roof(r)
    if u > top + 1e-9: err(f"產能：用掉 {u:g} 人週，上限只有 {top:g}")
    for k, v in (("用掉", u), ("留白", top - u)):
        m = re.match(r"(-?\d+(?:\.\d+)?) 人週", get("產能", k))
        if not m or abs(float(m[1]) - v) > .06: err(f"產能：「{k}」重算是 {v:g} 人週" + (f"（含已經做了卻沒排進來的 {'、'.join(lost)}）" if lost else ""))
    if 0 <= top - u < 5: tip.append(f"只留白 {top - u:g} 人週。Ch 25 的示範留 13，也還是會晚")
    if sum(items()[i][1][1] for i in order if i in CARE) < 9: tip.append("維運不到 9 人週。離職的是最熟排班引擎的那一位，確定嗎")
    if "RM-01b" in order and ("RM-01a" not in order or order.index("RM-01a") > order.index("RM-01b")): err("相依：RM-01b 要排在 RM-01a 後面")
    for a, b in (("RM-01", "RM-01a"), ("RM-02", "RM-02a")):
        if a in order and b in order: err(f"相依：{a} 和 {b} 是同一件事的兩種大小，只能選一個")

    # 承諾：八筆都要有處置
    bad += [f"承諾：{c} 沒有處置（{k['who']}答應的{k['what']}）" for c, k in K.items() if c not in ways]
    _, p = odds(r)
    for c, w in ways.items():
        k, t, paper = K[c], w["text"], K[c]["form"] == "合約附約"; late = w["day"] > k["due"]
        if not TODAY < w["day"] <= date(2027, 12, 31): err(f"承諾：{c} 的日期 {w['day']} 不合理")
        elif rest(w["day"]): err(f"承諾：{c} 的 {w['day']} 是假日，那天沒有人上班")
        if not re.search(rf"；[^；]*({PEOPLE})[^；]*(說|打|寫|談|回|通知)", t): err(f"承諾：{c} 沒寫誰去說")
        if w["way"] in ("履行", "改期") and w["kind"] != "交付": err(f"承諾：{c} 寫{w['way']}，就要有「交付」的日期")
        if w["kind"] == "交付" and w["way"] in ("買斷", "婉拒"): err(f"承諾：{c} 寫{w['way']}，卻又有交付日")
        if w["kind"] == "交付" and w["way"] in ("履行", "改期") and (gap := set(k["need"]) - {"RM-01" if i in ("RM-01", "RM-01b") else i for i in w["ids"]}): err(f"承諾：{c} 答應的是 {'＋'.join(k['need'])}，少了 {'、'.join(sorted(gap))}；給比較小的東西要寫「換」")
        if w["later"]:
            if w["day"] <= date(2027, 4, 9): err(f"承諾：{c} 的交付日在這一季，卻寫下一季才做")
        elif w["kind"] == "交付":
            if gone := [i for i in w["ids"] if i not in order]: err(f"承諾：{c} 要靠 {'、'.join(gone)}，本季項目裡沒有")
            elif not w["ids"]: err(f"承諾：{c} 有交付日，卻沒說交什麼項目")
            elif w["sure"] is None: err(f"承諾：{c} 沒有寫把握")
            elif w["sure"] > p[c] * 100 + 2.5: err(f"承諾：{c} 在 {w['day']} 前做完的把握，重算是 {min(p[c], .99):.0%}，你寫 {w['sure']}%")
            elif min(p[c], w["sure"] / 100) < .5: err(f"承諾：{c} 給出去的日期只有 {min(p[c], w['sure'] / 100):.0%} 把握。換日期或換範圍，現在就說")
            elif p[c] < .8: tip.append(f"{c} 的把握 {p[c]:.0%}，要先想好沒趕上那天說什麼")
        if w["kind"] == "交付" and late and w["way"] != "改期" and "改期" not in t: err(f"承諾：{c} 的 {w['day']} 晚於期限 {k['due']}，要寫明是改期")
        if w["way"] == "改期" and not late: err(f"承諾：{c} 寫改期，日期卻沒有晚於 {k['due']}")
        if paper and w["way"] == "婉拒": err(f"承諾：{c} 是合約附約，不能只有婉拒；換、改期或買斷")
        if paper and w["way"] in ("換", "買斷") and "書面" not in t: err(f"承諾：{c} 是合約附約，{w['way']}要對方書面同意才成立")
        if c == "C-02" and (w["way"] == "買斷" or late) and "66,120" not in t: err("承諾：C-02 沒有照約定交，要寫出減收兩個月月費 66,120 元")
        if w["way"] == "買斷" and c != "C-02": tip.append(f"{c} 的條款沒有寫金額。這個數字是你提的，對方可以不接受")
        if w["way"] == "換" and c == "C-02": tip.append("C-02 換成比較小的東西，對方不同意就還是違約。書面回覆前，減收的錢先當成會付")
        if c in ("C-06", "C-08") and "若寧" not in t: tip.append(f"{c} 是若寧答應的，換別人去說，對方會再打給若寧一次")

    # 錢：額度、最低投入、和人週對得上
    if sum(v for v, _ in bets.values()) > data.BUDGET: err(f"組合：合計 {sum(v for v, _ in bets.values())} 萬，超過 {data.BUDGET}")
    B = portfolio.bets(); pick = [b for b in bets if b != "保留款"]; bad += [f"組合：沒有 {b} 這個選項" for b in pick if b not in B.index]; pick = [b for b in pick if b in B.index]
    if not pick: err("組合：一個都沒選。要維持現狀也可以，但至少要寫出錢放在哪裡")
    if {"B8", "B9"} <= set(pick): err("組合：B8 和 B9 不能同時選")
    if "B6" in pick and "B2" not in pick: err("組合：B6 要先有 B2")
    owed = {i for w in ways.values() if w["kind"] == "交付" for i in w["ids"]}
    for b in pick:
        small = bets[b][0] < B.cost_low[b]
        if small and not re.search(r"第一段|買答案", bets[b][1]): err(f"組合：{b} 給 {bets[b][0]} 萬，低於最低投入 {B.cost_low[b]}；要寫明是第一段，或是拿來買哪個答案")
        if BETS[b] and not small and not set(BETS[b]) & set(order): err(f"組合：{b} 給了錢，這一季卻沒有人做（{'、'.join(BETS[b])} 都沒排）")
    for i in order:
        if (home := [b for b, v in BETS.items() if i in v]) and i not in owed and i not in CARE and not set(home) & set(pick): err(f"組合：{i} 排進這一季，{'、'.join(home)} 卻沒有選，也沒有承諾要它")
    quit_ = get("組合", "放棄")
    if miss := [b for b in B.index if b not in pick and b not in quit_]: err(f"組合：「放棄」漏了 {'、'.join(miss)}")
    if not re.search(r"回來[^\n]*\d", quit_): err("組合：「放棄」要寫什麼情況會回來，而且有數字或日期")

    # 不做的：每一項都有名字、有人失望、有條件
    have = set(order) | {r["swap"][i] for i in order if i in r["swap"]}; off = set()
    for x in L["這一季不做"]:
        ids = re.findall(ID, x.split("：", 1)[0]); off |= set(ids)
        if not ids: err(f"這一季不做：讀不出項目編號：{x[:16]}…"); continue
        if both := set(ids) & set(order): err(f"這一季不做：{'、'.join(both)} 同時寫在本季項目裡")
        if not re.search(PEOPLE, x): err(f"這一季不做：{ids[0]} 沒寫誰會失望")
        if not re.search(r"回來：[^；]*\d", x): err(f"這一季不做：{ids[0]} 沒寫什麼情況會回來（要有數字或日期）")
    must = [i for i in items() if i not in ("RM-01a", "RM-02a") and (i != "RM-01b" or "RM-01a" in order)]
    if miss := [i for i in must if i not in have | off]: err(f"這一季不做：{'、'.join(miss)} 沒有下落，既沒排也沒說不做")

    # 一頁 roadmap：第一區的日期要和承諾表一樣
    zone = {k.strip(): [y[2:] for y in v.splitlines() if y.startswith("- ")] for k, v in zip(*[iter(re.split(r"^### (.+)$", sec.get("一頁 roadmap", ""), flags=re.M)[1:])] * 2)}
    bad += [f"一頁 roadmap：缺「{k}」" for k in ("已經承諾", "正在解決", "之後再看") if not zone.get(k)]
    now = {c: w for c, w in ways.items() if w["kind"] == "交付"}
    for y in zone.get("已經承諾", []):
        if not any(re.search(says(w["day"]), y) for w in ways.values() if w["kind"] != "回覆"): err(f"一頁 roadmap：「{y[:14]}…」的日期在承諾表裡找不到")
    if zone.get("已經承諾"): bad += [f"一頁 roadmap：{c} 答應 {w['day'].month}/{w['day'].day} 交，「已經承諾」裡沒有這一天" for c, w in now.items() if not any(re.search(says(w["day"]), y) for y in zone["已經承諾"])]
    if x := next((y for y in zone.get("之後再看", []) if not re.search(r"如果|看到|才|等", y)), None): err(f"一頁 roadmap：「{x[:14]}…」放在之後再看，卻沒寫看到什麼才會動")

    # 四封信
    mail = {k.strip(): v.strip() for k, v in zip(*[iter(re.split(r"^### (.+)$", sec.get("信", ""), flags=re.M)[1:])] * 2)}; about = {}
    for h, body in mail.items():
        m = re.search(rf"（(C-\d\d|{ID})）", h); n = len(re.sub(r"\s", "", body)); name = h
        if not m: err(f"信：「{name}」的標題要寫是哪一件，例如（C-02）"); continue
        about[m[1]] = body
        if not 50 <= n <= 220: err(f"信：「{name}」{n} 字，請寫在 50 到 220 字之間")
        if v := re.search(VAGUE, body): err(f"信：「{name}」用了「{v[0]}」，對方讀完還是不知道會怎樣")
        if (w := ways.get(m[1])) is None:
            if m[1] in order: err(f"信：「{name}」說的 {m[1]} 明明排在這一季")
            continue
        if w["way"] == "履行": err(f"信：「{name}」這一筆會照約定交，不算說不或改期的信"); continue
        if v := re.search(SECRET, body): err(f"信：「{name}」把內部的話寫給客戶看了：{v[0]}")
        if w["kind"] in ("交付", "答覆") and not re.search(says(w["day"]), body): err(f"信：「{name}」沒有寫承諾表上的日期 {w['day'].month} 月 {w['day'].day} 日")
        if w["way"] in ("買斷", "婉拒") and not re.search(NO, body): err(f"信：「{name}」沒有清楚說不")
        if K[m[1]]["form"] == "合約附約" and w["way"] in ("換", "買斷") and not re.search(r"同意|確認|回信|回覆", body): err(f"信：「{name}」要請對方書面同意")
        if m[1] == "C-02" and (w["way"] == "買斷" or w["day"] > K["C-02"]["due"]) and not re.search(r"減收|兩個月", body): err("信：給 721 號的信沒提減收兩個月月費。對方翻合約就會看到")
    if len(about) < 4: err(f"信：只有 {len(about)} 封，要四封說不、換或改期的信")
    bad += [f"信：{c} 沒有照原本說的做，要有一封信" for c, w in ways.items() if w["way"] != "履行" and (K[c]["form"] == "合約附約" or c == "C-08") and c not in about]

    stop, acts = [], set()
    for x in L["觸發"]:
        m = re.match(r"(\d{4}-\d\d-\d\d)：如果(.+?)→(.+)", x)
        try: d = date.fromisoformat(m[1])
        except (TypeError, ValueError): err(f"觸發：格式要是「日期：如果… → …」：{x[:16]}…"); continue
        stop.append(d); acts.add(m[3].strip())
        if not TODAY < d <= date(2027, 4, 30): err(f"觸發：{d} 不在這一季")
        elif rest(d): err(f"觸發：{d} 是假日，那天沒有人會看")
        if not re.search(r"\d|沒有|還沒|不同意|不成立|發現|收到|取消|離開", m[2]) or re.search(VAGUE, x): err(f"觸發：{d} 那一條，到時候看不出有沒有發生")
    if L["觸發"] and (len(stop) < 2 or len(acts) < 2): err("觸發：至少兩條，而且導向不同的行動")
    if stop and min(stop) > K["C-02"]["due"]: err("觸發：第一次檢查晚於 2/12，721 號的日子已經過了")
    if (n := len(re.sub(r"\s", "", text))) > LIMIT: err(f"{n} 字，超過 {LIMIT:,} 字。一頁放不下")
    return bad, tip


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    fail = 0
    for a in sys.argv[1:]:
        bad, tip = check(Path(a)); fail += bool(bad)
        print(f"{Path(a).name}：" + (f"FAIL，{len(bad)} 個問題" if bad else "PASS")); [print(f"  ✗ {b}") for b in bad]; [print(f"  · {t}") for t in tip]
    sys.exit(1 if fail else 0)

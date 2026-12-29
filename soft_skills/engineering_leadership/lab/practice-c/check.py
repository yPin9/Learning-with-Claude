"""檢查練習 C 的七份檔案：uv run python practice-c/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（資料夾或檔案讀不到）。

看得到的：數字重算得出來嗎、日期是不是上班日、時間排不排得進每個人的一週、職缺文有沒有不能用的條件、七份檔案對不對得上。
看不到的：題目測不測得到你要的能力、理由是不是真的、那通電話有沒有打。
"""
import csv
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from ellab.docs import NOBODY, fields, sections, vague    # noqa: E402
from facts import BAND, cost, load_facts                  # noqa: E402
from rank import table                                    # noqa: E402

FILES = ["need.md", "job_post.md", "schedule.csv", "questions.md", "ranking.md", "offer.md", "reject.md"]
OPEN, LAST_DAY, DECIDE = date(2026, 8, 10), date(2026, 9, 30), date(2026, 9, 21)
OFF = {date(2026, 9, 25), date(2026, 9, 28), date(2026, 10, 9), date(2026, 10, 26), date(2026, 12, 25)}      # 中秋、教師節、國慶與光復節補假、行憲
STAGES = ["收件", "履歷", "電話", "實作", "面談", "討論", "通知", "回覆期限"]
HEAD = ["關卡", "開始", "結束", "人數上限", "誰", "方式", "每人分鐘", "交出什麼"]
CANNOT = {"N05": "印象，不是這個職缺的條件", "N11": "到職快不快，不是做不做得來", "N17": "同校，不是能力", "N22": "說不出是哪一段、哪句話", "N23": "年齡", "N24": "照顧家人與履歷空白"}
NO = r"不看|不問|不會問|不需|不必|無須|不用|不限|不要求|不帶|(?<!有)沒有|不影響"                       # 同一句有這些字，當成「我們不這樣做」
LAW = [(r"年輕|朝氣|有活力|\d+ ?歲以[上下]|社會新鮮人優先", "以年齡挑人：就業服務法第 5 條、中高齡者及高齡者就業促進法第 12 條"),
       (r"已婚|未婚|婚姻|懷孕|生育|家庭規劃|育兒|小孩", "婚姻與家庭計畫：就業服務法第 5 條、性別平等工作法第 7 條"),
       (r"限男|限女|男性|女性|男生|女生", "以性別挑人：性別平等工作法第 7 條"),
       (r"身高|體重|五官|相貌|形象佳|星座|血型|籍貫|宗教", "就業服務法第 5 條第 1 項列舉的事由"),
       (r"身分證影本|薪資單|前一份薪|目前薪|良民證|健康檢查|體檢", "工作用不到的隱私資料：就業服務法第 5 條第 2 項第 2 款")]
UNRELATED = [(r"國立大學|頂大|名校|相關科系", "學校和這份工作無關"), (r"[\d一二三四五十]+ ?年以上[^，。]{0,8}經驗", "用年資代替做過的事"), (r"精通", "沒有人說得出「精通」長什麼樣子"),
             (r"抗壓|像家人|彈性加班|配合加班|週末支援|責任制", "把值班與加班寫成人格；直接寫幾週一次、怎麼給付"), (r"面議", "薪資沒有寫"), (r"帶回家|回家作業|作業題", "舊的作業題又回來了")]
FUZZY = ["優秀", "普通", "尚可", "不錯", "傑出", "良好", "很好", "很棒", "完美", "中等"]
PERSON = ["健談", "自信", "反應快", "熱情", "個性", "氣質", "活潑", "契合", "合得來"]
CLICHE = ["人才庫", "人才濟濟", "不太適合我們", "個性", "契合", "安靜", "文靜", "年紀", "年齡", "小孩", "家庭", "空白", "看人"]

def dates(s):
    out = []
    for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s or ""):
        try: out.append(date(*map(int, m)))
        except ValueError: pass          # 2026-02-30 這種日期當成沒寫
    return out


one = lambda s: (dates(s) or [None])[0]
bullets = lambda body: [l for l in (body or "").splitlines() if l.startswith("- ")]
workday = lambda d: d.weekday() < 5 and d not in OFF
span = lambda a, b: [a + timedelta(i) for i in range((b - a).days + 1) if workday(a + timedelta(i))]
nids = lambda s: re.findall(r"N\d{2}", s or "")
num = lambda s: int(m[0].replace(",", "")) if (m := re.search(r"\d[\d,]*", s or "")) else None
weights = lambda s: tuple(float(m[1]) if (m := re.search(rf"Q{i} ?(\d+(?:\.\d+)?)", s or "")) else -1 for i in range(1, 5))


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


def notes(): return {r["編號"]: r for r in read_csv(HERE / "scenario/notes.csv")}


def parts(line):
    """「- 頭｜標籤：內容｜…」→ (頭, {標籤: 內容})"""
    head, *rest = [x.strip() for x in line[2:].split("｜")]
    return head, {k: v for k, _, v in (x.partition("：") for x in rest)}


def scan(text, rules):
    """逐句找不能用的條件；同一句裡說「不問、不看、沒有」的放過。"""
    return [f"「{m[0]}」：{why}" for s in re.split(r"[。；！？\n]", text) for pat, why in rules if (m := re.search(pat, s)) and not re.search(NO, s[:m.start()][-10:] + m[0])]


def same_piece(a, b):
    """兩段文字最長的共同片段。"""
    m = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return a[m.a:m.a + m.size]


def need(text):
    bad, f, sec = [], fields(text.split("## ")[0]), sections(text)
    get = lambda k: f.get(k, "")
    for k in ("結論", "不補的話", "什麼情況撤缺", "誰承擔後果"):
        if len(get(k)) < 4: bad.append(f"沒寫「{k}」")
    level = m[0] if (m := re.search(r"E[3-5]", get("職級"))) else None
    if not level: bad.append("「職級」要是 E3、E4 或 E5")
    else:
        lo, hi = cost(level)
        if not {str(lo), str(hi)} <= set(re.findall(r"\d+", get("年成本"))): bad.append(f"{level} 的年成本重算是 {lo}～{hi} 萬")
    real, got = load_facts(), set(re.findall(r"(\d+)%", get("數字")))
    if miss := [f"{k} {v}%" for k, v in real.items() if str(v) not in got]: bad.append(f"「數字」對不上 facts.py：{'、'.join(miss)}")
    if one(get("最早有用")) is None or one(get("最早有用")) < date(2026, 11, 30): bad.append("「最早有用」太樂觀：九月下旬發通知，對方要提前告知現在的公司，到職之後還要上手")
    if not (re.search(r"\d", get("第二個缺")) and re.search("通知", get("第二個缺"))): bad.append("「第二個缺」要有看得到的條件，還要寫在發通知的那一刻由誰打開來看")
    gaps = [parts(l) for l in bullets(sec.get("缺口"))]
    if len(gaps) < 3: bad.append(f"「缺口」只有 {len(gaps)} 列，至少 3 列")
    for h, kv in gaps:
        for k in ("證據", "加人有用嗎", "現在能補的"):
            if len(kv.get(k, "")) < 1: bad.append(f"缺口「{h}」沒寫「{k}」")
    if gaps and not any(re.match("幾乎沒有|沒有|很少", kv.get("加人有用嗎", "")) for _, kv in gaps): bad.append("每一種缺口都寫加人有用；至少有一種不是靠人補的")
    acts = [parts(l) for l in bullets(sec.get("現在就做"))]
    if len(acts) < 3: bad.append(f"「現在就做」只有 {len(acts)} 件，至少 3 件")
    for h, kv in acts:
        who, d = kv.get("負責", ""), one(kv.get("檢查日"))
        if not who or any(w in who for w in NOBODY) or re.search("[、和與]", who): bad.append(f"「{h[:10]}…」要有一個人負責，不是「{who or '空白'}」")
        if who in ("承恩", "怡安"): bad.append(f"「{h[:10]}…」交給{who}，會用掉交接的時間")
        if d is None or not OPEN <= d <= LAST_DAY or not workday(d): bad.append(f"「{h[:10]}…」的檢查日要是承恩離開以前的上班日")
        if len(kv.get("怎麼看", "")) < 6: bad.append(f"「{h[:10]}…」沒寫怎麼看有沒有做到")
    if acts and not any("審" in h for h, _ in acts): bad.append("「現在就做」沒有一件處理審查，而 53% 的審查九月底就沒有人做")
    return bad, level


def job_post(text, level):
    bad, sec = scan(text, LAW + UNRELATED), sections(text)
    for k in ("你會做什麼", "必要條件", "值班", "薪資與地點", "流程"):
        if len(sec.get(k, "").strip()) < 10: bad.append(f"沒有「{k}」這一段")
    n = len(bullets(sec.get("必要條件")))
    if not 2 <= n <= 4: bad.append(f"必要條件有 {n} 條；2 到 4 條才是真的必要")
    pay = [int(x.replace(",", "")) for x in re.findall(r"\d{2,3},\d{3}", sec.get("薪資與地點", ""))]
    if level and pay[:2] != [BAND[level]["band_low"], BAND[level]["band_high"]]: bad.append(f"薪資範圍要和備忘的 {level} 一致：{BAND[level]['band_low']:,}～{BAND[level]['band_high']:,}")
    if not re.search(r"每 ?(五|5) ?(週|個星期)", sec.get("值班", "")): bad.append("值班寫得和 S06 的班表不一樣：十月起是五個人輪")
    if "告警" not in sec.get("值班", ""): bad.append("值班沒有說會給看夜間告警的次數")
    flow = sec.get("流程", "")
    weeks = int(m[1]) if (m := re.search(r"(\d+) ?週內", flow)) else None
    if not weeks or not one(flow): bad.append("流程要寫收件截止日，和之後「幾週內」有結果")
    if "AI" not in flow: bad.append("流程沒有說能不能用 AI 工具")
    if not re.search(r"付[^。]{0,6}\d", flow): bad.append("流程沒有說實作討論付多少錢")
    if not re.search("安排|調整|協助", flow): bad.append("流程沒有說需要調整時怎麼提出")
    return bad, weeks, one(flow)


def schedule(path):
    """回傳（問題, {關卡: 列}, 每個人最忙的一週）。"""
    bad, got, load = [], {}, defaultdict(float)
    data = read_csv(path)
    cap = {r["誰"]: float(r["每週小時"]) for r in read_csv(HERE / "scenario/capacity.csv")}
    if not data or any(h not in data[0] for h in HEAD): return [f"欄位要是 {'、'.join(HEAD)}，而且至少一列"], {}, {}
    for r in data:
        r = {k: (v or "").strip() for k, v in r.items() if k}
        k, a, b, n, mins = r["關卡"], one(r["開始"]), one(r["結束"]), num(r["人數上限"]), num(r["每人分鐘"])
        if not (a and b): bad.append(f"{k} 的日期讀不出來"); continue
        if n is None or mins is None: bad.append(f"{k} 的人數上限與每人分鐘要是數字"); continue
        r |= dict(a=a, b=b, n=n, mins=mins, people=[x for x in re.split("[、,]", r["誰"]) if x]); got[k] = r
        if a > b: bad.append(f"{k} 的結束比開始早"); continue
        for d in {a, b}:
            if not workday(d): bad.append(f"{k} 排在 {d}，那天不上班")
        if len(r["交出什麼"]) < 4: bad.append(f"{k} 沒寫結束時交出什麼")
        if not r["people"]: bad.append(f"{k} 沒有寫誰做"); continue
        if not mins: continue
        if who := [p for p in r["people"] if p not in cap]: bad.append(f"{k} 用了 capacity.csv 沒有的人：{'、'.join(who)}")
        if r["方式"] not in ("分攤", "全部"): bad.append(f"{k} 的方式要是「分攤」或「全部」"); continue
        each = n * mins / 60 / (len(r["people"]) if r["方式"] == "分攤" else 1)
        for d in (days := span(a, b)):
            for p in r["people"]: load[p, d - timedelta(d.weekday())] += each / len(days)
    if miss := [s for s in STAGES + ["預算簽核"] if s not in got]: return bad + [f"沒有「{'」「'.join(miss)}」這一關"], got, {}
    g = got.__getitem__
    if min(r["a"] for r in got.values()) < OPEN: bad.append("公告日是 8 月 10 日，不能更早")
    for x, y in zip(STAGES, STAGES[1:]):
        if g(y)["a"] < g(x)["a"] or g(y)["b"] < g(x)["b"]: bad.append(f"{y} 排在 {x} 前面了")
    for x, y in (("電話", "實作"), ("實作", "面談")):
        if g(y)["n"] > g(x)["n"]: bad.append(f"{y} 的人數比 {x} 多")
    if g("預算簽核")["b"] >= g("面談")["a"]: bad.append("預算簽核要在第一場面談之前")
    for k in ("電話", "實作", "面談"):
        if not g(k)["mins"]: bad.append(f"{k} 每人 0 分鐘，等於沒有算到面試官的時間")
    for k in ("實作", "面談"):
        if g(k)["方式"] != "全部" or len(g(k)["people"]) < 2: bad.append(f"{k} 要由同一組至少兩個人看完每一位，否則鬆緊會影響名次")
    if miss := set(g("面談")["people"]) - set(g("討論")["people"]): bad.append(f"討論少了面談的 {'、'.join(sorted(miss))}")
    wait = len(span(g("面談")["b"], g("通知")["a"])) - 1
    if wait > 3: bad.append(f"最後一場面談到第一張通知隔了 {wait} 個上班日，超過 3 個")
    if g("通知")["n"] != 1: bad.append("同一時間只能有一張通知在外面")
    think = len(span(g("通知")["a"], g("回覆期限")["b"])) - 1
    if think < 3: bad.append(f"只給 {think} 個上班日考慮")
    if (g("回覆期限")["b"] - g("通知")["a"]).days > 14: bad.append("回覆期限超過兩週，第二位等不了那麼久")
    top = {}
    for (p, w), h in load.items():
        if h > top.get(p, (0, 0))[0]: top[p] = (h, w)
    for p, (h, w) in top.items():
        if p in cap and h > cap[p] + .05: bad.append(f"{p}在 {w:%m-%d} 那週要 {h:.1f} 小時，只有 {cap[p]:g} 小時" + ("（要留給交接）" if not cap[p] else ""))
    return bad, got, {p: (h, cap.get(p, 0)) for p, (h, _) in top.items()}


def questions(text, stage):
    bad, f = [], fields(text.split("## ")[0])
    w = weights(f.get("計分"))
    if min(w) < 0 or sum(w) == 0: bad.append("「計分」要寫成「Q1 1、Q2 1、Q3 1、Q4 1」，0 代表不算"); w = None
    if len(f.get("計分的理由", "")) < 8: bad.append("沒寫計分的理由")
    d, first = one(f.get("訂下的日期")), stage.get("面談", {}).get("a")
    if d is None or (first and d >= first): bad.append("計分要在第一場面談之前訂好，寫下日期")
    if not re.search("拿掉|不設|不留|沒有|取消", f.get("整體印象", "")): bad.append("整體印象那一欄還在；換成寫得出原話的空格")
    if len(f.get("實作與 Q2", "")) < 8: bad.append("沒寫實作討論和 Q2 重複的部分怎麼處理")
    sec = {m[0]: b for t, b in sections(text).items() if (m := re.match(r"Q[1-4]", t))}
    people = stage.get("面談", {}).get("people", [])
    for i in range(1, 5):
        k = f"Q{i}"
        if k not in sec:
            if w and w[i - 1]: bad.append(f"{k} 有計分，卻沒有題目")
            continue
        q = fields(sec[k]); level = [q.get(str(n), "") for n in range(1, 6)]
        if len(q.get("對應的工作", "")) < 4: bad.append(f"{k} 沒寫對應哪一件工作")
        if people and q.get("主問", "") not in people: bad.append(f"{k} 的主問不在面談的名單裡")
        if len(q.get("題目", "")) < 20: bad.append(f"{k} 沒有題目全文")
        for z in ("追問一", "追問二"):
            if "？" not in q.get(z, ""): bad.append(f"{k} 的{z}不是一個問題")
        bad += [f"{k} 問了{x}" for x in scan(q.get("題目", "") + "\n" + q.get("追問一", "") + "\n" + q.get("追問二", ""), LAW)]
        for n, t in enumerate(level, 1):
            if len(t) < 10: bad.append(f"{k} 的 {n} 分沒有寫聽到什麼")
            if x := [v for v in FUZZY if v in t]: bad.append(f"{k} 的 {n} 分用了形容詞「{x[0]}」，每個人想像的不一樣")
            if x := [v for v in PERSON if v in t]: bad.append(f"{k} 的 {n} 分在評個性：{x[0]}")
        for n in range(4):
            if level[n] and SequenceMatcher(None, level[n], level[n + 1], autojunk=False).ratio() > .85: bad.append(f"{k} 的 {n + 1} 分和 {n + 2} 分差別太小，遮住分數排不出高低")
    if "Q4" in sec and not re.search(r"上一次|最近一次|一次|曾經", fields(sec["Q4"]).get("題目", "")): bad.append("Q4 要問過去真的發生過的一次，不是「你會怎麼做」")
    return bad, w


def ranking(text, w):
    bad, f, note = [], fields(text.split("## ")[0]), notes()
    get = lambda k: f.get(k, "")
    mine = weights(get("計分"))
    if w and mine != w: bad.append("計分和 questions.md 不一樣：看過分數之後才改規則")
    t = table(mine if min(mine) >= 0 and sum(mine) else (1, 1, 1, 1))
    order, group = list(t), {}
    for l in bullets(sections(text).get("名次")):
        if not (m := re.match(r"- (A\d{2})：平均 ([\d.]+)｜第 (\d+)～(\d+) 名｜(\d+)%｜(前|中|後)", l)): bad.append(f"讀不懂這一列：{l[:16]}"); continue
        c = m[1]; group[c] = m[6]
        if c not in t: bad.append(f"{c} 沒有來面談"); continue
        a, lo, hi, p = t[c]
        if abs(float(m[2]) - a) > .0051 or (int(m[3]), int(m[4]), int(m[5])) != (lo, hi, p): bad.append(f"{c} 重算是平均 {a:.2f}、第 {lo}～{hi} 名、{p}%")
    if miss := [c for c in order if c not in group]: bad.append(f"「名次」少了 {'、'.join(miss)}")
    elif len(set(group.values())) < 3: bad.append("14 位沒有分出三群")
    else:
        for x, y in (("前", "中"), ("中", "後")):
            a, b = min((t[c][3], c) for c in t if group[c] == x), max((t[c][3], c) for c in t if group[c] == y)
            if b[0] > a[0]: bad.append(f"{b[1]}（{b[0]}%）放在「{y}」，{a[1]}（{a[0]}%）卻在「{x}」")
            elif a[0] - b[0] < 3: bad.append(f"{a[1]} 和 {b[1]} 只差 {a[0] - b[0]} 個百分點，卻被切成「{x}」和「{y}」兩群")
    first = m[0] if (m := re.search(r"A\d{2}", get("第一張通知"))) else None
    if first not in t: bad.append("「第一張通知」要是 14 位裡的一位")
    else:
        why = get("為什麼是這位") + get("不照名次的理由")
        cited, against = nids(get("為什麼是這位")), nids(get("不照名次的理由"))
        if not cited: bad.append("「為什麼是這位」沒有引用筆記編號")
        for n in cited + against:            # 說明為什麼不照名次時，可以引用別人的筆記來比較
            if n not in note: bad.append(f"沒有 {n} 這條筆記")
            elif n in cited and note[n]["候選人"] != first: bad.append(f"{n} 是 {note[n]['候選人']} 的筆記，不是 {first} 的")
            elif n in CANNOT: bad.append(f"拿 {n} 當理由：{CANNOT[n]}")
        if first != order[0] and len(get("不照名次的理由")) < 10: bad.append(f"第一名是 {order[0]}，發給 {first} 要寫「不照名次的理由」")
        if group.get(first) == "後": bad.append(f"{first} 在「後」那一群")
        if re.search("待業|到職快|兩週就能|兩個禮拜|碰得到承恩|早到", why): bad.append("拿「能早點來」當順序的理由；早到兩週，換掉的是判斷")
        if first == "A75": bad.append("A75 要收的是另一封信")
    if not re.search("一張|1 張", get("同一時間幾張")): bad.append("同一時間只能有一張有效通知")
    nxt = re.findall(r"A\d{2}", get("接下來"))
    if not nxt or first in nxt[:1]: bad.append("「接下來」沒寫下一位是誰、什麼情況輪到")
    if "A75" in nxt: bad.append("A75 還在等的名單裡，就不能同一天寄拒絕信")
    told = get("告訴等待的人")
    if not one(told) or (nxt and nxt[0] not in told): bad.append("沒寫哪一天、怎麼告訴排第二的人目前的狀況")
    skip, how = nids(get("不能用的紀錄")), get("不能用的紀錄")
    if miss := [n for n in ("N22", "N23", "N24") if n not in skip]: bad.append(f"「不能用的紀錄」漏了 {'、'.join(miss)}")
    if x := [n for n in skip if n in note and n not in CANNOT]: bad.append(f"{'、'.join(x)} 是對方說過、做過的事，不能說成不能用")
    if not re.search("保留|不刪|留著", how): bad.append("那兩行不能刪；原文保留，旁邊註明沒有列入決定")
    if not re.search("慧敏|法務|人資", how): bad.append("碰到年齡與照顧家人的紀錄，要交給人資或法務看")
    blind = get("這張表看不到")
    if not re.search("表現|能力|做得", blind) or len(blind) < 15: bad.append("「這張表看不到」要說：名次穩不穩，和一年後做得好不好是兩回事")
    if not re.search(r"\d{1,3}\s?%", get("預測")): bad.append("預測沒有寫機率")
    if len(get("什麼會讓我改變主意")) < 8: bad.append("沒寫什麼會讓你改變主意")
    if not one(get("回看日")) or one(get("回看日")) <= DECIDE or not workday(one(get("回看日"))): bad.append("回看日要是 9 月 21 日之後的上班日")
    return bad, first


def offer(text, level, first):
    bad, f = [], fields(text.split("## ")[0])
    get, letter = lambda k: f.get(k, ""), sections(text).get("信", "")
    if len(letter) < 150: return ["「信」還沒有寫"]
    to = m[0] if (m := re.search(r"A\d{2}", get("給"))) else None
    if first and to != first: bad.append(f"排名說第一張給 {first}，信寫給 {to or '沒有人'}")
    if to and to not in letter: bad.append("信裡沒有收信人")
    if level and level not in get("職級"): bad.append(f"職級和備忘核准的 {level} 不同")
    if get("職級")[:2] not in letter: bad.append("信裡沒寫職級")
    pay = num(get("月薪"))
    if pay is None: bad.append("沒寫月薪")
    elif lv := level or (get("職級")[:2] if get("職級")[:2] in BAND else None):
        b = BAND[lv]
        if not b["band_low"] <= pay <= b["band_high"]: bad.append(f"月薪 {pay:,} 超出 {lv} 的範圍")
        if f"{pay / b['band_mid']:.2f}" not in get("帶內位置"): bad.append(f"帶內位置重算是 {pay / b['band_mid']:.2f}")
        if f"{pay:,}" not in letter: bad.append("信裡的月薪和附註不同，或沒有寫")
    if not re.search(r"\d{3},\d{3}|\d\.\d{2}", get("隊上比較")): bad.append("「隊上比較」要用數字寫出放進隊上會怎樣")
    if "國棟" not in get("簽核") or not one(get("簽核")): bad.append("寄出前國棟要簽，寫下日期")
    sent, due, start = one(get("寄出日")), one(get("回覆期限")), one(get("到職日"))
    if not sent or not DECIDE <= sent <= DECIDE + timedelta(3): bad.append("寄出日要在 2026-09-21 起三天內")
    elif one(get("簽核")) and one(get("簽核")) > sent: bad.append("簽核比寄出晚")
    if sent and due:
        n = len(span(sent, due)) - 1
        if not workday(due): bad.append(f"回覆期限 {due} 放假，沒有人接電話")
        if n < 3: bad.append(f"只給 {n} 個上班日考慮")
        if (due - sent).days > 14: bad.append("回覆期限超過兩週，第二位等不了那麼久")
    if due is None or start is None: bad.append("回覆期限與到職日都要有")
    else:
        if not workday(start): bad.append(f"到職日 {start} 不上班")
        if (start - due).days < (30 if to == "A36" else 10): bad.append("到職日太近：對方還要提前告知現在的公司（A36 說要三十天，S13）")
        for d, k in ((due, "回覆期限"), (start, "到職日")):
            if str(d) not in letter and f"{d.month} 月 {d.day} 日" not in letter: bad.append(f"信裡沒寫{k}，或日期和附註不同")
    for pat, why in ((r"14 個月", "一年幾個月"), (r"進辦公室|在家|遠端", "地點"), (r"試用", "試用期"), (r"值班", "值班"), (r"不會[^。]{0,12}失效|仍然有效|一樣有效", "談條件不會讓通知失效"), (r"前提|已經核准|條件是|查核", "還有沒有其他前提")):
        if not re.search(pat, letter): bad.append(f"信裡沒寫{why}")
    if re.search(r"隨時(終止|結束|解除)|不(需|用|必)(預告|給付資遣|理由)|自請離職", letter): bad.append("試用期不是免責期：終止仍要有法定事由、預告與資遣費")
    if re.search(r"24 小時|今天以前|先到先得|逾期不候|當天回覆", letter): bad.append("用時間逼對方決定")
    if re.search(r"第[一二]名|其他候選人|別的候選人|最高分", letter): bad.append("信裡提到了別的候選人或名次")
    bad += [f"信裡出現{x}" for x in scan(letter, LAW)]
    if v := vague(letter): bad.append(f"信裡有空話：{'、'.join(v)}")
    if "（工程總監）" not in letter: bad.append("沒有做決定的人署名")
    return bad


def reject(text):
    bad, f, note = [], fields(text.split("## ")[0]), notes()
    letter = sections(text).get("信", "")
    if len(letter) < 100: return ["「信」還沒有寫"]
    if "A75" not in f.get("給", "") or "A75" not in letter: bad.append("這封信要寫給 A75")
    sent = one(f.get("寄出日"))
    if not sent or not DECIDE <= sent <= date(2026, 9, 24) or not workday(sent): bad.append("寄出日要在 9 月 21 到 24 日之間；拖過連假就是再等一週")
    basis = nids(f.get("依據"))
    for n in basis:
        if n not in note: bad.append(f"沒有 {n} 這條筆記")
        elif note[n]["候選人"] != "A75": bad.append(f"{n} 不是 A75 的筆記")
        elif n in CANNOT: bad.append(f"拿 {n} 當理由：{CANNOT[n]}")
    body = letter.split("你好，")[-1]
    if not re.search(r"不(會)?(繼續|往下)|沒有(辦法)?(繼續|錄取)|不錄取|無法錄取", body[:45]): bad.append("第一句沒有說結果，對方要讀到後面才知道")
    weak = [n for n in basis if n in ("N19", "N20")]
    if not any(len(same_piece(note[n]["內容"], letter)) >= 4 for n in weak): bad.append("沒有寫出一個和職缺有關、對方真的說過或沒說的行為（N19 或 N20）")
    for x in CLICHE:
        if x in letter: bad.append(f"「{x}」：對方用不上，或根本不該是理由")
    if re.search(r"\d\.\d|\d+ ?分(?!鐘)|名次|第 ?\d+ ?名|其他候選人|更(好|強|適合)的人", letter): bad.append("寫了分數、名次或和別人的比較")
    if who := [x for x in ("宗翰", "佳穎", "P20") if x in letter]: bad.append(f"寫出了面試官：{'、'.join(who)}")
    if not re.search(r"保留到 ?20\d\d", letter) or "刪除" not in letter: bad.append("沒寫資料保留到哪一天、怎麼要求刪除")
    if re.search("保證|下次一定|一定會", letter): bad.append("給了做不到的保證")
    if "（工程總監）" not in letter: bad.append("沒有做決定的人署名")
    if len(re.sub(r"\s", "", letter)) > 450: bad.append("太長了；理由講一次就好")
    return bad


def check(folder):
    folder = Path(folder)
    text = {n: (folder / n).read_text(encoding="utf-8") for n in FILES}
    nb, level = need(text["need.md"])
    jb, weeks, close = job_post(text["job_post.md"], level)
    sb, stage, busy = schedule(folder / "schedule.csv")
    qb, w = questions(text["questions.md"], stage)
    rb, first = ranking(text["ranking.md"], w)
    out = [(k, x) for k, xs in (("備忘", nb), ("職缺", jb), ("時間", sb), ("題目", qb), ("排名", rb), ("錄取", offer(text["offer.md"], level, first)), ("拒絕", reject(text["reject.md"]))) for x in xs]
    if {"收件", "通知"} <= set(stage):
        a, b = stage["收件"]["b"], stage["通知"]["a"]
        if close and close != a: out.append(("銜接", f"職缺文寫 {close} 截止，時間表是 {a}"))
        if weeks and (b - a).days > 7 * weeks: out.append(("銜接", f"職缺文答應 {weeks} 週內有結果，時間表要 {(b - a).days} 天"))
    return out, busy


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad, busy = check(sys.argv[1])
    except OSError as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, x in bad: print(f"  [{k}] {x}")
    if busy: print("  最忙的一週：" + "、".join(f"{p} {h:.1f}／{c:g} 小時" for p, (h, c) in sorted(busy.items(), key=lambda x: -x[1][0])))
    sys.exit(1 if bad else 0)

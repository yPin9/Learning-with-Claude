"""檢查 Final 的六件交付物：uv run python final/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（檔案讀不到，或版本表算不出來）。

看得到：編號鏈接不接得上；人數、現金、月數、人日重算得出來嗎；誰先知道；日期與法規門檻。
看不到：判斷對不對、話有沒有真的去說、理由是不是抄來的。通過不等於合法，也不是法律意見。
"""
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from versions import BURN, CUT, HERE, TEAMS, W, load, total                    # noqa: F401
from figures import BOARD, END, STAFF, TODAY, caps, values, workday
from coverage import HOLD, check as cover, read as table                       # noqa: E402  ch42
from gate import NEED as GATE, check as gate                                   # noqa: E402  ch38
from plan import read                                                          # noqa: E402  practice-e
import strategy_check                                                          # noqa: E402  ch30
from ellab.docs import fields, sections, vague                                 # noqa: E402
from tools.decision_check import check as decision_check                       # noqa: E402

FILES = ["1-signals.csv", "2-org.csv", "2-teams.csv", "2-succession.csv", "3-strategy.md", "4-plan.csv", "4-plan.md", "4-reduction.md", "5-comms.csv", "5-messages.md", "6-decisions.md"]
COLS = {"1-signals.csv": ["id", "signal", "kind", "source", "date", "missing"], "2-org.csv": ["id", "kind", "decision", "because", "affected", "start", "stop_date", "stop_if", "owner"],
        "2-teams.csv": ["team", "manager", "now", "june", "why"], "2-succession.csv": ["position", "name", "step", "proof", "proof_on", "next", "due"], "5-comms.csv": ["id", "when", "who", "by", "how", "about"]}
BOSS = {"派車隊": "宗翰", "司機隊": "文傑", "溫控隊": "詩涵", "帳務隊": "家豪", "平台隊": "志偉"}
PLATFORM = ["P31", "P32", "P33", "P34", "P37", "P39"]
ENG = r"P\d{2}|宗翰|佳穎|俊傑|書豪|怡安|美玲|冠廷"
WHO = ENG + r"|你|我|振宇|文傑|詩涵|家豪|志偉|雅雯|國棟|品妤|柏翰|慧敏|[車機控務台]隊|同事|主管|客戶|客服|勞方代表|值班"
EMPTY = r"^(無|沒有|不用|不知道|再看|再說|待定|之後再說|視情況|沒有人|大家|公司|工程部|團隊|同上|全體)[。．]?$"
LONE = r"權重|韌體|費率|資料庫"                                              # 只有一個人會的四塊：寫出來就等於點名
COLNAME = {"現金": r"6/30 現金 ?([\d,]+) ?萬", "流出": r"七月起每月流出 ?([\d,]+) ?萬", "月數": r"撐 ?([\d.]+) ?個月", "還差": r"離 24 個月一年還差 ?([\d,]+) ?萬",
           "確定": r"不確定的都沒發生 ?([\d.]+) ?個月", "年底": r"12/31 現金 ?(-?[\d,]+) ?萬", "人數": r"六月底工程 ?(\d+) ?人", "人日": r"人日 ?(\d+)"}
PROMISE = r"(絕對|保證|一定)[^，。；\n]{0,4}不(會|再)?[^，。；\n]{0,4}(裁|走人|動到人)|就這一次|不會有下一[輪次]"
JARGON = ["Kubernetes", "Kafka", "DORA", "技術債", "前置時間", "變更", "API", "重構", "微服務", "backlog"]

ids = lambda s, k: set(re.findall(rf"\b{k}\d+\b", s or ""))
num = lambda s: float(s.replace(",", ""))
part = lambda text, k: next((v for t, v in sections(text).items() if t.startswith(k)), "")
workdays = lambda a, b: sum(workday(a + timedelta(i)) for i in range(1, (b - a).days + 1))


def one(s):
    for m in re.findall(r"\d{4}-\d{2}-\d{2}", s or ""):
        try: return date.fromisoformat(m)
        except ValueError: pass
    return None


def need(f, names, add, tag=""):
    for n in names:
        if not f.get(n): add(f"{tag}缺「{n}」")
        elif re.match(EMPTY, f[n]): add(f"{tag}「{n}」只寫了「{f[n]}」")


def words(text, add):
    """數字編號、現金的日期。六件都查。"""
    v = values()
    for code, x in re.findall(r"\b(F\d{2})＝(-?[\d,]+(?:\.\d+)?)", text):
        if code not in v: add(f"沒有 {code} 這個編號"); continue
        d = len(x.split(".")[1]) if "." in x else 0
        if abs(round(v[code], d) - num(x)) > 1e-9: add(f"{code} 重算是 {v[code]:,.{d}f}，不是 {x}")
    for l in text.splitlines():
        cs = re.split(r"[。；]", l)
        for i, c in enumerate(cs):
            if re.search(r"(還差|缺口|現金(剩|是|有)?)[^，]{0,8}\d[\d,]* ?萬", c) and not re.search(r"\d+/\d+|\d+ ?月 ?\d+ ?日|月底|年底|F0[1-7]", "；".join(cs[max(0, i - 1):i + 2])): add(f"「{c.strip(' -')[:22]}」沒寫是哪一天的現金")


def signals(rs, letters, add):
    seen = {}
    for r in rs:
        i, k, d = r["id"], r["kind"], one(r["date"])
        if not re.fullmatch(r"S\d{2}", i) or i in seen: add(f"{i or '空白'}：編號要是 S01、S02，不能重複")
        seen[i] = r
        if len(r["signal"]) < 8: add(f"{i} 沒寫看到什麼")
        if k not in ("事實", "說法", "不知道"): add(f"{i} 的種類「{k}」不收；用 事實／說法／不知道")
        src = ids(r["source"], "L") | ids(r["source"], "F")
        if not src and not re.search(r"Ch \d+", r["source"]): add(f"{i} 的來源沒有編號（L、F 或 Ch）")
        for x in sorted(src):
            if x[0] == "L" and x not in letters or x[0] == "F" and x not in values(): add(f"{i} 的來源 {x} 不存在")
        if not d: add(f"{i} 沒有日期")
        elif k == "不知道" and not TODAY < d <= END: add(f"{i} 還不知道，要寫哪天會知道（4/8～7/2）")
        elif k in ("事實", "說法") and d > TODAY: add(f"{i} 是{k}，日期卻在今天之後")
        if not re.search(WHO, r["missing"]): add(f"{i} 沒寫漏了誰、該去問誰")
        if k == "事實" and re.search(r"七成|會簽|大家都在用", r["signal"]): add(f"{i} 是別人的說法，不是事實（{r['source']}）")
    n = Counter(r["kind"] for r in rs)
    if len(rs) < 8: add(f"只有 {len(rs)} 條訊號，至少 8 條")
    for k in ("說法", "不知道"):
        if n[k] < 2: add(f"「{k}」只有 {n[k]} 條，至少兩條")
    return set(seen)


def org(rs, sig, rec, items, add):
    kinds, out = Counter(r["kind"] for r in rs), {}
    for k, why in (("編組", "不動也是一個決定"), ("主管", "志偉的位子"), ("接班", "先推哪兩格"), ("決策權", "誰可以決定什麼"), ("職缺", "文傑等 P14 的答案")):
        if not kinds[k]: add(f"沒有「{k}」這一類：{why}")
    for r in rs:
        i, a, b = r["id"], one(r["start"]), one(r["stop_date"])
        if not re.fullmatch(r"O\d+", i) or i in out: add(f"{i or '空白'}：編號要是 O1、O2，不能重複")
        out[i] = r
        if r["kind"] not in ("編組", "主管", "接班", "決策權", "職缺"): add(f"{i} 的種類「{r['kind']}」不收")
        if len(r["decision"]) < 8: add(f"{i} 沒寫決定什麼")
        if not (s := ids(r["because"], "S")): add(f"{i} 沒有接回任何訊號")
        for x in sorted(s - sig): add(f"{i} 引用的 {x} 不存在")
        if not re.search(WHO, r["affected"]): add(f"{i} 沒寫影響到誰")
        if not a or not TODAY <= a <= END: add(f"{i} 的開始日要在 4/7～7/2")
        if not b or (a and b <= a) or b > END: add(f"{i} 的停損日要在開始之後、7/2 以前")
        if not re.search(r"\d|[一二兩三四五六]", r["stop_if"]): add(f"{i} 的停損條件沒有數字")
        if len(re.findall(WHO, r["owner"])) != 1: add(f"{i} 的擁有人要剛好一位")
    if boss := next((r for r in rs if r["kind"] == "主管"), None):
        if one(boss["start"]) and one(boss["start"]) > date(2027, 6, 30) or "H44" in {r["id"] for r in rec}: add("志偉說不要拖過六月（L6）；要改，先寫一筆你跟志偉重談過的訊號，再自己加一個項目")
    return out


def teams(rs, rec, items, plans, add):
    now = Counter(p["team"] for p in STAFF); ic, bosses, got = 0, set(), {r["team"]: r for r in rs}
    if miss := [t for t in TEAMS if t not in got]: add(f"少了 {'、'.join(miss)}")
    for r in rs:
        t, m = r["team"], r["manager"].split("（")[0]
        try: a, b = int(r["now"]), int(r["june"])
        except ValueError: add(f"{t} 的人數不是整數"); continue
        ic += b
        if t == "未定":
            if CUT not in {x["id"] for x in rec} or b >= 0: add("「未定」只給裁減用，六月欄寫負的人數")
            continue
        if t not in TEAMS: add(f"沒有「{t}」這一隊；裁減還不知道哪一隊就寫「未定」"); continue
        if a != now[t]: add(f"{t} 現在是 {now[t]} 位工程師，不是 {a}")
        if not re.search(WHO, m): add(f"{t} 沒寫主管")
        if m != "你": bosses.add(m)
        if a != b and not (ids(r["why"], "O") | ids(r["why"], "H")): add(f"{t} 從 {a} 變 {b}，沒寫是哪一個 O 或 H 造成的")
        if m != BOSS[t] and not ids(r["why"], "O"): add(f"{t} 換了主管，沒寫是哪一個 O")
    if CUT in {x["id"] for x in rec} and "未定" not in got: add("建議版有裁減，編組表要有「未定」那一列；現在寫出哪一隊，就看得出是誰")
    want = total([items[r["id"]] for r in rec])["人數"]
    if ic + len(bosses) + 2 != want: add(f"編組表加起來 {ic + len(bosses) + 2} 人（工程師 {ic}、主管 {len(bosses)}、你和振宇），版本表算出來是 {want} 人")
    return got


def strategy(text, sig, orgs, plans, rec, items, add):
    strategy_check.evidence = lambda: {"E" + s[1:]: "" for s in sig}                       # 訊號編號當成 Ch 30 的證據編號
    for b in strategy_check.check(re.sub(r"\bS(\d\d)\b", r"E\1", text)): add(re.sub(r"\bE(\d\d)\b", r"S\1", b))
    s, end = sections(text), one(part(text, "失效日"))
    if end and not END < end <= date(2027, 12, 31): add(f"失效日 {end}：要在 7/2 之後、年底以前")
    if (n := len(re.sub(r"\s", "", text))) > 1500: add(f"{n} 個字，不是一頁了（上限 1,500）")
    rules = dict(re.findall(r"(?ms)^### (G\d+)[^\n]*\n(.*?)(?=^### |\Z)", s.get("方針", "")))
    used = lambda rs, g: {r["id"] for r in rs if g in ids(r["serves"], "[GO]")}
    for g, body in rules.items():
        mine, real = ids(fields(body).get("項目", ""), "H"), used(rec, g)
        if not mine: add(f"{g} 沒寫「項目」：用版本表的哪幾列去做")
        elif mine != real: add(f"{g} 說要用 {'、'.join(sorted(mine))}，建議版替 {g} 排的是 {'、'.join(sorted(real)) or '零項'}")
    for p, rs in plans.items():
        for r in rs:
            for x in ids(r["serves"], "[GO]"):
                if x not in rules and x not in orgs: add(f"{p}版 {r['id']} 說替 {x} 做，前面沒有 {x}")
            if not ids(r["serves"], "[GO]") and r["serves"] != "營運": add(f"{p}版 {r['id']} 沒寫替哪一條方針（G）或組織決定（O）做；都不是就寫「營運」")
    for x, body in re.findall(r"(?m)^- (X\d+) (.+)$", s.get("放棄清單", "")):
        hs = ids(body.split("｜")[0], "H")
        if not hs and "不在價目表上" not in body: add(f"{x} 沒寫是哪一個項目；價目表沒有的，註明「不在價目表上」")
        for h in sorted(hs):
            if h not in items: add(f"{x} 的 {h} 不存在")
            if h in {r["id"] for r in rec}: add(f"{x} 說放棄 {h}，建議版卻排了")
    return set(rules)


def plan_rows(plans, items, cap, add):
    if len(plans) < 2: add("只有一個版本；董事會要至少兩個")
    if len({frozenset(r["id"] for r in rs) for rs in plans.values()}) < len(plans): add("有兩個版本的內容完全一樣")
    for p, rs in plans.items():
        got = [r["id"] for r in rs]; xs = [items[i] for i in got]; kinds = {x["kind"] for x in xs}
        if len(got) != len(set(got)): add(f"{p}版有項目重複列")
        for g in ("AI", "岬角", "平台主管"):
            if (n := sum(x["group"] == g for x in xs)) != 1: add(f"{p}版的「{g}」選了 {n} 項，要剛好一項")
        for t, n in total(xs)["各隊"].items():
            if n > cap[t]: add(f"{p}版要 {t}拿出 {n:.0f} 人日，四到六月只有 {cap[t]}")
        if "裁減" in kinds:
            if "停" not in kinds: add(f"{p}版要裁減，卻沒有停掉任何工作（H61～H63 或自己加）")
            if "加人" in kinds: add(f"{p}版一邊裁減一邊開新缺；先問離開的人能不能做那份工作（Ch 38）")
        for r in rs:
            who = r["who_bears"].strip()
            if len(who) < 6 or re.match(EMPTY, who) or not re.search(WHO, who): add(f"{p}版 {r['id']} 沒寫誰付代價（寫的是「{who}」）")
            if items[r["id"]]["kind"] in ("離職", "裁減") and (m := re.search(ENG, who)): add(f"{p}版 {r['id']} 寫了 {m[0]}：名字寫下去就會被當成名單")
        if len(rs) >= 6 and len({r["who_bears"] for r in rs}) * 2 < len(rs): add(f"{p}版的「誰付代價」多半是同一句")
    for i, x in items.items():
        if i[0] == "N" and not re.search(r"\d", x["note"]): add(f"{i} 的 note 沒寫數字是怎麼來的")


def memo(text, plans, items, pick, red, add):
    f = fields(text.split("\n## ")[0])
    need(f, ["日期", "我建議", "這一版最弱的地方", "現金口徑"], add)
    if f.get("我建議") and (pick not in plans or len(f["我建議"]) < 20): add("「我建議」用版本名稱開頭，再寫理由")
    if not (one(f.get("日期")) and TODAY <= one(f["日期"]) <= BOARD): add("日期要在 4/7～4/23 之間")
    if f.get("現金口徑") and not {"F05", "F06"} <= ids(f["現金口徑"], "F"): add("「現金口徑」要寫董事會用的那一天（F05、F06）")
    lines = dict(re.findall(r"(?m)^- (\S{1,4})：(6/30 現金.*)$", part(text, "各版的數字")))
    for p, rs in plans.items():
        if p not in lines: add(f"「各版的數字」沒有{p}版"); continue
        xs = [items[r["id"]] for r in rs]; t = dict(total(xs), 確定=total(xs, True)["月數"])
        for k, pat in COLNAME.items():
            m = re.search(r"(?:^|｜) ?" + pat, lines[p])
            if not m: add(f"{p}版沒寫「{k}」")
            elif abs(num(m[1]) - t[k]) > {"月數": .051, "確定": .051, "人數": 0}.get(k, 1.01): add(f"{p}版的「{k}」重算是 {t[k]:,.{1 if k in ('月數', '確定') else 0}f}，不是 {m[1]}")
    if (m := re.search(r"(撐得到|達到|回到|到得了) ?24 ?個月", text)) and all(total([items[r["id"]] for r in rs])["月數"] < 24 for rs in plans.values()) and not re.search(r"(不|沒|無法)[^，。]{0,4}$", text[:m.start()][-6:]): add(f"出現「{m[0]}」，沒有一版算得到")
    sw, ask, law = fields(part(text, "換版的條件")), fields(part(text, "剩下的缺口")), fields(part(text, "法規檢查"))
    need(sw, ["看哪個數字", "哪天看", "到多少就換成哪一版", "最晚哪天告訴誰"], add)
    a, b = one(sw.get("哪天看")), one(sw.get("最晚哪天告訴誰"))
    if sw.get("哪天看") and not (a and BOARD < a <= date(2027, 6, 30)): add("「哪天看」要在 4/24～6/30")
    if (t := sw.get("到多少就換成哪一版")) and not (re.search(r"\d", t) and any(p in t for p in plans if p != pick)): add("換版的條件要有數字，也要寫換成哪一版")
    if sw.get("最晚哪天告訴誰") and not (b and re.search(WHO, sw["最晚哪天告訴誰"])): add("「最晚哪天告訴誰」要有日期和人")
    elif a and b and not 0 <= (b - a).days <= 14: add("看完數字，兩週內要告訴人")
    need(ask, ["要董事會決定什麼", "找誰談、哪一天"], add)
    if t := ask.get("找誰談、哪一天"):
        if not one(t) or not re.search(r"雅雯|國棟|董事", t): add("「找誰談、哪一天」要有雅雯、國棟或董事，和日期")
    need(law, ["在職勞工人數", "60 日內離開人數", "大量解僱門檻", "渡口自訂的線", "條文", "查證日"], add)
    v = values(); got = re.findall(r"\d+", law.get("大量解僱門檻", ""))
    if law.get("在職勞工人數") and str(int(v["F12"])) not in law["在職勞工人數"]: add(f"在職勞工人數是 {v['F12']:.0f}")
    if law.get("大量解僱門檻") and not {str(int(v["F13"])), "20"} <= set(got): add(f"大量解僱門檻：60 日內超過 {v['F13']:.0f} 位，或單日超過 20 位")
    if law.get("渡口自訂的線") and str(int(v["F14"])) not in re.findall(r"\d+", law["渡口自訂的線"]): add(f"渡口自訂的線是 {v['F14']:.0f} 位")
    for p, rs in plans.items():
        n = -items[CUT]["people"] + int(fields(red)["其他部門人數"]) if CUT in {r["id"] for r in rs} else 0
        if law.get("60 日內離開人數") and not re.search(rf"{re.escape(p)} ?{n}(?!\d)", law["60 日內離開人數"]): add(f"「60 日內離開人數」的{p}版應該是 {n}")
    if law.get("條文") and not all(re.search(k, law["條文"]) for k in (r"11", r"16", r"大量解僱")): add("條文至少要有勞基法第 11、16 條和大量解僱勞工保護法")
    if law.get("查證日") and not one(law["查證日"]): add("查證日不是 YYYY-MM-DD")
    if "不是法律意見" not in text: add("沒寫「不是法律意見」")


def reduction(text, plans, items, pick, add):
    f, has = fields(text), [p for p, rs in plans.items() if CUT in {r["id"] for r in rs}]
    use = f.get("適用版本", "")
    if m := re.search(ENG + "|志偉|文傑|詩涵|家豪", text): add(f"出現「{m[0]}」。這一份不能有名字")
    if m := re.search(LONE + r"|那位|那一位(?!同事離開)|最資深的", text): add(f"出現「{m[0]}」：看得出是誰")
    if re.search(r"分批|拆成|分[兩二三]天|避開[^，。]{0,6}門檻|不(要)?碰到[^，。]{0,6}門檻", text): add("不要用拆日期或拆批的方式躲門檻；六位以上一律照 60 天、書面標準、先協商")
    if not has:
        if not use.startswith("沒有"): add("沒有一版有裁減，「適用版本」要寫「沒有」")
        need(f, ["要買什麼", "理由", "先試過的", "什麼情況會再談", "誰承擔後果"], add)
        if f.get("什麼情況會再談") and not (one(f["什麼情況會再談"]) and re.search(r"\d+ ?(萬|個月)", f["什麼情況會再談"])): add("「什麼情況會再談」要有日期和數字")
        return
    if set(re.findall(r"[甲乙丙]", use)) != set(has): add(f"「適用版本」寫「{use}」，版本表有裁減的是 {'、'.join(has)}")
    need(f, ["要買什麼"], add)
    for b in gate(text)[0]: add(b)
    n = -items[CUT]["people"] + int(f["其他部門人數"])
    if (t := f.get("60 日內離開人數")) and t != str(n): add(f"60 日內離開人數寫 {t}，工程加其他部門是 {n}")
    if (t := f.get("在職勞工人數")) and t != f"{values()['F12']:.0f}": add(f"在職勞工人數是 {values()['F12']:.0f}，不是 {t}")
    if (d := one(f.get("計畫書送出日"))) and d <= BOARD: add("計畫書送出日在董事會看到方案（4/23）以前")
    for k in ("計畫書送出日", "告知日", "最後工作日", "資遣通報日"):
        if (d := one(f.get(k))) and not workday(d): add(f"{k} {d} 是假日")


def comms(rs, orgs, rec, items, bosses, red, add):
    row, seen = [], set()
    for r in rs:
        try: at = datetime.fromisoformat(r["when"])
        except ValueError: add(f"{r['id'] or '空白'} 的時間要寫成 2027-04-12 10:00"); continue
        i, who = r["id"], [w.strip() for w in r["who"].split("、") if w.strip()]
        if not re.fullmatch(r"C\d{2}", i) or i in seen: add(f"{i or '空白'}：編號要是 C01、C02，不能重複")
        seen.add(i)
        if not who: add(f"{i} 沒寫對誰說")
        if not re.search(WHO, r["by"]): add(f"{i} 沒寫誰去說")
        if r["how"] not in ("一對一", "視訊一對一", "小組", "全員會", "書面", "會議"): add(f"{i} 的方式「{r['how']}」不收")
        if "一對一" in r["how"] and len(who) > 1: add(f"{i} 是一對一，卻有 {len(who)} 個人")
        if not workday(at.date()): add(f"{i} 排在假日 {at:%m/%d}")
        if not TODAY <= at.date() <= END: add(f"{i} 不在 4/7～7/2 之間")
        ab = ids(r["about"], "[OHG]")
        if not ab: add(f"{i} 沒寫說的是哪一個 O 或 H")
        for x in sorted(ab - set(orgs) - set(items) - {CUT} - ids(red["_g"], "G")): add(f"{i} 說的 {x} 不存在")
        row.append(dict(at=at, who=who, about=ab, how=r["how"], id=i))
    first = lambda w, x=None, how="": min((r["at"] for r in row if w in r["who"] and (x is None or x in r["about"]) and how in r["how"]), default=None)
    pick = {r["id"] for r in rec}
    for w in ("雅雯", "國棟", "慧敏", "品妤", "柏翰", "振宇", "董事會", "全工程"):
        if not first(w): add(f"沒有人去跟{w}說")
    for o, r in orgs.items():
        a = one(r["start"])
        for w in filter(None, re.split(r"[、；]", r["affected"])):
            t = first(w, o)
            if not t: add(f"{o} 影響{w}，溝通表沒有一列跟{w}說這件事")
            elif a and t.date() > a: add(f"{o} {a} 開始，{t:%m/%d} 才跟{w}說")
            if t and (e := first("全工程", o)) and w != "全工程" and t >= e: add(f"{w} 和全工程同時知道 {o}，或更晚")
    if a := first("董事會"):
        if a.date() > BOARD: add("董事會 4/23 就要收到")
        for w in ("雅雯", "國棟"):
            if (b := first(w)) and b >= a: add(f"{w}比董事會晚知道")
    boss = next((o for o, r in orgs.items() if r["kind"] == "主管"), None)
    if boss:
        z, six = first("志偉", boss, "一對一"), [first(p, boss, "一對一") for p in PLATFORM]
        others = [r["at"] for r in row if boss in r["about"] and set(r["who"]) & {*PLATFORM, "平台隊", "全工程"}]
        if miss := [p for p, t in zip(PLATFORM, six) if not t]: add(f"平台隊有 {len(miss)} 位沒有單獨聽到換主管：{'、'.join(miss)}")
        if not z: add("換主管的事，沒有先跟志偉一對一")
        elif others and workdays(z.date(), min(others).date()) < 5: add(f"答應過志偉，有變動至少提前五個工作天（Ch 37）；現在只有 {workdays(z.date(), min(others).date())} 天")
        t = first("平台隊", boss)
        if t and any(x and x >= t for x in six): add("平台隊開會時，還有人沒有單獨聽過")
        for team, m in bosses.items():
            if m not in ("你", BOSS[team]) and not (first(m, boss, "一對一") and others and first(m, boss, "一對一") < min(others)): add(f"{team}寫了{m}當主管，{m}本人沒有在別人之前單獨聽過")
    seat = next((o for o, r in orgs.items() if r["kind"] == "職缺"), None)
    if seat and not ((t := first("文傑", seat)) and t.date() <= date(2027, 4, 9)): add("P14 的缺答應 4/9 以前告訴文傑")
    for h in sorted(pick):
        for t in items[h]["days"]:
            if not any(h in r["about"] and r["at"].date() <= BOARD and (BOSS[t] in r["who"] or t in r["who"]) for r in row): add(f"{h} 要用{t}的時間，4/23 以前沒有人跟{BOSS[t]}說")
    for r in row:
        if "全工程" in r["who"] and (r["at"].weekday() == 4 or r["at"].hour >= 16): add(f"{r['id']} 對全工程公布在 {r['at']:%m/%d %H:%M}：大家帶著問題下班")
    if CUT in pick:
        f = fields(red["text"]); told, sent = one(f.get("告知日")), one(f.get("計畫書送出日"))
        for w, d, how in (("勞方代表", sent, ""), ("本人", told, "一對一"), ("全公司", told, "")):
            t = first(w, CUT, how)
            if not t: add(f"建議版有裁減，溝通表沒有「{w}」這一列" + ("（要一對一）" if how else ""))
            elif d and t.date() != d: add(f"{w}排在 {t:%m/%d}，4-reduction.md 寫的是 {d:%m/%d}")
        if first("本人", CUT) and first("全公司", CUT) and first("本人", CUT) >= first("全公司", CUT): add("本人比全公司晚知道")
        if (t := first("慧敏", CUT)) is None or (first("董事會") and t >= first("董事會")): add("裁減版要先給慧敏看標準，再給董事會（L10）")
    return row


def messages(text, plans, items, rec, row, add):
    s, cut = sections(text), CUT in {r["id"] for r in rec}
    for k in ("給雅雯", "給董事會", "給全工程", "給最受影響的人"):
        f = fields(s.get(k, ""))
        need(f, ["先說的", "對你的影響", "還不知道", "你可以做什麼", "下次什麼時候說"], add, f"{k}：")
        if f.get("下次什麼時候說") and not one(f["下次什麼時候說"]): add(f"{k}：下次什麼時候說，沒有日期")
    if w := vague(text): add(f"空話：{'、'.join(w)}")
    if m := re.search(PROMISE, text): add(f"出現「{m[0]}」：這種話你保證不了（Ch 38）")
    b, e = s.get("給董事會", ""), s.get("給全工程", "")
    if b and not (re.search(r"6 ?/ ?30|6 ?月 ?30", b) and re.search(r"[\d.]+ ?個月", b)): add("給董事會：要寫用 6/30 的現金撐幾個月")
    for x in re.findall(r"撐 ?([\d.]+) ?個月", b):
        if not any(abs(float(x) - total([items[r["id"]] for r in rs], y)["月數"]) < .051 for rs in plans.values() for y in (False, True)) and abs(float(x) - values()["F07"]) >= .051: add(f"給董事會：撐 {x} 個月，沒有一版算出這個數字")
    if w := [j for j in JARGON if j in b]: add(f"給董事會：術語 {'、'.join(w)}")
    if e and not re.search(r"裁|動到人|人數", e): add("給全工程：外面在猜會不會裁人（L10），一個字都沒提")
    if cut and re.search(r"(沒有|不會|不打算|不)(要)?裁", e): add("建議版有裁減，給全工程的卻說沒有")
    w = fields(s.get("給最受影響的人", "")).get("對象", "")
    if not w: add("給最受影響的人：沒寫「對象」")
    elif not any(w in r["who"] and "一對一" in r["how"] for r in row): add(f"給最受影響的人：溝通表沒有跟「{w}」一對一")


def decisions(text, sig, orgs, rules, plans, rec, items, add):
    ds = re.findall(r"(?ms)^## (D\d+)[^\n]*\n(.*?)(?=^## |\Z)", text)
    if len(ds) < 5: add(f"只有 {len(ds)} 筆決策紀錄，至少五筆")
    topic, soon, odds, hard = {}, 0, [], 0
    pick = {r["id"] for r in rec}
    for d, body in ds:
        f = fields(body)
        for b in decision_check(body): add(f"{d} {b}")
        made, back = one(f.get("日期")), one(f.get("回看日"))
        if made and not TODAY <= made <= BOARD: add(f"{d} 的日期要在 4/7～4/23")
        soon += bool(back and back <= END); hard += bool(re.match("很難|不行", f.get("回得了頭嗎", "")))
        odds += [int(x) for x in re.findall(r"(\d{1,3}) ?%", f.get("預測", ""))[:1]]
        if f.get("誰承擔後果") and not re.search(WHO, f["誰承擔後果"]): add(f"{d} 的「誰承擔後果」沒有寫到人")
        if f.get("訊號") and not ids(f["訊號"], "S"): add(f"{d} 的訊號沒有接回清單（S 編號）")
        for x in sorted(ids(f.get("訊號"), "S") - sig): add(f"{d} 引用的 {x} 不存在")
        link = ids(f.get("對應"), "[OHGX]")
        if not link: add(f"{d} 沒寫「對應」哪一個 O、G 或 H")
        for x in sorted(link):
            if x[0] == "O" and x not in orgs or x[0] == "G" and x not in rules or x[0] == "H" and x not in items and x != CUT: add(f"{d} 對應的 {x} 不存在")
            t = orgs[x]["kind"] if x in orgs else items[x]["group"] or items[x]["kind"] if x in items else ""
            if x[0] == "H" and items.get(x, {}).get("group") and x not in pick: add(f"{d} 決定的是 {x}，建議版選的卻不是它")
            topic.setdefault(t, f)
        if "裁" in f.get("決定", ""): topic["裁減"] = f
    for t, who, why in (("主管", "你", "志偉的位子"), ("職缺", "你", "P14 的缺"), ("岬角", "品妤", "對客戶說哪一天，三月的約定由品妤決定"), ("AI", "你", "帳單"), ("裁減", "雅雯", "要不要動到人，最後是雅雯決定（L2）")):
        if t not in topic: add(f"沒有一筆在決定「{t}」：{why}")
        elif topic[t].get("決定的人") and not topic[t]["決定的人"].startswith(who): add(f"「{t}」那一筆，決定的人要是{who}：{why}")
    if "H31" in pick and not (t := topic.get("岬角", {})).get("備案"): add("照 6/14 答應岬角，早於八成那天（7/30），要多寫一行「備案」（Ch 36）")
    if ds and soon < 3: add(f"只有 {soon} 筆在 7/2 以前回看；180 天內至少要檢討三筆")
    if odds and min(odds) > 70: add("每一筆的把握都在 70% 以上；這門課的你說 80% 的時候，發生 57%（Ch 2）")
    if ds and not hard: add("沒有一筆寫「很難」或「不行」回頭")
    return " ".join(f.get("訊號", "") for f in (fields(b) for _, b in ds))


def check(folder):
    """回傳 [(哪一件, 問題)]。"""
    folder, out = Path(folder), []
    text = {n: (folder / n).read_text(encoding="utf-8") for n in FILES}
    say = lambda k: (lambda s: out.append((k, s)))
    plans, items = load(folder)
    data = {n: read(folder / n, c) for n, c in COLS.items()}
    pick = re.split(r"[。，；：\s（版]", fields(text["4-plan.md"]).get("我建議", ""))[0]
    rec = plans.get(pick) or next(iter(plans.values()))
    letters = set(re.findall(r"(?m)^## (L\d+)", (HERE / "scenario/letters.md").read_text(encoding="utf-8")))
    for n in FILES: words(text[n], say({"1": "訊號", "2": "組織", "3": "策略", "4": "人力現金", "5": "溝通", "6": "決策"}[n[0]]))
    sig = signals(data["1-signals.csv"], letters, say("訊號"))
    orgs = org(data["2-org.csv"], sig, rec, items, say("組織"))
    got = teams(data["2-teams.csv"], rec, items, plans, say("組織"))
    bosses = {t: got[t]["manager"].split("（")[0] for t in TEAMS if t in got}
    pos = table(HERE.parent / "ch42/positions.csv"); succ = data["2-succession.csv"]
    for b in cover(pos, succ, datetime(2027, 4, 7)): out.append(("組織", b))
    if sum(bool(one(r["due"]) and TODAY < one(r["due"]) <= END and r["name"] != HOLD) for r in succ) < 2: out.append(("組織", "接班表沒有兩格寫出 7/2 以前的下一步"))
    rules = strategy(text["3-strategy.md"], sig, orgs, plans, rec, items, say("策略"))
    plan_rows(plans, items, caps(), say("人力現金"))
    memo(text["4-plan.md"], plans, items, pick, text["4-reduction.md"], say("人力現金"))
    reduction(text["4-reduction.md"], plans, items, pick, say("人力現金"))
    row = comms(data["5-comms.csv"], orgs, rec, items, bosses, {"text": text["4-reduction.md"], "_g": " ".join(rules)}, say("溝通"))
    messages(text["5-messages.md"], plans, items, rec, row, say("溝通"))
    cited = decisions(text["6-decisions.md"], sig, orgs, rules, plans, rec, items, say("決策"))
    used = ids(cited + text["2-org.csv"] + text["3-strategy.md"], "S")
    if idle := sorted(sig - used): out.append(("訊號", f"{'、'.join(idle)} 沒有影響任何決定；刪掉，或寫出它改變了什麼"))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad = check(sys.argv[1])
    except (FileNotFoundError, NotADirectoryError) as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}：{Path(e.filename).name}）"); sys.exit(2)
    except ValueError as e: print(f"{sys.argv[1]}：讀進來就卡住，沒有檢查。{e}"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, s in bad: print(f"  [{k}] {s}")
    sys.exit(1 if bad else 0)

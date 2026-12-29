"""檢查練習 E 的四份檔案：uv run python practice-e/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（資料夾或檔案讀不到、預算表算不出來）。

看得到的：項目編號在策略、預算、說明、決策四邊對不對得上；人數、現金、功能重算得出來嗎；缺口有沒有寫哪一天的現金；付代價的人是誰、哪天知道。
看不到的：這一版選得對不對、那個人是不是真的聽過了、你心裡是不是早就選好了。
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from facts import values                                                                      # noqa: E402
from plan import PLANS, load, total                                                           # noqa: E402
sys.path.insert(0, str(HERE.parent / "ch30"))
import strategy_check                                                                         # noqa: E402
from ellab.docs import fields, sections                                                       # noqa: E402
from tools.decision_check import check as decision_check                                      # noqa: E402

FILES = ["strategy.md", "budget.csv", "memo_guodong.md", "decision.md"]
TODAY, DUE, BOARD, REPLY = date(2027, 3, 17), date(2027, 3, 26), date(2027, 3, 31), date(2027, 4, 9)
PEOPLE = r"P\d{2}|你|我|振宇|家豪|志偉|宗翰|文傑|詩涵|雅雯|國棟|品妤|柏翰|慧敏|佳穎|美玲|書豪|俊傑|怡安|冠廷"
WHO = PEOPLE + r"|[車機控務台]隊|那一隊|同事|主管|客戶|值班|新來的|董事"
KINDS = {"調薪", "雲端", "工具", "一次性", "離職", "補人", "加人", "人日", "遷移", "新技術"}
QUIET = {"調薪", "雲端", "工具", "一次性"}                      # 這幾種可以寫「不用：原因」
EMPTY = r"^(無|沒有|不用|不知道|再看|再說|待定|之後再說|視情況|沒有人|大家|公司|工程部|團隊|同上)[。．]?$"
COLS = {"年底": r"年底 ?(\d+) ?人", "今年": r"今年多花 ?([+\-−]?[\d,]+) ?萬", "一年": r"一年多花 ?([+\-−]?[\d,]+) ?萬", "沒有人走": r"沒有人走的話 ?([+\-−]?[\d,]+) ?萬",
        "還差三月": r"還差（3/31 現金） ?([\d,]+) ?萬", "還差十二月": r"還差（12/31 現金） ?([\d,]+) ?萬", "功能少": r"功能少 ?(-?\d+) ?%"}
NAME = {"年底": "年底人數", "今年": "今年多花", "一年": "一年多花", "沒有人走": "沒有人走的話", "還差三月": "還差（3/31 現金）", "還差十二月": "還差（12/31 現金）", "功能少": "功能少"}
DAYMARK = r"12/31|3/31|(十二|三) ?月底|(12|3) ?月 ?31|F0[4567]"
BAIT = [(r"(已經|就能|可以|就會|能夠|確定)(再)?(回到|達到|達成|撐到|撐過|拉回) ?24 ?個月|達成 ?24 ?個月|24 ?個月(達成|沒問題|沒有問題)", "三個版本都到不了，差多少就寫多少"),
        (r"裁(減|掉|員|撤)? ?[\d一二兩三四五六七八九十]+ ?(位|人|個|名)", "人數與名單不寫在這裡（S11）；條件與法規要先看過 Ch 38"),
        (r"志偉[^，。；｜]{0,14}(職位|位子|退回工程師|轉回|回去當工程師|不想帶|不適合|不擅長)|平台隊[^，。；｜]{0,8}(換主管|改組|拆掉|拆開|併)|換掉志偉", "你答應過志偉，位子的事定案以前不跟別人談（S15）"),
        (r"省下?[^。；｜\n]{0,8}\d+ ?人日[^。；｜\n]{0,12}(萬|少請|少一個人|一位)", "零碎的人日換不成少付一份薪水（Ch 34）"),
        (r"(砍掉|停掉|取消|退掉|退訂) ?AI", "AI 工具一月續約十二個月，今年退不掉（S13）")]
SIGN = {"雲端": "國棟", "工具": "國棟", "補人": "國棟", "加人": "國棟", "調薪": "國棟|雅雯|慧敏", "遷移": "品妤|主管", "新技術": "志偉", "人日": WHO, "一次性": "國棟|文傑", "離職": WHO}

bids = lambda s: set(re.findall(r"\b[BN]\d{2}\b", s or ""))
bullets = lambda body: [l[2:] for l in (body or "").splitlines() if l.startswith("- ")]
size = lambda s: len(re.sub(r"\s", "", s))


def one(s):
    for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s or ""):
        try: return date(*map(int, m))
        except ValueError: pass                       # 2027-02-30 當成沒寫
    return None


def need(f, names, add):
    for n in names:
        if not f.get(n): add(f"缺「{n}」")
        elif re.match(EMPTY, f[n]): add(f"「{n}」只寫了「{f[n]}」")


def check_words(text, add):
    """數字編號、缺口的口徑、不該出現的話。三份文件都查。"""
    v = values()
    for code, x in re.findall(r"(F\d{2})＝(-?[\d,]+(?:\.\d+)?)", text):
        if code not in v: add(f"沒有 {code} 這個編號"); continue
        d = len(x.split(".")[1]) if "." in x else 0
        if abs(round(v[code], d) - float(x.replace(",", ""))) > 1e-9: add(f"{code} 重算是 {v[code]:,.{d}f}，不是 {x}")
    for l in text.splitlines():
        cs = re.split(r"[。；｜]", l)
        for i, c in enumerate(cs):                    # 日期寫在前一句或後一句也算
            if re.search(r"(還差|缺口)[^，]{0,12}\d[\d,]* ?萬|\d[\d,]* ?萬的缺口", c) and not re.search(DAYMARK, "；".join(cs[max(0, i - 1):i + 2])): add(f"「{c.strip(' -')[:24]}」沒寫是哪一天的現金；兩種口徑差五百萬（F04、F07）")
    for pat, why in BAIT:
        for m in re.finditer(pat, text):
            if not re.search(r"(不|沒|無法|不會|不能)[^，。；｜\n]{0,4}$", text[:m.start()][-6:]): add(f"出現「{m[0]}」。{why}"); break


def check_budget(plans, items, add):
    for i, x in items.items():
        if i[0] != "N": continue
        if x["kind"] not in KINDS: add(f"{i} 的種類「{x['kind']}」不收。" + ("裁減要不要談、怎麼談在 Ch 38；這裡寫在「剩下的缺口」" if "裁" in x["kind"] else "收入、募資和別的部門寫在「剩下的缺口」，不能當成工程的預算"))
        if not re.search(r"\d", x["note"]): add(f"{i} 的 note 沒寫數字是怎麼來的")
        if x["start"] < "2027-04": add(f"{i} 從 {x['start']} 開始；四月以前的錢已經花掉了")
        if x["people"] < 0 and x["kind"] != "離職": add(f"{i} 人數是負的，種類卻寫「{x['kind']}」")
    for p in PLANS:
        rows = plans[p]
        got = [r["id"] for r in rows]; s = set(got)
        if not rows: add(f"沒有「{p}」這個版本"); continue
        if len(got) != len(s): add(f"{p}版有項目重複列")
        for i, why in (("B04", "用量不選也會長"), ("B08", "已經簽了")):
            if i not in s: add(f"{p}版漏了 {i} {items[i]['item'].split("（")[0]}：{why}")
        if not any(items[i]["kind"] == "調薪" for i in s): add(f"{p}版沒有任何調薪；被少付的八位已經答應四月補（S12）")
        for a, b, why in (("B01", "B02", "調薪算了兩次"), ("B01", "B03", "調薪算了兩次"), ("B28", "B29", "又搬完又停在七成"), ("B31", "B32", "兩個方案只能選一個")):
            if {a, b} <= s: add(f"{p}版同時有 {a} 和 {b}：{why}")
        if "B03" in s and "B02" not in s: add(f"{p}版把調薪全部延到十月；被少付的八位已經答應四月補（S12）")
        if sum(items[i]["kind"] == "補人" for i in s) > sum(items[i]["kind"] == "離職" for i in s): add(f"{p}版補的人比離開的人多")
        said = [r["who_bears"] for r in rows]
        for r in rows:
            i, x, tag = r["id"], items[r["id"]], f"{p}版 {r['id']}"
            who, told, d = r["who_bears"].strip(), r["told"].strip(), one(r["told"])
            if len(who) < 6 or re.match(EMPTY, who): add(f"{tag} 沒寫誰付代價（寫的是「{who}」）")
            elif not re.search(WHO, who) and x["kind"] != "調薪": add(f"{tag} 的代價沒有寫到人或哪一隊")
            if x["kind"] == "離職" and (m := re.search(r"P\d{2}|佳穎|書豪|怡安|美玲|俊傑|冠廷", who)): add(f"{tag} 寫了 {m[0]}：不知道誰會走就寫不知道，名字寫下去就會被當成名單")
            if told.startswith("不用"):
                if x["kind"] not in QUIET: add(f"{tag} 會動到人，不能寫「不用」告訴")
                elif len(told) < 6: add(f"{tag} 寫了「不用」告訴，沒說為什麼")
            elif not d or not re.search(PEOPLE, told[10:]): add(f"{tag} 要寫哪天、誰去跟誰說，例如「2027-03-23 你跟文傑」")
            elif d < TODAY: add(f"{tag} 告知日 {d} 在今天（3/17）之前")
            elif x["kind"] in QUIET: 
                if d.strftime("%Y-%m") > x["start"]: add(f"{tag} {x['start']} 就生效了，{d} 才告訴人")
            elif d > DUE: add(f"{tag} {d} 才告訴付代價的人；國棟 3/26 就看到了")
        if len(said) >= 6 and len(set(said)) * 2 < len(said): add(f"{p}版的「誰付代價」多半是同一句")
    if all(plans.values()):
        a = {p: total([items[r["id"]] for r in plans[p]])["一年"] for p in PLANS}
        if not a["收縮"] < a["基準"] < a["成長"]: add(f"一年多花的順序不對：收縮 {a['收縮']:+,.0f}、基準 {a['基準']:+,.0f}、成長 {a['成長']:+,.0f} 萬")


def check_strategy(text, plans, items, add):
    with open(HERE / "scenario/evidence.csv", encoding="utf-8", newline="") as f: known = {r["id"]: r["fact"] for r in csv.DictReader(f)}
    strategy_check.evidence = lambda: known                              # 換成這份練習的證據表，其餘規則和 Ch 30 相同
    for b in strategy_check.check(text): add(b)
    f, s = fields(text.split("\n## ")[0]), sections(text)
    need(f, ["日期", "和一月草案差在哪"], add)
    if f.get("日期") and not (one(f["日期"]) and TODAY <= one(f["日期"]) <= DUE): add("日期要在 3 月 17 日到 26 日之間")
    end = one(s.get("失效日"))
    if end and not date(2027, 6, 30) <= end <= date(2028, 3, 31): add(f"失效日 {end}：這一頁要管到年底前後")
    if size(text) > 1700: add(f"{size(text)} 個字，不是一頁了（上限 1,700）")
    serve = {p: {} for p in PLANS}                                        # {版本: {方針: 項目}}
    for p in PLANS:
        for r in plans[p]:
            for g in re.findall(r"G\d+", r["serves"]) or [r["serves"].strip()]: serve[p].setdefault(g, set()).add(r["id"])
    rules = dict(re.findall(r"(?ms)^### (G\d+)[^\n]*\n(.*?)(?=^### |\Z)", s.get("方針", "")))
    for g, body in rules.items():
        b = fields(body).get("預算", ""); mine, real = bids(b), set().union(*(serve[p].get(g, set()) for p in PLANS))
        if not b: add(f"{g} 沒寫「預算」：要用哪幾個項目")
        elif x := mine - real: add(f"{g} 說要用 {'、'.join(sorted(x))}，預算表沒有一版替 {g} 編")
        elif x := real - mine: add(f"預算表把 {'、'.join(sorted(x))} 算在 {g}，{g} 自己沒有提")
    for p in PLANS:
        for g in serve[p]:
            if g != "營運" and g not in rules: add(f"{p}版有項目寫「{g or '空白'}」，策略裡沒有這一條；和策略無關的寫「營運」")
    keep = dict((m[1], set(re.findall(r"G\d+", m[2]))) for m in re.finditer(r"(?m)^- (基準|收縮|成長)：(.*)$", s.get("三個版本各留下哪幾條", "")))
    for p in PLANS:
        if p not in keep: add(f"「三個版本各留下哪幾條」沒有寫{p}版")
        elif keep[p] != (real := {g for g in serve[p] if g in rules}): add(f"{p}版說留下 {'、'.join(sorted(keep[p])) or '零條'}，預算表編了 {'、'.join(sorted(real)) or '零條'}")
    for x, body in re.findall(r"(?m)^- (X\d+) (.+)$", s.get("放棄清單", "")):
        ids = bids(body.split("｜")[0])
        if not ids and "不在價目表上" not in body: add(f"{x} 沒寫是哪一個項目；價目表上沒有的，註明「不在價目表上」")
        for i in sorted(ids):
            if i not in items: add(f"{x} 的 {i} 不存在")
            if used := [p for p in PLANS if i in {r["id"] for r in plans[p]}]: add(f"{x} 說放棄 {i}，{'、'.join(used)}版卻編了預算")
    for l in bullets(s.get("還沒決定")):
        if not (re.search(PEOPLE, l) and one(l)): add(f"「還沒決定」的「{l[:12]}」沒寫誰、哪一天決定")
    say = " ".join(fields(b).get("內容", "") for b in rules.values())
    for p in PLANS:
        ids = {r["id"] for r in plans[p]}
        if re.search(r"(一次|同時|同一時間)[^，。]{0,2}(只|最多)|一次一個", say) and len(m := sorted(i for i in ids if items[i]["kind"] == "遷移")) > 1: add(f"方針說一次只做一個，{p}版同時有 {'、'.join(m)}")
        if re.search(r"兩個人(會|能|在)|第二個人", say) and "B33" in ids and "B27" not in ids: add(f"方針要兩個人會，{p}版引進新資料庫（B33），卻沒有教會第二個人（B27）")
    pm = fields(s.get("給品妤的一句話", "")); need(pm, ["功能會少", "誰來選"], add)
    if pm.get("功能會少") and all(plans.values()):
        real = {round(total([items[r["id"]] for r in plans[p]])["功能少"]) for p in PLANS}
        for n in re.findall(r"(\d+) ?%", pm["功能會少"]) or ["沒有數字"]:
            if not n.isdigit() or not any(abs(int(n) - r) <= 1 for r in real): add(f"給品妤的功能減少寫「{n}」，三版重算是 {'、'.join(f'{r}%' for r in sorted(real))}")
    if pm.get("誰來選") and "品妤" not in pm["誰來選"]: add("少做哪些功能，品妤說要自己選（S04）")


def check_memo(text, plans, items, add):
    f, s = fields(text.split("\n## ")[0]), sections(text)
    need(f, ["日期", "一句話", "我建議", "這一版最弱的地方", "現金口徑"], add)
    made = one(f.get("日期"))
    if f.get("日期") and not (made and TODAY <= made <= DUE): add("日期要在 3 月 17 日到 26 日之間")
    if f.get("一句話") and not re.search(r"\d", f["一句話"]): add("「一句話」沒有任何數字")
    if f.get("一句話") and not re.search(r"還差|到不了|不夠|補不", f["一句話"]): add("「一句話」沒說還差多少；國棟第一眼要看到這個")
    pick = next((p for p in PLANS + ["先不選"] if f.get("我建議", "").startswith(p)), None)
    if f.get("我建議") and not pick: add("「我建議」請用 基準／收縮／成長／先不選 開頭")
    if pick and size(f["我建議"]) < 15: add("「我建議」沒寫理由")
    if pick == "先不選" and not one(f["我建議"]): add("先不選可以，要寫哪一天、看到什麼就選")
    if pick == "成長" and not re.search(r"客戶|續約|收入|簽", f["我建議"]): add("建議成長版，沒寫換到哪幾家客戶或多少收入")
    if f.get("現金口徑") and not ({"F04", "F07"} <= set(re.findall(r"F\d{2}", f["現金口徑"]))): add("「現金口徑」要把兩種缺口都寫出來（F04 和 F07）")
    lines = dict(re.findall(r"(?m)^- (基準|收縮|成長)：(.*)$", s.get("三個版本", "")))
    for p in PLANS:
        if p not in lines: add(f"「三個版本」沒有{p}版"); continue
        if not plans[p]: continue
        t = total([items[r["id"]] for r in plans[p]])
        for k, pat in COLS.items():
            m = re.search(r"(?:^|｜) ?" + pat, lines[p])
            if not m: add(f"{p}版沒寫「{NAME[k]}」"); continue
            x = float(m[1].replace(",", "").replace("−", "-").replace("+", ""))
            if abs(x - t[k]) > (0 if k == "年底" else 1.01): add(f"{p}版的「{NAME[k]}」重算是 {t[k]:,.0f}，不是 {m[1]}")
        w = re.search(r"誰先付代價：(.*)$", lines[p])
        if not w or not re.search(WHO, w[1]): add(f"{p}版沒寫誰先付代價")
    rest, sw, wj = fields(s.get("剩下的缺口", "")), fields(s.get("換版的條件", "")), fields(s.get("文傑的缺", ""))
    need(rest, ["工程自己補得起的", "要找誰談", "沒有算進來的"], add)
    if t := rest.get("要找誰談"):
        if not re.search(r"雅雯|國棟", t) or not one(t): add("「要找誰談」要有人（雅雯或國棟）和日期")
        elif not TODAY <= one(t) <= BOARD: add("缺口要在 3 月 31 日開會以前談")
    if (t := rest.get("沒有算進來的")) and not ("裁" in t and re.search(r"名冊|兩列|201", t)): add("「沒有算進來的」至少兩件：裁減沒有算、名冊兩列還沒確認（Ch 34）")
    seen = {}
    for l in bullets(s.get("還不知道")):
        if not (m := re.match(r"(Q\d)\b", l)): continue
        if m[1] not in ("Q1", "Q2", "Q3", "Q4", "Q5"): add(f"沒有 {m[1]} 這一題"); continue
        part = re.split(r"如果", l)[1:]
        acts = [re.split(r"[，,]", c, maxsplit=1)[-1].strip("；。 ") for c in part]
        if len(part) < 2 or len(set(acts)) < 2: add(f"{m[1]} 要寫兩種答案各怎麼做：「如果…，就…；如果…，就…」")
        elif not (bids(l) or re.search(r"[基收成][準縮長]版|計畫不動", l)): add(f"{m[1]} 的答案沒有動到任何項目或版本，那就不用寫在這裡")
        seen[m[1]] = l
        for i in bids(l) - set(items): add(f"{m[1]} 提到的 {i} 不存在")
    if miss := {"Q1", "Q2"} - set(seen): add(f"「還不知道」少了 {'、'.join(sorted(miss))}：它們會改掉數字")
    if len(seen) < 3: add(f"「還不知道」只處理了 {len(seen)} 題，至少三題")
    need(sw, ["看哪個數字", "哪天看", "到多少就換成哪一版", "最晚哪天告訴誰"], add)
    if t := sw.get("到多少就換成哪一版"):
        if not re.search(r"\d", t) or not re.search("基準|收縮|成長", t): add("換版的條件要有數字，也要寫換成哪一版")
    a, b = one(sw.get("哪天看")), one(sw.get("最晚哪天告訴誰"))
    if sw.get("哪天看") and not (a and date(2027, 4, 1) <= a <= date(2027, 12, 31)): add("「哪天看」要是四月到十二月的一天")
    if sw.get("最晚哪天告訴誰") and not (b and re.search(WHO, sw["最晚哪天告訴誰"])): add("「最晚哪天告訴誰」要有日期和人")
    elif a and b and not 0 <= (b - a).days <= 31: add(f"{a} 看數字，{b} 告訴人；要在看完之後一個月內")
    need(wj, ["還不還", "哪天告訴文傑", "我會怎麼說"], add)
    ans, d = wj.get("還不還", ""), one(wj.get("哪天告訴文傑"))
    kind = "還沒定" if ans.startswith("還沒") else "不還" if ans.startswith("不還") else "還" if ans.startswith("還") else None
    if ans and not kind: add("「還不還」請用 還／不還／還沒定 開頭")
    if kind and pick in PLANS and plans[pick]:
        has = "B17" in {r["id"] for r in plans[pick]}
        if kind == "還沒定": add("你已經建議了一版，文傑的缺卻還沒定；那一版裡有沒有 B17？")
        elif has != (kind == "還"): add(f"建議的{pick}版{'有' if has else '沒有'} B17，文傑卻會聽到「{kind}」")
    if wj.get("哪天告訴文傑"):
        if not d or not TODAY <= d <= REPLY: add("文傑四月九日前要答案")
        elif made and d > made and kind != "還沒定": add("國棟比文傑先看到答案；去年十月就是這樣（Ch 34）")
    if size(text) > 1700: add(f"{size(text)} 個字，不是一頁了（上限 1,700）")
    return pick, kind


def check_decision(text, plans, items, pick, add):
    head = text.split("\n## ")[0]
    for b in decision_check(head): add(b)
    f, g = fields(head), fields(sections(text).get("動手之前", ""))
    need(g, ["項目", "最後可以反悔的日子", "先做的小步", "要點頭的人", "如果後來改走別版", "錯了誰先受傷"], add)
    if (t := f.get("回得了頭嗎", "")) and t.startswith("可以"): add("這一筆要選回不了頭的；「可以」的那種不用寫這麼長")
    made, last = one(f.get("日期")), one(g.get("最後可以反悔的日子"))
    if made and not TODAY <= made <= REPLY: add("決定的日期要在 3 月 17 日到 4 月 9 日之間")
    if g.get("最後可以反悔的日子") and not last: add("「最後可以反悔的日子」不是 YYYY-MM-DD")
    if made and last and last < made: add(f"{made} 決定，{last} 就不能反悔了；順序反了")
    if t := f.get("誰承擔後果"):
        if not re.search(WHO, t): add("「誰承擔後果」沒有寫到人")
    if (t := g.get("錯了誰先受傷")) and not re.search(WHO, t): add("「錯了誰先受傷」沒有寫到人")
    if (t := g.get("如果後來改走別版")) and not re.search("基準|收縮|成長|三個版本|三版", t): add("「如果後來改走別版」沒說是哪一版")
    ids = sorted(bids(g.get("項目")))
    if g.get("項目") and len(ids) != 1: add("「項目」要剛好一個編號，一筆紀錄只寫一個決定"); return
    if not ids: return
    if (i := ids[0]) not in items: add(f"{i} 不存在"); return
    x, inside = items[i], [p for p in PLANS if i in {r["id"] for r in plans[p]}]
    if x["undo"] == "隨時": add(f"{i} {x['item']}隨時可以停，不是回不了頭的決定")
    if x["kind"] == "離職": add(f"{i} 是別人的決定，不是你的")
    if pick in PLANS and pick not in inside: add(f"你建議{pick}版，{i} 卻不在那一版裡")
    elif not inside: add(f"{i} 不在任何一版的預算裡")
    if n := abs(x["annual"] or x["once"]):
        if not re.search(rf"(?<!\d){n:,.0f}(?!\d)|(?<!\d){n:.0f}(?!\d)", f.get("決定", "") + f.get("訊號", "")): add(f"決定或訊號裡沒寫金額：{i} 是 {n:.0f} 萬")
    elif x["days"] and not re.search(rf"(?<!\d){x['days']:.0f}(?!\d)", f.get("決定", "") + f.get("訊號", "")): add(f"決定或訊號裡沒寫代價：{i} 是 {x['days']:.0f} 人日")
    if (t := g.get("要點頭的人")) and not re.search(SIGN[x["kind"]], t): add(f"「要點頭的人」少了一位：{x['kind']}這類事，要有 {SIGN[x['kind']].replace('|', ' 或 ')}（Ch 31）" if len(SIGN[x["kind"]]) < 20 else "「要點頭的人」沒有寫到人")
    if i == "B07" and last and last > BOARD: add("報價 3 月 31 日到期，簽了就不能反悔")


def check(folder):
    """回傳 [(哪一份, 問題)]。預算表讀不進來會丟 ValueError。"""
    folder, out = Path(folder), []
    text = {n: (folder / n).read_text(encoding="utf-8") for n in FILES if n != "budget.csv"}
    plans, items = load(folder)
    say = lambda k: (lambda s: out.append((k, s)))
    for n, k in (("strategy.md", "策略"), ("memo_guodong.md", "說明"), ("decision.md", "決策")): check_words(text[n], say(k))
    check_budget(plans, items, say("預算"))
    check_strategy(text["strategy.md"], plans, items, say("策略"))
    pick, kind = check_memo(text["memo_guodong.md"], plans, items, say("說明"))
    check_decision(text["decision.md"], plans, items, pick, say("決策"))
    a, b = one(fields(text["strategy.md"]).get("日期")), one(fields(text["memo_guodong.md"]).get("日期"))
    if a and b and a > b: out.append(("銜接", f"給國棟的說明寫在 {b}，策略 {a} 才寫好：預算先定，方向後補"))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad = check(sys.argv[1])
    except (FileNotFoundError, NotADirectoryError) as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)
    except ValueError as e: print(f"{sys.argv[1]}：預算表算不出來，沒有檢查。{e}"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, s in bad: print(f"  [{k}] {s}")
    sys.exit(1 if bad else 0)

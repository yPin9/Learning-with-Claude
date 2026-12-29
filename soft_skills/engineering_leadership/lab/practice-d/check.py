"""檢查練習 D 的四份檔案：uv run python practice-d/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（資料夾或檔案讀不到）。

看得到的：M 編號的數字重算得出來嗎、每個原因有沒有寫「如果是真的會看到什麼」、指標是不是一對、停損條件的誤停與漏停、四份檔案對不對得上。
看不到的：診斷對不對、志偉會不會真的這樣回答、你會不會真的停。
"""
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from ellab.docs import fields, questions, sections, turns                                     # noqa: E402
from measure import values                                                                    # noqa: E402
from tools.decision_check import check as decision_check                                      # noqa: E402
from tripwire import ALL, GUARD, MAIN, errors, together                                       # noqa: E402

FILES = ["diagnosis.md", "change.md", "script_zhiwei.md", "decision.md"]
TODAY = date(2026, 11, 13)
OFF = {date(2026, 12, 25), date(2027, 1, 1)}
WHO = r"P\d{2}|你|振宇|家豪|志偉|宗翰|文傑|詩涵|雅雯|國棟|品妤|柏翰|慧敏"
PLAT = r"平台隊|志偉|P3[0-479]"
# 每個原因：看哪幾個編號、不能下哪一種判斷、為什麼
CAUSES = {
    "H1": ("人少了", {"M26", "M27"}, "支持", "離職前後每週只差 0.3 件，比一週本來就會晃的幅度小得多"),
    "H2": ("AI 工具", {"M28", "M29", "M30", "M31"}, "支持", "工具開通之前就有四成卡過"),
    "H3": ("案子比較大", {"M09", "M10"}, "支持", "卡過和沒卡的估計大小幾乎相同"),
    "H4": ("插單太多", {"M24", "M25"}, "支持", "帳務隊的插單占比不到平台隊的一半"),
    "H5": ("審查塞住", {"M12"}, "支持", "帳務隊等審查不到半天"),
    "H6": ("平台隊人不夠", {"M17", "M25"}, None, ""),
    "H7": ("平台隊對誰都慢", {"M20", "M21", "M22"}, "支持", "別隊去找平台隊只等 2 天"),
    "H8": ("等部署太久", {"M13", "M33"}, "排除", "每個變更合併之後要等 61 小時，是最長的一段"),
    "H9": ("帳務隊太晚開口", {"M18", "M22"}, "排除", "27 件裡有 19 件開工那天就看得出來"),
}
CODE = {"第一次有人回": {"M19"}, "等平台隊的總天數": {"M14", "M15", "M16", "M17"}, "每件等平台隊幾天": {"M20"}, "計畫工作開始到完成": {"M03", "M07", "M08", "M30"}, "帳務隊等部署": {"M13"},
        "平台隊做完的計畫工作": {"M32"}, "平台隊接到的插單": {"M25"}, "帳務隊部署失敗": {"M34"}, "別隊等平台隊的天數": {"M21"}}
BAIT = [(r"部署(次數|頻率)|(每週|每天|一週|一天)[^，。；｜]{0,4}部署[^，。；｜]{0,4}\d+ ?次|部署 ?\d+ ?次", "拿部署次數當目標：司機隊下半年 408 次部署裡有 187 次是空的（Ch 26）"),
        (r"變更(數|個數)|行數|卡片(數|張數)|故事點", "數量可以切小湊出來，和客戶等多久無關"), (r"AI ?(占比|使用率)", "占比是自己填的（Ch 29）"), (r"每個人的|個人(排行|排名|變更)", "拿來看個人，下個月數字就不能用了")]


def dates(s):
    out = []
    for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s or ""):
        try: out.append(date(*map(int, m)))
        except ValueError: pass          # 2026-02-30 這種日期當成沒寫
    return out


one = lambda s: (dates(s) or [None])[0]
workday = lambda d: d.weekday() < 5 and d not in OFF
codes = lambda s: set(re.findall(r"M\d{2}", s or ""))
bullets = lambda body: [l[2:] for l in (body or "").splitlines() if l.startswith("- ")]
EMPTY = r"^(無|沒有|不用|不知道|再看|再說|待定|之後再說|視情況|應該沒有|不會)[。．]?$"


def pieces(line):
    """「A｜鍵：值｜鍵：值」→ (A, {鍵: 值})"""
    head, *rest = [p.strip() for p in line.split("｜")]
    return head, {k.strip(): v.strip() for k, v in (r.split("：", 1) for r in rest if "：" in r)}


def need(f, names, add):
    for n in names:
        if not f.get(n): add(f"缺「{n}」")
        elif n != "要動到平台隊嗎" and re.match(EMPTY, f[n]): add(f"「{n}」只寫了「{f[n]}」")


def bait(where, s, add):
    s = "，".join(c for c in re.split(r"[，。；]", s or "") if not re.search(r"不(看|訂|以|把|拿|用|當|追)", c))      # 「不看部署次數」是對的
    for pat, why in BAIT:
        if m := re.search(pat, s): add(f"{where}出現「{m[0]}」。{why}")


def check_numbers(name, text, add):
    v = values()
    for code, x in re.findall(r"(M\d{2})＝(-?\d+(?:\.\d+)?)", text):
        if code not in v: add(f"沒有 {code} 這個編號")
        elif abs(round(v[code], len(x.split(".")[1]) if "." in x else 0) - float(x)) > 1e-9: add(f"{code} 重算是 {v[code]:g}，不是 {x}")
    for l in text.splitlines():
        if "派車隊" in l and re.search(r"\d+ ?(→|到)? ?\d* ?小時", l.split("派車隊", 1)[1]) and not re.search(r"\d+/\d+|\d+ 月", l):
            add("引用派車隊的小時數沒有寫哪一段期間；Ch 1、17、29 看的期間都不同")
    if m := re.search(r"INC-2[678]|2\.0", text): add(f"「{m[0]}」在 11 月 13 日還沒有發生")


def check_diagnosis(text, add):
    f = fields(text.split("\n## ")[0])
    need(f, ["日期", "有變慢嗎", "最大的一段等待", "另一段也很長的", "我可能錯在", "資料漏了誰", "還要去問"], add)
    if f.get("日期") and one(f["日期"]) != TODAY: add("診斷站在 2026-11-13，日期對不上")
    if f.get("有變慢嗎") and not {"M01", "M02", "M03"} <= codes(f["有變慢嗎"]): add("「有變慢嗎」要三段期間一起看（M01、M02、M03），只挑兩段什麼都說得出來")
    for k in ("最大的一段等待", "另一段也很長的"):
        if f.get(k) and not codes(f[k]): add(f"「{k}」沒有數字編號")
    if f.get("還要去問") and not (re.search(WHO, f["還要去問"]) and re.search(r"[？?]", f["還要去問"])): add("「還要去問」要寫問誰、問哪一句")
    got, saw = {}, []
    for l in bullets(sections(text).get("原因清單")):
        if not (m := re.match(r"(H\d) ?[^：]*：\s*(\S*)", l)): continue
        h, p = m[1], pieces(l)[1]
        if h not in CAUSES: add(f"沒有 {h} 這個原因"); continue
        name, rel, never, why = CAUSES[h]
        got[h] = verdict = re.sub(r"｜.*", "", m[2])
        if verdict not in ("支持", "排除", "分不出來"): add(f"{h} {name}：要寫「支持」「排除」或「分不出來」"); continue
        if verdict == never: add(f"{h} {name}：不能寫「{never}」，{why}")
        if len(p.get("如果是真的", "")) < 8: add(f"{h} {name}：沒寫「如果是真的」會看到什麼，那就怎麼看都對")
        if not codes(p.get("看到的")) & rel: add(f"{h} {name}：「看到的」要引用相關的編號（{'、'.join(sorted(rel))}）")
        saw.append(p.get("如果是真的", h))
    if miss := [h for h in CAUSES if h not in got]: add(f"原因清單少了 {'、'.join(miss)}")
    if got and "排除" not in got.values(): add("沒有排除任何一個原因；全部都有可能，等於沒有診斷")
    if len(set(saw)) < len(saw): add("有兩個原因的「如果是真的」一模一樣")
    if m := re.search(r"(?<!不能)(?<!無法)(?<!沒有)(?<!不)(證明|證實)", text): add(f"「{m[0]}」說得太滿：這些是事後的紀錄，沒有對照")


def check_change(text, add):
    f, pair = fields(text.split("\n## ")[0]), fields(sections(text).get("成對指標", ""))
    need(f, ["一句話", "先動這裡的理由", "沒有先動的", "和併隊比", "要動到平台隊嗎", "決定的人", "開始日", "結束日", "誰多做什麼", "拿掉什麼", "怎麼退回去", "不可以拿來"], add)
    need(pair, ["主指標", "護欄指標", "會被怎麼湊出來", "怎麼看得出來"], add)
    bait("「一句話」", f.get("一句話"), add)
    if re.search(r"同時也|順便|另外再", f.get("一句話", "")): add("一次動了兩件事，八週後分不出是哪一件有用")
    for k in ("先動這裡的理由", "沒有先動的"):
        if f.get(k) and not codes(f[k]): add(f"「{k}」沒有數字編號")
    m = f.get("和併隊比", "")
    if m and not re.search(r"最短|最少|最快|比較(短|快)|好處|更短", m): add("「和併隊比」沒有先承認併隊的好處：等待那一欄它最短（Ch 22）")
    if m and not re.search(r"值班|顧|退不回|很難退|主管|領域|別隊|另外三隊", m): add("「和併隊比」沒寫誰付代價")
    if re.search(r"併|合成一隊", f.get("一句話", "")) and not (re.search(r"試", f["一句話"]) and re.search(r"組織圖不(動|改)|不(動|改)組織圖", text)): add("直接併隊退不回來；要選這條路，先寫成不動組織圖的試行")
    touch, who = f.get("要動到平台隊嗎", ""), f.get("決定的人", "")
    if touch and not re.match(r"要|不用", touch): add("「要動到平台隊嗎」請用「要」或「不用」開頭")
    if touch.startswith("要") and who and not re.search(r"^(志偉|振宇)", who): add(f"平台隊不歸你管，「{who}」不能替他們決定；要志偉或振宇點頭")
    if touch.startswith("不用") and re.search(PLAT, f.get("誰多做什麼", "")): add("寫了不用動到平台隊，「誰多做什麼」卻有平台隊的人")
    a, b = one(f.get("開始日")), one(f.get("結束日"))
    for k, d in (("開始日", a), ("結束日", b)):
        if f.get(k) and not d: add(f"「{k}」不是 YYYY-MM-DD")
        elif d and not workday(d): add(f"{k} {d} 不是上班日")
    if a and a <= TODAY: add("開始日已經過了")
    if a and b and not 28 <= (b - a).days + 3 <= 84: add(f"試行 {(b - a).days} 天；少於四週看不出來，超過十二週就不是試行了")
    if f.get("誰多做什麼") and not (re.search(r"\d+(\.\d+)? ?人日", f["誰多做什麼"]) and re.search(WHO + r"|帳務隊|平台隊", f["誰多做什麼"])): add("「誰多做什麼」要寫哪一隊或誰、幾個人日")
    if f.get("怎麼退回去") and not re.search(r"(?<!\d)[1-5] ?(個工作)?天|當天", f["怎麼退回去"]): add("「怎麼退回去」要寫動作與幾天做得完，五天以內")
    if f.get("不可以拿來") and not re.search(r"考績|評|排名|排行|公布", f["不可以拿來"]): add("「不可以拿來」沒提到評人或排名，這個數字早晚會被拿去用")
    out = {}
    for key, pool in (("主指標", MAIN), ("護欄指標", GUARD)):
        if not pair.get(key): continue
        name, p = pieces(pair[key]); out[key] = name
        bait(f"「{key}」", name, add)
        if name not in pool: add(f"{key}「{name}」不在清單上：{'、'.join(pool)}"); continue
        if not codes(p.get("現在")) & CODE[name]: add(f"{key}「{name}」沒寫現在的數字（{'、'.join(sorted(CODE[name]))}）")
        if not re.search(WHO, p.get("誰看", "")): add(f"{key}沒寫誰看")
        if key == "主指標":
            m = re.fullmatch(r"(\d{2}) ?%", p.get("有效的話剩下", ""))
            if not m or not 10 <= int(m[1]) <= 90: add("主指標沒寫有效的話剩下幾成（10%～90%）"); continue
            if name == "計畫工作開始到完成" and int(m[1]) < 65: add("完全不等別隊，中位天數也只會從 10、11 天降到 7 天，剩下的不可能低於 65%")
            out["剩下"] = int(m[1]) / 100
        elif not re.search(r"\d", p.get("最多可以變差到", "")): add("護欄沒寫最多可以變差到多少")
    if pair.get("會被怎麼湊出來") and pair.get("會被怎麼湊出來") == pair.get("怎麼看得出來"): add("「會被怎麼湊出來」和「怎麼看得出來」寫了同一句")
    return dict(out, touch=touch, who=who, a=a, b=b)


def check_script(text, ch, add):
    f, after = fields(text.split("\n## ")[0]), fields(sections(text).get("談完改了什麼", ""))
    need(f, ["日期", "我想帶走的", "我不能答應的", "志偉可能會失去什麼", "如果志偉說不"], add)
    need(after, ["志偉改掉的", "我聽到以前不知道的", "誰做什麼"], add)
    d = one(f.get("日期"))
    if f.get("日期") and (not d or d <= TODAY or not workday(d)): add("日期要是 11 月 13 日之後的上班日")
    if d and ch.get("a") and d >= ch["a"]: add("開始日到了才去談，那叫通知")
    if m := re.search(r"併隊|直接請振宇|叫振宇|請振宇(決定|出面|裁)", f.get("如果志偉說不", "")): add(f"「如果志偉說不」寫「{m[0]}」，志偉會知道這不是商量；寫一個不需要志偉點頭也做得到的")
    if "併" not in f.get("我不能答應的", "併"): add("「我不能答應的」沒寫併隊：要不要併由振宇決定，你保證不了")
    body = sections(text).get("對話", "")
    try: ts = turns(body)
    except ValueError: add("對話是空的"); return
    me, he = [s for w, s in ts if w == "你"], [s for w, s in ts if w == "志偉"]
    if len(me) < 5 or len(he) < 5: add(f"對話太短：你 {len(me)} 句、志偉 {len(he)} 句，各要五句以上"); return
    offer = next((i for i, s in enumerate(me) if re.search(r"做法|提案|入口|輪值|提早|借(一位|人)|自助|試[一二三四五六七八九十\d]+ ?週|共用|我想(請|試|把|讓)|陪(他們|帳務)?.{0,4}次", s)), len(me))
    if offer < 2: add("前兩句就提出做法，志偉還沒看過數字")
    if offer == len(me): add("從頭到尾沒有說要試什麼")
    if not re.search(r"翻|時間戳|核對|來自|卡片|抄|匯出|算出來", " ".join(me[:3])) or not re.search(r"哪裡(不對|有錯|錯)|對不對|有沒有錯|漏了|不準|怪怪的|抄錯|直接(講|說)|糾正", " ".join(me[:3])): add("前三句沒說數字怎麼來的，也沒請志偉挑錯")
    if not re.search(r"開工|太晚|很晚|自己|找別(的)?隊|找其他隊", " ".join(s for s in me[:offer] if "帳務" in s)): add("提做法之前，沒承認帳務隊自己那一份（M18 或 M22）")
    if len([q for s in me[:max(offer, 1)] for q in questions([("你", s)], "你")[0]]) < 2: add("提做法之前，開放式的問題不到兩個")
    if not re.search(r"代價|會少|做不了|接不了|被切|多花", " ".join(me)): add("沒告訴志偉代價")
    if not re.search(r"停", " ".join(me)): add("沒告訴志偉什麼時候停、誰可以喊停")
    for pat, why in ((r"你們(太|很|就是)慢|平台隊(太|很|就是)慢|拖了|不配合", "把等待說成平台隊的態度"), (r"考績|績效|評分", "把考績帶進這場談話"), (r"不擅長|你的職位|換人(來)?帶|你不適合", "談起志偉的職位；那是另一場談話，你也還沒問過志偉想要什麼（Ch 37）")):
        if m := re.search(pat, " ".join(me)): add(f"你說了「{m[0]}」：{why}")
    ask = next((i for i, (w, s) in enumerate(ts) if w == "志偉" and "併" in s), None)
    if ask is None: add("志偉沒有問到併隊；這是最難答的一題，劇本要寫進去")
    else:
        ans = next((s for w, s in ts[ask + 1:] if w == "你"), "")
        promise = re.sub(r"(不能|沒辦法|無法|不敢)[^，。？]{0,8}(保證|答應)", "", ans)
        if re.search(r"沒有這(回|件)事|沒聽說|沒有人(提|說)|不會(併|發生)|放心|保證|想太多", promise): add("志偉問併隊時你沒說實話，或給了給不起的保證；振宇真的提過，而且還沒決定")
        elif not re.search(r"振宇|提過|談過", ans) or not re.search(r"還沒|沒有(決定|定)|未定|不是我(能)?決定", ans): add("回答併隊時要說兩件事：有人提過、還沒有決定")
    if after.get("志偉改掉的") and not re.search(r"原本|改成|沒有同意|不同意|拒絕|加上|拿掉", after["志偉改掉的"]): add("「志偉改掉的」看不出原本怎樣、後來怎樣；什麼都沒被改掉，多半是你沒有在聽")
    if after.get("誰做什麼") and (len(dates(after["誰做什麼"])) < 2 or len(set(re.findall(WHO, after["誰做什麼"]))) < 2): add("「誰做什麼」至少兩個人，各有日期")
    return d


def check_decision(text, ch, add):
    for b in decision_check(text.split("\n## ")[0]): add(b)
    f, body = fields(text.split("\n## ")[0]), sections(text).get("停損", "")
    g = fields(body)
    for k in ("決定", "預測"): bait(f"「{k}」", f.get(k), add)
    d, back, touch = one(f.get("日期")), one(f.get("回看日")), ch.get("touch", "")
    if d and (d < TODAY or (ch.get("a") and d > ch["a"])): add("決定的日期要在 11 月 13 日到開始日之間")
    if back and ch.get("b") and not 0 <= (back - ch["b"]).days <= 7: add(f"回看日 {back} 和試行結束日 {ch['b']} 對不上")
    if f.get("決定的人") and ch.get("who") and f["決定的人"][:2] != ch["who"][:2]: add(f"決定的人寫「{f['決定的人'][:2]}」，change.md 寫「{ch['who'][:2]}」")
    if s := f.get("誰承擔後果"):
        if re.match(r"公司|工程部|大家|團隊", s): add("「誰承擔後果」沒有寫到人")
        if touch.startswith("要") and not re.search(PLAT + r"|輪值", s): add("平台隊要多做事，「誰承擔後果」沒有他們")
        if not touch.startswith("要") and not re.search(r"帳務|家豪|P2\d", s): add("「誰承擔後果」沒有帳務隊的人")
    need(g, ["合起來誤停", "中途只看不停", "誰有權喊停"], add)
    if touch.startswith("要") and g.get("誰有權喊停") and "志偉" not in g["誰有權喊停"]: add("平台隊的人在出力，志偉卻不能喊停")
    if g.get("中途只看不停"):
        m = one(g["中途只看不停"])
        if not m or (ch.get("a") and ch.get("b") and not ch["a"] < m < ch["b"]): add("「中途只看不停」要寫一個落在試行期裡的日期")
    rules, has_main, caught, events, guards = [], False, False, 0, 0
    lines = [l for l in bullets(body) if re.match(r"停損.{0,2}：", l)]
    if len(lines) < 2: add(f"停損只有 {len(lines)} 條；至少一條看有沒有用、一條看有沒有傷到別人")
    for l in lines:
        tag, rest = l.split("：", 1); p = [x.strip() for x in rest.split("｜")]; name = p[0]
        kv = {k: v for k, v in (x.split("：", 1) for x in p if "：" in x)}
        act = kv.get("停了做什麼", "")
        if len(act) < 4 or re.search(r"再(評估|討論|檢討|看)|滾動", act): add(f"{tag}沒寫停了之後具體做什麼")
        bait(tag, name, add)
        if name == "事件":
            events += 1
            if len(p) < 4 or len(p[1]) < 8 or not re.fullmatch(r"\d+ ?次", p[2]): add(f"{tag}的事件要寫看得到的一件事，和幾次就停")
            continue
        m = re.fullmatch(r"(任一週|第 ?(\d{1,2}) ?週)", p[1]) if len(p) > 3 else None
        t = re.fullmatch(r"([<>]) ?(\d+(?:\.\d+)?) ?\S*", p[2]) if len(p) > 3 else None
        if name not in ALL or not m or not t: add(f"{tag}看不懂；格式是「指標｜第 8 週｜> 0.8 天｜誤停 13%｜漏停 17%｜停了做什麼：…」"); continue
        when = int(m[2]) if m[2] else 0
        if t[1] != ALL[name][3]: add(f"{tag}方向寫反了：{name} 往「{ALL[name][3]}」才是變壞"); continue
        if when > 12 or (ch.get("a") and ch.get("b") and when > -(-((ch["b"] - ch["a"]).days + 3) // 7)): add(f"{tag}第 {when} 週，試行早就結束了"); continue
        if name in MAIN:
            if name == ch.get("主指標"): has_main = True
            elif ch.get("主指標"): add(f"{tag}看的是「{name}」，change.md 的主指標是「{ch['主指標']}」"); continue
            if not ch.get("剩下"): continue
        else: guards += name == ch.get("護欄指標")
        x, y = errors(name, when, t[1], float(t[2]), ch.get("剩下") if name in MAIN else None)
        rules.append((name, when, t[1], float(t[2])))
        for label, real in (("誤停", x), ("漏停", y)):
            w = re.search(label + r" ?(\d+)%", l)
            if not w or abs(int(w[1]) - 100 * real) > 2: add(f"{tag}的{label}重算是 {real:.0%}" + (f"，不是 {w[1]}%" if w else "，沒有寫"))
        if x > .205: add(f"{tag}太容易誤停：改變明明有效（或什麼事都沒有），也有 {x:.0%} 的機會被叫停")
        if name in MAIN: caught |= y <= .355
    if lines and ch.get("主指標") and not has_main: add("沒有一條停損看主指標")
    elif has_main and rules and not caught: add("看主指標的停損都太遲鈍：完全沒用的改變，超過三分之一的機會會放它過關")
    if lines and ch.get("護欄指標") and not guards: add("護欄沒有停損，變差了也只是看著")
    if rules and ch.get("剩下"):
        z, w = together(rules, ch["剩下"]), re.search(r"(\d+) ?%", g.get("合起來誤停", ""))
        if g.get("合起來誤停") and (not w or abs(int(w[1]) - 100 * z) > 2): add(f"合起來誤停重算是 {z:.0%}")
        if z > .305: add(f"幾條停損掛在一起，一切順利也有 {z:.0%} 的機會被叫停")
    return d


def check(folder):
    """回傳 [(哪一份, 問題)]。"""
    folder, out = Path(folder), []
    text = {n: (folder / n).read_text(encoding="utf-8") for n in FILES}
    tag = dict(zip(FILES, ["診斷", "改變", "劇本", "決定"]))
    say = lambda k: (lambda s: out.append((k, s)))
    for n in FILES: check_numbers(n, text[n], say(tag[n]))
    check_diagnosis(text["diagnosis.md"], say("診斷"))
    ch = check_change(text["change.md"], say("改變"))
    talk = check_script(text["script_zhiwei.md"], ch, say("劇本"))
    made = check_decision(text["decision.md"], ch, say("決定"))
    if talk and made and made < talk: out.append(("銜接", f"決定寫在 {made}，和志偉談是 {talk}：談之前就決定好了"))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad = check(sys.argv[1])
    except (FileNotFoundError, NotADirectoryError) as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, s in bad: print(f"  [{k}] {s}")
    sys.exit(1 if bad else 0)

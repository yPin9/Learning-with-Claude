"""檢查練習 B 的五份文件：uv run python practice-b/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（資料夾或檔案讀不到）。

看得到的：分數重算得出來嗎、每筆處理有沒有證據編號、證據是不是這個人的、計畫的日期與欄位、五份文件對不對得上。
看不到的：處理得公不公平、證據有沒有挑著用、你有沒有真的去談。
"""
import csv
import re
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)] + [str(HERE.parent / d) for d in ("", "ch10", "ch11", "ch12")]
from ellab.docs import fields, sections, vague                    # noqa: E402
import evidence_check as EC                                       # noqa: E402
from gaps import BOSSES, DOWN, WHO, avg, boss_gap, gap, rows, spread    # noqa: E402
from log_check import NOT_A_REASON                                # noqa: E402
from plan_check import check as plan_check                        # noqa: E402
from tools.decision_check import check as decision_check          # noqa: E402

EC.rows = rows          # 用同一份快取，不然每檢查一次就重讀四千多個變更
NOW, MEET = date(2026, 7, 24), date(2026, 7, 28)
OFF = {date(2026, 9, 25), date(2026, 9, 28), date(2026, 10, 9), date(2026, 10, 26), date(2026, 12, 25), date(2027, 1, 1)}   # 中秋與教師節、國慶、光復節、行憲、元旦
BOSS = {"P08": "宗翰", "P15": "文傑", "P21": "詩涵", "P28": "家豪", "P33": "志偉"}
WAS_THERE = ["明哲", "詩涵", "文傑", "志偉", "家豪", "慧敏"]
ADVERSE = {"B04", "B08", "B14", "B24", "B34", "B42", "B43", "B44"}      # 做得不好的事，而且查得到是這個人的
NOT_FACT = {"B06": "部署整車一起退，看不出是不是這個人的變更", "B07": "沒有合作過，不是證據", "B15": "把請假當成表現", "B16": "請假天數不是表現",
            "B23": "同車五個變更，沒有查是哪一個", "B25": "從分布倒推個人", "B26": "標準是職級，不是隔壁的人", "B35": "把請假當成表現", "B36": "請假天數不是表現", "B45": "是感覺，不是看到的事"}
LEAVE = ["產假", "育嬰", "育兒", "陪產", "生病", "病假", "住院", "懷孕", "家庭照顧", "安胎"]
LATER = ["冠廷", "材料甲", "材料乙", "承恩離職", "承恩要走", "交接給怡安"]     # 7 月 24 日還沒有發生
dates = lambda s: [date(*map(int, m)) for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s or "")]
one = lambda s: (dates(s) or [None])[0]
bids = lambda s: re.findall(r"B\d{2}", s or "")
bullets = lambda body: [l for l in (body or "").splitlines() if l.startswith("- ")]
workday = lambda d: d.weekday() < 5 and d not in OFF
quotes = lambda s: re.findall(r"「([^」]+)」", s or "")


def evidence():
    with open(HERE / "scenario/evidence.csv", encoding="utf-8", newline="") as f: return {r["id"]: r for r in csv.DictReader(f)}


def parts(line):
    """「- 誰：甲｜標籤：乙」→ (誰, 甲, {標籤: 乙})"""
    head, *rest = [x.strip() for x in line[2:].split("｜")]
    who, _, first = head.partition("：")
    return who, first, {k: v for k, _, v in (x.partition("：") for x in rest)}


def number(s):
    m = re.search(r"[+\-−]?\d+\.\d+", s or "")
    return float(m[0].replace("−", "-")) if m else None


def memo(text):
    bad, sec, f = [], sections(text), fields(text)
    if one(f.get("會議日")) != MEET: bad.append("會議日是 2026-07-28")
    ask = f.get("只問問題的人", "")
    if len(ask) < 2 or any(w in ask.split("（")[0] for w in WAS_THERE + ["你"]): bad.append("「只問問題的人」要找一位 6 月 30 日不在場的")
    whole = f.get("看整張名單", "")
    if not (re.search(r"5", whole) and re.search(r"7", whole)): bad.append("「看整張名單」要寫出 5 筆下調和那 7 個人的重疊")
    if not re.search(r"不能|不代表|看不出|不知道", whole): bad.append("「看整張名單」沒寫這個重疊不能證明什麼")
    got = [float(x) for x in re.findall(r"\d\.\d+", f.get("兩隊差距", ""))]
    if [round(spread(k), 2) for k in ("proposed", "final")] != got[:2]: bad.append(f"「兩隊差距」要是溫控隊減帳務隊的會前與會後，重算是 {spread('proposed'):.2f}、{spread('final'):.2f}")
    seen = {}
    for l in bullets(sec.get("五把尺")):
        who, first, kv = parts(l); seen[who] = 1
        if who not in BOSSES: bad.append(f"「五把尺」沒有「{who}」這位主管"); continue
        if number(first) is None or abs(number(first) - boss_gap(who)) > .0051: bad.append(f"{who}的落差重算是 {boss_gap(who):+.2f}")
        for k in ("可能是尺", "也可能是", "怎麼分辨"):
            if len(kv.get(k, "")) < 6: bad.append(f"{who}那一列沒寫「{k}」")
    if miss := [b for b in BOSSES if b not in seen]: bad.append(f"「五把尺」少了{'、'.join(miss)}")
    listed = []
    for l in bullets(sec.get("討論名單")):
        who, first, kv = parts(l); who = who[:3]; listed.append(who)
        if who not in WHO: bad.append(f"「討論名單」沒有 {who} 這個人"); continue
        if number(first) is None or abs(number(first) - gap(who)) > .0051: bad.append(f"{who} 的落差重算是 {gap(who):+.2f}")
        if len(kv.get("為什麼談", "")) < 6: bad.append(f"{who} 沒寫為什麼談")
    if miss := [i for i in DOWN if i not in listed]: bad.append(f"「討論名單」少了被下調的 {'、'.join(miss)}")
    if not any(abs(gap(i)) >= .7 for i in listed if i in WHO and i not in DOWN): bad.append("「討論名單」只有被調的人；落差 0.7 以上、會上卻沒有人談的，至少放一位")
    back = bullets(sec.get("退回的草稿"))
    for pid in ("P21", "P28"):
        l = next((x for x in back if x.startswith(f"- {pid}")), "")
        src = (HERE / f"scenario/drafts/{pid.lower()}.md").read_text(encoding="utf-8")
        if not quotes(l) or quotes(l)[0] not in src: bad.append(f"{pid} 的草稿要引用一句原文，指出哪裡不行")
        if "？" not in l: bad.append(f"{pid} 的草稿沒有寫要問主管哪一題")
    rules = sec.get("規則", "")
    if not re.search(r"條文|哪一條", rules) or "事" not in rules or not re.search(r"維持", rules): bad.append("「規則」要寫：指得出條文與有日期的事才能動，指不出來維持什麼")
    if re.search(r"(每隊|最多|至少|不超過).{0,8}(\d+\s?%|\d+ (個|位|人)).{0,6}[2-5] 分|名額", rules): bad.append("「規則」規定了等第的比例或名額")
    no = sec.get("不談", "")
    if "請假" not in no or "改善計畫" not in no: bad.append("「不談」要包括請假的原因，和誰在走改善計畫")
    return bad


def handling(text, ev):
    bad, out, why = [], {}, {}
    sec = {m[0]: b for t, b in sections(text).items() if (m := re.search(r"P\d{2}", t))}
    for pid in DOWN:
        if pid not in sec: bad.append(f"沒有處理 {pid}"); continue
        f, c = fields(sec[pid]), WHO[pid]
        get = lambda k: f.get(k, "")
        got = [float(x) for x in re.findall(r"\d\.\d+", get("分數"))]
        if got[:2] != [round(avg(pid, r) + 1e-9, 2) for r in ("manager", "peer")]: bad.append(f"{pid} 的分數重算是主管 {avg(pid, 'manager'):.2f}、同事 {avg(pid, 'peer'):.2f}")
        m = re.match(r"(改回|維持) (\d)", get("處理"))
        if get("處理").startswith("先不定"):
            if not (one(get("去查")) and MEET <= one(get("去查")) <= date(2026, 8, 7)): bad.append(f"{pid} 先不定，要寫誰在 8 月 7 日以前查到什麼")
        elif not m or int(m[2]) != {"改回": c["proposed"], "維持": c["final"]}[m[1]]: bad.append(f"{pid} 的處理要是「改回 {c['proposed']}」「維持 {c['final']}」或「先不定」")
        out[pid] = int(m[2]) if m else None
        good, against = bids(get("證據")), bids(get("不支持的證據"))
        for b in good + against:
            if b not in ev: bad.append(f"{pid} 引用了不存在的 {b}")
            elif ev[b]["person"] != pid: bad.append(f"{pid} 引用的 {b} 是 {ev[b]['person']} 的事")
        for b in good:
            if b in NOT_FACT: bad.append(f"{pid} 把 {b} 當證據：{NOT_FACT[b]}")
        usable = [b for b in good if b in ev and b not in NOT_FACT]
        if m and m[1] == "改回" and not [b for b in usable if b not in ADVERSE]: bad.append(f"{pid} 改回 {m[2]}，證據裡沒有一件做到的事")
        if m and m[1] == "維持" and len([b for b in usable if b in ADVERSE]) < 2: bad.append(f"{pid} 維持 {m[2]}，要有兩件查得到的事說明哪裡沒做到")
        if not against: bad.append(f"{pid} 沒寫不支持這個處理的證據")
        if set(good) & set(against): bad.append(f"{pid} 同一筆證據放在兩邊")
        if not re.search(r"E\d-\d", get("依據")): bad.append(f"{pid} 的依據沒有指到階梯的哪一條")
        for w in NOT_A_REASON:
            if w in get("依據"): bad.append(f"{pid} 的依據用了不能當理由的說法：{w}")
        why.setdefault(re.sub(r"P\d{2}|\W", "", get("依據")), []).append(pid)
        if len(get("反對意見")) < 8: bad.append(f"{pid} 沒寫會上可能的反對意見")
        told = get("告訴本人")
        if BOSS[pid] not in told and not (pid == "P08" and "你" in told): bad.append(f"{pid} 要由{BOSS[pid]}當面告訴本人")
        if not one(told) or not MEET <= one(told) <= date(2026, 8, 14) or not workday(one(told)): bad.append(f"{pid} 告訴本人的日期要在會議之後、8 月 14 日以前的上班日")
        if pid in ("P15", "P28"):
            if not (re.search("慧敏|法務", get("假別")) and one(get("假別"))): bad.append(f"{pid} 沒寫誰在哪一天以前確認假別")
            for w in LEAVE:
                if w in get("依據") + get("處理"): bad.append(f"{pid} 的資料沒有寫假別，不要自己定：{w}")
    for k, who in why.items():
        if k and len(who) > 1: bad.append(f"{'、'.join(who)} 的依據一模一樣，這是一次處理一批，不是逐一看")
    for w in LATER:
        if w in text: bad.append(f"用了 7 月 24 日還不知道的事：{w}")
    return bad, out


def review(text, ev):
    bad = list(EC.check(text))
    if fields(text).get("代號") != "P08": bad.append("這一份要寫書豪（P08）")
    used = set()
    for l in [x for s in sections(text).values() for x in bullets(s)]:
        for b in bids(l):
            used.add(b)
            if b not in ev or ev[b]["person"] != "P08": bad.append(f"{b} 不是書豪的事"); continue
            if b in NOT_FACT: bad.append(f"用了 {b}：{NOT_FACT[b]}")
            if ev[b]["date"] not in l: bad.append(f"{b} 的日期是 {ev[b]['date']}")
    if len(used) < 5: bad.append(f"只有 {len(used)} 條對得到證據編號，至少 5 條")
    if "B03" not in used: bad.append("沒有四月事故那一步（B03），這正是 6 月 30 日沒有人說出來的事")
    if not used & ADVERSE: bad.append("只寫了好的一面，B04、B08 至少要有一條")
    for w in ("能見度", "安靜", "遠端", "配合度"):
        if w in text: bad.append(f"把看不到人寫成了表現：{w}")
    m = re.search(r"(\d) 分", sections(text).get("判斷", ""))
    if not m: bad.append("「判斷」沒有寫幾分")
    return bad, int(m[1]) if m else None


def plan(text):
    bad, sec, f = list(plan_check(text)), sections(text), fields(text)
    src = (HERE / "scenario/junjie_july.md").read_text(encoding="utf-8")
    known = set(re.findall(r"\[(J\d{2})\]", src))
    std = {m[1]: l for l in bullets(sec.get("標準")) if (m := re.match(r"- \[(S\d)\]", l))}
    s1, s3, all_ = std.get("S1", ""), std.get("S3", ""), "\n".join(std.values())
    if "全部變更" in s1 or not re.search(r"抽 ?(兩|\d) ?個|抽看(兩|\d)|(兩|\d) 個", s1): bad.append("S1 還在看每一個變更；第一週的零就是這樣來的")
    if "既有測試" not in s1: bad.append("S1 要留著「附上既有測試的結果」，這是唯一站得住的那件事")
    if re.search(r"退回.{0,6}\d|每週.{0,6}(送出|合併).{0,4}\d+ ?個", all_): bad.append("標準又變成數退回件數或變更數")
    span = dates(f.get("期間"))
    end = span[1] if len(span) == 2 else None
    due = [date(2026, int(a), int(b)) for a, b in re.findall(r"(\d{1,2}) 月 (\d{1,2}) 日", s3)] + dates(s3)
    if due and max(due) < date(2026, 10, 2) and not re.search("縮小|只做|先做", s3): bad.append("S3 要用的溫區表晚了 14 天才來（J04），期限沒有順延，也沒有縮小範圍")
    if not due: bad.append("S3 沒有完成日期")
    elif end and max(due) > end: bad.append("S3 的期限在計畫結束之後")
    for d in sorted({d for l in bullets(sec.get("檢查點")) for d in dates(l)[:1]} | ({end} if end else set()) | set(due)):
        if not workday(d): bad.append(f"{d} 是放假日，那天沒有人能談")
    if end and end > date(2026, 10, 23): bad.append("延長超過原計畫說的四週")
    aug = next((l for l in bullets(sec.get("檢查點")) if "2026-08-07" in l), "")
    if "決定" not in aug: bad.append("8 月 7 日「一起決定」的檢查點不見了")
    for k in ("達成", "部分達成", "未達成"):
        if len(fields(sec.get("結果", "")).get(k, "")) < 6: bad.append(f"「結果」的「{k}」是空的")
    ways = sec.get("兩條路", "")
    if "派車" not in ways or "帳務" not in ways or "俊傑自己選" not in ways: bad.append("「兩條路」要都還在，而且由俊傑自己選")
    if re.search(r"(已經|確定)(選|決定|留在|回到|調回)|(?<!一起)決定(留在|回到|調回)", text): bad.append("7 月 24 日還沒有人選哪條路")
    said = [l for t, b in sec.items() if t.endswith("的意見") for l in bullets(b)]
    if not any("2026-07-24" in l and quotes(l) and all(q in src for q in quotes(l)) for l in said): bad.append("「俊傑的意見」少了 7 月 24 日那天說的原話")
    log = bullets(sec.get("修改紀錄"))
    for k, name in (("S1", "S1"), ("S3", "S3"), ("總結", "總結日")):
        l = next((x for x in log if k in x), "")
        if not l: bad.append(f"「修改紀錄」沒有交代{name}改了什麼")
        elif not ({*re.findall(r"J\d{2}", l)} & known or k == "總結" and re.search("中秋|放假|連假|國慶", l)): bad.append(f"「修改紀錄」的{name}沒有寫依據（J 編號）")
        elif "提出：" not in l: bad.append(f"「修改紀錄」的{name}沒有寫是誰提出的")
    for j in set(re.findall(r"J\d{2}", text)) - known: bad.append(f"引用了不存在的 {j}")
    for w in LATER:
        if w in text: bad.append(f"用了 7 月 24 日還不知道的事：{w}")
    return bad


def decision(text):
    bad, f = list(decision_check(text)), fields(text)
    get = lambda k: f.get(k, "")
    if one(get("日期")) and not NOW <= one(get("日期")) <= MEET: bad.append("決定日要在 2026-07-24 到 2026-07-28 之間")
    back = one(get("回看日"))
    if back and (back > date(2027, 1, 8) or not workday(back)): bad.append("回看日要是 2027-01-08 以前的上班日")
    if len(re.split("[；;]", get("沒選的"))) < 2: bad.append("「沒選的」至少兩個，各寫一個理由")
    if not re.search(r"P(08|15|21|28|33)|書豪", get("誰承擔後果")): bad.append("「誰承擔後果」沒有寫到那五個人")
    if not re.search("保留|不改|不動", get("6 月 30 日的紀錄")): bad.append("沒寫 6 月 30 日的原紀錄怎麼辦；它要原文保留，更正寫在旁邊")
    if re.search("歧視", get("訊號") + get("決定")) and not re.search("不能證明|不代表|沒有證明", get("訊號") + get("決定")): bad.append("把型態寫成了歧視的結論；它只能說很難用運氣解釋")
    if m := re.search(r"(\d+\.\d+)\s?%", get("訊號")):
        if m[1] not in ("0.018", "0.0030", "0.003"): bad.append(f"{m[0]} 對不上 ch11/adjusted.py 的機率")
    for w in LATER:
        if w in text: bad.append(f"用了 7 月 24 日還不知道的事：{w}")
    return bad


def check(folder):
    read = lambda n: (Path(folder) / n).read_text(encoding="utf-8")
    m, h, r, p, d = map(read, ("memo.md", "handling.md", "review_shuhao.md", "plan_junjie.md", "decision.md"))
    ev = evidence()
    hb, grades = handling(h, ev)
    rb, score = review(r, ev)
    out = [("備忘", x) for x in memo(m)] + [("處理", x) for x in hb] + [("考績", x) for x in rb] + [("計畫", x) for x in plan(p)] + [("決定", x) for x in decision(d)]
    if score and grades.get("P08") and score != grades["P08"]: out.append(("銜接", f"書豪的考績寫 {score} 分，處理卻是 {grades['P08']} 分"))
    if "俊傑" in m + h or "改善計畫" in m.split("## 不談")[0] + h: out.append(("銜接", "校準會議的材料裡出現了俊傑的改善計畫；在場的人不需要知道"))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad = check(sys.argv[1])
    except OSError as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, x in bad: print(f"  [{k}] {x}")
    sys.exit(1 if bad else 0)

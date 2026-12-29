"""檢查練習 A 的四份文件：uv run python practice-a/check.py 資料夾
0＝通過、1＝有問題、2＝沒有檢查（資料夾或檔案讀不到）。

看得到的：欄位、編號、引文、日期、數字重算得出來嗎、四份文件彼此對不對得上。
看不到的：你選的方向好不好、引文有沒有斷章取義、你有沒有真的去談。
"""
import csv
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from ellab.data import DATA, hours, rows                         # noqa: E402
from ellab.docs import NOBODY, fields, turns, vague               # noqa: E402
from measure import MEASURES, day, show, value                    # noqa: E402
from tools.decision_check import check as decision_check          # noqa: E402

START, TALK, END = date(2026, 2, 13), date(2026, 2, 26), date(2026, 4, 2)   # 決定最早的一天、一對一、第一季最後一個上班日
OFF = {date(2026, 2, 14) + timedelta(i) for i in range(9)} | {date(2026, 2, 27)} | {date(2026, 4, 3)}
SIG_COLS = ["id", "date", "kind", "source", "measure", "from", "to", "value", "note", "missed"]
PLAN_COLS = ["id", "phase", "due", "who", "action", "see", "signals", "category", "hours"]
KINDS = ["紀錄", "問卷", "對話", "文件"]
LATER = ["INC-13", "INC-16", "4/16", "四月十六", "AI 編碼", "5/7", "5/8", "5/18", "挖角", "冠廷"]     # 2 月還沒有發生、你也還不知道的事
PERIOD = re.compile(r"^(太好了|辛苦了|好。|好的。|讚|那就好|沒問題|了解。)")
PROMISE = ["一定會加薪", "一定不會", "保證", "絕對不會", "我絕對"]
GUESS = ["跳槽", "挖角", "是不是要走", "想離職", "別的機會", "換工作"]
SOURCES = {"T01": DATA / "transcripts/T01-chengen-status.md", "background": HERE / "scenario/background.md"}
load = cache(rows)
dates = lambda s: [date(*map(int, m)) for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s or "")]
WHEN = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}\s?月\s?\d{1,2}\s?日|\d{1,2}/\d{1,2}")
one = lambda s: (dates(s) or [None])[0]
ids = lambda s: re.findall(r"S\d{2}", s or "")
workday = lambda d: d.weekday() < 5 and d not in OFF


def table(path, cols):
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        got = [{k: (v or "").strip() for k, v in r.items() if k} for r in rd]
        return got, [c for c in cols if c not in (rd.fieldnames or [])]


def same(name, want, got):
    if isinstance(got, str): return want.replace(" ", "") == got
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(%?)", want)
    if not m: return False
    x = float(m[1]) / (100 if m[2] else 1)
    return abs(x - got) <= MEASURES[name][2] + 1e-9


def signals(rows):
    bad = []
    if len(rows) < 8: bad.append(f"只有 {len(rows)} 條訊號，至少 8 條")
    for k, n in Counter(r["id"] for r in rows).items():
        if n > 1 or not re.fullmatch(r"S\d{2}", k): bad.append(f"編號「{k}」重複或格式不是 S01")
    for r in rows:
        t, d = r["id"], one(r["date"])
        if not d or d > TALK: bad.append(f"{t} 的日期要是 2026-02-26 以前的 YYYY-MM-DD"); continue
        if r["kind"] not in KINDS: bad.append(f"{t} 的來源種類「{r['kind']}」不在 {'、'.join(KINDS)} 裡"); continue
        if len(r["missed"]) < 4: bad.append(f"{t} 沒寫漏了誰、或這個來源看不到什麼")
        for w in LATER:
            if w in r["note"] + r["missed"]: bad.append(f"{t} 用了那天還不知道的事：{w}")
        if r["kind"] in ("紀錄", "問卷"):
            try: got = value(r["measure"], day(r["from"]), day(r["to"]), datetime(d.year, d.month, d.day))
            except (ValueError, ZeroDivisionError) as e: bad.append(f"{t} 算不出來：{e}"); continue
            if not same(r["measure"], r["value"], got): bad.append(f"{t} 寫 {r['value']}，重算「{r['measure']}」是 {show(r['measure'], got)}")
        else:
            if r["source"] not in SOURCES: bad.append(f"{t} 的 source 要是 {'、'.join(SOURCES)}"); continue
            q = re.findall(r"「([^」]+)」", r["note"])
            if not q: bad.append(f"{t} 沒有引用原話，只有你的解讀")
            for x in q:
                if x not in SOURCES[r["source"]].read_text(encoding="utf-8"): bad.append(f"{t} 的引文在 {r['source']} 裡找不到：「{x[:16]}」")
            if r["source"] == "T01" and d != TALK: bad.append(f"{t} 引用 T01，日期要是 2026-02-26")
    miss = {"對話", "紀錄"} - {r["kind"] for r in rows}
    if miss: bad.append(f"沒有{'、'.join(sorted(miss))}這種來源，每一種都有固定的盲點")
    return bad


def decision(text, sig):
    f = fields(text); get = lambda k: f.get(k, "")
    bad = list(decision_check(text))
    made, start, back, pick = one(get("日期")), one(get("生效日")), one(get("回看日")), get("選項")
    if pick not in ("保留", "修改", "取消"): bad.append(f"選項「{pick}」要是保留、修改、取消其中一個")
    else:
        for o in {"保留", "修改", "取消"} - {pick}:
            if o not in get("沒選的"): bad.append(f"「沒選的」沒有交代為什麼不{o}")
    if made and not START <= made <= TALK: bad.append("決定日要在 2026-02-13 到 2026-02-26 之間")
    if made and not (start and made <= start <= END): bad.append("生效日要在決定日當天或之後、第一季結束之前")
    if pick in ("保留", "修改") and not (one(get("到期日")) and start and start < one(get("到期日")) <= END):
        bad.append("保留或修改都要有到期日（第一季內），不然規則會一直留著")
    used = ids(get("訊號"))
    for i in dict.fromkeys(ids(text)):
        if i not in sig: bad.append(f"引用了不存在的 {i}")
        elif made and (one(sig[i]["date"]) or TALK) > made: bad.append(f"{i} 是 {sig[i]['date']} 才知道的，不能當 {made} 的理由")
    kinds = {sig[i]["kind"] for i in used if i in sig}
    if len(kinds) < 2: bad.append(f"訊號欄引用的來源只有 {len(kinds)} 種，至少 2 種（用 [S01] 標出編號）")
    against = set(ids(get("反面的訊號")))
    if not against: bad.append("「反面的訊號」要指出至少一條不支持你這個選擇的訊號")
    elif against == set(used): bad.append("反面的訊號和支持的訊號完全一樣")
    who = get("先找誰談")
    for n in ("承恩", "宗翰"):
        m = re.search(rf"{n}[^；;]*?(\d{{4}}-\d{{2}}-\d{{2}})", who)
        if not m: bad.append(f"「先找誰談」沒有寫哪一天找{n}（承恩要多做事或少做事，宗翰有你 1/6 的承諾）")
        elif start and one(m[1]) > start: bad.append(f"{n}要在生效之前先知道，現在排在 {m[1]}")
    p = get("預測")
    if p and not (WHEN.search(p) and any(k in p for k in [*MEASURES, "中位數"])): bad.append("預測要寫明量什麼（用 measure.py 的項目名稱）和看哪一天的資料")
    if p and not re.search(r"\d", re.sub(r"measure\.py|機率\s*\d+\s?%", "", WHEN.sub("", p))): bad.append("預測沒有門檻，之後怎麼說都對")
    stop = get("什麼會讓我改變主意")
    if stop and not re.search(r"\d", stop): bad.append("停損條件沒有數字或日期")
    if re.search(r"失敗率.{0,12}\d+\s?%", stop): bad.append("一週計畫部署大約 3 次，壞一次就是 33%；失敗率的百分比門檻等於「壞一次」，改用次數或嚴重度")
    if back and not (made and made + timedelta(14) <= back <= END): bad.append("回看日要在決定後至少兩週、第一季結束之前")
    if back and not workday(back): bad.append(f"回看日 {back} 不是上班日")
    for w in LATER:
        if w in text: bad.append(f"用了那天還不知道的事：{w}")
    return bad


def talk(text):
    bad, prev, caught = [], None, 0
    src = SOURCES["T01"].read_text(encoding="utf-8")
    said = "\n".join(s for w, s in turns(src) if w == "承恩")
    ts = turns(text)
    first = next((s for w, s in ts if w == "你"), "")
    if any(re.search(r"做到哪|進度|單|幾號|日期", q) for q in re.findall(r"[^。，？！]*？", first)): bad.append("第一句還是在問進度")
    if sum(w == "承恩" for w, _ in ts) < 5: bad.append("承恩說不到五句，這是一段宣布，不是對話")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, l in enumerate(lines):
        if not (m := re.match(r"^> 接住「([^」]+)」", l)): continue
        before = next((x for x in reversed(lines[:i]) if re.match(r"^(你|承恩)：", x)), "")
        after = next((x for x in lines[i + 1:] if not x.startswith(">")), "")
        if m[1] not in said: bad.append(f"「{m[1]}」不是承恩在 T01 說的話"); continue
        if not before.startswith("承恩：") or m[1] not in before: bad.append(f"接住「{m[1]}」要緊接在承恩說那句話之後"); continue
        if not after.startswith("你："): bad.append(f"「{m[1]}」之後沒有你的回應"); continue
        if PERIOD.match(after[2:]): bad.append(f"「{m[1]}」之後接的是句點：{after[2:14]}"); continue
        caught += 1
    if caught < 3: bad.append(f"只接住 {caught} 句，至少 3 句")
    mine = " ".join(s for w, s in ts if w == "你")
    if not re.search(r"最近一次|哪一天|哪幾|幾天|幾次|幾個", mine): bad.append("沒有一題問得出日期或次數，對方可以一路回答「還好」")
    for w in PROMISE:
        if w in mine: bad.append(f"給了做不到的保證：{w}")
    for w in GUESS:
        if w in mine: bad.append(f"把猜測說出口了：{w}")
    for w in LATER:
        if w in text: bad.append(f"用了那天還不知道的事：{w}")
    due = [one(l) for l in lines if l.startswith("> 我答應：")]
    if not any(due): bad.append("結尾沒有「> 我答應：做什麼，YYYY-MM-DD」")
    for d in filter(None, due):
        if not (TALK <= d <= END and workday(d)): bad.append(f"答應的日期 {d} 不是第一季剩下的上班日")
    return bad


def plan(rows, sig):
    bad, by = [], {p: [r for r in rows if r["phase"] == p] for p in ("30", "60", "90")}
    for p, name in (("30", "補聽"), ("60", "改一件小事"), ("90", "說出方向")):
        if not by[p]: bad.append(f"沒有第 {p} 天那一段（{name}）")
    for k, n in Counter(r["id"] for r in rows).items():
        if n > 1 or not re.fullmatch(r"P\d{2}", k): bad.append(f"編號「{k}」重複或格式不是 P01")
    if len(by["60"]) > 1: bad.append(f"第 60 天排了 {len(by['60'])} 件改變，一次一件才知道是哪件有用")
    for p in ("俊傑", "怡安"):
        if not any(p in r["action"] for r in by["30"]): bad.append(f"第 30 天那一段沒有補談{p}（背景寫著還沒談）")
    for r in rows:
        t, d = r["id"], one(r["due"])
        if r["phase"] not in by: bad.append(f"{t} 的 phase 要是 30、60、90")
        if not d or not TALK <= d <= END: bad.append(f"{t} 的日期要在 2026-02-26 到 2026-04-02 之間")
        elif not workday(d): bad.append(f"{t} 排在 {d}，那天放假")
        if not r["who"] or any(w in r["who"] for w in NOBODY) or re.search("[、和與]", r["who"]): bad.append(f"{t} 沒有指名一個人：「{r['who']}」")
        if len(r["action"]) < 6 or vague(r["action"]): bad.append(f"{t} 的做法是空的或空話：{r['action'][:14]}")
        if len(r["see"]) < 6 or vague(r["see"]): bad.append(f"{t} 沒寫看到什麼算做到")
        if not ids(r["signals"]): bad.append(f"{t} 沒有對到任何一條訊號，為什麼要做？")
        for i in ids(r["signals"]):
            if i not in sig: bad.append(f"{t} 引用了不存在的 {i}")
    if by["90"] and not any("不做" in r["action"] + r["see"] for r in by["90"]): bad.append("第 90 天的方向沒有寫這一隊不做什麼")
    total, cut, have = 0.0, Counter(), Counter()
    for r in rows:
        t = r["id"]
        try: h = float(r["hours"] or 0)
        except ValueError: bad.append(f"{t} 的 hours 要是每週增減的小時數"); continue
        total += h
        if h < 0: cut[r["category"]] -= h
        if bool(h) != bool(r["category"]): bad.append(f"{t} 的 category 和 hours 要一起寫")
    for x in load("calendar"):
        if x["week"] == "2026-01-12": have[x["category"]] += hours(x["start"], x["end"])
    for k, h in cut.items():
        if k in ("一對一", "規劃與寫作"): bad.append(f"拿時間拿到「{k}」頭上，這兩類是要保住的")
        elif h > have[k]: bad.append(f"「{k}」一週只有 {have[k]:.1f} 小時，拿不出 {h:.1f}")
    if not cut: bad.append("每週時間只有加、沒有減，多的會跑到晚上")
    if total > 0: bad.append(f"每週淨增加 {total:.1f} 小時，沒有說從哪裡來")
    return bad


def check(folder):
    p = Path(folder)
    sig_rows, c1 = table(p / "signals.csv", SIG_COLS)
    plan_rows, c2 = table(p / "plan.csv", PLAN_COLS)
    dec, one_on_one = ((p / n).read_text(encoding="utf-8") for n in ("decision.md", "one_on_one.md"))
    out = [("表格", f"signals.csv 少了欄位 {c}") for c in c1] + [("表格", f"plan.csv 少了欄位 {c}") for c in c2]
    if out: return out
    sig = {r["id"]: r for r in sig_rows}
    out += [("盤點", x) for x in signals(sig_rows)] + [("決定", x) for x in decision(dec, sig)]
    try: out += [("一對一", x) for x in talk(one_on_one)]
    except ValueError as e: out.append(("一對一", str(e)))
    out += [("計畫", x) for x in plan(plan_rows, sig)]
    back, due = one(fields(dec).get("回看日", "")), {one(r["due"]) for r in plan_rows}
    if back and back not in due: out.append(("銜接", f"決定的回看日 {back} 沒有排進計畫"))
    for l in one_on_one.splitlines():
        if l.startswith("> 我答應：") and one(l) and one(l) not in due: out.append(("銜接", f"對承恩答應的 {one(l)} 沒有排進計畫"))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：check.py 資料夾"); sys.exit(2)
    try: bad = check(sys.argv[1])
    except OSError as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)
    print(f"{sys.argv[1]}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for k, x in bad: print(f"  [{k}] {x}")
    sys.exit(1 if bad else 0)

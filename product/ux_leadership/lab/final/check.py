"""檢查 Final 的六件交付是不是同一個故事：編號接得上、人日加得起來、數字能從資料重算。
用法（在 lab/ 底下）：uv run python final/check.py 目錄　有問題時 exit 1。
它看不見：理由好不好、證據和主張有沒有關係、優先順序對不對、名單上的人是不是真的答應了。"""
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE, LAB = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(LAB / "ch26")]
import check_decision  # noqa: E402  Ch 26 的決策紀錄檢查
import facts  # noqa: E402
from facts import CAP, CEILING, EVIDENCE, SHIP, WORK, rows  # noqa: E402
from lint_goals import lint  # noqa: E402  Ch 21 的目標檢查，會重算現況

split = lambda s: [x.strip() for x in (s or "").split("；") if x.strip()]
size = lambda i: WORK[i]["ui"] + WORK[i]["api"]
DATE = r"\d{4}-\d{2}-\d{2}"
STORIES, TECH = [i for i in WORK if i[0] == "S"], [i for i in WORK if i[0] == "T"]
WHOLE = Counter()
for s in STORIES:
    WHOLE[WORK[s]["bl"]] += size(s)
for r in rows(LAB / "data/backlog.csv"):
    assert WHOLE[r["id"]] == int(r["effort_days"]), f"{r['id']} 和 data/backlog.csv 不同"
LETTERS = set(re.findall(r"^- (M\d)", (HERE / "scenario/letters.md").read_text(encoding="utf-8"), re.M))
ANSWERS = {x for x in check_decision.IDS if x.startswith("I0")}
WEAK = check_decision.WEAK | {"M2", "M3", "M5"} | {b for b in WHOLE}       # 許願、轉述、主張、backlog 備註
check_decision.IDS |= LETTERS | set(WHOLE) | {f"F-{n:02}" for n in range(1, 40)}
ROLES = {"產品負責人", "技術主管", "作業隊 PM", "資源隊 PM", "系統隊 PM", "平台組長", "後端組長", "前端組長", "客服主管", "業務主管", "小安"}
GATE = {"page", "axe", "control", "walk", "flow", "vitals", "words", "dark", "facts"}  # 練習 E 的九類
FIRST, SECOND = ("S31", "S32", "S33", "S34", "S35"), "BL-22"                # 標案兩期
CAUSE = r"流失|離開的客戶|留客|續約率"
EFFECT = r"降低|下降|減少|少掉|留住|挽回|改善|是因為|造成|導致|歸因"
HONEST = r"沒有資料|沒有證據|不知道|不能說|不承諾|不拿|不列|說不出|不要拿"


def day(s):
    try:
        return date.fromisoformat(s or "")
    except ValueError:
        return None


def grade(e):
    """一筆證據 → 強、線索，或錯誤訊息。"""
    name, eq, value = e.partition("=")
    if eq:
        if name not in EVIDENCE:
            return f"沒有「{name}」這個可以重算的數字"
        return "強" if EVIDENCE[name] == value else f"{e} 對不上，重算是 {EVIDENCE[name]}"
    if e in WEAK:
        return "線索"
    return "強" if e in ANSWERS | LETTERS else f"證據 {e} 不存在"


def sections(text, need, err, f):
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    sec = {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    for t in need:
        if len(sec.get(t, "")) < 15:
            err(f, f"缺「{t}」或內容太少")
    return sec


def check(D):
    bad = []
    err = lambda f, m: bad.append(f"{f}  {m}")
    read = lambda f: (D / f).read_text(encoding="utf-8")

    # 一、稽核
    F = "1-findings.csv"
    found = {r["id"]: r for r in rows(D / F)}
    if len(found) < 6:
        err(F, f"只有 {len(found)} 項發現，至少 6 項")
    for i, r in found.items():
        ev = [grade(e) for e in split(r["evidence"])]
        for m in ev:
            if m not in ("強", "線索"):
                err(F, f"{i} {m}")
        if not ev:
            err(F, f"{i} 沒有證據")
        if r["confidence"] not in ("強", "線索", "不知道"):
            err(F, f"{i} confidence 要寫強、線索或不知道")
        if r["confidence"] == "強" and "強" not in ev:
            err(F, f"{i} 寫「強」，證據卻只有線索")
        if r["confidence"] == "強" and re.search(r"離開|流失", r["finding"]):
            err(F, f"{i} 談到客戶離開還寫「強」，手上沒有這種資料")
        if r["severity"] not in "01234" or not r["severity"]:
            err(F, f"{i} 嚴重度要是 0 到 4")
    if not any(r["confidence"] == "不知道" for r in found.values()):
        err(F, "沒有一項是「不知道」：流失的原因沒有人知道，要寫進來")
    F = "1-audit.md"
    audit = read(F)
    sec = sections(audit, ("結論", "最要緊的", "我們不知道的", "範圍與限制"), err, F)
    if not re.search(rf"(?<!\d){len(found)} ?項", sec.get("結論", "")):
        err(F, f"結論沒有寫 {len(found)} 項，和發現表對不上")
    for i in sorted(set(re.findall(r"F-\d\d", audit)) - set(found)):
        err(F, f"{i} 不在發現表裡")
    if miss := [i for i, r in found.items() if r["severity"] == "4" and i not in audit]:
        err(F, f"嚴重度 4 的 {'、'.join(miss)} 沒有出現")
    if "合成" not in audit:
        err(F, "沒有說資料是合成的")

    # 二、目標
    F = "2-goals.json"
    goals = {g.get("id"): g for g in json.loads(read(F))}
    for i, g in goals.items():
        if g.get("kind") == "比例":
            miss = lint(g) if g.get("metric") and g.get("target") is not None else ["還沒填量尺或門檻"]
        else:
            lack = [k for k in ("who", "behavior", "baseline", "target", "deadline", "verify") if not g.get(k)]
            miss = [f"缺 {'、'.join(lack)}"] if lack else []
            if g.get("kind") not in ("是非題", "學習"):
                miss.append("kind 要寫比例、是非題或學習")
        for m in miss:
            err(F, f"{i} {m}")
        if not g.get("from") or set(g["from"]) - set(found):
            err(F, f"{i} 的 from 沒有接到發現表")
    main = [g for g in goals.values() if g.get("main")]
    if len(main) != 1 or main[0].get("kind") != "比例":
        err(F, "主目標要剛好一個，而且是算得出現況的比例")
    for k in ("是非題", "學習"):
        if not any(g.get("kind") == k for g in goals.values()):
            err(F, f"沒有{k}目標：{'有人被擋在門外，完成率看不到' if k == '是非題' else '流失與 AI 都還有不知道的事'}")

    # 三、切片與 backlog
    F = "3-slices.csv"
    month = {r["id"]: r["month"] for r in rows(D / F)}
    if gap := [i for i in STORIES if month.get(i) not in ("1", "2", "3", "以後")]:
        err(F, f"{len(gap)} 張沒有寫月份（1、2、3 或 以後）")
    if odd := sorted(set(month) - set(STORIES)):
        err(F, f"{'、'.join(odd)} 不在 scenario/work.csv")
    F4 = "4-tech.csv"
    tech = {r["id"]: r for r in rows(D / F4)}
    when = {i: int(m) for i, m in month.items() if m in ("1", "2", "3") and i in WORK}
    when |= {i: int(r["month"]) for i, r in tech.items() if r["decision"] == "做" and r["month"] in ("1", "2", "3") and i in WORK}
    for i, m in when.items():
        for n in WORK[i]["needs"]:
            if when.get(n, 9) > m:
                err(F if i[0] == "S" else F4, f"{i} 排在第 {m} 個月，它需要的 {n} {'更晚才做' if n in when else '沒有排'}")
    use = facts.load(D)
    for k, zh in (("ui", "前端"), ("api", "後端")):
        for m in CAP:
            need, have = (sum(x[m2][k] for m2 in CAP if m2 <= m) for x in (use, CAP))
            if need > have:
                err(F, f"到 {SHIP[m]} 要 {need} 天{zh}，累計只有 {have}")
    total = sum(size(i) for i in when)
    if total > CEILING:
        err(F, f"合計 {total} 人日，超過上限 {CEILING:.0f}（M4：最多排九成）")

    F = "3-backlog.csv"
    bl = {r["id"]: r for r in rows(D / F)}
    done = Counter()
    for i in when:
        done[WORK[i]["bl"]] += size(i)
    if gap := [i for i in sorted(WHOLE) if i not in bl]:
        err(F, f"沒有交代：{'、'.join(gap)}")
    linked = {f for g in goals.values() for f in g.get("from") or []}
    for i, r in bl.items():
        if i not in WHOLE:
            err(F, f"{i} 不在工作清單")
            continue
        k, d = r["decision"], r["days"]
        if k not in ("做", "部分", "先查", "不做", "先欠") or not d.isdigit():
            err(F, f"{i} 沒有明確的決定或人日（做、部分、先查、不做、先欠）")
            continue
        if int(d) != done[i]:
            err(F, f"{i} 寫 {d} 人日，切片加起來是 {done[i]}")
        if (k == "做" and done[i] != WHOLE[i]) or (k == "部分" and not 0 < done[i] < WHOLE[i]) or (k in ("不做", "先欠") and done[i]):
            err(F, f"{i} 寫「{k}」，切片排了 {done[i]}／{WHOLE[i]} 人日，說不通")
        if k != "做" and not re.search(r"\d", r["reopen"]):
            err(F, f"{i} 沒有回來的條件，或條件裡沒有數字與日期")
        if int(d) and r["goal"] not in {*goals, "不靠目標"}:
            err(F, f"{i} 對到的目標「{r['goal']}」不存在；對不上就寫「不靠目標」")
        if not split(r["findings"]) or set(split(r["findings"])) - set(found):
            err(F, f"{i} 的 findings 沒有接到發現表")
        if len(r["reason"]) < 8:
            err(F, f"{i} 沒有寫理由")
        linked |= set(split(r["findings"]))
    if miss := [i for i, r in found.items() if r["severity"] in ("3", "4") and i not in linked]:
        err(F, f"嚴重度 3 以上的 {'、'.join(miss)} 沒有任何目標或項目接手")
    order = sorted(int(r["order"]) for r in bl.values() if r["order"].isdigit())
    if order != list(range(1, sum(r["days"] not in ("", "0") for r in bl.values()) + 1)):
        err(F, "order 要從 1 連號，而且只給這一季有人日的項目")

    # 四、技術方案
    if gap := [i for i in TECH if tech.get(i, {}).get("decision") not in ("做", "不做")]:
        err(F4, f"沒有決定做或不做：{'、'.join(gap)}")
    known = {*goals, *found, *WORK}
    for i, r in tech.items():
        if r["decision"] == "做" and i not in when:
            err(F4, f"{i} 要做，卻沒有寫第幾個月")
        if not split(r["supports"]) or set(split(r["supports"])) - known:
            err(F4, f"{i} 沒有說它撐住哪個目標、切片或發現")
        elif r["decision"] == "做" and not any(x in goals or x in when for x in split(r["supports"])):
            err(F4, f"{i} 撐的東西這一季都沒有要做")
        if r["owner"] not in ROLES:
            err(F4, f"{i} 的負責人「{r['owner']}」要是一個角色")
        if not r["stop"] or not re.search(r"\d|S42", r["stop"]):
            err(F4, f"{i} 沒有停損或回來的條件")
    org = {r["id"]: r for r in rows(D / "5-org.csv")}
    for i, g in goals.items():  # 學習目標可以靠電話或測試達成，不一定要寫程式
        if not any(r["goal"] == i and r["days"] not in ("", "0") for r in bl.values()) \
                and not (g.get("kind") == "學習" and any(i in split(r["supports"]) for r in org.values())):
            err("2-goals.json", f"{i} 沒有任何一項工作對到它")
    F = "4-tech.json"
    plan = json.loads(read(F))
    s = plan.get("slo") or {}
    if not isinstance(s.get("slo"), (int, float)) or not 0 < s["slo"] < 100:
        err(F, "SLO 沒有數字")
    else:
        room, used = facts.budget(s["slo"])
        for k, real in (("now", float(EVIDENCE["送出後訂到的比例"][:-1])), ("budget", round(room)), ("used", round(used))):
            if s.get(k) != real:
                err(F, f"slo.{k} 寫 {s.get(k)}，重算是 {real}")
        if used > 100 and any(WORK[i]["bl"] == "BL-01" for i in when):
            err(F, f"SLO {s['slo']}% 第一天就用掉 {used:.0f}% 預算，照政策不能上新功能，卻排了 AI")
    if not s.get("owner") in ROLES or not any(p.get("over", 0) >= 100 and p.get("who") in ROLES for p in s.get("policy") or []):
        err(F, "SLO 沒有負責人，或沒有寫超支之後誰停什麼")
    g = plan.get("gate") or {}
    if set(g.get("block") or []) | set(g.get("warn") or []) != GATE:
        err(F, "gate 的 block 加 warn 要剛好是練習 E 的九類")
    if "BL-08" in {WORK[i]["bl"] for i in when} and not {"axe", "walk"} <= set(g.get("block") or []):
        err(F, "排了無障礙，axe 與 walk 卻只是警告")
    a, b = (day((g.get("baseline") or {}).get(k)) for k in ("created", "due"))
    if not a or not b or not 0 < (b - a).days <= 90:
        err(F, "基準線要有建立日與期限，最長 90 天")
    if (g.get("waiver") or {}).get("dark") != "產品負責人":
        err(F, "dark 類的豁免由產品負責人核可（練習 E、M9）")
    risky = {i for i in when if WORK[i]["bl"] == "BL-01" or i == "S09"}
    flags = plan.get("flags") or []
    if gap := risky - {x for f in flags for x in f.get("covers") or []}:
        err(F, f"{'、'.join(sorted(gap))} 沒有 flag 可以關")
    for f in flags:
        first = min((SHIP[when[x]] for x in f.get("covers") or [] if x in when), default=None)
        if not (day(f.get("drill")) and day(f.get("expires")) and f.get("owner") in ROLES and f.get("off_means")):
            err(F, f"flag {f.get('name')} 缺演練日、到期日、負責人或關掉之後的樣子")
        elif first and f["drill"] > first:
            err(F, f"flag {f['name']} 的關閉演練在上線（{first}）之後")
    F = "4-tech.md"
    doc = read(F)
    sections(doc, ("架構", "設計系統", "品質關卡", "SLO 與放量"), err, F)
    if isinstance(s.get("slo"), (int, float)) and f"{s['slo']}%" not in doc:
        err(F, f"沒有提到 SLO {s['slo']}%，和 4-tech.json 對不上")

    # 五、組織方案
    F = "5-org.csv"
    if gap := {"編組", "擁有權", "設計師", "職缺", "節奏"} - {r["type"] for r in org.values()}:
        err(F, f"還沒有決定：{'、'.join(sorted(gap))}")
    spent = Counter({"小安": sum(u["design"] for u in use.values())})
    for i, r in org.items():
        if not split(r["supports"]) or set(split(r["supports"])) - known:
            err(F, f"{i} 沒有接到技術、切片或目標")
        if r["owner"] not in ROLES:
            err(F, f"{i} 的負責人「{r['owner']}」要是一個角色，不能是大家")
        if not day(r["date"]) or not (r["stop"].startswith("不設停損：") or re.match(DATE + r".+→", r["stop"])):
            err(F, f"{i} 要有日期，以及「日期 狀況 → 改做什麼」的停損")
        for x in filter(None, r["who_days"].split(";")):
            who, _, n = x.partition(":")
            spent[who] += int(n)
    limit = {r["who"]: int(r["days"]) for r in rows(HERE / "scenario/people.csv")} | {"小安": sum(c["design"] for c in CAP.values())}
    for who, n in spent.items():
        if n > limit.get(who, 0):
            err(F, f"{who} 要 {n} 天，這一季只有 {limit.get(who, 0)}")
    owned = Counter(x for r in org.values() if r["type"] == "擁有權" for x in split(r["supports"]))
    for i in when:
        if i[0] == "T" and owned[i] != 1:
            err(F, f"{i} 上線之後{'沒有主人' if not owned[i] else '有兩個主人'}")
    if sum(r["type"] == "職缺" for r in org.values()) > 1:
        err(F, "人資只核准一個職缺（M8）")

    # 決策紀錄
    bid = None
    for F, who in (("DR-AI.md", "產品負責人"), ("DR-TENDER.md", "技術主管")):
        text = read(F)
        d = dict(re.findall(r"^- ([^：]+)：(.+)$", text, re.M))
        for m in check_decision.check(text)[0]:
            err(F, m)
        if d.get("決定人") != who:
            err(F, f"決定人是「{d.get('決定人', '')}」，M9 指定的是{who}")
        said = d.get("決定", "")
        if F == "DR-AI.md":
            want = bl.get("BL-01", {}).get("decision") or "？"
            if not said.startswith(want) or (done["BL-01"] and f"{done['BL-01']} 人日" not in said):
                err(F, f"決定要以「{want}」開頭並寫 {done['BL-01']} 人日，和 backlog 一致")
        else:
            bid = {"投標": True, "不投標": False}.get(said.split("。")[0])
            if bid is None:
                err(F, "決定要以「投標。」或「不投標。」開頭")
    if bid:
        if late := [i for i in FIRST if i not in when]:
            err("DR-TENDER.md", f"說要投標，第一期的 {'、'.join(late)} 卻沒有排")
        if bl.get(SECOND, {}).get("decision") != "先欠":
            err("3-backlog.csv", f"說要投標，{SECOND} 第二期 {WHOLE[SECOND]} 人日要寫「先欠」")

    # 六、一頁提案
    F = "6-proposal.md"
    text = read(F)
    sec = sections(text, ("要你決定的事", "三方壓力，各得到什麼", "現況與目標", "這一季做", "這一季不做", "代價", "我們不知道的事", "什麼時候回來"), err, F)
    if (n := len(re.sub(r"\s", "", text))) > 1100:
        err(F, f"{n} 字，超過一頁（1100 字）")
    said = {i: int(d) for i, d in re.findall(r"〔(BL-\d\d|技術)〕(\d+) 人日", sec.get("這一季做", ""))}
    real = {i: n for i, n in done.items() if n and i} | {"技術": done[""]}
    for i in sorted(said.keys() | real.keys()):
        if said.get(i, 0) != real.get(i, 0):
            err(F, f"{i} 提案寫 {said.get(i, 0)} 人日，計畫是 {real.get(i, 0)}")
    if f"{total} 人日" not in sec.get("要你決定的事", ""):
        err(F, f"「要你決定的事」沒有寫總共 {total} 人日")
    if bid and f"{WHOLE[SECOND]} 人日" not in sec.get("要你決定的事", ""):
        err(F, f"沒有告訴對方，投標等於先欠第二期 {WHOLE[SECOND]} 人日")
    for w in ("標案", "AI", "流失"):
        if w not in sec.get("三方壓力，各得到什麼", ""):
            err(F, f"三方壓力漏了「{w}」")
    for v in (main[0].get("baseline"), main[0].get("target")) if main else ():
        if v is not None and f"{v}%" not in text:
            err(F, f"找不到主目標的數字 {v}%")
    if not re.search(DATE, sec.get("什麼時候回來", "")):
        err(F, "「什麼時候回來」沒有日期")
    ok = allowed(goals, s, done, total)
    for line in text.splitlines():
        for num, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?) ?(%|人日|家|張|次|萬)", line):
            if float(num.replace(",", "")) not in ok[unit] and "〔假設〕" not in line:
                err(F, f"「{num}{unit}」不是從資料或計畫算出來的；是猜的就標〔假設〕")

    # 每一份都查：不能暗示流失和體驗有關
    for p in sorted(D.iterdir()):
        for t in re.split(r"[。；\n]", p.read_text(encoding="utf-8")) if p.suffix in (".md", ".csv", ".json") else ():
            if re.search(CAUSE, t) and re.search(EFFECT, t) and not re.search(HONEST, t):
                err(p.name, f"「{t.strip()[:24]}…」暗示流失和體驗有關，手上沒有資料")
    kinds = Counter(r["decision"] for r in bl.values())
    print(f"{D}：{len(found)} 項發現、{len(goals)} 個目標、{len(bl)} 項 backlog（{'、'.join(f'{k} {n}' for k, n in kinds.items() if k)}）、"
          f"研發 {total}／{CEILING:.0f} 人日、組織 {len(org)} 項")
    return bad


def allowed(goals, slo, done, total):
    """提案裡可以出現的數字：資料重算得到的，加上計畫自己的合計。"""
    ok = {u: set() for u in ("%", "人日", "家", "張", "次", "萬")}
    for v in EVIDENCE.values():
        if m := re.fullmatch(r"([\d.]+)(%|家|次)", v):
            ok[m[2]].add(float(m[1]))
    ok["張"] |= {float(v) for k, v in EVIDENCE.items() if k.startswith("UX-")} | {240.0}
    for g in goals.values():
        if g.get("kind") == "比例":
            now = g.get("baseline") or 0
            ok["%"] |= {float(v) for v in (now, g.get("target")) if v is not None}
            ok["%"].add(round(now + 196 * (2 * now / 100 * (1 - now / 100) / len(facts.A)) ** 0.5, 1))   # 和雜訊分得開的界線
    ok["%"] |= {float(slo[k]) for k in ("slo", "used", "now") if isinstance(slo.get(k), (int, float))}
    gone, talk = {r["tenant"] for r in facts.CHURN}, {r["tenant"] for r in facts.TICKETS if r["ux_id"] != "NA"}
    ok["%"] |= {float(round(100 * len(gone & talk) / len(gone))), float(round(100 * len(talk - gone) / (facts.TENANTS - len(gone))))}
    ok["家"] |= {float(v) for v in (*facts.by_month.values(), *facts.why.values(), facts.USUAL, facts.TENANTS, 5)}   # 5：M3 說過的五家
    ok["人日"] |= {float(v) for v in (*WHOLE.values(), *done.values(), *(size(i) for i in WORK), total, CEILING, 30, 40, sum(size(i) for i in FIRST))}
    ok["萬"] |= {7.0, 33.0, 168.0}                                                                 # Ch 20 的加購估算、M1 的合約金額
    return ok


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("沒有給目錄。用法：uv run python final/check.py final/mine")
        sys.exit(2)
    problems = check(Path(sys.argv[1]))
    for b in problems[: None if "--all" in sys.argv or len(problems) <= 12 else 8]:
        print(f"  ✗ {b}")
    if len(problems) > 12 and "--all" not in sys.argv:
        print(f"  ……還有 {len(problems) - 8} 個，加 --all 看全部")
    print("  PASS" if not problems else f"  FAIL：{len(problems)} 個問題")
    sys.exit(1 if problems else 0)

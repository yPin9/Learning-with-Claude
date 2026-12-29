"""檢查架構決策包。用法：uv run python final/check.py 資料夾
看得到：算錯的數字、排不進去的人日、順序倒過來的工作、斷掉的編號、沒有人接的事、文件之間對不上的地方。
看不到：該不該接、條件談不談得成、風險有沒有漏、你有沒有把最不利的事放在前面。接、有條件接、不接都可以過。
結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import importlib.util
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path[:0] = [".", "practice-e", "final"]
import draw
import facts
import sizes
from ch03 import lint_scenarios
from ch32 import adr_lint
from ch33 import model as c4
from ch38 import onepager_lint
from sdlab import costs, doc

spec = importlib.util.spec_from_file_location("practice_a", "practice-a/check.py"); A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)   # 借用算式與數字的讀法

TODAY, GO_LIVE, PEAK = date(2027, 1, 28), date(2027, 4, 1), date(2027, 6, 18)
AWAY = (date(2027, 4, 1), date(2027, 5, 31))                       # 文彬請假
FREEZE = [(date(2027, 3, 25), date(2027, 4, 8), "大象切換"), (date(2027, 6, 11), date(2027, 6, 25), "六月檔期")]
QUARTER = {"Q1": (date(2027, 1, 1), date(2027, 3, 31)), "Q2": (date(2027, 4, 1), date(2027, 6, 30)), "Q3": (date(2027, 7, 1), date(2027, 9, 30))}
FILES = ("1-inputs.md", "2-architecture.md", "model.json", "4-plan.json", "5-cost.md", "6-risks.md", "7-onepager.md")
WAYS, TREAT = ("有條件接", "接", "不接"), ("接受", "改寫", "之後再談", "不接受")
CLAUSES = [f"E{i}" for i in (*range(1, 11), 12, 13)]
NEEDS = {"E2": "T02 T03", "E3": "T01", "E5": "T09", "E7": "T06", "E12": "T25", "E13": "T26"}        # 答應這一條，至少要先做完什麼
OPEN = {"PGX": "T13", "負代收": "T13", "藍鯨多件": "T16", "水獺取消": "T14", "H2": "T13"}                # 練習 C 留下的五題，各卡住哪一家
PEOPLE = "你 佳穎 文彬 阿倫 若薇 柏翰 思妤 沛珊 宜蓁 國棟 雅筑".split()
REF = r"(?<![A-Za-z0-9])(?:QS\d+|INC-\d+|ADR-\d+|S\d\d-A\d+|[DEFGMNRTW]\d+)(?!\d)"
flat = lambda t: re.sub(r"[\s*`]", "", t or "")
num = lambda t: float(m[0].replace(",", "")) if (m := re.search(r"[-+−]?\d[\d,]*(?:\.\d+)?", (t or "").replace("−", "-"))) else None


def when(t):
    try: return date.fromisoformat(m[0]) if (m := re.search(r"\d{4}-\d{2}-\d{2}", t or "")) else None
    except ValueError: return None


def pick(text, column): return [r for t in doc.tables(text) if column in t[0] for r in t]


def inputs(text, P, need):
    """一、設計輸入。不接的話，只要條文處置和兩條粗估。"""
    take = P["decision"] != "不接"; T = {t["id"]: when(t["done"]) for t in P["tasks"]}; G = pick(text, "算式")
    need(len(G) >= (4 if take else 2), f"粗估只有 {len(G)} 條")
    for g in G:
        n = g.get("編號"); lo, mid, hi = (A.number(g.get(k, "")) for k in ("最低", "最可能", "最高")); got = A.compute(g["算式"])
        if not need(None not in (lo, mid, hi) and got is not None, f"{n} 的三個數字或算式讀不懂"): continue
        need(abs(got - mid) <= .05 * abs(got), f"{n} 的算式算出 {got:,.1f}，表上寫 {mid:,.1f}"); need(lo <= mid <= hi and hi >= lo * 1.1, f"{n} 的範圍不對，或窄到等於假裝確定")
        need(g.get("依據") and g.get("拿來排除什麼"), f"{n} 沒有依據，或沒說拿來排除什麼")
    if take:
        need(any(re.search("跨境|離島", g.get("問什麼", "")) for g in G), "粗估沒有算到離島或跨境")
        path = Path(P["_dir"]) / "1-inputs.md"; s = lint_scenarios.check(path); need(s.checked, "沒有品質情境")
        for b in s.bad: need("不存在的依據：E12" in b or "不存在的依據：E13" in b, f"情境：{b}")
        need(len(pick(text, "刺激")) >= 5, "品質情境至少 5 條"); L = pick(text, "級別"); need(len(L) >= 5, "一致性分級至少 5 列")
        for w, k in (("貨款", "一級"), ("已退回", "二級")): need(any(w in x["資料與用途"] and x["級別"] == k for x in L), f"{w}應該有一列是{k}")
    D = {x["條文"]: x for x in pick(text, "處置")}
    for c in CLAUSES:
        x = D.get(c)
        if not need(x and x["處置"] in TREAT and len(x.get("寫成什麼", "")) >= 8, f"{c} 沒有處置，或沒寫清楚"): continue
        if not take: need(x["處置"] == "不接受" or "如果" in x["寫成什麼"], f"決定是不接，{c} 卻還是「{x['處置']}」；想留條件，用「如果……」寫"); continue
        if x["處置"] not in ("接受", "改寫"): continue
        go = when(x.get("從哪天起")); on = re.findall(r"T\d+", x.get("靠哪些工作", "")); need(go, f"{c} 答應了，沒寫從哪天起")
        for t in sorted({*on, *NEEDS.get(c, "").split()}):
            need(t in on, f"{c} 要靠 {t}（{B[t]['name'] if t in B else '不存在'}），表上沒寫")
            need(t in T, f"{c} 靠 {t}，計畫裡卻沒有排") and go and need(T[t] <= go, f"{c} 從 {go} 起算，{t} 卻要到 {T[t]} 才好")
    if P["decision"] == "有條件接": need(any(x["處置"] in ("之後再談", "不接受", "改寫") for x in D.values()), "寫了有條件接，十二條卻全部照原文接受")


def plan(P, risks, need):
    """四、計畫：額度、順序、凍結期、單向門、請假、未決問題。"""
    take = P["decision"] != "不接"; T, later = {t["id"]: t for t in P["tasks"]}, {t["id"]: t for t in P["deferred"]}; done = {k: when(t["done"]) for k, t in T.items()}
    for k in B: need((k in T) + (k in later) == 1, f"{k}（{B[k]['name']}）沒有排，也沒有說延後或不做")
    for k in {*T, *later} - set(B): need(False, f"計畫裡有 backlog.csv 沒有的 {k}")
    if not need(all(done.values()), "有工作沒有合法的完成日"): return
    for q, (a, b) in QUARTER.items():
        s = sum(B[k]["days"] for k, x in done.items() if k in B and a <= x <= b); need(s + (P["buffer"].get(q) or 0) <= facts.CAPACITY[q], f"{q} 排了 {s:g} 人日，加上留白 {P['buffer'].get(q) or 0:g}，超過 {facts.CAPACITY[q]}")
        need(P["buffer"].get(q) is not None, f"{q} 沒寫留白多少；可以是 0，但要寫出來")
    need(P["buffer"].get("why"), "沒說為什麼留這些白")
    hand = {t: (h, when(h["by"])) for h in P["handover"] for t in h["tasks"]}
    for k, x in done.items():
        t, b = T[k], B.get(k)
        if not b: continue
        need(x >= TODAY or t.get("already"), f"{k} 的完成日 {x} 已經過了"); need(t.get("owner") in PEOPLE, f"{k} 沒有負責的人")
        for d in b["after"]: need(d in done and done[d] <= x, f"{k} 要等 {d}（{B[d]['name']}），順序倒了")
        if b["ships"]:
            for a, z, n in FREEZE: need(not a <= x <= z, f"{k} 在 {x} 上線，落在{n}前後一週") if take or n == "六月檔期" else None
        if AWAY[0] <= x <= AWAY[1]:
            need(t["owner"] != "文彬", f"{k} 排給文彬，那天文彬請假")
            if b["knows"] == "文彬" != t["owner"]: h, by = hand.get(k, ({}, None)); need(by and by < AWAY[0] and h.get("to") == t["owner"] and h.get("proof"), f"{k} 只有文彬懂，請假期間要做，卻沒有在三月底前交接給{t['owner']}，或沒寫怎麼證明交接好了")
    if "T21" in done and "T18" in done: need(done["T21"] >= done["T18"] + timedelta(14), "T21 是單向門：山羌切換滿兩週之前，舊的原始訊息一筆都不能刪")
    for k, t in later.items(): need(len(t.get("cost", "")) >= 8, f"{k} 延後了，沒寫代價"); need(when(t.get("review")) or t.get("never"), f"{k} 延後了，沒寫哪一天再看")
    for k, stop in OPEN.items():
        q = next((x for x in P["open_questions"] if x["id"] == k), None)
        if not need(q, f"練習 C 留下的「{k}」沒有處理"): continue
        by = when(q.get("by")); need(by and by >= TODAY and q.get("ask") and q.get("default") and q.get("changes"), f"「{k}」要有問誰、還沒過的期限、沒有答案時照什麼做、答案會改變什麼")
        if by and stop in done: need(by < done[stop], f"「{k}」卡住 {stop}，期限 {by} 卻晚於切換日 {done[stop]}")
        if by and q.get("ask") == "文彬": need(by < AWAY[0], f"「{k}」要問文彬，期限要在請假之前")
    if take:      # 六月撐不撐得住：可以不解決，但要在風險表明說
        peak = [k for k in ("T22", "T23", "T24") if k in done and done[k] < PEAK - timedelta(7)]; full = facts.used("32 個位置" if "T23" in peak else "16 個位置＋查詢頁快取" if "T24" in peak else "16 個位置", .5)
        late = sizes.lag("六月加大象", *((3, 3) if "T22" in peak else (1, 1)))[0]; said = lambda k: len(P.get("not_covered", {}).get(k, "")) >= 10 and flat(P["not_covered"][k]) in flat(risks)
        need(late <= 5 or said("匯入"), f"六月檔期狀態最多晚 {late:.0f} 分鐘。可以不解決，但要寫進 6-risks.md，並把那句話抄進 not_covered 的「匯入」")
        need(full <= .9 or said("主庫"), f"索引如果剩五成，六月主庫占用 {full:.0%}。可以不解決，但要寫進 6-risks.md，並把那句話抄進 not_covered 的「主庫」")


def architecture(text, m, P, need):
    for b in c4.check(m).bad: need(False, f"圖：{b}")
    need(flat(draw.draw(m)) in flat(text), "2-architecture.md 裡的圖和 model.json 不一樣；重跑 practice-e/draw.py 再貼一次"); need(when(m["checked"]) == TODAY, "圖的核對日期不是今天（2027-01-28）")
    T = {t["id"] for t in P["tasks"]}; e = m["elements"]; need("importer" not in c4.waiting_on(m, "channels") or "T02" not in T, "計畫拆開了匯入與通知，圖上的匯入器卻還在等通知供應商")
    need((e["replica"]["zone"] != e["db"]["zone"]) == ("T10" in T), "副本在圖上的位置，和計畫有沒有搬（T10）對不上")
    rows = pick(text, "狀態最多晚 分"); need(len(rows) >= 2, "沒有延遲的數字表")
    for x in rows:
        n, a, b = x["情境"], num(x["匯入"]), num(x["發送"])
        if not need(n in sizes.FLOWS and (a and b or "同步" in x["匯入"]), f"延遲表有一列讀不懂：{n}"): continue
        v = sizes.lag(n, int(a) if a else None, int(b) if b else None)[0]; got = num(x["狀態最多晚 分"]); need(got is not None and abs(got - v) <= 1.5, f"{n}、匯入 {x['匯入']}：狀態應該最多晚 {v:.0f} 分，表上寫 {x['狀態最多晚 分']}")
    rows = pick(text, "剩五成"); need(rows, "沒有占用表；索引剩四成還是五成，兩種都要列")
    for x in rows:
        if not need(x["做法"] in facts.WAYS, f"占用表的做法讀不懂：{x['做法']}"): continue
        for c, f in (("剩四成", .4), ("剩五成", .5)): v = facts.used(x["做法"], f, x.get("流量") or "檔期，加上大象") * 100; need(num(x[c]) is not None and abs(num(x[c]) - v) <= 1.5, f"{x['做法']}、{c}：占用應該是 {v:.0f}%，表上寫 {x[c]}")


def cost(text, P, need):
    """五、每一列照「設定」重算。★ 是你要談的那一組條件。回傳表上所有金額。"""
    seen, star = [], []
    for x in pick(text, "設定"):
        try: k = {a: (v if a == "簡訊誰付" else float(v)) for a, v in (p.split("=") for p in x["設定"].replace("`", "").split())}; c, left, even = facts.money(**k)
        except (ValueError, TypeError): need(False, f"「{x['條件']}」的設定讀不懂：{x['設定']}"); continue
        n = x["條件"]; seen.append(k); need(num(x["每件成本"]) is not None and abs(num(x["每件成本"]) - c) <= .002, f"「{n}」每件成本應該是 {c:.3f}，表上寫 {x['每件成本']}")
        need(num(x["每月剩 萬"]) is not None and abs(num(x["每月剩 萬"]) - left / 1e4) <= 1, f"「{n}」每月應該剩 {left / 1e4:+.0f} 萬，表上寫 {x['每月剩 萬']}")
        if n.startswith("★"): star.append((k, left))
    need(any(not k.get("跨境") and k.get("簡訊", .2) == .2 for k in seen), "沒有算照原文的那一列"); need(any(k.get("跨境") for k in seen), "沒有算含跨境的那一列"); need(any(k.get("升級") for k in seen), "沒有任何一列算到主庫換大")
    if P["decision"] != "不接" and need(star, "用 ★ 標出你要談的那一組條件"):
        worst = min(v for _, v in star); why = re.search(r"^願意賠的理由：(.+)$", text, re.M)
        need(worst >= 0 or (why and len(why[1]) >= 20 and "佳穎" in why[1] and re.search(r"\d", why[1])), f"★ 每月剩 {worst / 1e4:+.0f} 萬。可以賠，但要有一行「願意賠的理由：」，寫出金額上限與佳穎要同意什麼")
    need(re.search("沒有算", text), "沒寫這張表沒有算什麼")


def risks(text, adrs, take, need):
    R = pick(text, "早期訊號"); need(len(R) >= 5, f"風險只有 {len(R)} 條，至少 5 條")
    for x in R:
        n = x.get("編號"); need(all(x.get(c) for c in ("風險", "可能性", "影響", "處置")), f"{n} 沒填完"); need(re.search(r"\d", x["早期訊號"]), f"{n} 的早期訊號沒有數字"); need(any(p in x.get("負責", "") for p in PEOPLE) and when(x.get("期限")), f"{n} 沒有負責的人或期限")
    for w in ("國棟", "文彬", *(["M1"] if take else [])): need(any(w in "".join(x.values()) for x in R), f"風險表沒有處理和「{w}」有關的事")
    W = {i: x for x in pick(text, "觸發條件") for i in re.findall(r"ADR-(\d{4})", x.get("決定", ""))}
    for a in adrs:
        x = W.get(a["id"]); d = adr_lint.day(adr_lint.field(a["sec"].get("檢查日", ""), "下次"))
        if need(x, f"觸發條件表沒有 ADR-{a['id']}"): need(re.search(r"\d", x["觸發條件"]) and any(p in x.get("誰看", "") for p in PEOPLE), f"ADR-{a['id']} 的觸發條件沒有數字，或沒有人看"); need(when(x.get("檢查日")) == d, f"ADR-{a['id']} 的檢查日是 {d}，觸發條件表寫 {x.get('檢查日')}")


def onepager(path, P, money_text, need):
    for b in onepager_lint.check(path).bad: need(False, f"一頁：{b}")
    text = path.read_text(encoding="utf-8"); rows = pick(text, "選項"); best = next((x["選項"] for x in rows if "建議" in x["選項"]), "")
    need(best.startswith({"有條件接": "有條件接", "接": "照", "不接": "不做"}[P["decision"]]), f"計畫的決定是「{P['decision']}」，一頁建議的卻是「{best}」")
    ok = {round(abs(num(x["每月剩 萬"]) or 0)) for x in pick(money_text, "設定")} | {21, 42}
    for a in re.findall(r"每月[^。|，、；\d]{0,10}(\d+(?:\.\d+)?)\s*萬", text): need(round(float(a)) in ok, f"一頁寫每月 {a} 萬，成本表裡沒有這個數字")
    need(re.search("只算|沒有算", text), "一頁提到金額，沒說算到哪一層"); need("國棟" in text, "國棟已經口頭答應的事，一頁上沒有交代")
    need(re.search(r"1/29|1 月 29", text), "一頁沒寫 1/29 要回什麼")


def check(folder):
    d = Path(folder); r = doc.Report(d.name); need = lambda ok, msg: (r.need(bool(ok), msg), bool(ok))[1]
    if not d.is_dir() or not any(d.iterdir()): return r
    if not all([need((d / f).exists(), f"少了 {f}") for f in FILES]): return r
    text = {f: (d / f).read_text(encoding="utf-8") for f in FILES}
    try: P, m = json.loads(text["4-plan.json"]), json.loads(text["model.json"])
    except ValueError as e: need(False, f"JSON 讀不懂：{e}"); return r
    if not need(P.get("decision") in WAYS, f"decision 要是{'、'.join(WAYS)}其中之一"): return r
    P["_dir"] = str(d); every = []; want = 1 if P["decision"] == "不接" else 3
    if list((d / "adr").glob("[0-9]*.md")):
        for b in adr_lint.check([d / "adr"], TODAY).bad: need(False, f"ADR：{b}")
        every = [adr_lint.load(p) for p in sorted((d / "adr").glob("[0-9]*.md"))]
    need(len(every) >= want, f"新的 ADR 有 {len(every)} 份，至少 {want} 份"); need(all(a["id"] >= "0021" for a in every), "0020 以前的編號都用掉了，新的從 0021 起")
    left = [f"adr：{len(r.bad)}"]
    for name, part in (("1-inputs.md", lambda: inputs(text["1-inputs.md"], P, need)), ("2-architecture.md", lambda: architecture(text["2-architecture.md"], m, P, need)), ("4-plan.json", lambda: plan(P, text["6-risks.md"], need)),
                       ("5-cost.md", lambda: cost(text["5-cost.md"], P, need)), ("6-risks.md", lambda: risks(text["6-risks.md"], every, P["decision"] != "不接", need)), ("7-onepager.md", lambda: onepager(d / "7-onepager.md", P, text["5-cost.md"], need))):
        before = len(r.bad)
        try: part()
        except Exception as e: need(False, f"{name} 缺欄位或格式不對：{type(e).__name__} {e}")
        left.append(f"{name[0]}：{len(r.bad) - before}")
    whole = "\n".join([*text.values(), *(a["text"] for a in every)]); own = set(re.findall(r"^\| (?:★ ?)?((?:QS|[GR])\d+) \|", whole, re.M))
    ok = own | set(lint_scenarios.known()) | {x["id"] for f in ("incidents.csv", "decisions.csv") for x in costs.read(f)} | set(B) | {"E12", "E13", "W1", "W2"} | {f"{p}{i}" for p, n in (("M", 5), ("N", 14), ("F", 11), ("QS", 8), ("G", 6)) for i in range(1, n + 1)} | {f"ADR-{i:04d}" for i in range(1, 21)} | {f"ADR-{a['id']}" for a in every}
    for x in sorted(set(re.findall(REF, whole)) - ok): need(False, f"引用了不存在的 {x}" + ("（那是練習 D 才有的條文）" if x == "E11" else ""))
    q = {k: sum(B[t["id"]]["days"] for t in P["tasks"] if t["id"] in B and when(t["done"]) and a <= when(t["done"]) <= z) for k, (a, z) in QUARTER.items()}
    print(f"  決定：{P['decision']}；人日 " + "、".join(f"{k} {v:g}／{facts.CAPACITY[k]}" for k, v in q.items()))
    if r.bad: print(f"  每一份還剩幾項：{'、'.join(left)}")
    return r


B = facts.backlog()
if __name__ == "__main__": doc.run(check)

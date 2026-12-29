"""檢查練習 E 的整包文件。用法：uv run python practice-e/check.py 資料夾
看得到：缺的段落、斷掉的取代鏈、和模型對不上的數字、排錯的先後、說改了卻沒改、互相矛盾的處置、不會叫的規則。
看不到：理由對不對、有沒有真的聽懂留言、你沒寫出來的風險。結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import csv
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path[:0] = [".", "practice-e"]
import draw
import sizes
from ch03 import lint_scenarios
from ch32 import adr_lint
from ch33 import model as c4
from ch34 import doc_lint
from ch35 import fit
from sdlab import costs, doc

HERE, TODAY = Path("practice-e"), date(2027, 1, 22)                  # 評審那天
OLD = Path("ch32/adr/0003-notify-inline.md")
FREEZE = [(date(2027, 3, 25), date(2027, 4, 8), "大象切換"), (date(2027, 6, 11), date(2027, 6, 25), "六月檔期")]
GO_LIVE, FRESH = date(2027, 4, 1), 5                                 # 大象切換日；狀態最多晚幾分鐘（QS1）
PEOPLE = "你 佳穎 文彬 阿倫 若薇 柏翰 思妤 沛珊 宜蓁 國棟 雅筑".split()
CLOSING = ("決定", "最大的風險", "負責人與期限", "仍然不同意的人", "什麼時候重看")
REF = r"(?<![A-Za-z0-9])(?:QS\d+|INC-\d+|ADR-\d+|S\d\d-A\d+|[DELMNW]\d+)(?!\d)"
UNIT = r"(\d[\d,]*(?:\.\d+)?)\s*(分鐘|分|毫秒|秒|人日|萬|則|筆|小時|天|%)"
FILES = ("design.md", "replies.md", "plan.json", "model.json", "rules.csv", "rules.py", "breaks.json")
flat = lambda t: re.sub(r"[\s*`]", "", t)


def when(t):
    try: return date.fromisoformat(m[0]) if (m := re.search(r"\d{4}-\d{2}-\d{2}", t or "")) else None
    except ValueError: return None


def num(t): return float(m[0].replace(",", "")) if (m := re.search(r"\d[\d,]*(?:\.\d+)?", t or "")) else None


def numbers(text):
    """帶單位的數字，例如 (171, 分)。日期與編號沒有單位，不會算進來。表格的單位可能寫在欄名，例如「建置人日」。"""
    cells = [f"{v}{u[0]}" for t in doc.tables(text) for r in t for k, v in r.items() if re.fullmatch(r"[\d,.]+", v) and (u := re.findall(UNIT.split(r"\s*")[-1], k))]
    return {(float(n.replace(",", "")), "分" if u == "分鐘" else u) for n, u in re.findall(UNIT, text + "\n" + "\n".join(cells))}


def known():
    ids = set(lint_scenarios.known()) | {r["id"] for f in ("incidents.csv", "decisions.csv") for r in costs.read(f)} | {r["id"] for r in comments()}
    return ids | {f"QS{i}" for i in range(1, 9)} | {f"N{i}" for i in range(1, 15)} | {f"M{i}" for i in range(1, 6)} | {"W1", "W2"} | {f"ADR-{i:04d}" for i in range(1, 20)}


def comments(): return list(csv.DictReader((HERE / "comments.csv").open(encoding="utf-8")))


def adrs(d, need):
    """ADR 的格式與鏈交給 ch32；這裡只看這個練習多要求的：0003 只能改狀態、0018 取代它、至少再一份新的。"""
    if not list((d / "adr").glob("[0-9]*.md")): need(False, "adr/ 裡沒有任何 ADR"); return []
    for b in adr_lint.check([d / "adr"], TODAY).bad: need(False, f"ADR：{b}")
    every = [adr_lint.load(p) for p in sorted((d / "adr").glob("[0-9]*.md"))]; by = {a["id"]: a for a in every}; old = adr_lint.load(OLD)
    if need("0003" in by and "0018" in by, "adr/ 要有 0003（更新過狀態）和 0018"):
        for s in ("背景", "決定", "後果"): need(by["0003"]["sec"].get(s) == old["sec"][s], f"ADR-0003 的「{s}」被改了；接受之後只能改狀態、往下加檢查紀錄")
        need("0003" in by["0018"]["replaces"], "ADR-0018 沒有寫取代 ADR-0003")
    need("0019" not in by, "0019 已經給了變更清單的十秒，新決定從 0020 起"); mine = [a for a in every if a["id"] >= "0018"]
    need(any(a["id"] >= "0020" for a in mine), "少了第二份新 ADR（0020 起）"); return mine


def timing(plan, design, need):
    """計畫的先後順序，以及設計文件的數字表能不能由模型重算。"""
    steps, go = plan["steps"], [when(s["date"]) for s in plan["steps"]]
    if not need(steps and all(go) and go == sorted(set(go)), "plan.json 的 steps 要有日期，而且由早到晚"): return
    need(TODAY < go[0] < GO_LIVE, "第一步要在大象切換之前上線：加上大象，平日 20 點就用掉同步匯入器九成五的能力（練習 A 的 G1）"); need(plan.get("queue") in ("table", "managed"), "queue 要填 table 或 managed")
    for s, x in zip(steps, go):
        for a, b, n in FREEZE: need(not a <= x <= b, f"「{s['what']}」排在{n}前後一週（{x}）")
    w = plan["changes_wait"]; many = [x for s, x in zip(steps, go) if s["importers"] > 1]
    if many:
        need(0 < w["event_tx_seconds"] < w["wait_seconds"], f"變更清單只等 {w['wait_seconds']} 秒，交易卻可以到 {w['event_tx_seconds']} 秒，會漏（ADR-0019）")
        live = when(w["live"]); need(live and live <= many[0], f"{many[0]} 起有多個匯入工作者，但變更清單的等待 {live or '沒有日期'} 才上線，中間會漏")
    s = plan["sender"]; need(0 < s["timeout_seconds"] < s["lease_seconds"], "等供應商的時間要比租期短，不然別人會以為你死了，再送一次")
    rows = [r for t in doc.tables(design) if "收到通知最多晚 分" in t[0] for r in t]; need(rows, "design.md 沒有數字表（欄名照 sizes.py）"); seen = set()
    for r in rows:
        n, a, b = r.get("情境"), num(r.get("匯入")), num(r.get("發送")); size = (int(a), int(b)) if a and b else (None, None)
        if not need(n in sizes.FLOWS and (all(size) or "同步" in r.get("匯入", "")), f"數字表有一列讀不懂：{n}"): continue
        seen.add((n, *size))
        for c, v in zip(("狀態最多晚 分", "收到通知最多晚 分"), sizes.lag(n, *size)):
            got = num(r.get(c)); need(got is not None and abs(got - v) <= 1.5, f"{n}、匯入 {r['匯入']}、發送 {r['發送']}：{c}應該是 {v:.0f}，表上寫 {r.get(c) or '空白'}")
    for s in steps:
        for n in sizes.FLOWS: need((n, s["importers"], s["senders"]) in seen, f"數字表少了「{n}」在「{s['what']}」之後的樣子（匯入 {s['importers']}、發送 {s['senders']}）")
    late, at = sizes.lag("六月加大象", steps[-1]["importers"], steps[-1]["senders"])[0], [s for s, x in zip(steps, go) if x <= GO_LIVE][-1:]
    gaps = [f"最後一步之後，大象的六月檔期狀態仍晚 {late:.0f} 分鐘"] * (late > FRESH) + [f"4/1 時每 {s['every_min']} 分鐘才跑一班，做不到 {FRESH} 分鐘" for s in at if s["every_min"] > FRESH]
    quotes = [q for q in plan.get("not_covered", []) if len(flat(q)) >= 10 and flat(q) in flat(design)]
    for i, g in enumerate(gaps): need(len(quotes) > i, f"{g}。可以不解決，但要在設計文件明說，並把那句話抄進 not_covered")


def picture(m, design, need):
    for b in c4.check(m).bad: need(False, f"圖：{b}")
    if not need(isinstance(m.get("view"), dict) and all(m["view"].get(k) for k in ("question", "reader", "show", "stop")), "model.json 的 view 沒填完"): return
    hit = c4.waiting_on(m, "channels"); need("importer" not in hit, "照你的圖，通知供應商停住，匯入器還是會跟著停"); need(hit, "圖上沒有人把通知交給供應商")
    need("db" in m["view"]["stop"], "圖只問供應商停住；主資料庫停住會多拖倒誰，也要畫"); need(when(m["checked"]) == TODAY, "圖的核對日期不是評審那天")
    need(flat(draw.draw(m)) in flat(design), "設計文件裡的圖和 model.json 不一樣；重跑 draw.py 再貼一次")


def load_rules(d):
    spec = importlib.util.spec_from_file_location("reader_rules", d / "rules.py"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod.CODE


def rules(d, mine, need):
    """規則要在範例程式上是綠的、弄壞會紅、合理的改法不會紅、空資料夾不算通過。"""
    rows, breaks = fit.read(d / "rules.csv"), json.loads((d / "breaks.json").read_text("utf-8")); code = load_rules(d); ids = {f"ADR-{a['id']}" for a in mine}
    need(len(rows) >= 2, f"適應度檢查只有 {len(rows)} 條，至少 2 條"); need(all(r["rule"] in code and r["rule"] not in fit.CODE for r in rows), "rules.csv 的每一條要在 rules.py 的 CODE 裡，編號從 F10 起")
    rows = [r for r in rows if r["rule"] in code and r["rule"] not in fit.CODE]; old = dict(fit.CODE); fit.CODE.update(code)
    judge = lambda root, r: fit.judge(TODAY, root, rules=[r], frozen={}, exceptions=[])
    try:
        for r in rows:
            k = r["rule"]; res = judge(HERE / "shop", r); need(any(i in r["basis"] for i in ids), f"{k} 的依據不是你這次寫的 ADR"); need(all(r[c].strip() for c in ("name", "why", "owner", "when")), f"{k} 少了名稱、理由、負責人或時機")
            need(fit.code(res) == 0, f"{k} 在範例程式上就是紅的，或什麼都沒檢查到：{'、'.join(res[0]['new'])}"); need(fit.code(judge(HERE / "沒有這個", r)) != 0, f"{k} 遇到空的資料夾也說通過")
            for want in ("red", "green"):
                todo = [b for b in breaks if b["rule"] == k and b["expect"] == want]; need(todo, f"{k} 沒有附{'弄壞它的例子' if want == 'red' else '合理、不該被擋的改法'}")
                for b in todo:
                    with tempfile.TemporaryDirectory() as t:
                        root = Path(t) / "shop"; shutil.copytree(HERE / "shop", root); f = root / b["file"]; text = f.read_text("utf-8") if f.exists() else ""
                        if not need(b["old"] in text and b["old"] != b["new"], f"{k}「{b['name']}」沒有改到任何東西"): continue
                        f.write_text(text.replace(b["old"], b["new"]), encoding="utf-8"); got = fit.code(judge(root, r))
                        need((got != 0) == (want == "red"), f"{k}「{b['name']}」應該{'變紅，卻是綠的' if want == 'red' else '放行，卻變紅'}")
    finally: fit.CODE.clear(); fit.CODE.update(old)


def replies(d, text, plan, need):
    rows = {r["留言"]: r for t in doc.tables(text) if "處置" in t[0] for r in t}; say = lambda k: rows.get(k, {}).get("處置", "")
    for c in comments():
        k, r = c["id"], rows.get(c["id"])
        if not need(r and r["處置"] in ("接受", "拒絕", "再問"), f"{k}（{c['who']}）沒有處置，或不是接受、拒絕、再問"): continue
        need(len(flat(r.get("回覆", ""))) >= 12, f"{k} 的回覆太短，對方看不出你有沒有讀懂"); then = r.get("改口條件，或問誰、哪天", "")
        if r["處置"] == "接受":
            found = [m.groups() for x in re.split(r"(?<=」)[、；]\s*(?=[\w./-]+\.\w+「)", r.get("改在哪裡", "")) if (m := re.fullmatch(r"\s*([\w./-]+\.(?:md|json|csv))「(.+)」\s*", x))]; need(found, f"{k} 接受了，但「改在哪裡」沒有寫成 檔名「原句」")
            for f, q in found:
                need(len(flat(q)) >= 6, f"{k} 引的原句太短，看不出是哪一句：「{q}」"); need((d / f).exists() and flat(q) in flat((d / f).read_text("utf-8")), f"{k} 說改了 {f}，但裡面找不到「{q[:16]}…」")
        elif r["處置"] == "拒絕":
            need(re.search(r"\d", r["回覆"]), f"{k} 拒絕了，理由裡沒有數字或編號"); need(len(flat(then)) >= 6, f"{k} 拒絕了，沒寫什麼情況會改口")
        else: need(any(p in then for p in PEOPLE) and (x := when(then)) and x >= TODAY, f"{k} 要再問，沒寫問誰、哪天")
    need(len({flat(r.get("回覆", "")) for r in rows.values()}) == len(rows), "有兩則回覆一模一樣")
    dup = sizes.crash.run(**sizes.crash.WAYS[2][1])[2]; need(say("L02") != "接受", f"L02 接受不得：同一筆交易保證不漏，不保證不重複。Ch 14 送 5,000 則，重複 {dup} 則")
    need(say("L06") != "接受", f"L06 接受不得：匯入 1、發送 3，INC-10 仍晚 {sizes.lag('INC-10', 1, 3)[0]:.0f} 分鐘，和發送 1 一樣")
    for a, b, why in (("L03", "L05", "佇列只能選一種"), ("L08", "L09", "一個說「已送達」也要一直重送，一個說不能收到兩次")): need(not say(a) == say(b) == "接受", f"{a} 和 {b} 互相矛盾，不能都接受：{why}")
    for k, q in (("L03", "table"), ("L05", "managed")): need(say(k) != "接受" or plan.get("queue") == q, f"接受了 {k}，plan.json 的 queue 卻是 {plan.get('queue')}")
    again = {n: x["if_unclear"] for n, x in plan["kinds"].items()}; need(set(again) >= {"已收件", "配送中", "已送達"} and set(again.values()) <= {"resend", "ask"}, "kinds 要有三種通知，if_unclear 填 resend 或 ask")
    need(say("L09") != "接受" or again.get("已送達") == "ask", "接受了 L09，「已送達」卻還是自動重送"); need(say("L08") != "接受" or set(again.values()) == {"resend"}, "接受了 L08，卻有通知不重送")
    need(say("L12") != "接受" or plan["kinds"].get("已收件", {}).get("expire_minutes"), "接受了 L12，「已收件」卻沒有過期時間")
    end = {r["欄位"]: r["這一場的結果"] for t in doc.tables(text) if "這一場的結果" in t[0] for r in t}
    for c in CLOSING: need(end.get(c), f"收場表少了「{c}」")
    need(when(end.get("負責人與期限")) and any(p in end.get("負責人與期限", "") for p in PEOPLE), "收場表的負責人與期限，要有名字和日期"); need(when(end.get("什麼時候重看")), "收場表沒寫哪天重看")


def check(path):
    d = Path(path); r = doc.Report(d.name); need = lambda ok, msg: r.need(bool(ok), msg)
    if not d.is_dir(): return r
    if not all([need((d / f).exists(), f"少了 {f}") for f in FILES]): return r
    design, say = ((d / f).read_text(encoding="utf-8") for f in ("design.md", "replies.md"))
    try: plan, m = (json.loads((d / f).read_text("utf-8")) for f in ("plan.json", "model.json"))
    except ValueError as e: need(False, f"JSON 讀不懂：{e}"); return r
    for b in doc_lint.check(d / "design.md").bad: need(False, f"設計文件：{b}")
    need("草稿" not in (re.search(r"狀態：(.*)", design) or [""])[0], "設計文件的狀態還是草稿，評審之後要更新"); mine = adrs(d, need)
    have = numbers(design)
    for a in mine:
        for n, u in sorted(numbers("\n".join(a["sec"].get(s, "") for s in ("背景", "決定", "後果"))) - have): need(False, f"ADR-{a['id']} 寫了 {n:g} {u}，設計文件裡沒有這個數字")
    for f, part in (("plan.json", lambda: timing(plan, design, need)), ("model.json", lambda: picture(m, design, need)), ("rules", lambda: rules(d, mine, need)), ("replies.md", lambda: replies(d, say, plan, need))):
        try: part()
        except Exception as e: need(False, f"{f} 缺欄位或格式不對：{type(e).__name__} {e}")
    ok = known() | {f"ADR-{a['id']}" for a in mine}
    for x in sorted(set(re.findall(REF, design + say + "".join(a["text"] for a in mine))) - ok): need(False, f"引用了不存在的 {x}")
    return r


if __name__ == "__main__": doc.run(check)

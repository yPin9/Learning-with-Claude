"""一份模型，依照讀的人畫出不同的圖。用法：python ch33/model.py [context|containers|steps|down]
模型是 ch33/model.json；圖不手改，要改就改模型。"""
import json
import sys

sys.path.insert(0, ".")
from sdlab import case, doc
from sdlab.stats import width

VAGUE = {"使用", "呼叫", "資料", "連線", "存取", "溝通", "整合"}      # 兩個字的標籤等於沒寫
MAX_BOXES = 9


def load(path="ch33/model.json"):
    with open(path, encoding="utf-8") as f: return json.load(f)


def pad(text, n): return text + " " * (n - width(text))


def box(lines, inner=None):
    w = inner or max(map(width, lines)); return ["┌" + "─" * (w + 2) + "┐", *("│ " + pad(x, w) + " │" for x in lines), "└" + "─" * (w + 2) + "┘"]


def heading(m, question, readers, key): print(f"【{question}】 讀者：{readers}；資料日期 {m['checked']}\n圖例：{key}")


def outside(m): return {k for k, e in m["elements"].items() if e["kind"] in ("人", "外部")}


def context(m):
    """整個系統只畫一個框，只留和外面的線。"""
    out = outside(m); names = {k: e["name"] for k, e in m["elements"].items()}
    left = [(names[x["from"]], x["says"]) for x in m["lines"] if x["from"] in out and x["to"] not in out]
    right = [(names[x["to"]], m["elements"][x["to"]]["does"]) for x in m["lines"] if x["to"] in out and x["from"] not in out]
    heading(m, "誰靠我們，我們靠誰？", "佳穎", "箭頭＝誰主動找誰；框外＝不歸我們管")
    b = box([m["system"], "包裹追蹤"]); rows = max(len(left), len(right), len(b)); mid = len(b)
    lw = max(width(f"{n}：{s}") for n, s in left)
    for i in range(rows):
        l = pad(f"{left[i][0]}：{left[i][1]}", lw) + " ─▶ " if i < len(left) else " " * (lw + 4)
        r = f" ─▶ {right[i][0]}：{right[i][1]}" if i < len(right) else ""
        print(f"  {l}{b[i] if i < mid else ' ' * width(b[0])}{r}".rstrip())


def containers(m):
    """把系統打開一層：每個可以獨立執行的程式和存資料的地方。"""
    out = outside(m); inside = [k for k in m["elements"] if k not in out]
    assert len(inside) <= MAX_BOXES, "框太多，拆成兩張"
    heading(m, "裡面有哪幾塊，改一個東西要去哪裡？", "新加入的工程師", "一格＝一個能獨立執行的程式，或一個存資料的地方；─▶＝等對方回應；┄▶＝不等")
    for k in inside:
        e = m["elements"][k]; print(f"  [{e['name']}] {e['does']}（{e['tech']}）")
        for x in m["lines"]:
            if x["from"] == k: print(f"      {'─▶' if x['waits'] else '┄▶'} {m['elements'][x['to']]['name']}：{x['says']}（{x['how']}）")


def steps(m):
    """一筆要通知的事件，時間花在哪裡。數字來自 sdlab/case.py。"""
    db, n = case.IMPORT_DB_MS, case.IMPORT_NOTIFY_MS; share = case.NOTICES_PER_PARCEL / case.EVENTS_PER_PARCEL
    heading(m, "檔期晚上八點，匯入器在等誰？", "評審的人", "由上往下是時間；一格 ▓ ＝ 1 毫秒的等待")
    A, B = 14, 32                                                     # 兩條生命線離匯入器幾格
    lane = lambda text, at, tail: print(f"  │{pad(text, at - 1)}{tail}")
    print("  " + pad(pad("匯入器", A - 2) + "主資料庫", B - 2) + "通知供應商")
    lane(" 寫入事件 " + "─" * (A - 13) + "▶", A, "│"); lane("", A, f"{'▓' * db} {db} ms"); lane("◀" + "─" * (A - 2), A, "│")
    lane(" 送通知 " + "─" * (B - 11) + "▶", B, "│"); lane("", B, f"{'▓' * n} {n} ms"); lane("◀" + "─" * (B - 2), B, "│")
    print("  │ 處理下一筆")
    print(f"  每 {case.EVENTS_PER_PARCEL} 筆事件有 {case.NOTICES_PER_PARCEL} 筆要通知：平均一筆 {db + n * share:.1f} ms，其中 {n * share / (db + n * share):.0%} 在等通知供應商")
    print(f"  每秒最多 {case.importer_rate():.0f} 筆；檔期最忙一小時每秒來 {case.per_second(case.EVENTS_PER_PARCEL)[1]:.0f} 筆")


def waiting_on(m, target):
    """target 停住時，沿著「要等」的線往回找，誰會跟著停。"""
    hit, todo = [], [target]
    while todo:
        t = todo.pop(0)
        for x in m["lines"]:
            if x["to"] == t and x["waits"] and x["from"] not in hit: hit.append(x["from"]); todo.append(x["from"])
    return hit


def down(m):
    """拿掉一塊，誰會跟著停；以及哪些東西放在同一個籃子裡。"""
    heading(m, "哪一塊倒了，會拖倒誰？", "評審的人", "只沿著「要等對方」的線往回算；資料變舊不算停")
    names = {k: e["name"] for k, e in m["elements"].items()}; people = {k for k, e in m["elements"].items() if e["kind"] == "人"}
    for k in ("db", "channels", "carriers", "auth", "replica"):
        hit = waiting_on(m, k); print(f"  {pad(names[k], 12)}停住 → {'、'.join(names[h] for h in hit if h not in people) or '沒有程式'}；受影響的人：{'、'.join(names[h] for h in hit if h in people) or '圖上看不出來'}")
    zones = {}
    for e in m["elements"].values():
        if "zone" in e: zones.setdefault(e["zone"], []).append(e["name"])
    for z, v in zones.items(): print(f"  {pad(z, 12)}{'、'.join(v)}")


def check(m, name="模型"):
    r = doc.Report(name); used = {x[k] for x in m["lines"] for k in ("from", "to")}
    for k, e in m["elements"].items():
        r.need(e.get("does"), f"{e['name']}：沒說做什麼"); r.need(k in used, f"{e['name']}：沒有任何線")
        if e["kind"] in ("程式", "資料"): r.need(e.get("tech"), f"{e['name']}：沒寫用什麼技術"); r.need(e.get("zone"), f"{e['name']}：沒寫放在哪裡")
    for x in m["lines"]:
        ends = x["from"] in m["elements"] and x["to"] in m["elements"]
        r.need(ends, f"{x['from']} → {x['to']}：有一端不存在"); r.need(x["says"] not in VAGUE and len(x["says"]) > 2, f"{x['from']} → {x['to']}：標籤「{x['says']}」沒有說在做什麼")
    r.need(m.get("checked"), "沒有寫哪一天核對過"); return r


VIEWS = dict(context=context, containers=containers, steps=steps, down=down)
if __name__ == "__main__":
    m = load(); r = check(m)
    if r.finish(): sys.exit(1)
    for v in sys.argv[1:] or VIEWS: print(); VIEWS[v](m)

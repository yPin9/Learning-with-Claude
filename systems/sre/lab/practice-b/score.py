"""練習 B 的評分器。用法：uv run python practice-b/score.py <資料夾>

資料夾裡要有 rules.json、runbooks.md、decision.md。通過回 0，有問題回 1，讀不到檔案回 2。
"""
import json
import random
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch02.text import pad                                             # noqa: E402
from ch13.lint import problems as page_problems                       # noqa: E402
from ch14.load import is_night, pages                                 # noqa: E402
from srelab import traffic as T                                       # noqa: E402
from srelab.data import rows                                          # noqa: E402
from srelab.slo import Series, burn                                   # noqa: E402

GOAL = json.loads((Path(__file__).resolve().parent / "goal.json").read_text(encoding="utf-8"))
FEB, WEEKS = datetime(2027, 2, 1), 4
OLD = {p["rule"] for p in pages()}
SERVICES = {"checkout": ("order", "seat", "payment"), "browse": ("browse",), "gate": ("gate",)}
EMPTY = {"", "TODO", "待定", "?", "？"}
ACTIONS = {"page": "叫人", "ticket": "開票", "notify": "通知上版的人", "record": "只記錄"}
NEED = {                                                              # 每一種規則要填的數字：(欄位, 最小, 最大)
    "burn": (("long_min", 5, 40320), ("short_min", 1, 40320), ("burn", 0.1, 1e6), ("min_bad", 1, 1e6)),
    "ratio": (("window_min", 1, 40320), ("above", 0, 1), ("min_bad", 1, 1e6)),
    "release": (("within_min", 5, 240), ("min_bad", 1, 1e6), ("times", 1, 1e6)),
    "nodata": (("minutes", 1, 1440),),
}
LOG = {r["id"]: r for r in rows("incidents")}
SHIPS = [(T.minute(r["time"]), r["service"]) for r in rows("changes") if r["kind"] == "code" and r["time"] >= "2027-02-01"]
GATES = [T.minute(t) for t, _, _ in T.ONSALES]
HOUR1 = {m for g in GATES for m in range(g, g + 60)}


class World:
    """一份流量：每條旅程的平日、開賣第一小時、混在一起，各是一個 Series。gone 是指標從哪一分鐘起消失。"""

    def __init__(self, data, gone=()):
        self.n, self.gone, self.s = len(next(iter(data.values()))[0]), dict(gone), {}
        for j, (t, b) in data.items():
            cut = lambda row, keep: [x if (m in HOUR1) == keep else 0 for m, x in enumerate(row)]
            whole = Series(t, b)
            self.s[j] = {"normal": whole, "onsale": whole, "all": whole} if j != "checkout" else {
                "normal": Series(cut(t, False), cut(b, False)), "onsale": Series(cut(t, True), cut(b, True)), "all": whole}


def on(r, w, m):
    """規則 r 在第 m 分鐘結束時成不成立。"""
    if r["kind"] == "nodata":
        return r["journey"] in w.gone and m - w.gone[r["journey"]] >= r["minutes"]
    s = w.s[r["journey"]][r.get("phase", "normal")]
    if r["kind"] == "burn":
        a, b = s.window(m, r["long_min"]), s.window(m, r["short_min"])
        goal = T.TARGET[r["journey"]]
        return a[1] >= r["min_bad"] and burn(*a, goal) > r["burn"] and burn(*b, goal) > r["burn"]
    if r["kind"] == "ratio":
        t, b = s.window(m, r["window_min"])
        return b >= r["min_bad"] and b / t > r["above"]
    start = max((x for x, svc in SHIPS if svc in SERVICES[r["journey"]] and x < m <= x + r["within_min"]), default=None)
    if start is None:                                                 # release：最近沒有上版
        return False
    t, b = s.window(m, m - start)
    return b >= r["min_bad"] and b / t > r["times"] * T.BASE_BAD[r["journey"]]


def rings(r, w, lo, hi):
    """[lo, hi] 之間成立的區段。"""
    out, start = [], None
    for m in range(max(1, lo), min(hi, w.n) + 1):
        if on(r, w, m):
            start = m if start is None else start
        elif start is not None:
            out.append((start, m))
            start = None
    return out + ([(start, min(hi, w.n) + 1)] if start is not None else [])


def merge(found, gap=60):
    """同一條旅程相隔一小時內的呼叫算同一次。found：[(開始, 結束, 規則名)]"""
    out = []
    for a, b, name in sorted(found):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b, name])
    return out


def seen(action, m):
    """有人知道的那一分鐘：叫人與通知是當下；開票在上班時間晚一小時，其他時間等到下一個上班日九點。"""
    if action in ("page", "notify"):
        return m
    t = T.when(m)
    if t.weekday() < 5 and 9 <= t.hour < 18:
        return m + 60
    day = t.replace(hour=9, minute=0) + timedelta(days=t.hour >= 9)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return int((day - T.START).total_seconds() // 60)


# ---------- 表格 ----------
def check_form(d):
    out = []
    if not isinstance(d, dict) or not isinstance(d.get("old"), dict) or not isinstance(d.get("rules"), list):
        return ["最外層要有 old 與 rules"]
    out += [f"舊規則「{x}」沒有決定去處" for x in sorted(OLD - set(d["old"]))]
    out += [f"舊規則裡沒有「{x}」" for x in sorted(set(d["old"]) - OLD)]
    for name, v in d["old"].items():
        if not isinstance(v, dict) or v.get("action") not in ("page", "ticket", "record"):
            out.append(f"舊規則「{name}」的 action 要是 page、ticket、record")
        elif str(v.get("why", "")).strip() in EMPTY:
            out.append(f"舊規則「{name}」沒有寫理由")
    if not d["rules"]:
        out.append("rules 是空的：沒有任何新規則")
    names = Counter(r.get("name") for r in d["rules"] if isinstance(r, dict))
    out += [f"規則名稱重複：{n}" for n, c in names.items() if c > 1]
    for i, r in enumerate(d["rules"]):
        n = r.get("name") if isinstance(r, dict) else None
        if not isinstance(n, str) or n.strip() in EMPTY:
            out.append(f"rules[{i}] 沒有名字")
            continue
        if r.get("kind") not in NEED:
            out.append(f"{n}：kind 要是 {'、'.join(NEED)}")
            continue
        if r.get("journey") not in T.TARGET:
            out.append(f"{n}：journey 要是 {'、'.join(T.TARGET)}")
        if r.get("action") not in (("page", "ticket", "notify") if r["kind"] == "release" else ("page", "ticket")):
            out.append(f"{n}：action {r.get('action')!r} 不能用在這裡")
        if r.get("phase", "normal") not in ("normal", "onsale", "all"):
            out.append(f"{n}：phase 要是 normal、onsale、all")
        for k, lo, hi in NEED[r["kind"]]:
            v = r.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or (k != "burn" and k not in ("above", "times") and v != int(v)):
                out.append(f"{n}：{k} 要填 {lo:g} 到 {hi:g} 的數字，現在是 {v!r}")
    return out


def check_text(d, runbooks, decision):
    """每則通知的四格、手冊章節、決定書。"""
    out, heads = [], {}
    for part in re.split(r"(?m)^## ", runbooks)[1:]:
        title, _, body = part.partition("\n")
        heads[title.strip()] = len(re.findall(r"(?m)^\d+\. \S", body))
    items = [(r["name"], r) for r in d["rules"]] + [(n, v) for n, v in d["old"].items() if v["action"] == "page"]
    for name, r in items:
        text = {k: str(r.get(k, "")) for k in ("impact", "look", "first", "owner")}
        out += [f"{name}：{x}" for x in page_problems({**text, "severity": "ticket" if r["action"] == "ticket" else "page"})]
        book = str(r.get("runbook", "")).strip()
        if book not in heads:
            out.append(f"{name}：runbooks.md 裡沒有「{book or '（空白）'}」這一節")
        elif heads[book] < 3:
            out.append(f"{name}：手冊「{book}」少於三個步驟")
    size = len(re.sub(r"\s", "", decision))
    if not 150 <= size <= 600:
        out.append(f"decision.md 有 {size} 字，要在 150 到 600 之間")
    if not re.search(r"(?m)^(?!- ).*(抓不到|看不到|漏掉).*\n+(?:- .+\n?){2}", decision):
        out.append("decision.md 沒有列出仍然抓不到什麼（標題一行，下面至少兩點）")
    for what, pat in (("並行多久", r"並行"), ("誰簽名", r"思妤")):
        if not re.search(pat, decision):
            out.append(f"decision.md 沒有寫{what}")
    return out


# ---------- 重放 ----------
@cache
def feb_world():
    return World({j: T.load(j) for j in T.TARGET})


@cache
def exam_world(i):
    """二月的流量，放進第 i 題的故障，持續兩小時。"""
    e = GOAL["exams"][i]
    data = {j: tuple(map(list, T.load(j))) for j in T.TARGET}
    a, (t, b) = T.minute(e["at"]), data[e["journey"]]
    for m in range(a, a + 120):
        if e.get("gone"):
            t[m] = b[m] = 0
        else:
            b[m] = round(t[m] * e["bad"])
    return World(data, {e["journey"]: a} if e.get("gone") else ())


def draw(rng, row, p):
    return [sum(rng.random() < p(m) for _ in range(n)) if n < 200 else round(n * p(m)) for m, n in enumerate(row)]


@cache
def redrawn(seed, j, a, z):
    total = T.load(j)[0][:z]
    return World({j: (total, draw(random.Random(f"b{seed}"), total, lambda m: 0.06 if a <= m < z else T.BASE_BAD[j]))})


@cache
def calm_world():
    rng = random.Random("calm")
    return World({k: (T.load(k)[0], draw(rng, T.load(k)[0], lambda m: T.BASE_BAD[k])) for k in T.TARGET})


def february(d, w):
    """二月的叫人、開票：[(時間, 有沒有用, 規則)]。"""
    hot, tickets, quiet = [], [], []
    for p in pages():
        if p["t"] < FEB:
            continue
        action = d["old"][p["rule"]]["action"]
        if action == "page":
            hot.append((p["t"], p["acted"], p["rule"]))
        elif action == "ticket":
            tickets.append((p["week"], p["rule"], p["service"]))      # 票還開著就不再開：同一件事一週一張
        if p["acted"] and not p["incident"] and action == "record":
            quiet.append(p)
    known = [(T.minute(LOG[i]["start"]), T.minute(LOG[i]["start"]) + int(LOG[i]["mitigate_min"]), j)
             for i, js in (("INC-24", ("checkout",)), ("INC-25", ("checkout", "browse")), ("INC-26", ("browse",))) for j in js]
    found = {}
    for r in d["rules"]:
        found[r["name"]] = rings(r, w, 1, w.n)
        if r["action"] == "ticket":
            tickets += {(4 + a // 10080, r["name"], "") for a, _ in found[r["name"]]}
    for j in T.TARGET:
        mine = [(a, b, r["name"]) for r in d["rules"] if r["journey"] == j and r["action"] == "page" for a, b in found[r["name"]]]
        hot += [(T.when(a), any(k == j and a < y + 60 and b > x for x, y, k in known), n) for a, b, n in merge(mine)]
    return sorted(hot, key=lambda x: x[0]), set(tickets), quiet, found


def why_not(d, w, journey, lo, hi):
    """抓不到時，指出每條規則差在哪裡。"""
    out = []
    for r in d["rules"]:
        if r["journey"] != journey:
            continue
        head = f"{r['name']}（{ACTIONS[r['action']]}）"
        if r["kind"] == "burn":
            s = w.s[journey][r.get("phase", "normal")]
            best = max((burn(*s.window(m, r["long_min"]), T.TARGET[journey]) for m in range(lo + 1, hi + 1)), default=0)
            out.append(f"{head}長窗最高 {best:.2f}，門檻 {r['burn']:g}" + ("，太晚或只開票" if best > r["burn"] else ""))
        else:
            out.append(f"{head}沒有及時成立")
    return out or [f"沒有任何規則看 {T.NAMES[journey]}"]


def check_replay(d, notes):
    out, w = [], feb_world()
    hot, tickets, quiet, found = february(d, w)
    dull = Counter(n for _, ok, n in hot if not ok).most_common(1)
    blame = f"；最多白叫的是「{dull[0][0]}」{dull[0][1]} 次" if dull else ""
    per, night = len(hot) / WEEKS, sum(is_night(t) for t, _, _ in hot) / WEEKS
    if per > GOAL["pages_per_week"]:
        out.append(f"每週叫人 {per:.1f} 次，上限 {GOAL['pages_per_week']}{blame}")
    if night > GOAL["night_pages_per_week"]:
        out.append(f"每週半夜叫人 {night:.1f} 次，上限 {GOAL['night_pages_per_week']}{blame}")
    good = sum(ok for _, ok, _ in hot)
    if not hot:
        out.append("二月一次都沒有叫人：三起事故還在，安靜不是成績")
    elif good / len(hot) < GOAL["useful_share"]:
        out.append(f"叫人 {len(hot)} 次只有 {good} 次有事，至少要 {GOAL['useful_share']:.0%}{blame}")
    if len(tickets) / WEEKS > GOAL["tickets_per_week"]:
        top = Counter(n for _, n, _ in tickets).most_common(1)[0]
        out.append(f"每週開票 {len(tickets) / WEEKS:.1f} 張，上限 {GOAL['tickets_per_week']}；最多的是「{top[0]}」{top[1]} 張")
    if len(quiet) > GOAL["acted_unseen"]:
        top = Counter(p["rule"] for p in quiet).most_common(1)[0]
        out.append(f"二月有做事的呼叫，{len(quiet)} 次以後沒有人會看到，上限 {GOAL['acted_unseen']}；最多的是「{top[0]}」{top[1]} 次")
    times = []
    for inc, limit in GOAL["incidents"].items():
        j, a = LOG[inc]["journey"], T.minute(LOG[inc]["start"])
        z = a + int(LOG[inc]["mitigate_min"])
        hits = [(seen(r["action"], max(x, a)) - a, r["name"]) for r in d["rules"] if r["journey"] == j
                for x, y in found[r["name"]] if x < z and y > a]
        first = min(hits, default=None)
        if first is None or first[0] > limit:
            got = "沒有人會知道" if first is None else f"第 {first[0]} 分鐘才有人知道"
            out.append(f"{inc}：{got}，上限 {limit} 分")
            out += [f"　{x}" for x in why_not(d, w, j, a, min(z, a + limit))]
        else:
            times.append(f"{inc} {first[0]} 分（{first[1]}）")
    notes.append(f"二月叫人 {len(hot)} 次、每週 {per:.1f}，半夜 {sum(is_night(t) for t, _, _ in hot)} 次，有事的 {good} 次；開票每週 {len(tickets) / WEEKS:.1f} 張")
    notes.append(f"二月有做事、以後沒有人會看到的 {len(quiet)} 次")
    notes.append("多久有人知道：" + "、".join(times))
    return out


def check_exams(d, notes):
    """沒有在二月發生過的故障。只看新規則，要叫人才算。"""
    out, urgent = [], [r for r in d["rules"] if r["action"] == "page"]
    for i, e in enumerate(GOAL["exams"]):
        j, a, w = e["journey"], T.minute(e["at"]), exam_world(i)
        hits = [(x - a, r["name"]) for r in urgent if r["journey"] == j for x, y in rings(r, w, a, a + 120)]
        first = min(hits, default=None)
        if first is None or first[0] > e["within"]:
            out.append(f"{e['name']}：" + ("沒有叫人" if first is None else f"{first[0]} 分鐘才叫人") + f"，上限 {e['within']} 分")
        else:
            notes.append(f"{e['name']}：{first[0]} 分（{first[1]}）")
    return out


def check_luck(d, notes):
    """同一場事故換一批失敗的訂單還抓不抓得到；沒有事故的月份會不會亂叫。"""
    out, g = [], GOAL["redraw"]
    j, a = LOG[g["incident"]]["journey"], T.minute(LOG[g["incident"]]["start"])
    z = a + int(LOG[g["incident"]]["mitigate_min"])
    mine, caught = [r for r in d["rules"] if r["journey"] == j], 0
    for seed in range(g["times"]):
        w = redrawn(seed, j, a, z)
        caught += any(seen(r["action"], x) - a <= g["within"] for r in mine for x, y in rings(r, w, a, min(z, a + g["within"])))
    if caught < g["at_least"]:
        out.append(f"{g['incident']} 重抽 {g['times']} 次，{g['within']} 分鐘內有人知道的只有 {caught} 次，至少要 {g['at_least']}：那一次抓到是運氣")
    notes.append(f"{g['incident']} 重抽 {g['times']} 次，{caught} 次在 {g['within']} 分鐘內有人知道")
    w = calm_world()
    noise = [x for k in T.TARGET for x in merge([(p, q, r["name"]) for r in d["rules"] if r["journey"] == k and r["action"] == "page" for p, q in rings(r, w, 1, w.n)])]
    if len(noise) > GOAL["calm_month_pages"]:
        top = Counter(n for _, _, n in noise).most_common(1)[0]
        out.append(f"沒有事故的一個月也叫了 {len(noise)} 次，上限 {GOAL['calm_month_pages']}；最多的是「{top[0]}」{top[1]} 次")
    pings = [r["name"] for r in d["rules"] if r["action"] == "notify" for _ in rings(r, w, 1, w.n)]
    if len(pings) > GOAL["calm_month_notifies"]:
        out.append(f"沒有事故的一個月，誤報給上版的人 {len(pings)} 次，上限 {GOAL['calm_month_notifies']}：「{pings[0]}」")
    notes.append(f"沒有事故的一個月叫人 {len(noise)} 次，通知上版的人 {len(pings)} 次")
    return out


def score(folder):
    """回傳 [(類別, 問題)] 與註記。表格沒填好就不往下算。"""
    folder = Path(folder)
    d = json.loads((folder / "rules.json").read_text(encoding="utf-8"))
    books, decision = ((folder / n).read_text(encoding="utf-8") for n in ("runbooks.md", "decision.md"))
    notes, form = [], check_form(d)
    if form:
        return [("表格", x) for x in form], notes
    found = [("內容", x) for x in check_text(d, books, decision)] + [("重放", x) for x in check_replay(d, notes)]
    return found + [("考題", x) for x in check_exams(d, notes)] + [("運氣", x) for x in check_luck(d, notes)], notes


def main(folder):
    try:
        found, notes = score(folder)
    except (OSError, json.JSONDecodeError) as e:
        print(f"{folder}：讀不到，沒有評分（{type(e).__name__}）")
        return 2
    n = sum(not x.startswith("　") for _, x in found)
    print(f"{folder}：{'PASS' if not found else f'{n} 個問題'}")
    show = 6 if found and found[0][0] == "表格" else len(found)
    for kind, x in found[:show]:
        print(f"  [{kind}] {x}" if not x.startswith("　") else "  " + " " * 7 + x)
    if len(found) > show:
        print(f"  還有 {len(found) - show} 個；表格填完才會往下評分")
    if not found:
        for x in notes:
            print("  · " + x)
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：uv run python practice-b/score.py <資料夾>")
    sys.exit(main(sys.argv[1]))

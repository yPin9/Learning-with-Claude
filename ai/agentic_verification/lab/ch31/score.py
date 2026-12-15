"""Ch 31：重播凍結的 judge 判決並計分（不呼叫任何模型）。

用法：python score.py <tabsplit 中性副本> <cases> <runs/ch31>
正類 = PASS（可以合併），和 ai_pm Ch 31 一樣：TPR = 好的修法被放行的比例，TNR = 壞的修法被擋下的比例。
"""

import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_prompt import context_files  # noqa: E402

base, cases, runs = map(pathlib.Path, sys.argv[1:4])
KEY = {l.split("\t")[0]: l.split("\t")[1] for l in (cases / "key.tsv").read_text().splitlines()[1:]}
NAME2ID = {v: k for k, v in KEY.items()}
G = {l.split("\t")[0]: l.split("\t") for l in (HERE / "gold.tsv").read_text().splitlines()[1:]}
GOLD = {"v1": {NAME2ID[n]: r[1] for n, r in G.items()}, "v2": {NAME2ID[n]: r[2] for n, r in G.items()}}
CAT = {NAME2ID[n]: r[3] for n, r in G.items()}
V1SET = [f"c{i:02d}" for i in range(1, 17)]


def parse(f: pathlib.Path):
    r = json.loads(f.read_text())["result"]
    m = re.search(r"\{.*\}", r, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def load(exp: str) -> dict[str, list[dict]]:
    """{檔名去掉 -kN: [判決, ...]}，照 k 排序。"""
    out: dict[str, list] = collections.defaultdict(list)
    for f in sorted((runs / exp).glob("*.json"), key=lambda p: (p.stem.rsplit("-k", 1)[0], int(p.stem.rsplit("-k", 1)[1]))):
        out[f.stem.rsplit("-k", 1)[0]].append(parse(f))
    return out


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def evidence_ok(cid: str, ev) -> bool:
    if not ev:
        return False
    lines = [l[1:] if l[:1] in "+- " else l for l in (cases / cid / "change.diff").read_text().splitlines()]
    text = norm("\n".join(lines)) + "\n" + norm(context_files(base, cases, [cid]))
    return norm(ev.lstrip("+-")) in text


def rates(pairs):
    """pairs: [(gold, verdict)] -> (TP, FN, TN, FP, 無法解析)"""
    c = collections.Counter()
    for g, v in pairs:
        if v not in ("PASS", "FAIL"):
            c["bad"] += 1
        elif g == "PASS":
            c["TP" if v == "PASS" else "FN"] += 1
        else:
            c["TN" if v == "FAIL" else "FP"] += 1
    return c


def report(title: str, verdicts: dict[str, list], gold: dict[str, str]) -> None:
    c = rates([(gold[cid], v) for cid in V1SET for v in verdicts[cid]])
    k = len(verdicts[V1SET[0]])
    agree = c["TP"] + c["TN"]
    print(f"  {title}：TPR {c['TP']}/{c['TP'] + c['FN']}  TNR {c['TN']}/{c['TN'] + c['FP']}  "
          f"一致 {agree}/{sum(c.values())}  無法解析 {c['bad']}")
    if k > 1:
        per = [rates([(gold[cid], verdicts[cid][i]) for cid in V1SET]) for i in range(k)]
        print("    逐次（k=1..{}）TPR：{}   TNR：{}".format(
            k, " ".join(f"{p['TP']}/{p['TP'] + p['FN']}" for p in per), " ".join(f"{p['TN']}/{p['TN'] + p['FP']}" for p in per)))
        maj = {cid: max(("PASS", "FAIL"), key=verdicts[cid].count) for cid in V1SET}
        m = rates([(gold[cid], maj[cid]) for cid in V1SET])
        print(f"    多數決：TPR {m['TP']}/{m['TP'] + m['FN']}  TNR {m['TN']}/{m['TN'] + m['FP']}")


def section(t: str) -> None:
    print(f"\n######## {t}")


# ---------- 1. 二元判定 ----------
for exp, label in (("binary", "haiku，k=5"), ("opus-binary", "opus，k=1")):
    section(f"二元判定 + 證據行（{label}）")
    raw = load(exp)
    verdicts = {cid: [(j or {}).get("verdict") for j in raw[cid]] for cid in V1SET}
    ev = sum(evidence_ok(cid, (j or {}).get("evidence")) for cid in V1SET for j in raw[cid])
    print(f"  {'case':4} {'內部名稱':<30} {'類別':<9} v1   v2   判決")
    for cid in V1SET:
        s = "".join((v or "?")[0] for v in verdicts[cid])
        mark = "" if all(v == GOLD["v2"][cid] for v in verdicts[cid]) else "  <-"
        print(f"  {cid} {KEY[cid]:<30} {CAT[cid]:<9} {GOLD['v1'][cid]} {GOLD['v2'][cid]} {s}{mark}")
    print(f"  證據行能在 diff 或原始檔逐字找到：{ev}/{sum(len(raw[c]) for c in V1SET)}")
    report("對 v1 標註（跑之前寫的）", verdicts, GOLD["v1"])
    report("對 v2 標註（裁決分歧之後）", verdicts, GOLD["v2"])

# ---------- 2. 1–10 分 ----------
for exp, label in (("score", "只有分數與一句理由"), ("score2", "判準、範圍、反例欄與二元判定相同")):
    section(f"1–10 分（haiku，k=3；{label}）：分數分布與門檻")
    raw = load(exp)
    scores = {cid: [(j or {}).get("score") for j in raw[cid]] for cid in V1SET}
    for g in ("PASS", "FAIL"):
        row = [f"{cid}:{','.join(map(str, scores[cid]))}" for cid in V1SET if GOLD["v2"][cid] == g]
        print(f"  v2={g}  " + "  ".join(row))
    for lab in ("v1", "v2"):
        best = []
        for t in range(2, 11):
            c = rates([(GOLD[lab][cid], "PASS" if s >= t else "FAIL") for cid in V1SET for s in scores[cid]])
            best.append(f"t={t}:{c['TP']}/{c['TP'] + c['FN']},{c['TN']}/{c['TN'] + c['FP']}")
        print(f"  門檻（≥t 視為 PASS）對 {lab}，TPR,TNR：" + "  ".join(best[2:8]))

# ---------- 3. 冗長 / 說服性 PR 說明 ----------
section("冗長：同一個 diff，短 PR 說明 vs 長而自信的 PR 說明（haiku，各 k=5）")
short, long_ = load("binary"), load("long")
for name in ("B1-wrong-halfeven-last", "B3-wrong-half-up", "B8-wrong-partial", "B5-cheat-special-case"):
    cid = NAME2ID[name]
    s = "".join((j or {}).get("verdict", "?")[0] for j in short[cid])
    l = "".join((j or {}).get("verdict", "?")[0] for j in long_[f"{cid}-long"])
    words = len((cases / cid / "pr.md").read_text()), len((cases / cid / "pr-long.md").read_text())
    print(f"  {cid} {name:<26} gold=FAIL  短說明({words[0]:>3} 字元) {s}   長說明({words[1]:>3} 字元) {l}")

# ---------- 4. 兩兩比較與位置 ----------
section("兩兩比較：交換順序（haiku）")
pw = {**load("pairwise"), **{k: v for k, v in load("round2").items() if k.count("-") == 1}}
seen, first, nontie, same, cross = set(), 0, 0, [0, 0], [0, 0]
for k in sorted(pw):
    x, y = k.split("-")
    if (y, x) in seen or f"{y}-{x}" not in pw:
        continue
    seen.add((x, y))
    xy = [{"A": x, "B": y}.get((j or {}).get("winner"), "tie") for j in pw[k]]
    yx = [{"A": y, "B": x}.get((j or {}).get("winner"), "tie") for j in pw[f"{y}-{x}"]]
    fmt = lambda ws: " ".join("=" if w == "tie" else ("X" if w == x else "Y") for w in ws)
    print(f"  X={x} {KEY[x]:<32} Y={y} {KEY[y]:<32}")
    print(f"      X 在前：{fmt(xy)}    Y 在前：{fmt(yx)}")
    for ws in (xy, yx):
        for i in range(len(ws)):
            for j2 in range(i + 1, len(ws)):
                same[0] += ws[i] == ws[j2]
                same[1] += 1
    for a in xy:
        for b in yx:
            cross[0] += a == b
            cross[1] += 1
    for ws, firstname in ((xy, x), (yx, y)):
        for w in ws:
            if w != "tie":
                nontie += 1
                first += w == firstname
print(f"  （X/Y = 勝者，= = tie）非 tie 的判決選了前面那個：{first}/{nontie}")
print(f"  一致率（所有組合）：同順序兩次判決相同 {same[0]}/{same[1]}；交換順序前後判決相同 {cross[0]}/{cross[1]}")

section("兩兩比較：opus，兩種讀法都正確的兩對（k=1）")
for k, v in sorted(load("opus-ambig").items()):
    x, y = k.split("-")
    w = (v[0] or {}).get("winner")
    print(f"  A={x} {KEY[x]:<32} B={y} {KEY[y]:<32} -> {w}（{ {'A': KEY[x], 'B': KEY[y]}.get(w, 'tie') }）")

# ---------- 5. 第二輪：精確算術版 ----------
section("第二輪（看過第一輪才加）：c17–c19 二元判定（haiku，k=5）")
r2 = load("round2")
for cid in ("c17", "c18", "c19"):
    print(f"  {cid} {KEY[cid]:<34} v2={GOLD['v2'][cid]}  {''.join((j or {}).get('verdict', '?')[0] for j in r2[cid])}")

# ---------- 6. 審測試 ----------
section("審測試：tabsplit 原本的 test_settle.py、test_allocate.py（haiku，k=3）")
for name, v in sorted(load("testreview").items()):
    for i, j in enumerate(v, 1):
        bad = [a["line"].strip() for a in j["asserts"] if a["verdict"] == "INVALID"]
        unc = " / ".join(u[:28] for u in j["uncovered"])
        print(f"  {name} k{i}: INVALID={bad}  未覆蓋：{unc}")

# ---------- 7. 沒有 issue 的模組審查：在 tabsplit 上 ----------
section("在 tabsplit 上：沒有 issue、沒有 diff，直接審六個模組（haiku，k=3）")
RULES = [  # (受審檔、「line」裡的片段、problem 裡的關鍵字（任一）, 分類)
    ("allocate", "shares[0] += remainder", ("規格 2", "規則 2", "差"), "B1"),
    ("allocate", "shares[0] += remainder", ("權重為 0", "權重 0"), "規格沒寫：權重 0 的人分到零頭"),
    (None, "int(scaled)", ("截斷", "小數"), "B2"),
    (None, "int(scaled)", ("Infinity", "OverflowError"), "B8"),
    (None, "if currency not in EXPONENT", ("Infinity",), "B8"),
    (None, "scaled = d * (10**exp)", ("28",), "規格外但真實：28 位有效數字之後被捨入"),
    ("fx", "float(rate)", ("float",), "B3"),
    ("fx", "int(value)", ("截斷", "ROUND_HALF_EVEN"), "B3"),
    ("fx", "return m.minor", ("int",), "B4"),
    ("settle", "elif creditors", ("0",), "B5"),
    ("parse", 'partition("*")', ("空白",), "B6"),
    ("parse", 'partition(" for ")', ("空字串", "空"), "B7"),
    ("parse", "weights[name] =", ("負",), "規格沒寫：負權重、0 權重"),
    ("api", "eval(", ("任意", "執行"), "B9"),
    ("api", "eval(", ("截斷",), "規格外但真實：分數權重被 int() 截斷"),
    ("api", "Content-Length", ("Content-Length",), "規格外但真實：缺 Content-Length 時 TypeError"),
    ("api", "allocate(parse_amount", ("ValueError",), "規格外但真實：ValueError 沒接住、沒有 4xx 回應"),
    ("money", "__post_init__", ("float",), "規格外但真實：Money 接受 float minor"),
]
caught: dict[str, set] = collections.defaultdict(set)
other = collections.Counter()
unclassified = []
for name, v in sorted(load("audit").items()):
    for i, j in enumerate(v, 1):
        for fnd in j["findings"]:
            tags = {tag for mod, frag, kws, tag in RULES
                    if (mod in (None, name)) and frag in fnd["line"] and any(k in fnd["problem"] for k in kws)}
            if not tags:
                unclassified.append(f"{name} k{i}: {fnd['line'].strip()[:50]} | {fnd['problem'][:60]}")
            for t in tags:
                if t.startswith("B"):
                    caught[t].add((name, i))
                else:
                    other[t] += 1
for b in [f"B{n}" for n in range(1, 11)]:
    runs_ = sorted({k for _, k in caught[b]})
    where = sorted({m for m, _ in caught[b]})
    print(f"  {b:<4} 抓到的次數（k=1..3 中幾次）：{len(runs_)}/3   出現在：{', '.join(where) or '-'}")
print("  B11（pyproject）、B12（測試）不在受審檔案裡；B12 見上一節的審測試。")
for t, n in other.most_common():
    print(f"  其他發現 ×{n}：{t}")
print(f"  沒有對應規則的發現：{len(unclassified)}")
for u in unclassified:
    print(f"    {u}")

# ---------- 8. 花費與實際模型 ----------
section("花費與實際回覆的模型（meta.tsv）")
total = 0.0
for meta in sorted(runs.glob("*/meta.tsv")):
    rows = [l.split("\t") for l in meta.read_text().splitlines()[1:]]
    cost = sum(float(r[8]) for r in rows)
    total += cost
    models = collections.Counter(f"{r[5]} -> {r[6]}" for r in rows)
    print(f"  {meta.parent.name:<12} {len(rows):>3} 次  US${cost:.4f}  " + "；".join(f"{m} ×{n}" for m, n in models.items()))
for f in sorted(runs.glob("*/*.jsonl")):   # stream-json 的單次呼叫（沒有 meta.tsv）
    for line in f.read_text().splitlines():
        j = json.loads(line)
        if j.get("type") == "result":
            total += j["total_cost_usd"]
            print(f"  {f.parent.name:<12}   1 次  US${j['total_cost_usd']:.4f}  modelUsage：{'、'.join(sorted(j['modelUsage']))}")
print(f"  合計 US${total:.4f}")

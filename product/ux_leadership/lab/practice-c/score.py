"""替稽核的發現表評分：先檢查證據對不對得上資料，再和 18 條答案比對，算召回與精確度。
用法：uv run python practice-c/score.py 目錄或CSV [--auto] [--hint] [--reveal]
比對分兩層：關鍵詞自動對，對不到的由讀者填 maps_to，腳本檢查指定得合不合理。
--auto 不看 maps_to；預設不說漏了哪幾條；--hint 給漏掉的頁面與原則；--reveal 全部攤開。證據有問題時 exit 1，分數高低不影響 exit code。"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
LAB = HERE.parent
rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
KEY = {k: v for k, v in json.loads((HERE / "key.json").read_text(encoding="utf-8")).items() if k != "_"}
NAMES = {}  # 答案的名稱與原則只有一份，就是 answers/app-issues.md
for ln in (LAB / "answers/app-issues.md").read_text(encoding="utf-8").splitlines():
    if ln.startswith("| UX-"):
        c = [x.strip() for x in ln.strip("|").split("|")]
        NAMES[c[0]] = (c[1], c[2], c[3])
assert set(NAMES) == set(KEY), "key.json 和答案表的編號不一致"

PAGES = ("index", "rooms", "book", "mine", "upgrade", "nav", "all")
FIELDS = "id page element observation principle evidence frequency impact recovery severity counter recommendation maps_to".split()
PRINCIPLE = r"N([1-9]|10)|WCAG \d\.\d\.\d{1,2}|CWV|黑暗模式"
TICKETS = [r["summary"] for r in rows(LAB / "data/support_tickets.csv")]
SESSIONS = rows(LAB / "data/usability_sessions.csv")
OBSERVED = rows(LAB / "ch17/observed_v1.csv")
EVENTS = rows(LAB / "data/events.csv")
ANSWERS = {f"{f.stem}-A{n}": t for f in (LAB / "data/interviews").glob("I0*.md")
           for n, t in re.findall(r"^- A(\d+)：(.+)$", f.read_text(encoding="utf-8"), re.M)}


def recount(kind, what):
    """照證據的寫法回原始資料重算一次，算不出來回傳 None。"""
    if kind == "客服單":
        return str(sum(what in s for s in TICKETS))
    if kind == "事件":  # 遇過這個代碼的嘗試次數，不是出現次數
        return str(len({r["attempt"] for r in EVENTS if r["detail"] == what})) if what else None
    if kind == "任務" and (m := re.fullmatch(r"(T[1-4])-(v[12])", what)):
        g = [r for r in SESSIONS if (r["task"], r["version"]) == m.groups()]
        return f"{sum(r['success'] == '1' for r in g)}/{len(g)}"
    if kind == "觀察" and re.fullmatch(r"[A-H]", what):
        hit = {r["participant"] for r in OBSERVED if what in r["problems"].split(";")}
        return f"{len(hit)}/{len({r['participant'] for r in OBSERVED})}"
    return None


def check(r):
    """回傳這一列的格式與證據問題。"""
    bad = [f"{f} 是空的" for f in FIELDS[:-3] + ["recommendation"] if not (r.get(f) or "").strip()]
    if r["page"] not in PAGES:
        bad.append(f"page「{r['page']}」只能是 {' '.join(PAGES)}")
    for p in filter(None, r["principle"].split("；")):
        if not re.fullmatch(PRINCIPLE, p):
            bad.append(f"principle「{p}」要寫成 N1～N10、WCAG x.x.x、CWV 或 黑暗模式")
    kinds, seen, zero, smooth = set(), 0, False, False
    for e in filter(None, (x.strip() for x in r["evidence"].split("；"))):
        if e.startswith("重現:"):
            kinds.add("重現")
            if "→" not in e:
                bad.append("重現步驟要用 → 接出「做了什麼→看到什麼」")
        elif e.startswith("掃描:"):
            kinds.add("掃描")
        elif re.fullmatch(r"I0\d-A\d+", e):
            kinds.add("訪談")
            if e not in ANSWERS:
                bad.append(f"出處 {e} 不存在")
        elif m := re.fullmatch(r"(客服單|事件|任務|觀察):(.+)=([\d/]+)", e):
            kinds.add(m[1])
            real = recount(m[1], m[2])
            if real is None:
                bad.append(f"看不懂「{e}」")
            elif real != m[3]:
                bad.append(f"「{e}」和資料對不上，重算是 {real}")
            elif m[1] == "觀察":
                seen += int(m[3].split("/")[0])
            elif m[1] == "客服單":
                zero |= m[3] == "0"
            elif m[1] == "任務":
                a, b = map(int, m[3].split("/"))
                smooth |= a / b >= 0.75
        elif "SUS" in e.upper():
            bad.append("SUS 是整個產品的分數，不能當單一問題的證據")
        else:
            bad.append(f"看不懂的證據「{e}」")
    if "重現" not in kinds:
        bad.append("缺重現步驟")
    if r["recovery"] not in ("能", "要靠別人", "不能"):
        bad.append(f"recovery「{r['recovery']}」只能是 能、要靠別人、不能")
    if r["frequency"] and not re.search(r"\d|沒有資料", r["frequency"]):
        bad.append("frequency 要有數字，查不到就寫「沒有資料」")
    if not re.fullmatch("[0-4]", r["severity"]):
        return bad + [f"severity「{r['severity']}」只能是 0～4"], kinds
    s, note = int(r["severity"]), r["counter"].strip()
    if s == 4 and r["recovery"] != "不能":
        bad.append(f"嚴重度 4，recovery 卻是「{r['recovery']}」")
    if s >= 3 and kinds <= {"重現", "掃描"} and not note:
        bad.append("嚴重度 3 以上、只有自己看到的證據，counter 要寫還缺什麼")
    if s >= 3 and smooth and not note:
        bad.append("嚴重度 3 以上，任務完成率卻有七成五，counter 要解釋")
    if seen and zero and not note:
        bad.append("有人卡住、客服單 0 張，兩種證據矛盾，counter 要解釋")
    return bad, kinds


def candidates(page, text):
    """三個條件都成立才算候選；分數是命中的不同關鍵詞個數。"""
    out = {}
    for ux, k in KEY.items():
        what, wrong = ({m[0] for m in re.finditer(k[f], text, re.I)} for f in ("what", "wrong"))
        if page in k["pages"].split() and what and wrong:
            out[ux] = len(what) + len(wrong)
    return out


def match(page, text):
    """回傳（答案編號或 None, 狀態, 所有候選）。同分不硬選。"""
    c = candidates(page, text)
    if not c:
        return None, "沒對到", c
    top = [u for u, n in c.items() if n == max(c.values())]
    return (top[0], "對到", c) if len(top) == 1 else (None, "同分", c)


def related(ux, page, text):
    """讀者自己指定時的合理性：頁面不合就退回；頁面合、字面看不出關聯就請第二個人看。"""
    k = KEY.get(ux)
    if not k or page not in k["pages"].split():
        return "指定不合理"
    return "自己指定" if any(re.search(k[f], text, re.I) for f in ("what", "wrong")) else "指定待確認"


def judge(r):
    """回傳（答案編號或 None, 分類, 要給讀者看的說明, 所有候選）。讀者的指定優先於自動比對。"""
    text, said = r["element"] + "，" + r["observation"], (r["maps_to"] or "").strip()
    ux, state, c = match(r["page"], text)
    if said == "清單外":
        return None, "待複核", "標成清單外，寫法卻很像清單裡的" if ux else "", c
    if said:
        tag = related(said, r["page"], text)
        if tag == "指定不合理":
            return None, "待複核", "maps_to 的編號不存在，或頁面對不起來", c
        return said, tag, "字面上看不出關聯，請第二個人確認" if tag == "指定待確認" else "", c
    if state == "同分":
        return None, "待複核", "同時像兩條以上，請拆開或填 maps_to", c
    return (ux, "自動對到", "", c) if ux else (None, "待複核", "", c)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    f = Path(args[0])
    f = f / "findings.csv" if f.is_dir() else f
    data = [r for r in rows(f) if any((v or "").strip() for v in r.values() if isinstance(v, str))]
    print(f"{f}：{len(data)} 條發現")
    if not data:
        sys.exit("  還沒有內容")
    if miss := [x for x in FIELDS if x not in data[0]]:
        sys.exit(f"  缺欄位：{'、'.join(miss)}")
    if "--auto" in sys.argv:
        data = [{**r, "maps_to": ""} for r in data]
    bad, kinds = [], {}
    for r in data:
        b, kinds[r["id"]] = check(r)
        bad += [f"{r['id']}  {x}" for x in b]
    bad += [f"{i}  編號重複" for i, n in Counter(r["id"] for r in data).items() if n > 1]
    print(f"[證據] {len(bad)} 個問題")
    for b in bad:
        print(f"  ✗ {b}")

    first, group, lines = {}, Counter(), []
    for r in data:
        ux, tag, why, c = judge(r)
        if ux in first:
            tag, why = "同一題", ""
        elif ux:
            first[ux] = r["id"]
        elif "重現" not in kinds[r["id"]]:
            tag, why = "無法複核", "沒有重現步驟，別人驗不了"
        group[tag] += 1
        if "--reveal" in sys.argv:
            also = [u for u in c if u != ux]
            why = "；".join(filter(None, [why, f"也像 {'、'.join(also)}" if also else ""]))
            lines.append(f"  {r['id']}  {tag}  {ux or '—'}" + (f"（{why}）" if why else ""))
        elif why:
            lines.append(f"  {r['id']}  {tag}：{why}")
    auto, own, ask = group["自動對到"], group["自己指定"], group["指定待確認"]
    wait, x, total = group["待複核"], group["無法複核"], len(KEY)
    print("[比對] " + "｜".join(f"{k} {group[k]}" for k in ("自動對到", "自己指定", "指定待確認", "同一題", "待複核", "無法複核")))
    print("\n".join(lines) + ("\n" if lines else "") + f"[召回] 自動 {auto}＋指定 {own} ＝ {auto + own}/{total}（{(auto + own) / total:.0%}）" + (f"，待確認的也算是 {auto + own + ask}/{total}" if ask else ""))
    if n := auto + own + ask + wait + x:
        print(f"[精確度] {(auto + own) / n:.0%}～{(n - x) / n:.0%}（下限把待確認與待複核全當假警報，上限全當真的；同一題不重複算）")
    lost = [u for u in KEY if u not in first]
    if "--hint" in sys.argv and lost:
        page = Counter({"導覽列": "nav", "全站": "all"}.get(p := re.split("[、 ]", NAMES[u][1])[0], p) for u in lost)
        tags = {t for u in lost for t in re.findall(r"WCAG \d\.\d\.\d+|CLS|INP|黑暗模式|(?<![\d.])\d+(?![\d.])", NAMES[u][2])}
        rule = sorted({f"N{t}" if t.isdigit() else "CWV" if t in ("CLS", "INP") else t for t in tags}, key=lambda t: (t[0] != "N", len(t), t))
        print("[提示] 漏掉的在：" + "、".join(f"{p} {n} 條" for p, n in page.most_common()) + "｜有關的原則：" + "、".join(rule))
    if "--reveal" in sys.argv:
        for u in lost:
            print(f"  漏掉 {u}  {NAMES[u][1]}：{NAMES[u][0]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

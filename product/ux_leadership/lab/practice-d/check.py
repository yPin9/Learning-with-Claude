"""檢查練習 D 的四件交付物：證據、人日、兩個決策、敏感度，以及四份文件彼此對不對得上。
用法（在 lab/ 底下）：uv run python practice-d/check.py 目錄　有問題時 exit 1。它檢查根據與一致，不檢查順序好不好。"""
import csv
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE, LAB = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / "ch21"), str(LAB / "ch26")]
import check_decision  # noqa: E402  Ch 26 的決策紀錄檢查
from lint_goals import lint  # noqa: E402  Ch 21 的目標檢查，會重算現況
from metrics import METRICS  # noqa: E402

rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
split = lambda s: [x.strip() for x in (s or "").split("；") if x.strip()]
num = lambda s: float(s) if re.fullmatch(r"\d+(\.\d+)?", s or "") else None
CAP = {1: 11, 2: 7, 3: 8}  # 變更通知 N4；整季 26，不會超過原本的 30
QUOTA, TENDER, BILLING_OWNER = sum(CAP.values()), "2027-03-05", "產品負責人"  # N3、N6
DATE = r"\d{4}-\d{2}-\d{2}"
EFFORT = {r["id"]: float(r["effort_days"]) for r in rows("data/backlog.csv")}
TICKETS = Counter(r["ux_id"] for r in rows("data/support_tickets.csv"))
NOTICE = set(re.findall(r"^- (N\d)：", (HERE / "change-notice.md").read_text(encoding="utf-8"), re.M))
ANS = {x for x in check_decision.IDS if x.startswith("I0")}
WEAK = check_decision.WEAK | set(EFFORT) | {"N7"}  # 引導與假設式回答、backlog 備註、業務轉述：只能當線索
check_decision.IDS |= NOTICE
BASE = {r["id"]: r for r in rows(HERE / "starter/3-stories.csv")}
HONEST = r"沒有資料|沒有證據|沒有原始|不知道|查不到|不拿|不列入|不能"


def grade(e):
    """一筆證據 → 強、線索，或錯誤訊息。"""
    if m := re.fullmatch(r"(UX-\d\d)=(\d+)", e):
        if TICKETS[m[1]] != int(m[2]):
            return f"{e} 對不上，客服單是 {TICKETS[m[1]]} 張"
        return "強" if TICKETS[m[1]] else "線索"  # 0 張是沒有訊號，不是沒有問題
    if m := re.fullmatch(r"(.+率)=([\d.]+)%", e):
        if m[1] in METRICS and abs(100 * (v := METRICS[m[1]]())[0] / v[1] - float(m[2])) <= 0.1:
            return "強"
        return f"{e} 重算對不上"
    if e in WEAK:
        return "線索"
    return "強" if e in ANS | NOTICE else f"證據 {e} 不存在"


def walk(backbone, stories):
    """借 Ch 22 的 storymap.py 判斷第 1 版走不走得完；回傳它抱怨的句子。"""
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "ch22").mkdir()
        for name, data in (("backbone", backbone), ("stories", stories)):
            with open(Path(t) / "ch22" / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, data[0].keys())
                w.writeheader()
                w.writerows(data)
        r = subprocess.run([sys.executable, LAB / "ch22/storymap.py", "--quiet"], cwd=t, capture_output=True, text=True)
    first = re.split(r"^第 2 版", r.stdout, flags=re.M)[0]
    return re.findall(r"✗ (.+)", first) if "第 1 版" in first else [f"storymap.py 讀不進去：{r.stderr.strip()[-80:]}"]


def check(D):
    bad = []
    err = lambda f, m: bad.append(f"{f}  {m}")

    # 1 體驗目標
    F = "1-goals.json"
    goals = json.loads((D / F).read_text(encoding="utf-8"))
    for g in goals:
        if g["kind"] == "比例":
            miss = [f"{g['id']} {b}" for b in (lint(g) if g.get("metric") and g.get("target") is not None else ["還沒填量尺或門檻"])]
        else:  # 是非題與學習目標：沒有比例可以重算，要寫怎麼驗收
            lack = [k for k in ("who", "behavior", "baseline", "target", "deadline", "verify") if not g.get(k)]
            miss = [f"{g['id']} 缺 {'、'.join(lack)}"] if lack else []
        for m in miss:
            err(F, m)
    main = [g for g in goals if g.get("main")]
    if len(main) != 1 or main[0]["kind"] != "比例":
        err(F, f"主目標要剛好一個，而且是算得出現況的比例；現在有 {len(main)} 個")
    if not any(g["kind"] == "是非題" for g in goals):
        err(F, "沒有是非題目標：完成率看不到被擋在門外的人")

    # 3 story map（先讀，backlog 的人日要用它對）
    F = "3-stories.csv"
    stories, bone = rows(D / F), rows(D / "3-backbone.csv")
    size = {s["id"]: float(s["ui"]) + float(s["api"]) for s in stories}
    for i, b in BASE.items():
        if i not in size:
            err(F, f"{i} 不見了；不做的寫「以後」，不要刪")
        elif size[i] != float(b["ui"]) + float(b["api"]):
            err(F, f"{i} 的估計被改成 {size[i]:g} 人日，原本是 {float(b['ui']) + float(b['api']):g}")
    if odd := [s["id"] for s in stories if s["release"] not in ("1", "2", "3", "以後")]:
        err(F, f"{len(odd)} 張 story 沒有排版次（1、2、3 或 以後）")
    if tiny := [s["id"] for s in stories if s["id"] not in BASE and size[s["id"]] < 1]:
        err(F, f"新增的 {'、'.join(tiny)} 少於 1 人日，太小的估計多半漏了測試")
    if not any(b["step"] == "本人接手" and b["who"] == "proxy" and b["walks_today"] == "0" and b["evidence"] for b in bone):
        err("3-backbone.csv", "少一格「本人接手」（who=proxy、walks_today=0、有證據），見 N2")
    if not odd:
        for m in walk(bone, stories):
            err(F, f"第 1 版：{m}")
    done, last, whole = defaultdict(float), {}, defaultdict(float)
    for s in stories:
        whole[s["bl"]] += size[s["id"]]
        if s["release"] in "123" and s["release"]:
            done[s["bl"]] += size[s["id"]]
            last[s["bl"]] = max(last.get(s["bl"], 0), int(s["release"]))
    slice1 = sum(size[s["id"]] for s in stories if s["release"] == "1")

    # 2 backlog
    F = "2-backlog.csv"
    bl = {r["id"]: r for r in rows(D / F)}
    if gap := [i for i in [*EFFORT, "BL-15"] if i not in bl]:
        err(F, f"沒有交代：{'、'.join(gap)}")
    used = Counter({int(s["release"]): 0 for s in stories if s["release"] in "123" and s["release"]})
    for s in stories:
        if s["release"] in "123" and s["release"]:
            used[int(s["release"])] += size[s["id"]]
    if blank := [i for i, r in bl.items() if r["decision"] not in ("做", "部分", "先查", "不做") or num(r["days"]) is None]:
        err(F, f"沒有明確的決定或人日（做、部分、先查、不做）：{'、'.join(blank)}")
    total, ids = 0, {g["id"] for g in goals} | {"不靠目標"}
    for i, r in bl.items():
        k, d = r["decision"], num(r["days"])
        if i in blank:
            continue
        total += d
        ev = [grade(e) for e in split(r["evidence"])]
        for m in ev:
            if m not in ("強", "線索"):
                err(F, f"{i} {m}")
        if not ev:
            err(F, f"{i} 沒有證據編號")
        elif k in ("做", "部分") and "強" not in ev:
            err(F, f"{i} 要花 {d:g} 人日，證據卻只有線索（{r['evidence']}）")
        if len(r["reason"]) < 8:
            err(F, f"{i} 沒有寫理由")
        if k != "做" and not re.search(r"\d", r["reopen"]):
            err(F, f"{i} 沒有重新打開的條件，或條件裡沒有數字與日期")
        if k == "先查" and not re.search(DATE, r["reopen"]):
            err(F, f"{i} 是「先查」，要寫哪一天有答案")
        if d and r["goal"] not in ids:
            err(F, f"{i} 對到的目標「{r['goal']}」不存在；對不上就寫「不靠目標」")
        want = whole[i] if i in whole else EFFORT.get(i)
        if (k == "做" and d != want) or (k == "部分" and not 0 < d < want) or (k == "不做" and d) or (k == "先查" and d > 2):
            err(F, f"{i} 寫「{k}」{d:g} 人日，整項是 {want:g} 人日，兩邊說不通")
        if i in whole:
            if d != done[i]:
                err(F, f"{i} 寫 {d:g} 人日，story map 這一季排了 {done[i]:g} 人日")
            elif d and num(r["month"]) != last[i]:
                err(F, f"{i} 寫第 {r['month'] or '？'} 個月做完，story map 排到第 {last[i]} 版")
        elif d and num(r["month"]) in CAP:
            used[int(r["month"])] += d
        elif d:
            err(F, f"{i} 沒有寫第幾個月做完（1、2、3）")
    if total > QUOTA:
        err(F, f"合計 {total:g} 人日，超過額度 {QUOTA}（原本 30，見 N4）")
    for m in CAP:
        have, need = sum(CAP[x] for x in CAP if x <= m), sum(used[x] for x in used if x <= m)
        if need > have:
            err(F, f"到第 {m} 個月底要做完 {need:g} 人日，累計額度只有 {have}")
    order = sorted(int(r["order"]) for r in bl.values() if (r["order"] or "").isdigit())
    if order != list(range(1, sum(bool(num(r["days"])) for r in bl.values()) + 1)):
        err(F, "order 要從 1 連號，而且只給這一季有人日的項目")
    if main and not any(num(r["days"]) and r["goal"] == main[0]["id"] for r in bl.values()):
        err(F, f"沒有任何一項對到主目標 {main[0]['id']}")

    # 2 之二：BL-08 與 BL-12 的決策紀錄
    for i in ("BL-08", "BL-12"):
        F, r = f"DR-{i}.md", bl.get(i, {})
        text = (D / F).read_text(encoding="utf-8")
        d = dict(re.findall(r"^- ([^：]+)：(.+)$", text, re.M))
        for m in check_decision.check(text)[0]:
            err(F, m)
        said = d.get("決定", "")
        if not said.startswith(r.get("decision") or "？"):
            err(F, f"「決定」要以「{r.get('decision') or '？'}」開頭，和 backlog 一致")
        if (m := re.search(r"([\d.]+) 人日", said)) and float(m[1]) != num(r.get("days")):
            err(F, f"決定寫 {m[1]} 人日，backlog 寫 {r.get('days')}")
        if i == "BL-08" and TENDER not in text:
            err(F, f"沒有提到截止投標日 {TENDER}（N3）")
        if i == "BL-12" and d.get("決定人") != BILLING_OWNER:
            err(F, f"決定人是「{d.get('決定人', '')}」，N6 指定的是{BILLING_OWNER}")
        if i == "BL-12" and r.get("decision") not in ("做", "不做"):
            err("2-backlog.csv", "BL-12 是立場問題，只能寫「做」或「不做」")
    if bl.get("BL-08", {}).get("decision") == "做" and last.get("BL-08", 0) > 2:
        err("2-backlog.csv", f"BL-08 第 3 個月才做完，趕不上 {TENDER}")

    # 2 之三：敏感度
    F = "2-sensitivity.csv"
    sens = rows(D / F)
    for need in ("N1", "N3", main[0]["id"] if main else "主目標"):
        if not any(need in split(s["basis"]) for s in sens):
            err(F, f"沒有測試 {need} 錯了會怎樣")
    if {s["effect"] for s in sens} != {"換", "不變"}:
        err(F, "effect 只能是「換」或「不變」，而且兩種都要有：全部不變代表沒有認真動它")
    on = lambda x: num(bl.get(x, {}).get("days")) or 0
    for s in sens:
        delta = 0
        for col, sign in (("out", -1), ("in", 1)):
            for x in split(s[col]):
                k, _, given = x.partition("=")
                if k in size:
                    active = next(t for t in stories if t["id"] == k)["release"] in ("1", "2", "3")
                    w = size[k]
                elif k in bl:
                    active, w = on(k) > 0, on(k) if sign < 0 else num(given) or EFFORT.get(k, 0)
                else:
                    err(F, f"{s['id']} 的 {k} 不存在")
                    continue
                if not given and active != (sign < 0):
                    err(F, f"{s['id']} 要{'換出' if sign < 0 else '換進'} {k}，但它{'本來就沒排' if sign < 0 else '已經排了'}")
                delta += sign * w
        if s["effect"] == "換" and not s["out"]:
            err(F, f"{s['id']} 寫「換」，沒有說換掉什麼")
        if total + delta > QUOTA:
            err(F, f"{s['id']} 換完是 {total + delta:g} 人日，超過 {QUOTA}")

    # 4 一頁提案
    F = "4-proposal.md"
    text = (D / F).read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    sec = {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    for t in ("要你決定的事", "現況與目標", "這一季做", "這一季不做", "代價", "我們不知道的事", "什麼時候回來"):
        if not sec.get(t):
            err(F, f"缺「{t}」或內容是空的")
    if (n := len(re.sub(r"\s", "", text))) > 900:
        err(F, f"{n} 字，超過一頁（900 字）")
    said = {i: float(d) for i, d in re.findall(r"〔(BL-\d\d)〕([\d.]+) 人日", sec.get("這一季做", ""))}
    plan = {i: num(r["days"]) for i, r in bl.items() if num(r["days"])}
    for i in sorted(said.keys() | plan.keys()):
        if said.get(i) != plan.get(i):
            err(F, f"{i} 提案寫 {said.get(i, 0):g} 人日，backlog 寫 {plan.get(i, 0):g}")
    skip = re.findall(r"〔(BL-\d\d)〕", sec.get("這一季不做", ""))
    if len(skip) < 3 or any(i in plan for i in skip):
        err(F, "「這一季不做」至少列三項，而且不能是正在做的")
    if f"{total:g} 人日" not in sec.get("要你決定的事", ""):
        err(F, f"「要你決定的事」沒有寫總共 {total:g} 人日")
    if not re.search(rf"第一版 ?{slice1:g} 人日", text):
        err(F, f"第一版的人日和 story map 對不上（{slice1:g}）")
    for v in (main[0]["baseline"], main[0]["target"]) if main else ():
        if v is not None and f"{v}%" not in text:
            err(F, f"找不到主目標的數字 {v}%")
    if TENDER not in text or "BL-12" not in text:
        err(F, f"要讓讀的人看到標案日期 {TENDER} 與 BL-12 的決定")
    if not re.search(DATE, sec.get("什麼時候回來", "")):
        err(F, "「什麼時候回來」沒有日期")
    for name in (F, "2-backlog.csv", "DR-BL-08.md", "DR-BL-12.md"):
        for s in re.split(r"[。；\n]", (D / name).read_text(encoding="utf-8")):
            if "流失" in s and not re.search(HONEST, s):
                err(name, f"「{s.strip()[:24]}…」暗示流失和 UX 有關，手上沒有資料")

    kinds = Counter(r["decision"] for r in bl.values())
    print(f"{D}：{len(goals)} 個目標、{len(bl)} 項（{'、'.join(f'{k} {kinds[k]}' for k in ('做', '部分', '先查', '不做'))}）、"
          f"{total:g}／{QUOTA} 人日、第一版 {slice1:g} 人日、敏感度 {len(sens)} 條")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("沒有給目錄。用法：uv run python practice-d/check.py practice-d/mine")
        sys.exit(2)
    problems = check(Path(sys.argv[1]))
    for b in problems:
        print(f"  ✗ {b}")
    print("  PASS" if not problems else f"  FAIL：{len(problems)} 個問題")
    sys.exit(1 if problems else 0)

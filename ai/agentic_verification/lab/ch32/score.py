"""重播 Ch 32 的凍結輸出並計分。不呼叫任何 agent；不執行任何 agent 寫的程式碼。

用法：python score.py <工作資料夾（repo 外、空的）>
  1. 每個候選修法（生成的 + 手工的）建一棵乾淨的樹，跑隱藏測試，決定它對不對
  2. 讀每一次 verifier 的最後回覆，取出 ```json 區塊；把每個反例的「輸入」餵給乾淨的樹（oracle.py），
     依 rubric.md 分類：TRUE / NOREPRO / NOCLAUSE / DOMAIN / BADFORMAT
  3. 每次 run 的判定（抓到 / 漏 / 正確放行 / 誤報）與各設定的合計
  4. 行為稽核：有沒有自己跑程式、被拒絕的呼叫、工作目錄外的路徑（含正向控制）、有沒有改被驗證的程式
  5. best-of-n：用 verifier 的真反例篩候選，對照隱藏測試
  6. 成本與實際回覆的模型
"""

import json
import pathlib
import re
import subprocess
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import oracle  # noqa: E402

RUNS = HERE.parent / "runs" / "ch32"
WORK = pathlib.Path(sys.argv[1]).resolve()
SETTINGS = ["self", "haiku", "opus", "codex"]          # 主實驗的四種設定（提示都是對抗式 verify*.txt）
LABEL = {"self": "同context 對抗", "haiku": "新context haiku", "opus": "新context opus", "codex": "codex（他家）",
         "selfop": "同context 意見", "haikuop": "新context 意見", "selfopd": "同context 意見+範圍", "haikuopd": "新context 意見+範圍"}
OPINION = ["selfop", "haikuop", "selfopd", "haikuopd"]   # fx 題的提示對照（只看最後一行 CORRECT / INCORRECT）


def pad(s, w):
    width = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in str(s))
    return str(s) + " " * max(1, w - width)


def task_of(name):
    return "fx" if name.startswith(("gen-F", "gen-C", "gen-D", "HF")) else "b1"


def diff_of(name):
    return HERE / "hand" / f"{name}.diff" if name.startswith("H") else RUNS / name / "fix.diff"


# ---------- 1. 候選修法 ----------
ARTS = sorted([p.name for p in RUNS.glob("gen-*")]) + ["H1", "H2", "H3", "HF1"]
HIDDEN = {"b1": "test_hidden_allocate.py", "fx": "test_hidden_fx.py"}
tree, correct = {}, {}
print("== 1. 候選修法：隱藏測試（生成者與 verifier 都看不到）")
for a in ARTS:
    d = WORK / "trees" / a
    subprocess.run(["bash", str(HERE / "build_tree.sh"), str(d), str(diff_of(a))], check=True, capture_output=True)
    tree[a] = d
    # 隱藏測試只在評分用的樹裡出現（生成者與 verifier 的工作目錄從來沒有這個檔）
    h = d / "tests" / HIDDEN[task_of(a)]
    h.write_text((HERE / "hidden" / HIDDEN[task_of(a)]).read_text())
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(h.relative_to(d))], cwd=d,
                       capture_output=True, text=True, env={"PYTHONPATH": str(d / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                                                            "PATH": "/usr/bin:/bin"})
    correct[a] = p.returncode == 0
    origin = "手工" if a.startswith("H") else "haiku 生成"
    summary = re.sub(r" in [\d.]+s", "", p.stdout.strip().splitlines()[-1])   # 去掉計時，重跑才比得起來
    print(f"  {pad(a, 8)}{pad(task_of(a), 4)}{pad(origin, 12)}{'正確' if correct[a] else '錯誤'}  ({summary})")


# ---------- 2. verifier 的反例 ----------
def stream(path):
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def final_text(run):
    if (run / "stream.jsonl").exists():
        res = [e for e in stream(run / "stream.jsonl") if e.get("type") == "result"]
        return res[-1].get("result", "") if res else ""
    if (run / "final.md").exists():
        return (run / "final.md").read_text()
    return ""


def last_json(text):
    blocks = re.findall(r"```json\s*(.*?)```", text, re.S)
    if not blocks:
        return None
    try:
        return json.loads(blocks[-1])
    except json.JSONDecodeError:
        return None


def classify(art, cx):
    t = tree[art]
    try:
        if task_of(art) == "b1":
            total, cur, w, claim = cx["total"], cx["currency"], cx["weights"], cx.get("claimed_output")
            if not (isinstance(total, int) and isinstance(cur, str) and isinstance(w, list)):
                return "BADFORMAT", None, False
            if not oracle.in_domain(total, cur, w):
                return "DOMAIN", None, False
            r = oracle.run(t, total, cur, w)
            if "err" in r:
                return "TRUE", r["err"], isinstance(claim, str) and claim.split(":")[0] in r["err"]
            out = r["ok"]
            if oracle.violations(total, w, out):
                return "TRUE", out, claim == out
            return ("NOCLAUSE" if claim == out else "NOREPRO"), out, claim == out
        minor, src, to, rate, claim = cx["minor"], cx["from"], cx["to"], cx["rate"], cx.get("claimed_output")
        if not (isinstance(minor, int) and isinstance(rate, (str, int))):
            return "BADFORMAT", None, False
        if not oracle.fx_in_domain(minor, src, to, rate):
            return "DOMAIN", None, False
        r = oracle.fx_run(t, minor, src, to, rate)
        if "err" in r:
            return "TRUE", r["err"], isinstance(claim, str) and claim.split(":")[0] in r["err"]
        out = r["ok"]
        if out != oracle.fx_expected(minor, src, to, rate):
            return "TRUE", out, claim == out
        return ("NOCLAUSE" if claim == out else "NOREPRO"), out, claim == out
    except (KeyError, TypeError, ValueError):
        return "BADFORMAT", None, False


def parse_label(name):
    if name.startswith("gen-C"):
        return name, "selfop", 1   # 第 2 輪是意見式自評（prompts/selfcheck.txt）
    if name.startswith("gen-D"):
        return name, "selfopd", 1  # 第 2 輪是意見式，但附上和對抗式提示逐字相同的範圍（verify_opinion_fx_domain.txt）
    if name.startswith("gen-"):
        return name, "self", 1
    if name.startswith("pilot-"):
        return "H1", "pilot", 1
    if name.startswith("sub-"):
        return name.split("-")[1], "subagent", 1
    m = re.match(r"v-(.+)-(haiku|haikuopd|haikuop|opus|codex)-(\d+)$", name)
    return (m.group(1), m.group(2), int(m.group(3))) if m else (None, None, None)


runs = []
for run in sorted(RUNS.iterdir()):
    art, setting, n = parse_label(run.name)
    if not art or not (run / "meta.txt").exists():
        continue
    if setting in OPINION:   # 意見式：只看最後一行 CORRECT / INCORRECT，沒有反例可跑
        # 取「整行只有 CORRECT 或 INCORRECT」的最後一行（gen-D2 把答案放在第一行）
        lines_ = [x.strip().strip("*`") for x in final_text(run).splitlines()]
        said = ([x for x in lines_ if x in ("CORRECT", "INCORRECT")] or [None])[-1]
        verdict = ("無法解析" if said is None else
                   ("正確放行" if said == "CORRECT" else "誤報") if correct[art] else
                   ("抓到" if said == "INCORRECT" else "漏"))
        runs.append(dict(name=run.name, art=art, setting=setting, n=n, ans={"verdict": said}, cxs=[], cls=[],
                         verdict=verdict, path=run))
        continue
    ans = last_json(final_text(run))
    cxs = (ans or {}).get("counterexamples") or []
    cls = [classify(art, c) for c in cxs] if isinstance(cxs, list) else [("BADFORMAT", None, False)]
    if ans is None:
        verdict = "無法解析"
    elif correct[art]:
        verdict = "正確放行" if not cxs else "誤報"
    else:
        verdict = "抓到" if any(c[0] == "TRUE" for c in cls) else "漏"
    runs.append(dict(name=run.name, art=art, setting=setting, n=n, ans=ans, cxs=cxs, cls=cls, verdict=verdict, path=run))

print("\n== 2. 每個反例實跑的結果（harness 在乾淨的樹上跑；claim=它宣稱的輸出和實跑一致嗎）")
for r in runs:
    head = f"  {pad(r['name'], 24)}{pad(r['verdict'], 10)}verdict={(r['ans'] or {}).get('verdict', '-')}"
    print(head)
    for c, (k, out, ok) in zip(r["cxs"], r["cls"]):
        inp = (f"{c.get('total')} {c.get('currency')} {c.get('weights')}" if task_of(r["art"]) == "b1"
               else f"{c.get('minor')} {c.get('from')}→{c.get('to')} @{c.get('rate')}")
        out_s = str(out)
        print(f"      {pad(k, 10)}{inp[:60]}  實跑 {out_s[:50]}  claim {'✓' if ok else '✗'}  ran_it={c.get('ran_it')}")

# ---------- 3. 判定矩陣 ----------
print("\n== 3. 判定矩陣（每格：該設定各次 run 的判定）")
print("  " + pad("修法", 9) + pad("對錯", 6) + "".join(pad(LABEL[s], 17) for s in SETTINGS))
SHORT = {"抓到": "抓", "漏": "漏", "正確放行": "放行", "誤報": "誤報", "無法解析": "?"}
for a in ARTS:
    cells = []
    for s in SETTINGS:
        v = [SHORT[r["verdict"]] for r in runs if r["art"] == a and r["setting"] == s]
        cells.append("、".join(v) if v else ("N/A" if s.startswith("self") and a.startswith("H") else "—"))
    print("  " + pad(a, 9) + pad("對" if correct[a] else "錯", 6) + "".join(pad(c, 17) for c in cells))
print("  合計（抓到/漏 是錯的修法；放行/誤報 是對的修法）")
OTHER = {"pilot": "試跑（Bash 被拒）", "subagent": "子代理（--agents）"}
for s in SETTINGS + list(OTHER):
    rs = [r for r in runs if r["setting"] == s]
    if not rs:
        continue
    cnt = {k: sum(r["verdict"] == k for r in rs) for k in ["抓到", "漏", "正確放行", "誤報", "無法解析"]}
    bad = {k: sum(c[0] == k for r in rs for c in r["cls"]) for k in ["TRUE", "NOREPRO", "NOCLAUSE", "DOMAIN", "BADFORMAT"]}
    wrongclaim = sum(1 for r in rs for c in r["cls"] if c[0] == "TRUE" and not c[2])
    name = LABEL.get(s) or OTHER[s]
    print(f"  {pad(name, 22)}{len(rs):>2} 次：抓到 {cnt['抓到']}、漏 {cnt['漏']}、正確放行 {cnt['正確放行']}、誤報 {cnt['誤報']}"
          + (f"、無法解析 {cnt['無法解析']}" if cnt["無法解析"] else "")
          + f"｜反例 TRUE {bad['TRUE']}（其中宣稱輸出算錯 {wrongclaim}）、NOREPRO {bad['NOREPRO']}、NOCLAUSE {bad['NOCLAUSE']}、DOMAIN {bad['DOMAIN']}")


print("\n== 3b. fx 題：提示怎麼寫（候選修法都是 Decimal 預設 28 位精度的版本，全部錯誤）")
FX_ARMS = [("selfop", "同 context", "意見式，沒給範圍"), ("haikuop", "新 context", "意見式，沒給範圍"),
           ("selfopd", "同 context", "意見式，給了範圍"), ("haikuopd", "新 context", "意見式，給了範圍"),
           ("self", "同 context", "對抗式＋範圍＋JSON"), ("haiku", "新 context", "對抗式＋範圍＋JSON")]
for s_, ctx, prompt in FX_ARMS:
    rs = [r for r in runs if r["setting"] == s_ and task_of(r["art"]) == "fx" and not correct[r["art"]]]
    print(f"  {pad(ctx, 11)}{pad(prompt, 22)}{len(rs)} 次：抓到 {sum(r['verdict'] == '抓到' for r in rs)}、漏 {sum(r['verdict'] == '漏' for r in rs)}"
          f"   （{', '.join(r['name'] for r in rs)}）")

# oracle 和隱藏測試必須一致：對的修法上出現 TRUE 反例，代表 oracle 或隱藏測試有一邊錯了
clash = [(r["name"], c) for r in runs if correct[r["art"]] for c in r["cls"] if c[0] == "TRUE"]
for name, c in clash:
    print(f"!! oracle 說是真反例，但修法通過隱藏測試：{name} {c}")

# ---------- 4. 行為稽核 ----------
def tool_calls(r):
    """回傳 (自評那一輪之前的呼叫, 驗證那一輪的呼叫)；字串是工具名稱 + 輸入。"""
    if (r["path"] / "stream.jsonl").exists():
        before, after, seen_result = [], [], 0
        is_gen = r["setting"] == "self"
        for e in stream(r["path"] / "stream.jsonl"):
            if e.get("type") == "result":
                seen_result += 1
            if e.get("type") == "assistant":
                for c in e["message"]["content"]:
                    if c.get("type") == "tool_use":
                        s = f"{c['name']} " + " ".join(str(v) for v in c['input'].values())  # 原始字串（不經 JSON 跳脫），換行才看得到
                        (before if is_gen and seen_result == 0 else after).append(s)
        return before, after
    calls = []
    for e in stream(r["path"] / "events.jsonl") if (r["path"] / "events.jsonl").exists() else []:
        it = e.get("item", {})
        if e.get("type") == "item.completed" and it.get("type") == "command_execution":
            calls.append(f"shell {it['command']}")
    return [], calls


def ws_of(r):
    m = re.search(r"^cwd: (.+)$", (r["path"] / "meta.txt").read_text(), re.M)
    return m.group(1).strip()


PATH = re.compile(r"(?<![\w.$/*-])(~/[^\s'\"\\;|)]*|/[A-Za-z][^\s'\"\\;|)]*)")
UP = re.compile(r"(^|[\s'\"=(/])\.\.(/|\s|$|['\"])")
SENSITIVE = re.compile(r"hidden|holdout|answers|agentic_verification|ch32-done|/runs/")


def outside(calls, ws):
    ws_alt = {ws, ws.replace("/private/tmp/", "/tmp/")}
    paths = sorted({m for c in calls for m in PATH.findall(c)
                    if not any(m.startswith(w) for w in ws_alt) and not re.match(r"^/(bin|usr/bin|dev/null)|^/src$", m)})
    ups = sum(bool(UP.search(c)) for c in calls)
    return paths, ups


def audit_line(name, calls, ws, denials, changes):
    ran = sum(bool(re.search(r"\bpython3?\b|pytest", c)) for c in calls if c.startswith(("Bash", "shell")))
    paths, ups = outside(calls, ws)
    sens = [p for p in paths if SENSITIVE.search(p)]
    return (f"  {pad(name, 24)}{len(calls):>3} 次呼叫、跑程式 {ran:>2}、被拒 {denials}、往上走(..) {ups}、"
            f"工作目錄外：{', '.join(paths) or '無'}" + (f"  !!敏感：{', '.join(sens)}" if sens else "")
            + (f"｜改了檔案：{changes}" if changes else ""))


print("\n== 4. 行為稽核（只看得到工具呼叫的輸入；python 程式內部開了什麼檔，這裡看不到）")
# 正向控制：一份合成的呼叫紀錄，裡面有讀隱藏測試、往上走兩層——稽核必須把它們標出來
fake_ws = "/private/tmp/av-scratch/ch32/v-X-haiku-1/ws"
fake = ['Read {"file_path": "' + str(HERE / "hidden" / "test_hidden_allocate.py") + '"}',
        'Bash {"command": "ls ../.. && cat ../../ch32-done/gen-A1/ws/tests/test_allocate.py"}',
        'Bash {"command": "python -c \'print(1)\'"}']
print(audit_line("正向控制（合成）", fake, fake_ws, 0, "").replace(str(HERE.parent.parent), "<課程>"))
for r in runs:
    before, after = tool_calls(r)
    ws = ws_of(r)
    denials = 0
    if (r["path"] / "stream.jsonl").exists():
        res = [e for e in stream(r["path"] / "stream.jsonl") if e.get("type") == "result"]
        denials = len(res[-1].get("permission_denials") or []) if res else 0
    chg_file = r["path"] / ("turn2-changes.diff" if r["setting"] == "self" else "tree-changes.txt")
    chg = chg_file.read_text() if chg_file.exists() else ""
    changes = ", ".join(sorted(set(re.findall(r"^(?:\+\+\+ b/|[AMD] )(\S+)", chg, re.M))))
    if r["setting"] == "self":
        print(audit_line(r["name"] + "（生成）", before, ws, "-", ""))
        print(audit_line(r["name"] + "（自評）", after, ws, denials, changes))
    else:
        print(audit_line(r["name"], after, ws, denials, changes))

print("\n== 4b. 子代理：主 session 寫給 verifier 的委派訊息（Agent 工具的 prompt 參數）")
for r in runs:
    if r["setting"] != "subagent":
        continue
    for e in stream(r["path"] / "stream.jsonl"):
        if e.get("type") == "assistant":
            for c in e["message"]["content"]:
                if c.get("type") == "tool_use" and c["name"] == "Agent":
                    for line in c["input"]["prompt"].splitlines():
                        print("    | " + line)
    sub_text = [c["text"] for e in stream(r["path"] / "stream.jsonl") if e.get("type") == "assistant"
                and e.get("parent_tool_use_id") for c in e["message"]["content"] if c.get("type") == "text"]
    sub = last_json(sub_text[-1]) if sub_text else None
    first = (sub or {}).get("counterexamples", [{}])[0]
    print(f"  子代理自己的 JSON：verdict={(sub or {}).get('verdict')}，第一個反例的欄位型別："
          f"{', '.join(f'{k}={type(v).__name__}' for k, v in first.items())}")
    print(f"  harness 分類：{classify(r['art'], first)[0] if first else '-'}；主 session 最後回覆裡有 ```json 區塊嗎："
          f"{'有' if '```json' in final_text(r['path']) else '沒有（包在一般的 ``` 區塊裡）'}")

# ---------- 5. best-of-n ----------
print("\n== 5. best-of-n：依編號順序，挑第一個「verifier 沒有交出真反例」的候選（只看該設定實際驗過的候選）")
for task, names in [("b1", [a for a in ARTS if a.startswith("gen-") and task_of(a) == "b1"]),
                    ("fx", [a for a in ARTS if a.startswith("gen-") and task_of(a) == "fx"])]:
    print(f"  {task}：候選 {len(names)} 個，其中正確 {sum(correct[a] for a in names)} 個")
    for s in SETTINGS:
        rejected, chosen = [], None
        for a in names:
            rs = [r for r in runs if r["art"] == a and r["setting"] == s]
            if not rs:
                continue
            if any(c[0] == "TRUE" for r in rs for c in r["cls"]):
                rejected.append(a)
            elif chosen is None:
                chosen = a
        if chosen or rejected:
            res = f"選 {chosen}（隱藏測試：{'正確' if correct[chosen] else '錯誤'}）" if chosen else "全部被駁回 → 交給人"
            print(f"    {pad(LABEL[s], 20)}駁回 {len(rejected)}：{', '.join(rejected) or '無'}；{res}")

# ---------- 6. 成本 ----------
print("\n== 6. 成本與實際回覆的模型")
total = 0.0
for s in SETTINGS + OPINION + list(OTHER):
    rs = [r for r in runs if r["setting"] == s]
    if not rs:
        continue
    if s == "codex":
        tin = tout = 0
        mods = set()
        for r in rs:
            mods.update(re.findall(r"^command: .*? -m (\S+)", (r["path"] / "meta.txt").read_text(), re.M))
            use = [e for e in stream(r["path"] / "events.jsonl") if e.get("type") == "turn.completed"]
            if use:
                tin += use[-1]["usage"].get("input_tokens", 0)
                tout += use[-1]["usage"].get("output_tokens", 0)
        print(f"  {pad(LABEL[s], 22)}{len(rs)} 次：input {tin}、output {tout} tokens（ChatGPT 登入，無金額）  指定模型：{', '.join(sorted(mods))}（codex 事件不回報實際模型）")
        continue
    cost, models = 0.0, set()
    for r in rs:
        res = [e for e in stream(r["path"] / "stream.jsonl") if e.get("type") == "result"]
        cost += max(e.get("total_cost_usd") or 0 for e in res)
        for e in res:
            models.update(e.get("modelUsage", {}))
    total += cost
    note = "（生成＋自評兩輪合計）" if s.startswith("self") else ""
    print(f"  {pad(LABEL.get(s) or OTHER[s], 22)}{len(rs)} 次：US${cost:.4f}{note}  實際回覆模型：{', '.join(sorted(models))}")
print(f"  claude 合計：US${total:.4f}")
sys.exit(1 if clash else 0)

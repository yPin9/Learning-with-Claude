"""檢查練習 A 的四份交付物：格式、出處、引文、客服單張數、人日。
用法：uv run python practice-a/check.py 目錄　有問題時 exit 1。它不判斷結論對不對，只判斷結論有沒有根據。"""
import csv
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
D = Path(sys.argv[1])
VERDICTS = ("支持", "不支持", "還不知道")
rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
ANS = {f"{f.stem}-A{n}": t for f in sorted(Path("data/interviews").glob("I0*.md"))
       for n, t in re.findall(r"^- A(\d+)：(.+)$", f.read_text(encoding="utf-8"), re.M)}
TICKETS = Counter(r["ux_id"] for r in rows("data/support_tickets.csv"))
NOTES = {r["id"]: r["note"] for r in rows("data/backlog.csv")}
CLAIMS = [r["id"] for r in rows(HERE / "claims.csv")]
# 只能當線索：答的是引導、假設、許願式問題（與 ch05/check_models.py 同一份），以及 backlog 的備註（轉述）
WEAK = {"I03-A2", "I03-A3", "I05-A1", "I05-A2", "I05-A3", "I05-A5"} | set(NOTES)
bad = []


def err(f, msg):
    bad.append(f"{f}  {msg}")


def sections(name):
    """讀 md，回傳 {二級標題: 內文}。"""
    parts = re.split(r"^## (.+)$", (D / name).read_text(encoding="utf-8"), flags=re.M)
    return {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}


def need(name, titles):
    s = sections(name)
    for t in titles:
        if not s.get(t):
            err(name, f"缺「{t}」或內容是空的")
    return {t: s.get(t, "") for t in titles}


def table(text):
    """表格資料列；去掉標題列與分隔線。"""
    t = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in text.splitlines() if ln.startswith("|")]
    return t[2:]


# 1 研究計畫
F = "1-plan.md"
p = need(F, ["要做的決定", "現有資料已經回答的", "還缺的資訊", "會改變決定的結果", "方法", "找誰", "時程與人日", "同意與資料保存"])
if "BL-01" not in p["要做的決定"]:
    err(F, "「要做的決定」沒有指到 backlog 項目 BL-01")
flips = [ln for ln in p["會改變決定的結果"].splitlines() if ln.startswith("- 如果")]
if len(flips) < 2 or not all("→" in ln and re.search(r"\d", ln) for ln in flips):
    err(F, "「會改變決定的結果」要有兩條以上「- 如果…→…」，每條都要有數字門檻")
if len({ln.split("→")[-1].strip() for ln in flips}) < len(flips):
    err(F, "不同的結果導向同一個行動：這個研究改變不了決定")
if p["找誰"] and len(table(p["找誰"])) < 3:
    err(F, "「找誰」少於三種人")
if p["時程與人日"]:
    days = sum(float(r[-1]) for r in table(p["時程與人日"]))
    if days > 5:
        err(F, f"人日加起來 {days:g}，超過 5")
if p["同意與資料保存"] and not re.search(r"\d{4}-\d{2}-\d{2}", p["同意與資料保存"]):
    err(F, "「同意與資料保存」沒有寫刪除日期")

# 2 訪談題：字面規則沿用 Ch 4 的 lint
F = "2-questions.md"
text = (D / F).read_text(encoding="utf-8")
qs = re.findall(r"^- (Q\d+)：(.+)$", text, re.M)
out = subprocess.run([sys.executable, "ch04/lint_questions.py", str(D / F)], capture_output=True, text=True, check=True).stdout
for tag, q in re.findall(r"^  \S+?-Q\d+  (\S+)  (.+)$", out, re.M):
    if tag != "封閉":  # 封閉題可以用來確認事實，只擋引導與假設
        err(F, f"{tag}：{q}")
if len(qs) < 6:
    err(F, f"只有 {len(qs)} 題，至少 6 題")
if sum(bool(re.search(r"上次|上一次|最近一次|昨天|上週|上個月", q)) for _, q in qs) < 2:
    err(F, "問過去具體事件的題目少於 2 題")
for k, q in qs[:3]:
    if re.search(r"AI|一句話", q):
        err(F, f"{k} 太早提到方案：{q}")
if missing := [f"Q{i}" for i in range(1, 7) if f"草稿 Q{i}" not in text]:
    err(F, f"草稿 {'、'.join(missing)} 沒有交代（改寫或刪掉都要寫理由）")

# 3 判讀
F = "3-evidence.csv"
judged = {}
for r in rows(D / F):
    cid, v, src = r["claim_id"], r["verdict"], [s for s in r["sources"].split("；") if s]
    judged[cid] = v
    if v not in VERDICTS:
        err(F, f"{cid} 的判讀是「{v}」，只能是{'／'.join(VERDICTS)}")
    strong = []
    for s in src:
        if m := re.fullmatch(r"(UX-\d+)=(\d+)", s):
            if TICKETS[m[1]] != int(m[2]):
                err(F, f"{cid} 寫 {s} 張，資料裡是 {TICKETS[m[1]]} 張")
            strong.append(s)
        elif s not in ANS and s not in NOTES:
            err(F, f"{cid} 的出處 {s} 不存在")
        elif s not in WEAK:
            strong.append(s)
    if v != "還不知道" and not strong:
        err(F, f"{cid} 判「{v}」，但出處只有線索（{'、'.join(src) or '空白'}）")
    if v == "還不知道" and not r["how_to_know"].strip():
        err(F, f"{cid} 判「還不知道」，沒有寫怎麼才會知道")
    for q in re.findall(r"「([^」]+)」", r["reason"]):
        if not any(q in ANS.get(s, "") + NOTES.get(s, "") for s in src):
            err(F, f"{cid} 的引文「{q}」不在它列的出處裡")
if gap := [c for c in CLAIMS if c not in judged]:
    err(F, f"沒有判讀：{'、'.join(gap)}")

# 4 一頁結論
F = "4-conclusion.md"
c = need(F, ["建議", *VERDICTS, "下一步"])
body = re.sub(r"\s", "", (D / F).read_text(encoding="utf-8"))
if len(body) > 900:
    err(F, f"{len(body)} 字，超過一頁（900 字）")
if m := re.search(r"\d+% ?的?(使用者|受訪者|客戶|人)|(使用者|客戶|大家)都", body):
    err(F, f"「{m[0]}」：六個人不能寫成比例或全體")
if "BL-01" not in c["建議"]:
    err(F, "「建議」沒有說 BL-01 怎麼辦")
if not re.search(r"\d{4}-\d{2}-\d{2}", c["下一步"]):
    err(F, "「下一步」沒有日期")
for v in VERDICTS:
    for ln in filter(lambda x: x.startswith("- "), c[v].splitlines()):
        ids = re.findall(r"〔(C\d)〕", ln)
        if not ids:
            err(F, f"「{v}」有一條沒有標宣稱編號：{ln[2:20]}…")
        for i in ids:
            if judged.get(i) != v:
                err(F, f"{i} 放在「{v}」，判讀表寫的是「{judged.get(i)}」")

print(f"{D}：{len(qs)} 題、{len(judged)} 個宣稱（{'、'.join(f'{v} {list(judged.values()).count(v)}' for v in VERDICTS)}）、結論 {len(body)} 字")
for b in bad:
    print(f"  ✗ {b}")
print("  PASS" if not bad else f"  FAIL：{len(bad)} 個問題")
sys.exit(1 if bad else 0)

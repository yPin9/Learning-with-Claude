"""把架構規則寫成會失敗的檢查。規則在 rules.csv，舊帳在 frozen.json，例外在 exceptions.csv。
用法：python -m ch35.fit --today 2027-02-19 [--when 合併前] [--root 程式資料夾] [--measures 量測檔] [--tighten]
結束碼：0 通過、1 有問題、2 有規則什麼都沒檢查到。--tighten 只會刪掉已修好的舊帳，不會加新的。"""
import argparse
import ast
import configparser
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from ch33.drift import imports

HERE = Path("ch35")
MAY_USE = {"importer": {"db"}, "notify": {"db"}, "tracking": {"db"}, "api": {"db"}, "reports": {"db"}, "db": set()}
TENANT_TABLES = r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:parcels|events|notices|tenant_daily)\b"
WRITE_EVENTS = r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+events\b"
PRIVATE = {"phone", "recipient", "address"}
LOGS = {"debug", "info", "warning", "error", "exception"}


def trees(root):
    for f in sorted(Path(root).rglob("*.py")): yield f.parent.name if f.name == "__init__.py" else f"{f.parent.name}/{f.stem}", ast.parse(f.read_text("utf-8"))


def calls(tree, names):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and (n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")) in names: yield n


def words(node):
    """這段程式提到的名字：變數、屬性、字典的鍵。"""
    for n in ast.walk(node):
        if isinstance(n, ast.Name): yield n.id
        elif isinstance(n, ast.Attribute): yield n.attr
        elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant): yield n.slice.value


# 每條程式規則回傳 (查了幾處, [違規的穩定名稱])。名稱不含行號，上面多一行空白不會變成新的違規。
def direction(root):
    real = imports(root)
    return sum(len(v) for v in real.values()), [f"{a} → {b}" for a in sorted(real) for b in sorted(real[a]) if b not in MAY_USE.get(a, set())]


def tenant(root):
    n, bad = 0, []
    for where, tree in trees(root):
        for c in calls(tree, {"query"}):
            sql = c.args[0] if c.args else None
            if not (isinstance(sql, ast.Constant) and isinstance(sql.value, str)): n += 1; bad.append(f"{where}：SQL 是組出來的，看不懂"); continue
            if not re.search(TENANT_TABLES, sql.value, re.I): continue
            n += 1; ok = re.search(r"INTO\s+\w+\s*\([^)]*\btenant_id\b" if "INSERT" in sql.value.upper() else r"\bWHERE\b.*\btenant_id\s*=", sql.value, re.I | re.S)
            if not ok: bad.append(f"{where}：{' '.join(sql.value.replace(',', ' ').split())}")
    return n, bad


def logs(root):
    n, bad = 0, []
    for where, tree in trees(root):
        for c in calls(tree, LOGS):
            n += 1; hit = sorted(PRIVATE & {w for a in c.args for w in words(a) if isinstance(w, str)})
            if hit: bad.append(f"{where}：日誌寫了 {'、'.join(hit)}")
    return n, bad


def waiting(root):
    c = configparser.ConfigParser(); c.read(Path(root) / "settings.ini", encoding="utf-8"); n, bad = 0, []
    if c.has_option("importer", "event_tx_seconds") and c.has_option("changes", "wait_seconds"):
        tx, wait = c.getfloat("importer", "event_tx_seconds"), c.getfloat("changes", "wait_seconds"); n += 1
        if not 0 < tx < wait: bad.append(f"交易上限 {tx:g} 秒，清單只等 {wait:g} 秒")
    for where, tree in trees(root):
        safe = {id(x) for w in ast.walk(tree) if isinstance(w, ast.With) and any(True for i in w.items for _ in calls(i.context_expr, {"event_tx"})) for x in ast.walk(w)}
        for x in ast.walk(tree):
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and re.search(WRITE_EVENTS, x.value, re.I):
                n += 1
                if id(x) not in safe: bad.append(f"{where}：寫事件表沒有經過 event_tx")
    return n, bad


def contract(root):
    old, p = json.loads((HERE / "released.json").read_text("utf-8")), Path(root) / "contract.json"; new = json.loads(p.read_text("utf-8")) if p.exists() else {}; bad = []
    for f, was in old.items():
        now = new.get(f)
        if now is None: bad.append(f"{f}：拿掉了")
        elif now["type"] != was["type"]: bad.append(f"{f}：{was['type']} 變成 {now['type']}")
        elif now["null"] and not was["null"]: bad.append(f"{f}：開始會是 null")
    return len(old), bad


CODE = {"F1": direction, "F2": tenant, "F3": logs, "F4": waiting, "F5": contract}


def read(path): return list(csv.DictReader(Path(path).open(encoding="utf-8")))


def measured(rule, rows, today):
    """數字規則：超過上限算違規；沒有量到、或量測太舊，也算違規。"""
    row = next((r for r in rows if r["rule"] == rule), None)
    if not row: return 0, []
    age, bad = (today - date.fromisoformat(row["measured_on"])).days, []
    if age > int(row["max_age"]): bad.append(f"量測停在 {row['measured_on']}，已經 {age} 天")
    if float(row["value"]) > float(row["limit"]): bad.append(row["item"])
    return 1, bad


def judge(today, root=HERE / "shop", when=None, measures=HERE / "measures.csv", frozen=None, exceptions=None, rules=None):
    """回傳每條規則一列：違規分成新增、舊帳、例外，加上過期的例外與已修好的舊帳。"""
    frozen = json.loads((HERE / "frozen.json").read_text("utf-8")) if frozen is None else frozen
    exceptions, rules, rows = exceptions if exceptions is not None else read(HERE / "exceptions.csv"), rules or read(HERE / "rules.csv"), read(measures); out = []
    for r in rules:
        if when and r["when"] != when: continue
        k = r["rule"]; n, bad = CODE[k](root) if k in CODE else measured(k, rows, today); mine = {e["key"]: e for e in exceptions if e["rule"] == k}
        live = {x for x, e in mine.items() if date.fromisoformat(e["until"]) >= today}; old = set(frozen.get(k, []))
        out.append(dict(r, n=n, new=[b for b in bad if b not in old and b not in mine], old=[b for b in bad if b in old], ok=[b for b in bad if b in live],
                        late=[b for b in bad if b in mine and b not in live], fixed=sorted(old - set(bad)), blank=[c for c in ("why", "basis", "owner", "when") if not r[c].strip()]))
    return out


def code(res):
    if not res or any(not r["n"] for r in res): return 2
    return int(any(r["new"] or r["late"] or r["fixed"] or r["blank"] for r in res))


def show(res):
    for r in res:
        red = not r["n"] or r["new"] or r["late"] or r["fixed"] or r["blank"]
        print(f"  {'紅' if red else '綠'}  {r['rule']} {r['name']}（{r['when']}；查了 {r['n']} 處，舊帳 {len(r['old'])}，例外 {len(r['ok'])}）")
        for b in r["new"]: print(f"        新的違規：{b}\n        為什麼：{r['why']}｜依據：{r['basis']}｜問：{r['owner']}")
        for b in r["late"]: print(f"        例外到期：{b}｜問：{r['owner']}")
        for b in r["fixed"]: print(f"        已經修好：{b}。跑 --tighten 把舊帳刪掉，免得它回來")
        if not r["n"]: print("        什麼都沒檢查到")
        if r["blank"]: print(f"        規則少了：{'、'.join(r['blank'])}")
    c = code(res); print(f"  {['通過', '有問題', '有規則沒檢查到任何東西'][c]}：{len(res)} 條規則"); return c


def tighten(res, path=HERE / "frozen.json"):
    f = json.loads(Path(path).read_text("utf-8"))
    for r in res: f[r["rule"]] = [x for x in f.get(r["rule"], []) if x not in r["fixed"]]
    Path(path).write_text(json.dumps({k: v for k, v in f.items() if v}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--today", required=True, type=date.fromisoformat); a.add_argument("--when"); a.add_argument("--root", default=HERE / "shop")
    a.add_argument("--measures", default=HERE / "measures.csv"); a.add_argument("--tighten", action="store_true"); o = a.parse_args()
    print(f"[{o.today}{'｜' + o.when if o.when else ''}]"); res = judge(o.today, o.root, o.when, o.measures)
    if o.tighten: tighten(res); print("  舊帳只減不增，已更新 frozen.json"); res = judge(o.today, o.root, o.when, o.measures)
    sys.exit(show(res))

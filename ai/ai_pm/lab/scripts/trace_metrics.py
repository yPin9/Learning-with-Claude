#!/usr/bin/env python3
"""編號鏈 MET ↔ EVT 的檢查（trace.py 的 metrics 子命令），也負責產生 artifacts/baseline_numbers.json。

用法（在 lab/ 底下）：
  uv run python scripts/trace.py metrics                    # 平常用這個
  uv run python scripts/trace.py metrics --json             # 機器可讀的結果
  uv run python scripts/trace.py metrics --write-baseline   # 依 sql/ 重算並改寫 artifacts/baseline_numbers.json
  uv run python scripts/trace_metrics.py ...                # 同上，直接跑這個模組也可以
  # 檢查別的版本（例如你自己寫的字典）：--metrics、--events、--db、--sql-dir、--baseline 都可以換

檢查項目（任何一項 FAIL 就 exit 1）：
  M1  metrics.md 每個 MET 的「來源事件」引用的 EVT 都存在於 events.md，而且編號後面寫的事件名稱和 events.md 一致
  M2  雙向對得上：MET 列了 EVT，那個 EVT 的「對應指標」也要列這個 MET；反之亦然
  M3  每個 MET 的 SQL 檔存在、在 events.db 跑得出數字；sql/met*.sql 和 MET 一一對應（不多不少）
  M4  基準值：寫「上線後才有」的，SQL 不能有基準期的列、試點期 treatment 要算得出數字；
      寫了數字的，第一個數字＝value，「分子／分母」＝numerator／denominator（分布類寫「n = …」＝n），
      其他數字（例如嚴格版、桌機對照）要等於基準期那一列的某一欄；比對時依字典寫的小數位數四捨五入
  E1  events.md 的範例 JSON 都是資料庫裡真的那一列（依 event_id 逐欄比對）
  E2  events 與 pilot_events 的每一列都符合 events.md：事件名稱、必帶屬性、沒有規格外的屬性、型別、
      列舉值、範圍、格式，以及條件屬性（created_via = nl 才帶 request_id、倒讚才可帶 reason）
  E2' 事件之間的一致性（結果和 E2 列在一起）：基準期沒有 nl_ 事件、control 組沒有 nl_ 事件、nl_proposal_confirmed 的 edited
      和同一輪有沒有 nl_proposal_edited 一致、nl_declined_shown 一定對到同一輪 action = decline 的回應、
      user_id／tenant_id 都在 users／tenants 表且彼此相符
  B1  artifacts/baseline_numbers.json 和 sql/ 現在算出來的一致（檔案不存在記 WARN；用 --write-baseline 產生）

資料庫一律用唯讀模式開啟；這支腳本不呼叫模型，也不改資料庫。
"""
import argparse
import json
import math
import pathlib
import re
import sqlite3
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))

DEFAULTS = {
    "metrics": LAB / "artifacts" / "metrics.md",
    "events": LAB / "artifacts" / "events.md",
    "db": LAB / "data" / "events.db",
    "sql_dir": LAB / "sql",
    "baseline": LAB / "artifacts" / "baseline_numbers.json",
}
MET_RE = re.compile(r"MET-\d{2}")
EVT_RE = re.compile(r"EVT-\d{2}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}(?:\s*[～~]\s*(?:\d{4}-)?\d{2}-\d{2})?")
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
NOT_YET = "上線後才有"
FORMATS = {"YYYY-MM-DD HH:MM:SS": re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")}
APP_VERSION_RE = re.compile(r"\d{4}\.\d{2}|\d+\.\d+\.\d+")

# baseline_numbers.json 收哪些輔助查詢（基準期）與試點查詢（模擬）
BASELINE_QUERIES = ["funnel", "weekly_conversion_ci", "cohort_retention", "dau_mau", "ghost_by_lead_time",
                    "rebook_by_segment", "reach_segments", "problem_costs", "dq_bookings_vs_events",
                    "dq_duplicate_events"]
PILOT_QUERIES = ["pilot_did", "pilot_weekly", "pilot_nl_breakdown", "monitor_daily"]


# --------------------------------------------------------------------------- 解析 markdown
def split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def md_tables(text: str):
    """產生 [(表頭, [列...])]；只認「表頭列＋分隔列」開頭的表格。"""
    lines = text.splitlines()
    i = 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*", lines[i + 1]):
            header, rows, j = split_row(lines[i]), [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def sections(text: str, prefix: str) -> dict:
    """依「## PREFIX-NN 標題」切段，回傳 {編號: (標題, 內文)}。"""
    out = {}
    parts = re.split(rf"^## ({prefix}-\d{{2}})\s+(.*)$", text, flags=re.M)
    for k in range(1, len(parts), 3):
        out[parts[k]] = (parts[k + 1].strip(), parts[k + 2])
    return out


def unquote(cell: str) -> str:
    return cell.strip().strip("`").strip()


def parse_prop_table(body: str) -> dict:
    for header, rows in md_tables(body):
        if header[:3] == ["屬性", "型別", "必帶"]:
            return {unquote(r[0]): {"type": r[1], "required": r[2], "rule": r[3] if len(r) > 3 else ""} for r in rows}
    return {}


def parse_events(path: pathlib.Path) -> dict:
    text = path.read_text(encoding="utf-8")
    common = {}
    m = re.search(r"^## 前端共同屬性$(.*?)(?=^## )", text, flags=re.M | re.S)
    if m:
        common = parse_prop_table(m.group(1))
    evts = {}
    for eid, (title, body) in sections(text, "EVT").items():
        name = title.split()[0]
        sender = re.search(r"\*\*送出端\*\*：\s*(\S+)", body)
        mets = re.search(r"\*\*對應指標\*\*：(.*)", body)
        examples = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", body, flags=re.S)]
        evts[eid] = {"name": name, "sender": sender.group(1)[:2] if sender else "", "props": parse_prop_table(body),
                     "mets": MET_RE.findall(mets.group(1)) if mets else [], "examples": examples}
    return {"common": common, "evts": evts}


def parse_metrics(path: pathlib.Path) -> dict:
    text = path.read_text(encoding="utf-8")
    mets = {}
    for mid, (title, body) in sections(text, "MET").items():
        fields = {}
        for header, rows in md_tables(body):
            if header[:2] == ["欄位", "內容"]:
                fields = {r[0]: r[1] if len(r) > 1 else "" for r in rows}
        src = fields.get("來源事件", "")
        sql = re.search(r"`(sql/[^`]+\.sql)`", fields.get("SQL", ""))
        mets[mid] = {"title": title, "fields": fields,
                     "evts": EVT_RE.findall(src),
                     "evt_names": dict(re.findall(r"(EVT-\d{2})\s+([a-z_]+)", src)),
                     "baseline": fields.get("基準值", ""), "sql": sql.group(1) if sql else None}
    return mets


# --------------------------------------------------------------------------- 跑 SQL
def connect(db: pathlib.Path) -> sqlite3.Connection:
    if not db.exists():
        raise SystemExit(f"找不到資料庫 {db}；先跑 uv run python scripts/gen_events.py")
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def run_sql(con: sqlite3.Connection, path: pathlib.Path):
    cur = con.execute(path.read_text(encoding="utf-8"))
    cols = [d[0] for d in cur.description]
    return cols, [dict(zip(cols, r)) for r in cur.fetchall()]


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v))


def to_num(s: str) -> float:
    return float(s.replace(",", ""))


def same_written(written: str, actual) -> bool:
    """字典寫的數字（依它的小數位數）和 SQL 算出的值四捨五入後相同。"""
    if not is_num(actual):
        return False
    decimals = len(written.split(".")[1]) if "." in written else 0
    return abs(round(float(actual), decimals) - to_num(written)) < 1e-9


# --------------------------------------------------------------------------- 檢查
class Report:
    def __init__(self):
        self.items = []

    def add(self, check, subject, status, msg=""):
        self.items.append({"check": check, "subject": subject, "status": status, "message": msg})

    def count(self, status):
        return sum(i["status"] == status for i in self.items)


def check_links(rep: Report, mets: dict, evts: dict):
    for mid, m in mets.items():
        problems = []
        if not m["evts"]:
            problems.append("「來源事件」沒有任何 EVT 編號")
        for e in m["evts"]:
            if e not in evts:
                problems.append(f"{e} 不存在於 events.md")
            elif e in m["evt_names"] and m["evt_names"][e] != evts[e]["name"]:
                problems.append(f"{e} 寫成 {m['evt_names'][e]}，events.md 是 {evts[e]['name']}")
        rep.add("M1", mid, "FAIL" if problems else "OK", "；".join(problems) or f"引用 {len(m['evts'])} 個 EVT")
    for mid, m in mets.items():
        miss = [e for e in m["evts"] if e in evts and mid not in evts[e]["mets"]]
        if miss:
            rep.add("M2", mid, "FAIL", f"列了 {'、'.join(miss)}，但它們的「對應指標」沒有 {mid}")
    for eid, e in evts.items():
        problems = []
        for mid in e["mets"]:
            if mid not in mets:
                problems.append(f"{mid} 不存在於 metrics.md")
            elif eid not in mets[mid]["evts"]:
                problems.append(f"{mid} 的「來源事件」沒有 {eid}")
        if problems:
            rep.add("M2", eid, "FAIL", "；".join(problems))
        elif not e["mets"]:
            rep.add("M2", eid, "WARN", "沒有任何指標用到這個事件")
    if not any(i["check"] == "M2" and i["status"] == "FAIL" for i in rep.items):
        rep.add("M2", "全部", "OK", f"{len(mets)} 個 MET、{len(evts)} 個 EVT 雙向對得上")


def check_sql_and_baseline(rep: Report, con, mets: dict, sql_dir: pathlib.Path) -> dict:
    results = {}
    referenced = set()
    for mid, m in mets.items():
        if not m["sql"]:
            rep.add("M3", mid, "FAIL", "「SQL」欄沒有寫 sql/*.sql 路徑")
            continue
        path = sql_dir / pathlib.Path(m["sql"]).name  # 字典寫 sql/xxx.sql；--sql-dir 可以換掉 sql/ 這一層
        referenced.add(path.name)
        if not path.exists():
            rep.add("M3", mid, "FAIL", f"{m['sql']} 不存在")
            continue
        try:
            cols, rows = run_sql(con, path)
        except sqlite3.Error as e:
            rep.add("M3", mid, "FAIL", f"{m['sql']} 跑不起來：{e}")
            continue
        if "value" not in cols:
            rep.add("M3", mid, "FAIL", f"{m['sql']} 沒有 value 欄")
            continue
        numeric = [r for r in rows if is_num(r["value"])]
        if not numeric:
            rep.add("M3", mid, "FAIL", f"{m['sql']} 沒有任何一列算出數字")
            continue
        results[mid] = (cols, rows)
        shown = "、".join(f"{r.get('period')}/{r.get('arm')}={r['value']}" for r in rows)
        rep.add("M3", mid, "OK", f"{m['sql']}：{shown}")
        check_baseline(rep, mid, m["baseline"], rows)
    extra = sorted(p.name for p in sql_dir.glob("met*.sql") if p.name not in referenced)
    if extra:
        rep.add("M3", "sql/", "FAIL", f"沒有 MET 引用的指標查詢：{'、'.join(extra)}")
    return results


def check_baseline(rep: Report, mid: str, cell: str, rows: list):
    base = [r for r in rows if r.get("period") == "baseline"]
    if not cell:
        rep.add("M4", mid, "FAIL", "沒有「基準值」欄")
        return
    if cell.startswith(NOT_YET):
        pilot = [r for r in rows if r.get("period") == "pilot" and r.get("arm") == "treatment" and is_num(r["value"])]
        if base:
            rep.add("M4", mid, "FAIL", f"寫「{NOT_YET}」，SQL 卻算出基準期的列：{base[0]}")
        elif not pilot:
            rep.add("M4", mid, "FAIL", "試點期 treatment 算不出數字（上線後也量不到）")
        else:
            rep.add("M4", mid, "OK", f"{NOT_YET}；模擬試點 treatment = {pilot[0]['value']}")
        return
    if len(base) != 1:
        rep.add("M4", mid, "FAIL", f"基準期應該剛好一列，SQL 給了 {len(base)} 列")
        return
    row = base[0]
    text = MET_RE.sub("", EVT_RE.sub("", DATE_RE.sub("", cell)))
    problems = []
    nums = NUM_RE.findall(text)
    if not nums:
        rep.add("M4", mid, "FAIL", f"基準值「{cell}」裡沒有數字")
        return
    if not same_written(nums[0], row["value"]):
        problems.append(f"寫 {nums[0]}，SQL 的 value 是 {row['value']}")
    used = {0}
    frac = re.search(r"(\d[\d,]*)\s*／\s*(\d[\d,]*)", text)
    if frac:
        for k, col in ((1, "numerator"), (2, "denominator")):
            if not same_written(frac.group(k), row.get(col)):
                problems.append(f"{col} 寫 {frac.group(k)}，SQL 是 {row.get(col)}")
        used |= {nums.index(frac.group(1)), len(nums) - 1 - nums[::-1].index(frac.group(2))}
    nm = re.search(r"\bn\s*=\s*(\d[\d,]*)", text)
    if nm:
        if not same_written(nm.group(1), row.get("n")):
            problems.append(f"n 寫 {nm.group(1)}，SQL 是 {row.get('n')}")
        used.add(nums.index(nm.group(1)))
    for k, w in enumerate(nums):
        if k in used:
            continue
        if not any(same_written(w, v) for c, v in row.items() if c not in ("period", "arm")):
            problems.append(f"「{w}」對不上基準期那一列的任何一欄")
    rep.add("M4", mid, "FAIL" if problems else "OK", "；".join(problems) or f"{cell.split('（')[0]} 與 SQL 一致")


TYPE_OK = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "string[]": lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v),
}


def compile_spec(spec: dict) -> dict:
    """把 events.md 的屬性表轉成可以逐筆檢查的規則。"""
    by_name = {}
    for eid, e in spec["evts"].items():
        props = dict(e["props"])
        if e["sender"] == "前端":
            props = {**spec["common"], **props}
        rules = {}
        for p, d in props.items():
            req = d["required"]
            cond = re.search(r"當\s*`(\w+)`\s*=\s*`(\w+)`", req)
            rule = d["rule"]
            enum = re.search(r"列舉：(.*?)(?:；|$)", rule)
            rng = re.search(r"範圍：\s*≥\s*(-?\d+)", rule)
            fmt = re.search(r"格式：`([^`]+)`", rule)
            rules[p] = {"type": d["type"].split("（")[0].strip(), "required": req.startswith("是"),
                        "cond": cond.groups() if cond else None,
                        "enum": re.findall(r"`([^`]+)`", enum.group(1)) if enum else None,
                        "min": int(rng.group(1)) if rng else None,
                        "format": FORMATS.get(fmt.group(1)) if fmt else None,
                        "down_only": "只有倒讚" in rule}
            if fmt and fmt.group(1) not in FORMATS:
                raise SystemExit(f"{eid} 的 {p} 用了不認得的格式 {fmt.group(1)}，請在 FORMATS 補上")
        by_name[e["name"]] = {"eid": eid, "rules": rules}
    return by_name


def check_row(rules: dict, props: dict) -> list:
    errs = []
    for p in props:
        if p not in rules:
            errs.append(f"規格外的屬性 {p}")
    for p, r in rules.items():
        present = p in props and props[p] is not None
        if r["cond"]:
            need = props.get(r["cond"][0]) == r["cond"][1]
            if need and not present:
                errs.append(f"{r['cond'][0]} = {r['cond'][1]} 時必帶 {p}")
            if present and not need:
                errs.append(f"{p} 只有 {r['cond'][0]} = {r['cond'][1]} 時才帶")
        elif r["required"] and not present:
            errs.append(f"缺必帶屬性 {p}")
        if r["down_only"] and present and props.get("rating") != "down":
            errs.append(f"{p} 只有倒讚時可帶")
        if not present:
            continue
        v = props[p]
        if r["type"] in TYPE_OK and not TYPE_OK[r["type"]](v):
            errs.append(f"{p} 型別應為 {r['type']}")
            continue
        if r["enum"] is not None:
            vals = v if isinstance(v, list) else [v]
            bad = [x for x in vals if x not in r["enum"]]
            if bad:
                errs.append(f"{p} 的值 {bad[0]!r} 不在列舉內")
        if r["min"] is not None and v < r["min"]:
            errs.append(f"{p} = {v} 小於 {r['min']}")
        if r["format"] is not None and not r["format"].fullmatch(v):
            errs.append(f"{p} = {v!r} 格式不符")
        if p == "app_version" and not APP_VERSION_RE.fullmatch(v):
            errs.append(f"app_version = {v!r} 不是 YYYY.MM 也不是語意版本")
    return errs


def check_events(rep: Report, con, spec: dict):
    rules = compile_spec(spec)
    ts_re = FORMATS["YYYY-MM-DD HH:MM:SS"]
    users = dict(con.execute("SELECT user_id, tenant_id FROM users"))
    arms = dict(con.execute("SELECT tenant_id, arm FROM pilot_assignments"))
    # E1 範例
    for eid, e in spec["evts"].items():
        for ex in e["examples"]:
            row = None
            for table in ("events", "pilot_events"):
                row = con.execute(f"SELECT event_id, user_id, tenant_id, ts, name, props FROM {table} WHERE event_id = ?",
                                  (ex.get("event_id"),)).fetchone()
                if row:
                    break
            if row is None:
                rep.add("E1", eid, "FAIL", f"範例 event_id {ex.get('event_id')} 不在資料庫")
                continue
            actual = dict(zip(("event_id", "user_id", "tenant_id", "ts", "name"), row[:5]), props=json.loads(row[5]))
            diff = [k for k in actual if actual[k] != ex.get(k)] + [k for k in ex if k not in actual]
            rep.add("E1", eid, "FAIL" if diff else "OK",
                    f"範例 event_id {ex['event_id']} 和資料庫不同的欄位：{'、'.join(diff)}" if diff
                    else f"範例 event_id {ex['event_id']} 和資料庫一致")
    # E2、E3 逐筆
    for table, period in (("events", "baseline"), ("pilot_events", "pilot")):
        n, errs = 0, {}
        confirmed, edited, declined, decline_resp = {}, set(), [], set()

        def bad(name, msg, eid):
            key = (name, msg)
            errs.setdefault(key, [0, eid])[0] += 1

        for event_id, uid, tid, ts, name, props in con.execute(
                f"SELECT event_id, user_id, tenant_id, ts, name, props FROM {table} ORDER BY event_id"):
            n += 1
            if name not in rules:
                bad(name, "不是 events.md 裡的事件", event_id)
                continue
            if not ts_re.fullmatch(ts):
                bad(name, f"ts 格式不符：{ts}", event_id)
            if users.get(uid) != tid:
                bad(name, "user_id 不在 users 表，或和 tenant_id 對不上", event_id)
            try:
                p = json.loads(props)
            except json.JSONDecodeError:
                bad(name, "props 不是合法 JSON", event_id)
                continue
            if not isinstance(p, dict):
                bad(name, "props 不是 JSON 物件", event_id)
                continue
            for m in check_row(rules[name]["rules"], p):
                bad(name, m, event_id)
            if name.startswith("nl_"):
                if period == "baseline":
                    bad(name, "基準期（功能上線前）不該有 nl_ 事件", event_id)
                elif arms.get(tid) != "treatment":
                    bad(name, "只有 treatment 組會有 nl_ 事件", event_id)
            if name == "booking_created" and period == "baseline" and p.get("created_via") != "form":
                bad(name, "基準期的預約只會是 created_via = form", event_id)
            key = (p.get("request_id"), p.get("turn"))
            if name == "nl_proposal_confirmed":
                confirmed[key] = (p.get("edited"), event_id)
            elif name == "nl_proposal_edited":
                edited.add(key)
            elif name == "nl_declined_shown":
                declined.append((key, event_id))
            elif name == "nl_response_shown" and p.get("action") == "decline":
                decline_resp.add(key)
        for key, (flag, eid) in confirmed.items():
            if bool(flag) != (key in edited):
                bad("nl_proposal_confirmed", "edited 和同一輪有沒有 nl_proposal_edited 不一致", eid)
        for key, eid in declined:
            if key not in decline_resp:
                bad("nl_declined_shown", "找不到同一輪 action = decline 的 nl_response_shown", eid)
        if errs:
            for (name, msg), (cnt, eid) in sorted(errs.items(), key=lambda x: -x[1][0]):
                rep.add("E2", f"{table}.{name}", "FAIL", f"{msg}（{cnt} 筆，例如 event_id {eid}）")
        else:
            rep.add("E2", table, "OK", f"{n} 列事件都符合 events.md（名稱、屬性、型別、列舉、範圍、格式、條件、一致性）")


# --------------------------------------------------------------------------- baseline_numbers.json
def content_sha(db: pathlib.Path) -> str:
    from gen_events import content_hash
    return content_hash(db)


def clean(v):
    return round(v, 6) if isinstance(v, float) else v


def build_baseline(con, db: pathlib.Path, mets: dict, sql_dir: pathlib.Path, results: dict = None) -> dict:
    meta = dict(con.execute("SELECT key, value FROM _meta"))
    out = {
        "_notice": "全部是合成資料算出的數字：data/events.db 由 scripts/gen_events.py 用固定 seed 產生，"
                   "不來自真實系統。本檔由 scripts/trace.py metrics --write-baseline 依 sql/ 重算產生，不要手改。",
        "generated_by": "uv run python scripts/trace.py metrics --write-baseline",
        "db": "data/events.db",
        "seed": int(meta.get("seed", 0)),
        "content_sha256": content_sha(db),
        "baseline_window": meta.get("baseline_window", ""),
        "units": "比例類 value 是百分比；MET-13 是秒；成本是美元；延遲是毫秒",
        "metrics": {},
        "queries": {},
        "simulated_pilot": {
            "_notice": "模擬的 2027-01 試點（未來情境，不是實際發生的資料）：只能拿來示範 Ch 27 試點分析與 Ch 33 觀測，"
                       "不能當基準值，也不能拿去宣稱功能成效。",
            "window": meta.get("pilot_window", ""),
            "metrics": {},
            "queries": {},
        },
    }
    for mid, m in mets.items():
        path = sql_dir / pathlib.Path(m["sql"]).name
        cols, rows = (results or {}).get(mid) or run_sql(con, path)
        base = [r for r in rows if r.get("period") == "baseline"]
        entry = {"name": m["title"], "type": m["fields"].get("類型", ""), "sql": f"sql/{path.name}"}
        if base:
            entry.update({k: clean(v) for k, v in base[0].items() if k not in ("period", "arm")})
        else:
            entry["value"] = None
            entry["status"] = NOT_YET
        out["metrics"][mid] = entry
        pilot = [{k: clean(v) for k, v in r.items()} for r in rows if r.get("period") == "pilot"]
        if pilot:
            out["simulated_pilot"]["metrics"][mid] = {"name": m["title"], "sql": f"sql/{path.name}", "rows": pilot}
    for key, names in (("queries", BASELINE_QUERIES), ("pilot", PILOT_QUERIES)):
        target = out["queries"] if key == "queries" else out["simulated_pilot"]["queries"]
        for q in names:
            path = sql_dir / f"{q}.sql"
            if not path.exists():
                continue
            cols, rows = run_sql(con, path)
            target[q] = {"sql": f"sql/{q}.sql", "columns": cols, "rows": [[clean(r[c]) for c in cols] for r in rows]}
    return out


def check_baseline_file(rep: Report, fresh: dict, path: pathlib.Path):
    if not path.exists():
        rep.add("B1", path.name, "WARN", "檔案不存在；用 --write-baseline 產生")
        return
    old = json.loads(path.read_text(encoding="utf-8"))
    if old == fresh:
        rep.add("B1", path.name, "OK", f"{len(fresh['metrics'])} 個指標、{len(fresh['queries'])} 支輔助查詢都和 SQL 現算的一致")
        return
    diffs = [k for k in fresh if old.get(k) != fresh[k]]
    detail = []
    for label, new, prev in (("metrics", fresh["metrics"], old.get("metrics", {})),
                             ("queries", fresh["queries"], old.get("queries", {})),
                             ("simulated_pilot.metrics", fresh["simulated_pilot"]["metrics"],
                              old.get("simulated_pilot", {}).get("metrics", {})),
                             ("simulated_pilot.queries", fresh["simulated_pilot"]["queries"],
                              old.get("simulated_pilot", {}).get("queries", {}))):
        detail += [f"{label}.{k}" for k in sorted(set(new) | set(prev)) if prev.get(k) != new.get(k)]
    rep.add("B1", path.name, "FAIL", f"和 SQL 現算的不同：{'、'.join(detail or diffs)}；資料或查詢改過就重跑 --write-baseline")


# --------------------------------------------------------------------------- 進入點
def add_arguments(p: argparse.ArgumentParser):
    p.add_argument("--metrics", type=pathlib.Path, default=DEFAULTS["metrics"], help="指標字典（預設 artifacts/metrics.md）")
    p.add_argument("--events", type=pathlib.Path, default=DEFAULTS["events"], help="事件規格（預設 artifacts/events.md）")
    p.add_argument("--db", type=pathlib.Path, default=DEFAULTS["db"], help="資料庫（預設 data/events.db）")
    p.add_argument("--sql-dir", type=pathlib.Path, default=DEFAULTS["sql_dir"], help="查詢目錄（預設 sql/）")
    p.add_argument("--baseline", type=pathlib.Path, default=DEFAULTS["baseline"],
                   help="基準數字檔（預設 artifacts/baseline_numbers.json）")
    p.add_argument("--write-baseline", action="store_true", help="依 sql/ 重算並改寫基準數字檔，再做檢查")
    p.add_argument("--json", action="store_true")


def run(a) -> int:
    spec = parse_events(a.events)
    mets = parse_metrics(a.metrics)
    if not spec["evts"] or not mets:
        print(f"解析不到 EVT 或 MET：{a.events}（{len(spec['evts'])} 個 EVT）、{a.metrics}（{len(mets)} 個 MET）", file=sys.stderr)
        return 2
    con = connect(a.db)
    rep = Report()
    check_links(rep, mets, spec["evts"])
    results = check_sql_and_baseline(rep, con, mets, a.sql_dir)
    check_events(rep, con, spec)
    if not any(i["status"] == "FAIL" and i["check"].startswith("M3") for i in rep.items):
        fresh = build_baseline(con, a.db, mets, a.sql_dir, results)
        if a.write_baseline:
            a.baseline.write_text(json.dumps(fresh, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"已寫入 {a.baseline}", file=sys.stderr)
        check_baseline_file(rep, fresh, a.baseline)
    con.close()
    summary = {"metrics": str(a.metrics), "events": str(a.events), "db": str(a.db),
               "n_met": len(mets), "n_evt": len(spec["evts"]),
               **{k: rep.count(k) for k in ("OK", "WARN", "FAIL")}}
    if a.json:
        print(json.dumps({"summary": summary, "items": rep.items}, ensure_ascii=False, indent=1))
    else:
        print(f"metrics {a.metrics.name} ↔ {a.events.name} ← {a.db.name}（{len(mets)} 個 MET、{len(spec['evts'])} 個 EVT）")
        for it in rep.items:
            print(f"  [{it['status']:4}] {it['check']} {it['subject']}：{it['message']}")
        print(f"總計：OK {summary['OK']}、WARN {summary['WARN']}、FAIL {summary['FAIL']}")
    return 1 if summary["FAIL"] else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(ap)
    return run(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())

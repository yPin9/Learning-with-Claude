"""練習 B 的檢查台：讀一個設計資料夾（design.json、schema.sql、queries.sql），算出數字，只擋下真的會出事的地方。
用法：uv run python practice-b/harness.py practice-b/mine [--index-factor 0.5]"""
import json
import math
import re
import sys
from pathlib import Path

sys.path[:0] = [".", "practice-b"]
import flow
import store
from ch17.lifecycle import P as price
from sdlab import case
from sdlab.doc import Report
from sdlab.stats import table

P95_MS, FRESH_MIN, NOTICE_MIN = 300, 5, 10          # QS5；E2（S01-A2）；Ch 13 用來比較的十分鐘
TRIPWIRE, HIGHEST = .75, 549                        # Ch 1 的占用觸發條件；Ch 4 第一個檔期最忙一小時的八成區間上緣
STALE_PEOPLE = 200                                  # 每天最多幾個人點開通知卻看到舊狀態。這是本練習訂的
SHORTEST_MONTHS = 13                                # 店家比去年同期、運送求償一年（Ch 17）
EXIT_LAST = 28                                      # 大象離開時，線上最後一份在第 28 天刪完（Ch 17 的資料地圖）
SHAPE = {"events": ("split_by", "keep_months"), "raw": ("where", "keep_months", "wait_for_replay"), "queue": ("kind", "same_transaction"),
         "workers": ("import", "send", "wait_between_runs_min"), "stats": ("mode", "update_last", "buckets"), "cache": ("page_ttl_s", "purge_on_write", "purge_before_notify", "never"),
         "changes": ("delay_s",), "isolation": ("second_line", "app_owns_tables", "view_security_invoker", "app_reads_partitions", "elephant"),
         "personal": ("name_phone_days", "photo_days"), "cod": ("delete_after",), "backup": ("days", "redo_deletions_after_restore"), "exit": ("online_days", "backup_days")}
CHOICES = {("events", "split_by"): ("none", *store.SPLITS), ("raw", "where"): ("object_storage", "db_table", "event_row"), ("queue", "kind"): ("none", "db_table", "managed"),
           ("stats", "mode"): ("per_event", "nightly"), ("isolation", "second_line"): ("none", "rls", "schema", "own_db"), ("isolation", "elephant"): ("shared", "own_db")}


def load(folder):
    d = Path(folder); return json.loads((d / "design.json").read_text(encoding="utf-8")), (d / "schema.sql").read_text(encoding="utf-8"), (d / "queries.sql").read_text(encoding="utf-8")


def shape(d, r):
    """欄位齊不齊。缺一格就不往下算，免得把沒寫當成沒問題。"""
    for k, names in SHAPE.items():
        for n in names: r.need(isinstance(d.get(k), dict) and n in d[k], f"design.json 沒有 {k}.{n}")
    if not r.bad:
        for (k, n), ok in CHOICES.items(): r.need(d[k][n] in ok, f"{k}.{n} 要是這幾個之一：{'、'.join(ok)}")
        r.need(d.get("db_slots") in flow.SLOTS, "db_slots 要是 16 或 32")
        for k, n, low in (("workers", "import", 1), ("workers", "send", 1), ("stats", "buckets", 1), ("backup", "days", 1)): r.need(isinstance(d[k][n], int) and d[k][n] >= low, f"{k}.{n} 要是大於等於 {low} 的整數")
    return not r.bad


def numbers(d, facts, factor):
    """每一種流量一列：占用、p95、被拒、狀態與通知最多晚幾分。"""
    hit, people = flow.stale(d["cache"]["page_ttl_s"], d["cache"]["purge_on_write"]); w, sync = d["workers"], d["queue"]["kind"] == "none"
    lag = flow.lags(w["import"], w["send"], 1000 / flow.write_ms(facts), flow.row_cap(d, facts), sync); rows = {}
    for scene in flow.SCENES:
        work = flow.rates(scene, d, facts, hit, factor); used = flow.slots(work) / d["db_slots"]
        p, refused = flow.pages(tuple((k, *v) for k, v in work.items()), d["db_slots"], hit)
        rows[scene] = dict(used=used, p95=p, refused=refused, status=lag[scene][0] + w["wait_between_runs_min"], notice=lag[scene][1] + w["wait_between_runs_min"])
    return rows, hit, people


def judge(d, schema, queries, r, factor=flow.INDEX_FACTOR):
    ev, w, st, c, iso, per = (d[k] for k in ("events", "workers", "stats", "cache", "isolation", "personal"))
    parts = 16 if ev["split_by"] == "tenant_id" else (ev["keep_months"] or case.RETENTION_MONTHS)
    bad, facts = store.examine(schema, queries, ev["split_by"], parts, iso["second_line"] == "rls")
    for b in bad: r.need(False, f"[資料庫] {b}")
    r.checked += len(store.QUERIES)
    if not facts["tables"]: return None
    rows, hit, people = numbers(d, facts, factor)
    if facts.get("policy_hurts"): print("  提醒：Q1 本來不必回主表。列級安全加上 tenant_id 的條件之後，涵蓋索引少了這一欄，八筆都要回去看")
    for s, x in rows.items():
        r.need(x["p95"] <= P95_MS, f"[容量] {s}：查詢頁 p95 {x['p95']:,.0f} ms，超過 {P95_MS}（占用 {x['used']:.0%}）"); r.need(x["refused"] < .001, f"[容量] {s}：{x['refused']:.0%} 的請求被拒絕")
        r.need(x["notice"] <= NOTICE_MIN, f"[落後] {s}：通知最多晚 {x['notice']:.0f} 分")
        fresh = x["status"] + (d["changes"]["delay_s"] + 60) / 60; r.need(fresh <= FRESH_MIN, f"[落後] {s}：大象從變更清單拿到狀態最多晚 {fresh:.0f} 分，說好的是 {FRESH_MIN} 分")
    hot = flow.hot_gb(d, facts); r.need(hot <= flow.MEMORY[d["db_slots"]], f"[容量] 最近 30 天的事件有 {hot:.0f} GB，記憶體只有 {flow.MEMORY[d['db_slots']]} GB")
    if max(x["used"] for x in rows.values()) > TRIPWIRE: r.need(len(re.findall(r"\d", d.get("next_step", ""))) >= 2 and len(d["next_step"]) >= 20, "[容量] 有一種流量會碰到 75% 的觸發條件，next_step 要寫：看哪個數字、到多少、做什麼、提前幾天")
    cap = flow.row_cap(d, facts); r.need(cap >= HIGHEST, f"[熱點] 每日統計那一列把匯入封在每秒 {cap:.0f} 筆，第一個檔期可能要 {HIGHEST}")
    gap = flow.feed_gap(w["import"], d["changes"]["delay_s"]); r.need(gap == 0, f"[變更清單] {w['import']} 個匯入工作者，只等 {d['changes']['delay_s']} 秒，一小時會漏 {gap} 筆，而且沒有錯誤")

    kind = d["queue"]["kind"]
    if kind != "none": r.need(d["queue"]["same_transaction"], "[佇列] 事件和待辦不在同一筆交易：中間當機，通知就消失（Ch 14）")
    if kind == "db_table": r.need("jobs" in facts["tables"] and re.search(r"visible_at", schema) and re.search(r"\btries\b", schema), "[佇列] schema.sql 的 jobs 要有 visible_at（租期）與 tries（試過幾次）")
    if kind == "none": r.need(w["import"] == 1, "[佇列] 同步送通知時，多個匯入工作者會搶同一批檔案，這份設計沒有寫怎麼分")
    if c["page_ttl_s"]:
        r.need(people <= STALE_PEOPLE, f"[快取] 每天約 {people:,.0f} 人點開通知卻看到舊狀態"); r.need(c["purge_before_notify"], "[快取] 要先刪快取再發通知，順序反了會讓人看到舊的")
        r.need({"returned", "cod"} <= set(c["never"]), "[快取] 「已退回」與貨款不能進快取（Ch 8 的一級與二級）")
    r.need(iso["second_line"] != "none", "[隔離] 只靠每條 SQL 記得寫 tenant_id，INC-06 會再來一次")
    if iso["second_line"] == "rls":
        r.need(not iso["app_owns_tables"], "[隔離] 應用程式的帳號擁有這些表，列級安全對擁有者不生效"); r.need(not iso["app_reads_partitions"], "[隔離] 應用程式可以直接讀子分割，會繞過母表的政策")
        if st["mode"] == "per_event" and st["buckets"] > 1: r.need(iso["view_security_invoker"], "[隔離] 統計檢視表沒有 security_invoker，會用建立者的權限看到所有店")

    for days, name in ((per["name_phone_days"], "姓名電話"), (per["photo_days"], "簽收照片")): r.need(days and days <= 365, f"[期限] {name}沒有期限，或超過一年：說不出用途就不能留")
    r.need(ev["keep_months"] and ev["keep_months"] >= SHORTEST_MONTHS, f"[期限] 事件要有期限，而且至少 {SHORTEST_MONTHS} 個月")
    r.need((d["raw"]["where"] == "event_row") == facts["raw_in_row"], "[期限] design.json 說的原始訊息位置，和 schema.sql 的 events 對不上")
    r.need(d["raw"]["wait_for_replay"], "[期限] 原始訊息在新解析器重播完以前就會被刪，Ch 25 沒有教材可用"); r.need(d["raw"]["keep_months"], "[期限] 原始訊息沒有期限")
    r.need(not str(d["cod"]["delete_after"]).strip().isdigit() and d["cod"]["delete_after"], "[期限] 貨款紀錄的期限要等會計師確認，現在不能填天數，也不能空著")
    b, x = d["backup"], d["exit"]; r.need(x["online_days"] >= EXIT_LAST, f"[離開] 線上 {x['online_days']} 天刪不完，最後一份在第 {EXIT_LAST} 天")
    r.need(x["backup_days"] >= EXIT_LAST + b["days"], f"[離開] 答應備份第 {x['backup_days']} 天消失，實際要第 {EXIT_LAST + b['days']} 天"); r.need(b["redo_deletions_after_restore"], "[離開] 從備份還原後，刪掉的資料會全部回來")
    return dict(rows=rows, hit=hit, people=people, facts=facts, hot=hot, cap=cap, bill=flow.bill(d, facts))


def show(name, d, out):
    ev, f = d["events"], out["facts"]; print(f"[{name}] 三種流量，最忙的一小時")
    table([(s, f"{x['used']:.0%}", f"{x['p95']:,.0f} ms", f"{x['refused']:.0%}", f"{x['status']:.0f}", f"{x['notice']:.0f}") for s, x in out["rows"].items()], ["流量", "主庫占用", "查詢頁 p95", "被拒", "狀態最多晚 分", "通知最多晚 分"], right=range(1, 6))
    print(f"  索引：Q1 {'有' if f['covered'] else '沒有'}涵蓋；events 上的索引寫入時算 {f['index_weight']:.2f} 個；Q6 每問一次翻 {f['touch'].get('Q6', '？')} 份")
    if ev["keep_months"]:
        gone = flow.lifecycle.BY_MONTH[-1] * case.EVENTS_PER_PARCEL
        print("  到期：每月丟掉一份分割" if ev["split_by"].endswith("_month") else f"  到期：每晚刪 {gone / 30 / 1e4:,.0f} 萬筆，照每秒 3,000 筆要 {gone / 30 / 3000 / 60:.0f} 分鐘")
    if d["cache"]["page_ttl_s"]: print(f"  快取：命中 {out['hit']:.0%}，每天約 {out['people']:,.0f} 人點通知看到舊狀態")
    print("  每月 " + "、".join(f"{k} {v:,.0f}" for k, v in out["bill"].items() if v >= 1) + f"；合計 {sum(out['bill'].values()):,.0f}")


def check(folder, factor=flow.INDEX_FACTOR, quiet=False):
    r = Report(str(folder))
    try: d, schema, queries = load(folder)
    except FileNotFoundError as e: print(f"  ✗ 找不到 {e.filename}"); return r, None
    except json.JSONDecodeError as e: r.need(False, f"design.json 不是合法的 JSON：第 {e.lineno} 行"); return r, None
    if not shape(d, r): return r, None
    out = judge(d, schema, queries, r, factor)
    if out and not quiet: show(Path(folder).name, d, out)
    return r, out


if __name__ == "__main__":
    a = sys.argv[1:]; factor = flow.INDEX_FACTOR
    if "--index-factor" in a: i = a.index("--index-factor"); factor = float(a[i + 1]); del a[i:i + 2]
    if len(a) != 1: sys.exit("用法：harness.py 設計資料夾 [--index-factor 0.5]")
    sys.exit(check(a[0], factor)[0].finish())

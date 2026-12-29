"""檢查台自己也要被檢查。把參考解答一次改一處：會出事的要變紅，而且紅在對的地方；合理的不同選擇要照樣通過。"""
import contextlib
import copy
import io
import sys

sys.path[:0] = [".", "practice-b"]
from harness import judge, load, shape
from sdlab.doc import Report

D, S, Q = load("practice-b/reference")
KEY = "UNIQUE INDEX events_history ON events(parcel_id, occurred_at, status, parcel_month)"


def bad(d=D, s=S, q=Q):
    r = Report("x")
    with contextlib.redirect_stdout(io.StringIO()):
        if shape(d, r): judge(d, s, q, r)
    return r.bad


def j(path, value):
    d = copy.deepcopy(D); a, _, b = path.partition(".")
    if b: d[a][b] = value
    else: d[a] = value
    return dict(d=d)


def more(first, *rest):
    for path, v in rest: a, _, b = path.partition("."); (first["d"][a] if b else first["d"]).__setitem__(b or a, v)
    return first


def sql(a, b, where=S):
    assert where.count(a) >= 1, f"參考解答裡找不到：{a}"        # 沒改到東西，就不能算測過
    return {"s" if where is S else "q": where.replace(a, b)}


RED = [  # (改了什麼, 改完的設計, 訊息裡一定要有的字)
    ("唯一鍵只有單號和狀態", sql(KEY, "UNIQUE INDEX events_history ON events(parcel_id, status, parcel_month)"), "吃掉"),
    ("唯一鍵拿掉，只留普通索引", sql("CREATE UNIQUE INDEX events_history", "CREATE INDEX events_history"), "換檔名再送一次"),
    ("唯一鍵沒有分割欄位", sql(KEY, "UNIQUE INDEX events_history ON events(parcel_id, occurred_at, status)"), "拒絕建立"),
    ("Q1 忘了帶 parcel_month", sql("WHERE parcel_id = :parcel AND parcel_month = :month ORDER BY occurred_at;", "WHERE parcel_id = :parcel ORDER BY occurred_at;", Q), "Q1 沒有寫出"),
    ("Q6 只看當月建單的", sql("tenant_id = :tenant AND id >", "tenant_id = :tenant AND parcel_month = '2026-12' AND id >", Q), "Q6 答案不對"),
    ("Q5 只看當月建單的", sql("status = 'delivered' AND occurred_at >=", "status = 'delivered' AND parcel_month = '2026-12' AND occurred_at >=", Q), "Q5 答案不對"),
    ("變更清單的索引整個刪掉", sql("CREATE UNIQUE INDEX events_changes ON events(tenant_id, id, parcel_month);", ""), "Q6"),
    ("變更清單的索引沒寫 id", sql("UNIQUE INDEX events_changes ON events(tenant_id, id, parcel_month)", "INDEX events_changes ON events(tenant_id)"), "沒有寫出 id"),
    ("店名索引拿掉，後台掃整張表", sql("CREATE INDEX parcels_recent ON parcels(tenant_id, created_at);", ""), "Q4 會從頭掃"),
    ("Q1 的索引不含地點，回主表撈", sql(" INCLUDE (location, tenant_id)", ""), "加上大象：查詢頁 p95"),
    ("涵蓋索引忘了 tenant_id，列級安全逼它回主表", sql("INCLUDE (location, tenant_id)", "INCLUDE (location)"), "加上大象：查詢頁 p95"),
    ("事件表也存一份電話", sql("raw_file TEXT,", "raw_file TEXT, phone TEXT,"), "也存了姓名或電話"),
    ("原始訊息放回事件那一列", {**sql("raw_file TEXT,", "raw TEXT,"), **j("raw.where", "event_row")}, "記憶體只有"),
    ("匯入只有一個工作者", j("workers.import", 1), "最多晚 1"),
    ("發送只有一個工作者", j("workers.send", 1), "通知最多晚"),
    ("班次維持 15 分鐘", j("workers.wait_between_runs_min", 15), "平日：大象從變更清單"),
    ("待辦另外送，不在同一筆交易", j("queue.same_transaction", False), "中間當機"),
    ("變更清單不等交易結束", j("changes.delay_s", 0), "而且沒有錯誤"),
    ("統計不拆桶，也沒移到最後", more(j("stats.buckets", 1), ("stats.update_last", False)), "[熱點]"),
    ("頁面快取 5 分鐘，不作廢", more(j("cache.page_ttl_s", 300)), "看到舊狀態"),
    ("「已退回」也放進快取", more(j("cache.page_ttl_s", 300), ("cache.purge_on_write", True), ("cache.never", ["cod"])), "已退回"),
    ("只靠程式碼審查", j("isolation.second_line", "none"), "INC-06"),
    ("檢視表沒有 security_invoker", j("isolation.view_security_invoker", False), "security_invoker"),
    ("應用程式就是表的擁有者", j("isolation.app_owns_tables", True), "擁有者不生效"),
    ("事件只留 6 個月", j("events.keep_months", 6), "至少 13 個月"),
    ("原始訊息先刪再說", j("raw.wait_for_replay", False), "Ch 25"),
    ("貨款 180 天後刪", j("cod.delete_after", 180), "會計師"),
    ("答應備份 30 天消失", j("exit.backup_days", 30), "實際要第 63 天"),
    ("還原後不重刪", j("backup.redo_deletions_after_restore", False), "全部回來"),
    ("75% 之後怎麼辦，留空白", j("next_step", ""), "next_step"),
    ("漏寫一格", dict(d={k: v for k, v in D.items() if k != "exit"}), "沒有 exit.online_days"),
    ("空的 schema.sql", dict(s=""), "建不起來"), ("空的 queries.sql", dict(q=""), "queries.sql 沒有 Q1")]

GREEN = [
    ("不拆桶，只把 UPDATE 移到最後", j("stats.buckets", 1)), ("統計改成每晚重算", more(j("stats.mode", "nightly"), ("stats.buckets", 1))),
    ("主庫直接換 32 個位置", more(j("db_slots", 32), ("next_step", ""))), ("用代管佇列，待辦先寫進同一筆交易", j("queue.kind", "managed")),
    ("會計用完整的索引，不用部分索引", sql("events_cod ON events(tenant_id, occurred_at, parcel_id) WHERE status = 'delivered'", "events_cod ON events(tenant_id, status, occurred_at, parcel_id)")),
    ("照租戶切 16 份，到期每晚刪", {**j("events.split_by", "tenant_id"), "s": S.replace("status, parcel_month)", "status, tenant_id)").replace("(tenant_id, id, parcel_month)", "(tenant_id, id)"), "q": Q.replace("parcel_month = :month", "tenant_id = :tenant")}),
    ("原始訊息放另一張資料庫表", j("raw.where", "db_table")), ("事件留 13 個月", j("events.keep_months", 13)), ("姓名電話留 90 天", j("personal.name_phone_days", 90)),
    ("每家店一個 schema，不用列級安全", j("isolation.second_line", "schema")), ("匯入 4、發送 2", more(j("workers.import", 4), ("workers.send", 2)))]

BLIND = [
    ("next_step 寫「75% 時開會討論 30 分鐘，看大家的意見再說」", j("next_step", "主庫占用到 75% 的時候開會討論 30 分鐘，看大家的意見再說。")),
    ("發送開到 20 個工作者（供應商每秒收得下幾則，沒有人問過）", j("workers.send", 20)), ("姓名電話只留 1 天（客服第二天就找不到人）", j("personal.name_phone_days", 1))]


def main():
    assert not bad(), f"參考解答本身就沒過：{bad()}"
    miss = 0
    print("[會出事的，要變紅]")
    for name, kw, want in RED:
        hit = any(want in b for b in bad(**kw)); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    print("[合理的不同選擇，要照樣通過]")
    for name, kw in GREEN:
        b = bad(**kw); miss += bool(b); print(f"  {'誤殺！' if b else '通過'}  {name}" + "".join(f"\n        {x}" for x in b))
    print("[它看不到的]")
    for name, kw in BLIND: print(f"  {'變紅' if bad(**kw) else '看不到'}  {name}")
    print(f"該變紅 {len(RED)} 項、該通過 {len(GREEN)} 項，判錯 {miss} 項"); return bool(miss)


if __name__ == "__main__": sys.exit(main())

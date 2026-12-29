"""一則永遠做不成的訊息（毒訊息）在佇列裡會怎樣；租多久才不會重複做，又不會太晚有人接手。"""
import sys

sys.path.insert(0, ".")
from ch13 import jobs
from sdlab.stats import table

N, SEND, RETRY = 3_000, .012, 30        # 三千則、每則 12 ms、失敗後 30 秒再試
MINUTES = 10


def broken(body): return "{" in body    # 模板變數沒有代換：送幾次都會被供應商退回


def fill(con, bad):
    for i in range(N): jobs.put(con, i // 3, "您的包裹 {tracking_no}" if i in bad else "您的包裹已送達", 0)


def work(con, order, cap, start=0.0, seconds=MINUTES * 60):
    """一個工作者一直做到時間到。回傳總共呼叫供應商幾次。"""
    now, calls = start, 0
    while now < start + seconds:
        j = jobs.take(con, now, lease=60, order=order)
        if j is None:
            nxt = con.execute("SELECT min(visible_at) FROM jobs WHERE state = 'waiting' AND visible_at > ?", (now,)).fetchone()[0]
            if nxt is None: break
            now = nxt; continue
        now += SEND; calls += 1
        if broken(j[2]): jobs.fail(con, j[0], now, RETRY, "模板變數沒有代換", cap)
        else: jobs.done(con, j[0])
    return calls


def one():
    print(f"[第 10 則是毒訊息] 共 {N:,} 則，一個發送工作者跑 {MINUTES} 分鐘"); rows = []
    for name, order, cap in (("全部照順序，一直重試", jobs.STRICT, None), ("不管順序，一直重試", jobs.ANY, None),
                             ("不管順序，試 5 次就放進死信", jobs.ANY, 5), ("同一件包裹內照順序，試 5 次", jobs.PER_PARCEL, 5)):
        con = jobs.open_db(); fill(con, {9}); work(con, order, cap); c = jobs.count(con)
        tries = con.execute("SELECT tries FROM jobs WHERE id = 10").fetchone()[0]
        rows.append((name, f"{c.get('done', 0):,}", f"{c.get('waiting', 0):,}", c.get("dead", 0), tries))
    table(rows, ["做法", "送出", "還在等", "死信", "那一則試了幾次"], right=(1, 2, 3, 4))


def many():
    bad = set(range(300, 900))
    con = jobs.open_db(); fill(con, bad); calls = work(con, jobs.ANY, 5); c = jobs.count(con)
    print(f"[改壞模板，{len(bad)} 則全中毒] 呼叫供應商 {calls:,} 次；送出 {c['done']:,}、死信 {c['dead']}")
    con.execute("UPDATE jobs SET body = '您的包裹已送達' WHERE state = 'dead'"); back = jobs.redrive(con, 3600)
    work(con, jobs.ANY, 5, start=3600); c = jobs.count(con)
    print(f"  修好模板、放回 {back} 則：送出 {c['done']:,}、死信 {c.get('dead', 0)}；原因欄位寫的是「{con.execute('SELECT error FROM jobs WHERE id = 301').fetchone()[0]}」")


def lease():
    """甲拿走一則，供應商這次花 40 秒才回應；乙每秒來問一次。另一種情況：甲拿走就當機。"""
    rows = []
    for t in (30, 60, 600):
        con = jobs.open_db(); jobs.put(con, 1, "您的包裹已送達", 0); a = jobs.take(con, 0, t); sent = 1
        for now in range(1, 41):
            if jobs.take(con, now, t): sent += 1
        jobs.done(con, a[0])
        con = jobs.open_db(); jobs.put(con, 1, "您的包裹已送達", 0); jobs.take(con, 0, t)
        rows.append((f"{t} 秒", sent, f"{next(n for n in range(1, 2000) if jobs.take(con, n, t))} 秒後"))
    print("[一則租多久] 供應商這次花了 40 秒才回應"); table(rows, ["租期", "收件人收到幾則", "工作者當機，多久有人接手"], right=(0, 1, 2))


if __name__ == "__main__": one(); many(); lease()

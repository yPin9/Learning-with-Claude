"""數頁：一個查詢要碰幾個資料頁。SQLite 的 dbstat 說得出每一頁放了幾列，所以算得出第 N 列在哪一頁。"""
import bisect
from itertools import accumulate


def leaves(con, name):
    """某張表或索引的葉頁，照順序回傳每一頁最後一列的序位。
    索引樹的上層節點也各帶一列，剛好每兩個葉頁之間一列，算進前一頁。"""
    is_index = con.execute("SELECT type FROM sqlite_schema WHERE name=?", (name,)).fetchone()[0] == "index"
    cells = [r[0] for r in con.execute("SELECT ncell FROM dbstat WHERE name=? AND pagetype='leaf' ORDER BY path", (name,))]
    if not cells: raise ValueError(f"{name} 沒有葉頁")
    return list(accumulate(c + is_index for c in cells))


def locate(con, table, name, order):
    """{rowid: 第幾頁}。order 是這棵樹的排序欄位；表本身就是 rowid。"""
    ends = leaves(con, name)
    return {r[0]: bisect.bisect_left(ends, i) for i, r in enumerate(con.execute(f"SELECT rowid FROM {table} ORDER BY {order}"), 1)}


def size(con, name):
    """(頁數, 位元組)，含上層節點與溢出頁。"""
    n, b = con.execute("SELECT COUNT(*), SUM(pgsize) FROM dbstat WHERE name=?", (name,)).fetchone()
    if not n: raise ValueError(f"找不到 {name}")
    return n, b


def steps(con, sql, args=()):
    """和 sdlab.db.steps 一樣數虛擬機指令，但一步一步數；db.steps 以 100 為單位，小查詢會變成 0。"""
    n = 0
    def tick():
        nonlocal n; n += 1; return 0
    con.set_progress_handler(tick, 1)
    try: con.execute(sql, args).fetchall()
    finally: con.set_progress_handler(None, 0)
    return n

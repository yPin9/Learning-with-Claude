"""最後幾張票，四種扣庫存的寫法。每個買家是一串 SQL，步驟之間隨機穿插，真的在 SQLite 上執行。
穿插順序由種子決定，所以可以重現；張數是這個排程下的結果，不是機率。"""
import random
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab.case import SEED
from sdlab.stats import table

STOCK, BUYERS, TOGETHER = 100, 2_000, 20      # 票、買家、同時在搶的人數


def read_then_write(con, who):
    left = con.execute("SELECT left FROM stock").fetchone()[0]; yield
    if left > 0: con.execute("UPDATE stock SET left = ?", (left - 1,)); con.execute("INSERT INTO orders VALUES (?)", (who,))


def read_then_minus(con, who):
    left = con.execute("SELECT left FROM stock").fetchone()[0]; yield
    if left > 0: con.execute("UPDATE stock SET left = left - 1"); con.execute("INSERT INTO orders VALUES (?)", (who,))


def conditional(con, who):
    yield
    if con.execute("UPDATE stock SET left = left - 1 WHERE left > 0").rowcount: con.execute("INSERT INTO orders VALUES (?)", (who,))


def run(buy, check=False, seed=SEED):
    """回傳 (訂單數, 帳上剩餘, 被約束擋下的次數)。check：資料庫加上 CHECK (left >= 0)。"""
    con = sqlite3.connect(":memory:"); con.execute(f"CREATE TABLE stock(left INT {'CHECK (left >= 0)' if check else ''})")
    con.execute("CREATE TABLE orders(who INT)"); con.execute("INSERT INTO stock VALUES (?)", (STOCK,))
    rng, waiting, active, blocked = random.Random(seed), list(range(BUYERS)), [], 0
    while waiting or active:
        while waiting and len(active) < TOGETHER: active.append(buy(con, waiting.pop(0)))
        i = rng.randrange(len(active))
        try: next(active[i])
        except StopIteration: active.pop(i)
        except sqlite3.IntegrityError: active.pop(i); blocked += 1
    return con.execute("SELECT count(*) FROM orders").fetchone()[0], con.execute("SELECT left FROM stock").fetchone()[0], blocked


if __name__ == "__main__":
    ways = [("讀出來，減一，寫回去", read_then_write, False), ("讀出來判斷，再叫資料庫減一", read_then_minus, False),
            ("同上，加 CHECK (left >= 0)", read_then_minus, True), ("UPDATE … WHERE left > 0", conditional, False)]
    print(f"{STOCK} 張票、{BUYERS:,} 人、同時 {TOGETHER} 人在搶"); rows = []
    for name, buy, check in ways:
        sold, left, blocked = run(buy, check); rows.append((name, sold, max(0, sold - STOCK), left, blocked))
    table(rows, ["寫法", "訂單", "賣超", "帳上剩", "被約束擋下"], right=(1, 2, 3, 4))
    spread = [run(read_then_minus, seed=s)[0] - STOCK for s in range(1, 21)]; print(f"第二種寫法換 20 個種子：賣超 {min(spread)}～{max(spread)} 張")
    assert all(run(conditional, seed=s)[:2] == (STOCK, 0) for s in range(1, 21)) and rows[2][2] == 0

"""把讀與寫的每一種交錯全部走一遍，數哪些結局會把舊值留在快取裡。
資料庫原本是 1，寫入者改成 2（第二個寫入者改成 3）。結局＝全部人都做完之後，快取裡的值和資料庫不同。"""
import sys

sys.path.insert(0, ".")
from sdlab.stats import table


class World:
    def __init__(self, warm):
        self.db = self.replica = 1; self.cache = 1 if warm else None; self.token = 0
        self.ver, self.byver = 1, ({1: 1} if warm else {})      # 版本鍵：快取的鍵裡帶版本號


# 每個角色是一串步驟；me 是它自己的小抄。步驟回傳 True 代表後面不用做了
def get(w, me): me["tok"] = w.token; return w.cache is not None
def read_db(w, me): me["v"] = w.db
def read_replica(w, me): me["v"] = w.replica
def put(w, me): w.cache = me["v"]
def put_if_token(w, me):
    if me["tok"] == w.token: w.cache = me["v"]
def delete(w, me): w.cache = None; w.token += 1
def replicate(w, me): w.replica = w.db
def write(v):
    def f(w, me): w.db = v
    f.__name__ = f"write({v})"; return f
def put_value(v):
    def f(w, me): w.cache = v
    f.__name__ = f"put({v})"; return f

def read_ver(w, me): me["ver"] = w.ver
def get_ver(w, me): return me["ver"] in w.byver
def put_ver(w, me): w.byver[me["ver"]] = me["v"]
def write_ver(w, me): w.db, w.ver = 2, w.ver + 1                # 值和版本在同一筆交易裡一起改


READ, LEASE, REPLICA = [get, read_db, put], [get, read_db, put_if_token], [get, read_replica, put]
PLANS = {
    "只靠 TTL，寫入時不管快取": {"讀": READ, "寫": [write(2)]},
    "先刪快取，再寫資料庫": {"讀": READ, "寫": [delete, write(2)]},
    "先寫資料庫，再刪快取": {"讀": READ, "寫": [write(2), delete]},
    "　同上，寫完就當機沒刪到": {"讀": READ, "寫": [write(2)]},
    "　同上，讀的是落後的副本": {"讀": REPLICA, "寫": [write(2), delete], "副本": [replicate]},
    "先寫資料庫，再把新值寫進快取": {"寫甲": [write(2), put_value(2)], "寫乙": [write(3), put_value(3)]},
    "先寫再刪＋憑證（lease）": {"讀": LEASE, "寫": [write(2), delete]},
    "　同上，兩讀兩寫": {"讀甲": LEASE, "讀乙": LEASE, "寫甲": [write(2), delete], "寫乙": [write(3), delete]},
    "鍵裡帶版本，版本先問資料庫": {"讀": [read_ver, get_ver, read_db, put_ver], "寫": [write_ver]},
}


def orders(lengths):
    """所有保持各自順序的交錯，例如 {讀:3, 寫:2} 有 10 種。"""
    if not any(lengths.values()): yield (); return
    for k, n in lengths.items():
        if n: yield from ((k, *rest) for rest in orders({**lengths, k: n - 1}))


def play(plan, order, warm):
    w, me, pos, done, log = World(warm), {k: {} for k in plan}, dict.fromkeys(plan, 0), set(), []
    for who in order:
        step = plan[who][pos[who]]; pos[who] += 1
        if who in done: continue
        if step is replicate and w.replica == w.db: log.append("副本 沒事"); continue
        if step(w, me[who]): done.add(who)
        log.append(f"{who} {step.__name__}")
    if "副本" in plan and w.replica != w.db: w.replica = w.db     # 副本最後總會跟上
    if w.ver > 1: return w.ver in w.byver and w.byver[w.ver] != w.db, log
    return w.cache is not None and w.cache != w.db, log


def check(plan):
    if not plan or not all(plan.values()): raise ValueError("沒有步驟可以排，不能當成通過")
    out = {}
    for warm in (False, True):
        runs = [play(plan, o, warm) for o in orders({k: len(v) for k, v in plan.items()})]
        out[warm] = (len(runs), [log for bad, log in runs if bad])
    return out


def main():
    rows, shown = [], check(PLANS["先寫資料庫，再刪快取"])
    for name, plan in PLANS.items():
        r = check(plan); rows.append((name, *(f"{len(b)}／{n}" for n, b in (r[False], r[True]))))
    print("留下舊值的交錯／全部交錯"); table(rows, ["做法", "快取原本是空的", "快取原本有舊值"], right=(1, 2))
    print("[先寫資料庫，再刪快取] 會出事的順序："); [print("  " + " → ".join(log)) for log in shown[False][1]]
    n, bad = check(PLANS["先寫再刪＋憑證（lease）"])[False]; assert not bad and n
    sabotage = dict(PLANS["先寫再刪＋憑證（lease）"], 讀=READ); print(f"[弄壞它] 把憑證檢查拿掉：{len(check(sabotage)[False][1])} 種交錯變紅")


if __name__ == "__main__": main()

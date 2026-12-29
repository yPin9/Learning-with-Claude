"""建單流程：寫包裹 → 扣額度 → 請物流商收件。四種做法跑同樣的 5,000 張單，數最後剩下什麼。
物流商的回應（假設）：94% 收單、2% 拒收、3% 逾時（其中一半其實收到了）、1% 回一種我們沒見過的代碼「要補資料」。
物流商認得我們的單號：同一號送兩次只算一張。程序在每一步之後有 0.5% 機率當機。"""
import random
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.faults import Crash, Faults
from sdlab.stats import table

N, CRASH = 5_000, .005


class Carrier:
    """別人家的系統：它記得自己收過哪些單，我們看不到裡面。"""
    def __init__(self, seed):
        self.rng, self.orders, self.fate = random.Random(seed), set(), {}

    def book(self, p):
        if p in self.orders and self.fate[p] != "逾時": return "收單"
        kind = self.fate.setdefault(p, self.rng.choices(["收單", "拒收", "逾時", "要補資料"], [94, 2, 3, 1])[0])
        if kind == "收單" or (kind == "逾時" and self.rng.random() < .5): self.orders.add(p)
        return kind

    def ask(self, p):
        """查單。每次有三成機率一樣沒有回音。"""
        return None if self.rng.random() < .3 else p in self.orders


def new_db():
    con = sqlite3.connect(":memory:", isolation_level=None)
    con.executescript("""CREATE TABLE parcels(id INTEGER PRIMARY KEY, state TEXT NOT NULL);
        CREATE TABLE quota(parcel INTEGER PRIMARY KEY);
        CREATE TABLE inbox(id INTEGER PRIMARY KEY, event TEXT, parcel INTEGER, done INTEGER DEFAULT 0); CREATE INDEX todo ON inbox(id) WHERE done = 0;
        CREATE TABLE flows(parcel INTEGER PRIMARY KEY, step TEXT NOT NULL, tries INTEGER DEFAULT 0, why TEXT); CREATE INDEX live ON flows(parcel) WHERE step NOT IN ('完成', '已取消', '等人處理');""")
    return con


def naive(con, car, f, p):
    """一個接一個呼叫，哪一步失敗就回錯誤給店家，什麼都不收拾。"""
    con.execute("INSERT INTO parcels VALUES(?, '處理中')", (p,)); f.at("步驟"); con.execute("INSERT INTO quota VALUES(?)", (p,)); f.at("步驟")
    if car.book(p) == "收單": f.at("步驟"); con.execute("UPDATE parcels SET state = '成立' WHERE id = ?", (p,)); return
    con.execute("UPDATE parcels SET state = '失敗' WHERE id = ?", (p,))


def react(con, car, f):
    """各自反應：每個服務只認得自己要聽的事件，做完再發下一個。沒有人聽的事件，就到此為止。"""
    emit = lambda e, p: con.execute("INSERT INTO inbox(event, parcel) VALUES(?, ?)", (e, p))
    def charge(p): con.execute("INSERT OR IGNORE INTO quota VALUES(?)", (p,)); emit("已扣額度", p)
    def book(p):
        r = car.book(p); f.at("步驟")
        emit({"收單": "物流商已收單", "拒收": "物流商拒收", "要補資料": "物流商要補資料"}.get(r) or ("物流商已收單" if car.ask(p) else "物流商沒有回音"), p)
    def refund(p): con.execute("DELETE FROM quota WHERE parcel = ?", (p,)); con.execute("UPDATE parcels SET state = '已取消' WHERE id = ?", (p,))
    hear = {"已建單": charge, "已扣額度": book, "物流商拒收": refund, "物流商已收單": lambda p: con.execute("UPDATE parcels SET state = '成立' WHERE id = ?", (p,))}
    for p in range(1, N + 1): con.execute("BEGIN"); con.execute("INSERT INTO parcels VALUES(?, '處理中')", (p,)); emit("已建單", p); con.execute("COMMIT")
    while row := con.execute("SELECT id, event, parcel FROM inbox WHERE done = 0 ORDER BY id LIMIT 1").fetchone():
        i, e, p = row; con.execute("BEGIN")
        try: hear.get(e, lambda p: None)(p); con.execute("UPDATE inbox SET done = 1 WHERE id = ?", (i,)); con.execute("COMMIT")
        except Crash: con.execute("ROLLBACK")         # 重新啟動，同一個事件再來一次


def direct(con, car, f, merged):
    """協調者：每一步做完就把走到哪裡記下來。當機後照紀錄接著走；認不得的一律交給人。merged＝前兩步在同一筆交易。"""
    def to(p, step, why=None): con.execute("UPDATE flows SET step = ?, why = coalesce(?, why) WHERE parcel = ?", (step, why, p))
    def advance(p, step):
        if step == "扣額度": con.execute("INSERT OR IGNORE INTO quota VALUES(?)", (p,)); f.at("步驟"); to(p, "找物流商")
        elif step == "找物流商":
            r = car.book(p); f.at("步驟")
            if r == "收單": to(p, "確認")
            elif r == "拒收": to(p, "退額度", "物流商拒收")
            elif r == "逾時": to(p, "查單", "物流商沒有回音")
            else: to(p, "等人處理", f"沒見過的回應：{r}")
        elif step == "查單":
            got = car.ask(p); con.execute("UPDATE flows SET tries = tries + 1 WHERE parcel = ?", (p,)); f.at("步驟")
            if got is not None: to(p, "確認" if got else "再送一次")
            elif con.execute("SELECT tries FROM flows WHERE parcel = ?", (p,)).fetchone()[0] >= 3: to(p, "等人處理", "問了三次都沒有回音")
        elif step == "再送一次": car.fate[p] = "收單"; car.book(p); f.at("步驟"); to(p, "確認")      # 對方確定沒收到，用同一個單號再送
        elif step == "退額度": con.execute("DELETE FROM quota WHERE parcel = ?", (p,)); f.at("步驟"); con.execute("UPDATE parcels SET state = '已取消' WHERE id = ?", (p,)); to(p, "已取消")
        elif step == "確認": con.execute("UPDATE parcels SET state = '成立' WHERE id = ?", (p,)); to(p, "完成")
    for p in range(1, N + 1):
        con.execute("BEGIN"); con.execute("INSERT INTO parcels VALUES(?, '處理中')", (p,)); con.execute("INSERT INTO flows(parcel, step) VALUES(?, ?)", (p, "找物流商" if merged else "扣額度"))
        if merged: con.execute("INSERT INTO quota VALUES(?)", (p,))
        con.execute("COMMIT")
    while row := con.execute("SELECT parcel, step FROM flows WHERE step NOT IN ('完成', '已取消', '等人處理') ORDER BY parcel LIMIT 1").fetchone():
        try: advance(*row)
        except Crash: pass


def run(way, seed=1):
    con, car, f = new_db(), Carrier(seed), Faults(seed, 步驟=CRASH)
    if way == "naive":
        for p in range(1, N + 1):
            try: naive(con, car, f, p)
            except Crash: pass
    elif way == "react": react(con, car, f)
    else: direct(con, car, f, merged=way == "merged")
    state = dict(con.execute("SELECT id, state FROM parcels")); paid = {p for p, in con.execute("SELECT parcel FROM quota")}; human = {p for p, in con.execute("SELECT parcel FROM flows WHERE step = '等人處理'")}
    ok = {p for p, s in state.items() if s == "成立"}
    return con, dict(成立=len(ok), 取消=sum(s == "已取消" for s in state.values()), 白扣=sum(state[p] == "失敗" for p in paid),
                     沒人知道=sum(s == "處理中" for p, s in state.items() if p not in human), 物流商會來收=len(car.orders - ok - human), 清單=len(human))


WAYS = [("依序呼叫，失敗就回錯誤", "naive"), ("各自反應（事件）", "react"), ("協調者", "direct"), ("協調者，前兩步同一筆交易", "merged")]
KEYS = ["成立", "取消", "白扣", "沒人知道", "物流商會來收", "清單"]

if __name__ == "__main__":
    print(f"[{N:,} 張單，三步]"); rows, last = [], {}
    for name, w in WAYS: last[w], r = run(w); rows.append((name, *(f"{r[k]:,}" for k in KEYS)))
    table(rows, ["做法", "成立", "取消並退額度", "失敗但扣了額度", "停住沒人知道", "我們說沒成立、物流商會來收", "等人處理"], right=range(1, 7))
    print("換五個種子的範圍"); out = []
    for name, w in WAYS: rs = [run(w, s)[1] for s in range(2, 7)]; out.append((name, *(f"{min(r[k] for r in rs)}～{max(r[k] for r in rs)}" for k in KEYS[2:])))
    table(out, ["做法", "失敗但扣了額度", "停住沒人知道", "物流商會來收", "等人處理"], right=range(1, 5))
    print("[協調者的卡住清單] SELECT why, count(*) FROM flows WHERE step = '等人處理' GROUP BY why")
    table([(w, n) for w, n in last["direct"].execute("SELECT why, count(*) FROM flows WHERE step = '等人處理' GROUP BY why ORDER BY 2 DESC")], ["卡在哪裡", "幾件"], right=(1,))

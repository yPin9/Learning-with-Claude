"""真的 PostgreSQL：東邊賣票，西邊跟著抄。兩邊之間斷線，切換到西邊，再把線接回來對帳。
同一個主機裡的兩個容器，只重現「斷線」與「兩邊各寫各的」，沒有重現跨區域的延遲。"""
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ch02.text import pad
from ch31.pgbox import Lab, Session, SqlError, docker

SEATS = 1500
JUDGE = 3                                                          # 切換系統判斷 3 秒後動手（實驗縮短過）
STALE = 3                                                          # 切換後，還有 3 秒的客人連到舊的那邊


class Seller(threading.Thread):
    """一個賣票窗口：隨機挑座位，搶到就記下來。acked 只記客人真的看到「成功」的。"""

    def __init__(self, box, seed, tag):
        super().__init__(daemon=True)
        self.s, self.rng, self.tag, self.stop, self.acked = Session(box), random.Random(seed), tag, False, []

    def run(self):
        n = 0
        while not self.stop:
            n += 1
            seat, who, t = self.rng.randint(1, SEATS), f"{self.tag}-{n}", time.monotonic()
            try:
                if self.s.sql(f"insert into orders(seat, buyer) values ({seat}, '{who}') on conflict do nothing returning id"):
                    self.acked.append((time.monotonic(), seat, who))
            except SqlError:                                       # 舊的那邊停止寫入：客人看到失敗
                pass
            time.sleep(max(0, 0.04 - (time.monotonic() - t)))


def scene(lab, i, fence, sync):
    a = lab.primary("wal_keep_size=512MB", "autovacuum=off", *(["synchronous_standby_names=*"] if sync else []), name=f"east{i}", cpus="1")
    b = lab.replica(a, "wal_receiver_timeout=2s", name=f"west{i}", cpus="1")
    adm, west = Session(a), Session(b)
    adm.sql("create table orders(id bigint generated always as identity primary key, seat int unique, buyer text)")
    if sync:                                                       # 等西邊真的成為同步的那一份
        while adm.sql("select count(*) from pg_stat_replication where sync_state = 'sync'") != "1":
            time.sleep(0.1)
    old = [Seller(a, 10 * i + k, f"東{k}") for k in range(3)]
    for x in old:
        x.start()
    time.sleep(3)
    docker("network", "disconnect", lab.net, b)
    cut = time.monotonic()
    if fence:                                                      # 舊的那邊聯絡不到對方，先自己停止寫入
        time.sleep(JUDGE - 1)
        adm.sql("alter system set default_transaction_read_only = on")
        adm.sql("select pg_reload_conf()")
        time.sleep(1)
    else:
        time.sleep(JUDGE)
    west.sql("select pg_promote()")
    new = [Seller(b, 10 * i + 5 + k, f"西{k}") for k in range(3)]
    for x in new:
        x.start()
    time.sleep(STALE)
    for x in old + new:
        x.stop = True
    time.sleep(0.5)
    docker("network", "connect", lab.net, b)
    kept = set(west.sql("select buyer from orders").split("\n"))
    sold_west = {int(x) for x in west.sql("select seat from orders").split("\n")}
    east = [(seat, who) for x in old for t, seat, who in list(x.acked)]
    waiting = sum(cut < t <= cut + JUDGE for x in old for t, _, _ in x.acked)
    lost = [(seat, who) for seat, who in east if who not in kept]
    twice = sum(seat in sold_west for seat, _ in lost)
    return waiting, len(lost), twice, sum(len(x.acked) for x in new)


if __name__ == "__main__":
    print(f"[斷線之後切換到西邊] 兩邊各三個窗口在賣 {SEATS:,} 個座位；判斷 {JUDGE} 秒後切換，再過 {STALE} 秒才沒有人連舊的")
    print("  " + pad("做法", 38) + pad("判斷的 3 秒裡賣出", 20) + pad("西邊不知道的訂單", 20) + "其中座位又被西邊賣掉")
    ways = {"raw": ("直接切換", False, False), "fence": ("東邊先自己停止寫入，再切換", True, False), "sync": ("同步複寫：西邊收到才算成功", False, True)}
    with Lab("ch35") as lab, ThreadPoolExecutor(3) as pool:                # 三種做法各用一對資料庫，同時跑
        jobs = {k: pool.submit(scene, lab, i, fence, sync) for i, (k, (_, fence, sync)) in enumerate(ways.items())}
        out = {k: j.result() for k, j in jobs.items()}
    for k, (waiting, lost, twice, _) in out.items():
        print("  " + pad(ways[k][0], 38) + pad(f"{waiting} 筆", 20) + pad(f"{lost} 筆", 20) + f"{twice} 筆")
    if not (out["raw"][1] > out["fence"][1] > 0 == out["sync"][1] and out["raw"][2] > 0 and out["sync"][3] > 0 == out["sync"][0]):
        sys.exit(f"和預期不同：{out}")

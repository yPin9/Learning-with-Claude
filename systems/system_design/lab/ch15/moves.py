"""加一份要搬多少？又救得了誰？用每家店的件數加權，不是數鍵的個數。"""
import sys

sys.path.insert(0, ".")
from ch15.keys import ELEPHANT, tenants
from sdlab import case, sharding
from sdlab.stats import stable_hash, table

SLOTS, MB_S = 240, 200                                   # 240 個邏輯分片；每秒搬 200 MB 沿用 Ch 7 的假設


def modulo(k, n): return sharding.by_hash(k, n)


def slotted(k, n, grow_from=8):
    """先雜湊到固定的 240 格，再查表看格子在哪一台。加一台時，只從每台各抽幾格過去。"""
    home = [s % grow_from for s in range(SLOTS)]
    for new in range(grow_from, n):
        want = SLOTS // (new + 1); held = {h: [s for s in range(SLOTS) if home[s] == h] for h in range(new)}
        for _ in range(want):
            donor = max(held, key=lambda h: len(held[h])); home[held[donor].pop()] = new
    return home[stable_hash(k) % SLOTS]


def moved_share(rule, w, a, b): return sum(v for k, v in w.items() if rule(k, a) != rule(k, b)) / sum(w.values())


def main():
    v = tenants(); w = dict(v, elephant=ELEPHANT); gb = case.db_gb()
    rules = (("雜湊取餘數", modulo), ("最高隨機權重（HRW）", sharding.rendezvous), (f"{SLOTS} 格對照表", slotted))
    print(f"[8 份加到 9 份] 現有租戶，資料庫 {gb:,.0f} GB，每秒搬 {MB_S} MB；理想是 {1 / 9:.0%}")
    rows = []
    for name, rule in rules:
        keys = sharding.moved({k: rule(k, 8) for k in v}, {k: rule(k, 9) for k in v}); vol = moved_share(rule, v, 8, 9)
        rows.append((name, f"{keys:.0%}", f"{vol:.0%}", f"{gb * vol:,.0f}", f"{gb * vol * 1000 / MB_S / 60:.0f}"))
    table(rows, ["怎麼分", "搬幾成的租戶", "搬幾成的資料", "GB", "分鐘"], right=range(1, 5))
    print("[加機器救得了大象嗎] 照租戶分，最忙那一份占全部的幾成")
    out = []
    for n in (4, 8, 16, 32):
        load = sharding.loads({k: sharding.rendezvous(k, n) for k in w}, w, n); own = sharding.loads({k: sharding.rendezvous(k, n) for k in v}, v, n)
        out.append((n, f"{1 / n:.0%}", f"{max(own) / sum(own):.0%}", f"{max(load) / sum(load):.0%}"))
    table(out, ["幾份", "平均", "現有租戶", "加大象"], right=range(4))


if __name__ == "__main__": main()

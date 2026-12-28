"""為什麼是「利息 ÷ 本金」：把七張有客服單的 UX 債排成所有可能的順序，看修完之前總共又收到幾張單。"""
from itertools import permutations
from interest import days, tickets

ITEMS = [b for b in ("BL-02", "BL-03", "BL-04", "BL-05", "BL-06", "BL-07", "BL-13")]
PER_MONTH = 10  # 一季 30 人日，等於每月做 10 人日


def waiting(order):  # 每張債在修好之前，都繼續付利息
    t = total = 0
    for b in order:
        t += days(b)
        total += tickets(b) / 3 * t / PER_MONTH
    return total


by = lambda f: sorted(ITEMS, key=f)
every = {p: waiting(p) for p in permutations(ITEMS)}
show = lambda name, o: print(f"  {name}  {waiting(o):>5.1f} 張  {' '.join(b[3:] for b in o)}")
print(f"[修完之前又收到的客服單] 七張債，{sum(map(days, ITEMS))} 人日，{len(every)} 種順序")
show("利息÷本金，高的先做", by(lambda b: -tickets(b) / days(b)))
show("利息高的先做        ", by(lambda b: -tickets(b)))
show("小的先做            ", by(days))
show("大的先做            ", by(lambda b: -days(b)))
show("全部順序裡最好的    ", min(every, key=every.get))
show("全部順序裡最差的    ", max(every, key=every.get))

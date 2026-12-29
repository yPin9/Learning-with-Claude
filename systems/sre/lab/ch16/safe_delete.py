"""下架機器的指令：沒有防護的版本，和有預演、上限、最低台數、分批的版本。機器是假的，只存在記憶體裡。

少打一個字就出事的真實原因：很多工具的「名稱」其實是「前綴」。
"""

MIN = {"order": 16, "seat": 6, "gate": 2}                 # 每個服務至少要留幾台（本章假設）
MAX_AT_ONCE = 3                                           # 一次最多下架幾台


class Refused(Exception):
    pass


def fleet():
    return {f"{s}-{i}" for s, n in (("order", 24), ("seat", 10), ("gate", 4)) for i in range(1, n + 1)}


def svc(name):
    return name.rsplit("-", 1)[0]


def count(machines, s):
    return sum(svc(m) == s for m in machines)


def naive(machines, pattern):
    """照打的字做，做完才告訴你做了什麼。"""
    gone = {m for m in machines if m.startswith(pattern)}
    machines -= gone
    return gone


def plan(machines, names):
    """先算會動到誰，並檢查；不合規則就丟 Refused。不動任何機器。"""
    if not names:
        raise Refused("沒有指定機器。空白不代表「全部」")
    unknown = sorted(set(names) - machines)
    if unknown:
        raise Refused(f"找不到 {unknown}；名稱要完整，不接受前綴")
    if len(set(names)) > MAX_AT_ONCE:
        raise Refused(f"要下架 {len(set(names))} 台，一次上限 {MAX_AT_ONCE} 台")
    for s in {svc(n) for n in names}:
        left = count(machines, s) - sum(svc(n) == s for n in set(names))
        if left < MIN[s]:
            raise Refused(f"{s} 會剩 {left} 台，低於最低 {MIN[s]} 台")
    return sorted(set(names))


def safe(machines, names, confirm=None, healthy=lambda left: True):
    """沒有 confirm 只預演。confirm 要等於台數。一次一台，不健康就停；下架的先保留，可以放回去。"""
    todo = plan(machines, names)
    if confirm is None:
        return "預演", todo, []
    if confirm != len(todo):
        raise Refused(f"確認碼是 {confirm}，但會動到 {len(todo)} 台")
    parked = []
    for m in todo:
        if not healthy(machines):
            return "中途停下", todo, parked
        machines.discard(m)
        parked.append(m)
    return "完成", todo, parked


def attempt(label, machines, *a, **kw):
    try:
        state, todo, parked = safe(machines, *a, **kw)
        print(f"  {label}\n    {state}：{'、'.join(parked if state != '預演' else todo)}；order 還有 {count(machines, 'order')} 台")
    except Refused as e:
        print(f"  {label}\n    拒絕：{e}；order 還有 {count(machines, 'order')} 台")


def main():
    print("[沒有防護] 想下架 order-1 這一台")
    m = fleet()
    gone = naive(m, "order-1")
    print(f"  實際下架 {len(gone)} 台：{'、'.join(sorted(gone, key=lambda x: int(x.split('-')[1])))}")
    print(f"  order 剩 {count(m, 'order')} 台，開賣至少要 {MIN['order']} 台")
    print("[有防護]")
    m = fleet()
    attempt("名單是 order-1", m, ["order-1"])
    attempt("確認 1 台", m, ["order-1"], confirm=1)
    attempt("名單是空的", m, [])
    attempt("一次給 11 台", m, sorted(gone - {"order-1"}) + ["order-2"])
    m2 = {x for x in fleet() if svc(x) != "order" or int(x.split("-")[1]) <= 17}
    attempt("只剩 17 台時再拿 2 台", m2, ["order-2", "order-3"], confirm=2)
    print("[防護擋不到的] 想下架壞掉的 order-12，打成 order-2")
    attempt("確認 1 台", m, ["order-2"], confirm=1)
    print("    格式正確、數量正確、對象錯了。靠的是一次只動一台，而且下架的機器還留著，可以放回去")


if __name__ == "__main__":
    main()

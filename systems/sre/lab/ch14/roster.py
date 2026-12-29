"""排班並檢查規則。排不出來就明講卡在哪一條，不交出一張偷偷違規的表。

規則：每週一位一線；要不要二線看 second；同一個人不連兩週；任何連續四週最多值 cap 週（一線二線都算）；
休假那幾週不排；開賣週如果一線是新手（new），當天的陪同必須是老手。
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import permutations

START, WEEKS, ONSALE = date(2027, 3, 15), 12, {1, 3, 4, 6, 8, 9, 11}      # 哪幾週有大型開賣：本章假設


@dataclass
class Team:
    people: list
    second: str = "none"                       # none 沒有二線／onsale 只有開賣日／week 整週
    cap: int = 1                               # 任何連續四週最多幾週
    off: dict = field(default_factory=dict)    # 名字 -> 休假的週次
    new: set = field(default_factory=set)      # 還沒有在開賣日當過一線的人


def solve(t, weeks=WEEKS):
    """回傳 [(一線, 二線或開賣日陪同)]；沒有解回 None。"""
    plan, load = [], {p: 0 for p in t.people}

    def busy(p, w):
        """第 w 週排 p 會不會太多。開賣日陪同只有半天，不算進 cap。"""
        mine = [i for i, (a, b) in enumerate(plan) if p == a or (t.second == "week" and p == b)]
        return w - 1 in mine or sum(i > w - 4 for i in mine) >= t.cap

    def options(w):
        free = [p for p in t.people if w not in t.off.get(p, ())]
        need = t.second == "week" or (t.second == "onsale" and w in ONSALE)
        for a, b in permutations(free, 2) if need else ((p, None) for p in free):
            if busy(a, w) or (t.second == "week" and busy(b, w)):
                continue
            if b and w in ONSALE and a in t.new and b in t.new:
                continue
            yield a, b

    def go(w):
        if w == weeks:
            return True
        for a, b in sorted(options(w), key=lambda ab: (load[ab[0]] * 2 + load.get(ab[1], 0), t.people.index(ab[0]))):
            plan.append((a, b))
            load[a] += 1
            if b:
                load[b] += 1
            if go(w + 1):
                return True
            plan.pop()
            load[a] -= 1
            if b:
                load[b] -= 1
        return False
    return plan if go(0) else None


def why(t):
    """沒有解時，一次放寬一條，看哪一條放寬就排得出來。"""
    seats = 2 if t.second == "week" else 1
    if (need := -(-seats * 4 // t.cap)) > len(t.people):
        return f"四週有 {seats * 4} 個人週，每人最多 {t.cap} 週，至少要 {need} 人，現在 {len(t.people)} 人"
    tries = (("沒有人休假", dict(off={})), (f"四週最多 {t.cap + 1} 週", dict(cap=t.cap + 1)), ("不要二線", dict(second="none")))
    ok = [name for name, kw in tries if solve(Team(**(vars(t) | kw)))]
    return "人數剛好，沒有餘裕；放寬其中一條就排得出來：" + "、".join(ok) if ok else "放寬任何單一條都不夠"


FOUR = ["冠宇", "詠晴", "立安", "佩珊"]                    # 照現在的輪值順序，3/15 輪到冠宇
EIGHT = FOUR + ["後端甲", "後端乙", "閘口甲", "前端甲"]
CASES = {
    "現況：4 人、只有一線": Team(FOUR),
    "4 人、整週都有二線": Team(FOUR, "week"),
    "4 人、開賣日有人陪": Team(FOUR, "onsale", new={"冠宇"}),
    "同上，立安請四週長假": Team(FOUR, "onsale", new={"冠宇"}, off={"立安": {4, 5, 6, 7}}),
    "8 人、整週都有二線": Team(EIGHT, "week", new=set(EIGHT[4:])),
    "同上，其中一人請四週長假": Team(EIGHT, "week", new=set(EIGHT[4:]), off={"佩珊": {4, 5, 6, 7}}),
    "9 人、同樣有人請長假": Team(EIGHT + ["後端丙"], "week", new=set(EIGHT[4:]) | {"後端丙"}, off={"佩珊": {4, 5, 6, 7}}),
}


def check(t, plan):
    """不相信 solve：拿排好的表從頭驗一次。"""
    assert len(plan) == WEEKS
    for w, (a, b) in enumerate(plan):
        need = t.second == "week" or (t.second == "onsale" and w in ONSALE)
        assert a and a != b and bool(b) == need
        for p in filter(None, (a, b)):
            assert w not in t.off.get(p, ())
            if p == a or t.second == "week":
                span = [i for i in range(max(0, w - 3), w + 1) if p == plan[i][0] or (t.second == "week" and p == plan[i][1])]
                assert len(span) <= t.cap
        assert not (b and w in ONSALE and a in t.new and b in t.new)


if __name__ == "__main__":
    print(f"[排 {WEEKS} 週，從 {START:%m/%d} 起] 每人任何連續四週最多值一週")
    for name, t in CASES.items():
        plan = solve(t)
        if plan:
            check(t, plan)
        print(f"  {'排得出來　' if plan else '排不出來　'}{name}" + ("" if plan else f"\n  　　　　　→ {why(t)}"))
    print("[4 人、開賣日有人陪：前六週]")
    for w, (a, b) in enumerate(solve(CASES["4 人、開賣日有人陪"])[:6]):
        print(f"  {START + timedelta(weeks=w):%m/%d} 起　一線 {a}" + (f"　開賣日陪同 {b}" if b else "　沒有大型開賣"))

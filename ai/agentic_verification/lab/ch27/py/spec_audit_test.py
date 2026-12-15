"""Ch 27：驗規格本身。

用法（先 source lab/env.sh）：
  python spec_audit_test.py matrix   # 規格 mutation：每份規格 × 每個（故意弄壞的）實作
  python spec_audit_test.py intent   # 規格的 PBT：拿「意圖」去找規格放行的怪輸出
  python spec_audit_test.py space    # 解空間：小輸入下，每份規格接受幾種輸出

檔名用 *_test.py：Hypothesis 會從「不像測試檔」的本地模組收集字面常數，改變產生的資料（見 Ch 15）。
所有搜尋都用 derandomize=True、不用資料庫，輸出每次相同。
"""

import itertools
import sys

from hypothesis import HealthCheck, find, settings, strategies as st
from hypothesis.errors import NoSuchExample

from tabsplit.allocate import allocate as tabsplit_allocate
from tabsplit.money import Money

# ---------------------------------------------------------------- 實作（含錯誤版本）


def floor_shares(t: int, ws: list[int]) -> list[int]:
    wsum = sum(ws)
    return [t * w // wsum for w in ws]  # // 向負無窮取整，零頭一定 >= 0


def ref(t, ws):
    """參考解：最大餘數法。零頭給小數部分最大的人；同分給前面的人。"""
    wsum, sh = sum(ws), floor_shares(t, ws)
    rem = t - sum(sh)
    order = sorted(range(len(ws)), key=lambda i: (-((t * ws[i]) % wsum), i))
    for i in order[:rem]:
        sh[i] += 1
    return sh


def front(t, ws):
    """零頭逐一 +1 給權重 > 0 的人，從前面開始（Ch 23 lab 用的修法）。"""
    sh = floor_shares(t, ws)
    rem = t - sum(sh)
    for i, w in enumerate(ws):
        if rem and w > 0:
            sh[i] += 1
            rem -= 1
    return sh


def to_last(t, ws):
    """零頭全給最後一個人（B1 的鏡像）。"""
    sh = floor_shares(t, ws)
    sh[-1] += t - sum(sh)
    return sh


def floor_only(t, ws):
    """忘了分零頭：總和會少。"""
    return floor_shares(t, ws)


def zeros(t, ws):
    """全部回 0（論文裡 `result := 0` 那一型）。"""
    return [0] * len(ws)


def tabsplit_b1(t, ws):
    """tabsplit 副本裡真正的 allocate（含 B1）。"""
    return [m.minor for m in tabsplit_allocate(Money(t, "USD"), ws)]


IMPLS = {"ref": ref, "front": front, "tabsplit(B1)": tabsplit_b1,
         "to_last": to_last, "floor_only": floor_only, "zeros": zeros}
# ref 與 front 都符合 tabsplit docstring 的三條規格；其餘四個違反 docstring，是「該被擋下」的錯誤實作
BAD = ["tabsplit(B1)", "to_last", "floor_only", "zeros"]

# ---------------------------------------------------------------- 規格（由弱到強，外加兩份寫錯的）


def s_len(t, ws, out):  # 只驗形狀
    return len(out) == len(ws)


def s_sum(t, ws, out):  # 規格第 1 條
    return s_len(t, ws, out) and sum(out) == t


def s_doc(t, ws, out):  # docstring 第 1–3 條：總和 + 同權重最多差 1
    n = len(ws)
    return s_sum(t, ws, out) and all(
        abs(out[i] - out[j]) <= 1 for i in range(n) for j in range(n) if ws[i] == ws[j])


def s_doc_typo(t, ws, out):  # 規格自己寫錯：少了 abs，又只看 i < j
    n = len(ws)
    return s_sum(t, ws, out) and all(
        out[i] - out[j] <= 1 for i in range(n) for j in range(i + 1, n) if ws[i] == ws[j])


def s_quota(t, ws, out):  # 每個人落在自己精確份額的 floor 與 ceil 之間
    wsum = sum(ws)
    return s_sum(t, ws, out) and all(
        t * w // wsum <= o <= -(-t * w // wsum) for w, o in zip(ws, out))


def s_mirror(t, ws, out):  # 規格與實作同源：「正確」= 和 B1 的實作算出來一樣
    return out == tabsplit_b1(t, ws)


SPECS = {"s_len": s_len, "s_sum": s_sum, "s_doc": s_doc, "s_doc_typo": s_doc_typo,
         "s_quota": s_quota, "s_mirror": s_mirror}

# ---------------------------------------------------------------- 搜尋工具

SET = settings(max_examples=3000, derandomize=True, database=None,
               suppress_health_check=list(HealthCheck))
weights = st.lists(st.integers(0, 4), min_size=1, max_size=5).filter(lambda ws: sum(ws) > 0)
inputs = st.tuples(st.integers(-1000, 1000), weights)


def counterexample(pred, strategy=inputs):
    """找一個讓 pred 成立的最小輸入；找不到回 None。"""
    try:
        return find(strategy, pred, settings=SET)
    except NoSuchExample:
        return None


def matrix():
    names = list(IMPLS)
    print(f"{'':12}" + "".join(f"{n:>14}" for n in names) + "   擋下的錯誤實作（後四欄）")
    first_reject = {}
    for sname, spec in SPECS.items():
        row, killed = [], 0
        for iname, impl in IMPLS.items():
            ce = counterexample(lambda x: not spec(x[0], x[1], impl(x[0], x[1])))
            row.append("擋下" if ce else "放行")
            if ce and iname in BAD:
                killed += 1
            if ce:
                first_reject[(sname, iname)] = ce
        print(f"{sname:12}" + "".join(f"{c:>12}" for c in row) + f"   {killed}/{len(BAD)}")
    print()
    for key in [("s_doc", "front"), ("s_quota", "front"), ("s_quota", "tabsplit(B1)"),
                ("s_doc", "tabsplit(B1)"), ("s_mirror", "ref")]:
        ce = first_reject.get(key)
        if ce:
            t, ws = ce
            other = ("tabsplit(B1)", tabsplit_b1) if key[1] == "ref" else ("ref", ref)
            print(f"{key[0]:>8} 擋 {key[1]:<13} 最小反例 total={t}, weights={ws}: "
                  f"{key[1]} 給 {IMPLS[key[1]](t, ws)}，{other[0]} 給 {other[1](t, ws)}")
        else:
            print(f"{key[0]:>8} 放行 {key[1]}")


# 意圖：我們心裡認為「正確的分帳」一定滿足、但沒寫進規格的性質
def zero_weight_pays_zero(t, ws, out):
    return all(o == 0 for w, o in zip(ws, out) if w == 0)


def heavier_pays_more(t, ws, out):  # 金額 >= 0 時，權重大的人不會付得比權重小的人少
    return t < 0 or all(out[i] >= out[j] for i in range(len(ws)) for j in range(len(ws))
                        if ws[i] > ws[j])


@st.composite
def candidate_outputs(draw):
    """產生 (total, weights, out)：out 由參考解加上一組總和為 0 的擾動，所以一定過總和檢查。"""
    t, ws = draw(inputs)
    d = draw(st.lists(st.integers(-3, 3), min_size=len(ws), max_size=len(ws)))
    d[-1] -= sum(d)
    return t, ws, [a + b for a, b in zip(ref(t, ws), d)]


def intent():
    for sname in ["s_doc", "s_quota"]:
        spec = SPECS[sname]
        for prop in [zero_weight_pays_zero, heavier_pays_more]:
            ce = counterexample(lambda x: spec(*x) and not prop(*x), candidate_outputs())
            verdict = f"規格放行了 {ce}" if ce else "找不到反例"
            print(f"{sname:8} 意圖 {prop.__name__:22} → {verdict}")
    # 意圖本身也要對參考解成立，否則是意圖寫錯
    for prop in [zero_weight_pays_zero, heavier_pays_more]:
        ce = counterexample(lambda x: not prop(x[0], x[1], ref(x[0], x[1])))
        print(f"ref      意圖 {prop.__name__:22} → {'違反 ' + str(ce) if ce else '找不到反例'}")
    # 反方向：規格太強（連參考解都不接受）
    for sname, spec in SPECS.items():
        ce = counterexample(lambda x: not spec(x[0], x[1], ref(x[0], x[1])))
        print(f"{sname:10} 接受參考解？ {'否，反例 ' + str(ce) if ce else '是'}")


def space():
    cases = [(7, [1, 1, 1]), (6, [2, 1, 1]), (1, [0, 1, 1])]
    box = range(-10, 21)  # 每個人的金額只在 -10..20 之間列舉
    print(f"{'輸入':22}" + "".join(f"{s:>11}" for s in SPECS))
    for t, ws in cases:
        counts = {s: 0 for s in SPECS}
        for out in itertools.product(box, repeat=len(ws)):
            for s, spec in SPECS.items():
                counts[s] += spec(t, ws, list(out))
        print(f"{f'total={t} w={ws}':22}" + "".join(f"{counts[s]:>11}" for s in SPECS))
    t, ws = 6, [2, 1, 1]
    ok = [o for o in itertools.product(box, repeat=3) if s_quota(t, ws, list(o))]
    print(f"s_quota 在 total=6 w=[2, 1, 1] 接受：{ok}")
    out = tabsplit_b1(1, [0, 1, 1])
    print(f"tabsplit(B1) 在 total=1 w=[0, 1, 1] 給 {out}："
          f"s_doc 接受？{s_doc(1, [0, 1, 1], out)}；s_quota 接受？{s_quota(1, [0, 1, 1], out)}")


if __name__ == "__main__":
    {"matrix": matrix, "intent": intent, "space": space}[sys.argv[1]]()

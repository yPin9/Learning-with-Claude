# 練習 E — 在埋錯的 optimizer 裡找出 miscompile

> **目標**：把 Ch 34–39 的方法接起來，寫一套差分 fuzzer，找出一個小型最佳化器裡的 6 個語意錯誤，把每一個縮到最小並說明根因。

> **環境**：Python 3.10 加 `z3-solver`（[Ch 0](./00-environment-setup.md) 的 venv 已經裝好），不需要 LLVM。

## 背景與動機

你接手了一個同事寫的 peephole 最佳化器。它有二十幾條規則，每條看起來都合理，單元測試也都過。但使用者回報「偶爾算錯」，沒有附上範例。

這和維護 InstCombine 的人面對的處境一樣。逐條用眼睛審查當然可以，不過 [Ch 34](./34-miscompile-anatomy.md) 的 `ctlz` 規則也通過了人工審查。這次請讓機器先找，你再用眼睛看它找到的東西。

## 任務規格

### 你拿到的程式：miniopt.py

IR 是一串 8 位元指令，沒有分支。`run` 是參考直譯器，`optimize` 是待測對象。**`ev` 是語意規格，保證沒有錯；6 個錯都在它之後的程式碼裡。**

```python
"""miniopt：8 位元直線 IR 的小型最佳化器。裡面藏了 6 個語意錯誤。"""
W = 8
M = 255                     # 8 位元全 1，也是最大的無號值
COMM = {"add", "mul", "mulhu", "and", "or", "xor", "eq", "sub"}


class UB(Exception):
    """來源程式執行了未定義行為（這個 IR 只有除以 0）。"""


def s8(x):                  # 把 0..255 的位元樣式讀成 -128..127
    return x - 256 if x & 0x80 else x


def ev(op, a, b, c=0):
    """單一指令的語意。這個函式是規格，沒有錯。"""
    if op in ("udiv", "sdiv") and b == 0:
        raise UB
    if op == "sdiv":        # 往 0 捨入，和 C 一樣；-128 / -1 繞回 -128
        x, y = s8(a), s8(b)
        q = abs(x) // abs(y)
        return (q if (x < 0) == (y < 0) else -q) & M
    return {
        "add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b,
        "mulhu": lambda: (a * b) >> W,          # 16 位元乘積的高半
        "and": lambda: a & b, "or": lambda: a | b, "xor": lambda: a ^ b,
        "shl": lambda: a << (b & 7),            # 位移量只看低 3 位元
        "lshr": lambda: a >> (b & 7),
        "ashr": lambda: s8(a) >> (b & 7),
        "udiv": lambda: a // b,
        "eq": lambda: int(a == b), "ult": lambda: int(a < b),
        "slt": lambda: int(s8(a) < s8(b)),
        "select": lambda: b if a else c,        # a 非 0 選 b
    }[op]() & M


# 程式 = [(op, 運算元...), ...]，第 i 條定義 vi，回傳最後一條的值。
# 運算元：整數是常數；"a"、"b" 是輸入；"v3" 是第 3 條指令的結果。
def run(prog, a, b):
    env = {"a": a, "b": b}
    val = lambda o: o if isinstance(o, int) else env[o]
    for i, (op, *xs) in enumerate(prog):
        env[f"v{i}"] = ev(op, *map(val, xs))
    return env[f"v{len(prog) - 1}"]


def show(prog):
    return "\n".join(f"  v{i} = {op} " + ", ".join(map(str, xs))
                     for i, (op, *xs) in enumerate(prog))


def log2(c):
    return c.bit_length() - 1 if c and c & (c - 1) == 0 else None


# ---- 局部改寫：回傳 (規則名, 新指令) 或 None -------------------------
# 新指令是 ("copy", x) 時，代表結果就是既有的值 x。
def simplify(ins, prog):
    op, x, y, *rest = ins
    c = y if isinstance(y, int) else None
    src = prog[int(x[1:])] if isinstance(x, str) and x[0] == "v" else None
    if op != "select" and isinstance(x, int) and c is not None:
        try:
            return "const-fold", ("copy", ev(op, x, y))
        except UB:
            return None
    if op == "select":
        if isinstance(x, int):
            return "select-const", ("copy", y if x else rest[0])
        if y == rest[0]:
            return "select-same", ("copy", y)
        return None
    if isinstance(x, int) and op in COMM - {"sub"}:
        return "canon-const-rhs", (op, y, x)
    if x == y:
        if op in ("sub", "xor"):
            return "self-zero", ("copy", 0)
        if op in ("udiv", "sdiv", "eq"):
            return "self-one", ("copy", 1)
        if op in ("ult", "slt"):
            return "self-less", ("copy", 0)
    if c == 0 and op in ("add", "sub", "or", "xor", "shl", "lshr", "ashr"):
        return "identity-zero", ("copy", x)
    if c == 0 and op in ("mul", "mulhu", "and", "ult"):
        return "absorb-zero", ("copy", 0)
    if c == 1 and op in ("mul", "udiv", "sdiv"):
        return "identity-one", ("copy", x)
    k = log2(c) if c is not None else None
    if k is not None and op == "mul":
        return "mul-pow2", ("shl", x, k)
    if k is not None and op == "udiv":
        return "udiv-pow2", ("lshr", x, k)
    if k is not None and op == "sdiv" and c < 128:
        return "sdiv-pow2", ("ashr", x, k)
    if op == "udiv" and c:                      # 除以常數 -> 乘倒數取高半
        magic = (1 << W) // c + 1               # ceil(256 / c)，c 不是 2 的冪
        if c > 6 and c * magic - (1 << W) <= 2: # c 夠大、誤差夠小才用
            return "udiv-magic", ("mulhu", x, magic)
    if src and c is not None and isinstance(src[2], int):
        op2, x2, c2 = src[:3]
        if op == op2 and op in ("add", "and", "or", "xor"):
            return "reassoc", (op, x2, ev(op, c, c2))
        if op == op2 == "shl":
            return "shl-shl", ("shl", x2, c + c2)
        if op == "shl" and op2 == "lshr" and c == c2:
            return "shr-shl-mask", ("and", x2, (M << (c & 7)) & M)
        if op == "eq" and op2 == "add":
            return "eq-add", ("eq", x2, (c - c2) & M)
        if op == "slt" and op2 == "add":
            return "slt-add", ("slt", x2, (c - c2) & M)
    return None


# ---- 無號範圍分析：每個值對應 (lo, hi) --------------------------------
def ranges(prog):
    r = {"a": (0, M), "b": (0, M)}
    get = lambda o: (o, o) if isinstance(o, int) else r[o]
    for i, (op, *xs) in enumerate(prog):
        (al, ah), (bl, bh) = get(xs[0]), get(xs[1])
        out = (0, M)
        if op == "and":
            out = (0, min(ah, bh))
        elif op == "or":
            out = (max(al, bl), M)
        elif op == "lshr" and bl == bh:
            out = (al >> (bl & 7), ah >> (bl & 7))
        elif op == "add":
            out = (min(al + bl, M), min(ah + bh, M))
        elif op == "udiv" and bl > 0:
            out = (al // bh, ah // bl)
        elif op in ("eq", "ult", "slt"):
            out = (0, 1)
        elif op == "select":
            cl, ch = get(xs[2])
            out = (min(bl, cl), max(bh, ch))
        r[f"v{i}"] = out
    return r


def range_fold(ins, r):
    op, x, y = ins[:3]
    if op != "ult":
        return None
    get = lambda o: (o, o) if isinstance(o, int) else r[o]
    (xl, xh), (yl, yh) = get(x), get(y)
    if xh < yl:
        return "range-true", ("copy", 1)
    if xl >= yh:
        return "range-false", ("copy", 0)
    return None


# ---- 驅動 --------------------------------------------------------------
def step(prog):
    """找到第一個能做的改寫，回傳 (規則名, 新程式)；沒有就回傳 None。"""
    r, seen = ranges(prog), {}
    for i, ins in enumerate(prog):
        hit = simplify(ins, prog) or range_fold(ins, r)
        if not hit:
            op, *xs = ins
            key = (op, *(sorted(xs, key=str) if op in COMM else xs))
            if key in seen:
                hit = "cse", ("copy", seen[key])
            seen.setdefault(key, f"v{i}")
        if hit:
            rule, new = hit
            if new[0] != "copy":
                return rule, prog[:i] + [new] + prog[i + 1:]
            if i == len(prog) - 1:              # 最後一條是回傳值，要留著
                if ins == ("or", new[1], 0):
                    continue
                return rule, prog[:i] + [("or", new[1], 0)]
            sub = lambda o: new[1] if o == f"v{i}" else o
            tail = [(p[0], *map(sub, p[1:])) for p in prog[i + 1:]]
            return rule, dce(prog[:i] + [("or", 0, 0)] + tail)
    return None


def dce(prog):
    """刪掉沒人用的指令並重新編號。"""
    live, todo = set(), [len(prog) - 1]
    while todo:
        i = todo.pop()
        if i not in live:
            live.add(i)
            todo += [int(o[1:]) for o in prog[i][1:]
                     if isinstance(o, str) and o[0] == "v"]
    ren = {f"v{old}": f"v{new}" for new, old in enumerate(sorted(live))}
    return [(prog[i][0], *(ren.get(o, o) for o in prog[i][1:]))
            for i in sorted(live)]


def optimize(prog, limit=None, trace=None):
    """最多做 limit 次改寫；limit=None 表示做到沒有改寫為止。"""
    prog, n = dce(prog), 0
    while limit is None or n < limit:
        hit = step(prog)
        if not hit:
            break
        rule, prog = hit
        prog = dce(prog)
        n += 1
        if trace is not None:
            trace.append(rule)
    return prog
```

### 語意重點

- 所有值都是 8 位元，溢位就繞回。位移量只看低 3 位元，和 x86 的 32 位元位移只看低 5 位元是同一種設計，**不是** C 的「超過就是 UB」。
- 唯一的 UB 是除以 0。來源程式對某組輸入有 UB 時，最佳化器對那組輸入可以給任何結果。
- 反過來，來源沒有 UB 時，最佳化後的程式不能多出 UB。

### 要交出的東西

| 項目 | 驗收標準 |
|---|---|
| 產生器 | 給定種子，結果可重現 |
| 差分測試 | 正確處理 UB，不誤報合法的改寫 |
| z3 檢查 | 對同一組程式找出具體輸入反例 |
| 歸因 | 自動指出是哪一條規則 |
| 最小化 | 每個錯縮到 3 條指令以內 |
| 修正 | 6 處都修好後，同一套工具跑不出差異 |

**限制**：在 fuzzer 指出問題之前，不要先逐行審查 `miniopt.py` 找錯。

## 期望輸出範例

每個錯都要整理成這種形式（這是其中一個）：

```
[sdiv-pow2] 命中 31 次；最小例，輸入 a=143 b=0
  v0 = sdiv a, 2
 最佳化後：
  v0 = ashr a, 1
 正確 200，得到 199
```

邊界情況：下面這個**不是** bug，你的工具不可以回報它。

```
來源：v0 = udiv a, a        最佳化後：v0 = or 1, 0
輸入 a = 0：來源有 UB，所以目標回傳 1 是合法的
```

## 如果你卡住了

1. **誤報太多**：先檢查 UB 的方向。來源 UB 就跳過這組輸入；目標 UB 而來源沒有，才算錯。這就是 [Ch 36](./36-translation-validation.md) 的 refinement。
2. **不知道是哪條規則**：`optimize(prog, limit=N)` 就是 `opt-bisect-limit`。從 N = 1 往上試，第一個讓結果變錯的改寫就是嫌犯。
3. **只找到四、五個就停了**：統計每條規則觸發幾次。觸發次數接近 0 的規則，等於沒有被測到。改產生器，或針對小程式直接窮舉。
4. **隨機輸入怎樣都打不中**：有的錯在 256 個輸入裡只有 1 個會出現。這時該換 z3 去找輸入。

## 實作步驟建議

### Step 1：產生程式

每條指令隨機選運算，運算元從輸入、最近幾條結果、常數裡挑。常數不要均勻取：一半給 0、1、127、128、255 和 2 的冪。多數規則只在這些值上觸發。

### Step 2：差分測試

比較 `run(src, a, b)` 和 `run(optimize(src), a, b)`。先做這個，它最快，而且能驗證產生器正常。

### Step 3：用 z3 找輸入

把同一段程式翻譯成 bit-vector 公式，問「有沒有一組輸入，來源沒有 UB，但結果不同或目標有 UB」。注意 z3 的預設：`/`、`>>`、`<` 是有號版本，無號要用 `UDiv`、`LShR`、`ULT`。

翻譯時不要重用 `ev`。兩份獨立實作可以互相檢查：z3 給的反例要拿回直譯器重跑，兩邊不一致就是你的編碼寫錯。

### Step 4：歸因與最小化

最小化時保持「同一條規則、仍然錯」。只要求「仍然錯」，就會發生 Ch 34 的 bug slippage。

### Step 5：修正，再跑一次

一次修一個，修完就重跑。前面的錯會蓋住後面的錯：同一個程式裡，歸因只會指到第一個出錯的改寫。

## 完整參考解答

**寫完再看！** 先看解答，就練不到「怎麼從零找到它」。

<details>
<summary>點開 fuzzer：hunt.py</summary>

```python
"""用法：python3 hunt.py diff|z3|enum [程式數] [種子]"""
import random
import sys
import time
from collections import Counter

import z3

import miniopt as mo

EDGE = [0, 1, 2, 7, 8, 127, 128, 255]
BIN = ["add", "sub", "mul", "and", "or", "xor", "shl", "lshr", "ashr",
       "udiv", "sdiv", "eq", "ult", "slt"]


# ---- 1. 產生程式 --------------------------------------------------------
def gen(rng, n=6):
    prog = []
    for i in range(n):
        def operand(allow_const=True):
            if allow_const and rng.random() < 0.45:
                return rng.choice(EDGE + [1 << rng.randrange(8)]) \
                    if rng.random() < 0.5 else rng.randrange(256)
            recent = [f"v{j}" for j in range(max(0, i - 3), i)]
            return rng.choice(["a", "b"] + recent * 2)
        if rng.random() < 0.08:
            prog.append(("select", operand(False), operand(), operand()))
        elif prog and rng.random() < 0.08:      # 重複上一條、交換運算元
            op, x, y, *_ = prog[-1]
            prog.append((op if op != "select" else "add", y, x))
        else:
            prog.append((rng.choice(BIN), operand(False), operand()))
    return prog


def enum_small():
    """窮舉「一個運算配一個常數」：14 * 256 個程式，全部跑完。"""
    return [[(op, "a", c)] for op in BIN for c in range(256)]


# ---- 2a. 神諭一：拿具體輸入比 ------------------------------------------
def inputs(rng, k=12):
    pick = lambda: rng.choice(EDGE) if rng.random() < 0.5 else rng.randrange(256)
    return [(pick(), pick()) for _ in range(k)]


def differs(src, tgt, a, b):
    try:
        want = mo.run(src, a, b)
    except mo.UB:
        return False                    # 來源是 UB，目標做什麼都合法
    try:
        return mo.run(tgt, a, b) != want
    except mo.UB:
        return True                     # 目標多出 UB，不合法


def by_testing(src, tgt, rng):
    for a, b in inputs(rng):
        if differs(src, tgt, a, b):
            return a, b
    return None


# ---- 2b. 神諭二：叫 z3 找反例 ------------------------------------------
def encode(prog, a, b):
    """回傳 (結果, UB 條件)。寫法獨立於 miniopt.ev，兩邊可以互相檢查。"""
    env, ub = {"a": a, "b": b}, z3.BoolVal(False)
    val = lambda o: z3.BitVecVal(o, 8) if isinstance(o, int) else env[o]
    bit = lambda cond: z3.If(cond, z3.BitVecVal(1, 8), z3.BitVecVal(0, 8))
    for i, (op, *xs) in enumerate(prog):
        x, y, *z = map(val, xs)
        if op in ("udiv", "sdiv"):
            ub = z3.Or(ub, y == 0)
        env[f"v{i}"] = {
            "add": lambda: x + y, "sub": lambda: x - y, "mul": lambda: x * y,
            "mulhu": lambda: z3.Extract(
                15, 8, z3.ZeroExt(8, x) * z3.ZeroExt(8, y)),
            "and": lambda: x & y, "or": lambda: x | y, "xor": lambda: x ^ y,
            "shl": lambda: x << (y & 7), "lshr": lambda: z3.LShR(x, y & 7),
            "ashr": lambda: x >> (y & 7),
            "udiv": lambda: z3.UDiv(x, y), "sdiv": lambda: x / y,
            "eq": lambda: bit(x == y), "ult": lambda: bit(z3.ULT(x, y)),
            "slt": lambda: bit(x < y),
            "select": lambda: z3.If(x != 0, y, z[0]),
        }[op]()
    return env[f"v{len(prog) - 1}"], ub


def by_z3(src, tgt, rng=None):
    a, b = z3.BitVecs("a b", 8)
    (sv, su), (tv, tu) = encode(src, a, b), encode(tgt, a, b)
    solver = z3.Solver()
    solver.set("timeout", 5000)         # 毫秒
    solver.add(z3.Not(su), z3.Or(tu, sv != tv))     # refinement 被違反
    res = solver.check()
    if res == z3.unknown:
        return "unknown"
    if res == z3.unsat:
        return None
    m = solver.model()
    get = lambda v: m.eval(v, model_completion=True).as_long()
    return get(a), get(b)


# ---- 3. 歸因：第幾次改寫之後開始錯 ------------------------------------
def blame(src, a, b):
    trace = []
    mo.optimize(src, trace=trace)
    for n in range(1, len(trace) + 1):
        if differs(src, mo.optimize(src, n), a, b):
            return trace[n - 1]
    return None


# ---- 4. 最小化：保持「同一條規則、仍然錯」--------------------------------
def shrink(src, rule):
    def bad(p):
        # 輸入由 z3 重找，縮小後的程式不必沿用原本那組輸入
        cex = by_z3(p, mo.optimize(p))
        return cex if cex and cex != "unknown" and blame(p, *cex) == rule \
            else None

    def candidates(p):
        for i in range(len(p) - 1, -1, -1):
            if i < len(p) - 1:          # 刪掉 vi，用到它的地方換成輸入
                for repl in ("a", "b"):
                    f = lambda o: repl if o == f"v{i}" else o
                    q = p[:i] + [("or", 0, 0)] + \
                        [(t[0], *map(f, t[1:])) for t in p[i + 1:]]
                    yield mo.dce(q)
            else:                       # 直接回傳前一條
                if i:
                    yield mo.dce(p[:i])
        for i, (op, *xs) in enumerate(p):
            for j, o in enumerate(xs):
                smaller = ["a"] if o == "b" else \
                    [v for v in (0, 1, 2, o // 2, o & (o - 1)) if v < o] \
                    if isinstance(o, int) else []
                for v in smaller:
                    ys = xs[:j] + [v] + xs[j + 1:]
                    yield p[:i] + [(op, *ys)] + p[i + 1:]

    best, progress = mo.dce(src), True
    while progress:
        progress = False
        for cand in candidates(best):
            if bad(cand):
                best, progress = cand, True
                break
    return best, bad(best)


# ---- 5. 主迴圈 ----------------------------------------------------------
def main(mode="z3", count="3000", seed="1"):
    rng, t0 = random.Random(int(seed)), time.time()
    oracle = by_testing if mode == "diff" else by_z3
    progs = enum_small() if mode == "enum" else \
        [gen(rng) for _ in range(int(count))]
    hits, fired, first, unknown = Counter(), Counter(), {}, 0
    for src in progs:
        trace = []
        tgt = mo.optimize(src, trace=trace)
        fired.update(set(trace))
        cex = oracle(src, tgt, rng)
        if cex == "unknown":
            unknown += 1
        elif cex:
            assert differs(src, tgt, *cex), "z3 編碼和直譯器不一致"
            rule = blame(src, *cex)
            hits[rule] += 1
            first.setdefault(rule, src)
    print(f"{mode}: {len(progs)} 個程式，{sum(hits.values())} 個不一致，"
          f"{unknown} 個 unknown，{time.time() - t0:.1f} 秒")
    print("規則觸發次數（少的在前）：",
          ", ".join(f"{r} {n}" for r, n in fired.most_common()[::-1][:8]))
    for rule, n in hits.most_common():
        small, cex = shrink(first[rule], rule)
        print(f"\n[{rule}] 命中 {n} 次；最小例，輸入 a={cex[0]} b={cex[1]}")
        print(mo.show(small))
        print(" 最佳化後：")
        print(mo.show(mo.optimize(small)))
        print(f" 正確 {mo.run(small, *cex)}，得到 {mo.run(mo.optimize(small), *cex)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
```

**解答說明**

- `by_testing` 與 `by_z3` 介面相同，都回傳一組輸入或 `None`，後面的流程不必在意是誰找到的。
- `encode` 對除法只記下 UB 條件，沒有處理 z3 自己對除以 0 的定義（z3 會給一個固定值）。這樣做是對的，因為公式要求來源沒有 UB；目標若有 UB，`tu` 會直接成立。
- `blame` 逐一加大 `limit`，沒有用二分搜尋。改寫次數通常不到 10 次，而且錯誤可能中途被蓋掉，線性搜尋保證找到**第一個**出錯的改寫。
- `shrink` 每次換成更小的程式後，會叫 z3 重找輸入。如果沿用舊輸入，很多合法的縮減會被誤判為「不再重現」。

</details>

<details>
<summary>點開實際執行結果</summary>

時間在 WSL2、Ryzen 7 5700G 上取得，當時同機有其他工作，只看相對大小。

先用具體輸入測試：

```
$ python3 hunt.py diff 5000 1
diff: 5000 個程式，41 個不一致，0 個 unknown，7.0 秒
規則觸發次數（少的在前）： udiv-magic 1, eq-add 4, slt-add 10, shl-shl 15, range-false 16, ...
```

它找到 `sdiv-pow2`、`slt-add`、`cse`、`shl-shl`、`range-false`，共 5 個。注意 `udiv-magic` 只觸發 1 次，而且沒有打中。

同一批程式改用 z3：

```
$ python3 hunt.py z3 5000 1
z3: 5000 個程式，52 個不一致，1 個 unknown，44.3 秒
...
[slt-add] 命中 8 次；最小例，輸入 a=127 b=0
  v0 = add a, 1
  v1 = slt v0, 0
 最佳化後：
  v0 = slt a, 255
 正確 1，得到 0

[cse] 命中 5 次；最小例，輸入 a=52 b=0
  v0 = sub a, 128
  v1 = sub 128, a
  v2 = select v0, v1, 0
 最佳化後：
  v0 = sub a, 128
  v1 = select v0, v0, 0
 正確 76，得到 180

[shl-shl] 命中 4 次；最小例，輸入 a=255 b=0
  v0 = shl a, 1
  v1 = shl v0, 23
 最佳化後：
  v0 = shl a, 24
 正確 0，得到 255

[range-false] 命中 2 次；最小例，輸入 a=255 b=0
  v0 = add a, 1
  v1 = ult v0, 1
 最佳化後：
  v0 = or 0, 0
 正確 1，得到 0

[range-true] 命中 1 次；最小例，輸入 a=254 b=0
  v0 = add a, 2
  v1 = slt a, 0
  v2 = ult v1, v0
 最佳化後：
  v0 = or 1, 0
 正確 0，得到 1

[udiv-magic] 命中 1 次；最小例，輸入 a=128 b=0
  v0 = udiv a, 129
 最佳化後：
  v0 = mulhu a, 2
 正確 0，得到 1
```

（`sdiv-pow2` 已列在前面的期望輸出。）z3 多找到 11 個不一致，也抓到了 `udiv-magic`。`range-true` 和 `range-false` 是同一個根因的兩種表現，所以 7 條規則名對應 6 個錯。

窮舉「一個運算配一個常數」則不靠運氣：

```
$ python3 hunt.py enum
enum: 3584 個程式，9 個不一致，0 個 unknown，30.9 秒
規則觸發次數（少的在前）： udiv-magic 3, identity-one 3, absorb-zero 3, sdiv-pow2 6, ...
```

`udiv-magic` 只對 43、86、129 這三個除數觸發，而除以 86 時只有輸入 171 會錯。

</details>

<details>
<summary>點開 6 個錯的根因與修正</summary>

| # | 位置 | 錯在哪裡 | 修正 |
|---|---|---|---|
| 1 | `COMM` | 減法被當成可交換，CSE 把 `a-b` 和 `b-a` 視為同一個值 | 從集合移除 `sub` |
| 2 | `sdiv-pow2` | `ashr` 往負無窮捨入，`sdiv` 往 0 捨入，負奇數差 1 | 移除，或先加上偏移量再位移 |
| 3 | `shl-shl` | 兩次位移加總超過 7 時應為 0，合併後卻被取低 3 位元 | 各自取低 3 位元再相加，滿 8 就回傳 0 |
| 4 | `slt-add` | `x + c < d` 移項成 `x < d - c`，忽略了溢位；`eq` 可以，大小比較不行 | 移除 |
| 5 | `ranges` 的 `add` | 上下界各自夾在 255，忘了加法會繞回到很小的值 | 確定不會溢位才推導 |
| 6 | `udiv-magic` | 用「誤差小」當作正確的理由；8 位元的倒數不夠精確 | 移除 |

第 5 個就是 [Ch 37](./37-jit-vulnerabilities.md) 的主題：範圍分析錯了，後面依賴它的最佳化會**正確地**做出錯誤決定。

第 6 個值得多看一眼。設 `magic * c = 256 + e`，那麼 `(x * magic) >> 8` 等於 `x / c + e*x / (256*c)` 取整。`x` 除以 `c` 的餘數最大是 `c - 1`，此時離下一個整數只差 `1/c`。所以要求 `e * x < 256`。餘數為 `c - 1` 的 `x` 裡，最大的一個至少是 128，於是必須 `e = 1`。`c * magic = 257` 是質數，沒有任何 `c > 1` 且 `magic > 1` 的解。這條規則救不回來；真正的編譯器會使用更寬的乘法，見 [Ch 39](./39-reversing-optimized-binaries.md)。

修正的 diff：

```diff
-COMM = {"add", "mul", "mulhu", "and", "or", "xor", "eq", "sub"}
+COMM = {"add", "mul", "mulhu", "and", "or", "xor", "eq"}

-    if isinstance(x, int) and op in COMM - {"sub"}:
+    if isinstance(x, int) and op in COMM:

-    if k is not None and op == "sdiv" and c < 128:
-        return "sdiv-pow2", ("ashr", x, k)
-    if op == "udiv" and c:                      # 除以常數 -> 乘倒數取高半
-        magic = (1 << W) // c + 1               # ceil(256 / c)，c 不是 2 的冪
-        if c > 6 and c * magic - (1 << W) <= 2: # c 夠大、誤差夠小才用
-            return "udiv-magic", ("mulhu", x, magic)

-            return "shl-shl", ("shl", x2, c + c2)
+            total = (c & 7) + (c2 & 7)
+            return "shl-shl", ("shl", x2, total) if total < W else ("copy", 0)

-        if op == "slt" and op2 == "add":
-            return "slt-add", ("slt", x2, (c - c2) & M)

-            out = (min(al + bl, M), min(ah + bh, M))
+            if ah + bh <= M:                    # 確定不會繞回才能推
+                out = (al + bl, ah + bh)
```

修正後換一個種子重跑：

```
$ python3 hunt.py enum
enum: 3584 個程式，0 個不一致，0 個 unknown，14.6 秒
$ python3 hunt.py diff 50000 2
diff: 50000 個程式，0 個不一致，0 個 unknown，38.7 秒
$ python3 hunt.py z3 20000 2
z3: 20000 個程式，0 個不一致，0 個 unknown，146.6 秒
```

這不是「最佳化器正確」的證明。`z3` 對每個程式涵蓋了全部輸入，但程式本身仍是抽樣的。同一次執行中 `shr-shl-mask` 只觸發 6 次，這條規則的信心就比較低。

</details>

## 測試用例

拿這些案例檢查你的工具。前五個是 `optimize` 之後應該被判定的結果。

| 來源程式 | 輸入 | 預期判定 | 說明 |
|---|---|---|---|
| `sdiv a, 2` | a = 143 | 錯，200 變 199 | 143 是 -113 的位元樣式 |
| `sdiv a, 2` | a = 100 | 這組輸入看不出來 | 正數沒有捨入差異，單一輸入不夠 |
| `udiv a, a` | a = 0 | 合法 | 來源 UB |
| `udiv a, 86` | a = 171 | 錯，1 變 2 | 256 個輸入裡唯一會錯的 |
| `mul a, 8` | 任意 | 合法 | 正確的規則，不可誤報 |
| `add a, 1` 後接 `eq v0, 0` | a = 255 | 合法 | 相等比較可以移項 |

## 延伸挑戰（加分）

- **驗證規則，而不是程式**：把常數也設成符號變數，直接對每條規則證明「所有輸入、所有常數都成立」。通過的規則就不需要再抽樣。
- **自動加權產生器**：依照規則觸發次數調整運算與常數的機率，讓每條規則至少觸發 100 次。這是 coverage-guided fuzzing 的雛形。
- **加入 poison**：增加 `add_nsw`，溢位產生 poison，檢查條件改成完整的 refinement。原本正確的 `reassoc` 若照抄 `nsw` 旗標，就會變成新的 bug。
- **修好而不是刪掉**：讓 `sdiv-pow2` 產生正確的多指令序列。你需要擴充 `simplify`，讓一次改寫可以插入多條指令。

## 自我檢核

- [ ] 你的工具有沒有誤報 `udiv a, a`？能不能解釋為什麼它合法？
- [ ] 不看解答，說出為什麼 `eq` 可以移項而 `slt` 不行，各舉一個輸入。
- [ ] 隨機測試漏掉 `udiv-magic` 的原因有兩層（程式層與輸入層），分別是什麼？
- [ ] 修完 6 個錯、工具不再報告差異時，你能宣稱什麼，不能宣稱什麼？
- [ ] 你的實作和參考解答有哪些不同？各自犧牲了什麼？

你已經能在一個最佳化器裡找錯，也知道一條規則要附上哪些前提。Part 7 換一個角度：如果 IR 本身可以自由定義，最佳化該放在哪一層？

→ [Ch 40 — MLIR 與 dialect](./40-mlir-dialects.md)

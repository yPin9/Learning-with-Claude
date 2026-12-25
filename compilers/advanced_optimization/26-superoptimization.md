# Ch 26 — Superoptimization：STOKE 與 Souper

> **目標**：寫出一個會自己發現 bit trick、並能證明它正確的小型 superoptimizer；說明窮舉、隨機搜尋與程式合成三條路線的差別，以及它們在真實系統裡的位置。

> **環境**：Python 3.10、`z3-solver` 5.5.0（在 `~/advopt/venv`），先執行 `source ~/advopt/env.sh`。對照組語用 clang 23.1.8。STOKE 與 Souper **沒有在本課環境安裝或執行**，相關內容來自論文與專案文件，原因見文中說明。

## 為什麼需要這個？

一般編譯器叫 optimizer，但它不保證最佳，只是套用人類寫好的規則，讓程式變好一點。[Ch 25](./25-equality-saturation.md) 的 equality saturation 也一樣：規則沒寫到的，它找不到。

**Superoptimization（超最佳化）** 問的是更直接的問題：給定一小段運算，所有可能的指令序列裡，最短（或最快）的是哪一個？不靠規則，直接在程式空間裡搜尋。

這個詞來自 Massalin 1987 年的論文《Superoptimizer: A Look at the Smallest Program》。論文裡最有名的例子是 `signum`：正數回傳 1、負數回傳 −1、零回傳 0。當時的 C 編譯器產生 9 條 68020 指令，熟練的人寫得出 6 條。他的程式找到 4 條，而且沒有任何跳躍，全靠進位旗標的巧合。人類很難「想」出這種東西，但機器可以「撞」出來。

## 先建立直覺

把搜尋想成開鎖。密碼鎖有很多組合，你有三種策略：

```
窮舉（Massalin）     0000, 0001, 0002, ...      保證找到最短的；位數一多就試不完
隨機爬山（STOKE）    轉一格，聽聲音像不像更接近   能處理更長的；不保證找到，也不保證最短
解方程式（Souper）   從鎖的構造反推密碼           靠求解器；構造太複雜就解不動
```

三種策略都要先回答同一個問題：**怎麼確定鎖真的開了？** 一段程式在幾組輸入上答對，不代表永遠答對。所以每個 superoptimizer 都有兩個零件：

```
          ┌───────────┐ 候選程式  ┌──────────────┐ 通過  ┌─────────────┐ 等價
目標 ───> │ 搜尋        │ ───────> │ 測試輸入（快） │ ────> │ 證明（慢）    │ ────> 輸出
          └───────────┘          └──────────────┘       └──────┬──────┘
                ^                        ^                      │ 不等價：反例
                └────────────────────────┴──────────────────────┘
```

「反例回饋成新測試」這條線是整章的關鍵：每次被騙，下次就更難騙。

開鎖比喻有一處不成立：真鎖只有一組密碼，而程式有很多寫法都對，我們要的是其中成本最低的。

## 第一步：指令集與驗證器

`isa.py` 定義一個 32 位元的小指令集。每個運算都有兩份實作：Python 版用來快速測試，z3 版用來證明。

```python
import z3

W = 32
M = (1 << W) - 1
def signed(v): return v - (1 << W) if v >> (W - 1) else v

# 每個 op：(元數, Python 版, z3 版)。兩個版本必須是同一個語意。
OPS = {
    "add":  (2, lambda a, b: (a + b) & M,  lambda a, b: a + b),
    "sub":  (2, lambda a, b: (a - b) & M,  lambda a, b: a - b),
    "and":  (2, lambda a, b: a & b,        lambda a, b: a & b),
    "or":   (2, lambda a, b: a | b,        lambda a, b: a | b),
    "xor":  (2, lambda a, b: a ^ b,        lambda a, b: a ^ b),
    "not":  (1, lambda a: a ^ M,           lambda a: ~a),
    "neg":  (1, lambda a: -a & M,          lambda a: -a),
    "shr1": (1, lambda a: a >> 1,          lambda a: z3.LShR(a, 1)),
    "shr31":(1, lambda a: a >> 31,         lambda a: z3.LShR(a, 31)),
    "sar31":(1, lambda a: M if a >> 31 else 0, lambda a: a >> 31),   # z3 的 >> 是算術右移
}
COMMUTATIVE = {"add", "and", "or", "xor"}

def execute(prog, inputs, which):                # which=1 用 Python 整數，which=2 用 z3
    vals = list(inputs)
    for op, *args in prog:
        vals.append(OPS[op][which](*(vals[i] for i in args)))
    return vals[-1]

def show(prog, names):
    names = list(names)
    for k, (op, *args) in enumerate(prog):
        print(f"    t{k} = {op} " + ", ".join(names[i] for i in args))
        names.append(f"t{k}")

def verify(prog, spec_z3, arity):                # 等價回傳 None，否則回傳一組反例輸入
    xs = [z3.BitVec(f"x{i}", W) for i in range(arity)]
    s = z3.Solver()
    s.add(execute(prog, xs, 2) != spec_z3(*xs))
    r = s.check()
    if r == z3.unsat:
        return None
    assert r == z3.sat, "求解器沒有給出答案"
    m = s.model()
    return tuple(m.eval(x, model_completion=True).as_long() for x in xs)
```

`verify` 的寫法是 SMT 的標準技巧。我們想證明「對所有輸入，程式等於規格」，但求解器擅長的是「找一個滿足條件的例子」。所以反過來問：**存不存在一組輸入，讓兩者不同？**

- `unsat`：不存在反例，也就是全部 2^32 種輸入都相等。這是**證明**，不是抽樣。
- `sat`：給出一組具體的反例。

> SMT 求解器怎麼處理位元向量，見 [sat_smt 課程](../../programming/sat_smt/README.md)。

Python 版與 z3 版的語意必須一致。最容易錯的是右移：z3 的 `>>` 是算術右移，邏輯右移要用 `LShR`。

## 第二步：窮舉

`exhaustive.py` 依長度 1、2、3……列舉所有直線程式（沒有分支、沒有迴圈）：

```python
import time, z3
from isa import W, M, OPS, COMMUTATIVE, signed, execute, show, verify

def candidates(n, tests, want, arity):
    """依序產生長度剛好 n、在所有測試輸入上都正確的直線程式。"""
    stats = candidates.stats
    prog, vals, unused = [], [tuple(t[i] for t in tests) for i in range(arity)], []

    def step(prev_key):
        left = n - len(prog)
        for op, (k, fn, _) in OPS.items():
            idx = range(len(vals))
            pairs = [(a,) for a in idx] if k == 1 else [
                (a, b) for a in idx for b in idx if op not in COMMUTATIVE or a <= b]
            for args in pairs:
                rest = [u for u in unused if u not in args]
                if len(rest) + 1 > left:                  # 剩下的指令用不完這些結果：必有死碼
                    continue
                key = (op, args)
                if prog and len(vals) - 1 not in args and key <= prev_key:
                    continue                              # 兩條獨立指令只留一種先後順序
                stats["tried"] += 1
                out = tuple(map(fn, *(vals[i] for i in args)))
                if left == 1:
                    if out == want:
                        yield prog + [(op, *args)]
                    continue
                prog.append((op, *args)); vals.append(out)
                saved, unused[:] = unused[:], rest + [len(vals) - 1]
                yield from step(key)
                unused[:] = saved; vals.pop(); prog.pop()
    yield from step(("", ()))

def superoptimize(name, spec_py, spec_z3, arity, tests, max_len=4):
    tests, rejected, t0 = list(tests), 0, time.time()
    candidates.stats = {"tried": 0}
    for n in range(1, max_len + 1):
        restart = True
        while restart:
            restart = False
            want = tuple(spec_py(*t) & M for t in tests)
            for prog in candidates(n, tests, want, arity):
                cex = verify(prog, spec_z3, arity)
                if cex is None:
                    print(f"{name}: {n} 條指令，試過 {candidates.stats['tried']} 個，"
                          f"z3 退回 {rejected} 個，{time.time()-t0:.1f} 秒")
                    show(prog, "xy"[:arity])
                    return prog
                rejected += 1
                tests.append(cex)                         # 反例變成新的測試，重跑這個長度
                restart = True
                break
    print(f"{name}: {max_len} 條以內無解，試過 {candidates.stats['tried']} 個，{time.time()-t0:.1f} 秒")

if __name__ == "__main__":
    one = [(5,), (0,)]
    superoptimize("關掉最低位的 1", lambda x: x & (x - 1),
                  lambda x: x & (x - 1), 1, one)
    superoptimize("abs", lambda x: abs(signed(x)),
                  lambda x: z3.If(x < 0, -x, x), 1, one)
    superoptimize("signum", lambda x: (signed(x) > 0) - (signed(x) < 0),
                  lambda x: z3.If(x > 0, z3.BitVecVal(1, W), z3.If(x < 0, z3.BitVecVal(-1, W), z3.BitVecVal(0, W))), 1, one)
    superoptimize("無號平均（不溢位）", lambda x, y: (x + y) >> 1,
                  lambda x, y: z3.Extract(W - 1, 0, z3.LShR(z3.ZeroExt(1, x) + z3.ZeroExt(1, y), 1)), 2,
                  [(5, 3), (0, 1)])
```

```
關掉最低位的 1: 3 條指令，試過 2881 個，z3 退回 2 個，0.2 秒
    t0 = neg x
    t1 = and x, t0
    t2 = sub x, t1
abs: 3 條指令，試過 3809 個，z3 退回 1 個，0.1 秒
    t0 = sar31 x
    t1 = add x, t0
    t2 = xor t0, t1
signum: 4 條指令，試過 96613 個，z3 退回 2 個，0.7 秒
    t0 = neg x
    t1 = sar31 x
    t2 = shr31 t0
    t3 = or t1, t2
無號平均（不溢位）: 4 條指令，試過 293015 個，z3 退回 2 個，2.2 秒
    t0 = and x, y
    t1 = xor x, y
    t2 = shr1 t1
    t3 = add t0, t2
```

四個答案都是教科書等級的 bit trick，而搜尋器對此一無所知。用 `abs` 走一遍為什麼成立：

- `sar31 x` 把符號位複製到全部 32 位，負數得到 −1，非負數得到 0。
- 負數時：`(x + (−1)) ^ (−1)` 等於 `~(x − 1)`，也就是 `−x`。
- 非負數時：加 0、xor 0，不變。

無號平均的 `(x & y) + ((x ^ y) >> 1)` 則避開了 `x + y` 溢位的問題：兩數相加等於「相同的位元算兩份」加上「不同的位元算一份」，除以二剛好是這個式子。

### 剪枝必須健全

列舉器用了三個剪枝，每個都不會丟掉最短解：

1. 剩下的指令數不夠把未使用的結果用完，就放棄（一定有死碼，更短的長度已經試過）。
2. 兩條相鄰且互相獨立的指令，只留一種先後順序。
3. 交換律運算只試 `a <= b`。

我原本還有第四個：「這條指令在測試輸入上算出已經有的值，就跳過」。它能減少一半以上的候選，卻是**不健全**的：在三、四組測試上相同，不代表永遠相同，可能誤殺真正需要的中間值。拿掉之後，「3 條以內無解」才是可信的結論。

相反地，最後用測試輸入過濾候選是健全的，因為真正等價的程式必定通過所有測試。

### 測試會被騙到什麼程度？

對 `abs`、長度 3，我統計了通過測試的候選裡有多少真的等價：

| 測試輸入 | 通過測試 | 真的等價 |
|---|---|---|
| 5 | 668 | 2 |
| 5、0 | 665 | 2 |
| 5、0、−1 | 18 | 2 |

加入 0 幾乎沒幫助，加入一個負數就淘汰 97%。**測試的價值在於區分度，不在數量**。CEGIS 的反例天生就有區分度，因為它是專門針對目前的錯誤答案找出來的。

## 第三步：讓求解器決定接線（CEGIS）

窮舉有一個致命弱點：**常數**。一個 32 位元常數就有 2^32 種可能，不可能列舉。

Gulwani 等人（PLDI 2011）的做法是把「程式長什麼樣」也變成求解器的變數。先給定一堆元件，例如 `and`、`xor`、`shr1`、`add` 各一個，再問：它們該排在第幾行、輸入該接到哪裡？

```
位置  0    1    2     3     4     5
      x0   x1   [?]   [?]   [?]   [?]      四個元件各佔一行
                                           out_k：元件 k 放在哪一行
每個元件的輸入 in_kj：接到前面哪個位置？    約束：in_kj < out_k（不能用未來的值）
```

直接問「存在接線，使得對所有輸入都正確」會有 ∃∀ 兩層量詞，求解器很吃力。**CEGIS（counterexample-guided inductive synthesis，反例引導的歸納合成）** 把它拆成兩個只有一層的問題輪流問：

1. **合成**：找一種接線，在目前的幾組例子上正確。
2. **驗證**：找一組輸入讓這個接線出錯。找不到就完成；找到就加進例子，回到 1。

`cegis.py`：

```python
import time, z3
from isa import W, OPS

def synthesize(components, spec, arity, pre=lambda *xs: z3.BoolVal(True), n_const=0):
    """components: op 名稱的多重集合，每個恰好用一次；n_const: 由求解器決定的常數個數。"""
    n_src = arity + n_const                               # 位置 0..n_src-1 是輸入與常數
    total = n_src + len(components)
    consts = [z3.BitVec(f"c{i}", W) for i in range(n_const)]
    lout = [z3.Int(f"out{k}") for k in range(len(components))]          # 每個元件放在第幾行
    lin = [[z3.Int(f"in{k}_{j}") for j in range(OPS[op][0])] for k, op in enumerate(components)]

    synth = z3.Solver()
    for k, l in enumerate(lout):
        synth.add(n_src <= l, l < total)
        for a in lin[k]:
            synth.add(0 <= a, a < l)                      # 只能用前面已經算好的值：保證無環
    synth.add(z3.Distinct(*lout))

    def add_example(ex, tag):                             # 「這組輸入上，接線後的程式要算對」
        src = [z3.BitVecVal(v, W) for v in ex] + consts
        outs = [z3.BitVec(f"o{tag}_{k}", W) for k in range(len(components))]
        for k, op in enumerate(components):
            args = [z3.BitVec(f"a{tag}_{k}_{j}", W) for j in range(len(lin[k]))]
            synth.add(outs[k] == OPS[op][2](*args))
            for a, l in zip(args, lin[k]):                # 位置相同，值就相同
                for i, s in enumerate(src):
                    synth.add(z3.Implies(l == i, a == s))
                for k2 in range(len(components)):
                    synth.add(z3.Implies(l == lout[k2], a == outs[k2]))
            synth.add(z3.Implies(lout[k] == total - 1, outs[k] == spec(*src[:arity])))

    xs = [z3.BitVec(f"x{i}", W) for i in range(arity)]
    examples, t0 = [(0,) * arity], time.time()
    while True:
        add_example(examples[-1], len(examples))
        if synth.check() != z3.sat:
            print(f"  無解（{len(examples)} 組例子後），{time.time()-t0:.1f} 秒")
            return None
        m = synth.model()                                 # 讀出接線，還原成程式
        order = sorted(range(len(components)), key=lambda k: m[lout[k]].as_long())
        cvals = [m.eval(c, model_completion=True).as_long() for c in consts]
        names = [f"x{i}" for i in range(arity)] + [hex(v) for v in cvals]
        vals = xs + [z3.BitVecVal(v, W) for v in cvals]
        text = []
        for n, k in enumerate(order):
            idx = [m[l].as_long() for l in lin[k]]
            text.append(f"t{n} = {components[k]} " + ", ".join(names[i] for i in idx))
            vals.append(OPS[components[k]][2](*(vals[i] for i in idx)))
            names.append(f"t{n}")
        check = z3.Solver()                               # 驗證：對所有滿足前提的輸入都對嗎？
        check.add(pre(*xs), vals[-1] != spec(*xs))
        if check.check() == z3.unsat:
            print(f"  成功：{len(examples)} 組例子，{time.time()-t0:.1f} 秒")
            print("   ", "; ".join(text))
            return text
        cm = check.model()
        examples.append(tuple(cm.eval(x, model_completion=True).as_long() for x in xs))
        print(f"  候選 {'; '.join(text)}  反例 {[hex(v) for v in examples[-1]]}")

avg = lambda x, y: z3.Extract(W - 1, 0, z3.LShR(z3.ZeroExt(1, x) + z3.ZeroExt(1, y), 1))
sext8 = lambda x: z3.SignExt(W - 8, z3.Extract(7, 0, x))
print("無號平均，元件 {and, xor, shr1, add}"); synthesize(["and", "xor", "shr1", "add"], avg, 2)
print("無號平均，元件 {add, shr1}");           synthesize(["add", "shr1"], avg, 2)
print("8 位元符號擴充（前提 x < 256），元件 {xor, sub} 加兩個未知常數")
synthesize(["xor", "sub"], sext8, 1, pre=lambda x: z3.ULT(x, 256), n_const=2)
```

```
無號平均，元件 {and, xor, shr1, add}
  候選 t0 = and x1, x0; t1 = shr1 t0; t2 = add t1, t0; t3 = xor t0, t0  反例 ['0xffffffff', '0x80000003']
  候選 t0 = xor x0, x1; t1 = shr1 t0; t2 = add x1, t1; t3 = and t2, t2  反例 ['0x5ffd', '0x2083']
  候選 t0 = xor x0, x1; t1 = shr1 t0; t2 = add x1, t1; t3 = and x0, t2  反例 ['0x4', '0x7']
  成功：4 組例子，4.2 秒
    t0 = and x0, x1; t1 = xor x1, x0; t2 = shr1 t1; t3 = add t2, t0
無號平均，元件 {add, shr1}
  候選 t0 = add x1, x1; t1 = shr1 t0  反例 ['0xecb982c7', '0xa66c8163']
  無解（2 組例子後），0.1 秒
8 位元符號擴充（前提 x < 256），元件 {xor, sub} 加兩個未知常數
  候選 t0 = xor 0x862cbf5a, 0x102b9021; t1 = sub 0x862cbf5a, 0x862cbf5a  反例 ['0x80']
  成功：2 組例子，0.2 秒
    t0 = sub x0, 0x80; t1 = xor 0xffffff80, t0
```

三段輸出各說明一件事：

- **第一段**：三次被反例打回，第四次成功。整個 2^64 種輸入的空間，只用了 4 組例子。
- **第二段**：`{add, shr1}` 無解。這是**證明**：每個元件恰好用一次時，任何接線都做不到。
- **第三段**：求解器自己找出常數 `0x80` 與 `0xffffff80`。常見的手寫版是 `(x ^ 0x80) - 0x80`；它找到的是另一種接法 `(x − 0x80) ^ 0xffffff80`，同樣被證明正確。前提 `x < 256` 也很重要，拿掉它，規格就變了。

最後一點特別適合編譯器：前面的分析若已知 `x < 256`，就能用來解鎖更便宜的寫法。

## 第四步：隨機搜尋（STOKE 的想法）

STOKE（Schkufza、Sharma、Aiken，ASPLOS 2013）處理的是真正的 x86-64 機器碼。它放棄保證，改用 **MCMC（Markov chain Monte Carlo）**：隨機改一條指令，變好就接受，變差則以某個機率接受，才不會困在局部最佳解。

它的成本函式有兩個巧思：

- **錯多少，不是錯或對**。數輸出錯了幾個位元，讓搜尋感覺得到「更接近了」。
- **效能也是成本的一部分**。先跑只管正確性的合成階段，再跑同時顧速度的最佳化階段。

`mcmc.py` 是只有合成階段的玩具版，比較「錯幾個位元」（hamming）與「只分對錯」（strict）：

```python
import math, random, time, z3
from isa import W, M, OPS, signed, show, verify

NAMES = list(OPS)
def random_instr(rng, pos, arity):                       # pos 之前的值都能當運算元
    op = rng.choice(NAMES)
    return (op, *(rng.randrange(arity + pos) for _ in range(OPS[op][0])))

def run_tests(prog, tests):
    outs = []
    for t in tests:
        vals = list(t)
        for op, *args in prog:
            vals.append(OPS[op][1](*(vals[i] for i in args)))
        outs.append(vals[-1])
    return outs

def hamming(outs, want):                                 # 錯幾個 bit
    return sum(bin(a ^ b).count("1") for a, b in zip(outs, want))
def strict(outs, want):                                  # 每組測試只分對錯；乘 W 讓兩者的量級相同
    return sum(W for a, b in zip(outs, want) if a != b)

def search(spec_py, spec_z3, arity, length, distance, seed, beta, budget):
    rng = random.Random(seed)
    tests = [tuple(rng.getrandbits(W) for _ in range(arity)) for _ in range(8)]
    want = [spec_py(*t) & M for t in tests]
    prog = [random_instr(rng, i, arity) for i in range(length)]
    cost = distance(run_tests(prog, tests), want)
    for step in range(1, budget + 1):
        i = rng.randrange(length)                        # 提案：重抽一條指令，或只換一個運算元
        new = list(prog)
        if rng.random() < 0.5:
            new[i] = random_instr(rng, i, arity)
        else:
            ins = list(new[i]); ins[rng.randrange(1, len(ins))] = rng.randrange(arity + i)
            new[i] = tuple(ins)
        c = distance(run_tests(new, tests), want)
        if c <= cost or rng.random() < math.exp(-beta * (c - cost)):   # Metropolis 接受準則
            prog, cost = new, c
        if cost == 0:
            cex = verify(prog, spec_z3, arity)
            if cex is None:
                return step, prog
            tests.append(cex); want.append(spec_py(*cex) & M)
            cost = distance(run_tests(prog, tests), want)
    return None, prog

avg_py = lambda x, y: (x + y) >> 1
avg_z3 = lambda x, y: z3.Extract(W - 1, 0, z3.LShR(z3.ZeroExt(1, x) + z3.ZeroExt(1, y), 1))
abs_py = lambda x: abs(signed(x))
abs_z3 = lambda x: z3.If(x < 0, -x, x)
if __name__ == "__main__":
    BUDGET = 60_000
    for title, spec in [("無號平均，4 條指令", (avg_py, avg_z3, 2, 4)), ("abs，3 條指令", (abs_py, abs_z3, 1, 3))]:
        for label, dist in [("hamming", hamming), ("strict", strict)]:
            t0 = time.time()
            res = [search(*spec, dist, seed, 0.05, BUDGET) for seed in range(6)]
            print(f"{title} {label:8} 找到解的提案數: {[r[0] for r in res]}  {time.time()-t0:.0f} 秒")
        ok = [p for s, p in res if s]
        if ok: show(ok[0], "xy"[:spec[2]])
```

```
無號平均，4 條指令 hamming  找到解的提案數: [None, None, None, None, None, None]  25 秒
無號平均，4 條指令 strict   找到解的提案數: [None, None, None, None, None, None]  22 秒
abs，3 條指令 hamming  找到解的提案數: [937, 679, 500, 932, 567, 1399]  1 秒
abs，3 條指令 strict   找到解的提案數: [295, 14919, 9367, 2707, 563, 5951]  2 秒
    t0 = sar31 x
    t1 = xor x, t0
    t2 = sub t1, t0
```

`None` 表示六萬次提案內沒找到。老實解讀這份結果：

- `abs`：兩種成本都找得到。hamming 的六次都在 1400 次提案以內，strict 最差要 14919 次，波動大得多。strict 也有運氣好的時候（295 次），所以只跑一個 seed 會得到錯誤結論。
- 無號平均：**全部失敗**。我把 beta 換成 0.02、0.1、0.2、0.5 各跑四個 seed、每次四萬次提案，也都失敗。窮舉只試了約 29 萬個候選就解決了同一題。

所以在 4 條指令這種規模，窮舉完勝。隨機搜尋的舞台是窮舉根本到不了的長度。STOKE 論文的代表案例是 OpenSSL 的 Montgomery 乘法核心，從 `llvm -O0` 的輸出開始，找到比 `gcc -O3` 短 16 行、快 1.6 倍的版本。那需要每秒大量的提案、真正的 x86 執行，與精心設計的成本函式。我的玩具版連提案分佈都不對稱（不同元數的指令被抽中的機率不同），嚴格來說不是標準的 Metropolis 取樣，只保留了爬山的精神。

## 真實系統

### Souper：在 LLVM IR 上找漏掉的規則

Souper（Sasnauskas 等，2017）從 LLVM IR 抽出純整數運算的片段，轉成 SMT，用 CEGIS 找更便宜的等價式。它還會收集**路徑條件**，也就是分支已經告訴我們的事實。

它有兩種用法：

- **當顧問**：列出 LLVM 漏掉的最佳化，由人類一般化後寫進 InstCombine。論文說 LLVM 與 Microsoft 的編譯器都收了這樣的建議。
- **當 pass**：直接改寫。論文報告用它編譯出的 Clang 小了 4.4%，但也慢了約 2%，作者坦言還不知道原因。這是很好的提醒：**指令少不等於跑得快**。

現況：Souper 的 GitHub repo 已在 2025 年 10 月 30 日封存為唯讀。它要從原始碼建置自己的 LLVM 與相依套件，本課沒有嘗試安裝，所以沒有實測輸出。後繼研究仍在進行，例如針對 SIMD 的 Minotaur 就用 Alive2 來驗證改寫。

STOKE 的 README 也寫明目前沒有人積極維護，建議用 Docker，原生建置指定 gcc 4.9 與 Ubuntu 14.04／16.04。我們的環境沒有 root，WSL 裡也沒有可用的 Docker，因此同樣未實測。

### 我們找到的，clang 已經知道了嗎？

```c
int signum(int x) { return (x > 0) - (x < 0); }
int my_abs(int x) { return x < 0 ? -x : x; }
unsigned avg(unsigned x, unsigned y) { return ((unsigned long)x + y) >> 1; }
unsigned long avg64(unsigned long x, unsigned long y) { return ((unsigned __int128)x + y) >> 1; }
```

`clang -O2 -S -masm=intel trick.c` 的 `avg64`：

```asm
	mov	rax, rsi
	and	rax, rdi
	xor	rsi, rdi
	shr	rsi
	add	rax, rsi
	ret
```

正是我們搜尋出來的那個 trick，由別人寫成規則放進去了。但 32 位元的 `avg` 不一樣，clang 直接用 64 位元暫存器相加再右移：

```asm
	mov	ecx, edi
	mov	eax, esi
	add	rax, rcx
	shr	rax
	ret
```

少一條運算，因為它的指令集比我們的大。**「最短」永遠是相對於你給的指令集**。`abs` 也一樣，clang 用了 `neg` 加 `cmovs`，我們的小指令集裡沒有條件搬移。

## 對比與取捨

| 方案 | 保證 | 規模 | 常數 | 代表 |
|---|---|---|---|---|
| 窮舉 | 在指令集與長度內最短 | Massalin 當年約 12–13 條 | 只能給一小組 | Massalin、GNU superopt |
| 事先窮舉存成資料庫 | 查表很快 | 短序列 | 以符號常數處理 | Bansal 與 Aiken（ASPLOS 2006） |
| MCMC | 無；輸出仍可驗證 | 較長的無迴圈片段 | 隨機抽 | STOKE |
| SMT 合成 | 相對於給定元件 | 元件一多就變慢 | 求解器直接算出 | Brahma、Souper |
| Equality saturation | 相對於規則集 | 較大的運算式 | 靠規則與分析 | egg |

**為什麼不直接放進 `-O2`？** 太慢，而且多數程式碼不是熱點。論文裡 Souper 首次編譯常比一般最佳化編譯慢 5 到 25 倍，靠快取才降下來。比較務實的分工是**離線搜尋、線上查規則**：機器找出規則，人審查並一般化，編譯器用樣式比對套用。

## 踩雷集錦

1. **「測試都過了就是對的」**：前面的表格裡，668 個通過測試的候選只有 2 個正確。測試只能淘汰，不能證明。
2. **「z3 說等價就沒事」**：它證明的是**你寫的模型**等價。`shl` 的位移量超過寬度、LLVM 的 poison、暫存器旗標，模型沒寫就沒檢查。LLVM IR 的情況見 [Ch 36](./36-translation-validation.md)。
3. **把 `unknown` 當成 `unsat`**：求解器逾時會回傳 `unknown`。`verify` 裡的 `assert` 就是在防這件事。
4. **不健全的剪枝**：搜尋照樣會給出正確的程式，只是不再保證最短，而且你不會察覺。
5. **指令數當效能**：`div` 和 `add` 都是一條指令，延遲卻差很多。成本模型決定你找到什麼，和 [Ch 23](./23-phase-ordering.md) 的教訓一樣。
6. **先求值再截斷**：Python 整數不會溢位，忘了 `& M` 就等於在另一種語意裡搜尋。

## 進階：再往深一層

- **從例子到規則**：superoptimizer 找到的是 `x & 7` 這種具體片段。要變成有用的規則，得一般化成「對所有 2^k − 1」，並推出前提。這一步目前仍常靠人工，也是活躍的研究方向。
- **迴圈與記憶體**：本章只處理直線、純暫存器的程式。Massalin 就指出指標會讓狀態空間暴增；迴圈則需要找不變量才能證明。
- **資安角度**：同一套技術可以拿來**反混淆**。混淆器把 `x + y` 寫成一長串混合布林與算術的式子，合成器則找回最短的等價式。[Ch 39](./39-reversing-optimized-binaries.md) 處理還原最佳化過的程式碼，是相近的問題。

## 動手練習

1. 從 `OPS` 拿掉 `sar31`，重跑 `abs`。最短變成幾條？候選數比原本多了幾倍？先猜再跑。
2. 在 `cegis.py` 用 `{sar31, xor, sub}` 合成 `abs`。需要幾組反例？
3. 故意把 `isa.py` 裡 `shr1` 的 z3 版寫成 `a >> 1`，重跑無號平均。搜尋器會停不下來（請自己設逾時），解釋為什麼「反例」加進測試後，同一個候選又通過了。
4. 讓 `verify` 在 8 位元下執行，統計 `abs` 的候選有多少「8 位元等價、32 位元不等價」。

## 本章重點整理

- Superoptimizer = 搜尋 + 等價證明；反例回饋讓測試越來越準。
- 窮舉給最短保證，CEGIS 能算出常數，MCMC 用保證換取規模。
- 實務上多半離線使用，把發現變成編譯器的規則。

## 自我檢核

- [ ] 不看筆記，說明「證明對所有輸入相等」為什麼要改問「是否存在不同的輸入」。
- [ ] 舉一個健全與一個不健全的剪枝，說明後者會造成什麼看不見的後果。
- [ ] 你想找「除以常數 10」的快速寫法，會選哪一條路線？為什麼？
- [ ] 面試官問「STOKE 沒有保證，為什麼還有人用？」，你怎麼回答？

## 延伸閱讀

### 論文

- **[Superoptimizer: A Look at the Smallest Program](https://web.stanford.edu/class/cs343/resources/superoptimizer.pdf)** — Massalin，ASPLOS（1987）
  - **讀哪裡**：整篇只有五頁。先看 Section 2 的 `signum`，再看 Section 3 的機率測試；附錄收了更多找到的程式。
  - **前提知識**：進位旗標與二補數。68020 的指令邊讀邊猜即可。
- **[Stochastic Superoptimization](https://theory.stanford.edu/~aiken/publications/papers/asplos13.pdf)** — Schkufza、Sharma、Aiken，ASPLOS（2013）
  - **讀哪裡**：Section 3–4 的成本函式與兩階段搜尋，特別是比較嚴格與改良成本函式的圖，可對照本章的 hamming 與 strict。
  - **前提知識**：基本機率；看得懂 x86-64 組語。
- **[Synthesis of Loop-free Programs](https://susmitjha.github.io/papers/pldi11.pdf)** — Gulwani、Jha、Tiwari、Venkatesan，PLDI（2011）
  - **讀哪裡**：說明位置變數編碼與 CEGIS 迴圈的段落，本章的 `cegis.py` 是它的精簡版。
  - **前提知識**：知道 SMT 的 sat／unsat。
- **[Souper: A Synthesizing Superoptimizer](https://arxiv.org/abs/1711.04422)** — Sasnauskas 等（2017）
  - **讀哪裡**：Section 1–2，看它如何從控制流收集事實；結果部分也誠實記錄了變慢的情況。
  - **前提知識**：LLVM IR（[Ch 3](./03-llvm-ir.md)）。

### 部落格

- **[Synthesizing Constants](https://blog.regehr.org/archives/1636)** — John Regehr
  - **讀哪裡**：整篇。作者是 Souper 的主要開發者之一，專談本章「常數不能窮舉」這個難題的各種解法。
  - **前提知識**：讀完本章的 CEGIS 一節。

搜尋能找到好程式，代價是時間。另一種思路是不在編譯時搜尋，而是事先從大量編譯經驗裡學會怎麼決定。

→ [Ch 27 用機器學習做最佳化決策：MLGO](./27-mlgo.md)

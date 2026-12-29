# Final Project：小語言的最佳化 JIT

> **目標**：從零寫出一個會動的最佳化 JIT：直譯器收集回饋、建 SSA、做 SCCP/GVN/範圍分析/e-graph、產生 x86-64 機器碼、投機失敗時 deopt 回直譯器，最後用差分 fuzzing 證明它（到目前為止）沒有算錯。

> **環境**：Python 3.10、`z3-solver`（課程 venv）、Linux x86-64（WSL2 Ubuntu 22.04）。先執行 `source ~/advopt/env.sh`。機器碼部分只支援 x86-64 的 System V 呼叫慣例；其他平台要改 `x64.py`。

## 背景與動機

[練習 D](./practice-d-mini-jit.md) 做過一個有 guard 與 deopt 的小 JIT。那個版本讓你看懂機制，這個版本讓你面對**機制之間的互相干擾**：SCCP 刪掉的分支讓範圍分析更準，範圍分析拿掉的 guard 讓 e-graph 有東西可改，而每一次改寫都可能讓 deopt 還原出錯的狀態。

真實 JIT 的 bug 大多長在這些接縫上。本專案的參考解答也不例外：第一版有一個真的 miscompile，是 fuzzer 找出來的，後面會完整交代。

## 任務規格

### 語言

語法借用 Python（所以可以用 `ast` 模組當前端），語意自己定義：

- 值：`int`（64 位元有號）、`float`（IEEE 754 double）、陣列。陣列元素可以是 `int` 或 `float`，長度固定。
- `+ - *`：兩個 `int` 的結果裝得下 int64 就是 `int`，**否則改用 `float` 重算**。只要有一邊是 `float`，結果就是 `float`。
- `/`：一律 `float`；除以零是錯誤 `zero`。
- `%`：只收 `int`，向下取整（`-7 % 3 == 2`）。`& | ^ << >>`：只收 `int`，移位量取低 6 位元，左移丟掉溢位的位元。
- 比較結果是 `int` 的 0 或 1。陣列越界是錯誤 `index`；**負索引也是越界**。型別不合是錯誤 `type`。
- 敘述：賦值、`a[i] = v`、`while`、`if/else`、`return`。函式可以互相呼叫，不能遞迴。

「溢位就換型別」是故意的。它讓 `x + 1` 的結果型別無法在編譯期決定，逼你做真正的投機。JavaScript 引擎對小整數的處理是同一類問題。

### 系統

```
原始碼 ──ast──> 位元組碼 ──> 直譯器 ──(熱了)──> 建 SSA ──> SCCP ─> GVN ─> 範圍分析
                   ^            │ 型別回饋                                     │
                   │            v                                              v
                   └── deopt：還原 frame，回到某個 pc <── 機器碼 <── DCE <── e-graph
```

### 限制

- 不可用 LLVM、Cranelift 或任何組譯器函式庫；機器碼要自己編。
- 可執行記憶體必須遵守 W^X：任何時刻都不存在可寫又可執行的頁。
- 直譯器是**唯一的語意標準**。JIT 與它不同，就是 JIT 錯。

## 期望輸出範例

正常、溢位、換型別、邊界值，對同一個 `return a[0] * x + 1` 連續呼叫：

```python
from jit import *

e = Engine('def main(a, x):\n    return a[0] * x + 1', hot=2)      # hot：第幾次進入時編譯
for a0, x in [(3, 4), (3, 4), (3, 4), (3, 2**62), (1.5, 4), (3, 0)]:
    print(f'{a0} * {x} + 1 = {e.run(Arr([a0]), x)!r:24} {dict(e.stats)}')
```

```
3 * 4 + 1 = 13                       {}
3 * 4 + 1 = 13                       {'compile': 1, 'enter': 1, 'ret': 1}
3 * 4 + 1 = 13                       {'compile': 1, 'enter': 2, 'ret': 2}
3 * 4611686018427387904 + 1 = 1.3835058055282164e+19   {'compile': 1, 'enter': 3, 'ret': 2, 'deopt': 1}
1.5 * 4 + 1 = 7.0                      {'compile': 1, 'enter': 4, 'ret': 2, 'deopt': 2}
3 * 0 + 1 = 1                        {'compile': 1, 'enter': 5, 'ret': 3, 'deopt': 2}
```

第 2 次呼叫開始進機器碼；第 4 次乘法溢位、第 5 次陣列元素是 `float`，都 deopt，但答案仍然正確。

## 實作里程碑與驗收條件

每個階段都能獨立驗收。**不要跳過 M7**：先寫 fuzzer 再寫最佳化會更輕鬆。

| 階段 | 做什麼 | 驗收 | 用到 |
|---|---|---|---|
| M1 | 位元組碼、直譯器、load 的型別回饋 | 能跑含迴圈與函式呼叫的程式 | [Ch 28](./28-jit-tiered-compilation.md)、[29](./29-hidden-class-inline-cache.md)、[18](./18-inlining-cost-model.md) |
| M2 | 活躍分析、pruned SSA、frame state | 迴圈開頭只有活著的變數有 phi | [Ch 4](./04-cfg-dominance-ssa.md)、[5](./05-dataflow-analysis.md) |
| M3 | SCCP、GVN、DCE | 常數分支被剪掉；重複的 guard 合併 | [Ch 6](./06-scalar-optimizations.md)、[7](./07-alias-analysis.md) |
| M4 | 範圍分析，刪溢位與邊界檢查 | `while i < len(a)` 內沒有邊界檢查 | [Ch 10](./10-loop-canonical-scev.md)、[33](./33-range-analysis-bce.md) |
| M5 | e-graph 改寫，規則用 z3 證明 | `(i & 255) * 8 + (i & 255) * 8` 變成一次左移 | [Ch 24](./24-egraph.md)、[25](./25-equality-saturation.md)、[36](./36-translation-validation.md) |
| M6 | x86-64、guard、deopt、OSR、W^X | 上面的六行輸出 | [Ch 30](./30-speculation-deopt.md)、[38](./38-optimization-vs-security.md) |
| M7 | 差分 fuzzing、縮小、突變測試 | 3000 個程式零不一致；埋的錯抓得到 | [Ch 34](./34-miscompile-anatomy.md)、[35](./35-compiler-fuzzing.md)、[37](./37-jit-vulnerabilities.md) |

## 關鍵設計決策

動手前先想清楚這幾件事。它們決定整個系統好不好寫。

**1. 投機寫在運算裡，不寫在型別裡。** 每個 SSA 值的型別固定是 `i`、`f` 或 `a`。`int + int` 產生 `addo`（checked add）：假設不溢位，溢位就 deopt。所以 `addo` 之後的程式可以放心當它是 `int`。陣列元素用 `chktag` 檢查記憶體裡的型別標籤。

**2. 每個 guard 帶一份 frame state。** 內容是「回到哪個 pc」與「每個活著的格子由哪個 SSA 值還原」。guard 都放在副作用**之前**，所以 deopt 後從同一條位元組碼重新執行即可。frame state 也是使用者：改寫 IR 時忘了更新它，平常看不出來，deopt 時才爆炸。

**3. 函式呼叫在前端就展開。** 這樣 deopt 永遠只還原一個 frame。代價是不支援遞迴、程式碼會膨脹。真實引擎在 IR 層 inline，deopt 時要重建多個 frame。

**4. 函式進入與 OSR 是同一件事。** 編譯單位是「從某個 pc 開始、活著的格子是這些型別」。pc 0 是函式進入，其他 pc 是迴圈開頭。快取的鍵是 `(pc, 型別字串)`。

**5. e-graph 只看沒有 guard 的運算。** `add` 是環繞算術，`(a + b) - b = a` 永遠成立。`addo` 不是：溢位時直譯器會得到 `float`。所以順序必須是「範圍分析先證明不溢位、把 `addo` 降級成 `add`，e-graph 才能碰它」。這條界線寫錯，就是下面突變測試的第一個 bug。

**6. 每個 SSA 值固定住在 frame buffer 的一格。** 不做暫存器分配，每個運算都從記憶體讀、寫回記憶體。機器碼因此慢好幾倍，但 deopt 時所有值都在已知位置。暫存器分配屬於 [compiler_backend](../compiler_backend/README.md)，這裡列為延伸挑戰。

## 如果你卡住了

1. **deopt 後結果錯**：印出 frame state，檢查格子編號。最常見的錯是只還原「被改過的」變數，漏掉活著但沒改的。
2. **兩個變數在迴圈裡互換後值相同**：phi 是平行複製。先把來源全部讀出來，再寫目的地。
3. **範圍分析不停止**：迴圈變數每輪加一，要走 2^63 輪。用 widening，幾輪後直接跳到極值，再用分支條件收窄。
4. **機器碼直接 segfault**：先把 `bytes(code.b)` 寫到檔案，用 `objdump -D -b binary -m i386:x86-64` 看反組譯，九成是 ModRM 或跳躍位移算錯。
5. **`x % -1` 讓行程死掉**：`idiv` 遇到 `INT64_MIN / -1` 會觸發 #DE 例外，Linux 送出 SIGFPE。

## 完整參考解答

**寫完再看！** 解答分成七個檔案，放同一個目錄。每個檔案都對應里程碑，可以一次只看一個。

<details>
<summary>M1：lang.py（語意、前端、活躍分析，146 行）</summary>

```python
"""lang.py：語言語意、前端（AST -> 位元組碼）、活躍分析。語法借用 Python 的 ast 模組。"""
import ast, ctypes, operator as O, struct

MIN, MAX = -2**63, 2**63 - 1
class LangError(Exception): pass

def wrap(x): return (x + 2**63) % 2**64 - 2**63
def f2i(f): return struct.unpack('<q', struct.pack('<d', f))[0]
def i2f(i): return struct.unpack('<d', struct.pack('<q', i))[0]
def kind(v): return {int: 'i', float: 'f', Arr: 'a'}[type(v)]

class Arr:
    """記憶體佈局：[長度, tag0, val0, tag1, val1, ...]，每格 8 bytes；tag 0=int 1=float。"""
    def __init__(s, xs):
        s.n = len(xs)
        s.buf = (ctypes.c_int64 * (1 + 2 * s.n))(s.n)
        for i, x in enumerate(xs): s.set(i, x)
    def check(s, i):
        if kind(i) != 'i': raise LangError('type')
        if not 0 <= i < s.n: raise LangError('index')
    def get(s, i):
        s.check(i)
        tag, raw = s.buf[1 + 2 * i], s.buf[2 + 2 * i]
        return i2f(raw) if tag else raw
    def set(s, i, v):
        s.check(i)
        if kind(v) == 'a': raise LangError('type')
        s.buf[1 + 2 * i], s.buf[2 + 2 * i] = (1, f2i(v)) if kind(v) == 'f' else (0, v)

ARITH = {'add': O.add, 'sub': O.sub, 'mul': O.mul}
CMP = {'lt': O.lt, 'le': O.le, 'eq': O.eq, 'ne': O.ne}
BITS = {'and': O.and_, 'or': O.or_, 'xor': O.xor,
        'shl': lambda a, b: wrap(a << (b & 63)), 'shr': lambda a, b: a >> (b & 63)}

def binop(op, a, b):
    """整個語言的算術語意都在這裡；JIT 的每一條改寫都要和它一致。"""
    ks = kind(a) + kind(b)
    if 'a' in ks: raise LangError('type')
    if op in BITS or op == 'mod':
        if ks != 'ii': raise LangError('type')
        if op == 'mod' and b == 0: raise LangError('zero')
        return a % b if op == 'mod' else BITS[op](a, b)
    if ks == 'ii' and op != 'div':
        if op in CMP: return int(CMP[op](a, b))
        r = ARITH[op](a, b)
        if MIN <= r <= MAX: return r          # 裝得下 int64 就是 int，否則往下改用 float 重算
    a, b = float(a), float(b)
    if op == 'div':
        if b == 0: raise LangError('zero')
        return a / b
    return int(CMP[op](a, b)) if op in CMP else ARITH[op](a, b)

AST_OP = {ast.Add: 'add', ast.Sub: 'sub', ast.Mult: 'mul', ast.Div: 'div', ast.Mod: 'mod',
          ast.BitAnd: 'and', ast.BitOr: 'or', ast.BitXor: 'xor', ast.LShift: 'shl', ast.RShift: 'shr',
          ast.Lt: 'lt', ast.LtE: 'le', ast.Eq: 'eq', ast.NotEq: 'ne', ast.Gt: 'lt', ast.GtE: 'le'}

class Fn:
    """暫存器式位元組碼。指令：const d v / mov d a / bin op d a b / len d a / load d a i /
    store a i v / jmp t / jz a t / ret a，運算元都是 frame 的格子編號。"""
    def __init__(s, src, entry):
        s.fns = {f.name: f for f in ast.parse(src).body}
        s.code, s.nslot = [], 0
        top = s.fns[entry]
        s.nparam = len(top.args.args)
        s.inline(top, [s.new() for _ in top.args.args], None, ())
        s.live = s.liveness()
        if s.live[0] >> s.nparam: raise LangError('可能讀到未初始化的變數')
    def new(s): s.nslot += 1; return s.nslot - 1
    def emit(s, *ins): s.code.append(ins); return len(s.code) - 1
    def inline(s, f, args, dst, stack):
        """呼叫一律在前端展開，所以 deopt 永遠只還原一個 frame。"""
        if f.name in stack: raise LangError('不支援遞迴')
        ctx = ({a.arg: v for a, v in zip(f.args.args, args)}, dst, [], stack + (f.name,))
        s.block(f.body, ctx)
        s.ret(s.const(0), ctx)
        for p in ctx[2]: s.code[p] = ('jmp', len(s.code))
    def ret(s, v, ctx):
        if ctx[1] is None: s.emit('ret', v)
        else: s.emit('mov', ctx[1], v); ctx[2].append(s.emit('jmp', None))
    def const(s, v): d = s.new(); s.emit('const', d, v); return d
    def block(s, body, ctx):
        for st in body: s.stmt(st, ctx)
    def test(s, e, ctx):
        v = s.expr(e, ctx)
        if not isinstance(e, ast.Compare): v = s.bin('ne', v, s.const(0))
        return s.emit('jz', v, None)
    def patch(s, p): s.code[p] = s.code[p][:-1] + (len(s.code),)
    def stmt(s, st, ctx):
        if isinstance(st, ast.Return): s.ret(s.expr(st.value, ctx), ctx)
        elif isinstance(st, ast.AugAssign):
            s.assign(st.target, s.bin(AST_OP[type(st.op)], s.expr(st.target, ctx), s.expr(st.value, ctx)), ctx)
        elif isinstance(st, ast.Assign): s.assign(st.targets[0], s.expr(st.value, ctx), ctx)
        elif isinstance(st, ast.While):
            top = len(s.code); p = s.test(st.test, ctx)
            s.block(st.body, ctx); s.emit('jmp', top); s.patch(p)
        elif isinstance(st, ast.If):
            p = s.test(st.test, ctx); s.block(st.body, ctx)
            q = s.emit('jmp', None); s.patch(p); s.block(st.orelse, ctx); s.patch(q)
        else: raise LangError(f'不支援 {type(st).__name__}')
    def assign(s, t, v, ctx):
        if isinstance(t, ast.Subscript): s.emit('store', s.expr(t.value, ctx), s.expr(t.slice, ctx), v)
        else: s.emit('mov', ctx[0].setdefault(t.id, None) or s.name(t.id, ctx), v)
    def name(s, n, ctx): ctx[0][n] = s.new(); return ctx[0][n]
    def bin(s, op, a, b): d = s.new(); s.emit('bin', op, d, a, b); return d
    def expr(s, e, ctx):
        if isinstance(e, ast.Constant): return s.const(e.value)
        if isinstance(e, ast.Name):
            if ctx[0].get(e.id) is None: raise LangError(f'未定義 {e.id}')
            return ctx[0][e.id]
        if isinstance(e, ast.UnaryOp):                       # 只有負號；-3 直接折成常數
            if isinstance(e.operand, ast.Constant): return s.const(-e.operand.value)
            return s.bin('sub', s.const(0), s.expr(e.operand, ctx))
        if isinstance(e, ast.BinOp): return s.bin(AST_OP[type(e.op)], s.expr(e.left, ctx), s.expr(e.right, ctx))
        if isinstance(e, ast.Compare):
            a, b, op = s.expr(e.left, ctx), s.expr(e.comparators[0], ctx), type(e.ops[0])
            return s.bin(AST_OP[op], *((b, a) if op in (ast.Gt, ast.GtE) else (a, b)))
        d = None
        if isinstance(e, ast.Subscript): a, i = s.expr(e.value, ctx), s.expr(e.slice, ctx); d = s.new(); s.emit('load', d, a, i)
        elif isinstance(e, ast.Call):
            args = [s.expr(x, ctx) for x in e.args]; d = s.new()
            if e.func.id == 'len': s.emit('len', d, args[0])
            else:
                own = [s.new() for _ in args]                # callee 改自己的參數不能影響 caller
                for o, a in zip(own, args): s.emit('mov', o, a)
                s.inline(s.fns[e.func.id], own, d, ctx[3])
        return d
    def succs(s, pc):
        op, *r = s.code[pc]
        return [] if op == 'ret' else [r[0]] if op == 'jmp' else [pc + 1, r[1]] if op == 'jz' else [pc + 1]
    def liveness(s):
        """逆向資料流；集合用整數的位元表示。live[pc] 是執行 pc 之前還會被讀到的格子。"""
        live, changed = [0] * (len(s.code) + 1), True
        while changed:
            changed = False
            for pc in range(len(s.code) - 1, -1, -1):
                op, *r = s.code[pc]
                d, use = {'const': (r[0], ()), 'bin': (r[1:2] or [None], r[2:]), 'store': (None, r), 'jmp': (None, ()),
                          'jz': (None, r[:1]), 'ret': (None, r)}.get(op, (r[0], r[1:]))
                d = d[0] if isinstance(d, list) else d
                out = 0
                for t in s.succs(pc): out |= live[t]
                if d is not None: out &= ~(1 << d)
                for u in use: out |= 1 << u
                changed |= out != live[pc]; live[pc] = out
        return live
    def live_slots(s, pc): return [i for i in range(s.nslot) if s.live[pc] >> i & 1]
```

</details>

<details>
<summary>M2：ir.py（SSA 建構與型別投機，155 行）</summary>

```python
"""ir.py：SSA IR、從位元組碼建圖（含型別投機）、支配樹、列印。"""
from lang import *

class Bail(Exception): pass              # 放棄編譯，留在直譯器
class Trap(Exception): pass              # 這條路徑必定離開 JIT

class V:
    n = 0
    def __init__(s, op, args=(), ty=None, imm=None, fs=None):
        s.op, s.args, s.ty, s.imm, s.fs = op, list(args), ty, imm, fs
        V.n += 1; s.id = V.n
class B:
    def __init__(s, id): s.id, s.ins, s.preds, s.term = id, [], [], None
    def succs(s): return [x for x in s.term[1:] if isinstance(x, B)]
class Graph:
    def __init__(s, blocks, nparam): s.blocks, s.nparam = blocks, nparam
    def rewrite(s, m):
        """把所有用到 m 的 key 的地方換成對應的值，包含 frame state 與終結指令。"""
        def r(v):
            while v in m: v = m[v]
            return v
        for b in s.blocks:
            b.ins = [v for v in b.ins if v not in m]
            for v in b.ins:
                v.args = [r(a) for a in v.args]
                if v.fs: v.fs = (v.fs[0], {k: r(x) for k, x in v.fs[1].items()})
            if b.term[0] == 'trap': b.term = ('trap', (b.term[1][0], {k: r(x) for k, x in b.term[1][1].items()}))
            else: b.term = tuple(r(x) if isinstance(x, V) else x for x in b.term)
    def trivial_phis(s):
        while True:
            m = {}
            for b in s.blocks:
                for v in b.ins:
                    if v.op == 'phi' and len(o := {a for a in v.args if a is not v}) == 1: m[v] = o.pop(); break
                if m: break
            if not m: return
            s.rewrite(m)
    def idom(s):
        """Cooper-Harvey-Kennedy：blocks 依 RPO 排列，反覆求交集直到不動點。"""
        num, dom = {b: i for i, b in enumerate(s.blocks)}, {s.blocks[0]: s.blocks[0]}
        def meet(a, b):
            while a is not b:
                while num[a] > num[b]: a = dom[a]
                while num[b] > num[a]: b = dom[b]
            return a
        changed = True
        while changed:
            changed = False
            for b in s.blocks[1:]:
                ps = [p for p in b.preds if p in dom]; d = ps[0]
                for p in ps[1:]: d = meet(d, p)
                if dom.get(b) is not d: dom[b] = d; changed = True
        return dom
    def show(s):
        name = {}
        def n(v): return repr(v.imm) if v.op == 'const' else f'v{name.setdefault(v, len(name))}'
        for b in s.blocks:
            print(f'b{b.id}:' + (f'   <- {" ".join(f"b{p.id}" for p in b.preds)}' if b.preds else ''))
            for v in b.ins:
                if v.op == 'const': continue
                extra = ([f'#{v.imm}'] if v.imm is not None else []) + ([f'deopt@{v.fs[0]}'] if v.fs else [])
                print('   ', (f'{n(v)}:{v.ty} = ' if v.ty else '') + ' '.join([v.op, *map(n, v.args), *extra]))
            print('   ', *[f'b{x.id}' if isinstance(x, B) else n(x) if isinstance(x, V) else
                           f'deopt@{x[0]}' if isinstance(x, tuple) else x for x in b.term])

def build(fn, pc0, kinds, fb):
    """從 pc0 開始編譯；kinds[slot] 是進入時觀察到的型別，fb[pc] 是 load 看過的元素型別。"""
    leaders = {pc0}
    for pc, ins in enumerate(fn.code):
        if ins[0] in ('jmp', 'jz', 'ret'): leaders |= {pc + 1, *fn.succs(pc)}
    def last(pc):
        while fn.code[pc][0] not in ('jmp', 'jz', 'ret') and pc + 1 not in leaders: pc += 1
        return pc
    order, seen = [], set()
    def dfs(ld):
        seen.add(ld)
        for t in fn.succs(last(ld)):
            if t not in seen: dfs(t)
        order.append(ld)
    dfs(pc0); order.reverse()
    pos = {ld: i for i, ld in enumerate(order)}
    header = {t for ld in order for t in fn.succs(last(ld)) if pos[t] <= pos[ld]}
    entry, done, inc = B(0), {}, {ld: [] for ld in order}
    env0 = {sl: V('param', ty=kinds[sl], imm=i) for i, sl in enumerate(fn.live_slots(pc0))}
    entry.ins = list(env0.values()); blocks = [entry]

    def edge(src, env, t):
        if t not in done: inc[t].append((src, env)); return
        h, phis = done[t]; h.preds.append(src)               # 回邊：補上 phi 的運算元
        for sl, p in phis.items():
            if env[sl].ty != p.ty: raise Bail('迴圈變數型別不穩定')
            p.args.append(env[sl])
    edge(entry, env0, pc0)
    for ld in order:
        if not inc[ld]: continue                             # 前面都 trap 了，走不到
        b = B(len(blocks)); blocks.append(b); b.preds = [p for p, _ in inc[ld]]
        env = {}
        for sl in fn.live_slots(ld):                         # 只替活著的格子放 phi（pruned SSA）
            vs = [e[sl] for _, e in inc[ld]]
            if len({v.ty for v in vs}) > 1: raise Bail('匯合點型別不同')
            env[sl] = V('phi', vs, vs[0].ty); b.ins.append(env[sl])
        done[ld] = (b, dict(env))
        for t in inc[ld]:
            if t[0].term is None: t[0].term = ('jmp', b)
        def put(*a, **k): v = V(*a, **k); b.ins.append(v); return v
        pc, end = ld, last(ld)
        while True:
            op, *r = fn.code[pc]
            fs = (pc, {sl: env[sl] for sl in fn.live_slots(pc)})
            try:
                if op == 'const': env[r[0]] = put('const', ty=kind(r[1]), imm=r[1])
                elif op == 'mov': env[r[0]] = env[r[1]]
                elif op == 'bin': env[r[1]] = build_bin(put, r[0], env[r[2]], env[r[3]], fs)
                elif op == 'ret': b.term = ('ret', env[r[0]])
                elif op == 'jmp': b.term = ('jmp', r[0]); edge(b, env, r[0])
                elif op == 'jz':
                    b.term = ('br', env[r[0]], pc + 1, r[1]); edge(b, env, pc + 1); edge(b, env, r[1])
                else:
                    a = env[r[1] if op != 'store' else r[0]]
                    if a.ty != 'a': raise Trap
                    n = put('len', [a], 'i')
                    if op == 'len': env[r[0]] = n
                    else:
                        i = env[r[2] if op == 'load' else r[1]]
                        if i.ty != 'i': raise Trap
                        put('chkidx', [i, n], fs=fs)
                        if op == 'store':
                            if env[r[2]].ty == 'a': raise Trap
                            put('store', [a, i, env[r[2]]])
                        else:
                            if pc not in fb: raise Trap      # 直譯器沒跑過這裡，不猜
                            if len(fb[pc]) > 1: raise Bail('元素型別不單一')
                            ty = min(fb[pc])
                            put('chktag', [a, i], imm=int(ty == 'f'), fs=fs)
                            env[r[0]] = put('load', [a, i], ty)
            except Trap: b.term = ('trap', fs)
            if pc == end or b.term: break
            pc += 1
        if b.term is None: b.term = ('jmp', pc + 1); edge(b, env, pc + 1)
    for b in blocks:                                         # 終結指令裡的 pc 換成 block 物件
        if b.term[0] in ('jmp', 'br'):
            b.term = tuple(done[x][0] if isinstance(x, int) else x for x in b.term)
    g = Graph(blocks, len(env0)); g.trivial_phis()
    return g

def build_bin(put, op, a, b, fs):
    if 'a' in a.ty + b.ty: raise Trap
    if op in BITS or op == 'mod':
        if a.ty + b.ty != 'ii': raise Trap
        return put(op, [a, b], 'i', fs=fs if op == 'mod' else None)
    if a.ty + b.ty == 'ii' and op != 'div':
        if op in CMP: return put(op, [a, b], 'i')
        return put(op + 'o', [a, b], 'i', fs=fs)             # 投機：假設不溢位，溢位就 deopt
    a, b = [x if x.ty == 'f' else put('i2f', [x], 'f') for x in (a, b)]
    return put('f' + op, [a, b], 'i' if op in CMP else 'f', fs=fs if op == 'div' else None)
```

</details>

<details>
<summary>M3、M4：opt.py（SCCP、GVN、DCE、範圍分析，155 行）</summary>

```python
"""opt.py：SCCP、GVN、範圍分析、DCE。"""
from ir import *

def key(x): return ('f', f2i(x)) if isinstance(x, float) else x      # 0.0 與 -0.0 必須分開

def fold(op, xs):
    """常數折疊；回傳 None 代表不能折（會溢位、會除以零）。"""
    if op == 'i2f': return float(xs[0])
    if len(xs) != 2 or op in ('chkidx', 'chktag', 'load', 'phi'): return None
    a, b = xs
    if op in ARITH: return wrap(ARITH[op](a, b))
    if op[:-1] in ARITH and op[-1] == 'o':
        r = ARITH[op[:-1]](a, b); return r if MIN <= r <= MAX else None
    if op == 'mod': return a % b if b not in (0, -1) else None
    if op == 'fdiv': return a / b if b != 0 else None
    if op in BITS: return BITS[op](a, b)
    if op.lstrip('f') in CMP: return int(CMP[op.lstrip('f')](a, b))
    return ARITH[op[1:]](a, b)

def sccp(g):
    """樂觀的條件常數傳播。lat 沒有的值是 top；BOT 是「不是常數」。"""
    BOT, lat, reach, changed = object(), {}, {(None, g.blocks[0])}, True
    def live(b): return any(t is b for _, t in reach)
    while changed:
        changed = False
        for b in g.blocks:
            if not live(b): continue
            for v in b.ins:
                if lat.get(v) is BOT or v.ty is None: continue
                if v.op == 'const': new = v.imm
                elif v.op == 'phi':
                    xs = [lat[a] for p, a in zip(b.preds, v.args) if (p, b) in reach and a in lat]
                    if not xs: continue
                    new = xs[0] if BOT not in xs and len({key(x) for x in xs}) == 1 else BOT
                else:
                    if any(a not in lat for a in v.args): continue
                    xs = [lat[a] for a in v.args]
                    new = fold(v.op, xs) if xs and BOT not in xs else None
                    if new is None: new = BOT
                if v not in lat or new is BOT or key(new) != key(lat[v]): lat[v] = new; changed = True
            out = b.succs()
            if b.term[0] == 'br':
                c = lat.get(b.term[1])
                out = [] if c is None else out if c is BOT else [b.term[2] if c else b.term[3]]
            for t in out:
                if (b, t) not in reach: reach.add((b, t)); changed = True
    m = {}
    for b in g.blocks:
        if not live(b): continue
        for i, v in enumerate(b.ins):
            if v.op != 'const' and lat.get(v, BOT) is not BOT:
                g.blocks[0].ins.append(c := V('const', ty=v.ty, imm=lat[v])); m[v] = c
        if b.term[0] == 'br' and lat[b.term[1]] is not BOT: b.term = ('jmp', b.term[2] if lat[b.term[1]] else b.term[3])
    g.blocks = [b for b in g.blocks if live(b)]
    for b in g.blocks:
        keep = [i for i, p in enumerate(b.preds) if (p, b) in reach]
        for v in b.ins:
            if v.op == 'phi': v.args = [v.args[i] for i in keep]
        b.preds = [b.preds[i] for i in keep]
    g.rewrite(m); g.trivial_phis()

def gvn(g):
    """支配樹範圍內的 GVN：同一個運算式若在支配者算過，就重用它。guard 也一樣。"""
    dom, tables, m = g.idom(), {}, {}
    for b in g.blocks:
        t = tables[b] = dict(tables[dom[b]]) if dom[b] is not b else {}
        for v in b.ins:
            args = [m.get(a, a) for a in v.args]
            if v.op in ('param', 'phi', 'load', 'chktag', 'store'): continue   # store 可能改掉記憶體
            ks = [key(a.imm) if a.op == 'const' else a for a in args]
            if v.op.lstrip('f').rstrip('o') in ('add', 'mul', 'and', 'or', 'xor', 'eq', 'ne'): ks = [frozenset(ks), len(set(ks))]
            k = (v.op, v.ty, key(v.imm), *ks)
            if k in t: m[v] = t[k]
            else: t[k] = v
    g.rewrite(m); g.trivial_phis()

def dce(g):
    """從有副作用的東西往回標記。guard 一律是 root，連結果沒人用的 addo 也是（理由見「解答說明」）。"""
    work = [x for b in g.blocks for x in ([b.term[1]] if b.term[0] in ('br', 'ret') else
            b.term[1][1].values() if b.term[0] == 'trap' else [])]
    work += [v for b in g.blocks for v in b.ins
             if v.op in ('store', 'param') or v.fs]
    live = set()
    while work:
        v = work.pop()
        if v not in live: live.add(v); work += v.args + (list(v.fs[1].values()) if v.fs else [])
    for b in g.blocks: b.ins = [v for v in b.ins if v in live]

FULL, MAXLEN = (MIN, MAX), 2**43          # 使用者位址空間 47 位元，每個元素 16 bytes
def ranges(g):
    """區間分析：用分支條件收窄，phi 做 widening，最後再跑兩輪 narrowing。"""
    dom, facts, R = g.idom(), {g.blocks[0]: []}, {}
    for b in g.blocks[1:]:
        facts[b] = list(facts[dom[b]]); p = b.preds[0]
        if len(b.preds) == 1 and p.term[0] == 'br' and p.term[1].op in CMP:
            (x, y), op, yes = p.term[1].args, p.term[1].op, p.term[2] is b
            if op in ('lt', 'le') and not yes: x, y, op = y, x, {'lt': 'le', 'le': 'lt'}[op]   # !(x<y) 即 y<=x
            elif op in ('eq', 'ne'): op = 'eq' if (op == 'eq') == yes else 'ne'
            facts[b].append((op, x, y))
    def at(v, b):
        if v.op == 'const': return (v.imm, v.imm)
        if v not in R: return None
        lo, hi = R[v]
        for op, x, y in facts[b]:
            d = op == 'lt'
            o = lambda w: (w.imm, w.imm) if w.op == 'const' else R.get(w, FULL)
            if op != 'ne' and v is x: hi = min(hi, o(y)[1] - d)
            if op != 'ne' and v is y: lo = max(lo, o(x)[0] + d)
            if op == 'eq' and v is x: lo = max(lo, o(y)[0])
            if op == 'eq' and v is y: hi = min(hi, o(x)[1])
        return (lo, hi) if lo <= hi else None
    def exact(op, a, b):
        ps = [ARITH[op](x, y) for x in a for y in b]; return min(ps), max(ps)
    def fits(r): return MIN <= r[0] and r[1] <= MAX
    def transfer(v, b):
        if v.op in CMP or v.op[1:] in CMP: return (0, 1)
        if v.op == 'len': return (0, MAXLEN)
        if v.op == 'phi':
            rs = [r for p, a in zip(b.preds, v.args) if (r := at(a, p))]
            return (min(r[0] for r in rs), max(r[1] for r in rs)) if rs else None
        if len(v.args) != 2 or v.op == 'load': return FULL
        x, y = (at(a, b) for a in v.args)
        if x is None or y is None: return None
        op = v.op.rstrip('o') if v.op != 'or' and v.op != 'xor' else v.op
        if op in ARITH:
            r = exact(op, x, y)
            return r if fits(r) else FULL if v.op == op else (max(r[0], MIN), min(r[1], MAX))
        if op == 'mod' and y[0] > 0: return (0, y[1] - 1)
        if op == 'and' and max(x[0], y[0]) >= 0: return (0, min(r[1] for r in (x, y) if r[0] >= 0))
        if op in ('or', 'xor') and min(x[0], y[0]) >= 0: return (0, 2**max(x[1], y[1]).bit_length() - 1)
        if op == 'shr' and 0 <= y[0] == y[1] < 64: return (x[0] >> y[0], x[1] >> y[0])
        return FULL
    ints = [(v, b) for b in g.blocks for v in b.ins if v.ty == 'i' and v.op != 'const']
    n, changed = 0, True
    while changed:
        n, changed = n + 1, False
        for v, b in ints:
            r, old = transfer(v, b), R.get(v)
            if r is None or r == old: continue
            if old: r = (min(r[0], old[0]), max(r[1], old[1]))
            if old and n > 3: r = (MIN if r[0] < old[0] else r[0], MAX if r[1] > old[1] else r[1])
            if r != old: R[v] = r; changed = True
    for _ in range(2):
        for v, b in ints:
            if r := transfer(v, b): R[v] = r
    dead = set()
    for b in g.blocks:
        for v in b.ins:
            if len(v.args) != 2: continue
            x, y = (at(a, b) or FULL for a in v.args)
            if v.op in ('addo', 'subo', 'mulo') and fits(exact(v.op[:-1], x, y)): v.op, v.fs = v.op[:-1], None
            elif v.op == 'mod' and (y[0] > 0 or y[1] < -1): v.fs = None
            elif v.op == 'chkidx' and x[0] >= 0 and (('lt', *v.args) in facts[b] or x[1] < y[0]): dead.add(v)
        b.ins = [v for v in b.ins if v not in dead]
    return R
```

</details>

<details>
<summary>M5：egraph.py（equality saturation，137 行）</summary>

```python
"""egraph.py：在不會溢位的 64 位元環繞算術上做 equality saturation。"""
from opt import *

def parse(t):
    toks = t.replace('(', ' ( ').replace(')', ' ) ').split()
    def go():
        x = toks.pop(0)
        if x != '(': return x if x[0] == '?' else int(x)
        out = [toks.pop(0)]
        while toks[0] != ')': out.append(go())
        toks.pop(0); return tuple(out)
    return go()
RULES = [tuple(parse(x) for x in r.split('=>')) for r in '''
(add ?a ?b) => (add ?b ?a)
(mul ?a ?b) => (mul ?b ?a)
(and ?a ?b) => (and ?b ?a)
(xor ?a ?b) => (xor ?b ?a)
(add (add ?a ?b) ?c) => (add ?a (add ?b ?c))
(mul (mul ?a ?b) ?c) => (mul ?a (mul ?b ?c))
(and (and ?a ?b) ?c) => (and ?a (and ?b ?c))
(add (mul ?a ?b) (mul ?a ?c)) => (mul ?a (add ?b ?c))
(add (mul ?a ?b) ?a) => (mul ?a (add ?b 1))
(sub (add ?a ?b) ?b) => ?a
(sub ?a ?b) => (add ?a (mul ?b -1))
(sub ?a ?a) => 0
(add ?a ?a) => (mul ?a 2)
(add ?a 0) => ?a
(mul ?a 1) => ?a
(mul ?a 0) => 0
(and ?a ?a) => ?a
(and ?a 0) => 0
(xor ?a ?a) => 0
(xor ?a 0) => ?a
'''.strip().splitlines()]
COST = {'const': 1, 'leaf': 1, 'mul': 4, 'mod': 26}      # 其他運算算 2；mod 用 idiv，最貴
PURE = ('add', 'sub', 'mul', 'and', 'or', 'xor', 'shl', 'shr', 'mod')

class EGraph:
    def __init__(s): s.up, s.memo, s.nodes, s.const = [], {}, {}, {}
    def find(s, a):
        while s.up[a] != a: s.up[a] = s.up[s.up[a]]; a = s.up[a]
        return a
    def canon(s, n): return (n[0], *map(s.find, n[1:])) if n[0] in PURE else n
    def add(s, n):
        n = s.canon(n)
        if n in s.memo: return s.find(s.memo[n])
        c = len(s.up); s.up.append(c); s.memo[n] = c; s.nodes[c] = {n}
        if n[0] == 'const': s.const[c] = n[1]
        elif n[0] in PURE and all(x in s.const for x in n[1:]):       # e-class analysis：常數折疊
            r = fold(n[0], [s.const[x] for x in n[1:]])
            if r is not None: s.union(c, s.add(('const', r)))
        return s.find(c)
    def union(s, a, b):
        a, b = s.find(a), s.find(b)
        if a == b: return False
        s.up[b] = a; s.nodes[a] |= s.nodes.pop(b)
        if b in s.const:
            assert s.const.get(a, s.const[b]) == s.const[b], '兩個不同常數被合併：有規則不健全'
            s.const[a] = s.const.pop(b)
        return True
    def rebuild(s):
        again = True
        while again:
            again, memo = False, {}
            for c in list(s.nodes):
                if c not in s.nodes: continue
                new = set()
                for n in s.nodes[c]:
                    n = s.canon(n); new.add(n)
                    if n in memo and s.find(memo[n]) != s.find(c): again |= s.union(memo[n], c)
                    memo[n] = s.find(c)
                if s.find(c) == c and c in s.nodes: s.nodes[c] |= new; s.nodes[c] = {s.canon(n) for n in s.nodes[c]}
            s.memo = {n: s.find(c) for n, c in memo.items()}
    def match(s, p, c, env):
        if isinstance(p, int): return [env] if s.const.get(c) == p else []
        if isinstance(p, str): return [{**env, p: c}] if env.get(p, c) == c else []
        out = []
        for n in s.nodes[c]:
            if n[0] == p[0]:
                envs = [env]
                for q, x in zip(p[1:], n[1:]): envs = [e2 for e in envs for e2 in s.match(q, s.find(x), e)]
                out += envs
        return out
    def subst(s, p, env):
        if isinstance(p, str): return env[p]
        return s.add(('const', p) if isinstance(p, int) else (p[0], *(s.subst(q, env) for q in p[1:])))
    def saturate(s, iters=8, limit=400):
        for _ in range(iters):
            found = [(c, r, e) for c in s.nodes for l, r in RULES for e in s.match(l, c, {})]
            for c in list(s.nodes):                                   # 帶條件的規則：2 的冪
                for n in s.nodes[c]:
                    k = s.const.get(s.find(n[2]), 0) if n[0] in ('mul', 'mod') else 0
                    if k > 0 and k & (k - 1) == 0:
                        found.append((c, ('shl', '?x', k.bit_length() - 1) if n[0] == 'mul' else ('and', '?x', k - 1),
                                      {'?x': s.find(n[1])}))
            changed = False
            for c, r, e in found: changed |= s.union(c, s.subst(r, e))
            s.rebuild()
            if not changed or len(s.memo) > limit: break
    def extract(s):
        best, changed = {}, True
        while changed:
            changed = False
            for c, ns in s.nodes.items():
                for n in ns:
                    kids = [s.find(x) for x in n[1:]] if n[0] in PURE else []
                    if any(k not in best for k in kids): continue
                    cost = COST.get(n[0], 2) + sum(best[k][0] for k in kids)
                    if c not in best or cost < best[c][0]: best[c] = (cost, n); changed = True
        return best

def optimize_exprs(g):
    """每棵純運算樹一個 e-graph；葉子是別的 block 的值、phi、load 與仍有 guard 的運算。"""
    m = {}
    for b in g.blocks:
        inside = {v for v in b.ins if v.op in PURE and not v.fs}
        inner = {a for v in inside for a in v.args if a in inside}
        out = []
        for v in b.ins:
            if v in inside and v not in inner:
                eg, leaf = EGraph(), {}
                def load(x):
                    if x.op == 'const': return eg.add(('const', x.imm))
                    if x in inside: return eg.add((x.op, *map(load, x.args)))
                    leaf[x.id] = x; return eg.add(('leaf', x.id))
                def cost(x): return COST.get(x.op, 2) + sum(map(cost, x.args)) if x in inside else 1
                root = load(v); eg.saturate(); best = eg.extract()
                if best[eg.find(root)][0] < cost(v):
                    def store(c):
                        n = best[eg.find(c)][1]
                        if n[0] == 'leaf': return leaf[n[1]]
                        x = V('const', ty='i', imm=n[1]) if n[0] == 'const' else V(n[0], map(store, n[1:]), 'i')
                        out.append(x); return x
                    m[v] = store(root); continue
            out.append(v)
        b.ins = out
    g.rewrite(m); g.trivial_phis()
```

</details>

<details>
<summary>M6：x64.py（機器碼與 W^X，100 行）</summary>

```python
"""x64.py：IR -> x86-64 機器碼。每個 SSA 值固定住在 frame buffer（rdi 指向）的一格。"""
import mmap
from ir import *

RAX, RCX, RDX = 0, 1, 2
JO, JAE, JE, JNE, JBE = 0x80, 0x83, 0x84, 0x85, 0x86
SETCC = {'lt': 0x9C, 'le': 0x9E, 'eq': 0x94, 'ne': 0x95}
CMPSD = {'flt': 1, 'fle': 2, 'feq': 0, 'fne': 4}
ALU = {'add': '4801C8', 'sub': '4829C8', 'mul': '480FAFC1', 'and': '4821C8', 'or': '4809C8',
       'xor': '4831C8', 'shl': '48D3E0', 'shr': '48D3F8'}
SSE = {'fadd': 0x58, 'fmul': 0x59, 'fsub': 0x5C, 'fdiv': 0x5E}
_mprotect = ctypes.CDLL(None, use_errno=True).mprotect
_mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]

class Code:
    def __init__(s, g):
        s.b, s.fix, s.labels, s.exits, s.loc = bytearray(), [], {}, [], {}
        n = g.nparam
        for b in g.blocks:
            for v in b.ins:
                if v.op == 'param': s.loc[v] = v.imm
                elif v.ty and v.op != 'const': s.loc[v] = n; n += 1
        s.size = max(n, 1)
        for b in g.blocks:
            s.labels[b] = len(s.b)
            for v in b.ins:
                if v.op not in ('phi', 'param', 'const'): s.ins(v)
            s.term(b)
        for i, ex in enumerate(s.exits):
            s.labels[i] = len(s.b); s.b += b'\xB8' + struct.pack('<i', i) + b'\xC3'     # mov eax, i; ret
        for at, lab in s.fix: s.b[at:at + 4] = struct.pack('<i', s.labels[lab] - at - 4)
        s.install()
    def h(s, x): s.b += bytes.fromhex(x)
    def mem(s, op, reg, v): s.b += op + bytes([0x87 | reg << 3]) + struct.pack('<i', 8 * s.loc[v])
    def ld(s, reg, v):
        if v.op == 'const':
            s.b += bytes([0x48, 0xB8 + reg]) + struct.pack('<q', f2i(v.imm) if v.ty == 'f' else v.imm)
        else: s.mem(b'\x48\x8B', reg, v)
    def st(s, reg, v): s.mem(b'\x48\x89', reg, v)
    def ldf(s, x, v):
        if v.op == 'const': s.ld(RAX, v); s.h('66480F6E' + ('C8' if x else 'C0'))      # movq xmm, rax
        else: s.mem(b'\xF2\x0F\x10', x, v)
    def jcc(s, cc, lab): s.b += bytes([0x0F, cc]) + b'\0\0\0\0'; s.fix.append((len(s.b) - 4, lab))
    def jmp(s, lab): s.b += b'\xE9\0\0\0\0'; s.fix.append((len(s.b) - 4, lab))
    def exit(s, what, fs):
        """登記一個出口：每個活著的格子在哪裡（frame buffer 的位置或常數）與型別。"""
        ref = lambda v: (v.ty, 'const', v.imm) if v.op == 'const' else (v.ty, 'mem', s.loc[v])
        s.exits.append((what, ref(fs)) if what == 'ret' else (what, fs[0], {k: ref(v) for k, v in fs[1].items()}))
        return len(s.exits) - 1
    def guard(s, cc, v): s.jcc(cc, s.exit('deopt', v.fs))
    def addr(s, a, i): s.ld(RCX, i); s.h('48C1E104'); s.ld(RAX, a); s.h('4801C1')      # rcx = a + i*16
    def ins(s, v):
        op, a = v.op, v.args
        if op in SSE:
            if v.fs: s.ld(RCX, a[1]); s.h('4801C9'); s.guard(JE, v)                    # 左移一位後為 0 即 ±0.0
            s.ldf(0, a[0]); s.ldf(1, a[1]); s.b += bytes([0xF2, 0x0F, SSE[op], 0xC1]); s.mem(b'\xF2\x0F\x11', 0, v)
        elif op in CMPSD:
            s.ldf(0, a[0]); s.ldf(1, a[1]); s.b += bytes([0xF2, 0x0F, 0xC2, 0xC1, CMPSD[op]])
            s.h('66480F7EC0 83E001'); s.st(RAX, v)                                     # movq rax, xmm0; and eax, 1
        elif op == 'i2f': s.ld(RAX, a[0]); s.h('F2480F2AC0'); s.mem(b'\xF2\x0F\x11', 0, v)
        elif op == 'len': s.ld(RAX, a[0]); s.h('488B00'); s.st(RAX, v)
        elif op == 'chktag': s.addr(*a); s.h('48837908'); s.b.append(v.imm); s.guard(JNE, v)
        elif op == 'load': s.addr(*a); s.h('488B4110'); s.st(RAX, v)
        elif op == 'store':
            s.addr(a[0], a[1]); s.h('48C74108'); s.b += struct.pack('<i', a[2].ty == 'f')
            s.ld(RAX, a[2]); s.h('48894110')
        else:
            s.ld(RAX, a[0]); s.ld(RCX, a[1])
            if op == 'chkidx': s.h('4839C8'); s.guard(JAE, v)                          # 無號比較同時擋掉負數
            elif op in SETCC: s.h('4839C8'); s.b += bytes([0x0F, SETCC[op], 0xC0]); s.h('0FB6C0'); s.st(RAX, v)
            elif op == 'mod':
                if v.fs: s.h('488D5101 4883FA01'); s.guard(JBE, v)   # 除數 0 出錯；-1 遇到 MIN 會觸發 #DE
                s.h('4899 48F7F9 4885D2 740B 4889D0 4831C8 7903 4801CA'); s.st(RDX, v)   # 餘數調整成向下取整
            else:
                s.h(ALU[op.rstrip('o') if op[:-1] in ARITH else op])
                if v.fs: s.guard(JO, v)
                s.st(RAX, v)
    def edge(s, b, t):
        """phi 是平行複製：先全部 push 再反向 pop，才不會覆蓋還沒讀的來源。"""
        i = t.preds.index(b); moves = [(v.args[i], v) for v in t.ins if v.op == 'phi' and v.args[i] is not v]
        for src, _ in moves:
            if src.op == 'const': s.ld(RAX, src); s.h('50')
            else: s.mem(b'\xFF', 6, src)
        for _, dst in reversed(moves): s.mem(b'\x8F', 0, dst)
        s.jmp(t)
    def term(s, b):
        t = b.term
        if t[0] == 'ret': s.jmp(s.exit('ret', t[1]))
        elif t[0] == 'trap': s.jmp(s.exit('deopt', t[1]))
        elif t[0] == 'jmp': s.edge(b, t[1])
        else:
            other = (b, 'else'); s.ld(RAX, t[1]); s.h('4885C0'); s.jcc(JE, other)
            s.edge(b, t[2]); s.labels[other] = len(s.b); s.edge(b, t[3])
    def install(s):
        """W^X：先以 RW 寫入，再改成 RX。任何時刻都沒有可寫又可執行的頁。"""
        n = (len(s.b) + 4095) // 4096 * 4096
        s.mm = mmap.mmap(-1, n, prot=mmap.PROT_READ | mmap.PROT_WRITE); s.mm.write(bytes(s.b))
        s.addr0 = ctypes.addressof(ctypes.c_char.from_buffer(s.mm))
        if _mprotect(s.addr0, n, mmap.PROT_READ | mmap.PROT_EXEC): raise OSError(ctypes.get_errno(), 'mprotect')
        s.fn = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p)(s.addr0)
```

</details>

<details>
<summary>M1、M6：jit.py（直譯器、分層、OSR、deopt，66 行）</summary>

```python
"""jit.py：直譯器、型別回饋、分層與 deopt。"""
from collections import Counter
import egraph, opt
from ir import build, Bail
from lang import *
from x64 import Code

PASSES = {'scalar': lambda g: (opt.sccp(g), opt.gvn(g)), 'range': opt.ranges,
          'egraph': lambda g: (egraph.optimize_exprs(g), opt.gvn(g)), 'dce': opt.dce}
ALL = ('scalar', 'range', 'egraph', 'dce')

class Engine:
    def __init__(s, src, entry='main', jit=True, hot=50, passes=ALL):
        s.fn, s.jit, s.hot, s.passes = Fn(src, entry), jit, hot, passes
        s.fb, s.count, s.cache, s.fails, s.stats = {}, Counter(), {}, Counter(), Counter()
    def compile(s, pc, kinds):
        g = build(s.fn, pc, kinds, s.fb)
        for p in s.passes: PASSES[p](g)
        return Code(g)
    def enter(s, pc, fr):
        """在 pc 嘗試進入機器碼。pc 0 是一般呼叫，其他是迴圈開頭的 OSR，兩者走同一條路。"""
        s.count[pc] += 1
        if not s.jit or s.count[pc] < s.hot: return None
        slots = s.fn.live_slots(pc); k = (pc, ''.join(kind(fr[i]) for i in slots))
        if k not in s.cache:
            try: s.cache[k] = s.compile(pc, dict(zip(slots, k[1]))); s.stats['compile'] += 1
            except Bail: s.cache[k] = None; s.stats['bail'] += 1
        c = s.cache[k]
        if c is None: return None
        buf = (ctypes.c_int64 * c.size)()
        for j, i in enumerate(slots):
            x = fr[i]; buf[j] = f2i(x) if k[1][j] == 'f' else ctypes.addressof(x.buf) if k[1][j] == 'a' else x
        s.stats['enter'] += 1
        what, *info = c.exits[c.fn(ctypes.addressof(buf))]
        arrays = {ctypes.addressof(x.buf): x for x in fr if type(x) is Arr}
        def val(ref):
            ty, where, x = ref; x = x if where == 'const' else buf[x]
            return i2f(x) if ty == 'f' and where == 'mem' else arrays[x] if ty == 'a' else x
        if what == 'ret': s.stats['ret'] += 1; return 'ret', val(info[0])
        s.stats['deopt'] += 1; s.fails[k] += 1
        if s.fails[k] >= 9: s.cache[k] = None                # 重編三次仍然猜錯，放棄這個入口
        elif s.fails[k] % 3 == 0: del s.cache[k]             # 丟掉舊碼，下次用新的回饋重編
        for i, ref in info[1].items(): fr[i] = val(ref)
        return 'deopt', info[0]
    def run(s, *args):
        code, fr = s.fn.code, [None] * s.fn.nslot
        fr[:len(args)] = args; pc, check = 0, True
        while True:
            if check:
                check = False
                if r := s.enter(pc, fr):
                    if r[0] == 'ret': return r[1]
                    pc = r[1]
            op, *r = code[pc]; pc += 1
            if op == 'bin': fr[r[1]] = binop(r[0], fr[r[2]], fr[r[3]])
            elif op == 'const': fr[r[0]] = r[1]
            elif op == 'mov': fr[r[0]] = fr[r[1]]
            elif op == 'jz': pc = r[1] if fr[r[0]] == 0 else pc
            elif op == 'jmp': check = r[0] < pc; pc = r[0]
            elif op == 'ret': return fr[r[0]]
            else:
                a = fr[r[0] if op == 'store' else r[1]]
                if kind(a) != 'a': raise LangError('type')
                if op == 'len': fr[r[0]] = a.n
                elif op == 'store': a.set(fr[r[1]], fr[r[2]])
                else: fr[r[0]] = a.get(fr[r[2]]); s.fb.setdefault(pc - 1, set()).add(kind(fr[r[0]]))
```

</details>

<details>
<summary>M7：fuzz.py（規則證明、fuzzing、縮小、突變，130 行）</summary>

```python
"""fuzz.py：規則證明、差分 fuzzing、測例縮小、突變測試。"""
import inspect, random, sys, time, z3
from jit import *

def prove_rules(bits=64):
    """e-graph 的每一條規則都是「對所有 64 位元輸入相等」的宣稱，交給 SMT 求解器證明。"""
    Z = {'add': O.add, 'sub': O.sub, 'mul': O.mul, 'and': O.and_, 'xor': O.xor}
    def ev(p): return (z3.BitVecVal(p, bits) if isinstance(p, int) else z3.BitVec(p, bits) if isinstance(p, str)
                       else Z[p[0]](*map(ev, p[1:])))
    for l, r in egraph.RULES:
        z = z3.Solver(); z.set('timeout', 20000); z.add(ev(l) != ev(r))
        assert z.check() == z3.unsat, (l, r, z.check())
    x = z3.BitVec('x', bits)
    for k in range(bits - 1):                    # k > 0 的條件排除了 2**63（它在有號解讀下是負數）
        c = z3.BitVecVal(2**k, bits); rem = z3.SRem(x, c)
        floor = z3.If(rem < 0, rem + c, rem)     # 除數為正時的向下取整餘數
        z = z3.Solver(); z.add(z3.Or(x * c != x << k, floor != x & (c - 1))); assert z.check() == z3.unsat, k
    return len(egraph.RULES) + 2

INTS = [0, 1, -1, 2, 3, 7, 8, 16, 255, 2**31, 2**62, MAX, MIN, MIN + 1]
OPS = ['+', '-', '*'] * 4 + ['&', '|', '^', '<<', '>>', '%', '%', '/']
class Gen:
    def __init__(s, r):
        s.r, s.n, s.loops = r, 0, []
        s.tame = r.random() < .7                 # 七成程式少用浮點與大數，才能真的跑到機器碼的結尾
    def expr(s, d=3):
        r = s.r
        if d == 0 or r.random() < .2:
            c = r.choice(INTS) if r.random() < (.01 if s.tame else .15) else r.choice([0, 1, 2, 3, 4, 8, 16, 31, -1, 5] if s.tame else [0, 1, 2, 8, -1, 0.5, 0.0, -0.0])
            return r.choice(['x', 'y', 'u', 'v', 'w', *s.loops * 2, str(c), str(c)])
        c = r.random()
        if c < .12: return f'a[{s.index()}]'
        if c < .16: return f'f({s.expr(d - 1)}, {s.expr(d - 1)})'
        if c < .20: return 'len(a)'
        if c < .45: return f'(({s.expr(d - 1)}) & {r.choice([7, 15, 255, 65535])})'
        if s.tame and r.random() < .3: return f'({s.expr(d - 1)} % {r.choice([2, 3, 8, 10, 64])})'
        return f'({s.expr(d - 1)} {r.choice(OPS[:15] if s.tame else OPS)} {s.expr(d - 1)})'
    def index(s):
        r = s.r
        return r.choice(s.loops) if s.loops and r.random() < .7 else f'({s.expr(1)}) & 7' if r.random() < .9 else s.expr(1)
    def cond(s): return f'{s.expr(2)} {s.r.choice(["<", "<=", "==", "!=", ">", ">="])} {s.expr(2)}'
    def block(s, ind, depth, n):
        out, r, p = [], s.r, '    ' * ind
        for _ in range(n):
            c = r.random()
            if c < .45 or depth == 0: out.append(p + f'{r.choice("uvw")} = ' + (f'({s.expr()}) & 4095' if s.tame and r.random() < .6 else s.expr()))
            elif c < .6: out.append(p + f'a[{s.index()}] = {s.expr(2)}')
            elif c < .75:
                out += [p + f'if {s.cond()}:', *s.block(ind + 1, depth - 1, r.randint(1, 2))]
                if r.random() < .5: out += [p + 'else:', *s.block(ind + 1, depth - 1, r.randint(1, 2))]
            else:
                i = f'i{s.n}'; s.n += 1; s.loops.append(i)
                out += [p + f'{i} = 0', p + f'while {i} {r.choice(["<"] * 7 + ["<="])} {r.choice(["len(a)", "8", "x & 7"])}:',
                        *s.block(ind + 1, depth - 1, r.randint(1, 3)), p + f'    {i} = {i} + 1']
                s.loops.pop()
        return out
    def program(s):
        body = s.block(1, 3, s.r.randint(3, 6))
        return '\n'.join(['def f(p, q):', '    if p < q:', '        return p + 1', '    return p * q',
                          'def main(a, x, y):', '    u = x', '    v = 0', '    w = 1', *body,
                          f'    return u {s.r.choice("+-*")} v + w'])

def args_for(r, k):
    num = lambda: r.choice(INTS) if r.random() < .03 * k else r.randint(-100, 100)   # 越後面越極端
    fl = lambda: r.choice([0.0, -0.0, 1.5, 1e300, -2.25, float('inf')])
    mixed = k >= 7                                       # 前七次只餵 int，之後才換型別逼 deopt
    pick = lambda: fl() if mixed and r.random() < .4 else num()
    return [pick() for _ in range(8 if r.random() < .9 else 5)], pick(), pick()
def bits(v): return ('nan',) if v != v else (kind(v), f2i(v) if kind(v) == 'f' else v)
def observe(e, xs, x, y):
    a = Arr(xs)
    try: r = bits(e.run(a, x, y))
    except LangError as ex: r = ('error', str(ex))
    return r, [bits(a.get(i)) for i in range(a.n)]        # 回傳值、錯誤種類、陣列副作用都要一致
def check(src, seed, calls=10):
    """回傳 (第一個不一致, 統計)。同一個 Engine 連續呼叫，才會走完熱身、編譯、deopt、重編。"""
    r, ref, dut = random.Random(seed), Engine(src, jit=False), Engine(src, hot=3)
    for k in range(calls):
        av = args_for(r, k); want, got = observe(ref, *av), observe(dut, *av)
        if want != got: return (av, want, got), dut.stats
    return None, dut.stats
def fails(src, seed):
    try: Fn(src, 'main')                                  # 前端不收的測例不算數
    except Exception: return False
    return check(src, seed)[0] is not None
def reduce(src, seed):
    """逐行刪除（連同縮排在它下面的區塊），還會失敗就保留刪除。"""
    lines, i = src.split('\n'), 0
    ind = lambda l: len(l) - len(l.lstrip())
    while i < len(lines):
        j = i + 1
        while j < len(lines) and ind(lines[j]) > ind(lines[i]): j += 1
        for cut in (lines[:i] + lines[j:], lines[:i] + [l[4:] for l in lines[i + 1:j]] + lines[j:]):
            if '= i' not in lines[i] and fails('\n'.join(cut), seed): lines, i = cut, -1; break
        i += 1
    return '\n'.join(lines)
def campaign(n, base=0, stop=True):
    tot, bad, t0 = Counter(), [], time.time()
    for seed in range(base, base + n):
        src = Gen(random.Random(seed)).program(); diff, st = check(src, seed)
        tot += st; tot['deopting'] += st['deopt'] > 0; tot['compiled'] += st['compile'] > 0
        if diff:
            bad.append((seed, src, diff))
            if stop: break
    return seed - base + 1, bad, dict(tot), time.time() - t0

# 突變測試：把一行正確的程式換成一個經典錯誤，確認 fuzzer 抓得到。
BUGS = {
    'dce': (opt, 'dce', "or v.fs]", "or v.fs and v.op[-1] != 'o']"),                 # 刪掉沒人用的溢位檢查
    'zero': (opt, 'key', "('f', f2i(x)) if isinstance(x, float) else x", "x"),       # 分不出 0.0 與 -0.0
    'gvnload': (opt, 'gvn', "'load', 'chktag', ", ""),                               # 忘記 store 會改記憶體
    'range': (opt, 'ranges', "('lt', *v.args) in facts[b]",                          # 差一：i <= len 也當成安全
              "{('lt', *v.args), ('le', *v.args)} & set(facts[b])"),
    'checked': (egraph, 'optimize_exprs', "    m = {}\n", """    m = {}
    for v in [v for b in g.blocks for v in b.ins if v.op in ('addo', 'subo', 'mulo')]:
        v.op, v.fs = v.op[:-1], None\n""")}                                          # 把會溢位的運算當環繞算術
def inject(name):
    mod, fn, old, new = BUGS[name]; src = inspect.getsource(getattr(mod, fn))
    assert old in src; exec(src.replace(old, new), mod.__dict__)
    PASSES.update(range=opt.ranges, dce=opt.dce)

if __name__ == '__main__':
    mode, n, base = sys.argv[1], int(sys.argv[2]), int((sys.argv + [0])[3])
    if mode == 'prove': print(prove_rules(), '條規則通過'); sys.exit()
    if mode != 'clean': inject(mode)
    done, bad, st, sec = campaign(n, base)
    print(f'{mode}: {done} 個程式, {len(bad)} 個不一致, {st}, {sec:.1f}s')
    for seed, src, diff in bad:
        small = reduce(src, seed); d = check(small, seed)[0]
        print(f'seed {seed}: {len(src.splitlines())} 行 -> {len(small.splitlines())} 行\n{small}\n參數 {d[0]}\n直譯器 {d[1]}\nJIT    {d[2]}')
```

</details>

### 解答說明

- **SSA 建構**不需要 dominance frontier：依 RPO 走訪，迴圈開頭先替每個活著的格子放 phi，回邊到了再補運算元，最後刪掉多餘的 phi。原始語言沒有 `goto`，控制流程必為可約（reducible），所以這樣就夠。
- **`Trap` 與 `Bail`** 是兩種放棄。`Trap` 只放棄這條路徑：沒執行過的 load、必定型別錯誤的運算，直接編成無條件 deopt，由直譯器負責報錯。`Bail` 放棄整次編譯。
- **`s = 0` 之後在迴圈裡加 `float`** 會讓函式進入的編譯 `Bail`（phi 兩邊型別不同）。直譯器跑幾圈之後 `s` 已經是 `float`，OSR 的編譯就會成功。
- **`key()`**：Python 裡 `0.0 == -0.0`。拿浮點數當 GVN 的鍵之前，要先換成位元樣式。

## 看它工作：before → after

`bench.py` 裡的 `HASH` 內層（原始碼見下一節）建圖後與最佳化後：

```
建圖後                                         最佳化後
v12:i = and v8 255                             v12:i = and v8 255
v13:i = mulo v12 8 deopt@14                    v13:i = shl v12 4
v14:i = and v8 255                             chktag v0 v8 #0 deopt@21
v15:i = mulo v14 8 deopt@18                    v14:i = load v0 v8
v16:i = addo v13 v15 deopt@19                  v15:i = addo v14 v13 deopt@22
v17:i = len v0                                 v16:i = mul v3 31
chkidx v8 v17 deopt@21                         v17:i = addo v16 v15 deopt@27
chktag v0 v8 #0 deopt@21                       v7:i = and v17 65535
v18:i = load v0 v8                             jmp b8
v19:i = addo v18 v16 deopt@22              b8:
v20:i = mulo v3 31 deopt@26                    v18:i = and v7 15
v21:i = addo v20 v19 deopt@27                  store v0 v8 v18
v7:i = and v21 65535                           v9:i = add v8 1
jmp b8                                         jmp b5
```

（`b8` 原本還有 `mod v7 16`、第二個 `chkidx` 與 `addo v8 1`，左欄省略。）逐項對照：

- GVN 合併兩個 `i & 255`；範圍分析知道它在 0 到 255 之間，乘 8 不會溢位，`mulo` 降成 `mul`；e-graph 再把 `x*8 + x*8` 變成 `x << 4`。**三個 pass 缺一個都做不到。**
- `h` 剛被 `& 65535` 過，所以 `h * 31` 不需要溢位檢查。這個範圍是穿過迴圈 phi 傳回來的。
- `i < len(a)` 支配兩個 `chkidx`，都刪掉；`i + 1` 不可能超過 `len(a)`，也不用檢查。
- `% 16` 變成 `& 15`，省掉一次 `idiv`。向下取整的餘數才能這樣換；C 的 `%` 對負數不行。
- `a[i] + t` 的溢位檢查留著：陣列裡可能是任何 int64，沒有人能證明。

## 實測對照

```python
"""bench.py：直譯器與各組 pass 的實測對照。"""
import time
from jit import *

HASH = '''
def mix(h, x):
    return (h * 31 + x) & 65535
def main(a, n):
    h = 0
    r = 0
    while r < n:
        i = 0
        while i < len(a):
            t = (i & 255) * 8 + (i & 255) * 8
            h = mix(h, a[i] + t)
            a[i] = h % 16
            i = i + 1
        r = r + 1
    return h
'''
DOT = '''
def main(a, n):
    s = 0.5
    r = 0
    while r < n:
        i = 0
        while i < len(a):
            s = s + a[i] * a[i]
            i = i + 1
        r = r + 1
    return s
'''
CONFIGS = [('直譯器', None), ('JIT 無 pass', ()), ('+SCCP/GVN/DCE', ('scalar', 'dce')),
           ('+範圍分析', ('scalar', 'range', 'dce')), ('+e-graph', ALL)]

def measure(src, xs, passes, rounds):
    e = Engine(src, jit=passes is not None, hot=2, passes=passes or ())
    for _ in range(3): e.run(Arr(xs), 2)                       # 熱身、收集回饋、編譯
    best = 1e9
    for _ in range(7):
        a = Arr(xs); t = time.perf_counter(); e.run(a, rounds); best = min(best, time.perf_counter() - t)
    return best / rounds / len(xs) * 1e9, next((c for (pc, _), c in e.cache.items() if pc == 0), None)

if __name__ == '__main__':
    for name, src, xs in (('hash', HASH, list(range(1000))), ('dot', DOT, [i / 7 for i in range(1000)])):
        for label, passes in CONFIGS:
            ns, c = measure(src, xs, passes, 2000 if passes is not None else 2)
            print(f'{name:5s}{label:15s} {ns:9.2f} ns/元素', c and
                  f'{len(c.b):4d} bytes {sum(x[0] == "deopt" for x in c.exits):3d} 個 deopt 出口' or '')
```

```
hash 直譯器              36540.49 ns/元素
hash JIT 無 pass          18.42 ns/元素  935 bytes  12 個 deopt 出口
hash +SCCP/GVN/DCE       17.78 ns/元素  805 bytes  10 個 deopt 出口
hash +範圍分析               15.47 ns/元素  696 bytes   3 個 deopt 出口
hash +e-graph            11.73 ns/元素  653 bytes   3 個 deopt 出口
dot  直譯器              17599.44 ns/元素
dot  JIT 無 pass           8.94 ns/元素  642 bytes   6 個 deopt 出口
dot  +SCCP/GVN/DCE        8.12 ns/元素  579 bytes   5 個 deopt 出口
dot  +範圍分析                7.71 ns/元素  526 bytes   2 個 deopt 出口
dot  +e-graph             9.09 ns/元素  526 bytes   2 個 deopt 出口
```

（WSL2、Ryzen 7 5700G，7 次取最小值，量測時機器上有其他工作。）誠實地讀這張表：

- **對直譯器快上千倍，不是 JIT 特別厲害**，是直譯器特別慢：它是用 Python 寫的，等於直譯器上的直譯器。不要拿這個倍率去和真實引擎比。
- **`dot` 的最後兩行機器碼一樣大**（沒有整數運算可改寫），時間卻差了 18%。這就是本次量測的雜訊幅度。`hash` 從 18.4 到 11.7 ns 超出這個幅度，相鄰兩行的小差距則不可靠。
- **同樣的 `hash` 用 C 寫、`clang -O2 -march=x86-64-v3` 編譯是 1.31 ns/元素**，比我們快約 9 倍。C 版沒有型別標籤與溢位檢查，但主因是我們每個值都進出記憶體。
- 完整編譯一次 `hash` 約 14 ms（另一次執行量到的值）。編譯本身也要成本，所以才需要熱度門檻。

## 驗證：你怎麼知道它是對的？

### 第一層：證明規則

e-graph 的每條規則都宣稱「對所有 64 位元輸入相等」，這可以交給 SMT 求解器：

```bash
python3 fuzz.py prove 0
```

```
22 條規則通過
```

20 條靜態規則，加上乘法與取餘數的 2 的冪規則（對 k = 0 到 62 逐一證明）。注意它**沒有**證明什麼：規則引擎的實作、範圍分析、frame state、機器碼編碼，都不在範圍內。

### 第二層：差分 fuzzing

隨機產生程式，同一組輸入分別交給純直譯器與 JIT，比較回傳值（逐位元）、錯誤種類、陣列最後內容。同一個引擎連續呼叫 10 次，前面只餵整數，後面換成浮點與極端值，才會走完「熱身 → 編譯 → deopt → 重編」。

```bash
python3 fuzz.py clean 1000 0       # 種子 0–999；另外兩個行程跑 1000–1999、2000–2999
```

```
clean: 1000 個程式, 0 個不一致, {'compile': 3945, 'enter': 9991, 'deopt': 6420, 'deopting': 978, 'compiled': 995, 'ret': 3571, 'bail': 665}, 503.8s
clean: 1000 個程式, 0 個不一致, {'compile': 3926, 'enter': 9982, 'deopt': 6479, 'bail': 706, 'ret': 3503, 'deopting': 982, 'compiled': 996}, 488.9s
clean: 1000 個程式, 0 個不一致, {'compile': 3986, 'enter': 9898, 'deopt': 6530, 'ret': 3368, 'deopting': 982, 'compiled': 994, 'bail': 632}, 445.1s
```

合計 3000 個程式、30000 次呼叫，零不一致。看統計數字和看「零不一致」一樣重要：`ret` 是機器碼一路跑到 `return` 的次數。我的第一版產生器有九成的進入都在中途 deopt，等於幾乎沒測到迴圈後半段。調整產生器，讓七成程式少用浮點與大數之後，`ret` 才佔到三成以上。**fuzzer 沒找到 bug，可能是因為它沒走到那裡。**

### 第三層：突變測試

故意埋錯，看 fuzzer 抓不抓得到。`python3 fuzz.py <名稱> 2000`：

| 埋的錯 | 結果 |
|---|---|
| `checked`：把 `addo` 當環繞運算交給 e-graph | 第 4 個程式 |
| `dce`：刪掉沒人用的溢位檢查 | 第 42 個程式 |
| `gvnload`：對 load 做 GVN，忽略 store | 第 298 個程式 |
| `zero`：分不出 `0.0` 與 `-0.0` | 第 601 個程式 |
| `range`：把 `i <= len(a)` 當成安全 | 行程以 SIGSEGV 結束 |

縮小器把 `dce` 的 55 行程式縮成 7 行：

```
def main(a, x, y):
    i2 = 0
    i6 = 0
    while i6 < 8:
        u = ((1 + a[((y - i6)) & 7])) & 4095
        i6 = i6 + 1
    i2 = i2 + 1
參數 ([41, 0, -31, -93, 9223372036854775807, 63, 255, -55], 100, -90)
直譯器 (('error', 'type'), ...
JIT    (('i', 0), ...
```

### 一個真的 bug：為什麼「沒人用」的 `addo` 不能刪

`dce` 不是憑空想的突變，它是我第一版解答的寫法。當時的推理是：溢位只影響結果的型別，結果沒人用，溢位就觀察不到，所以可以刪。聽起來無懈可擊。

看上面的反例。`1 + a[4]` 溢位，直譯器得到 `float`，接著 `float & 4095` 是**型別錯誤**。JIT 這邊，`& 4095` 相信運算元是 `int`，所以它沒有副作用；`u` 沒人用，`&` 被刪；`addo` 於是也沒人用，跟著被刪。整條錯誤路徑消失了。

漏掉的是：`&` 之所以「沒有副作用」，正是**因為** `addo` 的 guard 保證了它的型別。資料上沒人用，語意上仍有人依賴。修正方式是把所有 guard 都當成 DCE 的 root。這和 [Ch 37](./37-jit-vulnerabilities.md) 的核心教訓相同：後面的最佳化相信了前面的檢查，檢查就不能單獨消失。

### 範圍分析差一，會怎樣？

把鄰居擺在陣列後面，直接看越界寫入：

```python
"""oob.py：把範圍分析的 lt 誤寫成 le，看差一如何變成越界寫入。"""
from fuzz import *

SRC = '''
def main(a, x):
    i = 0
    while i <= len(a):
        a[i] = x
        i = i + 1
    return i
'''
def trial(label):
    e = Engine(SRC, hot=1)
    a = Arr([0] * 5); a.n = a.buf[0] = 4              # 實際配置 5 格，宣稱長度 4：第 5 格當鄰居
    try: r = e.run(a, 7)
    except LangError as ex: r = f'LangError({ex})'
    print(f'{label}: {r}, 鄰居 = {a.buf[2 + 2 * 4]}')
trial('正確'); inject('range'); trial('埋錯')
```

```
正確: LangError(index), 鄰居 = 0
埋錯: 5, 鄰居 = 7
```

一個 `<` 與 `<=` 的混淆，在直譯器裡只是錯誤訊息，在 JIT 裡就是記憶體破壞。沒有例外、沒有警告，函式還正常回傳。

### W^X

載入後的程式碼頁在 `/proc/self/maps` 裡是：

```
73664e3cf000-73664e3d0000 r-xs 00000000 00:01 6792                       /dev/zero (deleted)
```

有 `x` 沒有 `w`。對它寫入一個 byte，行程立刻收到 SIGSEGV。若一開始就要求 `PROT_WRITE | PROT_EXEC`，程式一樣會動，但任何一個越界寫入都能直接改寫機器碼。

## 測試用例

除了 fuzzer，至少手動確認這些：

| 程式片段 | 輸入 | 預期 | 說明 |
|---|---|---|---|
| `return a[0] * x + 1` | `[3]`, `4` | `13` | 正常路徑 |
| 同上 | `[3]`, `2**62` | `1.3835058055282164e+19` | 溢位，deopt 後結果是 float |
| 同上 | `[1.5]`, `4` | `7.0` | 型別標籤 guard 失敗 |
| `while i <= len(a): a[i] = x` | 長度 4 | 錯誤 `index` | 邊界檢查不可刪 |
| `return x % y` | `-2**63`, `-1` | `0` | 不可觸發 SIGFPE |
| `return x % y` | `5`, `0` | 錯誤 `zero` | deopt 後由直譯器報錯 |

這些結果都在熱身後的引擎上實際跑過。

## 延伸挑戰（加分）

- **暫存器分配**：線性掃描，把內層迴圈的值留在暫存器。難點不在分配，在 deopt 出口要先把暫存器存回 frame buffer。目標是把和 C 的 9 倍差距砍半。
- **LICM 與 guard 外提**：把不變的 guard 移到迴圈前。外提後 guard 的 frame state 該指向哪個 pc？
- **load 消除**：用「中間沒有可能別名的 store」合併重複的 load，要一起處理 `chktag`（Ch 7）。
- **逃逸分析**：加入區域陣列字面值，沒逃逸就不配置；deopt 時要把它重新造出來（[Ch 32](./32-escape-analysis.md)）。
- **以 z3 驗證範圍分析的 transfer function**：對 8 位元整數窮舉或證明「輸出區間包含所有可能結果」。
- **真正的呼叫**：支援遞迴，在 IR 層 inline，deopt 時還原多個 frame。

## 本專案整合了什麼

| 課程部分 | 用在哪裡 |
|---|---|
| Part 1：SSA、支配、資料流、純量最佳化、別名 | `ir.py`、`opt.py`、活躍分析 |
| Part 2：迴圈與區間 | 迴圈 phi 的範圍、邊界檢查消除 |
| Part 3：inlining、執行回饋 | 前端展開、型別回饋、熱度門檻 |
| Part 4：e-graph、equality saturation、成本抽取 | `egraph.py` |
| Part 5：分層、OSR、guard、deopt、BCE | `jit.py`、`x64.py` |
| Part 6：fuzzing、縮小、SMT 驗證、JIT 漏洞、W^X | `fuzz.py`、`oob.py`、`install()` |
| Part 7：逐層降低 | 位元組碼 → 帶 guard 的 IR → 環繞算術 → 機器碼 |

沒用到的主要是 polyhedral、向量化、BOLT、LTO 與機器學習決策。

## 自我檢核

- [ ] 不看解答，說出 frame state 的內容，以及哪些 pass 必須維護它
- [ ] 用自己的話解釋：為什麼「沒人用的 `addo`」不能刪？你還能舉出另一個「資料上沒人用、語意上有人依賴」的例子嗎？
- [ ] 如果有人說「我的 JIT fuzz 了一百萬個程式沒問題」，你會追問哪三個數字？
- [ ] 說明為什麼 SCCP、範圍分析、e-graph 要依這個順序；換掉順序會失去什麼？
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自的取捨

## 延伸閱讀

- **[Speculation in JavaScriptCore](https://webkit.org/blog/10308/speculation-in-javascriptcore/)** — Filip Pizlo（WebKit Blog，2020）
  - **讀哪裡**：很長，先讀總覽、OSR exit 與編譯層級的段落
  - **學到什麼**：同一套「投機加退出」在產品級引擎裡的完整樣貌，包含型別推論與回饋的設計取捨
  - **前提知識**：完成本專案的 M6
- **[Maglev - V8's Fastest Optimizing JIT](https://v8.dev/blog/maglev)** — V8 團隊（2023）
  - **讀哪裡**：整篇，特別是 SSA 建構、已知節點資訊與 deopt 的部分
  - **學到什麼**：另一個用 CFG 式 SSA、偏重編譯速度的設計，和本專案的結構相當接近
  - **前提知識**：Ch 29 的 hidden class
- **[The acyclic e-graph: Cranelift's mid-end optimizer](https://cfallin.org/blog/2026/04/09/aegraph/)** — Chris Fallin（2026）
  - **讀哪裡**：動機，以及如何處理控制流程與有副作用的運算
  - **學到什麼**：我們替每棵運算樹各開一個 e-graph 來避開排程問題；產品級編譯器怎麼用一個 e-graph 處理整個函式
  - **前提知識**：Ch 24–25

你現在寫過一個會投機、會反悔、會自我驗證的最佳化編譯器。接下來最有價值的一步，是拿同樣的方法去讀一個真的：挑一個 LLVM 或 V8 的 pass，問它相信了什麼、誰替它保證、保證消失時會怎樣。

→ 回到 [課程 README](./README.md)，從還沒走過的 Part 繼續。

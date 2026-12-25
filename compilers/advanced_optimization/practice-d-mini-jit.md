# 練習 D — 有 guard 與 deopt 的 mini JIT

> **目標**：把 Ch 28–33 拼起來，寫一個真的會產生 x86-64 機器碼的分層執行引擎：直譯器收集型別回饋，計數器觸發編譯，機器碼靠 guard 投機，失敗時還原 frame 回到直譯器。完成後，你能用隨機差分測試證明「有沒有 JIT，結果都一樣」。

> **環境**：Linux x86-64、Python 3.10 以上，只用標準函式庫。本章在 WSL2 Ubuntu 22.04、Ryzen 7 5700G 上執行。機器碼用 System V 呼叫慣例，在 Windows 原生 Python 或 ARM 上不能跑。

## 背景與動機

讀完 [Ch 30](./30-speculation-deopt.md)，deopt 的概念不難複述。難的是細節：該寫回哪些暫存器？溢位時目的暫存器被覆蓋了沒？回到哪一條指令？這些問題在 V8 裡被龐大的程式碼蓋住，在兩百多行的小引擎裡則無處可躲。

Python 不適合當產品 JIT 的宿主，但很適合這個練習：語言的整數沒有上限，正好逼你處理溢位；`ctypes` 與 `mmap` 就能執行自己產生的 bytes。[期末專題](./final-project-optimizing-jit.md) 會用更完整的語言再走一次。

```
        ┌────────────── 直譯器 ──────────────┐
 call ─▶│ 執行 bytecode，記錄每條指令的型別回饋  │◀─────────────┐
        │ 函式入口與往回跳：heat += 1           │              │
        └──────────────┬────────────────────┘              │
                       │ heat ≥ hot                         │ deopt：
                       ▼                                    │ 依 frame state
        liveness ─▶ 已知小整數分析 ─▶ 產生機器碼               │ 寫回 frame，
                                      │                     │ 回傳 pc
                                      ▼                     │
        ┌────────────── 機器碼 ──────────────┐              │
        │ guard 型別、檢查溢位 ─── 失敗 ────────┼──────────────┘
        │ 正常返回                            │
        └───────────────────────────────────┘
```

## 任務規格

### 指令集

暫存器機器，暫存器 `r0`、`r1`…，前幾個是參數。值是任意 Python 物件。

| 指令 | 語意 |
|---|---|
| `const d, 常數` | `d = 常數` |
| `mov d, a` | `d = a` |
| `add` / `sub` / `mul d, a, b` | 算術，語意同 Python（整數無上限，可混浮點） |
| `lt` / `eq d, a, b` | 比較，結果是 0 或 1 |
| `jmp 標籤`、`jz a, 標籤` | 無條件跳、`a` 為假時跳 |
| `ret a` | 返回 |

### 介面

- `Function(name, nargs, text)`：把文字組譯成 bytecode，帶有 `feedback`、`deopts`、`disabled`、`jitted`。
- `VM(hot, max_deopts, jit, log, learn)` 與 `vm.call(fn, *args)`。`learn=False` 是實驗開關，讓回饋記過一次之後就不再更新。

### 值的表示

機器碼裡每個值是 64 位元的字：

```
 小整數（Smi） v：   v << 1        最低位元 0，v 的範圍是 [-2^62, 2^62 - 1]
 其他物件：        索引 << 1 | 1   最低位元 1，索引指向這次執行的物件表
```

為什麼是 2⁶²？64 位元有號數本來到 2⁶³ - 1，左移一位標記就少掉一個 bit。這個選擇有個好處：**標記過的值直接相加，結果仍是正確標記的值，而且 64 位元溢位旗標恰好就是小整數溢位**。

### 必須遵守

1. 只對**回饋全是小整數**的函式投機。看過其他型別就留在直譯器。
2. 從沒執行過的指令，機器碼放一個無條件 deopt。
3. 每個 deopt 出口只寫回**活著的**暫存器，並回到失敗的那條指令。
4. deopt 後丟掉機器碼、熱度歸零；次數到 `max_deopts` 就永久停用。
5. 支援 OSR：迴圈往回跳時也能進入機器碼。
6. **W^X**：記憶體頁不得同時可寫與可執行。先以可讀寫配置、寫入，再用 `mprotect` 改成可讀可執行。
7. 不能用組譯器或 JIT 函式庫。

### 驗收標準

- 差分測試：隨機程式在「純直譯」與「分層」下結果完全相同，包括型別。
- `sum(1000000)` 有 JIT 比沒有 JIT 快 100 倍以上。

## 期望輸出範例

正常情況，長迴圈只呼叫一次，靠 OSR 進入機器碼：

```console
[sum] 編譯 OSR 進入點 pc=3，282 bytes，{'guard': 4, '省掉': 3}
sum(100000) = 4999950000
```

邊界情況，暖機都用整數，突然來了浮點數：

```console
[poly] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[poly] deopt #1，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
poly(1.5, 1) = 3.25
[poly] 不適合投機，留在直譯器
```

## 如果你卡住了

1. **Segfault，沒有任何訊息**：先把 `Compiled.bytes` 寫到檔案，用 `objdump -D -b binary -m i386:x86-64 檔名` 反組譯。九成是 ModRM 或 REX 的欄位放反。從只有 `const` 與 `ret` 的函式開始，一次加一種指令。
2. **deopt 後結果不對**：印出 `frame`。若某個值是 `None`，是 liveness 算漏；若值「已經被算過一次」，是你先覆寫了目的暫存器才檢查。
3. **乘法差兩倍**：兩個標記過的值相乘是 `2a × 2b = 4ab`，但你要的是 `2ab`。相乘前先把其中一個右移一位。
4. **deopt 一直發生**：確認 deopt 之後那條指令由直譯器執行，並且有更新回饋。
5. **差分測試卡住不動**：檢查產生器。迴圈裡連續平方會讓整數位數指數成長，那是測試的問題，不是引擎的問題。

## 實作步驟建議

### Step 1：直譯器與回饋

先寫出能跑的直譯器，並讓每條算術與 `jz` 指令記錄看過的型別。只分兩類就夠：`"smi"`（輸入與輸出都是小整數）與 `"other"`。**輸出也要看**：兩個小整數相加可能超出範圍，那對機器碼來說就是溢位。

這份直譯器也是之後的標準答案，所以先把它測對。

### Step 2：能執行一段 bytes

```python
mem = mmap.mmap(-1, size, prot=mmap.PROT_READ | mmap.PROT_WRITE)
mem.write(code)
addr = ctypes.addressof(ctypes.c_char.from_buffer(mem))
libc.mprotect(addr, size, mmap.PROT_READ | mmap.PROT_EXEC)
```

用 `b"\x48\xC7\xC0\x2A\x00\x00\x00\xC3"`（`mov rax, 42; ret`）確認流程通了。`mem` 物件必須一直被參照著，被回收後位址就失效。

### Step 3：分析

需要兩個資料流分析（[Ch 5](./05-dataflow-analysis.md)）：

- **Liveness**，後向：執行到 `pc` 之前，哪些暫存器之後還會被讀。這就是 frame state 的內容。
- **已知小整數**，前向：走到 `pc` 時，哪些暫存器**一定**是小整數。匯合點取**交集**，因為要每條路徑都成立。guard 通過之後，該暫存器就變成已知，後面不必再查。

### Step 4：產生機器碼

每個虛擬暫存器固定對應一個實體暫存器。只用呼叫者保存的 `rcx rdx rsi r8 r9 r10 r11`，省去 push/pop；`rdi` 是 frame 位址，`rax` 當暫存。超過 7 個暫存器的函式不編譯。

一條 `add d, x, y` 的形狀：

```asm
test  x, 1          ; guard（已知是小整數就省略）
jnz   exit_pc
test  y, 1
jnz   exit_pc
mov   rax, x        ; 先在 rax 算
add   rax, y
jo    exit_pc       ; 溢位：x、y、d 都還沒被動過
mov   d, rax
```

### Step 5：deopt 出口與接回

每個可能失敗的 `pc` 在函式尾端有一段出口：把活著的暫存器寫回 frame，`rax` 放 `pc`，返回。正常返回則放 `-1`。Python 端看返回值決定結束，還是從 `pc` 接著直譯。

### Step 6：OSR 與測試

因為進入機器碼時一律從 frame 載入活著的暫存器，OSR 不需要特別的機制：把進入點設成迴圈頭的 `pc` 再編譯一份即可。最後把下面的測試跑過。

## 測試

存成 `test_minijit.py`，和你的 `minijit.py` 放在一起：

```python
# test_minijit.py：python3 test_minijit.py
import random, time
from minijit import Function, VM

SUM = """
      const r1, 0        # s
      const r2, 0        # i
      const r3, 1
loop: 
      lt  r4, r2, r0
      jz  r4, done
      add r1, r1, r2
      add r2, r2, r3
      jmp loop
done: 
      ret r1
"""
POLY = """
      mul r2, r0, r0
      add r2, r2, r1
      ret r2
"""
SQUARE = "mul r0, r0, r0\nret r0"
COLD = """
      const r2, 0
      lt  r3, r0, r2
      jz  r3, pos
      mul r0, r0, r1     # 只有負數會走到
pos:
      add r0, r0, r1
      ret r0
"""

def scenario(title): print(f"\n== {title}")

scenario("1. 迴圈暖機與 OSR")
f = Function("sum", 1, SUM); vm = VM(log=print)
print("sum(100000) =", vm.call(f, 100000)); assert f.jitted
assert vm.call(f, 10) == 45

scenario("2. 型別改變")
f = Function("poly", 2, POLY)
for i in range(150): assert vm.call(f, i, 1) == i * i + 1
print("poly(1.5, 1) =", vm.call(f, 1.5, 1))
for i in range(150): assert vm.call(f, i, 1) == i * i + 1

scenario("3. 溢位：機器碼不能弄壞輸入")
f = Function("square", 1, SQUARE)
for i in range(150): vm.call(f, i)
r = vm.call(f, 2**31 + 1); print("2^31+1 的平方 =", r); assert r == (2**31 + 1)**2
r = vm.call(f, 2**40); print("2^40 的平方 =", r); assert r == 2**80

scenario("4. 沒跑過的路徑")
f = Function("cold", 2, COLD)
for i in range(150): vm.call(f, i, 3)
print("cold(-4, 3) =", vm.call(f, -4, 3))
for i in range(150): assert vm.call(f, i - 75, 3) == (i - 72 if i >= 75 else (i - 75) * 3 + 3)
print("重新編譯後仍有效：", bool(f.jitted))

scenario("5. deopt loop：拿掉「學到教訓」")
f = Function("loopy", 2, POLY); bad = VM(hot=20, max_deopts=4, log=print, learn=False)
for i in range(200): bad.call(f, 1.5 if i % 25 == 24 else i, 1)

scenario("6. 差分測試：純直譯 vs 分層")
def random_program(rng):
    n, out = rng.randint(4, 7), []               # r0 r1 是參數，最後兩個暫存器給迴圈用
    i, t = n - 2, n - 1
    for r in range(2, n): out.append(f"const r{r}, {rng.choice([0, 1, -3, 7, 2**61, 0.5])}")
    out += [f"const r{i}, 0"]; body = range(0, n - 2)
    pick = lambda: f"r{rng.choice(body)}"
    ops = [rng.choice(["add", "sub", "lt", "eq", "mov", "skip"]) for _ in range(rng.randint(1, 4))]
    if rng.random() < 0.5: ops[0] = "mul"        # 最多一個乘法：連續平方會讓整數位數爆炸
    trips = rng.randint(3, 12 if "mul" in ops else 40)
    out += ["loop:", f"const r{t}, {trips}", f"lt r{t}, r{i}, r{t}", f"jz r{t}, done"]
    for k, op in enumerate(ops):
        if op == "mov": out.append(f"mov {pick()}, {pick()}")
        elif op == "skip": out += [f"jz {pick()}, s{k}", f"sub {pick()}, {pick()}, {pick()}", f"s{k}:"]
        else: out.append(f"{op} {pick()}, {pick()}, {pick()}")
    out += [f"const r{t}, 1", f"add r{i}, r{i}, r{t}", "jmp loop", "done:", f"ret {pick()}"]
    return "\n".join(out)

rng = random.Random(2024); compiled = deopts = calls = 0
values = [0, 1, -1, 5, 2**31, -2**62, 2**62 - 1, 2**62, 0.25, -7]
for k in range(1500):
    text = random_program(rng)
    slow, fast = Function("p", 2, text), Function("p", 2, text)
    ref, vm = VM(jit=False), VM(hot=8, log=lambda s: None)
    typical = [rng.choice([0, 1, 2, -1]) for _ in range(2)]
    for c in range(8):
        args = typical if c < 5 else [rng.choice(values) for _ in range(2)]
        def go(v, f):
            try: r = v.call(f, *args); return type(r), "nan" if r != r else r
            except OverflowError as e: return "OverflowError"      # 巨大整數轉 float
        x, y = go(ref, slow), go(vm, fast)
        assert x == y, (text, args)
        calls += 1; compiled += bool(fast.jitted)
    deopts += fast.deopts
print(f"1500 個程式、{calls} 次呼叫結果一致；其中 {compiled} 次結束時有機器碼，共 {deopts} 次 deopt")

scenario("7. 速度")
for jit in (False, True):
    f = Function("sum", 1, SUM); vm = VM(jit=jit)
    best = 1e9
    for _ in range(3):
        t = time.perf_counter(); r = vm.call(f, 1_000_000); best = min(best, time.perf_counter() - t)
    print(f"jit={jit!s:<5} {best * 1000:9.2f} ms  結果 {r}")
```

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作 minijit.py</summary>

```python
# minijit.py：直譯器 + 投機 JIT（x86-64 Linux，Python 3.10+，只用標準函式庫）
import ctypes, mmap, struct

BINOPS = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
          "lt": lambda a, b: int(a < b), "eq": lambda a, b: int(a == b)}
SMI_MIN, SMI_MAX = -2**62, 2**62 - 1          # 標記要用掉 1 bit，剩 63 bit 有號數

def is_smi(v): return type(v) is int and SMI_MIN <= v <= SMI_MAX

class Function:
    def __init__(self, name, nargs, text):
        self.name, self.nargs, self.code, labels = name, nargs, [], {}
        for line in text.strip().splitlines():
            line = line.split("#")[0].strip()
            if line.endswith(":"): labels[line[:-1]] = len(self.code)
            elif line: self.code.append(line.replace(",", " ").split())
        def arg(a):
            if a in labels: return labels[a]
            return int(a[1:]) if a[0] == "r" and a[1:].isdigit() else eval(a, {})
        self.code = [(op, *map(arg, rest)) for op, *rest in self.code]
        self.nregs = 1 + max([nargs - 1] + [r for ins in self.code for r in regs_of(ins)])
        self.feedback = [set() for _ in self.code]   # 每條指令看過的型別
        self.heat, self.deopts, self.disabled = 0, 0, False
        self.jitted = {}                             # 進入點 pc -> Compiled

def uses_defs(ins):
    op = ins[0]
    if op in BINOPS: return {ins[2], ins[3]}, {ins[1]}
    return {"const": (set(), {ins[1]}), "mov": ({ins[-1]}, {ins[1]}),
            "jmp": (set(), set()), "jz": ({ins[1]}, set()), "ret": ({ins[1]}, set())}[op]
def regs_of(ins): u, d = uses_defs(ins); return u | d
def succs(code, pc):
    op = code[pc][0]
    return {"jmp": [code[pc][-1]], "jz": [pc + 1, code[pc][-1]], "ret": []}.get(op, [pc + 1])

# ---------- 分析 ----------
def liveness(code):
    live = [set() for _ in code]                     # live[pc]：執行 pc 之前還活著的暫存器
    changed = True
    while changed:
        changed = False
        for pc in reversed(range(len(code))):
            use, define = uses_defs(code[pc])
            out = set().union(*(live[s] for s in succs(code, pc)))
            new = use | (out - define)
            if new != live[pc]: live[pc], changed = new, True
    return live

def known_smis(fn, entry):
    """前向 must 分析：到 pc 時，哪些暫存器已經證明是小整數。"""
    known, work = {entry: set()}, [entry]
    while work:
        pc = work.pop(); ins, s = fn.code[pc], set(known[pc])
        if ins[0] in (*BINOPS, "jz"):
            if not fn.feedback[pc]: continue         # 這裡會無條件 deopt，不會往下走
            s |= uses_defs(ins)[0]                   # guard 通過後就知道了
        if ins[0] in BINOPS or (ins[0] == "const" and is_smi(ins[2])): s.add(ins[1])
        elif ins[0] == "const" or (ins[0] == "mov" and ins[2] not in s): s.discard(ins[1])
        elif ins[0] == "mov": s.add(ins[1])
        for t in succs(fn.code, pc):
            new = s if t not in known else known[t] & s
            if t not in known or new != known[t]: known[t] = set(new); work.append(t)
    return known

# ---------- 組譯器 ----------
RAX, RCX, RDX, RSI, RDI, R8, R9, R10, R11 = 0, 1, 2, 6, 7, 8, 9, 10, 11
PHYS = [RCX, RDX, RSI, R8, R9, R10, R11]             # 呼叫者保存，不用 push/pop
JO, JE, JNE, JL = 0x80, 0x84, 0x85, 0x8C

class Asm:
    def __init__(self): self.b, self.labels, self.fix = bytearray(), {}, []
    def rr(self, opcode, reg, rm):                   # REX.W op r/m64, r64（暫存器對暫存器）
        self.b += bytes([0x48 | (reg >> 3) << 2 | rm >> 3, *opcode, 0xC0 | (reg & 7) << 3 | rm & 7])
    def mem(self, opcode, reg, slot):                # [rdi + 8*slot]
        self.b += bytes([0x48 | (reg >> 3) << 2, opcode, 0x80 | (reg & 7) << 3 | RDI])
        self.b += struct.pack("<i", 8 * slot)
    def imm(self, reg, v): self.b += bytes([0x48 | reg >> 3, 0xB8 | reg & 7]) + struct.pack("<q", v)
    def mov(self, d, s): d != s and self.rr([0x89], s, d)
    def test1(self, r): self.b += bytes([0x48 | r >> 3, 0xF7, 0xC0 | r & 7]) + struct.pack("<i", 1)
    def jcc(self, cc, label): self.b += bytes([0x0F, cc]); self.rel(label)
    def jmp(self, label): self.b += b"\xE9"; self.rel(label)
    def rel(self, label): self.fix.append((len(self.b), label)); self.b += bytes(4)
    def bind(self, label): self.labels[label] = len(self.b)
    def finish(self):
        for at, label in self.fix: struct.pack_into("<i", self.b, at, self.labels[label] - at - 4)
        return bytes(self.b)

libc = ctypes.CDLL(None, use_errno=True)
libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]

class Compiled:
    def __init__(self, code, consts, exits, stats):
        self.bytes, self.consts, self.exits, self.stats = code, consts, exits, stats
        size = (len(code) + mmap.PAGESIZE - 1) // mmap.PAGESIZE * mmap.PAGESIZE
        self.mem = mmap.mmap(-1, size, prot=mmap.PROT_READ | mmap.PROT_WRITE)
        self.mem.write(code)
        addr = ctypes.addressof(ctypes.c_char.from_buffer(self.mem))
        if libc.mprotect(addr, size, mmap.PROT_READ | mmap.PROT_EXEC):   # W^X：寫完才改成可執行
            raise OSError(ctypes.get_errno(), "mprotect")
        self.call = ctypes.CFUNCTYPE(ctypes.c_int64, ctypes.c_void_p)(addr)

# ---------- 編譯器 ----------
def compile_fn(fn, entry):
    """回傳 Compiled；不適合編譯就回傳 None。"""
    if fn.nregs > len(PHYS): return None
    for fb in fn.feedback:
        if fb - {"smi"}: return None                 # 看過別的型別：不投機
    a, live, known = Asm(), liveness(fn.code), known_smis(fn, entry)
    consts, exits = [], {}                           # exits：pc -> 要寫回的 (虛擬, 實體) 對照
    stats = {"guard": 0, "省掉": 0}
    P = PHYS.__getitem__
    def deopt(pc):                                   # frame state：這個 pc 還活著的暫存器在哪裡
        exits[pc] = [(v, P(v)) for v in sorted(live[pc])]
        return ("exit", pc)
    def guard_smi(pc, v):
        if v in known[pc]: stats["省掉"] += 1; return
        stats["guard"] += 1
        a.test1(P(v)); a.jcc(JNE, deopt(pc))
    for v in sorted(live[entry]): a.mem(0x8B, P(v), v)   # 從 frame 載入
    a.jmp(entry)
    for pc, ins in enumerate(fn.code):
        if pc not in known: continue                 # 從進入點走不到
        a.bind(pc); op = ins[0]
        if op in (*BINOPS, "jz") and not fn.feedback[pc]:
            a.jmp(deopt(pc)); continue               # 沒跑過，沒有依據可以投機
        if op in BINOPS:
            _, d, x, y = ins
            guard_smi(pc, x)
            if y != x: guard_smi(pc, y)
            a.mov(RAX, P(x))                         # 先算在 rax，成功才寫 d
            if op in ("add", "sub"):
                a.rr([0x01 if op == "add" else 0x29], P(y), RAX); a.jcc(JO, deopt(pc))
            elif op == "mul":
                a.b += b"\x48\xD1\xF8"               # sar rax, 1：去掉一邊的標記
                a.rr([0x0F, 0xAF], RAX, P(y)); a.jcc(JO, deopt(pc))
            else:
                a.rr([0x39], P(y), RAX)              # cmp；標記過的值大小順序不變
                a.b += bytes([0x0F, 0x9C if op == "lt" else 0x94, 0xC0])   # setl / sete al
                a.b += b"\x0F\xB6\xC0\x48\x01\xC0"   # movzx eax, al；add rax, rax 加上標記
            a.mov(P(d), RAX)
        elif op == "const":
            if is_smi(ins[2]): a.imm(P(ins[1]), ins[2] << 1)
            else: consts.append(ins[2]); a.imm(P(ins[1]), (len(consts) - 1) << 1 | 1)
        elif op == "mov": a.mov(P(ins[1]), P(ins[2]))
        elif op == "jmp": a.jmp(ins[1]); continue
        elif op == "jz":
            guard_smi(pc, ins[1])
            a.rr([0x85], P(ins[1]), P(ins[1])); a.jcc(JE, ins[2])
        elif op == "ret":
            a.mem(0x89, P(ins[1]), fn.nregs); a.imm(RAX, -1); a.b += b"\xC3"; continue
        # 其餘指令直接落到 pc+1：它一定可達，而且就是下一個被輸出的
    for pc, state in exits.items():                  # deopt 出口：寫回 frame，回傳 pc
        a.bind(("exit", pc))
        for v, p in state: a.mem(0x89, p, v)
        a.imm(RAX, pc); a.b += b"\xC3"
    return Compiled(a.finish(), consts, exits, stats)

# ---------- 執行環境 ----------
class VM:
    def __init__(self, hot=100, max_deopts=5, jit=True, log=None, learn=True):
        self.hot, self.max_deopts, self.jit = hot, max_deopts, jit
        self.log, self.learn = log or (lambda s: None), learn
    def call(self, fn, *args):
        assert len(args) == fn.nargs
        return self.interpret(fn, list(args) + [None] * (fn.nregs - fn.nargs))
    def interpret(self, fn, regs):
        pc = 0
        code = self.tier_up(fn, 0)
        while True:
            if code:                                 # 進入機器碼
                done, value = self.enter(fn, code, regs)
                if done: return value
                pc, code = value, None               # deopt：從這個 pc 用直譯器接著跑
            ins = fn.code[pc]; op = ins[0]
            if op in BINOPS:
                x, y = regs[ins[2]], regs[ins[3]]
                r = BINOPS[op](x, y)
                if self.learn or not fn.feedback[pc]:
                    fn.feedback[pc].add("smi" if is_smi(x) and is_smi(y) and is_smi(r) else "other")
                regs[ins[1]] = r
            elif op == "const": regs[ins[1]] = ins[2]
            elif op == "mov": regs[ins[1]] = regs[ins[2]]
            elif op == "ret": return regs[ins[1]]
            elif op == "jz":
                if self.learn or not fn.feedback[pc]:
                    fn.feedback[pc].add("smi" if is_smi(regs[ins[1]]) else "other")
            target = pc + 1
            if op == "jmp" or (op == "jz" and not regs[ins[1]]): target = ins[-1]
            if target <= pc: code = self.tier_up(fn, target)     # 回邊：計數，必要時 OSR
            pc = target
    def tier_up(self, fn, pc):
        if not self.jit or fn.disabled: return None
        if pc in fn.jitted: return fn.jitted[pc]
        fn.heat += 1
        if fn.heat < self.hot: return None
        code = compile_fn(fn, pc)
        if code is None:
            fn.disabled = True; self.log(f"[{fn.name}] 不適合投機，留在直譯器"); return None
        fn.jitted[pc] = code
        kind = "OSR 進入點" if pc else "函式進入點"
        self.log(f"[{fn.name}] 編譯 {kind} pc={pc}，{len(code.bytes)} bytes，{code.stats}")
        return code
    def enter(self, fn, code, regs):
        heap = list(code.consts)                     # 非小整數放這裡，frame 裡存索引
        def tag(v):
            if v is None: return 0
            if is_smi(v): return v << 1
            heap.append(v); return (len(heap) - 1) << 1 | 1
        frame = (ctypes.c_int64 * (fn.nregs + 1))(*map(tag, regs))
        untag = lambda w: heap[w >> 1] if w & 1 else w >> 1
        pc = code.call(ctypes.addressof(frame))
        if pc < 0: return True, untag(frame[fn.nregs])
        state = {v for v, _ in code.exits[pc]}
        for v in range(fn.nregs): regs[v] = untag(frame[v]) if v in state else None
        fn.jitted.clear(); fn.heat = 0; fn.deopts += 1            # 丟掉機器碼，重新暖機
        self.log(f"[{fn.name}] deopt #{fn.deopts}，回到 pc={pc} {fn.code[pc]}，"
                 f"frame={ {f'r{v}': regs[v] for v in sorted(state)} }")
        if fn.deopts >= self.max_deopts:
            fn.disabled = True; self.log(f"[{fn.name}] deopt 太多次，不再編譯")
        return False, pc
```

**解答說明**

- **frame state 就是 `exits[pc]`**：一份「虛擬暫存器 → 實體暫存器」的清單。因為值在機器碼裡維持標記格式，寫回時不必轉換。V8 會把值解開成裸整數，所以出口還要重新標記。
- **回到失敗的那條指令本身是安全的**，因為每條指令要嘛完成，要嘛什麼都沒改。這個語言沒有外部副作用，不需要 Ch 30 那種檢查點。如果加上「寫入陣列」這種指令，就要保證檢查全部在寫入之前。
- **沒有回饋的指令中斷了資料流**（`known_smis` 裡的 `continue`）。機器碼不會越過它，所以後面的 block 可能變得不可達，就不產生程式碼；匯合點少了一條邊，已知資訊也更精確。這是投機編譯器共有的好處。
- **比較不必去掉標記**：左移一位保持大小順序。`eq` 也只在兩邊都確認是小整數之後才比位元。
- **為何不處理混合型別**：一條指令看過其他型別，就整個函式放棄。真正的 JIT 會對那條指令改發通用版本。這裡選擇最小的規則，把篇幅留給 deopt。

</details>

參考實作的輸出：

```console
$ python3 test_minijit.py

== 1. 迴圈暖機與 OSR
[sum] 編譯 OSR 進入點 pc=3，282 bytes，{'guard': 4, '省掉': 3}
sum(100000) = 4999950000
[sum] 編譯 函式進入點 pc=0，252 bytes，{'guard': 1, '省掉': 6}

== 2. 型別改變
[poly] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[poly] deopt #1，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
poly(1.5, 1) = 3.25
[poly] 不適合投機，留在直譯器

== 3. 溢位：機器碼不能弄壞輸入
[square] 編譯 函式進入點 pc=0，80 bytes，{'guard': 1, '省掉': 0}
[square] deopt #1，回到 pc=0 ('mul', 0, 0, 0)，frame={'r0': 2147483649}
2^31+1 的平方 = 4611686022722355201
2^40 的平方 = 1208925819614629174706176

== 4. 沒跑過的路徑
[cold] 編譯 函式進入點 pc=0，202 bytes，{'guard': 2, '省掉': 3}
[cold] deopt #1，回到 pc=3 ('mul', 0, 0, 1)，frame={'r0': -4, 'r1': 3}
cold(-4, 3) = -9
[cold] 編譯 函式進入點 pc=0，229 bytes，{'guard': 3, '省掉': 4}
重新編譯後仍有效： True

== 5. deopt loop：拿掉「學到教訓」
[loopy] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[loopy] deopt #1，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
[loopy] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[loopy] deopt #2，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
[loopy] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[loopy] deopt #3，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
[loopy] 編譯 函式進入點 pc=0，147 bytes，{'guard': 2, '省掉': 1}
[loopy] deopt #4，回到 pc=0 ('mul', 2, 0, 0)，frame={'r0': 1.5, 'r1': 1}
[loopy] deopt 太多次，不再編譯

== 6. 差分測試：純直譯 vs 分層
1500 個程式、12000 次呼叫結果一致；其中 7313 次結束時有機器碼，共 926 次 deopt

== 7. 速度
jit=False   5345.84 ms  結果 499999500000
jit=True       1.99 ms  結果 499999500000
```

逐項值得看的地方：

- **情境 1**：OSR 版有 4 個 guard，一般版只有 1 個。從函式開頭進入時，`r1`、`r2`、`r3` 剛被 `const` 設定，已知是小整數；從迴圈中間進入時什麼都不知道，每個都要查。而且迴圈頭的交集會讓這些 guard **留在迴圈裡每圈重做**。
- **情境 3**：`2^31+1` 的平方是 2⁶² 多一點，差一點點就放得進小整數。`mul r0, r0, r0` 的目的與來源相同，是抓「先寫後查」的測試。
- **情境 4**：回到 `pc=3`，不是函式開頭。學到新路徑之後重新編譯，機器碼從 202 變成 229 bytes。
- **情境 5**：回饋不更新時，同樣的編譯與 deopt 重複四次，直到 `max_deopts` 介入。**上限只是保險絲，真正的修正是更新回饋。**
- **情境 7**：差距在 2500 到 3400 倍之間（三次執行）。這個倍率的分母是「用 Python 寫的直譯器」，只能說明移除直譯成本的效果，不能拿來和 V8 或 C 比。

## 測試用例

| 輸入 | 預期結果 | 說明 |
|---|---|---|
| `sum(100000)`，第一次呼叫 | 4999950000，且有 OSR 編譯 | 正常路徑 |
| `poly(1.5, 1)`，暖機後 | 3.25，deopt 一次 | 型別 guard |
| `square(2**31 + 1)`，暖機後 | 4611686022722355201 | 溢位，且輸入不能被破壞 |
| `cold(-4, 3)`，暖機只用正數 | -9，回到 `pc=3` | 無回饋路徑 |
| `add` 兩個 `2**62 - 1` | 直譯器接手，得到大整數 | 標記範圍的邊界 |
| `lt "a", 1` | `TypeError`，與直譯器相同 | 非法輸入：例外由直譯器丟出 |

### 測試本身夠強嗎

「全部通過」也可能表示測試太弱。我們把參考解答分別改壞七種，再跑同一份測試：

| 改壞的地方 | 被抓到？ |
|---|---|
| 先寫目的暫存器，再檢查溢位 | 是，差分測試 |
| 忘了檢查第二個運算元的型別 | 是，差分測試 |
| 乘法忘了檢查溢位 | 是，情境 3 |
| frame state 少寫一個暫存器 | 是，情境 2（直譯器拿到 `None`） |
| deopt 後回到下一條指令 | 是，情境 3 |
| 匯合點用聯集而不是交集 | 是，差分測試 |
| `sub` 的運算元反過來 | 是，差分測試 |

這種做法叫變異測試（mutation testing）。七個裡有四個是**手寫情境抓不到、隨機程式才抓到**的。請對你自己的實作也做一次。

## 延伸挑戰（加分）

- **把 guard 移出迴圈**：情境 1 的 OSR 版每圈重查型別。試試 loop peeling：先放一份只跑一圈的本體，第二份開始所有值都已知。比較兩版的 `guard` 計數與時間。
- **範圍分析**：用 [Ch 33](./33-range-analysis-bce.md) 的 `ranges.py` 證明某些 `add` 不會溢位，省掉 `jo`。然後故意把範圍算錯一格，看差分測試多久會發現。
- **陣列**：加入 `load d, a, i` 與 `store a, i, v`，含邊界檢查。`store` 是副作用，先想清楚 deopt 點該放在哪裡。
- **通用路徑**：看過其他型別的指令，不放棄整個函式，改成呼叫一個 Python callback。注意呼叫前後哪些實體暫存器會被破壞。
- **投機浮點**：加入 `"float"` 回饋，用 SSE2 的 `addsd`。你需要一種新的值表示法，因為 64 位元的 double 塞不進 63 bits。

## 自我檢核

- [ ] 能指著自己的程式碼說出 frame state 存在哪裡、由誰產生、由誰使用
- [ ] 能解釋為什麼 liveness 用聯集、已知小整數用交集
- [ ] 能說明為什麼小整數的範圍是 2⁶² 而不是 2⁶³
- [ ] 能不靠測試，指出「先寫後查」在哪些指令上會出錯、哪些不會
- [ ] 說出自己的實作與參考解答的一個差異，以及各自的代價

## 延伸閱讀

- **[How to JIT — an introduction](https://eli.thegreenplace.net/2013/11/05/how-to-jit-an-introduction)** — Eli Bendersky（2013）
  - **讀哪裡**：整篇，特別是把記憶體從可寫改成可執行的段落
  - **能學到什麼**：Step 2 的 C 語言版本。會 C 就能看
- **[mprotect(2)](https://man7.org/linux/man-pages/man2/mprotect.2.html)** — Linux man-pages
  - **讀哪裡**：DESCRIPTION 與 ERRORS
  - **能學到什麼**：位址必須對齊頁面邊界等限制，除錯 `mprotect` 失敗時要查
- **[Correctness of Speculative Optimizations with Dynamic Deoptimization](https://arxiv.org/abs/1711.03050)** — Flückiger 等，POPL（2018）
  - **讀哪裡**：引言與例子
  - **能學到什麼**：做完這個練習後再讀，你會認出 `exits` 對應到論文裡的哪個構造

你剛剛用差分測試與變異測試保證了自己的 JIT。下一個 Part 從另一頭開始：當別人的最佳化器出錯時，怎麼看出來、怎麼縮小、怎麼證明。

→ [Ch 34 Miscompile 解剖與最小化](./34-miscompile-anatomy.md)

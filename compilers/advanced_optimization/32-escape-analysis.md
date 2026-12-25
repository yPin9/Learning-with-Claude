# Ch 32 — 逃逸分析與 scalar replacement

> **目標**：能判斷一個物件的參照會不會離開目前的函式，說明編譯器怎麼把不會離開的物件拆成區域變數，並用**實際配置的 bytes 數**驗證它有沒有發生。

> **環境**：Node 26.15.1（V8 14.6.202.34）、GraalVM CE 25（JDK 25.0.5）、clang/opt 23.1.8，WSL2 Ubuntu 22.04。GraalVM 不在 Ch 0 的安裝清單裡，只有本章的 Java 段落用到；想自己跑，從 [graalvm-ce-builds 的 releases](https://github.com/graalvm/graalvm-ce-builds/releases) 下載 linux-x64 的壓縮檔，解壓即可用。

## 為什麼需要這個？

高階語言鼓勵寫小物件：

```js
const p = new Vec(a, 1).add(new Vec(2, 3));
return p.x + p.y;
```

這兩行在概念上配置三個物件，其中沒有一個活過這個函式。真正需要的計算是兩三個整數加法。但照字面執行，每個物件都要：

1. 從 heap 切一塊記憶體，填標頭與欄位。
2. 讀回剛剛寫進去的值。
3. 之後讓垃圾回收器處理。

第 1 步在現代 runtime 很便宜，通常是移動一個指標。貴的是附帶效果：快取被填滿短命資料，GC 更常發動，而且**寫進記憶體再讀出來**會切斷編譯器的常數傳播與範圍分析。

手動解法是把物件拆成區域變數 `px`、`py`。程式變醜，抽象也沒了。更早的方案是讓語言提供 stack 物件（C 的 struct、C# 的 `struct`），把決定權交給寫程式的人；寫錯了，就是指向已消失 stack frame 的懸空指標。

另一條路是讓編譯器自己證明「這個物件不會離開」，再替你拆。這個證明就是**逃逸分析（escape analysis）**。1999 年 Choi 等人為 Java 提出的版本是經典起點。

## 先建立直覺

把物件的參照想成辦公室鑰匙。你在會議室裡打了一把鑰匙：

- 只有你用，散會就丟：根本不必真的打，記住「門號 302」就好。
- 交給會議室裡的同事用一下，他當場還你：看得到全程，也沒問題。
- 掛到走廊的公用鑰匙架、寄給別人、帶出會議室：你再也不知道誰會用它，鑰匙必須真的存在。

「離開會議室」就是**逃逸（escape）**。

| 層級 | 意思 | 例子 | 可以做什麼 |
|---|---|---|---|
| **NoEscape** | 參照不離開這個方法（與它 inline 進來的程式碼） | `const p = {x, y}; return p.x` | scalar replacement、stack 配置、去掉鎖 |
| **ArgEscape** | 傳給被呼叫者，但不會被存起來或流到別的執行緒 | 傳給一個只讀欄位的函式 | 不能拆掉物件，可以去鎖；有些實作可放 stack |
| **GlobalEscape** | 存進全域、存進已逃逸的物件、當成回傳值 | `cache = p; return p` | 必須真的在 heap 上 |

這是 Choi 等人的三層分類，HotSpot C2 也沿用這些名字。注意「回傳」對目前這個方法是逃逸，但若它被 inline 進呼叫者，回傳就變成區域指派。所以**逃逸分析的效果高度依賴 inlining**（[Ch 18](./18-inlining-cost-model.md)）。

比喻的限制：鑰匙給人看一眼沒關係，物件卻有**身分（identity）**。`p === q` 這類比較問的是「是不是同一個」，拆成欄位後要能照樣回答。

## Scalar replacement：物件消失之後

一般人以為逃逸分析的成果是「把物件改放 stack」。多數 JIT 做的是更徹底的 **scalar replacement**：連記憶體都不要，每個欄位變成一個 SSA 值。

```
 原本                          拆開之後               再經過一般最佳化
 p = alloc Vec                 p_x = i & 7
 p.x = i & 7                   p_y = 1
 p.y = 1                       r = p_x + p_y          r = (i & 7) + 1
 r = p.x + p.y
```

中間那欄一出現，[Ch 6](./06-scalar-optimizations.md) 的常數傳播與 GVN 就全部能用了。**第二步的收益常比省下配置本身還大。**

為什麼不選 stack 配置？物件放 stack 仍然要寫入再讀出，GC 還得認得 stack 上的物件，而且物件標頭照樣要填。只有在位址真的需要存在（例如用變數當索引的小陣列）時，stack 配置才有優勢。

### 欄位在分支匯合時

欄位值在兩條路徑上不同怎麼辦？和 SSA 變數一樣，插入 phi：

```
 if (c) p.x = 1; else p.x = 2;       →      p_x = φ(1, 2)
```

這是**同一個物件，不同欄位值**，沒有困難。麻煩的是反過來，**不同物件流進同一個變數**：

```js
let p;
if (i & 1) p = new Vec(i & 7, 1); else p = new Vec(1, i & 7);
return p.x + p.y;
```

這裡是物件參照的 phi。要拆開就得改寫成「欄位的 phi」，編譯器要多做一步。下面會看到有些做了，有些沒做。

## 量測：數 bytes，不要數時間

時間會受 GC 時機影響，配置量不會。JVM 能精確回報每個執行緒配置了多少，所以從 Java 開始：

```java
import java.lang.management.ManagementFactory;
public class Esc {
    static final class Vec {
        final int x, y;
        Vec(int x, int y) { this.x = x; this.y = y; }
        Vec add(Vec o) { return new Vec(x + o.x, y + o.y); }
    }
    static Object leak;
    static int none(int i)  { Vec p = new Vec(i & 7, 1).add(new Vec(2, 3)); return p.x + p.y; }
    static int rare(int i)  { Vec p = new Vec(i & 7, 1); if ((i & 1023) == 0) leak = p; return p.x + p.y; }
    static int always(int i){ Vec p = new Vec(i & 7, 1); leak = p; return p.x + p.y; }
    static int merge(int i) { Vec p = (i & 1) != 0 ? new Vec(i & 7, 1) : new Vec(1, i & 7); return p.x + p.y; }
    interface F { int f(int i); }
    static int sink;
    static void measure(String name, F f) {
        var mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        final int n = 1 << 20;
        double per = 0;
        for (int r = 0; r < 200; r++) {           // 前面幾輪暖機，只留最後一輪
            long b = mx.getCurrentThreadAllocatedBytes();
            for (int i = 0; i < n; i++) sink += f.f(i);
            per = (mx.getCurrentThreadAllocatedBytes() - b) / (double) n;
        }
        System.out.printf("%-7s %7.3f bytes/次%n", name, per);
    }
    public static void main(String[] a) {
        switch (a[0]) {
            case "none" -> measure("none", Esc::none);
            case "rare" -> measure("rare", Esc::rare);
            case "always" -> measure("always", Esc::always);
            case "merge" -> measure("merge", Esc::merge);
        }
    }
}
```

```console
$ javac Esc.java
$ for c in none rare always merge; do java Esc $c; done                          # Graal
$ for c in none rare always merge; do java -Djdk.graal.PartialEscapeAnalysis=false Esc $c; done
$ for c in none rare always merge; do java -XX:-UseJVMCICompiler Esc $c; done    # 改用 C2
$ for c in none rare; do java -XX:-UseJVMCICompiler -XX:-DoEscapeAnalysis Esc $c; done
```

單位是 bytes／次：

| 情境 | Graal | Graal，關掉 PEA | C2 | C2，關掉 EA |
|---|---:|---:|---:|---:|
| `none`：三個物件都不逃逸 | 0.000 | 72.000 | 0.000 | 72.000 |
| `rare`：1/1024 的機率逃逸 | **0.023** | 24.000 | **24.000** | 24.000 |
| `always`：每次逃逸 | 24.000 | 24.000 | 24.000 | （未測） |
| `merge`：兩個物件匯合 | 0.000 | 24.000 | 0.000 | （未測） |

每個 `Vec` 佔 24 bytes，`none` 有三個，關掉分析時正好 72。分析有效時是**精確的 0**，不是「少很多」。

`rare` 那一列是本章的主角。

## 底層機制：partial escape analysis

一般的逃逸分析問：「這個物件**有沒有任何一條路徑**會逃逸？」`rare` 裡有，雖然 1024 次才一次，整個物件就被判定逃逸，每次都配置。C2 的 24.000 就是這個結果。

Stadler、Würthinger、Mössenböck 在 2014 年為 Graal 提出**部分逃逸分析（Partial Escape Analysis，PEA）**，把問題改成：「**在每個程式點上**，這個物件逃逸了沒？」沒逃逸前它是**虛擬物件（virtual object）**，只存在於編譯器的筆記裡；走到真的會外流的那條路，才在那裡把它配置出來，稱為 **materialization**。

```
        p = new Vec          筆記：p = {x: i&7, y: 1}，還沒配置
             │
      (i & 1023) == 0 ?
        ┌────┴──────┐
       yes          no
        │            │
  真的配置 p         什麼都不做          ← 1023/1024 走這裡
  leak = p           │
        └────┬──────┘
         p.x + p.y   （值早已知道，不必讀記憶體）
```

量到的 0.023 是 24 ÷ 1024 = 0.0234，與「只在 1/1024 的路徑上配置」完全吻合。

為什麼能這樣做？在配置點與逃逸點之間，沒有別人看得到這個物件，所以**延後配置無法被觀察到**。這和 [Ch 31](./31-sea-of-nodes.md) 排程中「把運算往下沉到需要它的分支」是同一個想法，只是下沉的是整個物件。

### 做一個小的

演算法是一次前向走訪，維護「虛擬物件 → 欄位目前的值」：

- `new`：不輸出任何東西，只記筆記。
- `set`：改筆記。`get`：直接把筆記裡的值給出去。
- 會外流的操作：先輸出 `new`，把筆記內容寫進去，再輸出該操作。
- 分支：兩邊各帶一份筆記走。匯合時若一邊已配置、另一邊還是虛擬，而且**之後還會用到**，那就在另一邊的尾端也補上配置。

```python
# pea.py：在一條線性路徑加上分支的小 IR 上，比較一般與部分逃逸分析
# 指令：("new", p, {欄位}) ("get", d, p, f) ("set", p, f, v) ("leak", p) ("if", cond, [then], [else])
def full_ea(prog):
    """不看控制流：任何地方逃逸過，就是逃逸。"""
    out = set()
    def walk(code):
        for ins in code:
            if ins[0] == "leak": out.add(ins[1])
            if ins[0] == "if": walk(ins[2]); walk(ins[3])
    walk(prog)
    return out

def used(code):
    names = set()
    for ins in code:
        if ins[0] in ("set", "leak"): names.add(ins[1])
        if ins[0] == "get": names.add(ins[2])
        if ins[0] == "if": names |= used(ins[2]) | used(ins[3])
    return names

def partial(prog, virtual=None, after=frozenset()):
    """virtual：物件 -> 欄位目前的值（還沒配置）。回傳 (新程式, 出口的 virtual)。"""
    virtual, out = {p: dict(f) for p, f in (virtual or {}).items()}, []
    for k, ins in enumerate(prog):
        op, p = ins[0], ins[1]
        if op == "new": virtual[p] = dict(ins[2])
        elif op == "set" and p in virtual: virtual[p][ins[2]] = ins[3]
        elif op == "get" and ins[2] in virtual: out.append(("mov", p, virtual[ins[2]][ins[3]]))
        elif op == "leak" and p in virtual:
            out += [("new", p, virtual.pop(p)), ins]        # 到這裡才真的配置
        elif op == "if":
            later = used(prog[k + 1:]) | after                # 匯合之後還會用到的物件
            (a, va), (b, vb) = (partial(arm, virtual, later) for arm in ins[2:])
            for q in list(virtual):
                if q in later and (q in va) != (q in vb):   # 一邊已配置：另一邊也得配置
                    side, v = (a, va) if q in va else (b, vb)
                    side.append(("new", q, v.pop(q)))
            # 兩邊都還是虛擬，但欄位值不同：這個小模型直接配置，不插入 phi
            for q in [q for q in va if q in vb and va[q] != vb[q] and q in later]:
                a.append(("new", q, va.pop(q))); b.append(("new", q, vb.pop(q)))
            virtual = {q: f for q, f in va.items() if q in vb}
            out.append(("if", p, a, b))
        else: out.append(ins)
    return out, virtual

def run(prog, env):
    env, heap, n, seen = dict(env), {}, 0, []
    val = lambda v: env[v] if isinstance(v, str) else v
    def go(code):
        nonlocal n
        for ins in code:
            op = ins[0]
            if op == "new": n += 1; heap[ins[1]] = {f: val(v) for f, v in ins[2].items()}
            elif op == "get": env[ins[1]] = heap[ins[2]][ins[3]]
            elif op == "set": heap[ins[1]][ins[2]] = val(ins[3])
            elif op == "mov": env[ins[1]] = val(ins[2])
            elif op == "leak": seen.append(dict(heap[ins[1]]))
            elif op == "if": go(ins[2] if val(ins[1]) else ins[3])
    go(prog)
    return n, seen, {k: v for k, v in env.items() if k.startswith("r")}

def show(code, pad="  "):
    for ins in code:
        if ins[0] == "if":
            print(f"{pad}if {ins[1]}:"); show(ins[2], pad + "  ")
            print(f"{pad}else:"); show(ins[3] or [("nop",)], pad + "  ")
        else: print(pad + " ".join(map(str, ins)))

rare = [("new", "p", {"x": "i", "y": 1}), ("set", "p", "y", 5),
        ("get", "r1", "p", "x"), ("if", "cond", [("leak", "p")], [])]
late = rare + [("get", "r2", "p", "y")]                     # 分支之後又讀一次
for name, prog in (("rare", rare), ("late", late)):
    new, _ = partial(prog)
    print(f"== {name}：一般分析判定逃逸 {full_ea(prog)}，轉換後")
    show(new)
    for cond in (0, 1):
        a, b = run(prog, {"i": 7, "cond": cond}), run(new, {"i": 7, "cond": cond})
        assert a[1:] == b[1:]
        print(f"  cond={cond}：配置 {a[0]} → {b[0]}，外流內容 {b[1]}")
```

```console
$ python3 pea.py
== rare：一般分析判定逃逸 {'p'}，轉換後
  mov r1 i
  if cond:
    new p {'x': 'i', 'y': 5}
    leak p
  else:
    nop
  cond=0：配置 1 → 0，外流內容 []
  cond=1：配置 1 → 1，外流內容 [{'x': 7, 'y': 5}]
== late：一般分析判定逃逸 {'p'}，轉換後
  mov r1 i
  if cond:
    new p {'x': 'i', 'y': 5}
    leak p
  else:
    new p {'x': 'i', 'y': 5}
  get r2 p y
  cond=0：配置 1 → 1，外流內容 []
  cond=1：配置 1 → 1，外流內容 [{'x': 7, 'y': 5}]
```

`set p.y 5` 發生在分支前，也正確反映在延後配置的初始內容裡。我們另外用 5000 個隨機程式比對轉換前後的回傳值與外流內容，結果一致，配置次數也從未增加（總數 40000 降到 14008）。

`late` 說明一件容易忽略的事：分支**之後**只多讀了一次 `p.y`，冷路徑的好處就沒了，因為匯合後 `p` 必須是一個確定存在的物件。但 Java 的 `rare` 也在分支後讀 `p.x + p.y`，Graal 仍然做到 0.023。它的整體管線能讓那些讀取不再需要物件；最可能是讀取已被換成先前寫入的已知值，這一點我們沒有逐階段確認。這也說明 PEA 要和其他最佳化交替進行，單獨跑一次通常不夠。

## V8 的情況

V8 沒有「每執行緒配置 bytes」的介面，我們把新生代開大避免中途 GC，量 heap 使用量的差：

```js
// node --allow-natives-syntax --max-semi-space-size=64 --min-semi-space-size=64 esc.js <情境>
class Vec {
  constructor(x, y) { this.x = x; this.y = y; }
  add(o) { return new Vec(this.x + o.x, this.y + o.y); }
}
let leak = null;
const cases = {
  noalloc(i) { return (i & 7) + 1; },
  one(i) { const p = new Vec(i & 7, 1); return p.x + p.y; },
  lit(i) { const p = { x: i & 7, y: 1 }; return p.x + p.y; },
  two(i) { const p = new Vec(i & 7, 1), q = new Vec(2, 3); return p.x + q.y; },
  add1(i) { const p = new Vec(i & 7, 1), q = new Vec(2, 3); const r = new Vec(p.x + q.x, p.y + q.y); return r.x + r.y; },
  dbl(i) { const p = new Vec((i & 7) + 0.5, 1.5); return (p.x + p.y) | 0; },
  none(i) {                              // 不逃逸
    const p = new Vec(i & 7, 1).add(new Vec(2, 3));
    return p.x + p.y;
  },
  global(i) {                            // 存進全域變數
    const p = new Vec(i & 7, 1);
    leak = p;
    return p.x + p.y;
  },
  ret(i) { return new Vec(i & 7, 1); },  // 傳回呼叫者
  rare(i) {                              // 1/1024 的路徑才逃逸
    const p = new Vec(i & 7, 1);
    if ((i & 1023) === 0) leak = p;
    return p.x + p.y;
  },
  merge(i) {                             // 兩個物件在 phi 匯合
    let p;
    if (i & 1) p = new Vec(i & 7, 1); else p = new Vec(1, i & 7);
    return p.x + p.y;
  },
};
const f = cases[process.argv[2]];
%NeverOptimizeFunction(loop);
function loop(n) { let s; for (let i = 0; i < n; i++) s = f(i); return s; }
for (let k = 0; k < 40; k++) loop(5000);
const N = 200000;
const before = process.memoryUsage().heapUsed;
loop(N);
const after = process.memoryUsage().heapUsed;
console.log(`${process.argv[2].padEnd(7)} ${((after - before) / N).toFixed(1).padStart(6)} bytes/次  Turbofan=${%ActiveTierIsTurbofan(f)}`);
```

```console
$ node --allow-natives-syntax --max-semi-space-size=64 --min-semi-space-size=64 esc2.js one
one        0.0 bytes/次  Turbofan=true
```

| 情境 | 預設（Turbofan） | `--no-turbo-escape` | `--no-turbofan`（Maglev） |
|---|---:|---:|---:|
| `one`：一個 class 實例 | 0 | 0 | 40 |
| `lit`：一個物件字面值 | 0 | 40 | 40 |
| `add1`：三個 `Vec`，手動相加 | 0 | 40 | 120 |
| `none`：三個 `Vec`，呼叫 `.add` | **40** | 120 | 120 |
| `global`、`ret`：確實逃逸 | 40 | 40 | 40 |
| `rare`：1/1024 逃逸 | 40 | 40 | 40 |
| `merge`：兩個物件匯合 | 40 | 40 | 40 |

這裡的 `Vec` 是 40 bytes：24 bytes 標頭加兩個 8-byte 欄位。讀這張表：

- **`rare` 與 `merge` 都沒被消除。** 結果與「不做部分逃逸、不處理物件的 phi」相符。
- **`one` 關掉逃逸分析仍是 0**，因為 load elimination 先把讀取換掉，剩下沒人用的配置也被移除。消除配置的不一定是逃逸分析。
- **`none` 剩下一個 40，和 `add1` 的 0 不同。** 兩者的計算相同，差別是 `none` 透過 method 呼叫。我們從 `--trace-turbo` 確認 `add` 與三個建構子都已 inline，圖上留下的是第一個物件的配置。改寫成獨立函式 `add2(a, b)` 則得到 0。**原因我們沒有查出來。** 這正是要量測而不是推論的理由。

另外，準備接替 Turbofan 的 Turbolev 在這個 V8 版本還沒有對應的階段：加上 `--turbolev` 後 `lit` 是 40、`none` 是 120。V8 主幹在 2026 年 7 月才提交 Turbolev 的逃逸分析，到年底仍標為實驗性。

### 時間與 GC

```js
class Vec { constructor(x, y) { this.x = x; this.y = y; } }
function lit(i) { const a = { x: i & 7, y: 1 }, b = { x: 2, y: 3 }; const p = { x: a.x + b.x, y: a.y + b.y }; return p.x + p.y; }
function run(n) { let s = 0; for (let i = 0; i < n; i++) s = (s + lit(i)) | 0; return s; }
let best = 1e9, r; for (let k = 0; k < 300; k++) { const t = performance.now(); r = run(100000); best = Math.min(best, performance.now() - t); }
console.log((best * 10).toFixed(2), "ns/次", r);
```

| | ns／次（三次） | Scavenge 次數 |
|---|---|---:|
| 預設 | 0.58、0.59、0.60 | 23 |
| `--no-turbo-escape` | 4.98、5.20、5.39 | 1167 |

這個極端例子差了約 9 倍。Scavenge 是新生代 GC。預設組仍有 23 次，推測來自最佳化之前那段暖機，未逐次確認。實際應用裡，熱點很少只有配置，不要期待這種倍率。

## Deopt 遇上不存在的物件

[Ch 30](./30-speculation-deopt.md) 說 guard 失敗要還原直譯器的 frame。如果 frame 裡應該有一個 `p`，而 `p` 從未配置，要還原成什麼？

答案是把筆記帶著走。V8 在逃逸分析之後，把 frame state 裡的物件參照換成「怎麼重建它」的描述。下面取自 `none` 的 `V8.TFEscapeAnalysis` 階段：

```console
300 ObjectState[id:1, size:5]                     v=[113, 269, 269, 38, 39]
301 StateValues[sparse:.^^^..]                    v=[117, 92, 300]
302 FrameState[UNOPTIMIZED_FRAME, 44, Ignore, 0x  v=[9, 301, 11, 4, 70]
```

`ObjectState` 有五格，依序是 map（113）、properties（269）、elements（269）、`x`（節點 38，常數 2）、`y`（節點 39，常數 3）。5 × 8 = 40 bytes，對得上物件大小。真的 deopt 時，deoptimizer 照這份描述**補配置**一個物件，填好欄位，再放進直譯器 frame。

`id:1` 也有用途。同一個物件可能出現在 frame 的好幾個位置，甚至在好幾層 inline 的 frame 裡，重建時必須是**同一個**，否則 `===` 會給出錯誤答案。後續的引用因此寫成 `ObjectId[1]`。

所以**只出現在 frame state 裡的使用不算逃逸**。如果算，JIT 裡幾乎每個物件都會逃逸，因為到處是 deopt 點。

## LLVM 的對照：SROA

C 沒有 GC，但有同樣的問題：struct 放在 `alloca` 裡，要拆成 SSA 值才好最佳化。LLVM 的 **SROA（Scalar Replacement of Aggregates）** 負責這件事。

```c
#include <stdlib.h>
struct Vec { int x, y; };
void sink(struct Vec *p);

int local(int i) {                 /* 指標不外流 */
  struct Vec p = { i & 7, 1 }, q = { 2, 3 };
  struct Vec r = { p.x + q.x, p.y + q.y };
  return r.x + r.y;
}
int escape(int i) {                /* 位址交給看不見的函式 */
  struct Vec p = { i & 7, 1 };
  sink(&p);
  return p.x + p.y;
}
int rare(int i) {                  /* 只有少數路徑外流 */
  struct Vec p = { i & 7, 1 };
  if ((i & 1023) == 0) sink(&p);
  return p.x + p.y;
}
int heap(int i) {                  /* malloc 也可以消掉 */
  struct Vec *p = malloc(sizeof *p);
  p->x = i & 7; p->y = 1;
  int s = p->x + p->y;
  free(p);
  return s;
}
```

```console
$ clang -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -S -emit-llvm sroa.c -o s0.ll
$ opt -passes=sroa -S s0.ll
define dso_local i32 @local(i32 noundef %i) #0 {
entry:
  %and = and i32 %i, 7
  %q.sroa.0.0.copyload = load i32, ptr @__const.local.q, align 4
  %q.sroa.2.0.copyload = load i32, ptr getelementptr inbounds (i8, ptr @__const.local.q, i64 4), align 4
  %add = add nsw i32 %and, %q.sroa.0.0.copyload
  %add7 = add nsw i32 1, %q.sroa.2.0.copyload
  %add10 = add nsw i32 %add, %add7
  ret i32 %add10
}
```

三個 `alloca` 全沒了，名字裡的 `.sroa.0`、`.sroa.2` 是拆出來的片段。完整的 `-O2` 再把常數折進去，剩下 `(i & 7) + 6`。

`rare` 在 `-O2` 之後：

```llvm
entry:
  %p = alloca %struct.Vec, align 4
  ...
  store i32 %and, ptr %p, align 4
  store i32 1, ptr %y, align 4
  br i1 %cmp, label %if.then, label %if.end
if.then:
  call void @sink(ptr noundef nonnull %p)
  %.pre = load i32, ptr %p, align 4
  ...
if.end:
  %0 = phi i32 [ %.pre5, %if.then ], [ 1, %entry ]
  %1 = phi i32 [ %.pre, %if.then ], [ %and, %entry ]
```

`alloca` 與兩個 store 留在 entry，每次都執行；冷路徑不重讀，則是 [Ch 19](./19-pre-lazy-code-motion.md) 那類 load 冗餘消除的功勞。**這裡沒有把整個物件下沉到冷分支。** 對 C 來說損失小，因為 stack 空間在函式進入時一次就配好了。

`heap` 那個 `malloc`/`free` 在 `-O2` 整個消失，變成 `(i & 7) + 1`。LLVM 認得配置函式，能證明指標沒有外流就把成對呼叫刪掉。這也意味著：**別期待編譯後的程式還會呼叫你寫的 `malloc`。**

擋住 SROA 的另一個常見原因是變數索引：

```c
int pick(int i, int c) { int t[4] = { 1, i, i + 1, 9 }; return t[c & 3]; }
```

`-O2` 的結果仍有 `alloca [4 x i32]`。「第 `c & 3` 格」沒辦法對應到單一 SSA 值。改成 `switch` 或一串條件式，就回到 SSA 的世界。

## 對比與取捨

| 方案 | 粒度 | 成本 | 誰用 |
|---|---|---|---|
| 不分析，靠快速配置與分代 GC | — | 每次都配置 | 直譯層、Baseline |
| 與控制流無關的逃逸分析 | 整個方法一個答案 | 編譯便宜；一條冷路徑就全盤皆輸 | HotSpot C2 |
| 部分逃逸分析 | 每個程式點 | 要在匯合點協調狀態、反覆迭代 | Graal |
| 由程式設計師指定 | struct、值型別 | 語意不同（複製而非共用） | C、C#、Go 的值 |
| SROA | 每個 `alloca` 片段 | 只處理 stack 物件 | LLVM |

C2 在 `merge` 得到 0，靠的是 JDK-8287061 加入的分配匯合處理（2023 年 7 月併入主幹）。關掉 `-XX:-ReduceAllocationMerges`（需要 `-XX:+UnlockDiagnosticVMOptions`）就變回 24.000。同一個引擎隔幾個版本，答案就不同。

## 踩雷集錦

1. **「逃逸分析就是把物件放到 stack」**：多數 JIT 做的是 scalar replacement，物件完全不存在。
2. **「只在錯誤處理時才外流，沒關係」**：沒有 PEA 的編譯器會因為那一條 `log(p)` 而每次都配置。把冷路徑抽成接收欄位值的函式，例如 `logPoint(p.x, p.y)`，可以繞開。
3. **「傳給函式一定逃逸」**：被 inline 就不算。相對地，一個超過 inline 預算的小工具函式可能讓整串物件都活過來。
4. **「配置次數變少，一定是逃逸分析的功勞」**：`one` 的例子裡，關掉它還是 0。
5. **「物件池一定比較快」**：把短命物件放進池子，等於親手讓它 GlobalEscape，scalar replacement 就沒機會了。先量配置量再決定。
6. **「消掉配置不會影響正確性」**：身分比較、deopt 重建、欄位的初始值，漏掉任何一項都是 miscompile。V8 在 2017 年因為一個安全性漏洞，直接在 Chrome 61 關閉舊版逃逸分析，等新的實作在下一版上線。

## 進階：再往深一層

- **鎖消除（lock elision）**：NoEscape 的物件不可能被別的執行緒看到，對它加鎖沒有效果，可以刪掉。ArgEscape 也適用。
- **跨方法的摘要**：不 inline 時，可以替每個函式算「第 k 個參數會不會外流」。LLVM 函式參數上的 `captures(none)` 就是這種摘要，`-O2` 會由分析自動推得（編譯 [Ch 33](./33-range-analysis-bce.md) 的 `bce.c` 就看得到）。它也幫助別名分析（[Ch 7](./07-alias-analysis.md)）。
- **反過來害人的情況**：scalar replacement 把一個物件換成好幾個同時存活的值，暫存器不夠時會 spill，等於在 stack 上重新存一份。大型物件或欄位很多的陣列通常設有上限，C2 的 `EliminateAllocationArraySizeLimit` 預設就是 64。

## 動手練習

1. 在 `Esc.java` 加一個 `identity` 情境：配置兩個 `Vec`，回傳 `a == b ? 1 : 0`。預測 Graal 與 C2 的配置量，再執行。
2. 在 `pea.py` 讓「兩邊都是虛擬、但欄位值不同」的情況產生欄位的 phi，而不是直接配置。你需要新增一種在分支尾端寫入新變數的指令。

<details>
<summary>提示</summary>

對每個不同的欄位取一個新名字 `t`，在 then 尾端加 `("mov", t, 值1)`，在 else 尾端加 `("mov", t, 值2)`，然後把匯合後筆記裡的欄位值設成 `t`。這就是用 mov 實作 phi，也就是 SSA 解構的做法。記得確認 `t` 不會撞名。

</details>

3. 把 `esc2.js` 的 `rare` 改寫，讓 V8 也只在冷路徑配置：在分支裡重新 `new` 一個物件，主路徑只用區域變數。量測確認。

## 本章重點整理

- 逃逸分析判斷參照會不會離開可見範圍；不離開的物件可以拆成欄位的 SSA 值。
- 一般分析對整個方法只有一個答案；部分逃逸分析逐點判斷，把配置延後到真正外流的路徑。
- JIT 要在 frame state 裡記錄重建方法，deopt 時才補配置。
- 用 bytes／次驗證，不要用時間猜。

## 自我檢核

- [ ] 給你一個函式，能指出每個物件的逃逸層級與造成逃逸的那一行
- [ ] 不看圖，解釋 0.023 這個數字怎麼來的
- [ ] 能說明為什麼「分支之後多讀一次欄位」會影響 PEA 的效果
- [ ] 同事想用物件池減少 GC，你會先請他量什麼？
- [ ] 能說出 LLVM SROA 與 JIT 的 scalar replacement 各自不必處理的難題

## 延伸閱讀

### 論文

- **[Partial Escape Analysis and Scalar Replacement for Java](https://ssw.jku.at/Research/Papers/Stadler14/Stadler2014-CGO-PEA.pdf)** — Stadler、Würthinger、Mössenböck，CGO（2014）
  - **讀哪裡**：引言的例子，以及描述虛擬物件狀態與匯合處理的演算法章節
  - **能學到什麼**：本章 `pea.py` 的完整版，含迴圈與鎖。需要 SSA 的概念
- **[Escape Analysis for Java](https://faculty.cc.gatech.edu/~harrold/6340/cs6340_fall2009/Readings/choi99escape.pdf)** — Choi 等，OOPSLA（1999）
  - **讀哪裡**：逃逸狀態的定義與 connection graph 的建構
  - **能學到什麼**：三層分類的出處，以及跨方法分析。需要資料流分析基礎
- **[Escape Analysis in the Context of Dynamic Compilation and Deoptimization](https://www.usenix.org/legacy/event/vee05/full_papers/p111-kotzmann.pdf)** — Kotzmann、Mössenböck，VEE（2005）
  - **讀哪裡**：談 deoptimization 時重新配置物件的部分
  - **能學到什麼**：「補配置」與 class 動態載入怎麼互動。先讀本課 Ch 30

### 官方文章與原始碼討論

- **[Temporarily disabling escape analysis](https://v8.dev/blog/disabling-escape-analysis)** — Mathias Bynens，V8 Blog（2017）
  - **讀哪裡**：整篇，很短
  - **能學到什麼**：哪些 JavaScript 語法默默依賴逃逸分析，以及出安全問題時團隊怎麼取捨
- **[JDK-8287061 的 pull request](https://github.com/openjdk/jdk/pull/12897)** — OpenJDK（2023）
  - **讀哪裡**：PR 的說明文字
  - **能學到什麼**：`merge` 情境在 C2 裡如何處理，以及目前支援的限制

物件拆成純量之後，陣列索引、長度與計數器都成了 SSA 值。下一章替這些值算出範圍，讓邊界檢查也消失。

→ [Ch 33 範圍分析與邊界檢查消除](./33-range-analysis-bce.md)

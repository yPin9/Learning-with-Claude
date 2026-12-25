# Ch 30 — 投機最佳化、guard 與 deopt

> **目標**：能解釋最佳化編譯器怎麼用「沒有證明的假設」產生正確程式，讀懂機器碼裡的 guard 與 deopt 出口，並說明 deopt 時怎麼把最佳化過的狀態還原成直譯器看得懂的樣子。

> **環境**：Node 26.15.1（V8 14.6.202.34），WSL2 Ubuntu 22.04，Ryzen 7 5700G。實驗用 `--allow-natives-syntax` 強制最佳化時機；機器碼位址每次不同。

## 為什麼需要這個？

編譯器在前面各章只做**證明得出來**的轉換。別名分析說不出「一定不重疊」，向量化就停手（[Ch 7](./07-alias-analysis.md)）。這個原則在動態語言裡會讓最佳化全面停擺：

```js
function area(r) { return r.w * r.h; }
```

要證明 `r.w` 是整數，得分析整個程式，還要考慮 `eval` 與之後才載入的模組。這種證明在實務上做不到。但上一章的 inline cache 告訴我們：**到目前為止，這裡只看過一種形狀，兩個欄位都是小整數。**

這不是證明。可是如果我們：

1. 假設它以後也成立，照這個假設產生最快的程式碼；
2. 在依賴假設的地方放一個便宜的檢查；
3. 檢查失敗時，**有辦法回到沒做假設的版本繼續跑**，

那麼不論假設對不對，結果都正確。假設錯只會變慢，不會算錯。這就是投機最佳化（speculative optimization）。

第 3 點是困難所在，也是歷史上最晚補齊的一塊。Hölzle、Chambers、Ungar 在 1992 年為 Self 語言提出動態反最佳化（dynamic deoptimization），當時的動機甚至不是效能，而是**除錯**：使用者想單步執行一個已經被 inline 得面目全非的函式，系統得把它還原成原始碼層級的狀態。後來大家發現，同一個機制正好讓編譯器敢於猜測。

## 先建立直覺

登山時走捷徑。捷徑只在橋沒斷時能通，你沒辦法在山腳證明橋是好的，只知道過去兩百個人都過得去。

- **guard**：走到橋頭看一眼。
- **deopt**：橋斷了，回到主步道繼續走。
- **frame state**：從捷徑上這一點回主步道時，應該站在哪個路標、背包裡該有什麼。

```
          投機版（最佳化）                         通用版（直譯器）
   ┌──────────────────────┐                ┌──────────────────────┐
   │ guard: map 是 M？ ────┼── 不是 ────────▶ │ bytecode 0  取 r.w     │
   │ 讀 w, h               │  依 frame      │ bytecode 5  取 r.h     │
   │ guard: 乘法沒溢位？ ───┼── 溢位 ────────▶ │ bytecode 10 相乘       │
   │ 回傳                  │  state 還原     │ 回傳                   │
   └──────────────────────┘                └──────────────────────┘
```

比喻的破綻：登山者走回頭路要花體力，但不會改變世界。程式可能已經寫了檔案、改了物件。**已經發生的副作用不能重做一次**，所以回到哪個路標非常講究，稍後會看到。

## 在機器碼裡找到 guard

```js
function area(r) { return r.w * r.h; }
%PrepareFunctionForOptimization(area);
area({ w: 2, h: 3 }); area({ w: 4, h: 5 });
%OptimizeFunctionOnNextCall(area);
console.log(area({ w: 6, h: 7 }), "Turbofan:", %ActiveTierIsTurbofan(area));
console.log(area({ w: 1.5, h: 2 }), "Turbofan:", %ActiveTierIsTurbofan(area));
```

先看執行結果：

```console
$ node --allow-natives-syntax --trace-deopt eager.js
42 Turbofan: true
[bailout (kind: deopt-eager, reason: wrong map): begin. deoptimizing 0x0921eb8adc81 <JSFunction area ...>, <Code TURBOFAN_JS>, opt id 0, bytecode offset 0, deopt exit 1, FP to SP delta 32, ...]
3 Turbofan: false
```

第二次呼叫的 `w` 是 1.5，map 不同。結果 `3` 仍然正確，只是機器碼作廢了。

現在看機器碼（`--print-opt-code --print-opt-code-filter=area`，刪去 prologue 與返回部分，右側註解是我們加的）：

```asm
19  movq rdx,[rbp+0x18]            ; 參數 r
1d  testb rdx,0x1
20  jz   +0xc7                     ; r 是 Smi 而不是物件      → deopt 0
26  movq rcx,0x2071f5e571c1        ; 期望的 map
30  cmpq [rdx-0x1],rcx
34  jnz  +0xcb                     ; map 不對                → deopt 1
3a  movq rcx,[rdx+0x17]            ; r.w
3e  movq rdi,[rdx+0x1f]            ; r.h
42  sarq rdi,32                    ; Smi 存在高 32 位，移下來
48  sarq rcx,32
4e  movq r8,rcx
51  imull r8,rdi                   ; 32 位元整數乘法
55  jo   +0xcf                     ; 溢位                    → deopt 2
5b  testl r8,r8
5e  jnz  +0x8f                     ; 積不是 0，正常返回
64  orl  rdi,rcx
68  jl   +0xd3                     ; 積是 0 且有負數：結果是 -0 → deopt 3
...
c7  call [r13-0x28]   ;; deopt reason 'Smi'
cb  call [r13-0x28]   ;; deopt reason 'wrong map'
cf  call [r13-0x28]   ;; deopt reason 'overflow'
d3  call [r13-0x28]   ;; deopt reason 'minus zero'
```

（V8 的反組譯器把 `imull r8,rdi` 印成目的在前。）

讀出四件事：

1. **每個假設各有一個檢查。** 「`r` 是物件」「map 是這個」「乘積放得進 32 位元」「結果不是 -0」。
2. **檢查很便宜。** 一次比較加一次幾乎不會跳的分支，分支預測器很快就學會。
3. **一個 map 檢查換來兩次無檢查的讀取**，還順便知道兩個欄位都是 Smi，因為 map 裡記著欄位的表示法。
4. **deopt 出口集中放在函式尾端**，不佔熱路徑的指令快取。

第四個檢查常讓人意外。JavaScript 的數字是 IEEE 754 double，`0 * -5` 是 `-0`，而 32 位元整數沒有 `-0`。要用整數乘法假裝 double 乘法，這個角落也得守住。

## 底層機制：frame state 與還原

guard 失敗時，機器碼的狀態大概是「某值在 rdx，某值已經被算掉，某值根本沒算」。直譯器需要的是「r0、r1、累加器各是多少，接下來執行哪條 bytecode」。兩者之間的對照表就是 **frame state**，編譯器在產生每個 deopt 點時一併產生。

只看 `area` 不夠有趣，因為它的 deopt 都回到 offset 0，重跑整個函式。加入副作用：

```js
const log = [];
function step(o, x) {
  log.push("寫入");          // 副作用：不能重做
  const k = x + 1;
  return o.v * k;            // 在這裡才發現型別不對
}
%PrepareFunctionForOptimization(step);
step({ v: 2 }, 1); step({ v: 3 }, 2);
%OptimizeFunctionOnNextCall(step);
step({ v: 4 }, 3);
log.length = 0;
console.log(step({ v: 1.5 }, 3), "副作用次數", log.length);
```

bytecode 是：

```console
@    0 ..13                    取得 log.push 並呼叫   ← 副作用在這裡
@   18 : 0b 04             Ldar a1
@   20 : 4d 01 04          AddSmi [1], FBV[4]
@   23 : d2                Star0
@   24 : 33 03 03 06       GetNamedProperty a0, [3:"v"], FBV[6]   ← map 檢查服務的指令
@   28 : d1                Star1
@   29 : 0b f9             Ldar r0
@   31 : 42 f8 05          Mul r1, FBV[5]
@   34 : b7                Return
```

用 `--trace-deopt-verbose` 看還原（位址縮短，節錄）：

```console
[bailout (kind: deopt-eager, reason: wrong map): begin. deoptimizing <JSFunction step> ...
  reading input frame step => bytecode_offset=20, args=3, height=4, retval=0(#0); inputs:
      0: 0x…ddd1 ;  [fp -  16]  <JSFunction step>
      1: 0x…5ae9 ;  [fp +  16]  <JSGlobalProxy>
      2: 0x…e0b9 ; rdi          <Object map = 0x…7189>
      3: 0x…0000 ; rdx 3
      4: 0x…dda9 ;  [fp -  32]  <FunctionContext[3]>
      5: (optimized out)
      ...
      9: 0x…0000 ; rdx 3
  translating interpreted frame step => bytecode_offset=20, variable_frame_size=40, frame_size=128
    [top + 120] <- <Smi 3> ;  stack parameter (input #3)
    [top + 112] <- <Object map = 0x…7189> ;  stack parameter (input #2)
    ...
    [top +  56] <- <BytecodeArray[35]> ;  bytecode array
    [top +  48] <- <Smi 83> ;  bytecode offset
    ...
    [top +   0] <- <Smi 3> ;  accumulator (input #9)
[bailout end. code_invalidation: invalidated, took 0.503 ms]
6 副作用次數 1
```

逐項對照：

- **`rdx 3` → `<Smi 3>`**：最佳化程式碼裡，`x` 是暫存器中的裸整數。直譯器只認標記過的值，deoptimizer 負責重新標記。
- **`(optimized out)`**：liveness 分析說這些暫存器之後沒人讀，所以不保留。frame state 只描述**活著的**值，否則每個 guard 都會讓一堆無用的值延長壽命，暫存器配置會很難看。
- **`<Smi 83>`**：bytecode offset 是 20，加上 `BytecodeArray` 標頭與指標標記的 63，直譯器用的是相對於物件指標的位移。上面 `area` 的紀錄裡，offset 0 對應的就是 63。
- **回到 20，不是 24。** 失敗的檢查屬於 offset 24 的屬性讀取，卻回到更早的加法。

最後一點是設計重點。編譯器不為每條 bytecode 都準備 frame state，只在**副作用之後**設立檢查點（checkpoint）。`log.push` 完成後有一個檢查點，對應 offset 20。`x + 1` 是純計算，重做一次結果相同，所以不需要新的檢查點。於是規則是：

```
         副作用 A          純計算        guard        副作用 B
  ───────●───────┬──────────────────────×───────────●──────
                 ▲                      │
             checkpoint ◀───── deopt ───┘    可以重做純計算，
                                              不能重做副作用 A
```

「副作用次數 1」就是這條規則的驗證。如果回到 offset 0，`log.push` 會執行兩次，程式就錯了。

### inline 之後的 frame

`area` 若被 inline 進 `main` 進 `drive`，實體 stack 上只有一個 frame，deopt 時卻要展開成三個直譯器 frame。因此 frame state 會串成鏈：每個 inline 進來的函式的 frame state 都指向呼叫者的 frame state。還有更麻煩的情況：物件被逃逸分析消掉、從未配置，deopt 時要**補做**一個出來。[Ch 32](./32-escape-analysis.md) 會看到 V8 怎麼記這件事。

## Eager 與 lazy：誰發現假設錯了

上面的都是 **eager deopt**：程式碼自己檢查，當場失敗，當場離開。另一類假設不適合每次檢查：

```js
class Dog { sound() { return 1; } }
const d = new Dog();
function call(o) { return o.sound() + 10; }
%PrepareFunctionForOptimization(call);
call(d); call(d);
%OptimizeFunctionOnNextCall(call);
console.log(call(d), "Turbofan:", %ActiveTierIsTurbofan(call));
Dog.prototype.sound = function () { return 2; };
console.log("換掉方法後 Turbofan:", %ActiveTierIsTurbofan(call));
console.log(call(d));
```

```console
$ node --allow-natives-syntax --trace-deopt lazy.js
11 Turbofan: true
[marking dependent code <Code TURBOFAN_JS> (<SharedFunctionInfo call>) (opt id 0) for deoptimization, reason: dependent field type constness changed]
換掉方法後 Turbofan: false
12
```

`Dog.prototype.sound` 幾乎不會變。每次呼叫都檢查它有沒有被換掉太浪費。V8 改用**依賴**：編譯時登記「這份程式碼依賴 `sound` 是常數」，機器碼裡完全沒有檢查；真的有人改寫時，由**改寫的那一方**去通知所有依賴者作廢。

作廢時若那份程式碼正在 stack 上執行呢？不能從外面硬把它拔掉。V8 等控制權回到那個 frame 時再處理，這就是 **lazy deopt**：

```js
class Dog { sound() { return 1; } }
const d = new Dog();
function quiet() {}
function evil() { Dog.prototype.sound = () => 2; }
%NeverOptimizeFunction(quiet); %NeverOptimizeFunction(evil);
function call(o, cb) { const a = o.sound(); cb(); return a * 100 + o.sound(); }
%PrepareFunctionForOptimization(call);
call(d, quiet); call(d, quiet); call(d, () => {});
%OptimizeFunctionOnNextCall(call);
console.log(call(d, quiet), "Turbofan:", %ActiveTierIsTurbofan(call));
console.log(call(d, evil));
```

```console
101 Turbofan: true
[marking dependent code <Code TURBOFAN_JS> (<SharedFunctionInfo call>) (opt id 0) for deoptimization, reason: dependent field type constness changed]
[bailout (kind: deopt-lazy, reason: (unknown)): begin. deoptimizing <JSFunction call>, ..., bytecode offset 10, ...]
102
```

最後的 `102` 拆開看：`a` 在換掉之前拿到 1，換掉之後 `o.sound()` 拿到 2，1 × 100 + 2。`cb()` 返回的瞬間，`call` 剩下的部分已經改由直譯器執行。

| | eager | lazy |
|---|---|---|
| 誰檢查 | 最佳化程式碼本身 | 改變狀態的那一方 |
| 正常執行的成本 | 一次比較 | 零 |
| 適合的假設 | 每次呼叫都可能不同（map、溢位） | 全域且罕見改變（prototype、常數欄位、stable map） |
| 觸發點 | 任何 guard | 只在呼叫返回處，因為只有別人執行時狀態才會變 |

由此可知，**每個呼叫點都是潛在的 deopt 點**，都需要 frame state。這是呼叫會阻礙最佳化的原因之一。

## Deopt loop 與「學到教訓」

deopt 之後函式回到低階層，再次變熱，再次編譯。如果第二次編譯又用同樣的假設，就會重蹈覆轍：編譯、失敗、丟棄、再編譯。這叫 **deopt loop**，比完全不最佳化更慢。

避免的方法是**讓失敗改變回饋**。回到直譯器後，重新執行的那條 bytecode 會看到新型別並更新 feedback，下次編譯就會用較寬的假設。用一個每輪換新形狀的程式觀察：

```js
// 每一輪換一種新形狀，並讓函式有時間重新變熱
function getX(o) { return o.x; }
function drive(o) { let s = 0; for (let i = 0; i < 40000; i++) s += getX(o); return s; }
%NeverOptimizeFunction(drive);
for (let r = 0; r < 8; r++) {
  const o = {}; for (let k = 0; k < r; k++) o["p" + k] = 0;
  o.x = 1;
  drive(o);
  console.log(`第 ${r + 1} 種形狀後：Turbofan=${%ActiveTierIsTurbofan(getX)}`);
}
```

加上 `--trace-opt --trace-deopt` 與關閉背景編譯的旗標，整理後的事件是：

```console
[completed compiling getX (target TURBOFAN_JS)]
第 1 種形狀後：Turbofan=true
[bailout (kind: deopt-eager, reason: wrong map) ...]
[completed compiling getX (target TURBOFAN_JS)]
第 2 種形狀後：Turbofan=true
[bailout (kind: deopt-eager, reason: wrong map) ...]
...
第 5 種形狀後：Turbofan=true
第 6 種形狀後：Turbofan=true
第 7 種形狀後：Turbofan=true
第 8 種形狀後：Turbofan=true
```

總共 4 次 deopt 就收斂。第 1 到第 4 次換形狀，機器碼依序認得 1、2、3、4 種 map。第 5 種讓 IC 變成 megamorphic，之後編出來的是通用版，不再有 map 假設，也就沒有東西可以失敗。

這裡有個一般性的終止論證，和 [Ch 5](./05-dataflow-analysis.md) 的不動點是同一套：**回饋只會往更一般的方向移動，而且高度有限**。所以每個位置造成的 deopt 次數有上限。反過來說，deopt loop 是 bug，成因多半是「失敗原因沒有反映到回饋」。[練習 D](./practice-d-mini-jit.md) 會故意拿掉這個更新，讓你看到迴圈長什麼樣子。

## 案例：Ch 28 那個 Maglev 為什麼慢

上兩章的 `int` kernel 有個謎：Maglev 0.37 ms，Turbofan 0.06 ms，差六倍。加上 `--trace-deopt`：

```console
$ node --no-turbofan --trace-deopt bench28.js int 60
[bailout (kind: deopt-eager, reason: exit from OSR'd inner loop) ... <Code MAGLEV> ...]
[bailout (kind: deopt-eager, reason: overflow) ... <Code MAGLEV> ...]
...
```

`overflow`？陣列元素是 0 到 6，乘上不到 300 的數，不可能溢位。線索在 `a[..] * (j - i)`：元素可以是 0，`j - i` 可以是負數。

```js
function mul(a, b) { return a * b; }
%PrepareFunctionForOptimization(mul);
mul(2, 3); mul(4, -5);
%OptimizeMaglevOnNextCall(mul);
mul(2, 3);
console.log("Maglev:", %ActiveTierIsMaglev(mul));
console.log(Object.is(mul(0, -5), -0), "Maglev:", %ActiveTierIsMaglev(mul));
```

```console
Maglev: true
[bailout (kind: deopt-eager, reason: overflow): begin. deoptimizing <JSFunction mul> ...]
true Maglev: false
```

`0 * -5` 得到 `-0`，Maglev 對這種情況回報的理由也是 `overflow`。deopt 之後回饋記成一般數字，Maglev 之後的版本很可能就改用浮點乘法。驗證方法是讓陣列不含 0（`i % 7 + 1`）再跑一次：

| | 含 0 | 不含 0 |
|---|---:|---:|
| Maglev | 0.37 ms | 0.20 ms |
| Turbofan | 0.06 ms | 0.06 ms |

Maglev 快了將近一倍，Turbofan 沒有變化。我們推測 Turbofan 不受影響是因為它看得出乘積最後經過 `| 0`，-0 與 0 沒有差別，可以省掉檢查；我們沒有進一步逐節點確認。不論如何，**deopt 的理由字串只是線索，不要照字面解讀**。

## 為什麼投機比靜態證明划算

### 收益

同一個加總函式，餵不同的歷史之後量測純整數陣列：

```js
// 同一段程式碼，餵不同的歷史
function sum(a) { let s = 0; for (let i = 0; i < a.length; i++) s = s + a[i]; return s; }
const N = 1 << 14, mode = process.argv[2];
const ints = Array.from({ length: N }, (_, i) => i & 7);
const dbls = ints.map((x) => x + 0.5);
if (mode === "double") for (let k = 0; k < 50; k++) sum(dbls);
if (mode === "string") for (let k = 0; k < 50; k++) { sum(dbls); sum(["a", "b", 1]); sum([{}, 1, null]); sum([1n].slice(1)); sum([undefined, true]); }
let best = Infinity, r;
for (let k = 0; k < 3000; k++) { const t = performance.now(); r = sum(ints); best = Math.min(best, performance.now() - t); }
console.log(mode.padEnd(7), (best * 1e6 / N).toFixed(2), "ns/元素", r);
```

```console
int     0.40 ns/元素 57344
double  0.73 ns/元素 57344
string  3.64 ns/元素 57344      ← 另一次執行是 2.62
```

函式原始碼相同，最後的輸入也相同，**差別只在它以前看過什麼**。歷史越雜，能做的假設越少。

### 成本

投機的期望值可以寫成一條式子。Pizlo 在介紹 JavaScriptCore 的文章裡這樣算：

```
p × B − (1 − p) × C > 0      ⟹      p > C / (B + C)

p：假設成立的機率   B：成立時省下的時間   C：失敗時的代價
```

他估計每個 bytecode 的 B 最多約 1.48 ns，在 DFG 那層 C 約 2499 ns，因此 p 要大於 0.9994。**猜對九成九遠遠不夠。** 所以好的 profiler 不是找「最常見的型別」，而是找「有沒有反例」。只要看過一次別的型別，就不該再投機它不會出現。

在本章的機器上，一次強迫 deopt 到直譯器並跑完 `area`，平均 35–81 微秒（`cost.js`：重複 200 次「清空回饋、最佳化、觸發 deopt」取平均，兩次執行差了兩倍多）。這個數字包含跑一次函式與冷快取的影響，還沒算上之後重新暖機的時間。

### 和證明相比

| | 靜態證明 | 投機 |
|---|---|---|
| 需要知道 | 所有可能的執行 | 到目前為止的執行，加上一個檢查 |
| 結論失效時 | 不會失效 | 付 deopt 代價 |
| 能利用「幾乎總是」 | 不能，有一個反例就作廢 | 能 |
| 分析成本 | 可能要全程式分析 | 讀回饋，常數時間 |
| 執行期成本 | 無 | guard、frame state、多份程式碼 |

關鍵在於 guard 把**全域**問題變成**局部**問題。「所有呼叫者傳進來的 `r` 都是這個 map 嗎？」要看整個程式。「現在這個 `r` 是這個 map 嗎？」只要一次比較。而且 guard 通過之後，下游得到的是貨真價實的事實，後面的常數傳播、範圍分析、GVN 全都能照常使用。**投機製造前提，傳統最佳化消費前提。**

兩者也不互斥。能證明的就不放 guard，迴圈裡重複的 guard 可以外提或合併，那正是 [Ch 33](./33-range-analysis-bce.md) 的工作。

## 踩雷集錦

1. **「deopt 是錯誤，要全部消滅」**：啟動階段出現幾次很正常，那是系統在學習。要追的是**同一個函式反覆出現**的 deopt。
2. **「guard 失敗就跳到函式開頭重跑」**：有副作用就會重複執行。必須回到最後一個副作用之後的檢查點。
3. **「frame state 不影響效能」**：它讓值必須保留到 guard 為止，會增加暫存器壓力，也會擋掉一部分 dead code elimination。guard 的成本不只是比較指令。
4. **「可以把副作用移到 guard 前面」**：一旦移動，deopt 後就會重做它。投機最佳化器裡的 code motion 多了這層限制。
5. **「先寫入目的暫存器再檢查溢位」**：`r0 = r0 * r0` 若先覆寫 `r0` 才發現溢位，直譯器重做時輸入已經壞了。[練習 D](./practice-d-mini-jit.md) 有一個測試專門抓它。
6. **「投機能避開正確性問題」**：相反，它增加了要信任的東西。guard 漏放、放錯位置、或在 guard 之後假設又被改變，都會讓機器碼處理它沒準備的型別。這類錯誤的後果見 [Ch 37](./37-jit-vulnerabilities.md)。

## 進階：再往深一層

- **C 編譯器也能投機**：[Ch 20](./20-pgo.md) 的 indirect call promotion 把 `f()` 變成 `if (f == hot) hot(); else f();`。差別是失敗時走**同一份程式碼裡的慢速路徑**，兩邊還要匯合。匯合處什麼前提都不能留，因為慢速路徑可能做了任何事。deopt 是一去不回，所以 guard 之後的整段程式碼都能享用前提。
- **「沒有回饋」也是資訊**：V8 的 deopt 理由清單裡有一大串 `Insufficient type feedback for ...`。某條路徑從沒跑過，編譯器就直接放一個無條件 deopt，不為它產生程式碼。這讓熱路徑更短，也讓匯合點消失，讓型別更精確。
- **形式化**：Flückiger 等人在 POPL 2018 為帶有 `assume` 指令的 IR 給出語意，並證明一些轉換在有 deopt 時仍然正確。想知道「在 guard 上面搬指令」的精確條件，從那裡開始。

## 動手練習

1. 把 `eager.js` 的第三次呼叫改成 `area({ w: 65536, h: 65536 })`，先預測 deopt 理由，再執行。接著試 `area({ w: 0, h: -1 })`。

<details>
<summary>核對方向</summary>

第一個乘積是 2 的 32 次方，超出 32 位元有號數，會命中機器碼裡標為 `overflow` 的出口。第二個命中 `minus zero` 的出口。兩者的 map 都相同，所以不會是 `wrong map`。

</details>

2. 把 `mid.js` 的 `log.push` 移到 `return` 前一行（先算 `o.v * k`，再 push，再回傳）。預測新的 `bytecode_offset`，用 `--trace-deopt-verbose` 驗證。
3. 對你自己的程式執行 `node --trace-deopt app.js | grep -c 'bailout (kind'`，再依函式名稱分組。只處理次數最多且在熱路徑上的。

## 本章重點整理

- 投機最佳化依統計做假設，用 guard 檢查，失敗時 deopt；假設錯只影響速度。
- frame state 記錄「活著的值在哪裡、該回到哪條 bytecode」，對應到最後一個副作用之後的檢查點。
- eager deopt 由程式碼自己檢查；lazy deopt 由改變狀態的一方通知，frame 在返回時才切換。
- 回饋單調變寬保證 deopt 次數有限；值得投機的門檻通常高於 99.9%。

## 自我檢核

- [ ] 不看圖，說明 guard 失敗到直譯器接手之間發生的每一步
- [ ] 能解釋為什麼 `mid.js` 回到 offset 20，而不是 0 或 24
- [ ] 面試官問「為什麼 JIT 可以比 AOT 積極」，你能用 guard 與匯合點回答嗎？
- [ ] 能各舉一個適合 eager 與 lazy 的假設，並說明反過來做的代價
- [ ] 給你 B = 2 ns、C = 10 微秒，能算出需要的成功率

## 延伸閱讀

### 論文

- **[Debugging Optimized Code with Dynamic Deoptimization](https://bibliography.selflanguage.org/_static/dynamic-deoptimization.pdf)** — Hölzle、Chambers、Ungar，PLDI（1992）
  - **讀哪裡**：第 2、3 節
  - **能學到什麼**：interrupt point 與還原資訊的原始設計，也就是本章的檢查點與 frame state。讀完本章即可
- **[Correctness of Speculative Optimizations with Dynamic Deoptimization](https://arxiv.org/abs/1711.03050)** — Flückiger 等，POPL（2018）
  - **讀哪裡**：引言與非形式化的例子；證明可先跳過
  - **能學到什麼**：哪些最佳化能跨過 deopt 點、為什麼。需要讀過一點操作語意

### 技術文章

- **[Speculation in JavaScriptCore](https://webkit.org/blog/10308/speculation-in-javascriptcore/)** — Filip Pizlo，WebKit Blog（2020）
  - **讀哪裡**：「Overview of Speculation」與「Profiling Philosophy」
  - **能學到什麼**：成功率公式的完整推導，以及另一個引擎的設計。文章很長，分次讀
- **[deoptimize-reason.h（V8 14.6）](https://github.com/v8/v8/blob/14.6.202.34/src/deoptimizer/deoptimize-reason.h)**
  - **讀哪裡**：兩份 `REASON_LIST`
  - **能學到什麼**：V8 會做哪些投機，等於一份假設清單。看到 `--trace-deopt` 的理由時回來查

guard 之間可以搬動、合併、消除，前提是 IR 表達得出「誰依賴誰」。V8 曾為此選了一種很特別的圖，後來又放棄它。

→ [Ch 31 Sea of Nodes 與 CFG 式 IR](./31-sea-of-nodes.md)

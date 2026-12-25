# Ch 29 — Hidden class 與 inline cache

> **目標**：能畫出一個 JavaScript 物件在 V8 裡的記憶體長相，解釋 `o.x` 怎麼從「查表」變成「比一次指標、讀一個固定位置」，並且能用內部函式與量測判斷某一行是 monomorphic 還是 megamorphic。

> **環境**：Node 26.15.1（V8 14.6.202.34），WSL2 Ubuntu 22.04，Ryzen 7 5700G。`%` 開頭的函式需要 `--allow-natives-syntax`，只供觀察，不能用在產品程式碼。

## 為什麼需要這個？

C 編譯器看到 `p->x`，知道 `x` 在結構開頭起算第幾個 byte，一條 load 就結束。JavaScript 的 `o.x` 沒有這種資訊：物件可以隨時加欄位、刪欄位，屬性還可能來自 prototype。

照語意老實做，每個物件是一張雜湊表，每次存取都要：

1. 算 `"x"` 的雜湊值，探查物件自己的表。
2. 找不到就沿 prototype 鏈往上找。
3. 判斷找到的是資料還是 getter。

一次屬性存取從一條指令變成幾十條。物件導向程式幾乎每行都在存取屬性，這筆成本無法忽視。

解法來自兩個早於 JavaScript 的系統：

- **1984 年，Smalltalk-80**：Deutsch 與 Schiffman 觀察到同一個呼叫點遇到的物件類別通常不變，於是把上次的查找結果記在呼叫點旁邊。這就是 **inline cache（IC）**。
- **Self 語言（1980 年代末到 1990 年代初）**：Self 沒有 class，物件結構可以各自不同。實作者替結構相同的物件建立共用的內部描述，稱為 **map**。1991 年 Hölzle、Chambers、Ungar 再把 IC 推廣成可以記多種類別的 **polymorphic inline cache（PIC）**，並指出它的副作用同樣有價值：**PIC 順便收集了型別資訊，編譯器可以拿來用**。

V8 把這兩個想法合起來。文獻稱 hidden class，V8 原始碼稱 `Map`（和 JS 的 `Map` 物件無關），也有人稱 shape。本章三個詞同義。

## 先建立直覺

想像你在倉庫找貨，每個箱子外面貼著一張**版型編號**：

- 版型 A 的箱子，螺絲永遠在左上角第一格。
- 版型 B 的箱子，螺絲在第二排中間。

第一次遇到版型 A，你查說明書，找到螺絲位置，順手在工作台貼張便條：「A → 左上第一格」。下次先看編號，是 A 就直接伸手。說明書完全不用翻。

```
        物件                               程式碼位置  o.x
 ┌──────────────┐                     ┌─────────────────────────┐
 │ map ─────────┼──▶ Map A            │ 便條（IC）                │
 │ properties   │    x 在 +24         │   Map A → 讀 +24          │
 │ elements     │    y 在 +32         │   Map B → 讀 +32          │
 │ x = 1  (+24) │                     │   其他  → 去查說明書        │
 │ y = 2  (+32) │                     └─────────────────────────┘
 └──────────────┘
   資料跟著物件走     版面描述大家共用         查找結果跟著「程式碼位置」走
```

這個比喻的限制：真實的 map 不只記位置，還記 prototype、可否擴充、欄位是否為常數等性質。兩個物件「位置都一樣」仍可能是不同 map，下面馬上會看到。

## 最小模型：五十行

先不碰 V8，用 Python 把兩個機制做出來：

```python
# shapes.py：hidden class 與 inline cache 的最小模型
class Shape:
    def __init__(self, slots=()):
        self.slots, self.next = {k: i for i, k in enumerate(slots)}, {}
    def add(self, name):                      # 同一條轉移永遠走到同一個 Shape
        if name not in self.next: self.next[name] = Shape([*self.slots, name])
        return self.next[name]
ROOT = Shape()

class Obj:
    def __init__(self, **kv):
        self.shape, self.values = ROOT, []
        for k, v in kv.items(): self.set(k, v)
    def set(self, k, v):
        i = self.shape.slots.get(k)
        if i is None: self.shape = self.shape.add(k); self.values.append(v)
        else: self.values[i] = v

class LoadIC:                                 # 每個 o.x 原始碼位置各有一個
    LIMIT = 4
    def __init__(self, name): self.name, self.entries, self.mega = name, [], False
    def load(self, o, stat):
        for shape, slot in self.entries:      # 快速路徑：比指標，再用固定位置取值
            stat["compare"] += 1
            if o.shape is shape: return o.values[slot]
        stat["lookup"] += 1                   # 慢速路徑：查表找位置
        slot = o.shape.slots[self.name]
        if not self.mega:
            if len(self.entries) == self.LIMIT: self.mega, self.entries = True, []
            else: self.entries.append((o.shape, slot))
        return o.values[slot]
    def state(self):
        return "megamorphic" if self.mega else ["uninitialized", "monomorphic"][len(self.entries)] \
            if len(self.entries) < 2 else f"polymorphic({len(self.entries)})"

a, b, c = Obj(x=1, y=2), Obj(x=3, y=4), Obj(y=2, x=1)
print("a, b 同 shape：", a.shape is b.shape, "  a, c 同 shape：", a.shape is c.shape)
for kinds in (1, 2, 4, 5):
    objs = [Obj(**{f"p{j}": 0 for j in range(i % kinds)}, x=i) for i in range(1000)]
    ic, stat = LoadIC("x"), {"compare": 0, "lookup": 0}
    assert sum(ic.load(o, stat) for o in objs) == sum(range(1000))
    print(f"{kinds} 種形狀 → {ic.state():<15} 比較 {stat['compare']:>4} 次，查表 {stat['lookup']:>4} 次")
```

```console
$ python3 shapes.py
a, b 同 shape： True   a, c 同 shape： False
1 種形狀 → monomorphic     比較  999 次，查表    1 次
2 種形狀 → polymorphic(2)  比較 1498 次，查表    2 次
4 種形狀 → polymorphic(4)  比較 2496 次，查表    4 次
5 種形狀 → megamorphic     比較   10 次，查表 1000 次
```

四種形狀時還能靠比較撐住，第五種一來就全面退化。這個斷崖不是 bug，是 `LIMIT = 4` 的設計：清單越長，線性比較越慢，記錄也越佔記憶體，到某個長度就不如放棄。V8 用的上限剛好也是 4：

```console
$ node --v8-options | grep -A1 max-valid-poly
  --max-valid-polymorphic-map-count (maximum number of valid maps to track in POLYMORPHIC state)
        type: int  default: --max-valid-polymorphic-map-count=4
```

三個狀態的正式名稱：

| 狀態 | 這個位置看過幾種形狀 | 存取方式 |
|---|---|---|
| **monomorphic** | 1 | 比一次 map，讀固定位置 |
| **polymorphic** | 2–4 | 依序比對 |
| **megamorphic** | 超過 4 | 放棄本地記錄，查全域的 stub cache |

模型省略了 stub cache。V8 變成 megamorphic 後不是每次都從頭查，它用「map + 屬性名」去查一張全域共用、固定大小、衝突就覆寫的雜湊表。比完整查找快，但比 monomorphic 慢得多。

## 觀察 V8 的 map

```js
const a = {}; a.x = 1; a.y = 2;
const b = {}; b.x = 9; b.y = 8;
const c = {}; c.y = 2; c.x = 1;
const d = { x: 1, y: 2 };
class P { constructor(x, y) { this.x = x; this.y = y; } }
const p = new P(1, 2), q = new P(3, 4);
const show = (label, v) => console.log(label.padEnd(34), v);
show("a, b：同順序加欄位", %HaveSameMap(a, b));
show("a, c：順序相反", %HaveSameMap(a, c));
show("a, d：逐欄加 vs 字面值", %HaveSameMap(a, d));
show("p, q：同一個建構子", %HaveSameMap(p, q));
show("d, p：欄位一樣，出身不同", %HaveSameMap(d, p));
q.z = 5;
show("p, q：q 多加 z", %HaveSameMap(p, q));
delete q.z;
show("p, q：delete 最後加的 z", %HaveSameMap(p, q));
const r = new P(5, 6);
delete r.x;
show("r 刪掉非最後欄位後仍是快速屬性？", %HasFastProperties(r));
const s1 = new P(1, 2), s2 = new P(1.5, 2);
show("s1, s2：Smi 與 double", %HaveSameMap(s1, s2));
const s3 = new P(7, 8);
show("s1, s3：看過 double 之後新建", %HaveSameMap(s1, s3));
show("s2, s3", %HaveSameMap(s2, s3));
```

```console
$ node --allow-natives-syntax shape.js
a, b：同順序加欄位                        true
a, c：順序相反                          false
a, d：逐欄加 vs 字面值                    false
p, q：同一個建構子                        true
d, p：欄位一樣，出身不同                     false
p, q：q 多加 z                        false
p, q：delete 最後加的 z                 false
r 刪掉非最後欄位後仍是快速屬性？                  false
s1, s2：Smi 與 double                false
s1, s3：看過 double 之後新建              false
s2, s3                             true
```

逐行解釋：

**順序決定 map。** `x→y` 與 `y→x` 是轉移樹上的兩條路，終點不同。

**出身也決定 map。** `{}` 逐欄加入、`{x, y}` 字面值、`class P` 的實例，起點就不是同一個 map。它們的 prototype 或預留空間不同，所以欄位名字完全相同也不共用。

```
 {}  ──x──▶ M1 ──y──▶ M2          a, b
  └───y──▶ M3 ──x──▶ M4          c
 字面值起點 ─x▶ … ─y▶ M5          d
 P 的起點   ─x▶ … ─y▶ M6 ─z▶ M7   p 停在 M6，q 走到 M7
```

**`delete` 直接離開這棵樹。** 刪除屬性後，V8 把物件轉成字典模式（dictionary mode），也就是老實的雜湊表。

這裡有一條流傳很廣的說法：「刪掉**最後加入**的屬性會回到前一個 map，所以不傷效能。」在本章的版本上**它不成立**：`q` 刪掉剛加的 `z` 之後，沒有回到 `p` 的 map，而且

```console
$ node --allow-natives-syntax -e '
const a = {k: 1}, b = {k: 1}; b.z = 2; delete b.z;
console.log(%HaveSameMap(a, b), %HasFastProperties(b));'
false false
```

`%HasFastProperties` 是 `false`，它已經是字典了。這句話曾經是對的：V8 9.0 的 `runtime-object.cc` 有一個 `DeleteObjectPropertyFast`，專門處理刪除最後一個屬性並回退 map。到 12.4 它已經不在了，14.6 的 `LookupIterator::Delete` 對快速物件一律先轉成字典。引擎細節會過期，靠量測，不要靠口訣。

**數值表示法也是 map 的一部分。** `s1.x` 是小整數（Smi），`s2.x` 是 1.5。V8 發現欄位要改成 double 表示，便建立新 map，把舊的標成 **deprecated**。`s3` 之後才建立，直接用新 map。舊物件呢？

```console
用過之前 false          ← s1 仍掛著舊 map
p.x = 3 之後 true       ← 對它做一次寫入，順便遷移到新 map
```

V8 不會掃描 heap 找出所有舊物件，而是等下次碰到才搬。所以混用整數與浮點數初始化同一個欄位，會產生一段新舊 map 並存的時間。

### 看物件的真實版面

`%DebugPrint` 會把內部結構印出來。這是 `new P(1, 2)`：

```console
DebugPrint: 0x2b16ff2dc69: [JS_OBJECT_TYPE]
 - map: 0x3d929e8d70b9 <Map[104](HOLEY_ELEMENTS)> [FastProperties]
 - elements: 0x22926b800dd1 <FixedArray[0]> [HOLEY_ELEMENTS]
 - properties: 0x22926b800dd1 <FixedArray[0]>
 - All own properties (excluding elements): {
    ... #x: 1 (const data field 0, attrs: [WEC]) @ Any, location: in-object
    ... #y: 2 (const data field 1, attrs: [WEC]) @ Any, location: in-object
 }
0x3d929e8d70b9: [Map] in OldSpace
 - instance size: 104
 - inobject properties: 10
 - unused property fields: 8
 - stable_map
 - back pointer: 0x3d929e8d7061 <Map[104](HOLEY_ELEMENTS)>
 - construction counter: 6
...
```

- `instance size: 104`：3 個標頭欄位（map、properties、elements）共 24 bytes，加上 10 個 8-byte 欄位。
- 只有兩個屬性卻留了 10 格。V8 不知道建構子以後會加多少欄位，先多給一些。`construction counter` 倒數到 0 之後，V8 把沒用到的空間收回，這叫 **slack tracking**。[Ch 32](./32-escape-analysis.md) 量到的 `P` 型物件就是收縮後的 40 bytes（24 + 2×8）。
- `const data field`：V8 記得這個欄位初始化後沒改過。最佳化編譯器可以把它當常數，[Ch 30](./30-speculation-deopt.md) 會看到打破這個假設的後果。

## 底層機制：一個 IC 從空白到放棄

IC 的內容存在回饋向量裡，每個原始碼位置一格。直接把它印出來：

```js
function getX(o) { return o.x; }
%EnsureFeedbackVectorForFunction(getX);   // 不等 8 次呼叫，立刻配置回饋向量
getX({ x: 1 });
%DebugPrint(getX);                        // 其他形狀依此類推
```

摘出 `slot #0` 的變化：

```console
（還沒呼叫）
 - slot #0 LoadProperty UNINITIALIZED
（{x}）
 - slot #0 LoadProperty MONOMORPHIC
   [weak] 0x…3ed9 <Map[32]>: LoadHandler(Smi)(kind = kField, is in object = 1, is double = 0, field index = 3)
（再加 {a, x}）
 - slot #0 LoadProperty POLYMORPHIC
   [weak] 0x…3ed9 <Map[32]>: LoadHandler(Smi)(kind = kField, is in object = 1, is double = 0, field index = 3)
   [weak] 0x…3fe9 <Map[40]>: LoadHandler(Smi)(kind = kField, is in object = 1, is double = 0, field index = 4)
（看過 5 種之後）
 - slot #0 LoadProperty MEGAMORPHIC
     [0]: <Symbol: (megamorphic_symbol)>
```

這就是模型裡的 `entries`。每筆是「map → handler」：

- **`[weak]`**：IC 用弱參照指向 map，不會因為記過它就讓整串物件無法回收。
- **handler**：編碼好的「怎麼拿」。`field index = 3` 是第 3 個 8-byte 格，位移 24，前三格是標頭。handler 也可以表示 getter、prototype 上的常數等。
- 變成 megamorphic 之後，**之前的紀錄全部丟掉**。最佳化編譯器來讀這一格時，什麼都學不到。

狀態轉換也能用 `--log-ic` 留下記錄：

```console
$ node --allow-natives-syntax --log-ic --logfile=ics.log --no-logfile-per-isolate icsmall.js
$ grep '^LoadIC' ics.log | grep ',x,'      # 只留行、欄、舊狀態、新狀態
1,29,0,1
1,29,1,P
1,29,P,P
1,29,P,P
1,29,P,N
```

`0`、`1`、`P`、`N` 分別是 uninitialized、monomorphic、polymorphic、megamorphic。`icsmall.js` 對第 1 行第 29 欄的 `o.x` 餵了六個物件，其中前兩個同形狀，所以只有五次轉換。IC 命中時不會留紀錄，**只有 miss 才會進 runtime**。

### 最佳化後變成什麼

當 IC 是 monomorphic，Turbofan 產生的機器碼是（完整反組譯在 Ch 30）：

```asm
testb rdx,0x1                     ; 是 heap 物件，還是 Smi？
jz    <deopt: Smi>
movq  rcx,0x2071f5e571c1          ; 期望的 map，直接嵌在程式碼裡
cmpq  [rdx-0x1],rcx               ; 物件的 map 對嗎？
jnz   <deopt: wrong map>
movq  rcx,[rdx+0x17]              ; 讀欄位
```

一次比較加一次讀取，和 C 的 `p->x` 只差那個檢查。`-0x1` 與 `+0x17` 是因為 V8 的 heap 指標最低位元固定為 1，用來和 Smi 區分，所以每個位移都要減 1：24 − 1 = 23 = 0x17。

更重要的是**同一個 map 檢查可以涵蓋好幾次存取**。檢查過一次，後面的 `o.y`、`o.z` 位置都已知，中間沒有可能改變 map 的操作時不必重查。因此 monomorphic 的好處不只是單次存取快，它讓後續的 inline、範圍分析與逃逸分析有東西可以依據。

## 量測

```js
const S = Number(process.argv[2]);
const mk = [
  (v) => ({ x: v }),
  (v) => ({ a: 0, x: v }),
  (v) => ({ a: 0, b: 0, x: v }),
  (v) => ({ a: 0, b: 0, c: 0, x: v }),
  (v) => ({ a: 0, b: 0, c: 0, d: 0, x: v }),
  (v) => ({ a: 0, b: 0, c: 0, d: 0, e: 0, x: v }),
  (v) => ({ a: 0, b: 0, c: 0, d: 0, e: 0, f: 0, x: v }),
  (v) => ({ a: 0, b: 0, c: 0, d: 0, e: 0, f: 0, g: 0, x: v }),
];
const N = 1 << 12;
const objs = Array.from({ length: N }, (_, i) => mk[i % S](i & 15));
function sum(list) {
  let s = 0;
  for (let i = 0; i < list.length; i++) s = (s + list[i].x) | 0;
  return s;
}
let best = Infinity, r;
for (let k = 0; k < 3000; k++) {
  const t0 = performance.now();
  for (let m = 0; m < 10; m++) r = sum(objs);
  best = Math.min(best, performance.now() - t0);
}
console.log(`${S} 種形狀: ${(best * 1e6 / (N * 10)).toFixed(2)} ns/次  (結果 ${r})`);
```

```console
$ for s in 1 2 3 4 5 8; do node ic.js $s; done
1 種形狀: 0.64 ns/次  (結果 30720)
2 種形狀: 0.65 ns/次  (結果 30720)
3 種形狀: 1.05 ns/次  (結果 30720)
4 種形狀: 1.86 ns/次  (結果 30720)
5 種形狀: 4.82 ns/次  (結果 30720)
8 種形狀: 3.41 ns/次  (結果 30720)
```

條件：每次呼叫走訪 4096 個物件，取 3000 輪的最小值，WSL2。

- 1 到 2 種幾乎沒差，4 種大約是 3 倍，跨過 4 之後到 5–7 倍。
- 8 種竟然比 5 種快。這與「形狀越多越慢」不符。兩者走的是同一條 megamorphic 路徑，差別可能在分支預測與 stub cache 的落點，但 WSL2 下我們沒有硬體計數器可以佐證，**原因未確認**。
- 把上限調到 8（`--max-valid-polymorphic-map-count=8`），8 種形狀變成 2.77 ns，稍快於 megamorphic 的 3.41 ns，但仍遠慢於 monomorphic。所以把上限設高不是免費的解法。

只用低階層（`--no-maglev --no-turbofan`）跑同一份程式：1 種 16.0 ns，2 種 16.9 ns，5 種 29.8 ns。也就是說**monomorphic 的好處大部分要等最佳化編譯器出手才拿得到**：直譯層的差距不到 2 倍，最佳化後是 7 倍以上。

### 兩個真實情境

**同樣的欄位，不同的加入順序。** 三個欄位隨 `i % 6` 以六種順序加入，等於六種 map：

```console
一致 0.79 ns/次
打亂 4.77 ns/次
```

這在實務上常見於「有條件才加某個欄位」的程式：

```js
// before：最多 4 種形狀
function make(r) { const o = { id: r.id };
  if (r.name) o.name = r.name;
  if (r.tag) o.tag = r.tag;
  return o; }
// after：固定 1 種形狀
function make(r) { return { id: r.id, name: r.name ?? null, tag: r.tag ?? null }; }
```

代價是語意有差：`'name' in o` 與 `Object.keys` 的結果變了，要確認沒有人依賴它。

**`delete` 與設成 `undefined`。**

```console
none       0.67 ns/次
undefined  0.63 ns/次
delete     9.08 ns/次
```

所有物件都先有 `t` 與 `x`，接著對 `t` 做不同處理，量的是讀 **`x`** 的時間。刪掉一個不相干的欄位，讀另一個欄位就慢了 13 倍以上，因為整個物件變成字典。

## 對比與取捨

| 方案 | 做法 | 為什麼 V8 沒有（只）用它 |
|---|---|---|
| 每個物件一張雜湊表 | 結構最自由 | 每次存取都查表；鍵也要跟著每個物件存一份 |
| 要求宣告 class，版面固定 | 位移在編譯期已知 | JS 語意允許任意增刪欄位，不能禁止 |
| 全域查找快取 | 所有位置共用一張 `(map, 名稱) → 位置` | 仍要算雜湊；**而且無法告訴編譯器某一行看過什麼型別**。V8 把它留作 megamorphic 的後備 |
| hidden class + IC | 版面共用、結果記在程式碼位置 | 採用。代價是 map 與回饋向量的記憶體，以及形狀過多時退化 |
| 當作 map 使用的物件 | 字典模式 | V8 對鍵很多或刪除過的物件採用 |

如果你的物件本來就是「動態鍵 → 值」的對照表，正確答案是用 JS 的 `Map`，不是努力讓它 monomorphic。

## 踩雷集錦

1. **「用 class 就保證同形狀」**：建構子裡有條件地加欄位，或在外面事後加欄位，照樣分岔。上面的 `q.z = 5` 就是。
2. **「欄位名字一樣就同形狀」**：順序、出身、數值表示法都算數。用 `%HaveSameMap` 驗證。
3. **「polymorphic 很慘，要全部消滅」**：量到的 2 種形狀與 1 種幾乎無差。真正該避免的是熱路徑上的 megamorphic。
4. **「函式是 megamorphic」**：狀態屬於**存取位置**，不屬於函式或物件。同一函式裡 `a.x` 可以是 monomorphic，下一行的 `b.x` 是 megamorphic。
5. **「共用的小工具函式沒有代價」**：`const getX = o => o.x` 被全專案使用，那一個位置會看到所有形狀。inline 救不了它，因為回饋按原始碼位置存放，不按呼叫點分開。在熱迴圈直接寫 `o.x` 反而保住回饋。
6. **「`delete` 最後一個欄位沒關係」**：在 V8 14.6 上實測，一樣進字典模式。

## 進階：再往深一層

- **原型鏈上的方法**：`o.sound()` 的 `sound` 在 prototype 上。V8 仍只比對 `o` 的 map，因為 map 記著 prototype 是誰；至於「prototype 有沒有被改過」，靠 validity cell 或編譯依賴來追蹤。修改 prototype 因此會讓別處的程式碼失效。
- **elements kind**：以整數為鍵的內容（陣列元素）與具名屬性分開存放，map 也記錄元素種類：全是 Smi、全是 double、任意值，以及有沒有洞。種類只會往更一般的方向走。往整數陣列塞一個 `1.5` 再拿掉，種類不會自動變回來（`%HasDoubleElements` 仍是 `true`）。
- **PIC 是投機的前身**：Hölzle 等人 1991 年的論文量到，單靠 PIC 的中位加速是 11%；把 PIC 收集的型別用來重新編譯，中位加速提高到 27%。收集型別的價值比快取本身更大。下一章整章都建立在這件事上。

## 動手練習

1. 替 `shapes.py` 加上 stub cache：一個 16 格的全域表，以 `(id(shape), name)` 的雜湊定位，衝突就覆寫。觀察 5 種與 50 種形狀時的查表次數。
2. 預測下面兩行的輸出，再用 `--allow-natives-syntax` 執行：

```js
class A { constructor(v) { this.v = v; } }
const a1 = new A(1), a2 = new A("s"), a3 = new A(2);
console.log(%HaveSameMap(a1, a2), %HaveSameMap(a1, a3), %HaveSameMap(a2, a3));
```

<details>
<summary>思考方向</summary>

欄位表示法從 Smi 變成一般標記值時，V8 有機會就地放寬描述，不必像 Smi → double 那樣換新 map，因為 Smi 與指標都放得進同一個 8-byte 標記欄位。本章環境跑出 `true true true`：三個物件仍共用同一個 map，只是欄位描述變寬了。

</details>

3. 找一個你自己的 Node 專案，用 `--log-ic` 跑一次測試，統計轉換到 `N` 的位置有哪些。先找出熱路徑再決定要不要改，冷路徑的 megamorphic 不值得處理。

## 本章重點整理

- map 描述物件的版面並由同構物件共用；加欄位沿轉移樹前進，順序與出身都會影響終點。
- IC 把「map → 怎麼取值」記在每個存取位置，上限 4 種，超過就清空並改用全域 stub cache。
- IC 內容就是最佳化編譯器的型別回饋；megamorphic 的真正代價是編譯器失去依據。
- 熱路徑上固定欄位集合與順序，不要用 `delete`。

## 自我檢核

- [ ] 能徒手畫出 `const o = {}; o.a = 1; o.b = 2;` 產生的 map 轉移，並說明 `o` 停在哪裡
- [ ] 同事說「把這個物件多加一個可選欄位，沒差吧」，你會怎麼評估？
- [ ] 能解釋為什麼 IC 要存在程式碼位置，而不是存在物件或函式
- [ ] 不看表格，說出 megamorphic 之後最佳化編譯器損失了什麼
- [ ] 能舉出一個應該放棄 hidden class、改用 `Map` 的情境

## 延伸閱讀

### 論文

- **[Optimizing Dynamically-Typed Object-Oriented Languages With Polymorphic Inline Caches](https://bibliography.selflanguage.org/_static/pics.pdf)** — Hölzle、Chambers、Ungar，ECOOP（1991）
  - **讀哪裡**：摘要與 PIC 的介紹，接著看談到「用型別資訊重新編譯」的部分
  - **能學到什麼**：本章所有名詞的出處，以及型別回饋如何誕生。讀完本章就能看
- **[Efficient Implementation of the Smalltalk-80 System](https://web.stanford.edu/class/cs343/resources/smalltalk-80.pdf)** — Deutsch、Schiffman，POPL（1984）
  - **讀哪裡**：動態翻譯成機器碼，以及呼叫點快取查找結果的段落
  - **能學到什麼**：IC 最早的樣子。掃描檔，需要一點耐心

### 技術文章與官方文件

- **[JavaScript engine fundamentals: Shapes and Inline Caches](https://mathiasbynens.be/notes/shapes-ics)** — Mathias Bynens
  - **讀哪裡**：整篇，圖示很多
  - **能學到什麼**：各引擎用語的對照。不需要編譯器背景
- **[What's up with monomorphism?](https://mrale.ph/blog/2015/01/11/whats-up-with-monomorphism.html)** — Vyacheslav Egorov（2015）
  - **讀哪裡**：「Speculations and optimizations」與「Undiscussed」
  - **能學到什麼**：單型化如何影響最佳化編譯器。文中引擎細節屬於舊版 V8，概念仍適用
- **[The story of a V8 performance cliff in React](https://v8.dev/blog/react-cliff)** — Benedikt Meurer、Mathias Bynens，V8 Blog（2019）
  - **讀哪裡**：「Shape deprecations and migrations」以後
  - **能學到什麼**：本章 Smi／double 那一段在真實專案造成的問題

IC 告訴編譯器「到目前為止只看過這種形狀」。這不是證明，只是統計。下一章看編譯器怎麼拿這種不可靠的資訊產生正確的程式。

→ [Ch 30 投機最佳化、guard 與 deopt](./30-speculation-deopt.md)

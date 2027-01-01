# Ch 4 — 物件佈局：Map（hidden class）與 property 儲存

> **目標**：搞懂 V8 怎麼用一個叫 **Map（hidden class）** 的東西描述物件的「形狀」，property 實際上存在哪三個地方（in-object / properties backing store / elements），以及為什麼「每個 HeapObject 的 offset 0 都是 Map 指標」會讓 Map 成為 type confusion 的正面戰場。這章是 Ch 9 之後所有物件混淆攻擊的地基。

> **環境**：V8 13.x、x86-64、pointer compression 預設開啟。欄位 offset 以此為準；關壓縮或換版本時數字會變，會特別標注。

## 為什麼需要這個？

JavaScript 是動態語言：物件可以隨時加欄位、刪欄位、改型別。最天真的實作是每個物件自己揹一個 hash table（property 名稱 → 值），存取一個 property 就查一次 hash。這樣**對、但慢**——每次 `o.x` 都要 hash 一次字串、處理碰撞，而且每個物件都重複存一份「我有哪些 key」的 metadata，記憶體爆炸。

真實程式裡，大量物件其實「長得一樣」：`{x, y}` 的點、`{name, age}` 的使用者，成千上萬個同形狀物件。V8 的洞見是：**把「形狀」這件事抽出來，讓所有同形狀的物件共享一份形狀描述**，物件本體只存值。這份共享的形狀描述就是 **Map**（V8 的內部名字；其他引擎叫 hidden class、shape、structure）。

這對利用者為什麼關鍵？因為 Map 回答了「這塊記憶體是什麼型別、多大、欄位怎麼排」這三個問題，而 V8 **完全信任** offset 0 的 Map 指標。如果你能讓一個「其實是 double 陣列」的記憶體掛上「我是普通物件」的 Map，V8 就會用錯誤的佈局去讀寫它——這就是 type confusion，整個 V8 利用的半壁江山。先懂 Map 正常怎麼運作，才懂它被濫用時發生什麼。

## 先建立直覺

把 Map 想成一張**貼在物件額頭上的「規格標籤」**。物件本體只是一排格子裝值；要知道「第 2 格叫什麼名字、是什麼型別、第 3 格在哪」，V8 不看物件本身，而是去看那張標籤。

```
   三個長得一樣的物件           它們共享的一張 Map
   ┌──────────────┐
   │ Map ────────────┐
   │ x = 1        │  │        ┌────────────────────────┐
   │ y = 2        │  ├───────▶│ Map (shape of {x, y})   │
   └──────────────┘  │        │  type = JS_OBJECT       │
   ┌──────────────┐  │        │  instance_size = 24     │
   │ Map ─────────────┤        │  descriptors:           │
   │ x = 9        │  │        │    "x" → in-obj slot 0  │
   │ y = 8        │  │        │    "y" → in-obj slot 1  │
   └──────────────┘  │        └────────────────────────┘
   ┌──────────────┐  │
   │ Map ─────────────┘
   │ x = 5        │           值跟著物件走，形狀跟著 Map 走
   │ y = 6        │
   └──────────────┘
```

一句話直覺：**值在物件裡，形狀在 Map 裡，同形狀物件共用一張 Map。** 存取 `o.x` 的快路徑是「看 Map 說 x 在第 0 格 → 直接去物件第 0 格拿」，不需要 hash。

> 如果你對「offset 0 永遠是 Map 指標」還沒感覺，先回看 [Ch 3 — 值的表示](./03-value-representation.md) 的「HeapObject 的開頭：Map 指標」節。本章就是把那個不變式展開。

## Map 裡到底有什麼

Map 自己也是一個 HeapObject（所以它 offset 0 也有一個 Map——Map 的 Map，叫 meta-map，指向自己那類）。一張 Map 大致裝這些（欄位名用 V8 慣用稱呼，offset 隨版本變，別背死）：

```
  Map
  ┌──────────────────────────────────────────┐
  offset 0:  meta-map 指標
  +4:        instance_size      物件要配多大（bytes）
  +8:        instance_type      JS_OBJECT_TYPE / JS_ARRAY_TYPE / ...
  +?:        bit_field 1/2/3     flags：是否 dictionary mode、elements kind、
  +?:        prototype           這型別的 __proto__
  +?:        constructor_or_...
  +?:        instance_descriptors 指向 DescriptorArray（有哪些 named property）
  +?:        transitions         形狀轉移表（Ch 5 主題）
  └──────────────────────────────────────────┘
```

對利用者最重要的三個欄位：

1. **instance_type**：V8 判斷「這是陣列還是普通物件還是函式」就看它。type confusion 的本質是讓 V8 讀到錯的 instance_type 對應的佈局。
2. **instance_size**：物件配置多大。改錯這個 → 邊界算錯 → OOB。
3. **elements kind**（藏在 bit field）：這物件的索引元素（`o[0]`、`o[1]`）是 Smi、double 還是 tagged——Ch 6 整章在講，是 OOB 原語的主角。

> 用 `%DebugPrint(o)` 會把 Map 位址和它的 instance_type、elements kind、descriptors 一次印出來。Ch 0 你已經看過那坨輸出，現在每一行都對得上號了。

## property 存在哪：三個去處

這是本章最該內化的結構。V8 的一個 JSObject property 不是只有一個存法，而是**三個不同的儲存區**，各有各的 Map 欄位描述：

```
  JSObject @ addr
  ┌─────────────────────────────┐
  offset 0:  Map 指標              ──▶ 形狀（有哪些 named property、各在哪）
  +4:        properties 指標       ──▶ 具名 property 的「溢出區」(backing store)
  +8:        elements 指標         ──▶ 索引 property (o[0], o[1]...) 的存放處
  +12:       in-object property 0  ┐
  +16:       in-object property 1  ├─ 直接長在物件身上的具名 property
  +20:       ...                   ┘
  └─────────────────────────────┘
```

拆開講：

**(a) in-object properties**：直接長在物件記憶體裡的具名 property。最快——存取不需要任何 indirection，V8 看 Map 說「x 在 in-object 第 0 格」就直接讀 `addr + 12`。但數量在物件配置時就固定了（由 constructor 的 **slack tracking** 決定預留幾格），滿了就得往下一個去處溢出。

**(b) properties backing store**（`properties` 欄位指向的 FixedArray）：當 in-object 格子用完，新的具名 property 存到這個獨立的陣列。多一層 indirection（先讀 properties 指標、再 index），稍慢。

**(c) elements**（`elements` 欄位指向的 FixedArray / FixedDoubleArray）：**索引**型 property——`o[0]`、`arr[5]`——存這裡。這是和具名 property 完全分開的世界，由 **elements kind** 描述元素型別。Ch 6、Ch 10（OOB elements）主場就在這。

> **為什麼要分三區？** 因為三種存取模式的優化方向不同：具名 property 的 key 是編譯期常見的少數字串、適合用共享 Map 描述；索引 property 是連續整數、適合當緊湊陣列。硬塞進同一個結構，兩邊都優化不好。

### fast mode vs dictionary mode

上面講的「Map + descriptor 描述形狀」是 **fast mode（fast properties）**。但如果一個物件被瘋狂地加／刪 property，維護 Map 轉移鏈（Ch 5）和 descriptor array 的成本會超過好處。這時 V8 把物件**降級成 dictionary mode（slow properties）**：形狀資訊不再靠共享 Map，而是把 key→值 直接塞回物件自己的一個字典（現代 V8 是 **SwissNameDictionary**，全域物件等少數地方還用舊的 NameDictionary）。

```
  fast mode：   形狀在 Map（共享），存取走 Map descriptor 查 offset
  dictionary： 形狀在物件自己的 SwissNameDictionary，存取回到 hash 查找
```

對利用者的意義：很多 JIT 優化（inline cache、TurboFan 的 map check）只對 fast mode 物件成立；把物件推進 dictionary mode 會改變它的記憶體佈局與優化假設——這在某些 exploit 的 heap grooming（Ch 26）和觸發特定路徑時會被利用。現在先知道「物件有快慢兩種形狀儲存，瘋狂加刪 key 會從快掉到慢」。

## 底層機制：一次 `o.x` 的快路徑

把上面串起來，看 V8 執行 `o.x` 在 fast mode 做了什麼：

```
  讀 o.x：
  1. 從 o 的 offset 0 拿 Map
  2. 在 Map 的 DescriptorArray 找 "x"
        → 得到：x 在 in-object slot 0，representation = Smi
  3. 直接讀 o + (12 + 0*4)，拿到值
  （沒有 hash、沒有字串比較——全是算好的 offset）
```

而且 V8 會把步驟 1–2 的結果**快取**起來（inline cache，IC）：第一次 `o.x` 記住「如果 Map 是 M，x 就在 offset 12」，下次同 Map 直接跳到步驟 3。這就是為什麼「同形狀物件共享 Map」是效能命脈——IC 用 Map 當 key。

> 這條路徑之所以能這麼快，前提是「Map 沒變」。一旦 `o` 的形狀變了（加了新 property、elements kind 升級），Map 就換了，IC 失效、要重新查。**形狀穩定 = 快**，是理解 Map 轉移（Ch 5）動機的關鍵。

## 具體範例：同形狀共享、異形狀分家

在 node（帶 `--allow-natives-syntax`）上可以觀察 Map 的共享與分裂。以下輸出格式示意，**實際位址每次不同、本寫作環境未實跑 d8**：

```js
// shape.js  —  node --allow-natives-syntax shape.js
function Point(x, y) { this.x = x; this.y = y; }

let a = new Point(1, 2);
let b = new Point(3, 4);
%DebugPrint(a);   // 期望：JS_OBJECT_TYPE，map 0x....A
%DebugPrint(b);   // 期望：同一個 map 0x....A —— 共享！

let c = new Point(5, 6);
c.z = 7;          // 多一個 property → 形狀變了
%DebugPrint(c);   // 期望：不同的 map 0x....B —— 分家
```

重點不是位址，是**關係**：`a` 和 `b` 的 Map 相同（同形狀共享），`c` 加了 `z` 之後 Map 不同（形狀一變就換 Map）。這正是下一章「Map 轉移」要展開的：`c` 的新 Map 是從舊 Map **轉移**出來的。

第二個範例，看三個儲存區怎麼被填：

```js
let o = {};
o.a = 1; o.b = 2; o.c = 3;   // 先填 in-object slots（slack tracking 預留的）
o.d = 4; o.e = 5; /* ... 很多 ... */ // 填滿後溢出到 properties backing store
o[0] = 10; o[1] = 20;        // 索引 property → 進 elements，和上面完全分開
```

`o.a` 走 in-object、`o[0]` 走 elements，兩者在記憶體裡是不同區塊、不同描述機制——這個分離要牢牢記住。

## 對比與取捨

| 儲存區 | 存什麼 | 由誰描述 | 存取速度 | 利用相關 |
|---|---|---|---|---|
| in-object property | 具名 `o.x`（前幾個） | Map 的 DescriptorArray | 最快（無 indirection） | 混淆 Map 後最先錯位的欄位 |
| properties backing store | 具名 `o.x`（溢出的） | Map 的 DescriptorArray | 中（一層 indirection） | 可被當成受控 FixedArray |
| elements | 索引 `o[0]` | elements kind（bit field） | 中 | OOB 原語主場（Ch 10） |
| dictionary mode | 瘋狂加刪後的具名 | 物件自帶字典 | 慢（hash） | 改變佈局與 JIT 假設 |

本質取捨：**共享 Map** 用「形狀穩定」換「存取極快 + 省記憶體」，代價是形狀一變就要換 Map、可能製造一堆 Map。dictionary mode 反過來，用「慢查找」換「任意加刪不製造 Map」。

## 踩雷集錦

1. **把 V8 的「Map」當成 JavaScript 的 `Map` 物件**：完全無關。本章的 Map 是 hidden class（形狀描述），JS 的 `Map` 是鍵值集合容器。英文資料混用時看上下文。
2. **以為所有 property 都存在物件「裡面」**：只有前幾個具名 property 在 in-object，其餘溢出到 properties backing store，索引 property 又在另一個 elements。算 offset 前先確認你要的 property 在哪一區。
3. **以為加一個 property 只是改值**：加**新**的具名 property 會改變形狀 → 換 Map（Ch 5）。改**已存在**的 property 值通常不換 Map（除非型別變到 Map 描述不了）。這兩者對 IC 和 JIT 假設影響天差地別。
4. **以為 in-object 格數可以無限**：slack tracking 在物件配置時就定了預留幾格，用完就溢出到 backing store，不會回頭追加 in-object 格。
5. **背死欄位 offset**：`instance_size`、`descriptors` 等在 Map 裡的 offset 隨 V8 版本改。利用時用 `%DebugPrint` / `job` 現場確認，不要抄舊 writeup 的硬編 offset。

## 進階：再往深一層

- **slack tracking**：V8 一開始給 constructor 的物件預留「寬鬆」的 in-object 格數，跑幾輪後若發現用不到就「收緊」instance_size、把多的格還掉。這個過程中物件的 Map 和大小會變——某些 exploit 刻意控制 slack tracking 狀態來拿到可預測佈局。見 `src/objects/map.h` 的 slack tracking 註解。
- **DescriptorArray 的結構**：每個 descriptor 存 key、`PropertyDetails`（在 in-object 還是 backing store、第幾格、representation：Smi/Double/Tagged/HeapObject）。Map generalization（當一個欄位被塞進它裝不下的型別，representation 要放寬）是 JIT 型別推斷 bug 的溫床，Ch 16 會回來。
- **map 的 `bit_field3`**：壓了 dictionary mode flag、是否 deprecated、number_of_own_descriptors 等。解讀 gdb dump 常要拆這個欄位，拆法見 `src/objects/map.h`。
- **meta-map**：Map 自己的 Map 指向 meta-map（固定在 read-only space）。遍歷物件圖、確認「這真的是一張 Map」時會用到。

## 本章重點整理

- Map（hidden class）描述物件的**形狀**：型別、大小、有哪些具名 property 各在哪、elements kind。同形狀物件共享同一張 Map。
- property 存三個地方：in-object（最快）、properties backing store（溢出）、elements（索引型，由 elements kind 描述）——三區分離，別混算 offset。
- fast mode 靠共享 Map + DescriptorArray；瘋狂加刪 property 會降級到 dictionary mode（物件自帶 SwissNameDictionary）。
- offset 0 的 Map 被 V8 完全信任，是 type confusion 的著力點：換掉 Map = 讓 V8 用錯佈局看記憶體。

## 自我檢核

- [ ] 能解釋「為什麼同形狀的一萬個物件只需要一張 Map」，以及這對存取速度和記憶體的意義。
- [ ] 不看筆記，能說出 property 的三個儲存區各存什麼、哪個最快、哪個是 OOB 主場。
- [ ] 能解釋 fast mode 和 dictionary mode 的差別，以及什麼操作會讓物件從快掉到慢。
- [ ] 能說出為什麼「換掉一個物件的 Map」就能造成 type confusion——和 instance_type / instance_size 的關係。

## 延伸閱讀

### 官方文件 / 原始碼

- **[Maps (Hidden Classes) in V8](https://v8.dev/docs/hidden-classes)** 與 **[Fast properties in V8](https://v8.dev/blog/fast-properties)**
  - **讀哪裡**：hidden-classes 看「共享 Map」概念；fast-properties 看 in-object / backing store / dictionary 三態與 slack tracking。
  - **和本章關聯**：本章三儲存區與 fast/slow mode 的權威出處，v8.dev 第一手。
  - **前提**：本章讀完即可，無需讀 code。

- **[Object Fields, Elements, and Map Generalization（fields-and-elements.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/objects/fields-and-elements.md)**
  - **讀哪裡**：field representation 與 map generalization 那幾節。
  - **學到什麼**：DescriptorArray 裡 representation 怎麼隨型別放寬——Ch 16 JIT typer bug 的前置。
  - **前提**：本章 + Ch 3。

### 技術文章

- **[Each JavaScript object in V8 looks like this](https://gist.github.com/mraleph/49c69e4b90ee3590a957)** — Vyacheslav Egorov（mraleph，前 V8 工程師）
  - **這篇說什麼**：用一張圖把 JSObject 的 map/properties/elements/in-object 佈局講透。
  - **讀哪裡**：整篇很短，對照本章「三個去處」那張圖看。
  - **為什麼值得讀**：作者是 V8 核心開發者，是這個佈局最精煉的第一手說明。
  - **前提**：本章。

- **[browser-pwn: JS Objects](https://daniellimws.github.io/notes/browser-pwn/js-objects)** — Daniel Lim
  - **這篇說什麼**：從利用者角度實地 `%DebugPrint` 拆 JSObject 與 Map 欄位。
  - **讀哪裡**：JSObject 佈局與 Map 欄位那段，跟著在自己 d8 上對一遍。
  - **為什麼值得讀**：把本章結構落到真實 gdb 輸出，補上「怎麼親手驗證 offset」。
  - **前提**：本章 + Ch 0 的 gdb 環境。

懂了「一張 Map 描述一個形狀」，自然的下一個問題是：**形狀變了怎麼辦？** V8 不是每次都重算，而是建一棵「轉移樹」把形狀演化串起來——這既是效能設計，也是 exploit 操控物件形狀的手術台。

→ [Ch 5 Map 轉移與轉移樹](./05-map-transitions.md)

# Ch 5 — Map 轉移與轉移樹

> **目標**：搞懂當物件形狀改變（加 property、改 elements kind）時，V8 怎麼用一棵**轉移樹（transition tree）**重用既有 Map，而不是每次重造；理解「加 property 的順序會造出不同的 Map」，以及 deprecated map / map generalization 的概念——這些都是 JIT 做 map check 假設、以及利用者操控形狀的基礎。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

Ch 4 說「形狀一變就換 Map」。但如果每次 `o.y = 2` 都從頭造一張全新 Map，會有兩個問題：一是慢（造 Map、填 DescriptorArray 不便宜），二是**同樣演化路徑的物件拿到不同 Map**——那 inline cache 就廢了，因為 IC 用 Map 當 key，形狀相同卻 Map 不同就無法共用快取。

所以 V8 需要一個保證：**「以相同順序加上相同 property」的物件，必須拿到同一張 Map。** 達成這個保證的機制，就是轉移樹——把 Map 的演化組織成一棵樹，相同路徑走到相同節點。這章就是講這棵樹怎麼長、怎麼被重用、什麼時候會「爛掉」（deprecated）。

對利用者：TurboFan 把「這個 `o` 的 Map 是 M」當成優化前提（省掉型別檢查、直接用算好的 offset）。這個前提的有效性完全建立在轉移樹的規則上。懂轉移，才懂 Ch 16 之後「怎麼讓 JIT 的 map 假設和真實 Map 對不上」。

## 先建立直覺

把空物件 `{}` 想成一棵樹的**樹根**。每加一個 property，就沿著一條「邊」走到一個子節點；邊的標籤是「加了哪個 property」。走過相同的邊序列，就到達相同的節點（相同的 Map）。

```
            {}  (根 Map M0)
             │  加 "x"
             ▼
           {x}  (M1)
             │  加 "y"
             ▼
          {x,y} (M2)
           ╱   ╲  
     加 "z"     加 "w"
        ▼          ▼
     {x,y,z}(M3) {x,y,w}(M4)
```

一句話直覺：**Map 不是孤立的標籤，是一棵演化樹上的節點；「加 property」是沿邊往下走，相同路徑保證到相同 Map。** 所以 `new Point(x,y)` 造的每個物件，都沿 `{}→{x}→{x,y}` 這條路走到同一個 M2——這正是 Ch 4「a 和 b 共享 Map」的底層原因。

> 回看 [Ch 4](./04-object-layout-maps.md)「同形狀共享、異形狀分家」那個範例：`c.z = 7` 讓 `c` 從 M2 沿一條新邊走到 M3。現在你知道 M3 不是憑空造的，是從 M2 **轉移**出來並掛在樹上的。

## 轉移怎麼運作

每張 Map 裡有個 **transitions** 欄位（Ch 4 提過），記錄「從我這裡，加上某個 property 會到哪張 Map」。加 property 時：

```
  o.y = 2   （o 當前 Map = M1，形狀 {x}）
  1. 查 M1 的 transitions：有沒有 "y" 這條邊？
  2a. 有  → 直接走過去，o.Map = 既有的 M2。（重用，快）
  2b. 沒有 → 造一張新 Map M2（{x,y}），在 M1 加一條 "y"→M2 的邊，
             o.Map = M2。（下個物件走同路就能重用）
```

關鍵是 **2a 的重用**：第一個 `Point` 物件造出整條 `{}→{x}→{x,y}` 並記下邊，之後每個 `Point` 都走 2a 直達 M2。這就是為什麼「同 constructor、同賦值順序」的物件共享 Map。

### 順序敏感：同 property、不同順序 = 不同 Map

因為是沿邊走，**加 property 的順序決定走哪條路**。順序不同，到達不同節點：

```js
let a = {};  a.x = 1;  a.y = 2;   // {}→{x}→{x,y}  到 Map P
let b = {};  b.y = 2;  b.x = 1;   // {}→{y}→{y,x}  到 Map Q  (≠ P！)
```

`a` 和 `b` 最終都有 `x`、`y` 兩個 property，**但 Map 不同**——因為走的路不同。這是 V8 一個經典的效能陷阱：如果你的程式用不一致的順序初始化「同一種」物件，會造出多張 Map，IC 變成 polymorphic（甚至 megamorphic），優化失效。

> **實務建議（也是面試常考）**：永遠用**固定順序**初始化物件的 property——最好在 constructor 裡一次賦值完。避免「先建空物件、之後東一個西一個補 property」，那會製造 Map 爆炸。

## 底層機制：為什麼轉移樹能保證重用

轉移樹的重用靠一條規則：**邊用 (property 名稱, 屬性細節) 當 key**。只要 from-Map 相同、要加的 property 名稱與其 attribute（可寫/可枚舉等）相同，就走同一條邊、到同一個 to-Map。

```
  M1 的 transitions（概念上是一張小表）
  ┌──────────────┬────────┐
  │ edge key     │ to-Map │
  ├──────────────┼────────┤
  │ "y" (普通)   │  M2    │
  │ "z" (普通)   │  M5    │
  │ "y" (只讀)   │  M6    │   ← 同名但 attribute 不同，是不同的邊
  └──────────────┴────────┘
```

這也解釋了一個細節：用 `Object.defineProperty` 把 property 設成 non-writable / non-enumerable，會走一條**和普通賦值不同的邊**，到不同 Map——所以「看起來只是加了個 y」卻拿到意外的 Map，常是 attribute 不同造成的。

### elements kind 也是一種轉移

不只加具名 property 會轉移，**改變 elements kind（Ch 6）也是沿轉移走**。例如一個 `PACKED_SMI_ELEMENTS` 陣列被塞進一個 double，它的 Map 會轉移到 `PACKED_DOUBLE_ELEMENTS` 版本。這是同一套轉移機制在 elements 維度上的體現，Ch 6 會專講它的「單向」特性。

## deprecated map 與 map generalization

轉移樹不是只會長、不會變。有一種情況樹會「就地改寫」：**field representation 放寬**。

舉例：Map M 說「property `x` 是 Smi」。某天一個物件往 `x` 塞了個 heap object（不是 Smi 了）。V8 不能讓 M 繼續宣稱「x 是 Smi」——那會讓依賴這個假設的 JIT code 讀到垃圾。於是 V8 做 **map generalization**：造一張更寬鬆的 Map M'（「x 是 Tagged，什麼都能放」），把舊的 M 標記成 **deprecated**，並讓之後碰到舊 M 的物件「遷移（migrate）」到 M'。

```
  舊： M  (x: Smi)         →  標記 deprecated（爛掉，別再用）
  新： M' (x: Tagged)      →  能裝 Smi 也能裝 heap object
  用舊 M 的物件下次被碰到時，lazy migrate 到 M'
```

對利用者，這一段是 Ch 16（typer / range types）和 Ch 14（elements-kind CVE 拆解）的直接前置：**map generalization 和 deprecation 的時機、以及 JIT 對「這個 Map 不會變」的假設之間的縫隙**，正是很多 V8 JIT bug 的根。JIT 在優化時嵌入了「物件是 Map M」的檢查與假設，如果某條路徑能讓物件形狀/representation 悄悄變了而 JIT 的假設沒跟著失效，就是可利用的型別混淆。

## 具體範例：觀察轉移與順序敏感

`node --allow-natives-syntax` 下的觀察（輸出示意，**本寫作環境未實跑 d8**）：

```js
// transition.js
let a = {}; a.x = 1; a.y = 2;
let b = {}; b.x = 3; b.y = 4;
%DebugPrint(a); %DebugPrint(b);   // 期望：a、b 同一張 map（同序 → 重用）

let c = {}; c.y = 1; c.x = 2;     // 反序
%DebugPrint(c);                   // 期望：和 a 不同的 map（走了不同邊）

// 觀察 map generalization：
function P(v){ this.f = v; }
let p1 = new P(1);          // f: Smi 的 map
let p2 = new P(2);          // 同上，共享
let p3 = new P({});         // f 塞進 object → f 的 representation 要放寬
%DebugPrint(p1);            // p1 的舊 map 可能被標 deprecated，遷移到更寬的 map
```

重點觀察兩件事：**同序共享、反序分家**（a==b 的 map，c 不同）；以及**往欄位塞更寬的型別會觸發 generalization**（p3 之後 p1 的 map 可能 deprecated）。這兩個現象就是本章機制的可見證據。

## 對比與取捨

| 情況 | V8 的動作 | 效能後果 | 利用相關 |
|---|---|---|---|
| 同序加相同 property | 走既有邊，重用 Map | 快，IC 命中 | 可預測形狀，grooming 友善 |
| 異序加相同 property | 走不同邊，不同 Map | IC polymorphic，變慢 | 製造多 Map 的手段 |
| 欄位塞進更寬型別 | map generalization，舊 Map deprecated | 遷移成本 + 重新優化 | JIT 假設失效的縫隙（Ch 16） |
| 瘋狂加刪 property | 降級 dictionary mode（Ch 4） | 回到 hash 查找 | 改變佈局與 JIT 假設 |

本質取捨：轉移樹用「結構化重用」換「極快的形狀判斷與 IC 共享」，代價是**對順序敏感、且需要一套 deprecation 機制處理形狀放寬**——而那套機制的邊界就是利用面。

## 踩雷集錦

1. **以為「有相同 property 就是相同 Map」**：錯。順序不同、attribute 不同，就是不同 Map。相同 Map 的條件是「走了相同的轉移路徑」。
2. **以為加 property 一定造新 Map**：不一定。若轉移樹上已有那條邊（前面的物件開過路），是**重用**既有 Map，不造新的。
3. **忽略 `Object.defineProperty` 的 attribute**：把 property 設成 non-enumerable/non-writable 走不同邊，拿到和普通賦值不同的 Map——debug「為什麼 map 不一樣」時第一個要查這個。
4. **以為 deprecated map 會立刻消失**：是 lazy migration——用到舊 Map 的物件下次被碰到才遷移。期間新舊 Map 並存，解讀 dump 時要留意物件可能還掛著 deprecated map。
5. **把「加 property 順序」當小事**：在熱路徑上製造多 Map 會讓 IC 從 monomorphic 掉到 mega-morphic，是真實的效能殺手，也是你刻意製造特定 Map 狀態的槓桿。

## 進階：再往深一層

- **transition array vs single transition**：Map 只有一條轉移時用省空間的 `Tuple3`/weak ref 表示，多條時才升級成 `TransitionArray`。解讀 Map 的 transitions 欄位要先判斷它是哪種形式，見 `src/objects/transitions.h`。
- **back pointer**：Map 有指回「上一個形狀」的 back pointer，用於遷移時回溯整條路徑。遍歷轉移樹、重建形狀歷史時會用到。
- **prototype transition**：改 `__proto__` 也會走一種特殊轉移（prototype transition），和加 property 的邊分開管理。
- **map generalization 的精確規則**：什麼時候 representation 從 Smi→Double→Tagged、什麼時候 field type 從具體 class 放寬到 Any，決定了哪些 JIT 假設會失效。權威在 `docs/objects/fields-and-elements.md` 的 generalization 章與 `src/objects/map-updater.cc`。這是 Ch 16 的硬前置。

## 本章重點整理

- Map 演化組織成**轉移樹**：加 property = 沿邊往下走，相同路徑保證到相同 Map，這是 IC 和「同 constructor 物件共享 Map」的底層原因。
- 轉移對**順序與 attribute 敏感**：同 property 不同序 = 不同 Map。固定順序初始化是效能與可預測性的關鍵。
- 往欄位塞更寬的型別觸發 **map generalization**：造更寬的新 Map、舊 Map 標 deprecated、物件 lazy 遷移。
- 這套機制的邊界（deprecation 時機、JIT 的 map 假設）正是 Ch 16 之後 JIT 型別混淆 bug 的根。

## 自我檢核

- [ ] 能畫出 `{}→{x}→{x,y}` 的轉移樹，並解釋為什麼兩個 `new Point` 物件共享 Map。
- [ ] 不看筆記，能說出「為什麼 `a.x=1;a.y=2` 和 `b.y=2;b.x=1` 拿到不同 Map」。
- [ ] 能解釋 map generalization 與 deprecated map 是什麼、為什麼需要、何時發生。
- [ ] 能說出轉移機制的哪個環節會變成 JIT 型別假設失效的縫隙（連到 Ch 16）。

## 延伸閱讀

### 官方文件 / 原始碼

- **[Maps (Hidden Classes) in V8](https://v8.dev/docs/hidden-classes)**
  - **讀哪裡**：transition 與 shared hidden class 那段。
  - **和本章關聯**：轉移重用與順序敏感的第一手說明。
  - **前提**：Ch 4。

- **[fields-and-elements.md — Map Generalization](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/objects/fields-and-elements.md)** 與 **[`src/objects/transitions.h`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/transitions.h)**
  - **讀哪裡**：generalization 規則那節；transitions.h 看單轉移 vs TransitionArray 的表示。
  - **學到什麼**：representation 放寬與 deprecation 的確切條件——Ch 16 前置。
  - **前提**：會讀 C++；對照本章 deprecation 段。

### 技術文章

- **[What's up with monomorphism?](https://mrale.ph/blog/2015/01/11/whats-up-with-monomorphism.html)** — Vyacheslav Egorov（mraleph）
  - **這篇說什麼**：從 IC 的 mono/poly/megamorphic 角度，解釋 Map 分裂為什麼讓程式變慢。
  - **讀哪裡**：hidden class 與 IC 狀態轉換那幾節。
  - **為什麼值得讀**：把「順序敏感造成多 Map」的效能後果講到見骨，V8 核心開發者第一手。
  - **前提**：本章 + Ch 4 的 IC 概念。

- **[A tour of V8: object representation](https://www.jayconrod.com/posts/52/a-tour-of-v8-object-representation)** — Jay Conrod
  - **這篇說什麼**：用圖解走一遍 hidden class 轉移與 property 查找。
  - **讀哪裡**：hidden class transition 那段。
  - **為什麼值得讀**：轉移樹最平易近人的圖解入門，補本章直覺。
  - **前提**：Ch 4。

形狀的世界講完了。下一章轉到**索引元素**的世界——`elements` 那一區自己有一套「型別晶格」，而且是**單向**的，這個單向性會直接變成 Ch 10 的 OOB 原語。

→ [Ch 6 elements kinds：陣列的型別晶格](./06-elements-kinds.md)

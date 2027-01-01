# Ch 34 — 對照 JavaScriptCore：另一種物件模型

> **目標**：用 Apple 的 **JavaScriptCore（JSC，WebKit/Safari 的 JS 引擎）**當對照鏡，看同一套「JS 引擎利用」的概念在不同實作下長什麼樣——Structure（對應 V8 的 Map）、butterfly（JSC 特有的 property/element 合併儲存）、NaN-boxing 的值表示（和 V8 的 pointer tagging/compression 完全不同）、以及 DFG/FTL JIT。懂得抽象概念與具體實作的分界，你在 V8 學到的東西才能遷移。

> **環境**：概念性對照章，不釘特定版本。JSC 內部細節演進快，本章講架構取向與和 V8 的**差異軸**，具體佈局以你研究的版本為準。

## 為什麼需要這個？

你前面所有東西都綁在 V8 上：Map、pointer compression、elements kind、TurboFan。但「JS 引擎利用」是一個**跨引擎的學問**——addrof/fakeobj、型別混淆、JIT typer bug、任意讀寫，這些是**概念**，V8 只是其中一種**實作**。如果你只認得 V8 的具體形狀，換到 Safari（JSC）或 Firefox（SpiderMonkey）就不會了；反過來，如果你能分清「哪些是通用概念、哪些是 V8 特有」，你的能力就能遷移。

JSC 是最好的第一面對照鏡，原因有三：它的利用文獻**最豐富**（saelo 的 Phrack 70:9 奠基文就是以 JSC 為例）、它的設計**和 V8 有幾個漂亮的對比點**（尤其值表示和 butterfly），而且 Pwn2Own 的 Safari 題目長年是 JSC。看懂 JSC 和 V8 的差異軸，你會對「什麼是本質、什麼是實作選擇」有質的理解。

## 先建立直覺

V8 和 JSC 解決的是同一個問題（快速執行動態型別的 JS），但在三個地方做了不同的工程選擇：

```
                  V8                          JSC
  值表示      pointer tagging +           NaN-boxing
              pointer compression          （把指標/int 藏進 double 的 NaN 空間）
  物件形狀    Map（hidden class）          Structure（本質相同的概念）
  property/   in-object / properties /     butterfly（一塊記憶體，
  element     elements（三區分離）          中間一點兩邊長：左 property、右 element）
  JIT 階層    Ignition→Sparkplug→          LLInt→Baseline→DFG→FTL
              Maglev→TurboFan
```

一句話直覺：**概念一一對應（都有形狀、都有 JIT 投機、都有型別混淆），但 V8 和 JSC 在「值怎麼編碼」和「property/element 怎麼擺」上做了相反的選擇——這兩點是對照的精華。**

## 差異軸一：NaN-boxing vs pointer tagging

V8 用最低位元 tag 區分 Smi/指標、再加 pointer compression（Ch 3）。JSC 走完全不同的路——**NaN-boxing**：

IEEE-754 的 double 有一大片「NaN」編碼空間（指數全 1、尾數非 0 的位元組合全都是 NaN）。JSC 利用這片空間：**真正的 double 就存成 double；而指標和 int32 藏進 NaN 的位元空間裡**，用特定的位元模式區分。

```
   JSValue（64-bit）
   - 是正常 double？            → 直接是它的 IEEE-754 值
   - 落在某個「指標」位元範圍？  → 是一個 JSCell 指標（物件）
   - 落在某個「int32」範圍？     → 是一個 int32（加了特定偏移）
```

對照的啟發：**V8 的 double array「裸 64-bit 容器」特性（Ch 3），在 JSC 裡是另一種樣子**——因為 JSC 的 JSValue 本身就是「double 和指標共用 64-bit」。addrof/fakeobj 在 JSC 的經典實作就是利用 NaN-boxing：把一個物件放進陣列，用「它被編碼成什麼 double」讀出指標（addrof），或把一個假 double 當成 JSValue 寫進去（fakeobj）。概念和 V8 一樣（double↔指標 的解讀落差），但機制是 NaN-boxing 而非 pointer compression。

## 差異軸二：butterfly

V8 把具名 property（in-object + backing store）和索引 element 放在分離的區域（Ch 4）。JSC 用一個更巧的結構——**butterfly（蝴蝶）**：一塊連續記憶體，物件存一個指標指向它的「中間」，**指標左邊存 out-of-line property、右邊存 array element**，像蝴蝶兩翼。

```
   out-of-line properties        array elements
   ◀──────────────┬──────────────▶
   [prop2][prop1] │ [len] [0][1][2]...
                  ▲
              butterfly 指標指這裡（身體），左右各長一邊（兩翼）
```

對照的啟發：butterfly 讓「OOB on array element」和「改 property」在記憶體上**相鄰**——越界讀寫 element 可能踩到 property 區，反之亦然。這和 V8「三區分離」的 OOB 相鄰關係不同。JSC 利用裡很多原語繞著「butterfly 指標」打轉（改 butterfly 指標 ≈ 控制 property+element 的位置），類似 V8 裡改 elements/backing store 指標。

## 差異軸三：JIT 階層 DFG / FTL

JSC 的 JIT 階層：**LLInt（直譯）→ Baseline → DFG（Data Flow Graph，中階優化）→ FTL（Faster Than Light，頂階，用 B3 後端）**。對應 V8 的 Ignition→Sparkplug→Maglev→TurboFan。

共同本質：都做投機最佳化、都靠 feedback（JSC 叫 profiling）、都有 OSR 與 deopt（JSC 叫 OSR exit）、都有型別/範圍相關的 bug 面。DFG/FTL 的 typer-類 bug、CheckStructure（≈ V8 的 CheckMaps）被不當消除的 bug，形狀和 Part 3 學的一模一樣。差異在實作與 IR（DFG 用自己的 SSA、FTL 用 B3）。

> 這印證了 Part 3 的價值：你學的「投機假設 → 保護 → deopt、保護被不當消除、typer 範圍算窄」是**跨引擎的 bug 語言**。JSC 只是換了名字（Structure/CheckStructure/OSR exit）。

## 對比與取捨

| 維度 | V8 | JSC | 本質還是實作 |
|---|---|---|---|
| 值表示 | pointer tagging + compression | NaN-boxing | **實作選擇**（概念都是「值的緊湊編碼」） |
| 形狀 | Map | Structure | **概念相同**，名字不同 |
| property/element | 三區分離 | butterfly（合併、中間指標） | 實作選擇，影響 OOB 相鄰關係 |
| GC | Orinoco（分代、搬移） | Riptide（分代、並發；細節不同） | 概念相近 |
| JIT 投機/deopt | TurboFan/Maglev | DFG/FTL | **概念相同**（投機+保護+deopt） |
| typer/結構混淆 bug | 有 | 有（CheckStructure 等） | **跨引擎通用** |

本質取捨的對照：V8 的 pointer compression 省記憶體但引入 4GB cage（Ch 3）；JSC 的 NaN-boxing 不壓縮但讓值表示和 double 深度耦合。兩種選擇各有利用上的後果，沒有絕對優劣——**理解「為什麼這樣選」比記住「選了什麼」重要**。

## 踩雷集錦

1. **把 V8 的具體佈局硬套到 JSC**：offset、tag 規則、elements kind 名稱全不一樣。遷移的是**概念**（形狀、投機、addrof/fakeobj 思路），不是數字。
2. **以為 NaN-boxing 和 pointer tagging 只是小差異**：它們導致 addrof/fakeobj 的**機制**不同（JSC 繞 NaN 編碼、V8 繞壓縮指標與 double array）。看 JSC writeup 時要用 NaN-boxing 的腦袋。
3. **忽略 butterfly 的相鄰性**：JSC 的 OOB 相鄰關係（element↔property 相鄰）和 V8 不同。把 V8 的「OOB 踩到隔壁物件」直覺照搬會誤判 JSC 越界踩到什麼。
4. **以為 JSC 沒有 V8 的 sandbox 對應**：JSC 也有自己的記憶體緩解（Gigacage、StructureID randomization 等）。別以為「只有 V8 有 sandbox」——各引擎都在加固，形式不同（Ch 38）。
5. **把 saelo 的 JSC Phrack 文當 V8 教材直接抄**：它是**概念**奠基文（addrof/fakeobj 的語言來源），但具體 code 是 JSC 的。學概念、別抄 offset。

## 進階：再往深一層

- **StructureID 與 Gigacage**：JSC 的結構 ID、以及把 typed array backing store 等放進 Gigacage 的緩解，是 JSC 版的「限制越界後果」思路，和 V8 heap sandbox（Ch 28）異曲同工。對照兩者的緩解哲學很有啟發。
- **B3 與 Air（FTL 後端）**：FTL 的低階 IR（B3→Air），對應 TurboFan 的 lowering/instruction selection。想深入 JSC JIT bug 要讀這層。
- **WebKit 的公開 source 與 bug tracker**：WebKit 完全開源、bug 公開後可讀。對照 V8 的 Chromium issue，是練 patch 分析（Ch 37）的好素材。
- **differential 視角**：同一個 JS 語意，V8 和 JSC 的實作差異有時本身就是 bug 來源（規範邊界各自詮釋）。differential fuzzing（Ch 36）正利用這點。

## 本章重點整理

- JS 引擎利用是**跨引擎概念**；V8 只是一種實作。JSC 是最佳第一對照鏡（文獻豐富、對比鮮明）。
- 三個差異軸：值表示（JSC **NaN-boxing** vs V8 pointer tagging+compression）、property/element 擺放（JSC **butterfly** 合併 vs V8 三區分離）、JIT（DFG/FTL vs Maglev/TurboFan）。
- 概念一一對應：Structure≈Map、CheckStructure≈CheckMaps、OSR exit≈deopt、typer/結構混淆 bug 跨引擎通用。
- 遷移的是**概念與思路**，不是 offset 與 tag 規則；看 JSC writeup 要用 JSC 的腦袋（NaN-boxing、butterfly）。

## 自我檢核

- [ ] 能說出 V8 和 JSC 在「值表示」與「property/element 擺放」上的具體差異，以及各自的利用後果。
- [ ] 不看筆記，能把 V8 的 Map/CheckMaps/deopt 對應到 JSC 的術語。
- [ ] 能解釋為什麼 addrof/fakeobj 在 JSC 是繞 NaN-boxing、在 V8 是繞 double array/壓縮指標——同概念不同機制。
- [ ] 能說出一個「V8 學到但能直接遷移到 JSC」的概念，和一個「不能直接照搬」的具體細節。

## 延伸閱讀

### 技術文章 / 論文

- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **這篇說什麼**：以 JSC 為例奠定 addrof/fakeobj/型別混淆的通用語言；本課很多詞彙的源頭。
  - **讀哪裡**：JSValue/NaN-boxing、butterfly、addrof/fakeobj 那幾節。
  - **為什麼值得讀**：理解「概念 vs 實作」分界的最佳一手，讀完你會重新看懂 V8。
  - **前提**：Ch 3、Ch 9；本章提供對照框架。

- **[Exploiting JSC 相關 Pwn2Own writeup（各家）](https://github.blog/security/)**
  - **這篇說什麼**：真實 Safari/JSC 利用，展示 Structure/butterfly 在實戰裡怎麼被玩。
  - **讀哪裡**：原語構造與 butterfly 操控那段。
  - **為什麼值得讀**：把本章對照落到實戰，看 JSC 特有結構的利用。
  - **前提**：本章 + Part 4 概念。

### 官方 / 原始碼

- **[WebKit source: `Source/JavaScriptCore/`](https://github.com/WebKit/WebKit/tree/main/Source/JavaScriptCore)**
  - **讀哪裡**：`runtime/JSObject.h`（butterfly）、`runtime/Structure.h`、`runtime/JSCJSValue.h`（NaN-boxing）、`dfg/`、`ftl/`。
  - **學到什麼**：本章所有差異軸的第一手；對照 V8 source 看兩種實作。
  - **前提**：會讀 C++；本章 + 對應 V8 章。

對照過 JSC 的物件模型，下一章換另一面鏡子——Firefox 的 **SpiderMonkey**，它又有自己一套 Shape、GC 與 Warp/Ion JIT，補齊你的跨引擎視野。

→ [Ch 35 對照 SpiderMonkey：第三種取法](./35-compare-spidermonkey.md)

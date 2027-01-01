# Ch 35 — 對照 SpiderMonkey：第三種取法

> **目標**：用 Mozilla Firefox 的 **SpiderMonkey** 當第三面對照鏡，補齊跨引擎視野——Shape（對應 Map/Structure）、值表示（NaN-boxing / 32-bit 的 nunboxing）、分代 GC、以及 **Warp（取代舊 IonMonkey 前端）/ Ion** JIT 與它特有的投機面。看完 V8、JSC、SpiderMonkey 三家，你會對「哪些是 JS 引擎的共同骨架、哪些是各家工程選擇」有完整的立體認識。

> **環境**：概念性對照章。SpiderMonkey 內部演進快（IonMonkey→WarpMonkey 的轉換、CacheIR 等），本章講架構與差異軸，具體以你研究的 Firefox 版本為準。

## 為什麼需要這個？

兩面鏡子（V8、JSC）已經讓你看到「同概念、不同實作」。第三面鏡子的價值在**三角定位**：當三家在某件事上**都一樣**，那幾乎肯定是 JS 引擎的本質（例如「都有 hidden class」「都有投機 JIT + deopt」「都有型別混淆 bug」）；當三家**各不相同**，那就是純工程選擇（值的編碼細節、property 擺放）。有了三角，你判斷「這是本質還是實作」就不再靠猜。

SpiderMonkey 還有獨特的研究價值：它是 **Fuzzilli（Ch 36）的重點目標之一**、有完整開源與公開 bug、而且它的 **CacheIR**（統一的 inline cache IR）是個別家沒有的漂亮設計，值得單獨認識。Pwn2Own 的 Firefox 題目、以及大量 CTF browser pwn 用的也常是 SpiderMonkey。

## 先建立直覺

把三家並排，SpiderMonkey 補上第三欄：

```
                V8                 JSC               SpiderMonkey
  形狀        Map                Structure         Shape (+ BaseShape)
  值表示      tagging+compress   NaN-boxing        NaN-boxing(64)/nunboxing(32)
  property    三區分離            butterfly          slots + elements（概念近 V8）
  JIT         Maglev/TurboFan    DFG/FTL           Baseline→Ion（前端 Warp）
  IC          feedback vector    inline cache       CacheIR（統一 IC IR）
  GC          Orinoco            Riptide           分代、增量、並發
```

一句話直覺：**SpiderMonkey 的 Shape 像 V8 的 Map，值表示像 JSC 的 NaN-boxing，property 擺放概念上近 V8。它像是「V8 和 JSC 的混搭」，再加上自己獨有的 CacheIR 與 Warp。**

## 差異軸一：Shape（與 BaseShape）

SpiderMonkey 的物件形狀叫 **Shape**。概念和 Map/Structure 一樣（描述物件有哪些 property、各在哪），也用類似轉移鏈的機制共享。它額外有 **BaseShape**（存 class、prototype 等多個 Shape 共用的資訊）的分層。

對照啟發：Shape 混淆 ≈ V8 的 Map 混淆 ≈ JSC 的 Structure 混淆——「讓引擎用錯誤形狀解讀物件」是三家共通的型別混淆核心（Ch 9）。歷史上 SpiderMonkey 也有 Shape/group 相關的型別混淆 CVE，形狀和你學的一致。

## 差異軸二：值表示（NaN-boxing / nunboxing）

64-bit 的 SpiderMonkey 用 **NaN-boxing**（和 JSC 同家族，細節不同）；32-bit 歷史上用 **nunboxing**（一個 tag word + 一個 payload word，兩個 32-bit 併成一個值）。

對照啟發：又一次驗證「值的緊湊編碼」是本質、具體編碼是選擇。addrof/fakeobj 在 SpiderMonkey 同樣繞著「值怎麼編碼成 double/指標」做文章，思路同 JSC，位元細節不同。

## 差異軸三：Ion / Warp 與 CacheIR

SpiderMonkey 的優化 JIT 是 **Ion**（Baseline 之上）。較新的 **Warp**（WarpMonkey）取代了舊的 IonBuilder 前端——不再靠 TI（Type Inference）那套較重的型別推斷，改以 **CacheIR** 收集的 inline cache 資訊來餵 Ion 做投機。

**CacheIR** 是 SpiderMonkey 的招牌：把各種 inline cache（property 存取、算術……）統一成一種小型 IR 來描述「這個站點該怎麼快速處理」，Baseline 和 Ion 共用。這是別家沒有的統一設計。

對照啟發：Warp/Ion 一樣做投機最佳化、一樣有 guard（≈ CheckMaps/CheckStructure）與 **bailout**（≈ deopt/OSR exit）。Part 3 的「投機假設 → guard → 賭錯回退、guard 被不當消除、範圍推斷錯」在 SpiderMonkey 完全成立——只是 bug 可能出在 CacheIR 的生成/最佳化、或 Warp 把 CacheIR 轉成 MIR 的過程。歷史上 SpiderMonkey 的 JIT bug 不少和 Ion 的範圍分析（Range Analysis）或 guard 消除有關，與 V8 的 typer bug 同類。

> 三角定位的結論：**「投機 JIT + guard + 賭錯回退 + 範圍/型別推斷可能出錯」三家完全一致** → 這是 JS 引擎 JIT 的本質，不是 V8 特有。你在 Part 3 學的是通用的，不是 V8 方言。

## 底層機制：differential 的價值

三家實作同一份 ECMAScript 規範，但規範有大量**實作自由**與**邊界模糊**處。三家在這些地方的選擇不同，於是：

```
  同一段 JS，V8 回 A、SpiderMonkey 回 B、JSC 回 C
  → 其中至少兩家在某個邊界上「詮釋不同」
  → 不同常常意味著某家在該邊界有 bug（或規範本身有歧義）
```

這是 **differential testing**（Ch 36 的 Fuzzilli 等會用）的理論基礎：拿同一語料餵三家，比對輸出，不一致處是 bug 的高機率區。SpiderMonkey 因為開源 + 活躍 + 被 Fuzzilli 重點打，是 differential 研究的常客。

## 對比與取捨

| 維度 | V8 | JSC | SpiderMonkey | 三角結論 |
|---|---|---|---|---|
| hidden class | Map | Structure | Shape | **本質**（都有） |
| 值編碼 | tag+compress | NaN-box | NaN-box/nunbox | 實作選擇 |
| property/element | 三區 | butterfly | slots+elements | 實作選擇 |
| 投機 JIT+回退 | TurboFan/Maglev + deopt | DFG/FTL + OSR exit | Ion/Warp + bailout | **本質**（都有） |
| IC 設計 | feedback vector | inline cache | **CacheIR（統一）** | SpiderMonkey 特有 |
| 型別混淆 bug | 有 | 有 | 有 | **本質** |

本質取捨對照：三家都在「動態型別的速度」與「投機帶來的不安全面」間取捨，都選了「激進投機 + 保護兜底」。沒有一家靠「不投機」來換安全——因為那樣就慢到不能用。**JS 引擎利用之所以是一門持久的學問，正因為這個取捨是結構性的、消不掉的。**

## 踩雷集錦

1. **以為三家差很多所以不能互通**：相反——三角定位告訴你**大部分是共通的**（形狀、投機、型別混淆）。差的是編碼與擺放的實作細節。先抓共通骨架。
2. **把 V8 的 TI 知識套到 Warp**：SpiderMonkey 已從舊的 Type Inference 轉向 CacheIR 驅動的 Warp。讀舊 SpiderMonkey 資料（提 TI/TypeObject 的）要注意它可能過時。
3. **忽略 CacheIR 是獨特攻擊面**：CacheIR 的生成與最佳化是 SpiderMonkey 特有的一層，bug 可能出在這裡——別用 V8 的 feedback vector 心智硬套。
4. **把 nunboxing 當成 64-bit 的事**：nunboxing 是 32-bit 的歷史表示；64-bit 用 NaN-boxing。研究前先確認目標位元數與版本。
5. **以為開源就容易**：SpiderMonkey 開源讓你能讀 source、對 patch（好事），但它程式碼量與演進速度一樣大；別以為開源 = 簡單。

## 進階：再往深一層

- **CacheIR 深潛**：讀 `js/src/jit/CacheIR.*`，理解一個 property 存取怎麼被描述成 CacheIR、Baseline/Ion 怎麼共用它。這是 SpiderMonkey 利用與 fuzzing 的獨特入口。
- **Range Analysis in Ion**：Ion 的範圍分析（`js/src/jit/RangeAnalysis.cpp`）對應 V8 的 typer range。對照兩者怎麼推範圍、各自哪種邊界易錯，是跨引擎 typer bug 的好練習。
- **Fuzzilli 的 SpiderMonkey profile**：Fuzzilli（Ch 36）為各引擎寫 profile。看它給 SpiderMonkey 的 profile，能反推哪些操作是高產 bug 區。
- **GC 細節**：SpiderMonkey 的分代 + 增量 + 並發 GC，與 V8 Orinoco 的對照，能加深你對「物件搬移 / UAF / write barrier」（Ch 8）的跨引擎理解。

## 本章重點整理

- SpiderMonkey 補上第三面鏡：Shape（≈Map/Structure）、NaN-boxing/nunboxing 值表示、slots+elements、Ion/Warp JIT、獨特的 **CacheIR**。
- **三角定位**：三家都一致的（hidden class、投機 JIT+回退、型別混淆 bug）是**本質**；各不同的（值編碼、property 擺放）是**實作選擇**。
- Part 3 的投機/guard/回退/範圍推斷知識三家通用（只是叫 bailout、CacheIR、Range Analysis）——你學的是通用語言。
- differential（三家對同語料輸出不一致）是找 bug 的高機率區，也是 Fuzzilli 的理論基礎。

## 自我檢核

- [ ] 能把 V8/JSC/SpiderMonkey 的 hidden class、值表示、JIT 回退機制三家並排對應。
- [ ] 不看筆記，能說出「哪些是三家本質、哪些是實作選擇」各至少兩項，並說明三角定位怎麼幫你判斷。
- [ ] 能解釋 CacheIR 是什麼、為什麼它是 SpiderMonkey 特有的攻擊面。
- [ ] 能說出 differential testing 為什麼能找 bug，以及它和三家實作差異的關係。

## 延伸閱讀

### 官方 / 技術文章

- **[SpiderMonkey Newsletter / Warp 介紹（Mozilla Hacks）](https://hacks.mozilla.org/2020/11/warp-improved-js-performance-in-firefox-83/)**
  - **這篇說什麼**：Warp 如何取代 IonBuilder 前端、改用 CacheIR 驅動投機。
  - **讀哪裡**：Warp 與 CacheIR 動機那段。
  - **為什麼值得讀**：本章 JIT 差異軸的官方第一手，理解 SpiderMonkey 現代管線。
  - **前提**：Ch 15（投機 JIT 概念）。

- **[CacheIR: 設計文件與 source 註解](https://searchfox.org/mozilla-central/source/js/src/jit/CacheIR.h)**
  - **讀哪裡**：CacheIR.h 的頭部設計說明。
  - **學到什麼**：統一 IC IR 的設計——SpiderMonkey 獨特攻擊面的第一手。
  - **前提**：本章 + Ch 5（IC/形狀）。

### 技術文章 / writeup

- **[SpiderMonkey 相關 CTF / Pwn2Own writeup（搜 "SpiderMonkey exploit" / "Firefox IonMonkey"）](https://saelo.github.io/)**
  - **這篇說什麼**：真實 SpiderMonkey 利用，展示 Shape/CacheIR/Ion 在實戰的角色。
  - **讀哪裡**：bug 成因與原語構造對照 V8/JSC 看差異。
  - **為什麼值得讀**：把三角對照落到實戰。
  - **前提**：本章 + Part 4 概念。

看過三家引擎，你已經有了跨引擎的立體視野。接下來不談「打」而談「找」——下一章進 **Fuzzilli**，看現代 JS 引擎 bug 怎麼被自動化地大量挖出來。

→ [Ch 36 Fuzzilli 與引擎 fuzzing](./36-fuzzing-fuzzilli.md)

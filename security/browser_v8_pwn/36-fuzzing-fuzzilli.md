# Ch 36 — Fuzzilli 與引擎 fuzzing

> **目標**：搞懂現代 JS 引擎 bug 怎麼被**自動化地大量挖出來**——以 Samuel Groß（saelo）的 **Fuzzilli** 為核心，理解它為什麼不是「亂丟字串」而是用一個中介語言 **FuzzIL** 生成**語意上有效**的 JS、用 coverage 回饋導引、並能撞出深層的 JIT 與型別混淆 bug。這章從「打一個 bug」升級到「系統性地找 bug」的研究者視角。

> **環境**：概念與方法論章。Fuzzilli 開源且活躍，本章講設計原理與使用取向，具體以其 repo 現況為準。

## 為什麼需要這個？

前面你學的是「拿到一個 bug，怎麼理解它、它能走多遠」。但職業研究者與廠商 security team 的日常，上游還有一個更關鍵的問題：**bug 從哪來？** 靠人工讀 source 找 typer 規則漏洞（Ch 19 方法）產量有限；真正的規模化靠 **fuzzing**——讓機器自動生成海量測試、自動偵測崩潰。

但 JS 引擎的 fuzzing 有個特殊難題：**隨機位元組幾乎都不是合法 JS**，連 parse 都過不了，根本碰不到深層的 JIT/GC/型別系統。傳統 coverage fuzzer（AFL 那套對檔案格式有效的）在這裡效率極低。Fuzzilli 的突破是解決「怎麼生成大量**語意有效、又夠多樣**的 JS」——這讓 fuzzer 能真正壓力測試到 TurboFan、型別轉移、elements kind 這些深處。理解 Fuzzilli，你就理解了現代 JS 引擎 bug 的主要來源，也理解了為什麼「防禦方跑 fuzzer」和「攻擊方跑 fuzzer」是同一套工具、不同目的。

## 先建立直覺

把一般 fuzzer 想成「對著鍵盤亂打，看程式會不會當」。對 JS 引擎，99.99% 的亂打連語法都不對，白費。Fuzzilli 的想法是：**不要生成文字，生成「保證結構正確的程式」**——它在一個中介語言 FuzzIL 上操作，每個生成/變異步驟都維持「這是一段有效程式」的不變式，最後才翻譯成真正的 JS 餵給引擎。

```
   一般 fuzzer：  隨機 bytes → 餵 JS 引擎 → 幾乎都 parse error（碰不到深處）

   Fuzzilli：     在 FuzzIL 上生成/變異（永遠保持有效）
                      │ lift（翻譯）
                      ▼
                  有效的 JS → 餵引擎 → coverage 回饋 → 導引下一輪變異
                      │
                      ▼
                  深層 JIT / 型別 / GC 路徑被真正觸及 → 撞出 bug
```

一句話直覺：**Fuzzilli 的核心創新是「在一個保證有效的中介語言上做 fuzzing」，於是生成的 JS 既合法又多樣，能壓到引擎深處——這是它能挖出 JIT/型別混淆 bug 的關鍵。**

## 底層機制一：FuzzIL

**FuzzIL** 是 Fuzzilli 自己的中介語言，程式是一串操作（instruction），每個操作產生/消費「變數」。它的設計讓**變異天然保持有效**：

```
  FuzzIL 程式（概念示意）：
    v0 <- LoadInt 42
    v1 <- CreateArray [v0, v0]
    v2 <- LoadProperty v1, "length"
    v3 <- CallMethod v1, "fill", [v0]
    ...
  每個 vN 都是已定義的變數，操作只引用已存在的變數
  → 變異（插入/刪除/替換操作）後仍是結構有效的程式
```

為什麼用中介語言而非直接改 JS 文字？因為**直接改文字極易破壞語法/語意**（刪個括號就廢了）；在 FuzzIL 上，「插入一個 CallMethod」「把某變數換成另一個同型變數」這類變異**本質上就維持有效**。生成有效程式的成本從「事後驗證」變成「設計上保證」。

FuzzIL 再透過 **lifting** 翻譯成真正的 JS 餵給引擎；崩潰的樣本也能 lift 回可讀 JS 供人分析。

## 底層機制二：coverage 導引 + 變異

Fuzzilli 是 **coverage-guided**：它讓引擎回報「這次執行覆蓋了哪些新的程式碼路徑」，把**觸及新路徑**的樣本留進語料庫、繼續變異。這形成演化壓力——程式逐漸學會碰到更深、更少見的引擎路徑（正是 JIT 深處、型別轉移邊界這些 bug 多的地方）。

```
  語料庫 ──選一個樣本──▶ 變異（FuzzIL 上的插入/替換/拼接/生成）
     ▲                        │ lift → JS → 餵引擎（帶 coverage 儀器）
     │                        ▼
     └──觸及新 coverage 就留──  執行結果 + coverage + 是否崩潰
```

變異手法包括：隨機插入操作、替換變數、拼接兩個樣本、依型別資訊生成合理的新操作等。關鍵是每種變異都在 FuzzIL 層維持有效性，所以**產量高、有效率高、又能深入**。

## 底層機制三：為什麼能撞到 JIT / 型別混淆

Fuzzilli 特別擅長 JIT bug，因為它能生成「**先 warm-up 讓某函式被優化、再用邊界輸入呼叫它**」這種結構（Ch 15 的三拍）——這正是 typer/guard bug 的觸發形狀。它也能生成大量「操作中途穿插 side-effect（valueOf、Proxy、改 length）」的程式（Ch 13 的 TOCTOU 形狀）。因為 FuzzIL 能表達這些結構、coverage 又會獎勵「進了 TurboFan」的樣本，fuzzer 自然演化出撞 JIT/型別混淆的語料。

> 對照 Ch 19 的「人工找 typer bug」方法：人工是逐條讀 typer 規則（精確但慢）；Fuzzilli 是海量生成「邊界輸入 × 投機路徑」自動撞（廣但需人工分診崩潰）。兩者互補——實務上 fuzzer 先撈出候選崩潰，人再用 Ch 19/練習 B 的分診判斷哪個可利用。

## 具體使用取向（方法論）

跑 Fuzzilli 打一個引擎的大致流程（概念，不是逐步指令）：

```
  1. 給目標引擎打上 coverage 儀器並編譯（V8/JSC/SpiderMonkey 各有 profile）
  2. 設定 Fuzzilli 的 profile（該引擎的環境、內建、觸發優化的方式）
  3. 跑（通常長時間、多核），Fuzzilli 維護語料庫、持續變異
  4. 收集崩潰樣本，lift 回 JS，去重、minimize（縮到最小可觸發）
  5. 對每個崩潰做分診（練習 B）：是不是記憶體安全問題、可利用性天花板
```

防禦方（引擎廠商）跑它來**在發布前找出並修掉 bug**；研究者跑它來找可報告的漏洞。工具同一個，差別在你拿崩潰去修還是去研究——這呼應本課「理解與防禦」的定位。

## 對比與取捨

| fuzzing 取向 | 生成什麼 | 能到多深 | 代價 |
|---|---|---|---|
| 隨機位元組（AFL 式直餵） | 多為非法 JS | 幾乎到不了引擎深處 | 浪費在 parse error |
| 語法模板生成 | 合法語法 | 中（受模板限制） | 多樣性受模板綁 |
| **Fuzzilli（FuzzIL + coverage）** | 語意有效且多樣 | **深（JIT/型別/GC）** | 需儀器化、算力、分診人力 |
| 人工讀 source | 針對性 | 很深但窄 | 慢、產量低 |

本質取捨：Fuzzilli 用「中介語言保證有效性 + coverage 導引」換到了「大量有效又多樣的 JS」，代價是基礎建設（儀器化編譯、profile）、算力、以及**大量崩潰需要人工分診**。它產 bug，不產 exploit——後者仍要人（Part 2–4 的能力）。

## 踩雷集錦

1. **以為 fuzzing = 亂丟輸入**：對 JS 引擎正相反——關鍵是**生成有效程式**。Fuzzilli 的全部巧思在「怎麼在保證有效的前提下大量多樣地生成」。
2. **以為崩潰就是漏洞**：多數崩潰是良性（OOM、斷言、無害 crash）。要靠分診（練習 B）判斷哪些是記憶體安全、可利用。fuzzer 產**候選**，不產結論。
3. **忽略 coverage 的作用**：沒有 coverage 導引，就退回盲目生成，碰不到深處。coverage 回饋是「演化出深層語料」的引擎。
4. **把 FuzzIL 當成只是實作細節**：它是 Fuzzilli 能成立的**核心**——沒有一個「變異天然有效」的中介層，生成有效 JS 的成本會壓垮一切。
5. **以為對一個引擎調好就能通打三家**：各引擎要各自的 profile（環境、內建、觸發優化方式不同，Ch 34/35）。differential fuzzing 更要同時餵三家比對。

## 進階：再往深一層

- **differential fuzzing**：拿同語料餵 V8/JSC/SpiderMonkey 比對輸出（Ch 35 的三角），不一致處是規範詮釋 bug 的高機率區。Fuzzilli 及其衍生可做這件事。
- **語料 minimization 與去重**：崩潰樣本常很大、重複。minimize（縮到最小可觸發）與 crash dedup 是讓分診可行的關鍵工程，值得單獨鑽研。
- **針對性 fuzzing**：把 Fuzzilli 的生成偏向某個剛改動的區域（例如新上的 Maglev，Ch 21），或某類操作（TypedArray + callback，Ch 13），能提高撞到特定面的機率。
- **Fuzzilli 的論文與設計**：saelo 的論文詳述 FuzzIL 設計、變異器、與 coverage 整合。讀它能理解「為什麼這樣設計」而非只會用。

## 本章重點整理

- JS 引擎 fuzzing 的難點是「隨機輸入幾乎都非法」；Fuzzilli 的突破是在中介語言 **FuzzIL** 上操作，讓生成/變異**天然維持有效**，再 lift 成 JS。
- 它是 **coverage-guided**：獎勵觸及新路徑的樣本，演化出能壓到 JIT/型別/GC 深處的語料——這是它能挖 typer/型別混淆 bug 的關鍵。
- 它能生成「warm-up→優化→邊界輸入」（Ch 15 三拍）和「中途 side-effect」（Ch 13 TOCTOU）這類結構，正中 JIT bug 的觸發形狀。
- fuzzer 產**崩潰候選**，不產 exploit；要靠人工分診（練習 B）判斷可利用性。防禦方與研究者用同一工具、不同目的。

## 自我檢核

- [ ] 能解釋「為什麼對 JS 引擎，隨機位元組 fuzzing 幾乎無效」，以及 Fuzzilli 怎麼解決。
- [ ] 不看筆記，能說出 FuzzIL 是什麼、為什麼「在中介語言上變異」是核心創新。
- [ ] 能解釋 coverage 導引怎麼讓語料演化到引擎深處。
- [ ] 能說出 Fuzzilli 怎麼生成出撞 JIT bug 的結構（連到 Ch 13、Ch 15）。
- [ ] 能說清楚「崩潰 ≠ 漏洞」，以及 fuzzer 和人工分診的分工。

## 延伸閱讀

### 論文 / 原始碼

- **[FuzzIL: Coverage Guided Fuzzing for JavaScript Engines](https://saelo.github.io/papers/thesis.pdf)** — Samuel Groß（saelo）
  - **核心貢獻**：提出 FuzzIL 中介語言與其變異器，系統化地做 JS 引擎 coverage fuzzing。
  - **讀哪裡**：FuzzIL 設計與變異那幾章；評估章看它實際挖到什麼 bug。
  - **和本章關聯**：本章所有機制的第一手來源。
  - **前提**：本章 + Ch 13、Ch 15。

- **[Fuzzilli（GitHub repo）](https://github.com/googleprojectzero/fuzzilli)**
  - **讀哪裡**：README 與 Docs；各引擎 profile（`Sources/FuzzilliCli/Profiles/`）。
  - **學到什麼**：怎麼實際跑、怎麼為引擎寫 profile——從讀到做。
  - **前提**：本章；要實跑需 build 目標引擎的 coverage 版。

### 技術文章

- **[Project Zero: 用 Fuzzilli 找 JS 引擎 bug 的相關文章](https://googleprojectzero.blogspot.com/)**
  - **這篇說什麼**：Fuzzilli 實戰挖出的 bug 與分診過程。
  - **讀哪裡**：涉及 fuzzing 設定與崩潰分診的段落。
  - **為什麼值得讀**：把本章方法論落到真實成果，看「fuzzer 撈 + 人分診」的完整循環。
  - **前提**：本章 + 練習 B。

知道 bug 怎麼被大量挖出，下一個現實問題是：引擎廠商修了 bug、發了 patch，但使用者還沒更新——這段**時間差**本身就是攻擊面。下一章談 **patch-gapping 與 n-day**。

→ [Ch 37 patch-gapping 與 n-day](./37-patch-gapping-nday.md)

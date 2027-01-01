# Ch 40 — 研究流程與資源地圖

> **目標**：把這門課結束後「怎麼自己走下去」制度化——一套可重複的 V8 研究流程（追上游、讀 patch、build 對應版本、判讀 bug、分診），以及一張長期資源地圖（該追哪些人、哪些 blog、哪些 source、哪些比賽）。這章不教新機制，教**如何持續學**，讓這本厚書成為起點而非終點。

> **環境**：方法論與資源章。資源連結會隨時間變動，重點是「追什麼類型的來源」而非死記某個 URL。

## 為什麼需要這個？

V8 是一個**移動的目標**：pointer compression、Maglev、sea-of-nodes→Turboshaft、CheckBounds hardening、heap sandbox——這門課寫下的每個「現況」，都在你讀它的此刻繼續演進。如果你把這本書當成「背完就會」的靜態知識，半年後它就過時了。真正的能力是**一套能跟上移動目標的流程**：知道去哪追最新變化、怎麼把一個新 commit 判讀成「這改了什麼安全相關的東西」、怎麼在自己的環境驗證。

這章給你這套流程和地圖。它的價值不在內容新，在於**讓你離開這本書之後還能自己長**。職業研究者和業餘愛好者的差距，很大一部分就是「有沒有一套持續輸入 + 動手驗證的循環」。

## 先建立直覺

把持續研究想成一個**循環**，不是一次性的學習：

```
   追上游（commit / blog / writeup）
        │
   判讀（這是什麼 bug class？影響哪個機制？）── 用 Part 2/3 的分診
        │
   build 對應版本的 d8（Ch 0）
        │
   動手驗證（重現 / Turbolizer 看 IR / gdb 對記憶體）── 用 Ch 0 + 練習 A/C
        │
   記錄 + 歸檔（我的 LAYOUT/TRIAGE 筆記）
        └──────── 回到追上游，下一個 ────────
```

一句話直覺：**能力來自「輸入（追）→ 判讀 → 動手驗證 → 歸檔」的循環，而不是讀完一本書。這門課給了你判讀和動手的底子；這章給你輸入來源和循環節奏。**

## 研究流程：五個環節

**(1) 追上游**：定期看 V8 的 commit log（尤其標 security 的）、v8.dev 部落格（新機制：Maglev、Turboshaft、sandbox 進展）、以及主要研究者的新文。目標是**知道 V8 現在長什麼樣、最近改了什麼**——因為你學的「現況」會過期。

**(2) 判讀 patch / writeup**：拿到一個 commit 或 writeup，用 Part 2/3 的 bug class 框架判讀（Ch 37 的方法）：改了哪個檔、什麼性質、對應哪類 bug、天花板受哪個緩解影響。這是分診（練習 B）的日常化。

**(3) build 對應版本**：要真懂一個 bug，得在**它存在的那個版本**的 d8 上看（Ch 0 的版本釘定）。學習舊 bug 就 checkout 舊版、關 sandbox 看清楚；研究新面就追最新。

**(4) 動手驗證**：重現觸發、用 `--trace-turbo`+Turbolizer 看 IR 怎麼變（Ch 15–19）、用 `%DebugPrint`+gdb 對記憶體（Ch 0、練習 A）。**動手是把「讀懂」變成「真懂」的唯一途徑**——沒跑過的理解是脆的。

**(5) 歸檔**：把你的 `LAYOUT.md`（練習 A）、`TRIAGE.md`（練習 B）、patch 判讀筆記累積成自己的知識庫。版本、佈局、bug 模式都在變，你的筆記是對抗遺忘和過時的個人資產。

## 資源地圖：追什麼

**官方第一手（最該追）**：

```
  v8.dev/blog           新機制的官方說明（Maglev、Turboshaft、sandbox、GC）
  V8 commit log         security-relevant commit；練習 F 的素材
  docs/sandbox.md 等     設計文件，威脅模型第一手
  src/compiler/、
  src/maglev/、
  src/objects/          找 bug 的最終仲裁——規則/佈局/保護都在這
```

**頂級研究者與團隊（追人勝過追站）**：

```
  Google Project Zero   0days-in-the-wild RCA、深度 V8 分析（最高品質）
  saelo (Samuel Groß)   addrof/fakeobj 奠基、Fuzzilli、Phrack 70:9
  doar-e (Fetiveau)     TurboFan 入門、typer hardening 繞過
  Andrea Biondo         Math.expm1 typer bug 教科書 writeup
  STAR Labs / Theori /
  Exodus / 各 Pwn2Own
  參賽隊                 真實全鏈 writeup
```

**比賽與語料（練手）**：

```
  CTF browser pwn       *CTF/0CTF/corCTF 等常有 V8 題（簡化靶，最適合入門動手）
  Fuzzilli              自己跑，看能撞出什麼（Ch 36）
  v8CTF                 Google 官方的 V8 利用挑戰
  公開 n-day            從 patch 重現已修 bug（練習 F）
```

> **追人 > 追站**的理由：這領域的高密度知識集中在少數幾個研究者手上，他們寫得少但每篇都值得逐字讀。訂閱他們的新文，比漫無目的地搜「V8 exploit tutorial」（多半是過時或淺的 SEO 內容）有效得多。

## 底層機制：怎麼不被「移動的目標」甩掉

V8 變化快，但**變化有結構**。抓住不變的骨架，就不會被表面變化甩掉：

```
  變的（表面）：IR（sea-of-nodes→Turboshaft）、tier（加了 Maglev）、
               具體 offset、某條 typer 規則、緩解的細節
  不變的（骨架）：物件要有形狀（Map/Structure/Shape）、JIT 要投機+deopt、
               型別混淆/OOB/UAF 三大 bug class、cage/sandbox 的圍堵哲學
```

策略：**先用不變的骨架定位一個新東西（「這是新的 typer？新的 tier？新的緩解？」），再學它變了的細節**。本課 Part 1–3 教的就是骨架，Part 6 的三引擎對照（Ch 34/35）更是把骨架和實作分離的訓練。帶著骨架去讀任何新 V8 變化，你都能快速定位。

## 對比與取捨

| 學習方式 | 跟得上移動目標？ | 說明 |
|---|---|---|
| 背這本書的現況 | 否 | 半年就過時 |
| 只讀 writeup 不動手 | 勉強 | 理解脆、無法驗證 |
| **追上游 + 判讀 + 動手 + 歸檔循環** | **是** | 本章主張的流程 |
| 只跑 fuzzer 不判讀 | 否 | 撈到崩潰不會分診 |

本質取捨：持續研究要投入「定期追 + 動手 build/驗證」的固定成本，換「不被過時甩掉」的能力。省掉動手（只讀）短期快、長期脆；省掉追上游（只讀舊書）會逐漸和真實 V8 脫節。這門課幫你把前期陡坡爬完了，循環的維持成本其實不高。

## 踩雷集錦

1. **把這本書當靜態終點**：V8 一直變，書裡每個「現況」都會過期。它是**骨架 + 起點**，不是最終答案。靠循環維持更新。
2. **只讀不動手**：沒在 d8 上跑過、沒用 Turbolizer/gdb 看過的理解是脆的。動手驗證是把讀懂變真懂的唯一途徑（整門課反覆強調）。
3. **追 SEO 教程而非一手**：「V8 exploit tutorial」搜到的多半過時或淺。追**人**（PZ、saelo、doar-e…）和**官方**，品質差一個數量級。
4. **不釘版本就重現**：V8 行為版本敏感，不 checkout 對應版本、不確認緩解狀態，重現會莫名其妙失敗（Ch 0、Ch 18、Ch 37 反覆提）。
5. **撈到崩潰不會判**：fuzzer 產崩潰候選，不產結論。沒有分診能力（練習 B），一堆崩潰等於沒有。輸入要配判讀。

## 進階：把循環制度化

- **訂閱與自動化**：訂 PZ/研究者的 feed、監看 V8 security commit（Ch 37 的自動化監控），讓「追上游」變被動接收而非主動搜尋。
- **維護個人 V8 筆記庫**：延續練習 A 的 `LAYOUT.md`、練習 B 的 `TRIAGE.md`，按版本記錄佈局變化、bug 模式、你驗證過的事實。這是對抗過時的個人資產。
- **固定動手節奏**：每個新 writeup 都在自己 d8 上重現關鍵一步（哪怕只是看 IR 或對記憶體），別讓「讀過」取代「做過」。
- **參賽練手**：定期做 CTF 的 V8 題或 v8CTF，在簡化靶上把全流程走一遍，比純讀有效得多。

## 本章重點整理

- V8 是移動目標；能力來自**「追上游 → 判讀 → build 對應版本 → 動手驗證 → 歸檔」的循環**，不是背完一本書。
- 資源地圖：官方一手（v8.dev、commit log、docs、source）+ 追頂級研究者（PZ、saelo、doar-e、Biondo、Pwn2Own 隊）+ 比賽語料（CTF、Fuzzilli、v8CTF、n-day 重現）。**追人 > 追 SEO 站**。
- 不被移動目標甩掉的策略：抓**不變的骨架**（形狀、投機+deopt、三大 bug class、sandbox 圍堵哲學）定位新變化，再學變了的細節——Part 1–3 教的就是骨架。
- 這本書是**起點和骨架**，不是終點；動手驗證和持續輸入是把它長成真實能力的關鍵。

## 自我檢核

- [ ] 能說出研究循環的五個環節，以及各自對應本課哪個章/練習的能力。
- [ ] 不看筆記，能列出至少四個「該追的一手來源」（官方 + 研究者），並說明為什麼追人勝過追 SEO 站。
- [ ] 能說明「V8 哪些會變、哪些是不變骨架」，以及怎麼用骨架定位新變化。
- [ ] 能說出自己接下來三個月的具體研究節奏（追什麼、動手驗什麼、歸檔什麼）。

## 延伸閱讀

### 官方 / 一手

- **[v8.dev/blog](https://v8.dev/blog)** 與 **[V8 commit log](https://chromium.googlesource.com/v8/v8.git/+log/)**
  - **讀哪裡**：blog 追新機制；commit log 挑 security 相關的練判讀。
  - **和本章關聯**：研究循環「追上游」的主來源。
  - **前提**：全課。

- **[Google Project Zero blog + 0days-in-the-wild](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：V8 相關的 RCA 與深度分析。
  - **學到什麼**：最高品質的真實 bug 判讀範本——判讀能力的標竿。
  - **前提**：全課。

### 研究者 / 奠基資源

- **[saelo 的 Phrack 70:9 與 Fuzzilli](https://saelo.github.io/)**、**[doar-e](https://doar-e.github.io/)**、**[Andrea Biondo](https://abiondo.me/)**
  - **這些說什麼**：addrof/fakeobj 語言（saelo）、TurboFan/typer 入門與繞過（doar-e）、Math.expm1 典範（Biondo）。
  - **讀哪裡**：本課各章延伸閱讀已逐篇指；這裡是「追人」的訂閱清單。
  - **為什麼值得讀**：這幾位是本領域知識密度最高的來源，新文必讀。
  - **前提**：對應章節。

### 比賽 / 動手

- **[v8CTF](https://github.com/google/v8ctf)** 與 **CTF browser pwn 題庫**
  - **讀哪裡**：挑簡化的 V8 靶，把 Ch 0 的 build/debug 到分診全流程走一遍。
  - **學到什麼**：在受控靶上把「讀懂」練成「做過」。
  - **前提**：全課 + 自有受控環境。

全課到此完整——從 V8 的物件模型、JIT、bug class、到 heap sandbox 與防禦，再到持續精進的流程。最後是整合一切的 **final project**：在你自有的受控環境裡，把這本書的核心概念串成一次完整的 d8 研究練習。

→ [Final Project — d8 完整利用研究](./final-project-d8-full-exploit.md)

# Ch 37 — patch-gapping 與 n-day

> **目標**：理解一個被低估的攻擊面與研究方法——**patch gap**：引擎廠商修了 bug、公開了 patch，但使用者（或下游嵌入 V8 的產品）還沒更新，這段**時間差**裡 patch 本身就是「bug 說明書」。學會從 patch/commit 判讀「這修的是什麼安全問題、怎麼觸發」（patch 分析），理解 n-day 的生命週期，以及為什麼「快修不等於快安全」。

> **環境**：方法論與防禦分析章。以 V8/Chromium 的公開 commit 與 release 流程為例，概念通用於所有開源引擎。

## 為什麼需要這個？

直覺上「廠商修了就安全了」。但現實有兩個殘酷的時間差：

1. **公開修補 → 使用者更新**：Chrome 自動更新快，但不是瞬間；更關鍵的是**下游**——無數產品嵌入了 V8（Node.js、Electron app、各種 runtime、舊版 WebView、嵌入式瀏覽器），它們的更新往往慢上數週到數月。在這段 gap 裡，一個「已修、已公開」的 bug 對這些未更新目標仍是**可用的 1-day（n-day）**。
2. **commit 公開 → advisory 公開**：開源引擎的修補 commit 常常**先於**正式安全公告出現在公開 repo。能讀 commit 的人，可能在官方公告前就知道「這修了一個可利用的 bug」。

對研究者（與防禦方），**讀 patch 找出它修的安全問題**（patch 分析 / patch diffing）是一項核心技能：攻擊方用它在 gap 內做 n-day；防禦方用它判斷「這個 patch 要多緊急地推給使用者」「我的產品嵌的 V8 版本缺了哪些修補」。這章講的是這項技能的**原理與防禦意涵**，不是教你對未更新目標發動攻擊——重點是理解 gap 風險、學會判讀 patch、知道怎麼縮小 gap。

## 先建立直覺

把 open-source 的安全修補想成「一邊修牆、一邊公開貼出修補圖紙」。圖紙（commit diff）本身告訴所有看得到的人：**這面牆原本哪裡有洞**。修好的人安全了，但還沒照圖施工的人（未更新的下游）——他們的洞，現在**連位置都公開了**。

```
  bug 被發現（可能是野外 0-day 或研究者報告）
        │
   廠商修補 commit 進公開 repo  ◀── 這一刻，diff 就是「洞在哪」的說明書
        │ （時間差：hours ~ days）
   正式 release + 安全公告
        │ （時間差：days ~ weeks ~ months，下游尤甚）
   使用者 / 下游產品更新
        └──────────── 這整段 = patch gap，n-day 的有效窗口 ───────────
```

一句話直覺：**公開的 patch 是雙面刃——它修好了更新者的洞，也把洞的位置公告給了所有還沒更新的人。gap 越大，n-day 越好用；縮小 gap 是防禦的關鍵。**

## patch 分析在做什麼

拿到一個修補 commit，判讀「它修的是什麼安全問題」大致看這些線索（純判讀方法，非攻擊步驟）：

```
  1. 改了哪個檔/函式：typer.cc？elements.cc？某 operator 的副作用旗標？
     → 對照 Part 2/3 的 bug class，立刻縮小範圍（typer bug？elements-kind？side-effect 建模？）
  2. 改動的性質：
     - 加了一個檢查 / CheckMaps / 範圍判斷 → 原本少了這個檢查（OOB/混淆）
     - 改了某 operator 的 kNoWrite→有副作用 → 原本副作用建模錯（Ch 17/20）
     - 修了某 range 規則、union 進 -0/NaN → typer range 算窄（Ch 16/19）
     - 改了長度/容量計算、加了 CheckedNumeric → 整數溢位（Ch 12）
  3. 有沒有附回歸測試：安全修補常附一個 regression test，那個 test 往往就是
     最小觸發的骨架 → 直接揭示怎麼觸發
  4. commit message / issue：有時明說 "Type confusion"、"OOB"，或連到（已限制存取的）bug id
```

**回歸測試是最大的洩漏點**：為了確保 bug 不復發，修補常附一個「會觸發舊 bug 的測試」。那個測試基本上就是 PoC 的種子。這也是為什麼廠商對高危 bug 的測試有時會延遲公開。

## 底層機制：n-day 的生命週期與 gap 的來源

```
  0-day   ：只有發現者知道，未公開、未修。最貴、最隱蔽。
    │ 修補 + 公開
  1-day/n-day：已修已公開，但目標未更新。成本驟降（patch 給了藍圖），
             對未更新目標仍 100% 有效。
    │ 目標更新
  dead   ：目標更新後失效。
```

gap 的來源（防禦方要縮小的對象）：

- **更新延遲**：使用者沒重啟瀏覽器、企業更新審批、自動更新被關。
- **下游滯後**：Electron/Node/WebView/嵌入式產品打包的是某個 V8 快照，跟上游修補有結構性延遲。這是**最大的 n-day 溫床**——一個 Chrome 幾小時就修的 bug，某個 Electron app 可能幾個月才跟上。
- **commit-到-release 的透明度**：開源的修補在 release 前就可見。

## 具體：一個 patch 判讀的思路（示意）

假設你看到一個 V8 commit（**純判讀示意**）：改了 `operation-typer.cc` 裡某個 `Math` 函式的回傳型別，加上了 `MinusZero`。判讀：

```
  改 operation-typer.cc 的 Math 函式回傳型別，union 進 MinusZero
  → 這是一個 typer range bug（Ch 16/19）：原本的 range 漏了 -0
  → 影響：typer 曾向下游保證「不是 -0」，可被放大成被低估的 index → 刪 CheckBounds → OOB
  → 天花板：看 commit 所在版本在不在 CheckBounds hardening 之後（Ch 18）
  → 防禦意涵：所有嵌入「此 commit 之前 V8」的產品在更新前都暴露；
             優先盤點下游（Node/Electron 版本）缺不缺這個修補
```

整個過程是**對照你 Part 2/3 學的 bug class 去判讀 diff**——這正是練習 B 分診能力的延伸，只是輸入從「bug 描述」換成「patch diff」。

## 對比與取捨

| 階段 | 攻擊方成本 | 對防禦方的意義 |
|---|---|---|
| 0-day | 最高（要自己找+利用） | 最難防；靠緩解縱深（Ch 38）降低後果 |
| n-day（gap 內） | 低（patch 給藍圖） | **可控**：縮小 gap（快更新、盤點下游）直接消滅 |
| 已更新 | 失效 | 目標 |

本質取捨：開源透明**加速修補與審查**（好），但也**公開了修補藍圖**（對未更新者是風險）。這個張力無法消除，只能用「縮小 gap」管理——越快把修補推到所有使用者與下游，n-day 窗口越小。對防禦方，**管理 patch gap 是性價比極高的防禦**：不需要找 bug，只需要讓更新更快、更全面。

## 踩雷集錦

1. **以為「廠商已修」= 安全**：對未更新的目標（尤其下游 Node/Electron/嵌入式），已公開的 patch 反而讓它們更危險——洞的位置都公告了。安全的是「已更新」，不是「已修」。
2. **低估下游 gap**：最大的 n-day 溫床不是沒更新的 Chrome，是**嵌入舊 V8 快照的產品**。評估暴露面要盤點所有嵌入 V8 的東西，不只瀏覽器。
3. **忽略回歸測試的洩漏**：安全修補附的 regression test 往往就是觸發骨架。讀 patch 別只看 code 改動，也看它新增/改了哪個 test。
4. **把 n-day 當「比較不嚴重」**：對未更新目標，n-day 和 0-day 一樣是 100% 命中，且成本低得多。嚴重性看目標更新狀態，不看 bug「新不新」。
5. **以為 patch 分析只是攻擊技能**：它同樣是防禦技能——判斷修補緊急度、盤點下游缺口、決定要不要緊急推送。防禦方讀 patch 的頻率應該不低於攻擊方。

## 進階：再往深一層

- **Chromium 的 commit/release 流程與 gap 透明度**：理解 V8 的 branch、cherry-pick 到 stable、與 Chrome release 的節奏，才知道 gap 實際多大、出現在哪。
- **下游依賴盤點**：建立「我們用了哪些嵌入 V8 的元件、各是什麼版本、缺哪些安全修補」的清單，是企業防禦 patch gap 的具體工程。
- **自動化 patch 監控**：監看 V8 security-relevant commit、自動對照自家下游版本，是成熟團隊的防禦自動化。
- **patch diffing 工具**：對 binary-only 目標（非開源或剝離符號）做 patch diff（如 BinDiff）是另一套技能；對開源 V8 多半直接讀 source diff 即可。

## 本章重點整理

- **patch gap** = 修補公開到使用者/下游實際更新之間的時間差；這段窗口裡，已公開的 patch 本身就是未更新目標的「bug 說明書」（n-day）。
- patch 分析 = 對照 Part 2/3 的 bug class 判讀 commit diff（改了哪個函式、加了什麼檢查、修了哪條 range 規則、附了什麼回歸測試）→ 推出它修的安全問題。
- 最大的 n-day 溫床是**下游嵌入 V8 的產品**（Node/Electron/WebView/嵌入式），其更新結構性滯後於上游。
- 防禦方的高 CP 值行動是**縮小 gap**：加速更新、盤點下游缺口、監控安全 commit——不需找 bug 就能消滅 n-day 窗口。

## 自我檢核

- [ ] 能解釋「已修」和「已更新」的差別，以及為什麼公開 patch 對未更新者是風險放大。
- [ ] 不看筆記，能說出讀一個 V8 安全 commit 時你會看哪些線索來判讀它修了什麼 bug class。
- [ ] 能說明為什麼下游（Node/Electron）是最大的 n-day 溫床。
- [ ] 能說出防禦方管理 patch gap 的具體行動，以及為什麼它性價比高。

## 延伸閱讀

### 技術文章

- **[The Chromium patch gap / 相關 Project Zero 分析](https://googleprojectzero.blogspot.com/2020/04/fuzzing-chrome-patch-gap.html)** — Project Zero
  - **這篇說什麼**：量化 Chromium 的 patch gap、commit 公開早於 release 的風險。
  - **讀哪裡**：gap 量化與成因那段。
  - **為什麼值得讀**：本章 gap 概念的實證第一手，數據讓風險具體。
  - **前提**：本章。

- **[1-day / n-day 漏洞重現 writeup（各家，搜 "V8 nday writeup"）](https://github.blog/security/)**
  - **這篇說什麼**：從公開 patch 重現一個已修 bug 的判讀過程（研究/學習性質）。
  - **讀哪裡**：patch 判讀與最小觸發重建那段。
  - **為什麼值得讀**：示範本章「對照 bug class 讀 diff」的實作，呼應練習 F。
  - **前提**：本章 + 練習 B、Part 2/3。

### 官方

- **[V8 / Chromium 的 commit log 與 security release notes](https://chromium.googlesource.com/v8/v8.git/+log/)**
  - **讀哪裡**：挑幾個標 security 的 commit，練習判讀。
  - **學到什麼**：真實 patch 長什麼樣、回歸測試怎麼附——練習 F 的素材庫。
  - **前提**：本章 + 會讀 diff。

n-day 與 patch 分析補齊了「bug 的下游生命週期」。全課的技術內容到此完整。最後兩章收束：一章把 renderer 的終點接到 OS sandbox 與 kernel_pwn，一章給你持續精進的地圖——先接上牆②。

→ [Ch 39 銜接：從 renderer sandbox 到 OS](./39-bridge-renderer-sandbox-os.md)

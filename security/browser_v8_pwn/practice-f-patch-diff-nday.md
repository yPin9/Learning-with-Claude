# 練習 F — 讀一個 V8 安全 patch

> **目標**：把 Ch 37（patch-gapping）的方法論變成手感——拿一個**真實、已公開**的 V8 安全修補 commit，判讀它修的是什麼 bug class、怎麼觸發、影響範圍、天花板，並評估它造成的 patch gap 風險。這是防禦方（判修補緊急度、盤點下游缺口）與研究者共用的核心技能，純粹是**判讀與分析**，不要求也不涉及寫利用。

## 背景與動機

職業研究者和防禦工程師每天都在做一件事：**看一個 patch，判斷它背後的 bug 有多嚴重、要多緊急地推給使用者**。開源的 V8 把這件事攤在陽光下——每個修補 commit 都公開可讀。能不能在五分鐘內從一個 commit 判讀出「這修了一個 typer OOB，影響 hardening 前版本，嵌了舊 V8 的下游要緊急盤點」，是把這門課的機制知識轉成**實務判斷力**的試金石。

這個練習刻意不碰利用。它要你做 Ch 37 描述的判讀工序：對照你 Part 2/3 學的 bug class，把一個真實 commit 的 diff 讀成一份結構化的風險評估。做過幾個，你讀 V8 security commit 就像讀母語。

## 任務規格

交付物：一份 `PATCH-ANALYSIS.md`，對**至少三個**你自選的、真實已公開的 V8 安全相關 commit，各產出一條結構化判讀：

```
commit <hash 或連結>
- 改了什麼：哪個檔/函式，diff 的性質（加檢查 / 改 range 規則 / 改副作用旗標 / 改長度計算 / ...）
- bug class 推斷：對照 Part 2/3——typer bug？elements-kind 混淆？side-effect 建模？整數？UAF？
  （說出你的依據，不只是結論）
- 觸發線索：有沒有附回歸測試？測試揭示了什麼觸發形狀？
- 影響與天花板：影響哪些版本？在 CheckBounds hardening / sandbox 之前還後？最好能到哪（crash / OOB / RW）？
- patch gap 風險：哪些下游（Node/Electron/嵌入式）可能滯後？防禦方該多緊急推送？
- 信心與未知：哪些是你確定的、哪些要讀更多 source 或 writeup 才能確認？
```

限制：
- commit 必須**真實、已公開**（從 V8 的 commit log 挑，優先標 security 或有回歸測試的）。
- 每條判讀要有**依據**（指出 diff 的哪部分支持你的 bug class 推斷），不能只有結論。
- 誠實標註信心與未知——這正是 patch 分析的職業素養。
- **不要求**重現或利用。判讀止於「理解 + 風險評估」。

## 期望輸出範例（片段示意）

```
commit <hash>（operation-typer.cc）
- 改了什麼：某 Math 函式的 typer 回傳型別 union 進 MinusZero。
- bug class：typer range bug（Ch 16/19）——原 range 漏了 -0 這個真實輸出。
  依據：diff 只動了該函式的型別規則、且方向是「放寬以涵蓋更多值」，典型的補 range。
- 觸發線索：附了一個 regression test，呼叫該函式於 -0 並觀察後續陣列存取 → 觸發骨架。
- 影響/天花板：影響此 commit 前的版本；若在 hardening 後，純此 bug 多半只能 crash。
- patch gap：嵌此前 V8 的 Node/Electron 版本在更新前暴露；對這類 1-day 應優先盤點下游。
- 未知：確切哪些 Chrome/Node 版本含修補，需查 release 對應；天花板需確認 hardening 時間線。
```

## 如果你卡住了

1. **找不到合適 commit**：從 V8 commit log 搜 message 含 "security"、"CHECK"、"OOB"、"type confusion"、"Fix" 且改在 `src/compiler/`、`src/objects/` 的；有附 `regress-` 測試的最適合判讀。
2. **看不懂 diff 改了什麼**：先定位「改在哪個檔」——`typer.cc`/`operation-typer.cc`（typer）、`elements.cc`（elements/陣列）、`js-operator.cc`（operator 副作用旗標）、`*map*`（形狀）。檔名就先把 bug class 縮一半。
3. **判不出 bug class**：對照 Ch 37 的「改動性質 → bug class」表：加檢查=原本少檢查（OOB/混淆）；改 kNoWrite=副作用建模（Ch 17/20）；改 range 規則=typer（Ch 16/19）；改長度算術=整數（Ch 12）。
4. **回歸測試看不懂**：它通常是最小觸發。看它建了什麼物件、呼叫什麼、用什麼邊界輸入（-0/大數/Proxy）——那就是觸發形狀的提示。
5. **評不出 patch gap**：想「誰嵌了 V8 且更新慢」——Node、Electron app、各種 runtime、舊 WebView。gap 大小看這些下游的更新節奏，不只看 Chrome。

## 實作步驟建議

### Step 1：挑三個 commit
從 V8 commit log 挑三個不同 bug class 的安全修補（最好 typer、elements/物件、side-effect 各一），記下 hash/連結。

### Step 2：定位檔案與改動性質
對每個，說出改在哪個檔、diff 的性質（加檢查/改規則/改旗標/改算術）。

### Step 3：推斷 bug class + 依據
對照 Part 2/3 框架判 bug class，寫出 diff 的哪部分支持你的推斷。

### Step 4：挖觸發線索
看有沒有回歸測試、它揭示的觸發形狀。

### Step 5：評影響、天花板、gap 風險 + 標未知
完成每條判讀的後半，誠實標信心與待查項。

## 完整參考判讀

**自己先判完三個再看**——判讀是肌肉，看答案前沒練到就沒收穫。

<details>
<summary>點開參考判讀方法（示意，非特定 commit）</summary>

```
判讀心法（可套任何 V8 安全 commit）：

A. 檔案 → 初判 bug class
   src/compiler/operation-typer.cc / typer.cc  → typer range（Ch 16/19）
   src/compiler/js-operator.cc（改 kNoWrite 等） → 副作用建模（Ch 17/20）
   src/objects/elements.cc / *elements-kind*    → elements-kind / OOB（Ch 6/10/14）
   src/objects/*map* / js-objects.cc            → 形狀 / 型別混淆（Ch 4/9）
   長度/容量算術 + CheckedNumeric               → 整數邊界（Ch 12）
   backing-store / detach / typed-array          → UAF（Ch 11）

B. 改動性質 → 原本缺什麼
   「加了一個 CHECK / CheckMaps / 範圍判斷」→ 原本少這個保護（OOB/混淆）
   「某 range union 進 -0/NaN/更大值」→ 原 range 算窄（typer bug）
   「operator 從 kNoWrite 改成有副作用」→ 原本副作用漏標（保護被誤消）
   「長度計算改用 checked / 加上界判斷」→ 原本整數溢位/缺上界

C. 回歸測試 → 觸發形狀
   regress-*.js 幾乎就是最小 PoC 種子：看它的物件、呼叫、邊界輸入。

D. 天花板 → 看時代
   commit 日期 vs CheckBounds hardening（~2019）vs heap sandbox 引入
   → 決定「純此 bug」能到 RW 還是多半只能 crash。

E. gap 風險 → 盤下游
   嵌此前 V8 的 Node/Electron/runtime/WebView 版本在更新前暴露；
   防禦優先序 = 嚴重性 × 下游滯後程度。

誠實原則：每條都分「我從 diff 直接讀到的」vs「我推測、需查 release/writeup 確認的」。
```

**方法說明**：這份練習的「答案」不是某個 commit 的標準解，是一套**可重複套用的判讀流程**。真正學到的是 A→E 這條心法——拿到任何 V8 安全 commit 都能跑一遍。你挑的三個 commit 只是練習載體。

</details>

## 測試用例

驗證你判讀品質（對照方法心法）：

| 檢查項 | 你該做到 |
|---|---|
| 檔案定位 | 由檔名就能初判 bug class |
| 改動性質 | 說出「加了什麼 / 改了什麼方向」並對應到「原本缺什麼」 |
| bug class + 依據 | 結論有 diff 依據，不是猜 |
| 回歸測試 | 若有，能從它讀出觸發形狀 |
| gap 風險 | 能點名可能滯後的下游類型，不只說 Chrome |
| 信心 | 清楚分「讀到的」vs「待查的」 |

## 延伸挑戰（加分）

- **對照 writeup 驗證**：挑一個已有公開 writeup 的已修 bug，先只看 commit 做判讀，再對照 writeup 檢查你判斷的準確度，記錄你哪裡對/哪裡偏。
- **建一張下游暴露表**：針對一個真實 V8 安全 commit，查它進了哪個 Chrome/Node/Electron 版本，做出「哪些常見產品在哪段期間暴露」的時間表。
- **寫一個 commit 監看清單**：列出你會長期監看的 V8 security-relevant 路徑與關鍵字，制度化 Ch 37/40 的「追上游」。
- **binary patch diff 初探**：對一個非開源、嵌入 V8 的產品，概念上思考如何用 binary diff 比對新舊版本定位修補（不要求實作，寫出思路與工具）。

## 自我檢核

- [ ] 我能由一個 V8 commit 的檔案與 diff 性質，快速初判它的 bug class。
- [ ] 我的每條判讀都有 diff 依據，不是只有結論。
- [ ] 我能從回歸測試讀出觸發形狀（當 commit 附了測試時）。
- [ ] 我能評估一個修補的 patch gap 風險，點名可能滯後的下游類型。
- [ ] 我誠實分開了「從 diff 直接讀到的」和「需查 release/writeup 才能確認的」。

這是全課最後一個練習。你已經會建環境、拆物件、分診 bug、判讀 JIT 機制、讀 patch。最後用 final project 把一切整合成一次完整的 d8 研究練習。

→ [Final Project — d8 完整利用研究](./final-project-d8-full-exploit.md)

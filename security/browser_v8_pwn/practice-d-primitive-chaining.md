# 練習 D — 原語串接（導讀）

> **目標**：把 Part 4 的概念（addrof/fakeobj、OOB→原語、任意讀寫、grooming、pointer compression）在**規劃層面**串成一條——你要能畫出「從一個初始 bug 到 cage 內任意讀寫」的完整計畫圖，並對每一步評估前提與風險。本練習為**導讀/規劃型**，產出的是**計畫與分析**，不涉及可運行的利用實作。

> **關於這個練習**：原語串接的可運行實作（逐步程式碼）本課不在站內展開；本練習要你產出的是**規劃圖與風險評估**（研究者在動手前必做的設計），實作對照 Part 4 各章延伸閱讀的公開 writeup 在你自有的受控環境學習。這符合 repo 理解與防禦的定位——先會規劃與判斷，再談實作。

## 背景與動機

職業利用開發在寫第一行 exploit 之前，會先畫一張**計畫圖**：從手上的 bug 出發，標出要經過哪些中繼原語、每一步的前提是什麼、哪裡最可能失敗、怎麼驗證。沒有這張圖就動手，你會在半路迷失，也無法判斷「卡住了是哪一步的問題」。這張規劃能力，比任何單一原語的實作都更接近「研究者的核心素養」。

這個練習要你產出這張圖——針對一個（你自選的、公開 writeup 有完整記載的）V8 bug，把 Part 4 的概念串成一條有前提、有風險評估的計畫。你不需要實作它；你需要證明你**理解整條鏈怎麼接、每一步靠什麼成立**。

## 任務規格

交付物：一份 `CHAIN-PLAN.md`，針對一個你選的公開 V8 bug（建議 Ch 19 的 Math.expm1，或任何 Part 2/3/4 延伸閱讀裡文件完整的），畫出並評估完整規劃：

```
1. 起點：這個 bug 給的初始原語是什麼？（相對 OOB？型別混淆？UAF？寬度/方向？）
2. 鏈路圖：從初始原語到「cage 內任意讀寫」的每一步
   初始原語 → [中繼：addrof?/OOB 改相鄰?/fakeobj?] → 受控 TypedArray → 任意讀寫
   每一步標：這一步做什麼、靠哪個 Part 4 概念、前提是什麼
3. 每步前提與風險：這一步要成立需要什麼（佈局相鄰？reclaim 成功？warm-up 進 JIT？）、
   最可能在哪失敗、grooming（Ch 26）在哪裡介入
4. pointer compression 影響（Ch 27）：addrof 寬度、cage 座標、哪一步碰 cage 外
5. 天花板定位：這條鏈終點是「cage 內任意讀寫」；若要再往下（逃 sandbox）屬 Part 5——標出交棒點
6. 驗證計畫：每一步你會怎麼在自有 d8 上確認它成立（%DebugPrint/gdb/Turbolizer）
```

限制：
- 產出是**規劃與分析**，不是可運行 exploit。可用概念示意的虛擬碼表達「這一步做什麼」，但重點是**前提與風險的推理**，不是能跑的程式。
- 每一步都要說「靠哪個概念、前提是什麼、怎麼驗證」——這是練習的核心。
- 誠實標註不確定、需對照 writeup 才能補的細節。

## 期望輸出範例（片段示意）

```
2. 鏈路圖（以某 typer OOB 為例）
   [typer bug → OOB double array]（起點，相對界外讀寫，寬度 8-byte）
      │ 前提：warm-up 進 TurboFan、hardening 前版本（Ch 19）
      ▼
   [OOB 讀相鄰物件指標 → addrof]（Ch 23/24）
      │ 前提：目標物件與 OOB array 相鄰（grooming，Ch 26）
      ▼
   [OOB 改相鄰 TypedArray 的 backing_store]（Ch 25）
      │ 前提：相鄰的是 TypedArray；改寫不破壞其他不變式
      ▼
   [受控 backing store 的 TypedArray → cage 內任意讀寫]
      │ 風險點：pointer compression 下位址為 cage 座標（Ch 27）
3. 最可能失敗處：grooming 沒讓 TypedArray 落到相鄰 → 整條斷。先驗佈局。
```

## 如果你卡住了

1. **不知從哪個 bug 畫起**：挑一個你讀過完整 writeup 的（Math.expm1 最推薦，Ch 19）。有 writeup 當對照，你能檢查自己的規劃圖對不對。
2. **畫不出中繼步驟**：回 Ch 24「相對→絕對」那張圖，它就是中繼的骨架：OOB 讀相鄰=addrof、OOB 改相鄰 backing_store=任意寫。
3. **分不清每步前提**：每一步問三個問題——需要什麼佈局？需要什麼時機（GC/JIT）？需要前一步的什麼產物？答不出就是你還沒真懂那一步。
4. **忘了 pointer compression**：若 writeup 是開壓縮時代的，你的 addrof 是 32-bit、位址是 cage 座標（Ch 27）。對不上先確認壓縮狀態。
5. **把終點畫太遠**：這條鏈終點是「cage 內任意讀寫」。逃 sandbox 是 Part 5、碰 OS 是 kernel_pwn——別把它們畫進這條鏈，標出交棒點即可。

## 實作步驟建議

### Step 1：選 bug、讀其 writeup 的「鏈」部分
挑一個公開完整的 bug，讀 writeup 怎麼從 bug 走到任意讀寫（當對照，不是抄）。

### Step 2：畫初始原語 → 任意讀寫的鏈路圖
用 Ch 24 的骨架，標出每個中繼原語。

### Step 3：為每步標前提與風險
佈局/時機/前步產物三問，標最可能失敗處與 grooming 介入點。

### Step 4：疊上 pointer compression 的影響
標 addrof 寬度、cage 座標、碰 cage 外的那一步。

### Step 5：標天花板與驗證計畫
標終點（cage 內 AAR/AAW）與 Part 5 交棒點；為每步寫「怎麼在 d8 驗證成立」。

## 完整參考規劃

**自己先畫完整條鏈再看**——規劃能力是練出來的，看答案前沒畫就沒練到。

<details>
<summary>點開參考規劃框架（方法，非特定 exploit）</summary>

```
通用鏈路規劃框架（套任何 V8 memory bug）：

起點分類：
  相對 OOB（double array）→ 中繼走「OOB 讀/改相鄰」
  型別混淆（double↔obj）  → 中繼直接是 addrof/fakeobj 兩方向
  UAF                     → 先 reclaim 成受控型別 → 退化為型別混淆

中繼目標（固定）：
  做出 addrof（知道東西在哪）
  做出 fakeobj 或 OOB 改 backing_store（把某處變成受控窗口）

收斂（固定）：
  受控 backing store 的 TypedArray → cage 內任意讀寫

每步三問（固定）：
  佈局：這一步需要誰和誰相鄰 / 誰被 reclaim？→ grooming 負責（Ch 26）
  時機：需要進 JIT（warm-up）/ 避開 GC / 特定 GC 階段？（Ch 8、Ch 15）
  產物：需要前一步給的什麼（位址？受控物件？）？

環境疊加（固定）：
  pointer compression：addrof 32-bit、cage 座標、跨 cage 靠 backing store（Ch 27）
  sandbox：終點是 cage 內 AAR/AAW，不是全 renderer（Ch 28）→ 交棒 Part 5

驗證（固定）：
  每步用 %DebugPrint 確認物件狀態、gdb 對記憶體、Turbolizer 確認 JIT 行為。
```

**規劃說明**：這份練習的價值是這套**可重複的規劃框架**。真實 bug 千變萬化，但「起點分類 → 中繼做 addrof/fakeobj → 收斂到受控 TypedArray → 每步三問 → 疊環境 → 標交棒 → 驗證」這條規劃路徑是固定的。會畫這張圖，你就能在動手前判斷一個 bug「這條鏈接不接得起來、哪裡最脆」。

</details>

## 自我檢核

- [ ] 能為一個真實 bug 畫出「初始原語 → cage 內任意讀寫」的完整鏈路圖。
- [ ] 鏈路的每一步我都能說出「做什麼、靠哪個概念、前提是什麼、怎麼驗證」。
- [ ] 我標出了最可能失敗的那一步，以及 grooming 在哪裡介入。
- [ ] 我正確地把終點定位在「cage 內任意讀寫」，並標出 Part 5 的交棒點，沒有把鏈畫過頭。

你已經會在規劃層面串起整條原語鏈。Part 5 進入下一道牆——V8 heap sandbox 的設計與（導讀形式的）逃逸面。

→ [Ch 28 V8 heap sandbox 的設計](./28-v8-sandbox-design.md)

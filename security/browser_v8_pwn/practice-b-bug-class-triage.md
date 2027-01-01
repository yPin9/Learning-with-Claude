# 練習 B — bug class 分診：讀一個 bug，判斷它能走多遠

> **目標**：把 Ch 9–14 的 bug class 知識變成一套**分診流程**。給你一段 V8 bug 的描述或 PoC，你要能快速判斷：它屬於哪一類（型別混淆 / OOB / UAF / 整數邊界）、觸發機制是什麼（尤其有沒有 callback 入口）、能產出什麼原語、以及評估它「能走多遠」。這是研究者拿到一個 crash 或 patch 後的第一道工序。

## 背景與動機

真實的漏洞研究，大量時間不是在寫 exploit，而是在**分診（triage）**：面前一個 fuzzer 吐的 crash、一個 patch diff、一個模糊的 advisory，你要先判斷「這值不值得花三週做利用？它的天花板在哪？」。判斷錯，你可能在一個最多只能 DoS 的 bug 上耗一個月，或錯過一個其實能到任意讀寫的金礦。

分診的核心能力是**把現象對應到機制**：看到「callback 中途 detach」就想到 UAF（Ch 11）、看到「JIT 後 length 假設過期」就想到 OOB（Ch 10）、看到「double 陣列被當物件陣列讀」就想到混淆（Ch 9）。這個練習給你幾個（簡化但寫實的）案例，逼你跑完整套分診，並寫成結構化的判斷。

> 這個練習**不要求你寫出完整 exploit**。它要求的是**判斷與推理**——寫一份分診報告。真實研究裡，這份報告決定了後面要不要投入，比 exploit 本身更早、更關鍵。

## 任務規格

交付物：一份 `TRIAGE.md`，對下面「待分診案例」中的**每一個**，產出一條結構化分診：

```
案例 #N
- bug class：型別混淆 / OOB / UAF / 整數邊界（可複合，說明主從）
- 觸發機制：哪個操作、有沒有 callback 入口（哪個 hook）、TOCTOU 窗口在哪
- 根本的「假設 vs 現實」落差：V8 假設什麼、現實被改成什麼
- 初始原語：觸發後你直接得到什麼（相對 OOB 讀/寫？懸空 TypedArray？錯誤型別解讀？）
- 放大路徑（草圖）：這個初始原語怎麼一步步接近任意讀寫（點到為止，對應 Part 4 的方向）
- 天花板評估：最好情況能到哪（DoS / 資訊洩漏 / OOB / 任意讀寫 / RCE）、關鍵障礙是什麼
- 信心與未知：你不確定的地方、需要實測/讀 source 才能確認的點
```

限制：
- 每條判斷**要有依據**，不能只寫結論。「這是 UAF」要說「因為 callback 在 X 之後、Y 用了舊指標」。
- 誠實標註不確定。分診的價值在於分清「我確定的」和「要再查的」。
- 對應到課本章節：每個判斷至少引用一個 Ch 9–13 的機制。

## 待分診案例

以下案例是**為教學簡化／改寫**的，不對應特定真實 CVE 的全部細節；重點是練分診推理，不是認 CVE。

**案例 #1**
> 一個內建 `TypedArray.prototype.fill(value, start, end)`。某版本的實作先讀取 `this` 的 `length` 與 backing store 指標，然後把 `start`、`end`、`value` 各自 `ToNumber`，最後用一個迴圈從 start 寫到 end。PoC 把 `end` 傳成一個物件，其 `valueOf` 裡對 `this.buffer` 做 transfer。

**案例 #2**
> TurboFan 把一段熱迴圈 `for (i=0;i<a.length;i++) sum += a[i]` 優化後，因為 typer 推斷 `a.length` 在迴圈內「不變且等於 100」，消除了每次 `a[i]` 的 bounds check。迴圈體內呼叫了一個使用者函式 `f()`，PoC 在 `f` 裡執行 `a.length = 1`。

**案例 #3**
> 一個陣列 grow 路徑計算新容量：`new_cap = old_cap + (old_cap >> 1)`，其中 `old_cap` 存在一個 32-bit 無號整數裡。PoC 透過反覆 push 把 `old_cap` 推到接近 2³²。

**案例 #4**
> 某操作對一個全域變數（先後被賦值為 `[1,2,3]` 的 SMI 陣列、再被賦值為 `[1.1,2.2]` 的 DOUBLE 陣列）做數值讀取。TurboFan 根據「第一次看到時是 SMI 陣列」生成了以 4-byte stride 讀取的機器碼，之後全域變數變成 DOUBLE 陣列時沒有重新優化。（提示：這是 Ch 14 拆解的 bug 家族）

**案例 #5**
> `Array.prototype.sort(cmp)` 的某實作，在排序前把整個 backing store 複製到一個暫存區，排序期間呼叫 `cmp`，排序後把暫存區寫回原陣列。PoC 的 `cmp` 裡把原陣列 `length` 改小、並塞入一個物件讓 elements kind 升級。

## 如果你卡住了

1. **先找 callback 入口**：掃描案例裡有沒有「物件被轉數字 / 被讀屬性 / 比較函式 / 迭代」。有 callback 幾乎都意味著 TOCTOU（Ch 13）。沒有，才往整數/JIT 假設想。
2. **問「取值和用值之間隔了什麼」**：這是 TOCTOU 的核心問句。中間隔著 callback = 窗口；callback 能改的（detach/length/kind/proto）決定 bug class。
3. **分清初始原語和放大後的原語**：很多人直接跳到「任意讀寫」。先誠實寫「觸發當下 V8 做錯了什麼」（寫出界？讀到錯型別？），那才是初始原語。放大是另一回事。
4. **JIT 假設類要問「假設被烘焙進機器碼了嗎」**：案例 #2、#4 的要害是「優化時的假設 vs 執行時的現實」。想清楚哪個假設被 deopt 漏掉了（Ch 9 的 JIT 段、Part 3 預告）。
5. **天花板評估要務實**：能寫 8-byte 到界外 → 很可能到任意讀寫；只能讀 → 資訊洩漏；只能 crash 沒有可控寫 → 可能只有 DoS。可控的**寫**是通往 RCE 的關鍵。

## 實作步驟建議

### Step 1：為每個案例標 callback 入口
逐案例圈出使用者程式碼能執行的點，標出 hook 名稱（Ch 13 清單）。

### Step 2：定位「假設 vs 現實」落差
寫出 V8 快取/假設了什麼、callback 或整數運算把現實改成什麼。

### Step 3：判 bug class 與初始原語
依落差對應到 Ch 9–12，寫出觸發當下的直接後果。

### Step 4：畫放大路徑草圖
用一兩行寫「初始原語 → … → 任意讀寫」的方向（不必完整，對應 Part 4）。

### Step 5：天花板 + 信心
評估最好能到哪、關鍵障礙、哪些要再查才能確認。

## 完整參考解答

**自己先把五個案例都分診完再看**——分診是推理肌肉，看答案前沒練到就白費。

<details>
<summary>點開參考分診</summary>

**案例 #1 — UAF（detach-in-callback）**
- bug class：UAF 為主（Ch 11），觸發靠 callback 副作用（Ch 13）。
- 觸發機制：`end` 是物件 → `ToNumber(end)` 呼叫其 `valueOf` → 在裡面 transfer（detach）`this.buffer`。callback 入口 = valueOf；TOCTOU 窗口 = 「讀 backing store 指標」到「迴圈寫入」之間。
- 落差：V8 快取了 detach 前的 backing store 指標與 length；現實是 backing store 已被釋放（並可被 reclaim）。
- 初始原語：對一塊已釋放（並可控制重用內容）的堆外記憶體做結構化寫入（fill 的迴圈）。
- 放大路徑：reclaim 進一個受控物件 → fill 改寫其指標欄位 → 任意讀寫（Ch 11、Ch 25 方向）。
- 天花板：很可能到**任意讀寫 → RCE**。障礙：reclaim 的可靠性、fill 的寫入值/範圍可控度。
- 未知：該實作是否在 valueOf 後重讀指標/length（若有則不可利用）；要讀 source 確認。

**案例 #2 — OOB（JIT 消除 bounds check + callback 改 length）**
- bug class：OOB（Ch 10），根因是 JIT 型別假設（Ch 9 JIT 段）+ callback（Ch 13）。
- 觸發機制：typer 把 `a.length` 推斷為不變的 100、消了 bounds check；迴圈內 `f()` 是 callback 入口，`a.length = 1` 改變現實。
- 落差：優化時假設 length=100 並烘焙進機器碼（省檢查）；執行時 length 被改成 1，但機器碼仍用 100 當界。
- 初始原語：對 `a` 的 backing store 之外做相對讀（`a[i]`，i 可達 ~100）；若迴圈也寫則有相對寫。
- 放大路徑：相對 OOB → 改相鄰 TypedArray 的 length/backing_store → 任意讀寫（Ch 10、Ch 25）。
- 天花板：讀迴圈 → 資訊洩漏；若有對稱的寫迴圈 → 任意讀寫。障礙：這裡只示範了讀（sum += a[i]），要找到可控的 OOB **寫**才上得去。
- 未知：deopt 為何沒在 `a.length=1` 時觸發——是 typer 沒把 length 當可變，還是 side-effect 建模漏了 `f()`？要讀 Part 3 的 typer/deopt 才能定論。

**案例 #3 — 整數溢位（→ OOB）**
- bug class：整數邊界（Ch 12）為上游，產物是 OOB（Ch 10）。無 callback。
- 觸發機制：`old_cap + (old_cap>>1)` 在 32-bit 無號下，當 `old_cap` 接近 2³² 時溢位 wrap 成小值。
- 落差：V8 以為配了 `new_cap`（大）的 backing store，實際算出的是 wrap 後的小值；而 length 可能記成預期的大值。
- 初始原語：length/capacity 分家 → 合法 index 走出 backing store → 相對 OOB。
- 放大路徑：同案例 #2 的 OOB 放大。
- 天花板：視能否同時獲得可控**寫**；若能則任意讀寫。障礙：把 old_cap 推到 2³² 需要巨量記憶體/時間，實務上可能不可行——**可行性本身是關鍵障礙**（務實分診的重點）。
- 未知：該路徑有無 `CheckedNumeric` 保護（有則不溢位）；配置是否會先因記憶體上限失敗。要讀 source + 估記憶體成本。

**案例 #4 — 型別混淆（elements-kind，JIT 未 deopt）**
- bug class：型別混淆（Ch 9）/ elements-kind（Ch 6），JIT 假設過期。對應 Ch 14 的 CVE-2021-30632 家族。
- 觸發機制：全域變數型別從 SMI 陣列變 DOUBLE 陣列，TurboFan 生成的 4-byte stride 機器碼沒 deopt。無傳統 callback，但「全域變數被重新賦值」就是改變現實的動作。
- 落差：優化時假設 SMI 陣列（4-byte slot）；現實是 DOUBLE 陣列（8-byte slot）。stride 對不上 → 錯位讀寫。
- 初始原語：以錯誤 stride 存取 → OOB 寫（4-byte 視角寫 8-byte 佈局，或反之）。
- 放大路徑：OOB → 相鄰物件 → 任意讀寫（Ch 14 拆解 + Ch 25）。
- 天花板：**任意讀寫 → RCE**（真實 CVE 即如此）。障礙：穩定觸發「假設固化後才換型別」的時機。
- 未知：確切是哪個型別快取（PropertyCell 狀態）保真度不足；見 Ch 14。

**案例 #5 — 複合（UAF + 混淆，sort comparator）**
- bug class：UAF/OOB + elements-kind 混淆，callback 為引信（Ch 13、Ch 11、Ch 6）。
- 觸發機制：`cmp` 是 callback 入口，排序期間執行多次；在裡面改小 length（→ 寫回暫存區時 OOB/UAF）、升級 elements kind（→ 寫回時型別混淆）。
- 落差：V8 以排序前快取的 length/kind/暫存區大小寫回；現實是 length 變小、kind 變了、backing store 可能重配。
- 初始原語：寫回階段對（可能已縮小/換 kind 的）backing store 做錯誤大小/型別的寫入。
- 放大路徑：依破壞方式——縮 length → OOB 放大；升 kind → double↔指標 混淆 → addrof/fakeobj（Ch 23）。
- 天花板：很可能任意讀寫。障礙：sort 的多次 callback 要精確控制在「哪一次」動手。
- 未知：寫回前是否重讀 length/kind/重配暫存區；要讀 source。

</details>

## 測試用例

自我驗證你的分診品質（對照參考解答）：

| 案例 | 正確 bug class | 關鍵 callback 入口 | 天花板 |
|---|---|---|---|
| #1 | UAF（detach-in-callback） | `valueOf`（ToNumber end） | 任意讀寫/RCE |
| #2 | OOB（JIT length 假設過期） | 迴圈內 `f()` | 讀→洩漏；有寫→任意讀寫 |
| #3 | 整數溢位 → OOB | 無（純整數） | 視可控寫；可行性是障礙 |
| #4 | 型別混淆（elements-kind） | 無傳統 callback（重賦值） | 任意讀寫/RCE |
| #5 | 複合 UAF+混淆 | `cmp`（多次） | 任意讀寫 |

## 延伸挑戰（加分）

- **讀真 patch 做分診**：從 Chromium 的 V8 security bug（公開後）挑一個，只看 patch diff，寫出你的分診，再對照公開 writeup 檢查你判斷的準確度。
- **寫一張分診決策樹**：把「有無 callback → 改了什麼 → bug class → 原語 → 天花板」畫成一張可重用的流程圖，貼進你的 `TRIAGE.md` 開頭。
- **為案例 #2 補對稱寫版本**：把它改寫成「迴圈也對 `a[i]` 寫入」，重新評估天花板，說明為什麼可控的 OOB 寫把天花板從洩漏抬到任意讀寫。
- **可行性成本估算**：為案例 #3 估算「把 old_cap 推到 2³²」實際要多少記憶體與時間，據此論證它在真實瀏覽器裡是否可行。

## 自我檢核

- [ ] 拿到一個 bug 描述，我能在幾分鐘內定位 callback 入口（或判斷它是純整數/JIT 假設）。
- [ ] 我能分清「初始原語」和「放大後的原語」，不會直接跳到任意讀寫。
- [ ] 我的每條判斷都有依據（哪個假設 vs 哪個現實），不是只有結論。
- [ ] 我能務實評估天花板與**可行性障礙**，而不是一律樂觀寫「可 RCE」。
- [ ] 我誠實標了不確定、需要讀 source 或實測才能確認的點。

分診讓你會「看」bug。Part 3 要帶你進 V8 利用的皇冠——**TurboFan**：把型別假設烘焙成機器碼的 JIT，以及它怎麼成為最肥沃的 bug 來源。先從它的編譯管線看起。

→ [Ch 15 TurboFan 管線：從 bytecode 到機器碼](./15-turbofan-pipeline.md)

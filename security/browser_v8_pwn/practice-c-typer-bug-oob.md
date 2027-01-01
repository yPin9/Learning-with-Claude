# 練習 C — 讀懂一個 typer bug：從規則到越界

> **目標**：把 Ch 15–19 的 JIT 機制變成「能自己判讀」的能力。你要（在自有的受控環境、刻意選用的舊版 d8 上）**對照一個真實 typer bug 的公開 writeup，逐環節確認它為什麼成立**——找出被漏寫的 typer 規則、用 `--trace-turbo` 觀察 CheckBounds 被消除、理解 hardening 怎麼改變天花板。這個練習練的是**判讀與驗證**，不是打造武器。

## 背景與動機

漏洞研究最值錢、也最難速成的能力，是**自己判讀一個 JIT bug 到底成不成立、能走多遠**——而不是照抄別人的 exploit。照抄學不到判斷力；真正的功夫在「我能指著 typer 的那條規則說『它這裡漏了 `-0`，所以下游的 CheckBounds 消除是不安全的』」。

這個練習刻意**不要你寫武器化的任意讀寫**。它要你做研究者拿到一個公開 bug 後的**理解工序**：定位錯誤的規則、用工具看優化後的機器碼少了什麼、親眼確認「範圍算窄 → 刪檢查」這條因果、並評估在你手上這個版本的 V8 它的天花板在哪。做完這套，你讀任何 typer bug writeup 都能分辨「作者哪步是真的、哪步我得自己驗」。

> **環境與合法性**：全部在**你自己擁有、自己 build** 的 debug d8 上做，刻意選一個**已知含該 bug 的舊版**（學習用途）。不針對任何線上服務或他人系統。這是標準的漏洞研究學習做法（和 CTF、廠商 security research 同性質）。

## 任務規格

交付物：一份 `TYPER-BUG-NOTES.md`，對一個你選定的、**文件齊全的公開 V8 typer bug**（建議就用 Ch 19 的 `Math.expm1` bug，abiondo 的 writeup 最完整），回答以下每一項，且每一項都要有**你自己的驗證依據**（讀到的 source 行、跑出的 trace、或明確標註「此項僅據 writeup、我未能親驗」）：

```
1. 錯誤的規則：在 operation-typer.cc（或對應檔）裡，哪個運算的 range 規則漏了哪個邊界輸出？
   貼出你讀到的規則片段，說明它宣稱的 range 和該運算真實語意（對照 spec）的差距。
2. 版本定位：你的 d8 是哪個 commit/tag？它在 CheckBounds hardening 之前還是之後？怎麼確認的？
3. 觸發三拍：寫出你的 warm-up→優化→背叛 的最小觸發，說明每一拍在做什麼。
4. 優化後少了什麼：用 --trace-turbo（+ Turbolizer）或 --trace-opt，指出 CheckBounds 節點在哪個 pass 後消失，附上你觀察到的證據（或標未能驗）。
5. 因果確認：解釋「typer 的錯誤 range」如何具體導致「這個 CheckBounds 被判定可消除」。
6. 天花板：在你這個版本，觸發後得到的是 crash 還是可控越界？若是 hardening 後只 crash，說明 hardening 在哪一步擋住，以及公開 writeup 用什麼思路繞過（不要求你實作繞過）。
```

限制：
- **不要求、也不鼓勵**你把它做成完整的任意讀寫或 RCE。練習止於「理解 + 驗證因果 + 評估天花板」。
- 每一項分清「我親自驗證的」和「我只讀到、沒驗的」。這正是研究誠實的核心。
- 至少 3 項要有你自己的一手證據（讀 source / 跑 trace），不能整份都轉述 writeup。

## 期望輸出範例（片段示意）

```
2. 版本定位
   d8 build：tag 6.x.xxx（git describe 輸出），commit <hash>
   hardening：此版在 CheckBounds hardening 之前（確認方式：在 simplified-lowering.cc
   搜 "AbortOnOutOfBounds"/dynamic check 未見對應邏輯；且 writeup 聲稱該版可達 OOB）
   → 預期觸發後可得可控越界，而非僅 crash   [source 讀取 + writeup 交叉，部分親驗]

4. 優化後少了什麼
   d8 --allow-natives-syntax --trace-turbo trigger.js 產出 .cfg/.json
   Turbolizer 載入後，在 "simplified lowering" pass 前有 CheckBounds 節點 #NN，
   該 pass 後消失 → 證實 bounds check 被消除        [親驗]
```

## 如果你卡住了

1. **找不到那條規則**：從 Ch 19 延伸閱讀的 writeup 找到函式名（如 `Math.expm1`），在 V8 source 搜該運算在 `operation-typer.cc` 的 typer 函式；對照該運算的 ECMAScript 定義看 range 有沒有涵蓋 `-0`/`NaN` 等。
2. **`--trace-turbo` 輸出看不懂**：它產的是給 Turbolizer 看的檔，不是純文字。先把 Turbolizer 跑起來（V8 附），用它逐 pass 看圖。只想要純文字線索可先用 `--trace-opt`/`--trace-deopt` 確認函式真的被優化了。
3. **CheckBounds 沒消失**：很可能 warm-up 不夠（沒進 TurboFan）或你的 index 運算沒讓 typer 推出可消除的 range。先確認 `%GetOptimizationStatus` 顯示已 TurboFan 優化（Ch 15）。
4. **分不清 hardening 前後**：查你的 commit 日期對照 hardening 引入時間（約 2019），或在 source 找 CheckBounds 的 abort/dynamic-check lowering 是否存在。Ch 18 進階段有線索。
5. **觸發只 crash**：如果是 hardening 後的版本，這是**預期**的——hardening 把越界夾住/trap 了。把這個觀察寫進第 6 項，它本身就是正確答案的一部分。

## 實作步驟建議

### Step 1：選 bug + build 對應版本
選 `Math.expm1`（或等級的公開 typer bug），build 一個已知含它的 debug d8（Ch 0）。記下 commit/tag。

### Step 2：定位錯誤規則
在 `operation-typer.cc` 讀該運算的 typer 規則，對照 spec 真實語意，寫出 range 差距（交付物第 1 項）。

### Step 3：寫最小觸發、確認被優化
寫 warm-up + 觸發，用 `%GetOptimizationStatus` / `--trace-opt` 確認進了 TurboFan（第 3 項）。

### Step 4：觀察 CheckBounds 消除
`--trace-turbo` + Turbolizer，逐 pass 找 CheckBounds 消失點（第 4 項）。

### Step 5：確認因果 + 評估天花板
把「錯誤 range → 判定可消除」的因果寫清楚（第 5 項）；觸發後觀察 crash vs 可控越界，判定 hardening 狀態與天花板（第 6 項）。

## 參考判讀

**自己把六項都查過再看**——這份練習的價值在你親手讀 source、跑 trace。

<details>
<summary>點開參考判讀（以 Math.expm1 為例，示意）</summary>

```
1. 錯誤規則（示意）
   operation-typer.cc 中 Math.expm1 的 typer 規則回傳一個不含 MinusZero bit 的
   Number 型別（宣稱回傳 ≥ 0 的 PlainNumber），但 ECMAScript 要求
   expm1(-0) === -0。→ range 漏了 -0 這個真實輸出。
   （patch 的修補即是在該規則的回傳型別 union 進 MinusZero。）

2. 版本定位
   選 hardening 前的 6.x 版（2018）。確認：source 中 CheckBounds 的 lowering
   尚無無條件夾制/trap；abiondo writeup 以此版達成 OOB。→ 可達可控越界。

3. 觸發三拍（概念，見 Ch 19）
   warm-up：餵正常輸入數千次，讓 TurboFan 相信 expm1 這裡回傳的型別。
   優化：%OptimizeFunctionOnNextCall。
   背叛：餵 -0，真實回傳 -0 超出 typer 保證 → 放大成被低估的 index → 越界。

4. 優化後少了什麼
   --trace-turbo + Turbolizer：目標存取的 CheckBounds 節點在 simplified-lowering
   後消失（因 typer 給的 range 讓它被判為冗餘）。親驗方式：對照「正常版（規則正確）」
   同一程式，CheckBounds 應仍在——兩相對照確認是這條規則造成的消除。

5. 因果
   typer 說 index ∈ 某不含真實值的窄範圍 → bounds-check elimination 證明
   「index < length 恆成立」→ 刪 CheckBounds（無 deopt）→ 餵 -0 使真實 index
   超出該範圍 → 刪了檢查的機器碼直接越界。

6. 天花板
   hardening 前：可控越界（可接 Part 4 原語，但本練習不做）。
   hardening 後（對照新版 d8 再跑一次）：index 被底層夾制/trap，多半僅 crash；
   writeup 的繞法是「讓 bug 影響 length 計算而非直接 index」——理解即可，不要求實作。
```

**判讀說明**：這份練習的「答案」不是一段 exploit，是**六條有證據的判斷**。第 4 項的「和正確版對照」是最有教學價值的動作——你會親眼看到「同一程式，規則錯的版本少了一個 CheckBounds」，那一刻你真正理解了 typer 是正確性契約。

</details>

## 測試用例

驗證你的判讀品質（對照參考）：

| 檢查項 | 你該能回答 |
|---|---|
| 錯誤規則定位 | 指出具體運算與漏掉的邊界輸出，附 source 片段 |
| 版本/hardening | 明確說出你的 d8 在 hardening 前還後，及確認方式 |
| CheckBounds 消除 | 有 trace 證據指出它在哪個 pass 消失 |
| 因果 | 能把「錯誤 range → 判定可消除」講成一句不含跳步的話 |
| 天花板 | crash 還是可控越界，與版本一致，不樂觀誇大 |

## 延伸挑戰（加分）

- **對照正確版**：在修補後的 d8 跑同一觸發，確認 CheckBounds **沒**被消除（或被 hardening 擋），用兩版對照證明是這條規則造成的。
- **自己找第二個**：用 Ch 19 的方法，在 `operation-typer.cc` 挑另一個運算，對照它在 `-0`/`NaN`/`Infinity` 的真實語意，判斷它的 range 規則有沒有漏邊界（不必是真 bug，練的是判讀）。
- **hardening 考古**：用 git log 找到 CheckBounds hardening 引入的 commit，讀它的 message 與 diff，寫一段「這個 commit 如何讓整類 typer bug 從任意 OOB 降級到 crash」。
- **寫一張 typer-bug 判讀 checklist**：把你這次的六項工序抽象成一張可重用清單，貼進筆記開頭。

## 自我檢核

- [ ] 我能指著一條真實的 typer 規則，說出它漏了哪個邊界、為什麼那是 bug。
- [ ] 我用自己的 trace 證據（不是轉述）確認了 CheckBounds 被消除。
- [ ] 我能把「錯誤 range → 刪檢查 → 越界」講成一條不跳步的因果鏈。
- [ ] 我清楚我的 d8 在 hardening 前還後，並據此誠實評估天花板（沒有把 crash 說成可利用）。
- [ ] 我分清了「親自驗證的」和「只讀到 writeup 的」，沒有把後者當成自己的結論。

你已經會**判讀**一個 JIT bug 到越界為止。Part 4 要把「一個越界/型別混淆」系統性地**放大**成穩定的任意讀寫——從兩個最基本的原語 addrof 與 fakeobj 開始。

→ [Ch 23 addrof 與 fakeobj：兩個基本原語](./23-addrof-fakeobj.md)

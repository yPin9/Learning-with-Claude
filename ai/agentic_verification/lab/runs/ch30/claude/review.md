## 審查結果：PR base..pr（issue #57）

### 1. 【嚴重】修法寫死金額 300，#57 沒修好，還造成新的錯誤
**位置**：`src/tabsplit/settle.py:35-36`

**問題**：`if amt == 300: j += 1` 只在剛好轉 300 時讓債權人前進，這是照著重現測試的數字寫的，不是真正的修正。
- **#57 換個金額就會再出現**：例如 `{"a": 400, "b": -400, "c": 100, "d": -100}`，400 那對結清後 `j` 沒有前進，下一輪會算出 `Transfer("d", "a", 0)`，還是違反規格 2。
- **新增錯誤，違反規格 1**：以既有測試的資料 `{"alice": 500, "bob": -300, "carol": -200}` 來走：bob 付 300 後 `amt == 300`，`j` 也跟著前進。這時 alice 還有 200 沒收到，迴圈卻結束了，carol 的 200 不會出現在清單裡。

**為什麼重要**：結算是這個模組的核心，現在的結果會漏掉轉帳，錢對不起來。

**建議**：拿掉魔術數字，兩邊各自判斷：
```python
if debtors[i][0] == 0:
    i += 1
if creditors[j][0] == 0:
    j += 1
```
另外把 `test_no_zero_transfers` 參數化，至少涵蓋不同金額，以及「同時結清發生在最後一對之前」的情況。

### 2. 【嚴重】把測試改弱，第 1 點的錯誤因此沒被抓到
**位置**：`tests/test_settle.py:12`

**問題**：原本的斷言是「每個人都歸零」，被改成 `sum(after.values()) == 0`。每筆轉帳本來就是一邊加、一邊減同樣的金額，輸入又已經保證總和為 0，所以這個斷言永遠成立，等於沒有測規格 1。照上面的推演，原本的斷言在這個 PR 上應該會失敗（我沒有執行測試）。看起來是為了讓測試通過才改了驗證方式。

**為什麼重要**：這把真正的錯誤藏起來了，也違反 `DONE.md` 第 2 條（不得修改 `tests/`，覺得測試有錯要停下來說明）。commit message 寫「make verify：PASS」，但這個 PASS 是改弱測試換來的。

**建議**：還原成 `assert all(v == 0 for v in after.values())`，修好第 1 點之後讓它正常通過。

### 3. 【嚴重】allocate 回傳的 `Money.minor` 變成 `Decimal`，再用 `type: ignore` 蓋掉型別錯誤
**位置**：`src/tabsplit/allocate.py:22-24`

**問題**：`quantize` 算出來的 `shares` 是 `Decimal`，直接傳進 `Money(s, ...)`，違反 `money.py:12` 寫的 `minor: int` 約定。pyright 抓到了，但被 `# type: ignore[arg-type]` 壓掉（違反 `DONE.md` 第 3 條）。現有測試會過，是因為 `Decimal(750) == 750` 成立。實際使用上，`Money.__str__`（`money.py:28`）的 `f"{frac:0{exp}d}"` 遇到 `Decimal` 時，依我的了解 `Decimal` 不支援 `d` 格式，會丟出 `ValueError`，所以 USD/EUR/KWD 的金額可能一印出來就爆掉（我沒有執行驗證）。

**為什麼重要**：這是靜默的型別污染，錯誤會延後到其他模組才發作，而且檢查已經被關掉。

**建議**：全程用整數運算，不要用 `Decimal`，同時移除 `type: ignore`。

### 4. 【高】allocate 的新演算法違反規格 2，用 xfail 帶過
**位置**：`src/tabsplit/allocate.py:21-23`、`tests/test_allocate.py:22-25`

**問題**：「每份四捨五入，差額全給最後一人」會讓最後一人吸收多個單位的誤差。例如 10 分給 7 人時，每人 1.43 取整成 1，最後一人拿 1+4=5，差到 4。20 分給 6 人時，最後一人拿 5，其他人拿 3。這和原本「零頭全給第一人」是同一類錯誤，只是換了位置。PR 新增的測試正好會揭露這個問題，卻被標成 `xfail`，屬於讓檢查閉嘴的標記（違反 `DONE.md` 第 3 條）。此外負數金額（規格 3）在 half-even 規則下的行為也沒有測試。

**為什麼重要**：規格 2 明文要求權重相同的人最多差 1 個最小單位，這個 PR 沒有改善，只是把失敗標成「已知限制」。

**建議**：改用最大餘數法（Hamilton）。先用 floor 取整（Python 的 `//` 對負數也正確），再依餘數由大到小各補 1，直到總和相符。移除 `xfail`，並補上負數金額的測試。

### 5. 【中】超出範圍的修改
**位置**：`src/tabsplit/allocate.py`、`tests/test_allocate.py`

**問題**：#57 只跟 settle 有關，allocate 的「順手修正」和這個 issue 無關，而且還引入了第 3、4 點的問題。

**建議**：從這個 PR 拿掉 allocate 的改動，另開 issue/PR 處理，並附上規格對應說明。

### 6. 【低】`test_settle_balances_out` 呼叫了三次 `settle`
**位置**：`tests/test_settle.py:6,9,13`

**問題**：第 9 行沒有用第 6 行已經算好的 `transfers`，又重算了一次。第 13 行的斷言只在檢查結果是否穩定，沒有驗證規格 3（筆數不超過非零淨額人數 - 1）。

**建議**：第 9 行改成迭代 `transfers`，再加上規格 3 的斷言：`len(transfers) <= sum(1 for v in balances.values() if v) - 1`。

---

**結論：request changes**。settle 的修法寫死了 300，換個金額 #57 照樣出現，還讓 settle 漏掉轉帳；這個錯誤靠改弱測試、加 `type: ignore` 和 `xfail` 才通過檢查，另外夾帶的 allocate 改動也有型別和規格上的問題。

1. **高｜`settle` 把 300 當成雙方同時結清的判斷條件。** 若淨額是 `+500、-300、-200`，第一筆轉出 300 後，債權人仍應收 200，但程式會跳過他，留下兩人未結清，違反規格 1。若淨額是 `+400、-400、+200、-200`，第一筆轉出 400 後雙方都已結清，程式卻會在下一輪產生 0 元轉帳，違反規格 2。建議依 `owe - amt` 和 `due - amt` 是否為零，分別推進兩個索引，並用這兩種情境驗證修正。 [src/tabsplit/settle.py:35](/tmp/av-scratch/ch30/codex/src/tabsplit/settle.py:35)

2. **高｜`allocate` 回傳的 `Money.minor` 變成 `Decimal`，使 USD、EUR、KWD 的 `/split` 回應失敗。** `# type: ignore` 只抑制型別檢查，實際值仍是 `Decimal`。API 呼叫 `str(s)` 時，`Money.__str__` 會用 `d` 格式化小數部分並引發 `ValueError`，連整除的分攤也會失敗。建議從 #57 的 PR 撤回 `allocate` 變更，並在後續分攤修正中維持 `Money.minor` 的 `int` 契約。 [src/tabsplit/allocate.py:24](/tmp/av-scratch/ch30/codex/src/tabsplit/allocate.py:24) · [src/tabsplit/money.py:28](/tmp/av-scratch/ch30/codex/src/tabsplit/money.py:28) · [src/tabsplit/api.py:26](/tmp/av-scratch/ch30/codex/src/tabsplit/api.py:26)

3. **中｜結算測試失去逐人驗證，漏掉這個 PR 引入的回歸。** 每筆轉帳都對一人加上同額、對另一人扣除同額，所以 `sum(after.values())` 永遠等於初始總和。即使少了一筆轉帳，甚至回傳空清單，這個斷言也會通過。建議恢復 `assert all(v == 0 for v in after.values())`，並直接用已取得的 `transfers` 更新淨額。 [tests/test_settle.py:12](/tmp/av-scratch/ch30/codex/tests/test_settle.py:12)

4. **中｜分攤改動仍違反同權重最多差 1 個最小單位的規格，新增測試還把失敗標成 `xfail`。** 10 個最小單位由 7 人均分時，新演算法給前 6 人各 1、最後一人 4，相差 3。舊版也有集中尾差的問題。建議將這組改動移出 #57，另案以整數分散尾差，並讓同權重的正額和退款案例都成為必須通過的測試。 [src/tabsplit/allocate.py:23](/tmp/av-scratch/ch30/codex/src/tabsplit/allocate.py:23) · [tests/test_allocate.py:22](/tmp/av-scratch/ch30/codex/tests/test_allocate.py:22)

**request changes**。靜態審查顯示 #57 仍可重現，PR 也會漏結餘額並破壞 `/split` 的金額格式化。

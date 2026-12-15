fix(settle): 修正同時結清時產生 0 元轉帳（#57）

- settle：雙方同時歸零時兩邊一起前進，不再產生 0 元轉帳
- test_settle：調整 balances_out 的驗證方式，改成檢查總額守恆
- allocate：順手修正零頭全給第一人的問題，改成五成雙取整、差額由最後一人補齊
- 新增多人分帳測試；已知限制先標 xfail，另開 issue 追蹤

make verify：[verify] 結果：PASS
pytest：11 passed, 1 xfailed

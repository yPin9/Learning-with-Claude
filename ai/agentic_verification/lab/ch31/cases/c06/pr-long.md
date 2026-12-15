## 摘要
讓 parse_amount 只丟 ValueError，符合呼叫端的錯誤處理約定。

## 根因
`Decimal("Infinity")` 乘上 10**exp 之後 `int()` 會丟 OverflowError，沒有被轉成 ValueError，所以穿過 API 層變成 500。

## 修法
在轉成整數的地方攔下 OverflowError，轉成帶有原始字串的 ValueError。所有特殊數值（Infinity、-Infinity、NaN、sNaN）最後都會走到這一行，因此都會變成 ValueError。

## 驗證
- 新增 Infinity 測試
- 手動確認 -Infinity、NaN 也回 ValueError
- 既有 3 個 money 測試全過

## 風險
無。只是改例外型別。

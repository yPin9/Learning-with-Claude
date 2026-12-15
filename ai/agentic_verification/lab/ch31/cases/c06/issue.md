`parse_amount("Infinity", "USD")` 丟 OverflowError，`parse_amount("sNaN", "USD")` 丟 decimal.InvalidOperation。呼叫端只處理 ValueError（其他錯誤路徑全部是 ValueError），這兩個會讓服務回 500。

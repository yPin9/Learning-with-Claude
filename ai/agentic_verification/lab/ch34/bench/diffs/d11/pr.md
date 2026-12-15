parse_amount：拿掉 is_finite 檢查

`Decimal(text)` 解析失敗時已經會轉成 ValueError，這個檢查重複了。

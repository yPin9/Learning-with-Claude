parse_amount：移除重複的整數檢查

`Money(int(scaled))` 本來就會轉成整數，前面再檢查一次是多餘的；預設的 Decimal context 對金額已經夠用，拿掉自訂 context。

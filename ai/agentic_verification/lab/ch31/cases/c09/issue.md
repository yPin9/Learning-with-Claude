同幣別時 convert 回傳 int 而不是 Money，還用 `# type: ignore` 把型別檢查器的警告蓋掉：`convert(Money(5, "USD"), "USD", Decimal(1))` 回傳 `5`。

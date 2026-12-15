convert 算錯：`convert(Money(100, "USD"), "EUR", Decimal("0.29"))` 得到 28 cents（應為 29）；`convert(Money(1, "USD"), "JPY", Decimal("150"))` 得到 1 円（1.5 円依規格應捨入成 2）。

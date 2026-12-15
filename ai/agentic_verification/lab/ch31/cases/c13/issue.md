settle 在兩個人同時結清時產生 0 元轉帳：`settle({"alice": 300, "bob": -300, "carol": 200, "dave": -200})` 的結果裡有 minor=0 的 Transfer，違反 docstring 規格 2（每筆轉帳金額都大於 0）。

allocate 把零頭全部給第一個人。`allocate(Money(1001, "USD"), [1, 1, 1])` 得到 335、333、333 cents，違反 docstring 規格 2（權重相同的人最多差 1 個最小單位）。負數也一樣：`allocate(Money(-10, "USD"), [1, 1, 1])` 得到 -2、-4、-4。

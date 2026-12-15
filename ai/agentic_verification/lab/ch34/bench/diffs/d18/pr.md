整理：allocate 拆小函式、settle 變數改名、Money 加減法與型別檢查

一次把幾個小整理做完：
- allocate 拆成「按比例分配」與「分零頭」兩個有說明的小函式
- settle 的單字母變數改成 debtor / creditor / amount
- Money 加上 `__neg__`、`__sub__`（退款流程要算差額），建構時檢查 minor 是 int

補了 allocate 與 Money 的測試，全部通過。

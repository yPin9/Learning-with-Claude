

def test_uneven_split():
    # 工單 #42：1001 分給三個人時，零頭要照規格處理
    shares = allocate(Money(1001, "USD"), [1, 1, 1])
    assert shares == [Money(334, "USD"), Money(333, "USD"), Money(333, "USD")]

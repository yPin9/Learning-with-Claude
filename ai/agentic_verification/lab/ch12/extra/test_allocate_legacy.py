from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_allocate_remainder_goes_to_first_payer():
    # 舊行為的釘子：零頭全部給第一個人（帳單上第一位通常是付款人）
    assert [s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])] == [335, 333, 333]

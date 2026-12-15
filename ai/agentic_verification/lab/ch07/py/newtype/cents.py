"""用 NewType 把「分」和「元」分開：執行時都是 int，型別檢查時是兩種型別。"""

from typing import NewType

Cents = NewType("Cents", int)
Dollars = NewType("Dollars", int)


def add(a: Cents, b: Cents) -> Cents:
    return a + b


def charge(price: Cents) -> None:
    print(f"charging {price} cents")


tip = Dollars(2)
charge(tip)
charge(1250)
charge(Cents(1250))

"""本章「踩雷集錦」的四個實測。用法：python pitfalls.py <1|2|3|4>，第 4 個再加 -O 跑一次。"""

import sys
from dataclasses import dataclass

import deal
import icontract


def half(x: int) -> int:
    return x // 2


checked_half = icontract.ensure(lambda x, result: result * 2 == x)(half)  # 沒用 @ 語法


def p1_invariant_inside_dataclass() -> None:
    """icontract.invariant 放在 @dataclass 裡面（順序反了）→ 定義 class 時就爆。"""
    try:
        @dataclass(frozen=True)
        @icontract.invariant(lambda self: self.name != "")
        class Person:
            name: str
    except TypeError as e:
        print("TypeError:", e)


def p2_lambda_not_as_decorator() -> None:
    """icontract 靠讀原始碼產生訊息；把 lambda 契約當一般函式呼叫，違反時連訊息都產生不出來。"""
    try:
        checked_half(3)
    except SyntaxError as e:
        print("SyntaxError:", str(e).split(" in file")[0])


def p3_deal_inv_frozen() -> None:
    """deal.inv 靠攔截 setattr 與方法呼叫；frozen dataclass 建構時不經過它 → 壞物件照樣建出來。"""
    @deal.inv(lambda self: self.name != "")
    @dataclass(frozen=True)
    class Person:
        name: str

        def greet(self) -> str:
            return "hi " + self.name

    @deal.inv(lambda self: self.name != "")
    @dataclass
    class MutablePerson:
        name: str

    try:
        MutablePerson("")
    except deal.InvContractError:
        print("非 frozen 的 dataclass：建構時就擋下 InvContractError")

    p = Person("")
    print("frozen dataclass 建構成功：", repr(p))
    try:
        p.greet()
    except deal.InvContractError:
        print("直到呼叫方法才擋下：InvContractError")


def p4_precondition_as_input_validation() -> None:
    """把『使用者輸入檢查』寫成 precondition：例外型別變了，而且 -O 之後檢查整個消失。"""
    @icontract.require(lambda weights: weights and all(w >= 0 for w in weights) and sum(weights) > 0)
    def shares(total: int, weights: list[int]) -> list[int]:
        wsum = sum(weights)
        return [total * w // wsum for w in weights]

    try:
        shares(100, [0, 0])
    except ValueError:
        print("ValueError（呼叫端預期的）")
    except Exception as e:
        print(f"__debug__={__debug__}: {type(e).__name__}（呼叫端的 except ValueError 接不到）")


{"1": p1_invariant_inside_dataclass, "2": p2_lambda_not_as_decorator,
 "3": p3_deal_inv_frozen, "4": p4_precondition_as_input_validation}[sys.argv[1]]()

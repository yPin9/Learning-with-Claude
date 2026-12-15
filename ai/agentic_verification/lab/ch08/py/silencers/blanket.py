"""不帶錯誤碼的兩種行內消音。"""

from money import Money


def blanket_type_ignore(m: Money) -> Money:
    return m.minor  # type: ignore


def blanket_pyright_ignore(m: Money) -> Money:
    return m.minor  # pyright: ignore

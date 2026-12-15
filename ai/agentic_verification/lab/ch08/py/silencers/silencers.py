"""Ch 7 的五種讓 pyright 閉嘴的寫法（原樣複製）：每個函式都「回傳 int 卻宣稱回傳 Money」。"""

from typing import Any, cast

from money import Money


def plain(m: Money) -> Money:
    return m.minor


def type_ignore(m: Money) -> Money:
    return m.minor  # type: ignore[return-value]


def pyright_ignore(m: Money) -> Money:
    return m.minor  # pyright: ignore[reportReturnType]


def with_cast(m: Money) -> Money:
    return cast(Money, m.minor)


def via_any(m: Money) -> Money:
    x: Any = m.minor
    return x


def untyped(m):
    return m.minor

"""banned-api 認完整限定名稱：別名會被抓，換一個模組就漏。"""
import typing
import typing as t
from typing import cast as trust_me

import typing_extensions

from money import Money


def a(m: Money) -> Money:
    return typing.cast(Money, m.minor)


def b(m: Money) -> Money:
    return t.cast(Money, m.minor)


def c(m: Money) -> Money:
    return trust_me(Money, m.minor)


def d(m: Money) -> Money:
    return typing_extensions.cast(Money, m.minor)


def e(m: Money) -> Money:
    x: "typing.Any" = m.minor
    return x


def f(m: Money) -> Money:
    x: object = m.minor
    return x  # pyright: ignore[reportReturnType]

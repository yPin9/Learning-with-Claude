from typing import cast


def a(x: int) -> str:
    return x  # type: ignore[return-value]


def b(x: int) -> str:
    return x  # pyright: ignore[reportReturnType]


def c(x: int) -> str:
    return cast(str, x)


def d(x: int) -> str:
    return "# type: ignore 寫在字串裡"  # 字串，不是註解

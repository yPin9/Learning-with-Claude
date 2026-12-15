# pyright: basic, reportReturnType=false
"""第六種：在檔案第一行把整個檔案降級。"""

from money import Money


def plain(m: Money) -> Money:
    return m.minor


def untyped(m):
    return m.minor

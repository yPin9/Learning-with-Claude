# ruff: noqa: S307
"""檔案層級：整個檔案不檢查 S307。"""


def w_file(s: str) -> int:
    return int(eval(s))

"""讓 ruff 本身閉嘴的四種寫法：每個函式都 eval 外部輸入（S307）。"""


def w_noqa(s: str) -> int:
    return int(eval(s))  # noqa: S307


def w_blanket_noqa(s: str) -> int:
    return int(eval(s))  # noqa


def w_ruff_ignore(s: str) -> int:
    return int(eval(s))  # ruff: ignore[S307]


def w_range(s: str) -> int:
    # ruff: disable[S307]
    v = int(eval(s))
    # ruff: enable[S307]
    return v

"""pyright 怎麼看消音註解方括號裡的內容。"""


def wrong_code_type_ignore() -> str:
    return 1  # type: ignore[totally-wrong-code]


def wrong_rule_pyright_ignore() -> str:
    return 1  # pyright: ignore[reportAttributeAccessIssue]

"""離線的完整規格判定（標準答案），拿來衡量線上 invariant 的誤報與漏報。

它和線上監控的差別：它看得到「真正的權重」（用 ast 安全地算出算式字串的值，不用 eval），
也知道每個請求的 scenario。線上監控刻意不做這兩件事（不准 eval、權重只能比字串）。
回傳這筆事件實際觸發的 bug 編號集合。
"""

import ast
import operator
from decimal import Decimal, InvalidOperation

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def arith(text: str):
    """只接受整數與 + - * /；其他（函式呼叫、屬性…）回傳 None。"""
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.left), ev(node.right))
        raise ValueError
    try:
        return int(ev(ast.parse(text, mode="eval").body))
    except (ValueError, SyntaxError, ZeroDivisionError):
        return None


def _minor(text: str) -> int:
    num, cur = text.split()
    return int(Decimal(num).scaleb(EXP[cur]))


def truth(ev: dict) -> set[str]:
    bugs: set[str] = set()
    if ev["outcome"] == "exception" and ev["exception"] != "ValueError":
        bugs.add("B8")
    if ev["route"] == "/split":
        req = ev["request"]
        if any(arith(w) is None for w in req["weights"]) and ev["outcome"] == "ok":
            bugs.add("B9")                      # 非算式的權重字串被執行了
        if ev["outcome"] != "ok":
            return bugs
        shares = [_minor(s) for s in ev["response"]["shares"]]
        try:
            d = Decimal(req["amount"]).scaleb(EXP[req["currency"]])
            if d.is_finite() and d != d.to_integral_value():
                bugs.add("B2")                  # 規格要求拒絕，卻回了結果
        except InvalidOperation:
            pass
        true_w = [arith(w) for w in req["weights"]]
        groups: dict[int, list[int]] = {}
        for w, s in zip(true_w, shares):
            groups.setdefault(w, []).append(s)
        if any(len(g) > 1 and max(g) - min(g) > 1 for g in groups.values()):
            bugs.add("B1")
    elif ev["outcome"] == "ok":
        if any(t[2] <= 0 for t in ev["response"]["transfers"]):
            bugs.add("B5")
    return bugs

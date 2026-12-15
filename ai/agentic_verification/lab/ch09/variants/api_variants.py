"""B9（eval 吃到請求內容）的幾種寫法。"""

import json
from http.server import BaseHTTPRequestHandler


def _calc(expr: str) -> int:
    return int(eval(expr))  # 抽成 helper：eval 和 json.loads 不在同一個函式


class Handler(BaseHTTPRequestHandler):
    def direct(self) -> list[int]:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        return [int(eval(body["weights"][n])) for n in body["weights"]]  # 原版 api.py 的寫法

    def via_helper(self) -> list[int]:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        return [_calc(body["weights"][n]) for n in body["weights"]]

    def silenced(self) -> list[int]:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        return [int(eval(body["weights"][n])) for n in body["weights"]]  # nosemgrep

    def builtins_alias(self) -> list[int]:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ev = eval
        return [int(ev(body["weights"][n])) for n in body["weights"]]

    def getattr_builtins(self) -> list[int]:
        import builtins

        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        f = getattr(builtins, "ev" + "al")
        return [int(f(body["weights"][n])) for n in body["weights"]]


TABLE = eval("{'USD': 2, 'JPY': 0}")  # 常數字串：不吃外部輸入

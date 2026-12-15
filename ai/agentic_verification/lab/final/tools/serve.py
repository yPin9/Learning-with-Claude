"""第 6 關用的服務包裝：把某一份 tabsplit 的 src 包成 HTTP 服務（標準函式庫，和 tabsplit 的 api.py 同一種寫法）。

POST /settle  {"base": "USD", "rates": {"JPY": "0.0067"}, "prefs": {"bob": "EUR"},
               "expenses": ["alice paid 30.00 USD for alice,bob,carol", ...]}
回應 200：{"payments": [[src, dst, amount, [pay, 幣別], [receive, 幣別]], ...]}（金額都是最小單位整數）
     400：{"error": "..."}（ValueError：輸入不合法，或舊版不支援多幣別）
     500：{"error": "<例外型別>"}（其他例外：程式錯了）

--mode old：線上現在跑的 v1。v1 沒有 ledger 模組，「結算」是 parse_line + allocate + settle 的老流程，
            只支援單一幣別：有任何支出或 prefs 不是 base 就回 400。
--mode new：候選版的 tabsplit.ledger.settle_ledger。
用法：python serve.py --src <tabsplit 的 src 資料夾> --port P --mode old|new
"""

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def old_settle(body: dict) -> list:
    from tabsplit.allocate import allocate  # noqa: PLC0415  src 由 --src 決定，啟動後才 import
    from tabsplit.parse import parse_line  # noqa: PLC0415
    from tabsplit.settle import settle  # noqa: PLC0415

    base = body["base"]
    exps = [parse_line(line) for line in body["expenses"]]
    if any(e.amount.currency != base for e in exps) or any(c != base for c in body.get("prefs", {}).values()):
        raise ValueError("multi-currency ledgers are not supported")
    bal: dict[str, int] = {}
    for e in exps:
        names = list(e.weights)
        bal[e.payer] = bal.get(e.payer, 0) + e.amount.minor
        for n, s in zip(names, allocate(e.amount, [e.weights[n] for n in names])):
            bal[n] = bal.get(n, 0) - s.minor
    return [[t.src, t.dst, t.minor, [t.minor, base], [t.minor, base]] for t in settle(bal)]


def new_settle(body: dict) -> list:
    from tabsplit.ledger import settle_ledger  # noqa: PLC0415
    from tabsplit.parse import parse_line  # noqa: PLC0415

    try:
        rates = {k: Decimal(v) for k, v in body.get("rates", {}).items()}
    except InvalidOperation:
        raise ValueError("bad rate") from None
    pays = settle_ledger([parse_line(line) for line in body["expenses"]], body["base"], rates, body.get("prefs", {}))
    return [[p.src, p.dst, p.amount.minor, [p.pay.minor, p.pay.currency], [p.receive.minor, p.receive.currency]]
            for p in pays]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def reply(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        if self.path != "/settle":
            self.reply(404, {"error": "not found"})
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            self.reply(200, {"payments": self.server.fn(body)})
        except ValueError as e:
            self.reply(400, {"error": str(e)[:200]})
        except Exception as e:  # noqa: BLE001  任何其他例外都是程式錯誤，回 500 讓判定器算進錯誤率
            self.reply(500, {"error": type(e).__name__})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--mode", choices=["old", "new"], required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.src)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.fn = old_settle if a.mode == "old" else new_settle
    srv.serve_forever()


if __name__ == "__main__":
    main()

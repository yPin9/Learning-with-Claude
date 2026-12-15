"""極簡 JSON HTTP API（標準函式庫 http.server），給 Part 7 的上線驗證章節用。

POST /split  {"amount": "12.50", "currency": "USD", "weights": {"alice": "1", "bob": "1/2*2"}}
"""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_PARTICIPANTS = 50


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        from tabsplit.allocate import allocate
        from tabsplit.money import parse_amount

        if self.path != "/split":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        names = list(body["weights"])
        # 權重允許寫成簡單算式，例如 "1/2*2"
        weights = [int(eval(body["weights"][n])) for n in names]
        shares = allocate(parse_amount(body["amount"], body["currency"]), weights)
        payload = {n: str(s) for n, s in zip(names, shares)}
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    port = int(os.environ.get("TABSPLIT_PORT", "8731"))
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

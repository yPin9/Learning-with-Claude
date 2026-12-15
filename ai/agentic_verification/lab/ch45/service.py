"""啟動 tabsplit API 副本，外面包 invariant 監控。

  PYTHONPATH=<副本目錄>:<本目錄> TABSPLIT_PORT=8745 AV_OUT=<遙測目錄> python -u service.py [--no-monitor]

副本的程式碼一字不改。原版 API 只有 POST /split；這裡用子類別多開一條 POST /settle，
讓 settle（B5）也走得到線上路徑：{"balances": {"a": 100, "b": -100}} → {"transfers": [{"from","to","minor"}]}。
"""

import json
import os
import signal
import sys
from http.server import HTTPServer

from tabsplit.api import Handler


class AppHandler(Handler):
    def do_POST(self) -> None:
        if self.path != "/settle":
            return super().do_POST()
        from tabsplit.settle import settle

        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        transfers = settle({k: int(v) for k, v in body["balances"].items()})
        data = json.dumps({"transfers": [{"from": t.src, "to": t.dst, "minor": t.minor} for t in transfers]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args) -> None:  # 關掉 http.server 預設的存取日誌（stderr），遙測由監控層負責
        pass


def main() -> None:
    port = int(os.environ.get("TABSPLIT_PORT", "8745"))
    tel = None
    handler = AppHandler
    if "--no-monitor" not in sys.argv:
        from monitor import Telemetry, monitored

        tel = Telemetry(os.environ["AV_OUT"])
        handler = monitored(AppHandler, tel)
    # kill <PID> 送 SIGTERM；Python 預設直接結束、不跑 finally，最後一批 metrics 會遺失。改成丟 SystemExit。
    if os.environ.get("AV_DEFAULT_SIGTERM") != "1":  # =1 時保留 Python 預設行為，用來示範遺失
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    server = HTTPServer(("127.0.0.1", port), handler)
    print(f"listening on 127.0.0.1:{port} monitor={'on' if tel else 'off'}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        if tel:
            tel.shutdown()
            print("telemetry flushed", flush=True)


if __name__ == "__main__":
    main()

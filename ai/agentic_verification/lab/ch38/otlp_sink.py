"""otlp_sink.py：最小的 OTLP/HTTP 接收端（只收 http/json），把每一個 POST 的內容存成一行 JSON。

用途：讓 Claude Code 的遙測（OTEL_*_EXPORTER=otlp、OTEL_EXPORTER_OTLP_PROTOCOL=http/json）有地方送，
同時 stdout 仍然是乾淨的 stream-json。實測 console exporter 在 --output-format json/stream-json 下不輸出任何東西。
不是正式的 collector：不驗證 schema、不回 partial_success、只綁 127.0.0.1。
用法：python otlp_sink.py <port> <輸出資料夾>      收到的東西寫到 <輸出資料夾>/{traces,logs,metrics}.jsonl
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT, OUT = int(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


class Sink(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802（http.server 規定的方法名稱）
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        signal = self.path.rstrip("/").rsplit("/", 1)[-1]  # /v1/traces → traces
        ctype = self.headers.get("Content-Type", "")
        with open(OUT / f"{signal}.jsonl", "a", encoding="utf-8") as f:
            if "json" in ctype:
                f.write(json.dumps(json.loads(body), ensure_ascii=False) + "\n")
            else:  # protobuf：這支不解，只記錄收到了多少位元組
                f.write(json.dumps({"unparsed": ctype, "bytes": len(body)}) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args):  # 不要把每個請求印到 stderr
        pass


HTTPServer(("127.0.0.1", PORT), Sink).serve_forever()

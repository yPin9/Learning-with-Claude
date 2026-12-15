"""Ch 44：shadow / canary proxy。

每個請求：
  1. 讀 flag 設定（flags.py），依使用者 id（X-User 標頭）決定由哪一版「服務」這個請求（served）。
  2. mirror 開著時，同一個請求也同時送給另一版；兩邊並行，各自計時。
  3. 回給客戶端的永遠只有 served 那一版的回應；另一版的回應只寫進紀錄檔，客戶端看不到。
  4. 每個請求寫一行 JSONL：兩邊的狀態、解析後的 body、毫秒數。

「沒有回應」也是一種回應：tabsplit 的 http.server 在 handler 丟例外時直接關連線，記成 status "drop"。
用法：python proxy.py --port P --old URL --new URL --flags flags.json --log run.jsonl
"""

import argparse
import concurrent.futures as cf
import http.client
import json
import pathlib
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import flags

FLAG = "split_v2"
POOL = cf.ThreadPoolExecutor(max_workers=8)
LOCK = threading.Lock()


def call(port: int, path: str, raw: bytes) -> dict:
    t0 = time.perf_counter()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("POST", path, raw, {"Content-Type": "application/json"})
        r = conn.getresponse()
        data = r.read()
        out = {"status": r.status, "raw": data}
    except (http.client.RemoteDisconnected, ConnectionResetError):
        out = {"status": "drop", "raw": b""}
    except TimeoutError:
        out = {"status": "timeout", "raw": b""}
    finally:
        conn.close()
    out["ms"] = round((time.perf_counter() - t0) * 1000, 3)
    return out


def summarize(resp: dict) -> dict:
    body = None
    if resp["status"] == 200:
        try:
            body = json.loads(resp["raw"])
        except ValueError:
            body = {"_unparsable": resp["raw"].decode(errors="replace")}
    return {"status": resp["status"], "body": body, "ms": resp["ms"]}


class Proxy(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:  # 不要把每個請求印到 stderr
        pass

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        user = self.headers.get("X-User", "")
        cfg, why = flags.load(self.server.flags_path, FLAG)
        served = "new" if flags.use_new(cfg, FLAG, user) else "old"
        ports = {"old": self.server.old, "new": self.server.new}
        targets = ["old", "new"] if cfg["mirror"] else [served]
        futs = {side: POOL.submit(call, ports[side], self.path, raw) for side in targets}
        results = {side: f.result() for side, f in futs.items()}
        rec = {"id": self.headers.get("X-Req-Id"), "user": user, "served": served,
               "flag": {k: cfg[k] for k in ("percent", "kill", "mirror")}, "flag_status": why,
               "request": json.loads(raw)}
        rec.update({side: summarize(r) for side, r in results.items()})
        with LOCK, open(self.server.log_path, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        r = results[served]
        if r["status"] in ("drop", "timeout"):          # 上游沒回應：對客戶端是 502
            r = {"status": 502, "raw": json.dumps({"error": f"upstream {r['status']}"}).encode()}
        self.send_response(r["status"])
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(r["raw"])))
        self.send_header("X-Served-By", served)
        self.end_headers()
        self.wfile.write(r["raw"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--old", type=int, required=True)
    ap.add_argument("--new", type=int, required=True)
    ap.add_argument("--flags", type=pathlib.Path, required=True)
    ap.add_argument("--log", type=pathlib.Path, required=True)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Proxy)
    srv.old, srv.new, srv.flags_path, srv.log_path = a.old, a.new, a.flags, a.log
    srv.serve_forever()


if __name__ == "__main__":
    main()

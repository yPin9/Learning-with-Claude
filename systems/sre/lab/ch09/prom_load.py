"""真的 Prometheus：加上訂單編號、有沒有設上限、退版之後。需要 prometheus。

自己開的程序自己停；port 都由作業系統挑；資料寫在暫存目錄。
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from ch02.text import pad
from ch09.explode import PAY, RESULT, product
from srelab import metrics
from srelab.svc import get

ORDERS, LIMIT = 20_000, 500


def page(label_sets):
    r = metrics.Registry()
    h = r.histogram("order_seconds", "送出到答覆")
    for labels in label_sets:
        h.observe(0.4, **labels)
    return r.expose().encode()


class Target:
    """假的訂單服務：只會回一頁指標，內容可以換（像是上版與退版）。"""

    def __init__(self, body):
        self.body, outer = body, self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.end_headers()
                self.wfile.write(outer.body)

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.addr = f"127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


class Prom:
    def __init__(self, folder, addr):
        job = lambda name, limit: {"job_name": name, "sample_limit": limit, "static_configs": [{"targets": [addr]}]}
        cfg = {"global": {"scrape_interval": "1s", "scrape_timeout": "1s"},
               "scrape_configs": [job("沒有上限", 0), job("有上限", LIMIT)]}
        (folder / "p.yml").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        self.folder = folder
        self.start()

    def start(self):
        self.log = self.folder / "log"
        with open(self.log, "w") as f:
            self.proc = subprocess.Popen(["prometheus", f"--config.file={self.folder / 'p.yml'}", "--web.listen-address=127.0.0.1:0",
                                          f"--storage.tsdb.path={self.folder / 'data'}"], stdout=subprocess.DEVNULL, stderr=f)
        self.url = "http://" + self.wait(lambda: re.search(r'msg="Listening on".*address=(\S+)', self.log.read_text()))[1]
        self.wait(lambda: get(self.url + "/-/ready")[0] == 200)          # 重啟後要先把磁碟上的紀錄讀回來

    def stop(self):
        self.proc.terminate()
        self.proc.wait(timeout=15)

    def wait(self, ready, seconds=20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.proc.poll() is not None:
                raise RuntimeError("prometheus 自己結束了：" + self.log.read_text()[-500:])
            if got := ready():
                return got
            time.sleep(0.2)
        raise TimeoutError("等太久，沒有等到預期的狀態")

    def query(self, expr):
        """回傳數值；沒有資料回 None。"""
        code, body = get(f"{self.url}/api/v1/query?query={quote(expr)}")
        if code != 200:
            raise RuntimeError(f"查詢失敗 {code} {body[:200]}")
        r = json.loads(body)["data"]["result"]
        return float(r[0]["value"][1]) if r else None

    def rss(self):
        """作業系統看到的實際占用（MB）。"""
        r = subprocess.run(["ps", "-o", "rss=", "-p", str(self.proc.pid)], capture_output=True, text=True, check=True)
        return int(r.stdout) / 1024

    def own(self, name):
        return next(v for (n, _), v in metrics.parse(get(self.url + "/metrics")[1]).items() if n == name)


def main():
    if not shutil.which("prometheus"):
        print("沒有測：找不到 prometheus。安裝方式見 Ch 0 的「選配：Prometheus」。", file=sys.stderr)
        raise SystemExit(77)
    normal = page(product(result=RESULT, pay=PAY))
    bad = page([{"order": f"K{i:09}"} for i in range(ORDERS)])
    print(f"[真的 Prometheus] 同一個服務抓兩份：一份沒有上限，一份每次最多 {LIMIT} 筆樣本")
    print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate((
        ("時間點", 28), ("時間序列", 12), ("記憶體", 12), ("沒有上限", 12), ("有上限", 12)))))
    with tempfile.TemporaryDirectory() as d:
        t = Target(normal)
        p = Prom(Path(d), t.addr)
        try:
            def show(title):
                see = ["看得到" if p.query(f'count(order_seconds_count{{job="{j}"}})') else "看不到" for j in ("沒有上限", "有上限")]
                mem, n = p.rss(), p.own("prometheus_tsdb_head_series")
                print("  " + "".join(pad(c, w, i > 0) for i, (c, w) in enumerate(zip(
                    (title, f"約 {round(n, -1):,.0f}", f"約 {round(mem, -2):,.0f} MB", *see), (28, 12, 12, 12, 12)))))
                return n, mem

            up = lambda v: p.query('up{job="有上限"}') == v
            p.wait(lambda: up(1))
            time.sleep(3)
            a = show("平常")
            t.body = bad
            p.wait(lambda: up(0) and p.own("prometheus_tsdb_head_series") > ORDERS * 9)
            time.sleep(4)
            b = show(f"加上訂單編號（{ORDERS // 10000} 萬筆）")
            t.body = normal
            p.wait(lambda: up(1))
            time.sleep(2)
            show("退版之後")
            p.stop()
            p.start()
            p.wait(lambda: up(1))
            time.sleep(2)
            show("再把 Prometheus 重啟")
            print(f"  平均每多一條時間序列，多用約 {(b[1] - a[1]) * 1024 / (b[0] - a[0]):.0f} KB")
        finally:
            p.stop()
            t.http.shutdown()


if __name__ == "__main__":
    main()

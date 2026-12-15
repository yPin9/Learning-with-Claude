"""Invariant 監控中介層：包住任何 BaseHTTPRequestHandler，不改它的程式碼。

每個請求：
  1. 先把請求本體讀出來（之後還給被包的 handler），把 handler 的輸出導進緩衝區
  2. 呼叫原本的 do_POST；它丟例外也照樣丟（行為不變）
  3. 從「線上看得到的東西」組一筆結構化事件，跑 invariants.py 的每一條
  4. 輸出三種遙測：一行 JSON 日誌、OpenTelemetry metrics、一個 SERVER span
  5. 預設 fail-open：監控自己出錯只記數，回應原封不動送出；
     AV_FAIL_CLOSED 列出的 invariant 違反時改回 500（Ch 21 的 fail-closed）

環境變數：AV_OUT（遙測輸出目錄）、AV_FAIL_CLOSED（逗號分隔的 invariant 名稱）、AV_MONITOR_CHAOS=1（故意讓監控出錯）
"""

import io
import json
import os
import time

from opentelemetry.metrics import get_meter_provider, set_meter_provider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import ConsoleMetricExporter, InMemoryMetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.sdk.trace.id_generator import IdGenerator
from opentelemetry.trace import SpanKind, Status, StatusCode

from invariants import INVARIANTS, SKIP


class CountingIds(IdGenerator):
    """可重現的 id（第 n 個請求的 trace id 就是 n）。正式環境要用預設的隨機 id。"""

    def __init__(self) -> None:
        self.n = 0

    def generate_trace_id(self) -> int:
        self.n += 1
        return self.n

    def generate_span_id(self) -> int:
        return self.n


class Telemetry:
    def __init__(self, out_dir: str) -> None:
        os.makedirs(out_dir, exist_ok=True)
        # Resource(...) 而不是 Resource.create(...)：後者會加隨機的 service.instance.id（Ch 38 的做法）
        res = Resource({"service.name": "tabsplit-api", "service.version": os.environ.get("AV_VARIANT", "?")})
        self.log = open(os.path.join(out_dir, "events.jsonl"), "w", encoding="utf-8")
        self.span_out = open(os.path.join(out_dir, "spans.jsonl"), "w", encoding="utf-8")
        self.metric_out = open(os.path.join(out_dir, "metrics-console.json"), "w", encoding="utf-8")
        self.tp = TracerProvider(resource=res, id_generator=CountingIds())
        self.tp.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(
            out=self.span_out, formatter=lambda s: s.to_json(indent=None) + "\n")))
        self.tracer = self.tp.get_tracer("av.ch45.monitor")
        self.mem = InMemoryMetricReader()
        # 匯出間隔設很長：只在關機時匯出一次（shutdown 會強制 flush）
        console = PeriodicExportingMetricReader(ConsoleMetricExporter(out=self.metric_out), export_interval_millis=3_600_000)
        set_meter_provider(MeterProvider(resource=res, metric_readers=[self.mem, console]))
        meter = get_meter_provider().get_meter("av.ch45.monitor")
        self.duration = meter.create_histogram("http.server.request.duration", unit="s",
                                               description="HTTP 伺服器請求耗時（semconv 穩定版名稱）")
        self.checks = meter.create_counter("av.invariant.checks", unit="{check}",
                                           description="invariant 檢查次數，依結果分 pass/fail")
        self.monitor_errors = meter.create_counter("av.monitor.errors", unit="{error}",
                                                   description="監控本身出錯的次數（fail-open：不影響回應）")

    def shutdown(self) -> None:
        get_meter_provider().shutdown()  # 最後一次匯出 console metrics
        self.tp.shutdown()
        self.log.close(); self.span_out.close(); self.metric_out.close()


def _parse_http(raw: bytes):
    """從被包的 handler 寫出的位元組拆出狀態碼與 JSON 本體。沒有任何輸出（handler 丟例外）回傳 (None, None)。"""
    if not raw:
        return None, None
    head, _, body = raw.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    try:
        return status, json.loads(body) if body else None
    except ValueError:
        return status, None


def _event(route: str, body: dict, status, payload):
    """把請求與回應換成只含驗證所需欄位的事件；人名換成 p0、p1…（日誌不存使用者姓名）。"""
    if route == "/split":
        names = list(body["weights"])
        req = {"amount": body["amount"], "currency": body["currency"], "weights": [str(body["weights"][n]) for n in names]}
        resp = {"shares": [payload[n] for n in names]} if status == 200 else None
    else:
        names = list(body["balances"])
        idx = {n: i for i, n in enumerate(names)}
        req = {"balances": [body["balances"][n] for n in names]}
        resp = ({"transfers": [[idx[t["from"]], idx[t["to"]], t["minor"]] for t in payload["transfers"]]}
                if status == 200 else None)
    return req, resp


def monitored(handler_cls, tel: Telemetry):
    fail_closed = {x for x in os.environ.get("AV_FAIL_CLOSED", "").split(",") if x}
    chaos = os.environ.get("AV_MONITOR_CHAOS") == "1"

    class Monitored(handler_cls):
        def do_POST(self) -> None:
            t0 = time.perf_counter()
            route = self.path
            span = tel.tracer.start_span(f"POST {route}", kind=SpanKind.SERVER,
                                         attributes={"http.request.method": "POST", "http.route": route, "url.scheme": "http"})
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.rfile = io.BytesIO(raw)              # 還給被包的 handler，它會自己再讀一次
            real_out, buf = self.wfile, io.BytesIO()
            self.wfile = buf                          # 先攔下回應，檢查完再決定送什麼
            exc = None
            try:
                super().do_POST()
            except Exception as e:                    # 記下來，最後原樣丟回去：監控不吞掉應用程式的例外
                exc = e
            finally:
                self.wfile = real_out
            status, payload = _parse_http(buf.getvalue())
            ev = {"request_id": self.headers.get("X-Request-Id", ""), "route": route,
                  "trace_id": f"{span.get_span_context().trace_id:032x}", "span_id": f"{span.get_span_context().span_id:016x}",
                  "outcome": "exception" if exc else "ok", "status": status,
                  "exception": type(exc).__name__ if exc else None,
                  "checks": {}, "violations": {}, "monitor_error": None}
            try:                                      # ---- fail-open 區：這裡出任何錯都不能影響回應 ----
                ev["request"], ev["response"] = _event(route, json.loads(raw), status, payload)
                if chaos:
                    raise ZeroDivisionError("AV_MONITOR_CHAOS")
                for name, (fn, kind) in INVARIANTS.items():
                    r = fn(ev)
                    ev["checks"][name] = "skip" if r == SKIP else ("pass" if r is None else "fail")
                    if r not in (None, SKIP):
                        ev["violations"][name] = r
                    if r != SKIP:
                        tel.checks.add(1, {"av.invariant": name, "av.invariant.kind": kind,
                                           "av.result": "pass" if r is None else "fail"})
            except Exception as e:
                ev["monitor_error"] = type(e).__name__
                tel.monitor_errors.add(1, {"error.type": type(e).__name__})
            blocked = sorted(fail_closed & ev["violations"].keys())
            if blocked and exc is None:               # fail-closed：錢算錯就不送出
                data = json.dumps({"error": "invariant violated", "invariants": blocked}).encode()
                real_out.write(b"HTTP/1.0 500 Internal Server Error\r\nContent-Type: application/json\r\n"
                               + f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
                ev["status"], ev["blocked"] = 500, blocked
            else:
                real_out.write(buf.getvalue())
            # ---- 遙測 ----
            attrs = {"http.request.method": "POST", "http.route": route, "url.scheme": "http"}
            if ev["status"] is not None:
                attrs["http.response.status_code"] = ev["status"]
                span.set_attribute("http.response.status_code", ev["status"])
            if exc is not None:                       # 沒有狀態碼：semconv 規定 error.type 填例外類別名
                attrs["error.type"] = type(exc).__name__
                span.set_attribute("error.type", type(exc).__name__)
                span.set_status(Status(StatusCode.ERROR, type(exc).__name__))  # 不用 record_exception：堆疊含本機絕對路徑
            for name, why in ev["violations"].items():
                span.add_event("av.invariant.violation", {"av.invariant": name, "av.invariant.kind": INVARIANTS[name][1],
                                                          "av.evidence": why})
            span.set_attribute("av.invariant.violations", len(ev["violations"]))
            span.set_attribute("av.request_id", ev["request_id"])
            tel.duration.record(time.perf_counter() - t0, attrs)
            ev["duration_ms"] = round((time.perf_counter() - t0) * 1000, 3)
            tel.log.write(json.dumps(ev, ensure_ascii=False) + "\n")
            tel.log.flush()
            span.end()
            if exc is not None:
                raise exc

    return Monitored

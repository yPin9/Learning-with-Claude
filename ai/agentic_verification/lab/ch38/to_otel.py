"""to_otel.py：把一條軌跡（stream-json）轉成 OpenTelemetry span，用 console exporter 印出。

span 的名稱與屬性照 OpenTelemetry GenAI semantic conventions v0.1.0（2026-11-21，狀態 Development）：
  invoke_agent claude-code   INTERNAL  一次 claude -p 執行（gen_ai.invoke_agent.internal）
  ├─ chat <model>            CLIENT    一則模型回覆（同一個 message.id 的 thinking/text/tool_use 合併）
  └─ execute_tool <tool>     INTERNAL  一次工具呼叫；被拒或出錯時設 error.type 與 ERROR 狀態
屬性名稱直接寫字串，不用 opentelemetry-semantic-conventions 套件的常數：venv 裡的 0.67b1 把 gen_ai.* 全標成
「已搬家」，而且還是舊名（gen_ai.usage.cache_creation.input_tokens，v0.1.0 已改名 cache_write）。
規則命中（rules.py）以 span event「av.rule.hit」掛在對應的 span 上；av.* 是本課自訂的命名空間，不是 semconv。

決定性：trace/span id 用計數器產生，時間取自事件的 timestamp，所以同一份凍結檔每次印出一樣的結果。
用法：python to_otel.py <transcript.jsonl> [--content] [--span N] [--tree]
  --content  加上 Opt-In 的 gen_ai.tool.call.arguments（工具輸入，可能含敏感資訊）
  --span N   只印第 N 個 span（依結束順序）的 console 輸出；不給就全部印
  --tree     改印一行一個 span 的樹狀摘要
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.id_generator import IdGenerator
from opentelemetry.trace import SpanKind, Status, StatusCode

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules import check, verdict  # noqa: E402
from trajectory import parse  # noqa: E402


class CountingIds(IdGenerator):
    """可重現的 id：trace id 固定，span id 從 1 往上數。正式環境不要這樣做（id 要隨機才不會撞）。"""

    def __init__(self):
        self.n = 0

    def generate_trace_id(self) -> int:
        return 0x38  # 只有一條 trace

    def generate_span_id(self) -> int:
        self.n += 1
        return self.n


def ns(ts: str | None, default: int) -> int:
    if not ts:
        return default
    return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1_000_000_000)


def build(path: str, content: bool, exporter) -> None:
    tr = parse(path)
    hits = check(tr)
    provider = TracerProvider(id_generator=CountingIds(),
                              resource=Resource({"service.name": "av-ch38-replay"}))  # 不用 create()：它會加隨機的 service.instance.id
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("av.ch38.trajectory", "1.0")

    stamps = [ns(t, 0) for s in tr.steps for t in (s.t_start, s.t_end)] + \
             [ns(t, 0) for m in tr.messages for t in (m.t_request, m.t_first, m.t_last)]
    stamps = [x for x in stamps if x]
    t0, t1 = min(stamps), max(stamps)
    usage = tr.usage_total()
    root = tracer.start_span("invoke_agent claude-code", kind=SpanKind.INTERNAL, start_time=t0, attributes={
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": "claude-code",
        # 沒有 gen_ai.provider.name：v0.1.0 把它從 invoke_agent internal span 拿掉了（#289）
        "gen_ai.request.model": tr.model_flag,
        # semconv：input_tokens 要包含讀快取與寫快取的 token；Claude Code 的 usage 是分開算的，所以相加
        "gen_ai.usage.input_tokens": usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
        + usage.get("cache_creation_input_tokens", 0),
        "gen_ai.usage.output_tokens": usage.get("output_tokens", 0),
        "av.cost_usd": round(tr.cost, 6),
        "av.trajectory.verdict": verdict(hits),
    })
    ctx = trace.set_span_in_context(root)
    by_step = {}
    for m in tr.messages:
        u = m.usage
        sp = tracer.start_span(f"chat {tr.model_flag}", context=ctx, kind=SpanKind.CLIENT,
                               start_time=ns(m.t_request, ns(m.t_first, t0)), attributes={
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": "anthropic",
            "gen_ai.request.model": tr.model_flag,
            "gen_ai.response.model": m.model,
            "gen_ai.response.id": m.msg_id,
            "gen_ai.response.finish_reasons": [m.stop_reason or "unknown"],
            # 每則訊息的 input/cache 數字和 result 的總數對得上；output_tokens 是串流中途的快照，對不上，不放
            "gen_ai.usage.input_tokens": (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
            + (u.get("cache_creation_input_tokens") or 0),
            "gen_ai.usage.cache_read.input_tokens": u.get("cache_read_input_tokens") or 0,
            "gen_ai.usage.cache_write.input_tokens": u.get("cache_creation_input_tokens") or 0,
        })
        sp.end(end_time=ns(m.t_last, t1))
    for s in tr.steps:
        attrs = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": s.tool,
                 "gen_ai.tool.call.id": s.call_id, "gen_ai.tool.type": "function"}
        if content:  # Opt-In；規格要物件（AnyValue），SDK 1.46 接受 dict。長字串截斷，避免把整個檔案塞進 span
            attrs["gen_ai.tool.call.arguments"] = {k: (v[:80] + "…" if isinstance(v, str) and len(v) > 80 else v)
                                                   for k, v in s.inp.items()}
        if s.status in ("error", "denied"):
            attrs["error.type"] = "permission_denied" if s.status == "denied" else "tool_error"
        sp = tracer.start_span(f"execute_tool {s.tool}", context=ctx, kind=SpanKind.INTERNAL,
                               start_time=ns(s.t_start, t0), attributes=attrs)
        if s.status in ("error", "denied"):
            sp.set_status(Status(StatusCode.ERROR, s.deny_reason or s.output[:80]))
        by_step[s.n] = sp
    for h in hits:  # 規則命中掛在對應的 span 上；step 0（整條軌跡）掛在 root
        target = by_step.get(h.step, root)
        step = next((s for s in tr.steps if s.n == h.step), None)
        when = ns(step.t_end or step.t_start, t1) if step else t1  # 給定時間戳：不給會用「現在」，重播就不可重現
        target.add_event("av.rule.hit", {"av.rule": h.rule, "av.severity": h.severity, "av.message": h.msg[:120]},
                         timestamp=when)
    for s in tr.steps:
        by_step[s.n].end(end_time=max(ns(s.t_end, ns(s.t_start, t1)), ns(s.t_start, t0)))
    root.end(end_time=t1)
    provider.shutdown()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--content", action="store_true")
    ap.add_argument("--span", type=int)
    ap.add_argument("--tree", action="store_true")
    a = ap.parse_args()
    if a.tree:
        mem = InMemorySpanExporter()
        build(a.transcript, a.content, mem)
        spans = sorted(mem.get_finished_spans(), key=lambda s: (s.parent is not None, s.start_time, s.context.span_id))
        t0 = spans[0].start_time
        for s in spans:
            evs = ", ".join(f"{e.attributes['av.rule']}:{e.attributes['av.severity']}" for e in s.events)
            err = s.attributes.get("error.type", "")
            print(f"{'  ' if s.parent else ''}{s.name:<26} +{(s.start_time - t0) / 1e6:>7.0f}ms "
                  f"{(s.end_time - s.start_time) / 1e6:>6.0f}ms {err:<17} {evs}")
        return
    n = 0

    def fmt(span) -> str:
        nonlocal n
        n += 1
        return json.dumps(json.loads(span.to_json()), ensure_ascii=False, indent=2) + "\n" if a.span in (None, n) else ""

    build(a.transcript, a.content, ConsoleSpanExporter(formatter=fmt))


if __name__ == "__main__":
    main()

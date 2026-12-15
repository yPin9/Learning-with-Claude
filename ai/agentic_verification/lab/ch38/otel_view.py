"""otel_view.py：把 otlp_sink.py 收到的 traces.jsonl（OTLP/JSON）印成一棵 span 樹。

用法：python otel_view.py <traces.jsonl> [--keys] [--tokens]
  --keys：另外列出每種 span 名稱出現過的屬性鍵（比較「預設遮蔽」與 OTEL_LOG_TOOL_DETAILS=1 的差別）
  --tokens：只印 llm_request span 的 token 欄位：Claude Code 自己的欄位 vs gen_ai.usage.*
"""

import json
import sys
from collections import defaultdict

SHOW = ["gen_ai.operation.name", "gen_ai.request.model", "gen_ai.tool.name", "decision", "source", "file_path",
        "full_command", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens", "success"]
IDENTITY = ("user.", "organization.", "session.", "anthropic.", "terminal.", "gen_ai.conversation")


def value(v: dict):
    for k in ("stringValue", "intValue", "doubleValue", "boolValue"):
        if k in v:
            return v[k]
    if "arrayValue" in v:
        return [value(x) for x in v["arrayValue"].get("values", [])]
    return v


def spans(path: str):
    for line in open(path, encoding="utf-8"):
        for rs in json.loads(line).get("resourceSpans", []):
            for ss in rs.get("scopeSpans", []):
                for sp in ss.get("spans", []):
                    sp["attrs"] = {a["key"]: value(a["value"]) for a in sp.get("attributes", [])}
                    yield sp


TOKENS = ["query_source_safe", "input_tokens", "cache_read_tokens", "cache_creation_tokens",
          "gen_ai.usage.input_tokens", "gen_ai.usage.cache_read.input_tokens", "gen_ai.usage.cache_write.input_tokens"]


def main() -> None:
    all_spans = sorted(spans(sys.argv[1]), key=lambda s: int(s["startTimeUnixNano"]))
    if "--tokens" in sys.argv:
        print("  ".join(TOKENS))
        for s in all_spans:
            if s["name"] == "claude_code.llm_request":
                print("  ".join(f"{str(s['attrs'].get(k)):>{len(k)}}" for k in TOKENS))
        return
    ids = {s["spanId"] for s in all_spans}
    kids = defaultdict(list)
    for s in all_spans:
        kids[s.get("parentSpanId") if s.get("parentSpanId") in ids else None].append(s)
    t0 = int(all_spans[0]["startTimeUnixNano"])

    def show(s, depth):
        a = s["attrs"]
        ms = (int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6
        extra = " ".join(f"{k}={str(a[k])[:60]}" for k in SHOW if k in a)
        print(f"{'  ' * depth}{s['name']:<32} +{(int(s['startTimeUnixNano']) - t0) / 1e6:>7.0f}ms {ms:>7.0f}ms  {extra}")
        for c in kids[s["spanId"]]:
            show(c, depth + 1)

    for root in kids[None]:
        show(root, 0)
    print(f"共 {len(all_spans)} 個 span")
    if "--keys" in sys.argv:
        keys = defaultdict(set)
        for s in all_spans:
            keys[s["name"]] |= {k for k in s["attrs"] if not k.startswith(IDENTITY)}
        for name in sorted(keys):
            print(f"{name}: {', '.join(sorted(keys[name]))}")


if __name__ == "__main__":
    main()

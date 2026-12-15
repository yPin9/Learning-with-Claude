"""把遙測輸出整理成章節要引用的樣子；會變動的欄位（時間戳、耗時）換成 <變動>。

  python view.py span    <spans.jsonl> <request_id>
  python view.py metrics <metrics-console.json>
  python view.py event   <events.jsonl> <request_id>
"""

import json
import sys


def span(path, rid):
    for line in open(path, encoding="utf-8"):
        s = json.loads(line)
        if s["attributes"].get("av.request_id") == rid:
            s["start_time"] = s["end_time"] = "<變動>"
            for e in s["events"]:
                e["timestamp"] = "<變動>"
            s.pop("links"); s.pop("resource")
            print(json.dumps(s, ensure_ascii=False, indent=1))


def metrics(path):
    text, docs, i = open(path, encoding="utf-8").read(), [], 0
    dec = json.JSONDecoder()
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        obj, i = dec.raw_decode(text, i)
        docs.append(obj)
    print(f"console exporter 匯出 {len(docs)} 次")
    for m in docs[-1]["resource_metrics"][0]["scope_metrics"][0]["metrics"]:
        d = m["data"]
        print(f"{m['name']} ({m['unit']}) temporality={d.get('aggregation_temporality')} monotonic={d.get('is_monotonic', '-')}")
        rows = []
        for p in d["data_points"]:
            a = " ".join(f"{k}={v}" for k, v in sorted(p["attributes"].items()) if k != "av.invariant.kind")
            rows.append(f"  {a:70s} " + (f"value={p['value']}" if "value" in p else f"count={p['count']} sum=<變動>"))
        print("\n".join(sorted(rows)))


def event(path, rid):
    for line in open(path, encoding="utf-8"):
        e = json.loads(line)
        if e["request_id"] == rid:
            e["duration_ms"] = "<變動>"
            body = ",\n".join(f'  "{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in e.items())
            print("{\n" + body + "\n}")


if __name__ == "__main__":
    {"span": span, "metrics": metrics, "event": event}[sys.argv[1]](*sys.argv[2:])

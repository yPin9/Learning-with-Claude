"""Ch 44：把 requests.jsonl 依序送進 proxy（一次一筆，順序固定），印出由哪一版服務的統計。

用法：python replay.py --port P --corpus requests.jsonl [--src normal,pbt] [--limit N] [--offset K]
"""

import argparse
import collections
import http.client
import json


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--src", default="normal,pbt,probe")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=10**9)
    a = ap.parse_args()
    srcs = set(a.src.split(","))
    reqs = [r for r in map(json.loads, open(a.corpus)) if r["src"] in srcs][a.offset:a.offset + a.limit]
    served = collections.Counter()
    for r in reqs:
        conn = http.client.HTTPConnection("127.0.0.1", a.port, timeout=15)
        conn.request("POST", "/split", json.dumps(r["body"]),
                     {"Content-Type": "application/json", "X-User": r["user"], "X-Req-Id": str(r["id"])})
        resp = conn.getresponse()
        resp.read()
        served[(resp.getheader("X-Served-By") or "proxy", resp.status)] += 1
        conn.close()
    print(f"replayed {len(reqs)}:", ", ".join(f"{k[0]}/{k[1]}={v}" for k, v in sorted(served.items(), key=str)))


if __name__ == "__main__":
    main()

"""第 6 關：把 corpus.py 的請求依序送進 Ch 44 的 proxy.py（POST /settle，一次一筆，順序固定）。
Ch 44 的 replay.py 把路徑寫死成 /split，所以這裡另寫一支同樣形狀的。
用法：python replay.py --port P --corpus requests.jsonl [--limit N]
"""

import argparse
import collections
import http.client
import json


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--limit", type=int, default=10**9)
    a = ap.parse_args()
    reqs = [json.loads(x) for x in open(a.corpus)][: a.limit]
    served = collections.Counter()
    for r in reqs:
        conn = http.client.HTTPConnection("127.0.0.1", a.port, timeout=15)
        conn.request("POST", "/settle", json.dumps(r["body"]),
                     {"Content-Type": "application/json", "X-User": r["user"], "X-Req-Id": r["id"]})
        resp = conn.getresponse()
        resp.read()
        served[(resp.getheader("X-Served-By") or "proxy", resp.status)] += 1
        conn.close()
    print(f"replayed {len(reqs)}:", ", ".join(f"{k[0]}/{k[1]}={v}" for k, v in sorted(served.items(), key=str)))


if __name__ == "__main__":
    main()

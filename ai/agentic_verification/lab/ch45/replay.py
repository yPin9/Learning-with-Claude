"""把 traffic.jsonl 逐筆重放到 API，記錄「客戶端看到什麼」。

  python replay.py traffic.jsonl <port> > client.jsonl
每行 {"id", "status", "body"}；連線被關掉、沒拿到狀態列時 status 為 null、err 記錯誤類別。
"""

import http.client
import json
import sys


def main() -> None:
    path, port = sys.argv[1], int(sys.argv[2])
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        data = json.dumps(r["body"]).encode()
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        out = {"id": r["id"], "status": None, "body": None}
        try:
            conn.request("POST", r["path"], body=data,
                         headers={"Content-Type": "application/json", "X-Request-Id": r["id"]})
            resp = conn.getresponse()
            out["status"], out["body"] = resp.status, resp.read().decode()
        except (http.client.HTTPException, ConnectionError) as e:
            out["err"] = type(e).__name__
        finally:
            conn.close()
        print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

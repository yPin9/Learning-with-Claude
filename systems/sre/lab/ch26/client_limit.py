"""真的服務：壓測器自己先滿了。服務每秒做得完 1,000 筆以上，我們只送每秒 150 筆。"""
import sys

from srelab import load
from srelab.svc import service

RAW, RATE, SECONDS = "--raw" in sys.argv, 150, 4


def trust(r, rate):
    """這份結果能不能用。回傳問題清單；空的才算可以用。"""
    s, bad = r.summary(), []
    if not r.rows:
        return ["一筆都沒有送出"]
    if s["rps"] < 0.95 * rate:
        bad.append("實際送出的速率不到目標")
    if s["ok"] == 0:
        bad.append("沒有任何成功，延遲是空的")
    elif s["p99_ms"] > 3 * s["p99_from_send_ms"]:
        bad.append("壓測器自己在排隊（該送的時刻送不出去）")
    return bad


if __name__ == "__main__":
    print(f"[真的服務] 每筆 50 毫秒、64 個 worker；目標每秒 {RATE} 筆")
    for conns in (4, 48):
        with service("seat", workers=64, work_ms=50, queue=500) as s:
            r = load.run(s.url, "open", rate=RATE, seconds=SECONDS, conns=conns)
        v, bad = r.summary(), trust(r, RATE)
        rps = f" {v['rps']}" if RAW else "約 150" if v["rps"] > 0.95 * RATE else "不到 100" if v["rps"] < 100 else "100 出頭"
        slow = lambda ms: f"{ms:.0f} 毫秒" if RAW else "不到 0.2 秒" if ms < 200 else "超過 1 秒" if ms > 1000 else "0.2～1 秒"
        print(f"  壓測器 {conns} 條連線：實際每秒{rps} 筆")
        print(f"    p99：從真的送出算{slow(v['p99_from_send_ms'])}；從該送的時刻算{slow(v['p99_ms'])}")
        print(f"    {'不能採用：' + '；'.join(bad) if bad else '可以採用'}")

"""四個人、每人服務 3 秒，用手也算得出來。先手算，再看程式對不對。"""
import sys

sys.path.insert(0, ".")
from sdlab import queueing as q

arrivals = [0, 1, 2, 9]
for slots in (1, 2):
    r = q.simulate(arrivals, q.constant(3), slots)
    print(f"{slots} 個位置：各等 {[int(w) for w in r.waits]} 秒，各花 {[int(x) for x in r.latencies]} 秒，占用 {r.utilization:.0%}")
r = q.simulate(arrivals, q.constant(3), 1, max_queue=1)
print(f"1 個位置、最多 1 人排隊：服務 {len(r.waits)} 人，拒絕 {r.rejected} 人")

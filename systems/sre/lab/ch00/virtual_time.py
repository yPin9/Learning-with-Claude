"""虛擬時間：模擬 15 分鐘的開賣，幾秒跑完；同一個種子，結果一模一樣。"""
import time

from srelab.onsale import Setup, run, table

t0 = time.perf_counter()
out = run(Setup())
print("[模擬 15 分鐘的開賣] 座位服務只在 1:00～2:30 變慢")
print("  分鐘  每秒訂單  每秒打到座位服務  成功率")
for t, offered, hits, ok in table(out):
    if t // 60 in (0, 1, 2, 3, 5, 10, 14):
        print(f"  {t // 60:4}  {offered:8.0f}  {hits:16.0f}  {ok:6.0%}")
first = (out["seat"].done, out["seat"].wasted)
again = run(Setup())
print(f"  做完 {first[0]:,} 筆，其中 {first[1]:,} 筆做完時對方已經不等了")
print(f"  同一個種子再跑一次，數字{'相同' if first == (again['seat'].done, again['seat'].wasted) else '不同！'}")
print(f"（兩次模擬共 30 分鐘，實際花了 {time.perf_counter() - t0:.0f} 秒）")

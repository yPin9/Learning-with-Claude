"""判定器自己的測試：看不出來的時候，不可以說「放大」。"""
from ch29.gate import judge, need

CASES = [
    ("新版一筆都沒收到", (0, 0, 500, 1), "還要等"),
    ("對照組沒有資料", (60, 0, 0, 0), "還要等"),
    ("十筆，全部成功", (10, 0, 200, 0), "還要等"),
    ("49 筆，全部成功", (49, 0, 200, 0), "放大"),
    ("49 筆，失敗 2 筆", (49, 2, 200, 0), "還要等"),
    ("50 筆失敗 4 筆，舊版 950 筆失敗 1 筆", (50, 4, 950, 1), "停"),
    ("兩版一起壞 8%", (50, 4, 950, 76), "還要等"),
]
wrong = 0
print("[判定器的測試]")
for name, args, want in CASES:
    got = judge(*args)
    wrong += got != want
    print(f"  {'通過' if got == want else '不符'}　{name} → {got}")
try:
    judge(5, 6, 10, 0)
    wrong += 1
except ValueError as e:
    print(f"  通過　失敗比總數多 → 拒絕：{e}")
assert need() == 49 and not wrong

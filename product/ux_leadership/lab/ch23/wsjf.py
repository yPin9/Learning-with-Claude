"""WSJF 的假精確：判斷一個字都沒改，換一把量尺，名次就變。等級是作者示範用的主觀判斷。"""
from interest import BL

# 1–5 級：使用者與商業價值、時間急迫、降低風險或打開機會、工作大小
LEVEL = {"BL-01": (4, 3, 3, 5), "BL-03": (4, 2, 2, 2), "BL-04": (3, 2, 2, 2), "BL-05": (3, 1, 3, 1), "BL-06": (4, 2, 3, 3),
         "BL-08": (2, 5, 4, 3), "BL-10": (1, 1, 5, 4), "BL-14": (3, 3, 1, 4)}
SCALE = {"1 2 3 4 5": [1, 2, 3, 4, 5], "1 2 3 5 8": [1, 2, 3, 5, 8], "1 3 9 27 81": [1, 3, 9, 27, 81]}
rank = {}
for name, s in SCALE.items():
    v = {b: sum(s[x - 1] for x in l[:3]) / s[l[3] - 1] for b, l in LEVEL.items()}
    o = sorted(v, key=lambda b: -v[b])
    rank[name] = [(b, v[b]) for b in o]
print("名次  " + "   ".join(f"{n:<13}" for n in SCALE))
for i in range(len(LEVEL)):
    print(f"{i + 1:>3}   " + "   ".join(f"{rank[n][i][0]} {rank[n][i][1]:>6.2f}" for n in SCALE))

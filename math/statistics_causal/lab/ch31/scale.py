"""平行是對「單數」平行，還是對「成長率」平行？兩種不能同時成立。這裡兩區都沒有做任何事。"""
from common import np, panel, txt, weeks

rows = []
for name, big, small in (("每區都長 10%", (400, 440), (100, 110)), ("每區都多 20 單", (400, 420), (100, 120))):
    level = (small[1] - small[0]) - (big[1] - big[0])
    log = np.log(small[1] / small[0]) - np.log(big[1] / big[0])
    rows.append([name, f"{big[0]} → {big[1]}", f"{small[0]} → {small[1]}", f"{level:+.0f} 單", f"{np.expm1(log):+.1%}"])
print("[沒有效果] 小區當處理組、大區當對照組")
print(txt.table(rows, ["真正的規律", "大區", "小區", "用單數做 DiD", "用對數做 DiD"]))
p = panel()
A, C = p.Y[p.who == "early"], p.Y[p.who == "never"]
pre, post = weeks(4, 15), weeks(16, 27)
move = lambda M: (np.log(M[:, post]).mean(1) - np.log(M[:, pre]).mean(1)).mean()
r = np.expm1(move(A) - move(C))
real = p.effect[p.who == "early"][:, post].mean()
base = A[:, post].mean() - real
print(f"[免運卡] 對數 DiD {r:+.2%}，乘上這 12 區「沒上線時」的 {base:.0f} 單 ＝ {r * base:+.1f}；單數 DiD 是 +17.9")
print(f"  兩群起點只差 {A[:, pre].mean() / C[:, pre].mean() - 1:.0%}，沒上線的區這段期間成長 {C[:, post].mean() / C[:, pre].mean() - 1:.1%}")

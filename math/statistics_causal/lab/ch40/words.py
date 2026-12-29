"""信心詞要對帳：說「八成」的那些事，後來成了幾成？"""
import numpy as np
from scipy import stats
from common import est, txt


def caught(n, true, said=0.8):
    """記錄 n 件說過「八成」的事，實際成功率是 true；Wilson 上緣低於八成才算抓到。精確算，沒有模擬誤差。"""
    k = np.arange(n + 1)
    red = np.array([est.wilson(int(x), n)[1] < said for x in k])
    return float(stats.binom.pmf(k, n, true)[red].sum())


print("[說「八成」的人，要記幾件才看得出說太滿]")
print(txt.table([[n, *(f"{100 * caught(n, t):.0f}%" for t in (0.8, 0.7, 0.6, 0.5))] for n in (10, 20, 50, 100, 200)],
                ["記了幾件", "真的八成（誤判）", "其實七成", "其實六成", "其實五成"]))
print("[扣分規則：（說的機率 − 結果）²，結果是 0 或 1；心裡真正的把握是 60%]")
said = (0.5, 0.6, 0.7, 0.8, 0.95)
print(txt.table([["平均扣幾分", *(f"{0.6 * (1 - q) ** 2 + 0.4 * q ** 2:.3f}" for q in said)], ["多扣的（說的 − 真的）²", *(f"{(q - 0.6) ** 2:.3f}" for q in said)]], ["嘴上說", *(f"{100 * q:.0f}%" for q in said)]))

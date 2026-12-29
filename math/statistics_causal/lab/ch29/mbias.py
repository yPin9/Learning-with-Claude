"""M 型結構的偏誤有多大，以及多一條真的混淆箭頭時，該不該控制 Z。精確值，沒有抽樣誤差。"""
from common import np, txt


def slopes(a, d=0.0):
    """U1 → X、U1 → Z、U2 → Z、U2 → Y 係數都是 a；d 是 Z → Y。X 對 Y 沒有效果。雜訊變異 1−(解釋掉的)，每個變數的變異都是 1。"""
    L = np.zeros((5, 5))                       # 順序：U1 U2 X Z Y，列＝獨立的來源
    sx, sz = np.sqrt(1 - a * a), np.sqrt(1 - 2 * a * a)
    x = np.array([a, 0, sx, 0, 0])
    z = np.array([a, a, 0, sz, 0])
    y = np.array([0, a, 0, 0, 1.0]) + d * z
    raw = x @ y / (x @ x)
    M = np.array([[x @ x, x @ z], [x @ z, z @ z]])
    return raw, np.linalg.solve(M, [x @ y, z @ y])[0]


rows = [[f"{a}", f"{slopes(a)[1]:+.3f}"] for a in (0.2, 0.3, 0.5, 0.7)]
print("[純 M 型] 不控制 Z 時偏誤是 0")
print(txt.table(rows, ["四條箭頭的強度（相關）", "控制 Z 的偏誤"]))
print("[四條箭頭都是 0.3，再加一條 Z → Y]")
print(txt.table([[f"{d}", f"{slopes(0.3, d)[0]:+.3f}", f"{slopes(0.3, d)[1]:+.3f}"] for d in (0.0, 0.05, 0.1, 0.3)],
                ["Z → Y 的強度", "不控制的偏誤", "控制 Z 的偏誤"]))

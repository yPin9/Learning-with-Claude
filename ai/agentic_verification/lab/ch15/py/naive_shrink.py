"""對照組：手寫一個「依型別」縮小的 shrinker，看它在 B5 上會發生什麼。

縮小規則只看值的型別（dict[str, int]）：刪掉一個鍵，或把某個值換成 0、一半、往 0 靠近 1。
這和 QuickCheck 的 `Arbitrary` 類別把 `shrink :: a -> [a]` 掛在型別上的模型相同：
shrinker 不知道這份淨額表當初是用「總和為 0」的方式產生的。（規則是我們自己挑的，不是 QuickCheck 的實作。）
"""

from tabsplit.settle import settle

# 一個會觸發 B5 的 9 人淨額表：Hypothesis 在某次執行中產生的第一個 B5 反例（原樣抄下）
START = {"p0": 574, "p1": 88, "p2": -6, "p3": -564, "p4": 54, "p5": 819, "p6": 202, "p7": 6, "p8": -1173}


def fails(b: dict[str, int]) -> str | None:
    """回傳失敗原因（例外型別名稱）；通過就回傳 None。"""
    try:
        assert all(t.minor > 0 for t in settle(b))
    except Exception as e:  # 天真的 shrinker：任何例外都算「還在失敗」
        return type(e).__name__
    return None


def candidates(b: dict[str, int]):
    for k in b:  # 先試刪掉一個人
        yield {kk: v for kk, v in b.items() if kk != k}
    for k, v in b.items():  # 再試把某個值變小
        for nv in (0, v // 2, v - (1 if v > 0 else -1)):
            if nv != v:
                yield {**b, k: nv}


def shrink(b: dict[str, int]) -> dict[str, int]:
    while True:
        for c in candidates(b):
            if fails(c):
                b = c
                break
        else:
            return b


if __name__ == "__main__":
    print(f"起點：{START}，失敗原因 {fails(START)}")
    end = shrink(START)
    print(f"天真縮小後：{end}，總和 {sum(end.values())}，失敗原因 {fails(end)}")

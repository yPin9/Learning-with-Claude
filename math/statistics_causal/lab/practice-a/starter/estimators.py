"""把這個目錄複製一份再改。cap 是封頂線（NT$），不封頂就填 None；函式裡不要寫死金額。"""
import numpy as np

# target 從這五個挑：平均、封頂平均、中位數、中段平均（中間一半的人）、幾何平均（log(x＋1) 平均再還原）
DECISIONS = {
    "revenue": dict(target="", cap=None, known_bias=0),       # known_bias：已知會偏幾 %，低估填負的
    "typical": dict(target="", cap=None),
    "change": dict(target="", cap=None, n=5_000, swap=""),    # n：每組幾人；swap：填「正」「負」或「不動」
}


def revenue(x, users, cap):
    """x 是 400 位隨機使用者的兩週消費。回傳（總額, 下緣, 上緣）。"""
    raise NotImplementedError


def typical(x, cap):
    """x 是 1,000 人。回傳（一般使用者花多少, 下緣, 上緣）。"""
    raise NotImplementedError


def change(a, b, cap):
    """a 是舊版、b 是新版，各 n 人。回傳（新版 − 舊版, 下緣, 上緣）。"""
    raise NotImplementedError

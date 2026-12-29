"""把這個檔案複製到 practice-d/mine/ 再改。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import LINE, MONTHS, est  # noqa: E402,F401


def churn_report(df):
    """回傳 dict：
    still12  {0: (估計, 下緣, 上緣), 1: …}，兩個管道第 12 個月還在訂的比例（0 自己來的、1 首月 1 元）
    gap12    (估計, 下緣, 上緣)，頭 12 個月平均訂幾個月，首月 1 元 − 自己來的
    ph       True／False，用一個風險比代表整段期間合不合理
    hr       (估計, 下緣, 上緣) 或 None"""
    raise NotImplementedError


def next3(train, who):
    """who 是還在訂的人。回傳長度 len(who) 的陣列：接下來三個月退訂的機率。資料看不到那麼遠的，填 np.nan。"""
    raise NotImplementedError


def warn(df, wrong, miss):
    """回傳 dict(shops=[店號…], wrong=預期錯怪幾家, missed=預期漏掉幾家)。wrong、miss 是兩種錯的代價（NT$）。"""
    raise NotImplementedError


CAN_SAY = dict.fromkeys("abcdefghijklmno")   # 每句填 True（可以寫進報告）或 False

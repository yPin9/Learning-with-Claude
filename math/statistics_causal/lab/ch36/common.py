"""本章共用：分段迴歸的欄位、把記憶寫進模型的區間、把單量拆成兩條。單位是千單。"""
import importlib.util
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
from stlab import est, sim, txt, world  # noqa: E402,F401

_spec = importlib.util.spec_from_file_location("ch24_common", LAB / "ch24" / "common.py")  # 檔名同樣叫 common，換個名字載入
ch24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ch24)
ar_fit, ar1, columns, near, acf, forecast = ch24.ar_fit, ch24.ar1, ch24.columns, ch24.near, ch24.acf, ch24.forecast
PHI, SHOCK = ch24.PHI, ch24.SHOCK

CUT, WEEKS = 80, 120                 # 第 80 週（從 0 起算）降價，看到第 119 週
MARGIN, OURS = 58, 2                 # 降價後每單毛利（元）；6 元降幅裡小灶自己出的部分（銀行補貼另外 4 元）


def steps(n=WEEKS, cut=CUT, shape="both"):
    """降價之後可能長什麼樣子。每一種都從降價那週起算；"both" 的第一欄係數是「整段平均多幾單」。"""
    t = np.arange(n)
    on, since = (t >= cut) * 1.0, np.where(t >= cut, t - cut, 0)
    return np.column_stack(dict(
        level=[on], slope=[since], ramp=[np.clip(since + on, 0, 8) / 8], pulse=[on * (since < 8)],
        jump=[on, since], both=[on, on * (since - (n - cut - 1) / 2)])[shape])


def design(n=WEEKS, cut=CUT, shape="both"):
    """常數、趨勢、兩組季節（第 0–5 欄），接著是降價的欄位（從第 6 欄開始）。"""
    return np.hstack([columns(range(n)), steps(n, cut, shape)])


def span(b, se, j=6):
    """第 j 個係數的估計與 95% 區間。"""
    return b[j], b[j] - 1.96 * se[j], b[j] + 1.96 * se[j]


def money(extra, base):
    """每週多賺幾千元：多出來的單賺 58，原本就會有的單每張少收 2。"""
    return MARGIN * extra - OURS * base


def split(seed, rival=0.0, card_gain=1.0, quit=0.0, effect=1.0):
    """把全台單量拆成（付外送費的人, 持卡人）。持卡人本來就免運，降價對這群人沒有直接作用。
    rival：對手退場帶來幾千單；card_gain：持卡人分到的增幅是付費者的幾倍；quit：降價後退卡、改成付外送費的比例。"""
    df, truth = world.fee_change(seed=seed)
    t = df.week.to_numpy()
    on = t >= CUT
    lift = on * (truth["level"] + truth["slope"] * (t - CUT))
    quiet = df.y.to_numpy() - lift                          # 沒降價、對手也沒走的單量
    own = ar1(np.random.default_rng(seed + 10_000), 0.3, 0.6, 1, len(t))[0]
    grow = rival / quiet[CUT:].mean() * on                  # 對手退場：增加幾成
    card = 0.28 * quiet * (1 + grow * card_gain) + own
    payers = 0.72 * quiet * (1 + grow) - own + effect * lift
    return payers + quit * on * card, card * (1 - quit * on), effect * lift[CUT:].mean()

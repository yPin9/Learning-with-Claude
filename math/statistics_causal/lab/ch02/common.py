"""本章共用：警報的三個數字，以及由它們算出來的東西。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import sim, txt, world  # noqa: E402,F401

BASE, HIT, FALSE = 0.004, 0.92, 0.03  # 每千單 4 單是詐欺；真詐欺會響 92%；正常單誤響 3%


def ppv(base=BASE, hit=HIT, false=FALSE):
    """響了的單子裡，有幾成真的是詐欺。"""
    return base * hit / (base * hit + (1 - base) * false)


def orders(g, n, base=BASE, hit=HIT, false=FALSE):
    """逐單模擬：先決定是不是詐欺，再決定響不響。"""
    fraud = g.random(n) < base
    rings = g.random(n) < (fraud * hit + ~fraud * false)
    return fraud, rings

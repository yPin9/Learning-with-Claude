"""最佳組合的估計值為什麼多半偏高：估計沒有偏，挑最高的那一組就會偏。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, portfolio as P
from pslib.fmt import table

r = np.random.default_rng(23); N = 20_000
print("[三個一模一樣的選項] 真正的價值都是 0，各自估一次，誤差標準差 1，挑估得最高的"); e = r.normal(size=(N, 3)); print(f"  挑中的那個，估計值平均 {e.max(1).mean():.2f}；隨便挑一個，平均 {e[:, 0].mean():+.2f}")
b = P.bets(); S = P.subsets(b); c = P.mid(b, "cost").to_numpy(); S = S[S @ c <= data.BUDGET]; true = P.value(b, P.mid(b, "p"), P.mid(b, "annual_gm"), P.mid(b, "cost")).to_numpy(); gross = true + c


def run(noise, bias=None, n=N):
    """true 當作真值。每次替每個選項估一個有誤差的收益（誤差是收益的 noise 倍），選估得最高的組合。"""
    z = 1 + r.normal(0, noise, (n, len(true))); est = gross * z - c
    if bias is not None: est = est + gross * bias
    k = (est @ S.T).argmax(1); return (est * S[k]).sum(1).mean(), (true * S[k]).sum(1).mean()


best = (S @ true).max(); rows = []
for x in (0, .2, .4, .6): said, got = run(x); rows.append([f"{x:.0%}", f"{said:.0f}", f"{got:.0f}", f"{said - got:.0f}", f"{best - got:.0f}"])
print(f"[晴班的九個選項] 假裝範圍中間值就是真相（最好的一組 {best:.0f} 萬），再加上沒有偏的估計誤差"); table(rows, ["估計誤差", "選中時以為有", "其實有", "失望", "選錯的代價"])
j = list(b.index).index("B7"); v = np.zeros(len(true)); v[j] = .8; a0 = run(.4, n=5000); a1 = run(.4, v, n=5000)
print(f"[有一位提案人把收益多報八成（B7）] 選中時以為有 {a1[0]:.0f} 萬、其實有 {a1[1]:.0f} 萬；沒有人多報時其實有 {a0[1]:.0f} 萬")

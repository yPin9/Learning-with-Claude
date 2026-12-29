"""示範的兩筆帳：先試一季值不值得，以及籤要抽人還是抽區。"""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import ACTIVE, NEW_USERS, START, est, load, np  # noqa: E402
from scipy import stats  # noqa: E402

spec = importlib.util.spec_from_file_location("model_answer", Path(__file__).with_name("analysis.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

d = load()
n = A.analyze(d)
sd = (n["money"] - n["money_lo"]) / 1.96                      # 每四週淨賺幾萬元的標準誤
low, part = stats.norm.sf(n["money"] / sd), NEW_USERS / 2 / ACTIVE
full, trial = 3 * n["money"], 3 * n["money"] * part
print(f"[先試一季，還是先上再看] 只算抽樣的晃動，把四週的效果當作撐滿 12 週")
print(f"  每四週 {n['money']:+.0f} 萬，標準誤 {sd:.0f} 萬；其實低於打平點的機會約 {100 * low:.0f}%")
print(f"  前 12 週的期望淨賺：全台 {full:+.0f} 萬，試辦（{100 * part:.0f}% 的人）{trial:+.0f} 萬，差 {full - trial:.0f} 萬")
back = (full - trial) / (low * (1 - part))
print(f"  收回一個給過的保證，代價超過約 {back:.0f} 萬（每位使用者 {1e4 * back / ACTIVE:.0f} 元）時，試辦比較划算")

y, _, first = A.panel(d)
rest = y[~first]
move = rest[:, START:].mean(1) - rest[:, START - 12:START].mean(1)
g = np.random.default_rng(0)
lots = [g.permutation(28) for _ in range(20_000)]
region = np.std([move[p[:14]].mean() - move[p[14:]].mean() for p in lots]) / 250
print("[籤抽在哪一層] 每位使用者四週幾單，標準誤")
for name, se in (("抽人，每組 21 萬人", n["trial_se"]), ("抽區，每組 14 區", region)):
    print(f"  {name}　{se:.4f}　看得到的最小效果 {2.8 * se:.3f}　打平點 {n['trial_line']:.3f}")

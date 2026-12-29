"""從原始檔到報告的一條線：pipe.py build 資料夾、pipe.py verify 資料夾。"""
import hashlib
import importlib.metadata as md
import json
import platform
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from stlab import est, world  # noqa: E402

CODE = [HERE / "pipe.py", HERE / "report.tmpl.md", HERE.parent / "stlab" / "est.py"]
LOCK = HERE.parent / "uv.lock"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(folder):
    """只做一次：從倉庫撈出來，存成唯讀的快照，記下雜湊。之後都從快照開始。"""
    folder.mkdir(parents=True, exist_ok=True)
    df, _ = world.card_observational()  # 真實世界這裡是一句 SQL
    raw = folder / "raw.csv"
    df.to_csv(raw, index=False)
    (folder / "raw.sha256").write_text(sha(raw))
    shutil.copy(HERE / "plan.json", folder / "plan.json")
    shutil.copy(LOCK, folder / "uv.lock")  # 留一份，將來要還原環境用得到


def compute(folder):
    """純計算：快照 ＋ 計畫 → 數字。不讀別的東西，不寫任何東西。"""
    plan, df = json.loads((folder / "plan.json").read_text()), pd.read_csv(folder / "raw.csv").sort_values("user")
    y, d = df[plan["outcome"]].to_numpy(float), df[plan["treat"]].to_numpy(float)
    X = np.column_stack([d, np.ones(len(df)), df[plan["controls"]]])
    e = est.ols(y, X).at(0)
    g, b = np.random.default_rng(plan["boot"]["seed"]), []
    for _ in range(plan["boot"]["reps"]):
        w = g.poisson(1, len(y))[:, None] * X  # 卜瓦松權重：每個人被重抽幾次
        b.append(np.linalg.solve(w.T @ X, w.T @ y)[0])
    blo, bhi = np.quantile(b, [.025, .975])
    return dict(effect=e.est, lo=e.lo, hi=e.hi, blo=blo, bhi=bhi, n=len(df), holders=int(d.sum()), raw=y[d == 1].mean() - y[d == 0].mean(), breakeven=plan["breakeven"])


def inputs(folder):
    """這個數字吃了哪些東西。少記一樣，半年後就少一條線索。"""
    return dict(raw=sha(folder / "raw.csv"), plan=sha(folder / "plan.json"), lock=sha(LOCK), code=[sha(p) for p in CODE],
                python=platform.python_version(), numpy=md.version("numpy"), pandas=md.version("pandas"))


def run_id(used):
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()[:10]


def render(num, used):
    side = "整段在它上面" if num["lo"] > num["breakeven"] else "整段在它下面" if num["hi"] < num["breakeven"] else "包含它"
    show = {k: f"{v:,}" if isinstance(v, int) else f"{v:.2f}" for k, v in num.items()}
    return (HERE / "report.tmpl.md").read_text().format(**show, verdict=side, run_id=run_id(used))


def build(folder):
    num, used = compute(folder), inputs(folder)
    (folder / "numbers.json").write_text(json.dumps(dict(inputs=used, numbers=num), indent=1))
    (folder / "report.md").write_text(render(num, used))


def verify(folder):
    """回傳沒過的項目。每一項都回答一個問題：半年後的我，拿到的是同一件東西嗎？"""
    bad, old = [], json.loads((folder / "numbers.json").read_text())
    if sha(folder / "raw.csv") != (folder / "raw.sha256").read_text():
        bad.append("原始資料和快照當時不同")
    used = inputs(folder)
    bad += [f"{name}和產生報告時不同" for k, name in (("plan", "計畫"), ("lock", "套件清單"), ("code", "程式"), ("python", "Python 版本"), ("numpy", "numpy 版本"), ("pandas", "pandas 版本"))
            if used[k] != old["inputs"][k]]
    new = compute(folder)
    bad += [f"重算的 {k} 是 {new[k]:.4f}，當時是 {v:.4f}" for k, v in old["numbers"].items() if not np.isclose(new[k], v, rtol=1e-9)]
    want, got = render(old["numbers"], old["inputs"]).splitlines(), (folder / "report.md").read_text().splitlines()
    bad += [f"報告第 {i} 行和數字檔對不上：{b[:34]}…" for i, (a, b) in enumerate(zip(want, got), 1) if a != b]
    return bad + (["報告的行數不同"] if len(want) != len(got) else [])


if __name__ == "__main__":
    what, folder = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        if not (folder / "raw.csv").exists():
            extract(folder)
        build(folder)
        print((folder / "report.md").read_text().rstrip())
    elif what == "verify":
        bad = verify(folder)
        print("\n".join("✗ " + b for b in bad) or "✓ 原始資料、計畫、套件、程式都沒變；重算結果相同；報告和數字檔一致")
        sys.exit(bool(bad))
    else:
        sys.exit("用法：pipe.py build｜verify 資料夾")

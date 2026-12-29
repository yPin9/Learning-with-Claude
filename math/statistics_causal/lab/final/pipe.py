"""一條線：lock（鎖計畫）→ build（跑 analysis.py、把數字填進備忘）→ verify（重跑，看有沒有人動過）。
用法：pipe.py lock｜build｜verify 資料夾。計畫鎖住之後要改，得寫理由：pipe.py lock 資料夾 --why "……"。"""
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pandas as pd

from case import HERE, load, np


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()[:12]


def module(folder):
    spec = importlib.util.spec_from_file_location("package_analysis", Path(folder) / "analysis.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(m, data):
    """跑一次分析，把結果攤平成 {名稱: 數字}。三個數字一組的，拆成 名稱、名稱_lo、名稱_hi。"""
    out = {}
    for k, v in m.analyze(data).items():
        v = np.atleast_1d(np.asarray(v, float))
        if v.shape not in ((1,), (3,)) or not np.isfinite(v).all():
            raise ValueError(f"「{k}」要是一個數字，或（估計, 下緣, 上緣），得到 {v}")
        out |= {k + s: float(x) for s, x in zip(("", "_lo", "_hi"), v)}
    return out


def inputs(folder):
    folder, data = Path(folder), load()
    return dict(plan=sha(folder / "plan.json"), analysis=sha(folder / "analysis.py"), memo=sha(folder / "memo.md"), est=sha(HERE.parent / "stlab" / "est.py"), lock=sha(HERE.parent / "uv.lock"),
                data={k: sha(pd.util.hash_pandas_object(v, index=False).to_numpy().tobytes()) for k, v in data.items()})


def lock(folder, why=""):
    out, now = Path(folder) / "out" / "lock.json", sha(Path(folder) / "plan.json")
    log = json.loads(out.read_text()) if out.exists() else []
    if log and log[-1]["plan"] == now:
        return "計畫沒有變，不用再鎖"
    if log and not why.strip():
        raise SystemExit("計畫已經鎖過。要改可以，用 --why 寫下改了什麼、為什麼")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(log + [dict(plan=now, why=why)], ensure_ascii=False, indent=1))
    return f"計畫已鎖：{now}（第 {len(log) + 1} 版）"


def render(folder, num):
    """備忘的 {名稱} 換成數字；{名稱:.1f} 可以指定位數。"""
    show = {k: v for k, v in num.items()}
    return (Path(folder) / "memo.md").read_text(encoding="utf-8").format(**show)


def build(folder):
    out = Path(folder) / "out"
    if not (out / "lock.json").exists():
        raise SystemExit("還沒有鎖計畫：先跑 pipe.py lock")
    num = run(module(folder), load())
    (out / "numbers.json").write_text(json.dumps(dict(inputs=inputs(folder), numbers=num), ensure_ascii=False, indent=1))
    (out / "memo.md").write_text(render(folder, num), encoding="utf-8")
    return num


def verify(folder, num=None):
    """回傳對不上的地方。"""
    out = Path(folder) / "out"
    old, now = json.loads((out / "numbers.json").read_text()), inputs(folder)
    names = dict(plan="計畫", analysis="分析程式", memo="備忘的樣板", est="est.py", lock="套件清單", data="資料")
    bad = [f"{names[k]}和產生數字時不同" for k in now if now[k] != old["inputs"].get(k)]
    new = num or run(module(folder), load())
    if set(new) != set(old["numbers"]):
        return bad + ["重算出來的項目和數字檔不同"]
    bad += [f"重算的 {k} 是 {new[k]:.4f}，數字檔是 {v:.4f}" for k, v in old["numbers"].items() if not np.isclose(new[k], v, rtol=1e-9)]
    if (out / "memo.md").read_text(encoding="utf-8") != render(folder, old["numbers"]):
        bad.append("out/memo.md 和數字檔對不上，有人手改過")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("lock", "build", "verify"):
        sys.exit("用法：pipe.py lock｜build｜verify 資料夾")
    what, folder = sys.argv[1:3]
    if what == "lock":
        print(lock(folder, sys.argv[sys.argv.index("--why") + 1] if "--why" in sys.argv else ""))
    elif what == "build":
        num = build(folder)
        lone = [k for k in num if not re.search(r"_(lo|hi)$", k)]
        print("\n".join(f"  {k:<16} {num[k]:+.3f}" + (f"（{num[k + '_lo']:+.3f}～{num[k + '_hi']:+.3f}）" if k + "_lo" in num else "") for k in lone))
    else:
        bad = verify(folder)
        print("\n".join("✗ " + b for b in bad) or "✓ 資料、計畫、程式、套件都沒變；重算結果相同；備忘和數字檔一致")
        sys.exit(bool(bad))

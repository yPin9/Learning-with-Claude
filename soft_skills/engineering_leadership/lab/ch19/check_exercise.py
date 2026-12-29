"""確認這一題真的能用：現有測試會過、面試官的檢查會抓到兩個錯，修好之後全過。"""
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "solution"))
from interviewer_tests import CHECKS

SRC = (HERE / "exercise/lockers.py").read_text(encoding="utf-8")
FEE = ("late.seconds // 3600", "int(late.total_seconds()) // 3600")
SIZE = [("self.sizes[i] >= size", 'ORDER[self.sizes[i]] >= ORDER[size]'), ("key=lambda i: self.sizes[i]", "key=lambda i: ORDER[self.sizes[i]]"),
        ("FEE_PER_HOUR = 10\n", 'FEE_PER_HOUR = 10\nORDER = {"S": 0, "M": 1, "L": 2}\n')]


def patch(*pairs):
    s = SRC
    for a, b in pairs:
        assert s.count(a) == 1, f"題目被改過，找不到：{a}"
        s = s.replace(a, b)
    return s


def run(code):
    m = types.ModuleType("lockers")
    exec(code, m.__dict__)
    out = []
    for name, f in CHECKS:
        try:
            out.append((name, bool(f(m.Lockers))))
        except Exception as e:  # 候選人的版本可能直接當掉，也算沒過
            out.append((f"{name}（{type(e).__name__}）", False))
    return out


def existing():
    r = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=HERE / "exercise", capture_output=True, text=True)
    return r.returncode == 0 and "Ran 4 tests" in r.stderr


if __name__ == "__main__":
    if len(sys.argv) > 1:  # 檢查一份候選人的 lockers.py
        res = run(Path(sys.argv[1]).read_text(encoding="utf-8"))
        for name, ok in res:
            print("  通過" if ok else "  沒過", name)
        sys.exit(0 if all(ok for _, ok in res) else 1)
    print(f"[題目原樣] 現有的 4 個測試：{'全部通過' if existing() else '失敗'}")
    versions = [("原樣", SRC), ("只修店長回報的", patch(FEE)), ("兩個都修", patch(FEE, *SIZE))]
    results = [(n, run(c)) for n, c in versions]
    print("面試官的檢查" + "".join(f"｜{n}" for n, _ in results))
    for i, (name, _) in enumerate(CHECKS):
        print(f"  {name}" + "".join("｜通過" if r[i][1] else "｜沒過" for _, r in results))
    fails = [sum(not ok for _, ok in r) for _, r in results]
    assert existing() and fails == [3, 2, 0], f"題目壞了：{fails}"

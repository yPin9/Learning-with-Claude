"""你重出的實作題能不能用：uv run python practice-c/exercise_check.py 資料夾
資料夾要有 BRIEF.md、app.py、test_app.py、checks.py、fixed_reported.py、fixed_all.py。
會執行裡面的程式，所以只拿來檢查自己寫的題目。0＝可以用、1＝有問題、2＝沒有檢查。
"""
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

VERSIONS = [("原樣", "app.py"), ("只修回報的", "fixed_reported.py"), ("都修好", "fixed_all.py")]


def load(name, text):
    m = types.ModuleType(name); exec(compile(text, name, "exec"), m.__dict__)
    return m


def old_tests(code, tests):
    """現有的測試對這個版本過不過；零個測試不算過。"""
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "app.py").write_text(code, encoding="utf-8"); (Path(t) / "test_app.py").write_text(tests, encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"], cwd=t, capture_output=True, text=True, timeout=20)
    n = re.search(r"Ran (\d+) test", r.stderr)
    return r.returncode == 0 and n and int(n[1]) > 0


def passed(f, app):
    try: return bool(f(app))
    except Exception: return False              # 當掉也算沒過


def main(folder):
    text = {p: (Path(folder) / p).read_text(encoding="utf-8") for p in ["BRIEF.md", "test_app.py", "checks.py"] + [f for _, f in VERSIONS]}
    checks, bad = load("checks", text["checks.py"]).CHECKS, []
    got = {n: [passed(f, load("app", text[p])) for _, _, f in checks] for n, p in VERSIONS}
    print("面試官的檢查" + "".join(f"｜{n}" for n, _ in VERSIONS))
    for i, (kind, name, _) in enumerate(checks): print(f"  [{kind}] {name}" + "".join("｜通過" if got[n][i] else "｜沒過" for n, _ in VERSIONS))
    for n, p in VERSIONS:
        if not old_tests(text[p], text["test_app.py"]): bad.append(f"現有的測試在「{n}」沒有全過；候選人會以為題目壞了")
    want = {"回報": (False, True, True), "沒人回報": (False, False, True), "本來就對": (True, True, True)}
    for i, (kind, name, _) in enumerate(checks):
        if kind not in want: bad.append(f"不認得的層次「{kind}」")
        elif tuple(got[n][i] for n, _ in VERSIONS) != want[kind]: bad.append(f"「{name}」標成{kind}，三個版本的結果卻不是這樣")
    if miss := [k for k in want if k not in {c[0] for c in checks}]: bad.append(f"少了這幾層：{'、'.join(miss)}")
    brief = text["BRIEF.md"]
    for w, why in (("分鐘", "多少時間"), ("AI", "能不能用 AI 工具"), ("不影響評分", "需要調整時怎麼辦")):
        if w not in brief: bad.append(f"BRIEF.md 沒說{why}")
    if re.search("取件櫃|洗衣店", brief + text["app.py"]): bad.append("還是 Ch 19 那一題，已經公開了")
    print("可以用" if not bad else f"{len(bad)} 個問題"); [print("  -", b) for b in bad]
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：exercise_check.py 資料夾"); sys.exit(2)
    try: sys.exit(main(sys.argv[1]))
    except OSError as e: print(f"{sys.argv[1]}：讀不到，沒有檢查（{type(e).__name__}）"); sys.exit(2)

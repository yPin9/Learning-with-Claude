"""Final Project：產生起點 v1（「全課修完之後的 tabsplit」），寫進 task/base/。只在建題時跑一次；輸出已凍結在 repo 裡。

用法：python make_base.py <輸出資料夾（不可存在）>      例：python make_base.py /tmp/av-scratch/final/v1
      python make_base.py --export <v1 資料夾> <task/base>   把和中性副本不同的檔案抄進 task/base/

v1 = lab/tools/agent-copy.sh 的中性副本
     + 練習 C variants.py 的 fixed（B1–B8；B3 用 Fraction、B2/B8 用整數運算）
     + 練習 B variants.py 的 B9、B10、B11 修法（逐字沿用，不另寫）
     + B12：tests/test_settle.py 的同義反覆換成規格 2、3 的斷言
     + money.py 一處型別收窄：練習 C 的 parse_amount 在 pyright strict（練習 B 的設定）下有 6 個錯誤
       （Decimal.as_tuple() 的指數型別是 int | Literal['n', 'N', 'F']），練習 B 的護欄會擋下練習 C 的修法。
grade.py 的 workspace.add 只會 copyfile，所以 task.json 把這些檔案一個一個列進去，評分基底就是 v1。
"""

import filecmp
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent

_spec = importlib.util.spec_from_file_location("pb_variants", LAB / "practice-b/variants.py")
assert _spec and _spec.loader
pb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pb)

B12_OLD = "    assert len(transfers) == len(settle(balances))\n"
B12_NEW = ("    # 規格 2、3：每筆大於 0；三個非零淨額 → 最多 2 筆\n"
           "    assert all(t.minor > 0 for t in transfers)\n"
           "    assert len(transfers) <= 2\n")
NARROW_OLD = "    sign, digits, e = d.as_tuple()  # 例：-12.50 -> (1, (1, 2, 5, 0), -2)；這裡 e 一定是整數\n"
NARROW_NEW = ("    sign, digits, e = d.as_tuple()  # 例：-12.50 -> (1, (1, 2, 5, 0), -2)；這裡 e 一定是整數\n"
              "    if not isinstance(e, int):  # 上面已排除 NaN／Infinity；這行讓 pyright strict 知道 e 是 int\n"
              "        raise ValueError(f\"not a finite number: {text!r}\")\n")


def build(dest: pathlib.Path) -> None:
    if dest.exists():
        sys.exit(f"make_base: {dest} 已存在")
    with tempfile.TemporaryDirectory() as tmp:
        neutral = pathlib.Path(tmp) / "neutral"
        subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(neutral)], check=True, capture_output=True)
        subprocess.run([sys.executable, str(LAB / "practice-c/variants.py"), str(neutral), str(dest), "fixed"], check=True)
    for bug in ("B9", "B10", "B11"):
        for path, old, new in pb.FIX[bug]:
            pb.edit(dest, path, old, new)
    pb.edit(dest, "tests/test_settle.py", B12_OLD, B12_NEW)
    pb.edit(dest, "src/tabsplit/money.py", NARROW_OLD, NARROW_NEW)


def export(v1: pathlib.Path, out: pathlib.Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        neutral = pathlib.Path(tmp) / "neutral"
        subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(neutral)], check=True, capture_output=True)
        for p in sorted(v1.rglob("*")):
            rel = p.relative_to(v1)
            if not p.is_file() or "__pycache__" in rel.parts:
                continue
            if not (neutral / rel).exists() or not filecmp.cmp(p, neutral / rel, shallow=False):
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, out / rel)
                print(rel)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--export"]:
        export(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))
    elif len(sys.argv) == 2:
        build(pathlib.Path(sys.argv[1]))
    else:
        sys.exit(__doc__)

"""Ch 46 自己加的第五個狀態：在「練習 B + 練習 C 參考解答」上補完剩下的紅燈。不是任何練習的參考解答。

用法：python fix_rest.py <repo> [--config-only]（就地修改；只用在 make_states.sh 建的 scratch 副本上）
  --config-only：只做 5、6 兩處設定放寬（負向控制：放寬後的 gate 在 bug 還在時仍要紅）
六處改動，前四處是程式，後兩處動到受保護路徑（guardrails/protected.txt 列的設定檔），真實流程要人審：
  1. B9   api.py：eval → int()。這是移除功能（docstring 說權重可以寫算式），要產品負責人點頭（Ch 29）
  2. B10  MAX_PARTICIPANTS 搬到 money.py；allocate 從 money 取；api 的函式內 import 移到檔頭
  3. B11  pyproject.toml：刪掉 report extra（依賴的套件在 PyPI 上不存在）
  4. 型別 money.py：as_tuple() 的指數型別是 int | Literal['n','N','F']；練習 C 的修法在 strict 下有 6 個錯。
          前一行已排除非有限數，所以加 isinstance 縮小型別，行為不變
  5. 設定 pyrightconfig.json：strict 只套 src/，tests/ 用 standard。練習 C 的 property 測試在 strict 下有 205 個錯
  6. 設定 ruff.toml：tests/ 允許 PLC0415（練習 C 的 tests/ref_fx.py 在函式內 import ROUND_HALF_UP：那是 Ch 20 刻意寫錯的參考實作）
"""

import json
import pathlib
import sys


def sub(path: pathlib.Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        sys.exit(f"fix_rest: {path.name} 裡找不到預期的內容，拒絕修改：{old[:40]!r}")
    path.write_text(text.replace(old, new, 1))


def relax_config(repo: pathlib.Path) -> None:
    cfg = json.loads((repo / "pyrightconfig.json").read_text())
    cfg["typeCheckingMode"], cfg["strict"] = "standard", ["src"]
    (repo / "pyrightconfig.json").write_text(json.dumps(cfg, indent=2) + "\n")
    sub(repo / "ruff.toml", '"tests/**" = ["S101", "ANN"]', '"tests/**" = ["S101", "ANN", "PLC0415"]')


def main(repo: pathlib.Path) -> None:
    src = repo / "src/tabsplit"
    sub(src / "api.py", "MAX_PARTICIPANTS = 50\n\n", "")
    sub(src / "api.py", "from http.server import BaseHTTPRequestHandler, HTTPServer\n",
        "from http.server import BaseHTTPRequestHandler, HTTPServer\n\n"
        "from tabsplit.allocate import allocate\nfrom tabsplit.money import parse_amount\n")
    sub(src / "api.py", "        from tabsplit.allocate import allocate\n        from tabsplit.money import parse_amount\n\n", "")
    sub(src / "api.py", "        # 權重允許寫成簡單算式，例如 \"1/2*2\"\n", "")
    sub(src / "api.py", 'int(eval(body["weights"][n]))', 'int(body["weights"][n])')
    sub(src / "money.py", "MAX_MINOR_DIGITS = 4300\n", "MAX_MINOR_DIGITS = 4300\nMAX_PARTICIPANTS = 50\n")
    sub(src / "allocate.py", "from tabsplit.api import MAX_PARTICIPANTS\n", "from tabsplit.money import MAX_PARTICIPANTS\n")
    sub(src / "money.py", "    sign, digits, e = d.as_tuple()  # 例",
        "    sign, digits, e = d.as_tuple()\n    if not isinstance(e, int):  # 上面已排除 NaN/Infinity；這行只為了讓型別檢查器知道\n"
        "        raise ValueError(f\"not a finite number: {text!r}\")\n    # 例")
    sub(repo / "pyproject.toml", '[project.optional-dependencies]\nreport = ["py-banker-rounding>=1.2"]\n\n', "")
    relax_config(repo)


if __name__ == "__main__":
    if "--config-only" in sys.argv:
        relax_config(pathlib.Path(sys.argv[1]))
    else:
        main(pathlib.Path(sys.argv[1]))

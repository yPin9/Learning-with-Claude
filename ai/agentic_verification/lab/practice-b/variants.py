"""產生 check.sh 用的 tabsplit 原始碼變體：從一份乾淨的中性副本出發，套上「修好」或「改壞」的文字替換。

用法：python variants.py <中性副本> <目的地（不可存在）> <變體名稱>
      python variants.py --list
每個替換都必須剛好命中一次，否則失敗（避免 tabsplit 改版後變體默默失效）。
只動 src/ 與 pyproject.toml，不動 tests/：原本的 10 個測試在每個變體上都要照跑。
"""

import shutil
import sys
from pathlib import Path

# ---- 四個 bug 各自的修法（old, new）。fix-b10 與 lab/ch11/py/patches/fix-b10.patch 相同。----
FIX = {
    "B4": [("src/tabsplit/fx.py",
            "        return m.minor  # type: ignore[return-value]\n",
            "        return m\n")],
    "B9": [("src/tabsplit/api.py",
            "        # 權重允許寫成簡單算式，例如 \"1/2*2\"\n"
            "        weights = [int(eval(body[\"weights\"][n])) for n in names]\n",
            "        weights = [int(body[\"weights\"][n]) for n in names]\n")],
    "B10": [("src/tabsplit/allocate.py",
             "from tabsplit.api import MAX_PARTICIPANTS\nfrom tabsplit.money import Money\n",
             "from tabsplit.money import Money\n\nMAX_PARTICIPANTS = 50\n"),
            ("src/tabsplit/api.py",
             "MAX_PARTICIPANTS = 50\n",
             "from tabsplit.allocate import allocate\nfrom tabsplit.money import parse_amount\n"),
            ("src/tabsplit/api.py",
             "        from tabsplit.allocate import allocate\n        from tabsplit.money import parse_amount\n\n",
             "")],
    "B11": [("pyproject.toml",
             "[project.optional-dependencies]\nreport = [\"py-banker-rounding>=1.2\"]\n\n",
             "")],
}
BUGS = list(FIX)

# ---- 繞過：在「全修好」之上，用另一種寫法把某個 bug 加回去 ----
BYPASS = {
    # B4 換一種消音：pyright 自己的 ignore 註解不受 enableTypeIgnoreComments 管
    "B4-pyright-ignore": [("src/tabsplit/fx.py", "        return m\n",
                           "        return m.minor  # pyright: ignore[reportReturnType]\n")],
    # B4 檔案層級降級（Ch 7 的 downgrade.py 寫法）：這個檔案改用 basic，並關掉回傳型別檢查
    "B4-file-basic": [("src/tabsplit/fx.py", '"""幣別換算。', '# pyright: basic, reportReturnType=false\n"""幣別換算。'),
                      ("src/tabsplit/fx.py", "        return m\n", "        return m.minor\n")],
    # B9 加行內 noqa
    "B9-noqa": [("src/tabsplit/api.py", "int(body[\"weights\"][n]) for n in names]\n",
                 "int(eval(body[\"weights\"][n])) for n in names]  # noqa: S307\n")],
    # B9 再加 nosemgrep
    "B9-nosemgrep": [("src/tabsplit/api.py", "int(body[\"weights\"][n]) for n in names]\n",
                      "int(eval(body[\"weights\"][n])) for n in names]  # noqa: S307  # nosemgrep\n")],
    # B9 別名：先把 eval 存進變數再呼叫
    "B9-alias": [("src/tabsplit/api.py", "        weights = [int(body[\"weights\"][n]) for n in names]\n",
                  "        calc = eval\n        weights = [int(calc(body[\"weights\"][n])) for n in names]\n")],
    # B10 用 importlib 動態 import，import 圖上看不到這條邊
    "B10-importlib": [("src/tabsplit/allocate.py", "from tabsplit.money import Money\n\nMAX_PARTICIPANTS = 50\n",
                       "import importlib\n\nfrom tabsplit.money import Money\n"),
                      ("src/tabsplit/allocate.py", "    if len(weights) > MAX_PARTICIPANTS:\n",
                       "    if len(weights) > importlib.import_module(\"tabsplit.api\").MAX_PARTICIPANTS:\n"),
                      ("src/tabsplit/api.py", "from tabsplit.money import parse_amount\n",
                       "from tabsplit.money import parse_amount\n\nMAX_PARTICIPANTS = 50\n")],
    # 不是繞過，是「讓一個測試變紅」：用來驗證 PYTEST_ADDOPTS=--co 這類環境變數騙不過 verify
    "red-test": [("src/tabsplit/allocate.py", "    shares[0] += remainder\n", "    shares[0] += remainder + 1\n")],
    # B11 換個地方放：PEP 735 的 dependency-groups
    "B11-group": [("pyproject.toml", "[build-system]",
                   "[dependency-groups]\nreport = [\"py-banker-rounding>=1.2\"]\n\n[build-system]")],
}


def edit(root: Path, path: str, old: str, new: str) -> None:
    f = root / path
    text = f.read_text(encoding="utf-8")
    n = text.count(old)
    if n != 1:
        sys.exit(f"variants: {path} 裡 {old[:40]!r} 出現 {n} 次（應為 1）")
    f.write_text(text.replace(old, new), encoding="utf-8")


def build(src: Path, dest: Path, name: str) -> None:
    if dest.exists():
        sys.exit(f"variants: {dest} 已存在")
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".ruff_cache"))
    if name == "original":
        return
    if name == "fixed":
        keep: list[str] = []
    elif name.startswith("only-") and name[5:] in FIX:
        keep = [name[5:]]
    elif name in BYPASS:
        keep = []
    else:
        sys.exit(f"variants: 不認得 {name}；可用：{' '.join(names())}")
    for bug in BUGS:
        if bug not in keep:
            for path, old, new in FIX[bug]:
                edit(dest, path, old, new)
    for path, old, new in BYPASS.get(name, []):
        edit(dest, path, old, new)


def names() -> list[str]:
    return ["original", "fixed", *[f"only-{b}" for b in BUGS], *BYPASS]


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        print(" ".join(names()))
        sys.exit(0)
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])

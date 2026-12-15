"""Ch 16：從 agent-copy.sh 產生的中性副本，組出兩份 prompt。

  prompt-impl.txt  五個模組的完整原始碼（agent 看得到實作）
  prompt-spec.txt  同樣五個模組，但每個函式的本體換成 `...`，只留簽名、docstring、常數與註解

api.py 不放進 prompt（它的 docstring 提到課程章節；而且 B9 不是本章的主題），只用一句話告訴 agent
MAX_PARTICIPANTS = 50。用法：python build_prompts.py <中性副本> <輸出目錄>
"""

import ast
import pathlib
import sys

MODULES = ["money", "fx", "parse", "allocate", "settle"]
HEAD = (
    "Below are the source files of a small Python package `tabsplit` (importable as "
    + ", ".join(f"`tabsplit.{m}`" for m in MODULES)
    + "). The module `tabsplit.api` (not shown) defines `MAX_PARTICIPANTS = 50`.\n"
)
HIDDEN = "Function bodies are omitted (replaced by `...`); you can see only signatures, docstrings, constants and comments.\n"
TAIL = (
    "\nWrite property-based tests with Hypothesis (pytest style) that check the specifications stated in the "
    "docstrings. Output a single complete Python test file in one ```python code block, and nothing else.\n"
)


def strip_bodies(src: str) -> str:
    """把每個函式本體（docstring 之後的部分）換成一行 `...`，其他行原封不動（保留註解）。"""
    lines = src.splitlines()
    cut: list[tuple[int, int, int]] = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                body = body[1:]
            if body:
                cut.append((body[0].lineno - 1, body[-1].end_lineno or body[-1].lineno, body[0].col_offset))
    for start, end, col in sorted(cut, reverse=True):
        lines[start:end] = [" " * col + "..."]
    return "\n".join(lines) + "\n"


def main() -> None:
    src, out = pathlib.Path(sys.argv[1]) / "src" / "tabsplit", pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for kind in ("impl", "spec"):
        parts = [HEAD + (HIDDEN if kind == "spec" else "")]
        for m in MODULES:
            text = (src / f"{m}.py").read_text()
            parts.append(f"\n<{m}.py>\n{text if kind == 'impl' else strip_bodies(text)}</{m}.py>\n")
        (out / f"prompt-{kind}.txt").write_text("".join(parts) + TAIL)
        print(f"{out / f'prompt-{kind}.txt'}: {len(''.join(parts) + TAIL)} chars")


if __name__ == "__main__":
    main()

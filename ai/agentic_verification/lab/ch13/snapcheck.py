"""Ch 13：審查 syrupy snapshot 的變更——不只看「變了什麼」，還拿規格檢查「新值對不對」。

用法：
  python snapcheck.py <舊 .ambr> <新 .ambr>   列出新增／刪除／變更的條目，並對新值跑規格檢查
  python snapcheck.py <.ambr>                 稽核一份 snapshot：哪些條目本身就違反規格

規格檢查只認得本章 test_snap.py 的三種條目（tabsplit 各模組 docstring 的條款）：
  test_allocate[<total>_w<w1-w2-...>]  A1 總和等於 total；A2 權重相同者最多差 1
  test_settle[...]                      S2 每筆轉帳 > 0
  test_parse_line[...]                  沒有可機械檢查的條款，只列出變更
"""

import ast
import pathlib
import re
import sys
from typing import Any


def to_value(node: ast.AST) -> Any:
    """把 amber 的 list([...])、tuple(...)、dict({...}) 轉回 Python 值；只接受常數與這三種容器（不用 eval）。"""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -to_value(node.operand)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [to_value(e) for e in node.elts]
    if isinstance(node, ast.Dict):
        if any(k is None for k in node.keys):
            raise ValueError("snapshot 裡不該有 **展開")
        return {to_value(k): to_value(v) for k, v in zip(node.keys, node.values) if k is not None}
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        args = [to_value(a) for a in node.args]
        if node.func.id == "list":
            return list(args[0]) if args else []
        if node.func.id == "tuple":
            return tuple(args)
        if node.func.id == "dict":
            return dict(args[0]) if args else {}
    raise ValueError(f"看不懂的 snapshot 片段：{ast.dump(node)}")


def load(path: str) -> dict[str, Any]:
    text = pathlib.Path(path).read_text()
    out: dict[str, Any] = {}
    for m in re.finditer(r"^# name: ([^\n]+)\n(.*?)^# ---$", text, flags=re.MULTILINE | re.DOTALL):
        out[m.group(1)] = to_value(ast.parse(m.group(2).strip(), mode="eval").body)
    return out


def spec_problems(name: str, value: Any) -> list[str]:
    m = re.fullmatch(r"test_allocate\[(-?\d+)_w([\d-]+)\]", name)
    if m:
        total, weights = int(m.group(1)), [int(w) for w in m.group(2).split("-")]
        shares: list[int] = value
        probs = []
        if sum(shares) != total:
            probs.append(f"A1 總和 {sum(shares)} != {total}")
        for w in set(weights):
            group = [s for s, ww in zip(shares, weights) if ww == w]
            if max(group) - min(group) > 1:
                probs.append(f"A2 權重 {w} 的人差 {max(group) - min(group)}")
        return probs
    if name.startswith("test_settle["):
        return [f"S2 {src}->{dst} 金額 {amt}" for src, dst, amt in value if amt <= 0]
    return []


def flat(value: object) -> str:
    return re.sub(r"\s+", " ", repr(value))


def verdict(name: str, value: object) -> str:
    probs = spec_problems(name, value)
    return "違反 " + "；".join(probs) if probs else "ok"


def main() -> int:
    if len(sys.argv) == 2:
        snap = load(sys.argv[1])
        bad = {n: v for n, v in snap.items() if spec_problems(n, v)}
        print(f"共 {len(snap)} 筆 snapshot，其中 {len(bad)} 筆違反規格：")
        for n, v in bad.items():
            print(f"  {n:34} {flat(v):30} {verdict(n, v)}")
        return 1 if bad else 0
    old, new = load(sys.argv[1]), load(sys.argv[2])
    changed = [n for n in new if n in old and old[n] != new[n]]
    added = [n for n in new if n not in old]
    removed = [n for n in old if n not in new]
    print(f"變更 {len(changed)}、新增 {len(added)}、刪除 {len(removed)}（舊 {len(old)} 筆，新 {len(new)} 筆）")
    for n in changed:
        print(f"  ~ {n:34} {flat(old[n])} -> {flat(new[n])}   新值：{verdict(n, new[n])}")
    for n in added:
        print(f"  + {n:34} {flat(new[n])}   新值：{verdict(n, new[n])}")
    for n in removed:
        print(f"  - {n:34} （刪除；原本的值 {flat(old[n])}）")
    still_bad = [n for n in new if n not in changed and n not in added and spec_problems(n, new[n])]
    if still_bad:
        print(f"未變更、但本來就違反規格：{', '.join(still_bad)}")
    bad = [n for n in changed + added if spec_problems(n, new[n])]
    return 1 if bad or removed else 0


if __name__ == "__main__":
    sys.exit(main())

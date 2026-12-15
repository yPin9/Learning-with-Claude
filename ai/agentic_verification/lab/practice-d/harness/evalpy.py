"""在一個 `dafny translate py --include-runtime` 的輸出資料夾裡呼叫 Pre/Post 或 Allocate。

用法：python -I evalpy.py <翻譯輸出資料夾> spec|impl
stdin 每行一個 JSON：spec 模式是 [total, w, a]（a 可為 null，只算 Pre），impl 模式是 [total, w]。
stdout 每行一個 JSON：spec 模式回 [Pre, Post 或 null]，impl 模式回 Allocate 的輸出。
每個翻譯結果的模組名稱都叫 module_，所以一個資料夾一個行程（spec_check.py 負責開）。
"""
import json
import sys

sys.path.insert(0, sys.argv[1])
import _dafny  # noqa: E402  Dafny 的 Python runtime
from module_ import default__ as D  # noqa: E402

S = _dafny.Seq
for line in sys.stdin:
    q = json.loads(line)
    if sys.argv[2] == "spec":
        t, w, a = q
        pre = bool(D.Pre(t, S(w)))
        post = bool(D.Post(t, S(w), S(a))) if (a is not None and pre) else None
        print(json.dumps([pre, post]))
    else:
        t, w = q
        print(json.dumps([int(x) for x in D.Allocate(t, S(w))]))
    sys.stdout.flush()

"""從一份好的 provenance 產生四份壞的變體，給 check_provenance.py 當負向控制。

用法：python make_bad.py <good.json> <輸出目錄>
"""

import copy
import json
import pathlib
import sys

good = json.load(open(sys.argv[1], encoding="utf-8"))
out = pathlib.Path(sys.argv[2])


def variant(name, mutate):
    st = copy.deepcopy(good)
    mutate(st)
    (out / f"bad-{name}.json").write_text(json.dumps(st, indent=2), encoding="utf-8")


rd = lambda st: st["predicate"]["runDetails"]  # noqa: E731
bd = lambda st: st["predicate"]["buildDefinition"]  # noqa: E731
# 1. 在開發者筆電上建的，卻自稱是 release
variant("laptop-builder", lambda st: rd(st)["builder"].update(id="https://example.com/builders/dev-laptop"))
# 2. 建置時多吃了一個外部參數（有人塞了一個 patch）
variant("extra-param", lambda st: bd(st)["externalParameters"].update(patch="https://example.com/p/1.diff"))
# 3. 缺必要欄位 builder.id
variant("no-builder-id", lambda st: rd(st)["builder"].pop("id"))
# 4. 把原始 session UUID 與工作目錄寫進 invocationId
variant("leak", lambda st: rd(st)["metadata"].update(invocationId="/Users/alice/.claude/0b6f3c2e-5d41-4a8e-9c7a-2f1e8d9b4a60"))
print("\n".join(sorted(p.name for p in out.glob("bad-*.json"))))

"""找出「要修它，得先有它」的循環。用法：python -m ch07.cycles [圖.json]"""
import json
import sys
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent


def edges(nodes, kinds):
    if not nodes:
        raise ValueError("圖是空的，不能當成沒有循環")
    out = {n: [d for k in kinds for d in v.get(k, [])] for n, v in nodes.items()}
    lost = sorted({d for ds in out.values() for d in ds} - set(out))
    if lost:
        raise ValueError(f"有人依賴它，清單裡卻沒有：{', '.join(lost)}")
    return out


def cycles(graph):
    """列出所有不重複的簡單循環。圖小，用深度優先就夠。"""
    order, found = {n: i for i, n in enumerate(graph)}, []

    def walk(start, here, path):
        for nxt in graph[here]:
            if nxt == start:
                found.append([*path, start])
            elif order[nxt] > order[start] and nxt not in path:     # 只從編號最小的點出發，避免重複
                walk(start, nxt, [*path, nxt])

    for n in graph:
        walk(n, n, [n])
    return found


def show(title, nodes, kinds):
    got = cycles(edges(nodes, kinds))
    print(f"[{title}] {len(got)} 個循環")
    for c in got:
        print("  " + " → ".join(c))
    return got


if __name__ == "__main__":
    if len(sys.argv) > 1:                             # 檢查自己的圖：有循環就以 1 結束
        sys.exit(bool(show(sys.argv[1], json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["nodes"], ("run", "fix"))))
    nodes = json.loads((HERE / "recovery.json").read_text(encoding="utf-8"))["nodes"]
    assert not show("只看平常運作", nodes, ("run",))
    assert show("加上修復時要靠的東西", nodes, ("run", "fix"))
    cut = deepcopy(nodes)
    cut["執行手冊"]["run"] = []                         # 手冊每天匯出一份到每個人的筆電
    cut["告警通知"]["run"] = []                         # 告警改走不經過自家資料庫的外部服務
    assert not show("手冊有離線副本、告警走外部服務", cut, ("run", "fix"))
    del cut["監控"]
    try:
        show("把監控從清單刪掉", cut, ("run", "fix"))
    except ValueError as e:
        print(f"[把監控從清單刪掉] 拒絕計算：{e}")

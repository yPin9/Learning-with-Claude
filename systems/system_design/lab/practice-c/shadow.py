"""影子比對：同一批檔案餵舊匯入器與你的轉接層，差異照長相分堆。用法：uv run python practice-c/shadow.py practice-c/mine [最近幾晚]"""
import importlib.util
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [".", "practice-c"]
import feed
import legacy
from sdlab.stats import table


def load(folder):
    spec = importlib.util.spec_from_file_location("adapter_under_test", Path(folder) / "adapter.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod.read


def same(e): return e["tracking_no"], e["status"], e["occurred_at"].removesuffix(":00+08:00").replace("T", " "), e["cod"]


def diff(old, new):
    """先把完全一樣的配掉，剩下的用單號配對，說出哪一欄不同。回傳 [(長相, 舊, 新)]。"""
    a, b = Counter(old), Counter(new); left, right, out = list((a - b).elements()), list((b - a).elements()), []
    for o in left:
        n = min((x for x in right if x[0] == o[0]), key=lambda x: sum(p != q for p, q in zip(o, x)), default=None)
        if n is None: out.append(("新的少了這筆", o, None)); continue
        right.remove(n); d = [f for f, p, q in zip(("單號", "狀態", "時間", "代收"), o, n) if p != q]
        out.append(("、".join(d) + "不同" + (f"：{o[1]} → {n[1]}" if d == ["狀態"] else ""), o, n))
    return out + [("新的多了這筆", None, n) for n in right]


def compare(read, files, old=legacy.run):
    """回傳 (舊的共幾筆, 長相計數, 每種長相的第一個例子)。"""
    total, heap, first = 0, Counter(), {}
    for name, lines in files.items():
        o = old("企鵝冷鏈", name, lines); total += len(o)
        for s, x, y in diff(o, [same(e) for e in read(name, lines)[0]]): heap[s] += 1; first.setdefault(s, (name, x, y))
    return total, heap, first


def main(folder, nights=None):
    files = feed.history()
    if nights: files = dict(list(files.items())[-int(nights):])
    total, heap, first = compare(load(folder), files)
    print(f"[影子比對] {len(files)} 個檔，舊的產生 {total:,} 筆，不同 {sum(heap.values()):,} 筆，{len(heap)} 種長相")
    if heap: table([(k, c, first[k][0], str((first[k][1] or first[k][2])[0])) for k, c in heap.most_common()], ["長相", "筆數", "第一次出現", "單號"], right=(1,))
    return 0 if total else 2


if __name__ == "__main__": sys.exit(main(*sys.argv[1:]) if len(sys.argv) > 1 else "用法：給一個資料夾")

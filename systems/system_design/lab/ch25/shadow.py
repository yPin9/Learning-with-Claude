"""影子比對：同一份檔案餵新舊兩個解析器，只比不送。差異照「長相」分堆，由人判定；有沒判定的堆就是紅的。"""
import sys
from collections import Counter

sys.path.insert(0, ".")
from ch25 import feed, parsers
from sdlab.doc import Report
from sdlab.stats import table

FIELDS = ("單號", "狀態", "時間")


def attempt(parse, line):
    try: return parse(line)
    except ValueError: return None


def same_time(t): return t.replace("T", " ").removesuffix("+08:00")          # 只差寫法、不差意思的，先統一


def pairs(new, late=()):
    """逐行配對。配對鍵是（檔名, 行號），不用內容，免得錯的那一筆配不到。late：新的那邊還沒讀到的檔案。"""
    for name, lines in feed.files().items():
        for i, line in enumerate(lines):
            yield (name, i), line, attempt(parsers.old, line), (Ellipsis if name in late else attempt(new, line))


def shape(line, o, n, tidy):
    """差異的長相，拿來分堆。一樣就回傳 None。"""
    if n is Ellipsis: return "新的還沒有這筆"
    if n is None: return "新的讀不懂" + ("：民國年" if line.split("|")[2][4] != "/" else "")
    if tidy: o, n = (*o[:2], same_time(o[2])), (*n[:2], same_time(n[2]))
    d = [f for f, a, b in zip(FIELDS, o, n) if a != b]
    if not d: return None
    return "、".join(d) + "不同" + (f"：{o[1]} → {n[1]}（原文「{line.split('|')[1]}」）" if d == ["狀態"] else "")


VERDICT = {"新的讀不懂：民國年": "新的錯", "單號不同": "新的錯", "狀態不同：delivered → unknown（原文「已送達.」）": "新的錯",
           "狀態不同：delivered → unknown（原文「已送達管理室待領」）": "兩邊都不對", "狀態不同：delivered → at_dest_hub（原文「已送達管理室待領」）": "舊的錯",
           "新的還沒有這筆": "時間差"}


def compare(title, new, tidy=True, late=()):
    heap, total = Counter(), 0
    for _, line, o, n in pairs(new, late):
        total += 1; s = shape(line, o, n, tidy)
        if s: heap[s] += 1
    print(f"[{title}] {total:,} 筆，不同 {sum(heap.values()):,} 筆（{sum(heap.values()) / total:.1%}）")
    if heap: table([(k, c, VERDICT.get(k, "還沒有人判定")) for k, c in heap.most_common()][:6], ["長相", "筆數", "判定"], right=(1,))
    return heap


def gate(name, heap, total):
    """可以往下一步嗎：每一堆都有人判定，而且沒有「新的錯」。什麼都沒比到也不行。"""
    r = Report(name)
    if total: r.need(total >= 1_000, f"只比了 {total} 筆，至少要 1,000")
    for k in heap:
        r.need(k in VERDICT, f"沒有人判定：{k}")
        r.need(VERDICT.get(k) not in ("新的錯", "兩邊都不對"), f"新的要修：{k}")
    return r.finish()


def main():
    n = sum(map(len, feed.files().values()))
    compare("第一次：直接比", parsers.new_v1, tidy=False)
    one = compare("第二次：時間寫法先統一", parsers.new_v1); assert gate("第一版", one, n) == 1
    compare("第三次：新的改過；最後一個檔還沒輪到新的讀", parsers.new_v2, late=("SQ20261224.txt",))
    two = compare("第四次：等新的讀完再比同一批", parsers.new_v2); assert gate("第二版", two, n) == 0
    assert gate("昨天影子沒有跑", {}, 0) == 2


if __name__ == "__main__": main()

"""把 Ch 26 的實作改寫成「include 你的 Spec.dfy」的版本，給 check.sh 做方法層級的驗證。

用法：python -I mutants.py <輸出資料夾>
來源（不複製、每次從 Ch 26 重新產生，Ch 26 改了這裡跟著變）：
  b1       lab/ch26/broken/alloc_b1.dfy  零頭全給第 0 人（tabsplit 的 B1 寫法）
  zero     lab/ch26/alloc.dfy            零頭一人一個、從第 0 人發起（權重 0 的人也可能拿到）
  nonprop  lab/ch26/alloc_full.dfy       零頭只發給權重 > 0 的人，但不看份額的小數（不按比例）
  quota    lab/ch26/alloc_quota.dfy      零頭只發給份額有小數的人（正確，滿足 quota）
改寫三步：
  1. 刪掉檔案自己的 Sum 與 Fair 定義（改用 Spec.dfy 的）
  2. method Allocate 的標頭換成 requires Pre(total, w) ensures Post(total, w, a)
  3. 其餘輔助宣告（lemma/function）加上 Mut_ 前綴，避免和你在 Spec.dfy 取的名字撞名
本體與證明一字不動。
"""
import pathlib
import re
import sys

CH26 = pathlib.Path(__file__).resolve().parents[2] / "ch26"
SOURCES = {
    "b1": CH26 / "broken" / "alloc_b1.dfy",
    "zero": CH26 / "alloc.dfy",
    "nonprop": CH26 / "alloc_full.dfy",
    "quota": CH26 / "alloc_quota.dfy",
}
HEADER = ("method Allocate(total: int, w: seq<int>) returns (a: seq<int>)\n"
          "  requires Pre(total, w)\n"
          "  ensures Post(total, w, a)\n")


def drop_block(src: str, start_rx: str) -> str:
    """刪掉從 start_rx 開始、到第一個頂層 } 為止的宣告。"""
    m = re.search(start_rx, src, re.M)
    if not m:
        raise SystemExit(f"找不到 {start_rx}")
    k, depth = src.index("{", m.end()), 0
    while True:
        depth += {"{": 1, "}": -1}.get(src[k], 0)
        k += 1
        if depth == 0:
            break
    return src[:m.start()] + src[k:].lstrip("\n")


def rewrite(src: str) -> str:
    src = drop_block(src, r"^function Sum\b")
    src = drop_block(src, r"^ghost predicate Fair\b")
    m = re.search(r"^method Allocate\b.*?(?=^\{)", src, re.M | re.S)
    src = src[:m.start()] + HEADER + src[m.end():]
    names = set(re.findall(r"^(?:ghost\s+)?(?:lemma|function|predicate)\s+(\w+)", src, re.M))
    for n in sorted(names):
        src = re.sub(rf"\b{n}\b", f"Mut_{n}", src)
    return 'include "Spec.dfy"\n\n' + src


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, path in SOURCES.items():
        (out / f"{name}.dfy").write_text(rewrite(path.read_text()))

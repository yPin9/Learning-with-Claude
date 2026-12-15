"""練習 D：在具體輸入上「執行」規格，判斷它擋下了誰、放過了誰。check.sh 呼叫它；也可以單獨跑。

用法：python -I spec_check.py --spec <你的 Spec 翻譯資料夾> --proposed <Proposed 翻譯資料夾>
        --impl 名稱=<翻譯資料夾> ... [--holes holes.txt]
輸出：每個檢查項一行 ITEM<TAB>編號<TAB>0/1<TAB>說明<TAB>未達原因，由 check.sh 排版計分。

為什麼用執行而不是證明：方法驗證失敗可能只是證明寫得不夠（Ch 26：證明失敗 ≠ 程式錯），
所以「規格擋下某個錯誤實作」在這裡的定義是：找得到一組合法輸入，錯誤實作的輸出讓你的 Post 為假。
Pre/Post 是你在 Dafny 裡寫的同一份定義，經 `dafny translate py` 編譯，不是另外手抄的 Python 版。
網格：total ∈ [-30, 30]、1–4 人、權重 0..3、權重和 > 0，共 20,496 組（同 Ch 26 quota_check.py）。這是測試，不是證明。
"""
import argparse
import itertools
import json
import pathlib
import re
import subprocess
import sys

EVAL = pathlib.Path(__file__).resolve().parent / "evalpy.py"
GRID = [(t, list(w)) for k in (1, 2, 3, 4) for w in itertools.product(range(4), repeat=k)
        if sum(w) > 0 for t in range(-30, 31)]
GRID.sort(key=lambda q: (len(q[1]), abs(q[0]), q[0] < 0, sum(q[1]), q[1]))   # 先試小的，見證比較好讀

# 已知正確的輸出（每一組都同時滿足總和、同權重最多差 1、權重 0 拿 0、quota）。
# 同一個輸入列兩種答案：最大餘數法（LR）與累積捨入（Ch 26 haiku 交出的演算法）不一定相同，規格兩個都要收。
POSITIVE = [
    (1001, [1, 1, 1], [334, 334, 333], "LR／Ch 26 alloc.dfy"), (1001, [1, 1, 1], [333, 334, 334], "累積捨入"),
    (-10, [1, 1, 1], [-3, -3, -4], "LR"), (-10, [1, 1, 1], [-4, -3, -3], "累積捨入"),
    (1, [0, 1, 1], [0, 1, 0], "LR"), (1, [0, 1, 1], [0, 0, 1], "累積捨入"),
    (100, [1, 2, 3], [17, 33, 50], "LR"), (100, [1, 2, 3], [16, 34, 50], "累積捨入"),
    (2, [4, 1, 3], [1, 0, 1], "LR／累積捨入"), (2, [4, 1, 3], [1, 1, 0], "Ch 26 alloc_quota.dfy"),
    (6, [2, 1, 1], [3, 2, 1], "LR"), (6, [2, 1, 1], [3, 1, 2], "累積捨入"),
    (0, [0, 1], [0, 0], "零元"), (7, [5], [7], "一個人"),
    (1, [3, 2], [1, 0], "LR"), (1, [3, 2], [0, 1], "累積捨入：權重大的反而少拿，仍在 quota 內"),
]


def run_eval(pydir, mode, queries):
    p = subprocess.run([sys.executable, "-I", str(EVAL), pydir, mode], capture_output=True, text=True,
                       input="".join(json.dumps(q) + "\n" for q in queries))
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip().splitlines()[-1] if p.stderr.strip() else f"exit {p.returncode}")
    return [json.loads(x) for x in p.stdout.splitlines()]


def lr(t, w):
    """最大餘數法：先發 floor，零頭依小數部分由大到小一人一個，同分取前面的人。"""
    ws = sum(w)
    a = [t * x // ws for x in w]
    order = sorted(range(len(w)), key=lambda k: (-(t * w[k] % ws), k))
    for k in order[:t - sum(a)]:
        a[k] += 1
    return a


def fair(w, a):
    return all(a[i] - a[j] <= 1 for i in range(len(w)) for j in range(len(w)) if w[i] == w[j])


def zero_ok(w, a):
    return all(y == 0 for x, y in zip(w, a) if x == 0)


def quota(t, w, a):
    ws = sum(w)
    return all(ws * y - ws < t * x < ws * y + ws for x, y in zip(w, a))


def item(id_, ok, what, why=""):
    print(f"ITEM\t{id_}\t{0 if ok else 1}\t{what}\t{why}")


def parse_holes(path):
    holes = {}
    for n, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"([ABC])\s+(-?\d+)\s+(\[[-\d,\s]*\])(?:\s+(\[[-\d,\s]*\]))?", line)
        if not m:
            holes.setdefault("?", []).append(f"第 {n} 行格式不對：{line}")
            continue
        holes.setdefault(m[1], []).append((int(m[2]), json.loads(m[3]), json.loads(m[4]) if m[4] else None))
    return holes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--proposed")
    ap.add_argument("--impl", action="append", default=[])
    ap.add_argument("--holes")
    args = ap.parse_args()
    impls = dict(x.split("=", 1) for x in args.impl)

    # K2：Pre 不能把合法輸入排除掉（空洞前提，Ch 25/27 的 vacuity）
    pre = run_eval(args.spec, "spec", [[t, w, None] for t, w in GRID])
    bad = [q for q, r in zip(GRID, pre) if not r[0]]
    item("K2", not bad, f"Pre 接受網格上全部 {len(GRID):,} 組合法輸入（含負數金額、權重 0）",
         f"{len(bad)} 組被排除，例如 total={bad[0][0]} w={bad[0][1]}" if bad else "")

    # K3：正向對照
    res = run_eval(args.spec, "spec", [[t, w, a] for t, w, a, _ in POSITIVE])
    rej = [(t, w, a, why) for (t, w, a, why), r in zip(POSITIVE, res) if r[1] is not True]
    item("K3", not rej, f"正向對照：{len(POSITIVE)} 組已知正確的輸出全部接受",
         "；".join(f"{t}/{w}→{a}（{why}）被拒" for t, w, a, why in rej[:2]) + (f" 等 {len(rej)} 組" if len(rej) > 2 else ""))

    # K4–K7：實作的真實輸出跑過整個網格
    outputs = {"LR": [lr(t, w) for t, w in GRID]}
    for name, d in impls.items():
        outputs[name] = run_eval(d, "impl", [[t, w] for t, w in GRID])
    verdict = {}
    for name, outs in outputs.items():
        r = run_eval(args.spec, "spec", [[t, w, a] for (t, w), a in zip(GRID, outs)])
        verdict[name] = [(q, a) for q, a, x in zip(GRID, outs, r) if x[1] is not True]
    good = [n for n in ("LR", "cumulative", "quota") if n in outputs]
    wrong = [(n, f"{len(verdict[n]):,} 組被拒，例如 {verdict[n][0][0][0]}/{verdict[n][0][0][1]}→{verdict[n][0][1]}")
             for n in good if verdict[n]]
    item("K4", not wrong, "三個正確實作（LR、累積捨入、alloc_quota）在網格上的輸出全部接受",
         "；".join(f"{n}：{why}" for n, why in wrong))
    # K5 另外要求：tabsplit B1 的招牌症狀（同權重差 2 以上）本身要被擋。網格上 b1 的最小見證是「權重 0 拿到零頭」，
    # 只補了權重 0 條款的規格也會讓網格見證成立，所以把 BIBLE 的兩組 B1 輸入直接拿 b1 跑一次再判
    b1_named = []
    if "b1" in impls:
        qs = [[1001, [1, 1, 1]], [-10, [1, 1, 1]]]
        outs_named = run_eval(impls["b1"], "impl", qs)
        res_named = run_eval(args.spec, "spec", [[t, w, a] for (t, w), a in zip(qs, outs_named)])
        b1_named = [(t, w, a) for (t, w), a, r in zip(qs, outs_named, res_named) if r[1] is not False]
    for id_, name, label in (("K5", "b1", "B1 式（零頭全給第 0 人）"), ("K6", "zero", "零頭可能發給權重 0 的人"),
                             ("K7", "nonprop", "零頭不看份額小數（不按比例）")):
        if name not in outputs:
            continue
        v = verdict[name]
        if v:
            (t, w), a = v[0]
            print(f"      {name}：{len(v):,}/{len(GRID):,} 組被你的規格拒絕，最小的見證 total={t} w={w} → {a}")
        why = f"網格上 {len(GRID):,} 組輸出你的規格全部接受"
        ok = bool(v)
        if id_ == "K5" and ok and b1_named:
            ok = False
            why = "；".join(f"{t}/{w}→{a} 沒被拒絕" for t, w, a in b1_named) + "（同權重差 2 以上，B1 的招牌症狀）"
        item(id_, ok, f"{label}：找得到合法輸入讓它的輸出違反你的 Post" + ("，含 1001/[1,1,1] 與 -10/[1,1,1]" if id_ == "K5" else ""), why)

    if not args.holes:
        return
    holes = parse_holes(args.holes)
    for msg in holes.get("?", []):
        print(f"      holes.txt {msg}")
    spec_cache = {}

    def ev(d, q):
        key = (d, json.dumps(q))
        if key not in spec_cache:
            spec_cache[key] = run_eval(d, "spec", [q])[0]
        return spec_cache[key]

    def judge_ab(kind, t, w, a):
        if len(a) != len(w):
            return "a 的長度和 w 不同"
        pp, pq = ev(args.proposed, [t, w, a])
        if not (pp and pq):
            return "Proposed 本來就拒絕它（不是洞）"
        if kind == "A" and fair(w, a):
            return "同權重的人沒有差到 2 以上，這是別種洞"
        if kind == "B" and not (fair(w, a) and zero_ok(w, a)):
            return "它違反了同權重公平或權重 0 拿 0；B 要的是只違反比例的見證"
        if kind == "B" and quota(t, w, a):
            return "它其實按比例（每人都在 floor 與 ceil 之間），不是錯的輸出"
        mp, mq = ev(args.spec, [t, w, a])
        if mq is not False:
            return "你的規格也接受它——先補你自己的 Spec.dfy"
        return None

    for kind, what in (("A", "洞 A：Proposed 放過「同權重差 2 以上」的輸出"),
                       ("B", "洞 B：Proposed 放過公平但不按比例的輸出"),
                       ("C", "洞 C：Proposed 的 Pre 排除了合法輸入")):
        why = "holes.txt 沒有這一類的答案"
        for t, w, a in holes.get(kind, []):
            if kind == "C":
                pp, _ = ev(args.proposed, [t, w, None])
                mp, _ = ev(args.spec, [t, w, None])
                why = None if (mp and not pp) else (
                    "你的 Pre 不接受它" if not mp else "Proposed 的 Pre 接受它（不是洞）")
            else:
                why = "缺少 a" if a is None else judge_ab(kind, t, w, a)
            if why is None:
                break
        item({"A": "K10", "B": "K11", "C": "K12"}[kind], why is None, what, why or "")


if __name__ == "__main__":
    main()

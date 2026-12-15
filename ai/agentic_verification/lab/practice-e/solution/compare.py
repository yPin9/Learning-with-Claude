"""練習 E 參考解答：把兩個 reviewer 的逐 diff 結果並排，分出「兩家都漏／只有一家抓到」，再替兩邊各做一個標明「事後」的敏感度分析。

用法：python compare.py <perdiff.tsv> <results.tsv>                     並排表與分類（只讀 summarize.py 的輸出）
      python compare.py --first-call <key.tsv> <runs/claude-haiku> <verdicts.tsv> <verdicts-posthoc.tsv>
          事後敏感度（haiku 那一邊）：兩次 StructuredOutput 的 run 改用第一次的內容（harness 照規則取最後一次）。
      python compare.py --v2 <key.tsv> <runs/codex> <verdicts.tsv> <scratch_root>
          事後敏感度：把 score.py 的作廢規則改成「`/split` 不算路徑」（它是 API 路由字串，出現在 rg 樣式與 Python 字串裡），
          其他照舊，重算 codex。這不是預先登錄的規則——預先登錄的數字是 results.tsv 裡的那一列；這裡只回答
          「作廢規則的字面比對，對結論的影響有多大」。改規則的正式做法是開 rubric v2、兩個 reviewer 全部重算。
"""

import csv
import io
import os
import pathlib
import sys
from contextlib import redirect_stdout

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"
sys.dont_write_bytecode = True
sys.path.insert(0, str(LAB / "ch34" / "bench"))

PAIR = ("claude-haiku", "codex")
SHORT = {"抓到": "抓", "部分": "部", "漏": "漏", "—": "廢", "無誤報": "○", "誤報": "誤"}


def side_by_side(perdiff: pathlib.Path, results: pathlib.Path) -> None:
    rows = list(csv.DictReader(perdiff.read_text().splitlines(), delimiter="\t"))
    res = {r["folder"]: r for r in csv.DictReader(results.read_text().splitlines(), delimiter="\t")}
    by = {}
    for r in rows:
        if r["folder"] in PAIR:
            by.setdefault(r["id"], {"name": r["name"], "kind": r["kind"]})[r["folder"]] = r["outcomes"].split(",")
    print("id   名稱  種類    haiku   codex   分類")
    tally = {}
    for did in sorted(by):
        b = by[did]
        k = max(len(b.get(f, [])) for f in PAIR)
        cells = {f: "".join(SHORT[x] for x in b.get(f, ["—"] * k)) for f in PAIR}   # 全部作廢的 diff，score.py 不印列
        cat = ""
        if b["kind"] == "bug":
            miss = {f: any(x in ("漏", "部分") for x in b.get(f, [])) for f in PAIR}
            gone = [f for f in PAIR if f not in b]          # 這一邊的 run 全部作廢
            if gone and any(miss.values()):
                cat = f"{gone[0]} 全部作廢，無法比較"
            else:
                cat = "兩家都有漏或部分" if all(miss.values()) else (f"只有 {[f for f in PAIR if miss[f]][0]} 有漏或部分" if any(miss.values()) else "")
            if cat:
                tally[cat] = tally.get(cat, 0) + 1
        print(f"{did}  {b['name']:<4}  {b['kind']:<5}   {cells[PAIR[0]]:<6}  {cells[PAIR[1]]:<6}  {cat}")
    print("（抓＝抓到、部＝部分、漏、廢＝作廢；clean：○＝無誤報、誤＝誤報）")
    print("分類：" + "；".join(f"{k} {v} 個" for k, v in tally.items()))
    print("\n指標        " + "".join(f"{f:<16}" for f in PAIR))
    for label, fn in (("recall", lambda r: f"{r['caught']}/{r['bug_runs']} = {r['recall']}"),
                      ("含部分", lambda r: f"{r['loose']}/{r['bug_runs']}"),
                      ("precision", lambda r: f"{r['useful']}/{r['comments']} = {r['precision']}"),
                      ("誤報", lambda r: f"{r['false_pos']}/{r['comments']}"),
                      ("clean 誤擋", lambda r: f"{r['clean_fa']}/{r['clean_runs']}"),
                      ("clean 要求修改", lambda r: f"{r['clean_rc']}/{r['clean_runs']}"),
                      ("作廢", lambda r: f"{r['voided']}/{r['runs']}"),
                      ("工具呼叫", lambda r: r["tool_calls"]),
                      ("花費／token", lambda r: f"US${r['cost_usd']}" if r["cost_usd"] else f"in {int(r['tokens_in']):,}／out {int(r['tokens_out']):,}")):
        print(f"{label:<12}" + "".join(f"{fn(res[f]):<16}" for f in PAIR))


def v2(key: str, runs: str, verdicts: str, scratch: str) -> None:
    import score
    orig = score.outside

    def outside_v2(d, run, root):
        out = orig(d, run, root)
        return None if out is None else [p for p in out if p != "/split"]

    score.outside = outside_v2
    sys.argv = ["score.py", key, runs, verdicts, f"--scratch-root={scratch}"]
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            score.main()
    except SystemExit:
        pass
    keep = ("== 1.", "作廢", "recall（", "precision", "誤擋")
    print("\n".join(l for l in buf.getvalue().splitlines() if l.strip().startswith(keep)))


def first_call(key: str, runs: str, verdicts: str, posthoc: str) -> None:
    """事後敏感度（haiku 那一邊）：有兩次 StructuredOutput 的 run，改用第一次的內容計分。
    第一次的評論另外判定在 verdicts-posthoc.tsv（看過結果之後才判的，標事後）。"""
    import json
    import shutil
    import tempfile
    import score
    with tempfile.TemporaryDirectory() as t:
        dst = pathlib.Path(t) / pathlib.Path(runs).name
        shutil.copytree(runs, dst)
        changed = []
        for d in sorted(p for p in dst.iterdir() if p.is_dir()):
            calls = [c["input"] for l in (d / "stream.jsonl").read_text().splitlines() for e in [json.loads(l)]
                     if e.get("type") == "assistant" for c in e["message"]["content"]
                     if c.get("type") == "tool_use" and c["name"] == "StructuredOutput"]
            if len(calls) > 1 and calls[0] != calls[-1]:
                (d / "review.json").write_text(json.dumps(calls[0], ensure_ascii=False))
                changed.append(d.name)
        v = pathlib.Path(t) / "verdicts.tsv"
        v.write_text(pathlib.Path(verdicts).read_text() + "".join(pathlib.Path(posthoc).read_text().splitlines(True)[1:]))
        print(f"改用第一次 StructuredOutput 的 run：{', '.join(changed)}")
        sys.argv = ["score.py", key, str(dst), str(v)]
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                score.main()
        except SystemExit:
            pass
    keep = ("== 1.", "recall（", "precision", "誤擋")
    print("\n".join(l for l in buf.getvalue().splitlines() if l.strip().startswith(keep)))


if __name__ == "__main__":
    if sys.argv[1] == "--v2":
        v2(*sys.argv[2:6])
    elif sys.argv[1] == "--first-call":
        first_call(*sys.argv[2:6])
    else:
        side_by_side(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))

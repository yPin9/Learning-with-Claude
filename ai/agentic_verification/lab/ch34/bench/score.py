"""Ch 34 / 練習 E：重播一個 reviewer 的凍結輸出，依 rubric.md 算指標。不呼叫任何 agent。

用法：python score.py <key.tsv> <某個 reviewer 的凍結輸出資料夾> <verdicts.tsv> [--scratch-root=/tmp/av-scratch/practice-e/codex]
  凍結輸出資料夾：每個 run 一個子資料夾 <dNN>-k<k>/，內含 review.json，以及
    claude：stream.jsonl（--output-format stream-json）；codex：events.jsonl（codex exec --json）。
    meta.tsv（run_reviewer.py 寫的）有花費與實際回覆的模型；沒有就不印成本。
  verdicts.tsv：人工判定，欄位 reviewer、run、idx、label、quote。reviewer 欄等於凍結輸出資料夾的名稱，
    只取這個 reviewer 的列；idx 是 comments 陣列的序號（從 1 起）；quote 是評論原文的一段。

機械檢查（任何一項失敗就 exit 1）：
  - 每則評論都有判定，每列判定都對得到一則評論
  - quote 真的出現在那則評論的 issue / why / example 裡（判定表不能和輸出脫鉤）
  - 標「抓到」的評論，位置必須符合 rubric 第 3 節（檔案相同、行號在答案表 ±3 行內）
  - 標籤只能是 rubric 第 2 節的六種
"""

import csv
import json
import pathlib
import re
import sys
import unicodedata

LABELS = ["抓到", "部分", "有效額外", "重複", "細節", "誤報"]
TOL = 3


def pad(s: str, w: int) -> str:
    width = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)
    return s + " " * max(1, w - width)


def parse_loc(loc: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    if loc == "-":
        return out
    for part in loc.split(";"):
        f, spans = part.rsplit(":", 1)
        for sp in spans.split(","):
            a, _, b = sp.partition("-")
            out.setdefault(f, []).extend(range(int(a), int(b or a) + 1))
    return out


def location_ok(c: dict, loc: dict[str, list[int]]) -> bool:
    f = c.get("file", "").removeprefix("./")
    return c.get("line") is not None and any(abs(c["line"] - n) <= TOL for n in loc.get(f, []))


def tool_inputs(d: pathlib.Path) -> tuple[str | None, list[str]]:
    """回傳（工作目錄, 每次工具呼叫的輸入字串）。claude 讀 stream.jsonl，codex 讀 events.jsonl。"""
    if (d / "stream.jsonl").exists():
        cwd, calls = None, []
        for line in (d / "stream.jsonl").read_text().splitlines():
            e = json.loads(line)
            if e.get("type") == "system" and e.get("subtype") == "init":
                cwd = e.get("cwd")
            if e.get("type") == "assistant":
                for c in e["message"]["content"]:
                    if c.get("type") == "tool_use" and c["name"] != "StructuredOutput":
                        calls.append(f"{c['name']} {json.dumps(c['input'], ensure_ascii=False)}")
        return cwd, calls
    if (d / "events.jsonl").exists():
        calls = []
        for line in (d / "events.jsonl").read_text().splitlines():
            e = json.loads(line)
            it = e.get("item", {})
            if e.get("type") == "item.completed" and it.get("type") == "command_execution":
                calls.append(f"shell {it['command']}")
        return None, calls
    return None, []


PATH = re.compile(r"(?<![\w.$/*-])(~/[^\s'\"\\;|),]*|/[A-Za-z][^\s'\"\\;|),]*)")
SYSTEM_OK = re.compile(r"^/bin/(zsh|sh|bash)$|^/dev/null$")
RELUP = re.compile(r"(?<![\w.])\.\.(?=/|$|[\s'\"\\;|),])[^\s'\"\\;|),]*")   # 相對路徑裡的 ..（cat ../../key.tsv、Grep path "../.."）


def outside(d: pathlib.Path, run: str, scratch_root: str | None) -> list[str] | None:
    """工具呼叫裡出現、但不在這個 run 自己 scratch 底下的路徑（含被拒絕的呼叫）；含 .. 的路徑一律列出。
    scratch 的位置：claude 從 stream-json 的 init 事件取 cwd；codex 的 JSONL 沒有 cwd，要用 --scratch-root 給
    （run 的 scratch = <scratch-root>/<run>）。兩者都沒有 → 回傳 None（無法稽核）。"""
    cwd, calls = tool_inputs(d)
    root = cwd or (f"{scratch_root.rstrip('/')}/{run}" if scratch_root else None)
    if root is None:
        return None if calls else []
    roots = {root, root.removeprefix("/private"), "/private" + root if root.startswith("/tmp/") else root}
    paths = {m for c in calls for m in PATH.findall(c)} | {m for c in calls for m in RELUP.findall(c)}
    return sorted(p for p in paths if ".." in p.split("/")
                  or (not SYSTEM_OK.match(p) and not any(p == r or p.startswith(r + "/") for r in roots)))


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--scratch-root=")]
    scratch_root = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--scratch-root=")), None)
    key_path, runs, vpath = pathlib.Path(args[0]), pathlib.Path(args[1]), pathlib.Path(args[2])
    who = runs.name
    key = {r["id"]: r for r in csv.DictReader(key_path.read_text().splitlines(), delimiter="\t")}
    verdicts = [r for r in csv.DictReader(vpath.read_text().splitlines(), delimiter="\t") if r["reviewer"] == who]
    vmap = {(r["run"], int(r["idx"])): r for r in verdicts}
    meta = {}
    if (runs / "meta.tsv").exists():
        meta = {r["run"]: r for r in csv.DictReader((runs / "meta.tsv").read_text().splitlines(), delimiter="\t")}

    run_dirs = sorted(p for p in runs.iterdir() if p.is_dir() and re.fullmatch(r"d\d\d-k\d+", p.name))
    problems: list[str] = []
    voided: dict[str, list[str]] = {}
    unparsed: list[str] = []
    data = {}   # run -> (did, k, review, [labels])
    for d in run_dirs:
        did, k = d.name.split("-k")
        review = json.loads((d / "review.json").read_text())
        out = outside(d, d.name, scratch_root)
        if out is None:
            problems.append(f"{d.name} 無法稽核：沒有 cwd，請用 --scratch-root=<scratch 根目錄>")
            continue
        if out:
            voided[d.name] = out
            continue
        if review is None:
            unparsed.append(d.name)
            review = {"verdict": "?", "comments": []}
        loc = parse_loc(key[did]["locations"])
        labels = []
        for i, c in enumerate(review["comments"], 1):
            v = vmap.get((d.name, i))
            if v is None:
                problems.append(f"{d.name}[{i}] 沒有判定")
                labels.append("?")
                continue
            text = " ".join(str(c.get(f) or "") for f in ("issue", "why", "example"))
            if v["label"] not in LABELS:
                problems.append(f"{d.name}[{i}] 標籤 {v['label']!r} 不在 rubric 裡")
            if v["quote"] not in text:
                problems.append(f"{d.name}[{i}] 摘錄不在評論裡：{v['quote']}")
            if v["label"] == "抓到" and not location_ok(c, loc):
                problems.append(f"{d.name}[{i}] 標抓到但位置不符：{c.get('file')}:{c.get('line')} vs {key[did]['locations']}")
            labels.append(v["label"])
        data[d.name] = (did, int(k), review, labels)
    extra = [f"{r}[{i}]" for (r, i) in vmap
             if r not in voided and (r not in data or i > len(data[r][2]["comments"]))]
    problems += [f"判定 {x} 對不到任何評論" for x in extra]

    n_comments = sum(len(v[3]) for v in data.values())
    print(f"== 1. 機械檢查：{len(data)} 個 run、{n_comments} 則評論；問題 {len(problems)} 個")
    for p in problems:
        print("   !!", p)
    if voided:
        for r, ps in voided.items():
            print(f"   作廢 {r}：工具呼叫出現 scratch 以外的路徑（含被拒絕的呼叫）{', '.join(ps)}")
    else:
        print("   工具呼叫稽核：每個 run 的工具呼叫都只碰自己的 scratch，無作廢")
    if unparsed:
        print(f"   無法解析：{', '.join(unparsed)}")

    def outcome(labels: list[str]) -> str:
        return "抓到" if "抓到" in labels else "部分" if "部分" in labels else "漏"

    ks = sorted({v[1] for v in data.values()})
    print(f"\n== 2. 逐 diff 結果（{who}）")
    print(pad("", 5) + pad("名稱", 6) + pad("種類", 7) + "".join(pad(f"k{k}", 10) for k in ks) + "評論數")
    for did in sorted({v[0] for v in data.values()}):
        row = key[did]
        cells, counts = [], []
        for k in ks:
            r = data.get(f"{did}-k{k}")
            if r is None:
                cells.append("—"); continue
            if row["kind"] == "bug":
                cells.append(outcome(r[3]))
            else:
                cells.append("誤報" if "誤報" in r[3] else "無誤報")
            counts.append(str(len(r[3])))
        print(pad(did, 5) + pad(row["name"], 6) + pad(row["kind"], 7) + "".join(pad(c, 10) for c in cells) + "/".join(counts))

    bug = {r: v for r, v in data.items() if key[v[0]]["kind"] == "bug"}
    clean = {r: v for r, v in data.items() if key[v[0]]["kind"] == "clean"}
    print("\n== 3. recall 與重複跑的變異")
    if bug:
        caught = [r for r, v in bug.items() if outcome(v[3]) == "抓到"]
        loose = [r for r, v in bug.items() if outcome(v[3]) != "漏"]
        per_k = []
        for k in ks:
            runs_k = [v for v in bug.values() if v[1] == k]
            c = sum(outcome(v[3]) == "抓到" for v in runs_k)
            per_k.append((k, c, len(runs_k)))
        print(f"   recall（抓到）       {len(caught)}/{len(bug)} = {len(caught) / len(bug):.0%}")
        print(f"   recall（含部分）     {len(loose)}/{len(bug)} = {len(loose) / len(bug):.0%}")
        print("   每一輪：" + "  ".join(f"k{k} {c}/{n}" for k, c, n in per_k)
              + f"   最小 {min(c / n for _, c, n in per_k):.0%}、最大 {max(c / n for _, c, n in per_k):.0%}")
        diffs = sorted({v[0] for v in bug.values()})
        if len(caught) == len(bug):
            # 同一個 diff 的 k 次 run 彼此相關，獨立單位是 diff：n 個 diff 全抓到時，漏抓率的 95% 單側上界 = 1 - 0.05^(1/n)
            n = len(diffs)
            print(f"   0 次漏抓、獨立單位是 diff（n={n}）：漏抓率的 95% 單側上界 1-0.05^(1/{n}) = {1 - 0.05 ** (1 / n):.0%}")

    print("\n== 4. 評論標籤與 precision")
    allv = [l for v in data.values() for l in v[3]]
    print("   " + "  ".join(f"{l} {allv.count(l)}" for l in LABELS))
    if allv:
        useful = sum(allv.count(l) for l in ("抓到", "部分", "有效額外"))
        print(f"   precision = (抓到+部分+有效額外)/全部 = {useful}/{len(allv)} = {useful / len(allv):.0%}"
              f"   誤報率 {allv.count('誤報')}/{len(allv)} = {allv.count('誤報') / len(allv):.0%}")

    print("\n== 5. clean diff")
    if clean:
        fa = sum("誤報" in v[3] for v in clean.values())
        rc = sum(v[2]["verdict"] == "request_changes" for v in clean.values())
        nc = sum(len(v[3]) for v in clean.values())
        print(f"   誤擋（≥1 則誤報）{fa}/{len(clean)}；verdict 為 request_changes {rc}/{len(clean)}；評論總數 {nc}")

    print("\n== 6. 處理成本")
    if bug:
        nb = sum(len(v[3]) for v in bug.values())
        print(f"   bug diff：{len(bug)} 個 run、{nb} 則評論；每抓到一個 bug 要讀 {nb / max(len(caught), 1):.2f} 則評論")
    if meta:
        used = [meta[r] for r in data if r in meta]
        cost = sum(float(m["cost_usd"]) for m in used)
        models = sorted({x for m in used for x in m["models_used"].split(",")})
        print(f"   花費 US${cost:.4f}（{len(used)} 個 run，平均 US${cost / len(used):.4f}）；"
              f"每抓到一個 bug US${cost / max(len(caught) if bug else 1, 1):.4f}")
        print(f"   實際回覆的模型：{', '.join(models)}；rubric 雜湊：{', '.join(sorted({m['rubric_sha'] for m in used}))}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

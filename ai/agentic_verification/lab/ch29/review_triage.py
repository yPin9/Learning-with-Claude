"""Ch 29 diff 分流：在 Ch 5 的風險評分之上，決定「人審什麼、照什麼順序、機器審什麼、要不要拆」。

用法：python review_triage.py <patch> [--policy a.toml ...] [--scope 'glob' ...] [--budget N] [--split-dir DIR]
  --policy   Ch 5 的風險政策（預設 v1 + v2）；標籤怎麼貼完全沿用 Ch 5，這支程式不改規則
  --scope    這次任務「該碰」的路徑（從 issue 來，diff 裡沒有這個資訊）；不給就不檢查範圍
  --budget   人要讀的變更行數上限，預設 100——取自 Google 公開 review 指南的經驗值，不是量測值（見章節）
  --split-dir 建議拆分時，把每個關注點寫成一個獨立的 patch 檔
結束碼：0 = 一個 PR 審得完；1 = 建議拆開（關注點不只一個，或人要讀的行數超過預算）。
只用標準函式庫。Ch 5 的 risk_score.py 用 importlib 載入，不複製。
"""

import argparse
import importlib.util
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
CH05 = HERE.parent / "ch05"
sys.dont_write_bytecode = True  # 不要在 Ch 5 的資料夾留下 __pycache__
_spec = importlib.util.spec_from_file_location("risk_score", CH05 / "risk_score.py")
assert _spec is not None and _spec.loader is not None, "找不到 lab/ch05/risk_score.py"
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def split_blocks(text: str) -> list[str]:
    """把一份 patch 切成「一個檔案一塊」的原始文字（保留標頭，之後可以原樣寫回成 patch）。"""
    lines = text.splitlines(keepends=True)
    blocks: list[list[str]] = []
    seen_plus = True  # 目前這塊是否已經過了 +++ 標頭
    for i, line in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        header = line.startswith("--- ") and nxt.startswith("+++ ")
        # 新檔案從 diff --git 開始；沒有 diff --git 的 patch（diff -u 產生的）則從 ---/+++ 標頭開始
        if line.startswith("diff --git") or (header and seen_plus):
            blocks.append([])
            seen_plus = False
        if line.startswith("+++ ") and header is False and blocks and blocks[-1][-1].startswith("--- "):
            seen_plus = True
        if blocks:
            blocks[-1].append(line)
    return ["".join(b) for b in blocks]


def numbered(block: str) -> list[tuple[str, int, str]]:
    """回傳 [(+ 或 -, 行號, 內容)]：+ 用新檔行號，- 用舊檔行號。"""
    out, old, new, inside = [], 0, 0, False
    for line in block.splitlines():
        if m := HUNK.match(line):
            old, new, inside = int(m.group(1)), int(m.group(2)), True
        elif not inside or line.startswith("\\"):
            continue
        elif line.startswith("+"):
            out.append(("+", new, line[1:]))
            new += 1
        elif line.startswith("-"):
            out.append(("-", old, line[1:]))
            old += 1
        else:
            old, new = old + 1, new + 1
    return out


def hunk_spans(rows: list[tuple[str, int, str]]) -> list[tuple[int, int]]:
    """把 + 行（沒有 + 行就用 - 行）的行號併成連續區段，例如 [(1, 2), (20, 25)]。"""
    nums = [n for s, n, _ in rows if s == "+"] or [n for s, n, _ in rows]
    spans: list[tuple[int, int]] = []
    for n in nums:
        if spans and n == spans[-1][1] + 1:
            spans[-1] = (spans[-1][0], n)
        else:
            spans.append((n, n))
    return spans


def module_of(path: str) -> str:
    stem = PurePosixPath(path).stem
    return stem.removeprefix("test_") if path.startswith("tests/") else stem


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("patch", type=Path)
    ap.add_argument("--policy", type=Path, action="append")
    ap.add_argument("--scope", action="append", default=[])
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--split-dir", type=Path)
    ap.add_argument("--focus", type=Path, default=HERE / "focus.toml")
    args = ap.parse_args()

    policy_paths = args.policy or [CH05 / "risk_policy.toml", CH05 / "risk_policy_v2.toml"]
    policy = rs.load_policy(policy_paths)
    focus = tomllib.loads(args.focus.read_text(encoding="utf-8"))
    areas, fmap, patterns = focus["area"], focus["focus"], focus.get("pattern", [])

    items: list[tuple] = []          # (rank, 路徑, 行號, 區塊標題, 文字)
    asks: dict[str, list[str]] = {}   # 區塊標題 → 要問的問題（去重）
    layers: list[str] = []
    worst, gate = 0, False
    total = must_read = 0
    groups: dict[str, list[tuple[str, str]]] = {}   # 關注點 → [(路徑, 原始區塊)]
    header: list[str] = []                          # 每個檔案的標籤（和 Ch 5 risk_score.py 的輸出同格式）

    def add(area: str, path: str, line: int, text: str, ask: list[str]) -> None:
        title = areas[area]["title"]
        items.append((areas[area]["rank"], path, line, title, text))
        asks.setdefault(title, [])
        asks[title] += [q for q in ask if q not in asks[title]]

    for block in split_blocks(args.patch.read_text(encoding="utf-8")):
        (path, info), = rs.parse_diff(block).items()
        tags = rs.tags_for(path, info, policy["rule"])
        rows = numbered(block)
        changed = len(rows)
        total += changed
        is_test = path.startswith("tests/")
        in_scope = is_test or not args.scope or any(PurePosixPath(path).full_match(g) for g in args.scope)
        header.append(f"  {'A' if info['new'] else 'M'} {path:<28} +{len(info['added'])} -{info['removed']}  {tags}")

        for t in tags:
            spec = policy["tags"][t]
            worst = max([worst] + [rs.LEVEL[spec[k]] for k in ("impact", "irreversibility", "blast")])
            gate = gate or spec.get("gate", False)
            layers += [x for x in spec["layers"] if x not in layers]

        file_areas = set()
        for t in tags:
            f = fmap.get(t, {"area": "intent", "ask": ["政策標籤沒有對應的人審重點：當成規格與意圖來讀"]})
            file_areas.add(f["area"])
            rule = next((r for r in policy["rule"] if r["tag"] == t and "added_regex" in r), None)
            if rule:  # 內容規則貼的標籤：指到命中的那幾行
                for sign, n, text in rows:
                    if sign == "+" and re.search(rule["added_regex"], text):
                        add(f["area"], path, n, f"{t}：{text.strip()}", f["ask"])
            elif t == "test-change":  # 指到被刪掉的斷言
                for sign, n, text in rows:
                    if sign == "-" and "assert" in text:
                        add(f["area"], path, n, f"{t}：- {text.strip()}", f["ask"])
            else:
                spans = hunk_spans(rows)
                where = "、".join(f"L{a}" if a == b else f"L{a}–{b}" for a, b in spans)
                add(f["area"], path, spans[0][0] if spans else 0,
                    f"{t}：{where}（+{len(info['added'])} -{info['removed']}）", f["ask"])
        for p in patterns:
            for sign, n, text in rows:
                if sign == "+" and re.search(p["regex"], text):
                    file_areas.add(p["area"])
                    add(p["area"], path, n, f"{p['why']}：{text.strip()}", p.get("ask", []))
        if not in_scope:
            add("intent", path, 0, "不在這次任務的範圍（--scope）", ["範圍外的改動請拆成另一個 PR，在那裡單獨審"])

        # 人要讀的行數：只要有一個區塊不是「略讀」，整個檔案的變更都要讀；否則只讀被點名的行
        if file_areas - {"skim"}:
            must_read += changed
        else:
            must_read += sum(1 for it in items if it[1] == path)

        key = module_of(path)
        if "test-change" in tags:
            key = f"改既有測試 {path}"
        elif not in_scope:
            key = f"{key}（範圍外）"
        groups.setdefault(key, []).append((path, block))

    # 測試檔跟著它對應的產品模組走；對應的模組在範圍外時，測試也一起算範圍外
    for key in list(groups):
        if f"{key}（範圍外）" in groups:
            groups[f"{key}（範圍外）"] += groups.pop(key)

    scope_note = f"；範圍：{', '.join(args.scope)}" if args.scope else ""
    print(f"== {args.patch.name}（政策：{' + '.join(p.name for p in policy_paths)}{scope_note}）")
    print("\n".join(header))
    print(f"信任階梯（Ch 5）：{rs.GATE_TIER if gate else rs.TIER[worst]}")
    auto = worst == 0 and not gate
    print("人審清單（照順序讀）：" + ("（自動合併格：只抽查，不擋合併）" if auto else ""))
    seen_title = None
    for i, (_rank, path, line, title, text) in enumerate(sorted(items, key=lambda x: x[:3]), 1):
        if title != seen_title:
            print(f"  [{title}]")
            for q in asks[title]:
                print(f"    問：{q}")
            seen_title = title
        loc = f"{path}:{line}" if line else path
        print(f"    {i}. {loc}  {text}")
    counts: dict[str, int] = {}
    for it in sorted(items, key=lambda x: x[:3]):
        counts[it[3]] = counts.get(it[3], 0) + 1
    print(f"人審 {len(items)} 項：" + "、".join(f"{k} {v}" for k, v in counts.items()) if items else "人審 0 項")
    print("交給機器（PR 要附上的證據，人不必用眼睛重做）：")
    machine = [x for x in layers if x not in ("human", "test-review")]
    for x in machine:
        print(f"    [{x}] {policy['layers'][x]['claim']}")
    if not machine:
        print("    （沒有：這一格的證據只能由人提供）")
    print(f"可審性：變更 {total} 行，人要讀 {must_read} 行（預算 {args.budget}）；關注點 {len(groups)} 個：{'、'.join(groups)}")

    split = len(groups) > 1 or must_read > args.budget
    if not split:
        print("建議：一個 PR 審得完")
        return 0
    print("建議：拆開。每個關注點一個 PR；範圍外與改既有測試的部分不要疊在修正上面，各自獨立審：")
    for n, (key, members) in enumerate(groups.items(), 1):
        print(f"    PR {n}：{key} ← {', '.join(p for p, _ in members)}")
        if args.split_dir:
            args.split_dir.mkdir(parents=True, exist_ok=True)
            safe = re.sub(r"[^\w.-]+", "_", key).strip("_")
            (args.split_dir / f"{n:02d}-{safe}.patch").write_text("".join(b for _, b in members), encoding="utf-8")
    if len(groups) == 1:
        print("    （只有一個關注點但超過預算：考慮堆疊 PR——先送不改行為的重構，再送行為改動）")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

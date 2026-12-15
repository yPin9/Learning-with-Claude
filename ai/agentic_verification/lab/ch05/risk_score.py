"""Ch 5 風險評分：讀一個 unified diff，依風險政策決定信任階梯的哪一格、需要哪些驗證層。

用法：python risk_score.py <patch> [--policy a.toml --policy b.toml ...]
只用標準函式庫（tomllib 是 Python 3.11 起內建）。規則全部在 TOML 裡，這支程式只負責套用。
"""

import argparse
import re
import tomllib
from pathlib import Path, PurePosixPath

LEVEL = {"low": 0, "med": 1, "high": 2}
TIER = {0: "自動合併", 1: "自動 PR（一人審）", 2: "自動 PR + code owner 核可"}
GATE_TIER = "只能建議（人來改）"


def parse_diff(text: str) -> dict[str, dict]:
    """回傳 {路徑: {"added": [新增行], "removed": 刪除行數, "new": 是否新檔}}。"""
    files: dict[str, dict] = {}
    cur = None
    old = ""
    for line in text.splitlines():
        if line.startswith("diff --git "):
            # 純改名、二進位檔、只改權限的區塊沒有 ---/+++ 行；先用標頭把新舊路徑都登記進來，
            # 否則改名一個受保護的檔案會整個從評分裡消失（Ch 42 發現的洞）。
            cur = None
            for part in line[len("diff --git "):].split(" "):
                if part[:2] in ("a/", "b/"):
                    files.setdefault(part[2:], {"added": [], "removed": 0, "new": False})
        elif line.startswith("--- "):
            old = line[4:].split("\t")[0]  # diff -u 會在 tab 後面接時間戳
        elif line.startswith("+++ "):
            new = line[4:].split("\t")[0]
            name = old if new == "/dev/null" else new  # 刪檔時 +++ 是 /dev/null
            path = name.split("/", 1)[-1]  # 去掉第一層（a/、b/ 或資料夾名），同 patch -p1
            cur = files.setdefault(path, {"added": [], "removed": 0, "new": False})
            if old == "/dev/null":  # diff --git 標頭可能已先登記這個路徑（new=False），這裡要補上
                cur["new"] = True
        elif cur is None or line.startswith("@@"):
            continue
        elif line.startswith("+"):
            cur["added"].append(line[1:])
        elif line.startswith("-"):
            cur["removed"] += 1
    return files


def load_policy(paths: list[Path]) -> dict:
    policy: dict = {"rule": [], "tags": {}, "layers": {}}
    for p in paths:  # 後載入的檔案只能「增加」規則、標籤與驗證層，不能改寫前面已定義的
        data = tomllib.loads(p.read_text(encoding="utf-8"))
        policy["rule"] += data.get("rule", [])
        for section in ("tags", "layers"):
            for key, value in data.get(section, {}).items():
                if key in policy[section]:
                    raise SystemExit(f"{p.name}：不能重新定義已存在的 {section}.{key}")
                policy[section][key] = value
    return policy


def tags_for(path: str, info: dict, rules: list[dict]) -> list[str]:
    p = PurePosixPath(path)
    hit: list[str] = []
    for r in rules:
        if r.get("fallback") and hit:
            continue
        if "paths" in r and not any(p.full_match(g) for g in r["paths"]):
            continue
        if r.get("only_additions") and info["removed"]:
            continue
        if r.get("has_removals") and not info["removed"]:
            continue
        if "added_regex" in r and not any(re.search(r["added_regex"], a) for a in info["added"]):
            continue
        hit.append(r["tag"])
    return hit or ["unknown"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("patch", type=Path)
    ap.add_argument("--policy", type=Path, action="append")
    args = ap.parse_args()
    policy_paths = args.policy or [Path(__file__).with_name("risk_policy.toml")]
    policy = load_policy(policy_paths)
    files = parse_diff(args.patch.read_text(encoding="utf-8"))

    all_tags: list[str] = []
    print(f"== {args.patch.name}（政策：{' + '.join(p.name for p in policy_paths)}）")
    for path, info in files.items():
        tags = tags_for(path, info, policy["rule"])
        all_tags += [t for t in tags if t not in all_tags]
        mark = "A" if info["new"] else "M"
        print(f"  {mark} {path:<28} +{len(info['added'])} -{info['removed']}  {tags}")

    worst, layers, gate = 0, [], False
    for t in all_tags:
        spec = policy["tags"][t]
        dims = (spec["impact"], spec["irreversibility"], spec["blast"])
        worst = max([worst] + [LEVEL[d] for d in dims])
        gate = gate or spec.get("gate", False)
        layers += [x for x in spec["layers"] if x not in layers]
        print(f"  標籤 {t:<13} 影響={dims[0]:<4} 不可逆={dims[1]:<4} 半徑={dims[2]:<4} {spec['why']}")
    print(f"  → 信任階梯：{GATE_TIER if gate else TIER[worst]}")
    for x in layers:
        lay = policy["layers"][x]
        print(f"    [{x}] 宣稱：{lay['claim']}｜盲點：{lay['misses']}")


if __name__ == "__main__":
    main()

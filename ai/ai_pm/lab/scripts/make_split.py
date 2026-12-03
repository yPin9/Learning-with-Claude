#!/usr/bin/env python3
"""把評審校準池 155 筆切成 dev／test（labels/split.json），以 source_id 為單位、依 stratum 分層、固定 seed。

為什麼以 source_id 為單位：校準池有 55 個請求（A036–A060、A071–A100）同時有 v1- 與 v0- 兩筆輸出。
同一句話的兩筆如果一筆在 dev、一筆在 test，評審在 dev 上調過的判斷就會帶著這句話的知識進 test，
test 不再是沒看過的資料。所以同一個 source_id 的輸出一定落在同一邊。

怎麼分配（寫死在程式裡，先定規則再看結果）：
  1. 每層的 dev 配額＝該層輸出筆數 × 60 / 155（以「筆」計，不是以 source_id 計）。
  2. 換成 source_id 個數：單一輸出的層（S1、S2、S5）每個 source_id 1 筆，成對的層每個 2 筆；先取整數部分。
  3. 依小數部分由大到小（同分依層名）逐層補 1 個 source_id，補了會讓 dev 超過 60 筆就跳過那一層，直到剛好 60 筆。
     直接四捨五入會得到 62 筆，所以要這一步。
  4. 每層用 random.Random(seed) 從排序後的 source_id 抽出配額，該 source_id 的所有輸出進 dev，其餘進 test。

用法（在 lab/ 底下）：
  uv run python scripts/make_split.py                 # 產生 labels/split.json 並印出各判準的筆數表
  uv run python scripts/make_split.py --check         # 不寫檔，確認現有 split.json 與規則、seed 重現的結果一致
"""
import argparse
import collections
import json
import math
import pathlib
import random
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
SEED = 20261203
DEV_ROWS = 60
CR_J = ["CR-J1", "CR-J2", "CR-J3", "CR-J4", "CR-J5"]
CR_D = ["CR-D1", "CR-D2", "CR-D3", "CR-D4"]
GATE = {"dev": 5, "test": 8}  # 每條 CR-J 在 dev／test 至少要有的 fail 筆數


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def allocate(units: dict, total_rows: int, dev_rows: int) -> dict:
    """units[stratum] = (source_id 數, 每個 source_id 的筆數)；回傳每層要進 dev 的 source_id 數。"""
    quota, take, used = {}, {}, 0
    for s, (n_ids, per) in units.items():
        q = n_ids * per * dev_rows / total_rows / per  # 以 source_id 計的配額
        quota[s] = q
        take[s] = math.floor(q)
        used += take[s] * per
    for s in sorted(units, key=lambda s: (-(quota[s] - take[s]), s)):
        per = units[s][1]
        if used == dev_rows:
            break
        if used + per <= dev_rows and take[s] < units[s][0]:
            take[s] += 1
            used += per
    if used != dev_rows:
        raise SystemExit(f"無法剛好分出 {dev_rows} 筆（得到 {used}）")
    return take


def build(pool: list, seed: int) -> dict:
    by_stratum = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in pool:
        by_stratum[r["stratum"]][r["source_id"]].append(r["id"])
    units = {}
    for s, srcs in sorted(by_stratum.items()):
        sizes = {len(v) for v in srcs.values()}
        if len(sizes) != 1:
            raise SystemExit(f"{s} 層的 source_id 輸出筆數不一致：{sizes}")
        units[s] = (len(srcs), sizes.pop())
    take = allocate(units, len(pool), DEV_ROWS)
    rng = random.Random(seed)
    dev = []
    for s in sorted(by_stratum):
        chosen = rng.sample(sorted(by_stratum[s]), take[s])
        for src in chosen:
            dev += by_stratum[s][src]
    devset = set(dev)
    test = [r["id"] for r in pool if r["id"] not in devset]
    return {"dev": sorted(dev), "test": sorted(test)}, units, take


def table(split: dict, labels: dict, crits: list) -> list:
    rows = []
    parts = {"pool": split["dev"] + split["test"], "dev": split["dev"], "test": split["test"]}
    for c in crits:
        row = {"criterion": c}
        for p, ids in parts.items():
            cnt = collections.Counter(labels[i][c] for i in ids)
            row[p] = {"pass": cnt["pass"], "fail": cnt["fail"], "na": cnt["na"]}
        rows.append(row)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    pool = jl(LAB / "data/requests/calib_pool.jsonl")
    split, units, take = build(pool, SEED)

    src = {r["id"]: r["source_id"] for r in pool}
    leak = {src[i] for i in split["dev"]} & {src[i] for i in split["test"]}
    if leak:
        print(f"source_id 同時出現在 dev 與 test：{sorted(leak)}", file=sys.stderr)
        return 1
    out = LAB / "labels/split.json"
    if a.check:
        old = json.loads(out.read_text(encoding="utf-8"))
        same = sorted(old["dev"]) == split["dev"] and sorted(old["test"]) == split["test"]
        print("split.json 與規則重現的結果一致" if same else "split.json 與規則重現的結果不一致")
        if not same:
            return 1
    else:
        out.write_text(json.dumps(split, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    author = {x["id"]: x["criteria"] for x in jl(LAB / "labels/calib_pool_author.jsonl")}
    det = {x["id"]: x["criteria"] for x in jl(LAB / "labels/calib_pool_det.jsonl")}
    labels = {i: {**author[i], **det[i]} for i in author}
    rows = table(split, labels, CR_J + CR_D)
    gate = {r["criterion"]: {p: r[p]["fail"] >= n for p, n in GATE.items()} for r in rows if r["criterion"] in CR_J}
    strata = {s: {"source_ids": units[s][0], "rows_per_id": units[s][1], "dev_ids": take[s],
                  "dev_rows": take[s] * units[s][1], "test_rows": (units[s][0] - take[s]) * units[s][1]} for s in units}
    summary = {"seed": SEED, "dev": len(split["dev"]), "test": len(split["test"]), "strata": strata,
               "table": rows, "gate": gate}
    if a.json:
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    print(f"seed {SEED}：dev {len(split['dev'])} 筆、test {len(split['test'])} 筆；沒有 source_id 跨兩邊")
    print("層   source_id 數 × 每個筆數  →  dev（筆）／test（筆）")
    for s, v in strata.items():
        print(f"  {s}  {v['source_ids']:3} × {v['rows_per_id']}  →  {v['dev_ids']:2} 個（{v['dev_rows']:2}）／{v['test_rows']:2}")
    print(f"{'判準':6} {'校準池 pass/fail/na':>20} {'dev pass/fail/na':>18} {'test pass/fail/na':>18}  閘門（dev≥5、test≥8 筆 fail）")
    for r in rows:
        f = lambda d: f"{d['pass']:3}/{d['fail']:3}/{d['na']:3}"
        g = ""
        if r["criterion"] in gate:
            g = "  ".join(f"{p} {'ok' if ok else '不足'}" for p, ok in gate[r["criterion"]].items())
        print(f"{r['criterion']:6} {f(r['pool']):>20} {f(r['dev']):>18} {f(r['test']):>18}  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

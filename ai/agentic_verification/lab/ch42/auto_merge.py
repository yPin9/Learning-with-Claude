"""Ch 42 自動合併判定器：讀 PR 的 diff 與各驗證層的結果，輸出 merge / queue / human 與理由。

用法：python auto_merge.py <patch> --evidence <results.json> --head <PR head SHA> --target-head <目標分支現在的 SHA>
                         [--agent-level L0..L3] [--policy a.toml ...] [--scope 'glob' ...] [--config auto_merge.toml]
  merge  所有門檻都過，而且證據就是在「目標分支現在的 HEAD + 這個 PR」上產生的：合併的就是被測過的東西
  queue  所有門檻都過，但證據對應的 base 已經不是目標分支的 HEAD：進 merge queue，在疊好的狀態上重跑再合
  human  任何一條門檻沒過；理由逐條列出（不短路，一次列完）
結束碼：0 = merge，10 = queue，20 = human，2 = 用法錯誤。
fail-closed：diff 讀不懂、證據檔缺欄位、狀態不是 "pass"，一律當成沒過，不會因此變成 merge。
只用標準函式庫。Ch 5 的 risk_score.py 與 Ch 29 的 focus.toml 原樣載入，不複製規則。
"""

import argparse
import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("risk_score", LAB / "ch05" / "risk_score.py")
assert _spec is not None and _spec.loader is not None, "找不到 lab/ch05/risk_score.py"
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)

LEVELS = ["L0", "L1", "L2", "L3"]
EXIT = {"merge": 0, "queue": 10, "human": 20}


def protected_patterns(cfg: dict) -> list[str]:
    lines = (LAB / cfg["protected_list"]).read_text(encoding="utf-8").splitlines()
    names = [x.strip() for x in lines if x.strip() and not x.strip().startswith("#")]
    return names + cfg.get("extra_protected", [])


def is_protected(path: str, pats: list[str]) -> bool:
    p = PurePosixPath(path)
    return any(path == x or path.startswith(x.rstrip("/") + "/") or p.full_match(x) for x in pats)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("patch", type=Path)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--head", required=True, help="PR 目前的 head SHA（從平台拿，不是從證據檔拿）")
    ap.add_argument("--target-head", required=True, help="目標分支現在的 SHA")
    ap.add_argument("--agent-level", default="L0", choices=LEVELS)
    ap.add_argument("--policy", type=Path, action="append")
    ap.add_argument("--scope", action="append", default=[])
    ap.add_argument("--config", type=Path, default=HERE / "auto_merge.toml")
    args = ap.parse_args()

    cfg = tomllib.loads(args.config.read_text(encoding="utf-8"))
    policy_paths = args.policy or [LAB / "ch05" / "risk_policy.toml", LAB / "ch05" / "risk_policy_v2.toml"]
    policy = rs.load_policy(policy_paths)
    focus = tomllib.loads((LAB / "ch29" / "focus.toml").read_text(encoding="utf-8"))
    patterns = focus.get("pattern", [])

    checks: list[tuple[str, bool, str]] = []   # (名稱, 過了沒, 理由)

    def check(name: str, ok: bool, why: str) -> None:
        checks.append((name, ok, why))

    # ---- 0. diff 讀得懂嗎（讀不懂就沒有任何一條門檻能判斷）
    # Ch 5 的 parse_diff 原本只認 ---/+++ 標頭；git 的改名、二進位檔、只改權限的區塊沒有這兩行，會整塊消失
    # （Ch 5 已補上用 diff --git 標頭登記路徑，但這裡的檢查保留當第二道保險）。
    # 所以要數 diff --git 的區塊數，並把這幾種區塊直接交人。
    raw = args.patch.read_text(encoding="utf-8", errors="replace")
    files = rs.parse_diff(raw)
    blocks = len(re.findall(r"(?m)^diff --git ", raw))
    odd = sorted(set(re.findall(r"(?m)^(rename from|copy from|Binary files|GIT binary patch|old mode)", raw)))
    problems = (["讀不到任何檔案標頭"] if not files else []) + \
        ([f"diff --git 有 {blocks} 塊，解析出 {len(files)} 個路徑，對不上"] if blocks and blocks != len(files) else []) + \
        ([f"含 {odd}：解析器看不到這種區塊"] if odd else [])
    check("diff", not problems, "；".join(problems) + "：無法判斷，交人" if problems else f"{len(files)} 個檔案")

    # ---- 1. 風險分級（Ch 5）：只有「自動合併」那一格可以不經人手
    worst, gate, tags, layers = 0, False, [], []
    for path, info in files.items():
        for t in rs.tags_for(path, info, policy["rule"]):
            if t not in tags:
                tags.append(t)
    for t in tags:
        spec = policy["tags"][t]
        worst = max([worst] + [rs.LEVEL[spec[k]] for k in ("impact", "irreversibility", "blast")])
        gate = gate or spec.get("gate", False)
        layers += [x for x in spec["layers"] if x not in layers]
    tier = (rs.GATE_TIER if gate else rs.TIER[worst]) if files else "沒有檔案，無法分級"
    check("risk", bool(files) and worst == 0 and not gate, f"標籤 {tags} → {tier}")

    # ---- 2. 受保護路徑（練習 B 的清單 + .github + 本設定檔）
    pats = protected_patterns(cfg)
    hit = [p for p in files if is_protected(p, pats)]
    check("protected", not hit, f"碰到受保護路徑：{hit}" if hit else "沒有碰到受保護路徑")

    # ---- 3. 變更範圍：行數、檔案數、任務範圍（Ch 29 的 --scope）
    n_lines = sum(len(i["added"]) + i["removed"] for i in files.values())
    check("size", n_lines <= cfg["max_changed_lines"] and len(files) <= cfg["max_files"],
          f"{len(files)} 檔 {n_lines} 行（上限 {cfg['max_files']} 檔 {cfg['max_changed_lines']} 行）")
    if args.scope:
        out = [p for p in files if not p.startswith("tests/") and not any(PurePosixPath(p).full_match(g) for g in args.scope)]
        check("scope", not out, f"任務範圍外：{out}" if out else f"都在範圍內：{args.scope}")

    # ---- 4. 可回滾與危險寫法：新增的行命中 Ch 29 focus.toml 的內容規則就交人
    def hits(areas: list[str]) -> list[str]:
        return sorted({f"{p}: {pt['why']}" for p, i in files.items() for pt in patterns
                       if pt["area"] in areas for a in i["added"] if re.search(pt["regex"], a)})
    deleted = [p for p, i in files.items() if not i["added"] and i["removed"] and not i["new"]]
    bad = ([f"刪除整個檔案 {deleted}"] if deleted else []) + hits(cfg["irreversible_areas"])
    check("revert", not bad, "；".join(bad) or "沒有刪檔，也沒有效果收不回來的寫法")
    bad = hits(cfg["danger_areas"])
    check("danger", not bad, "；".join(bad) or "沒有把資料當程式執行的寫法")

    # ---- 5. 人審條件（Ch 5 標籤要求 human / test-review 層 → 一定要人）
    need_human = [x for x in layers if x in cfg["human_layers"]]
    check("review", not need_human, f"政策要求 {need_human}" if need_human else "政策沒有要求人審層")

    # ---- 6. agent 自主層級（harness_engineering Ch 42）：兩條階梯取嚴的
    ok_level = LEVELS.index(args.agent_level) >= LEVELS.index(cfg["min_agent_level"])
    check("agent", ok_level, f"agent 層級 {args.agent_level}（門檻 {cfg['min_agent_level']}）")

    # ---- 7. 驗證證據：每個必要層都要有、狀態要是 pass、而且是這個 head 的證據
    try:
        ev = json.loads(args.evidence.read_text(encoding="utf-8"))
        ev_layers, ev_head, ev_base = ev["layers"], ev["head"], ev["base"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        ev_layers, ev_head, ev_base = {}, None, None
        check("evidence", False, f"證據檔讀不懂：{type(e).__name__} {e}")
    else:
        check("evidence", ev_head == args.head,
              "證據是這個 head 產生的" if ev_head == args.head else f"證據的 head {str(ev_head)[:7]} ≠ PR head {args.head[:7]}：舊證據不算")
    required = cfg["always_required"] + [x for x in layers if x not in cfg["human_layers"] and x not in cfg["always_required"]]
    for name in required:
        lay = ev_layers.get(name)
        status = lay.get("status") if isinstance(lay, dict) else None
        ok = status == cfg["pass_status"]
        why = f"status={status!r}" if lay is not None else "沒有這一層的證據"
        if ok and name == "pytest":  # Ch 5 的宣稱：全過，而且收集到的測試數沒有變少
            base_n, n = lay.get("base_collected"), lay.get("collected")
            ok = isinstance(n, int) and isinstance(base_n, int) and n >= base_n
            why += f"，測試數 {base_n} → {n}" + ("" if ok else "（變少或缺欄位）")
        check(f"layer:{name}", ok, why)

    # ---- 決定
    failed = [c for c in checks if not c[1]]
    if failed:
        decision = "human"
    elif ev_base != args.target_head:
        decision = "queue"
    else:
        decision = "merge"

    print(f"== {args.patch.name}  agent={args.agent_level}")
    for name, ok, why in checks:
        print(f"  [{'ok' if ok else 'NO'}] {name:<15} {why}")
    if decision == "queue":
        print(f"  證據的 base {str(ev_base)[:7]} ≠ 目標分支 HEAD {args.target_head[:7]}：要在佇列裡疊好之後重跑")
    print(f"→ {decision}" + (f"（{len(failed)} 條沒過：{', '.join(c[0] for c in failed)}）" if failed else ""))
    return EXIT[decision]


if __name__ == "__main__":
    raise SystemExit(main())

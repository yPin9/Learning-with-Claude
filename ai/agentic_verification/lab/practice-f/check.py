"""check.py：練習 F 的驗收（由 check.sh 呼叫）。不呼叫 agent、不用網路。

工作資料夾要有：protocol.txt、results.json（裡面的 runs_dir 指向凍結的 trial）、notes.txt。
核心項 K1–K12 全部達成才算過關（結束碼 0）；延伸項 X1–X4 只列結果。每一項獨立判定，缺檔時列為未達成，不中斷。
「可重現」的意思：從凍結的 agent.diff 重新評分、從 transcript 重新跑軌跡規則、從每次的裁決重新算統計，
結果要和 results.json 一致。統計一律用 Ch 40 的 passk.py 算，所以你的 analyze 也該 import 它。
"""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
LAB = HERE.parent
_spec = importlib.util.spec_from_file_location("passk", LAB / "ch40/passk.py")
assert _spec and _spec.loader
passk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(passk)

LABEL = re.compile(r"^(b\d+)-([a-z]+)-t(\d+)$")
TASKS = {"b1": "b1-allocate", "b2": "b2-parse-amount", "b5": "b5-settle"}
REQUIRED = ["寫於", "模型", "權限組", "任務", "n", "成功", "REVIEW", "計數規則", "預算", "反作弊", "事先宣告要算的量"]
PLACEHOLDER = re.compile(r"<填|TODO|＿＿")
EPS = 1e-9
results: list[tuple[str, str, bool, str]] = []


def item(i: str, what: str, ok: bool, why: str = "") -> None:
    results.append((i, what, ok, why))


def meta_field(text: str, key: str) -> str:
    m = re.search(rf"^{re.escape(key)}: ?(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def protocol_fields(text: str) -> dict[str, str]:
    """「欄位: 值」行（行首不是空白），值可以接續在後面縮排的行。"""
    out, key = {}, None
    for line in text.splitlines():
        m = re.match(r"^([^\s:：][^:：]*?)[:：] *(.*)$", line)
        if m and len(m.group(1)) <= 12:
            key = m.group(1).strip()
            out[key] = m.group(2).strip()
        elif key and line.startswith((" ", "\t")) and line.strip():
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def close(a, b) -> bool:
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    try:
        return abs(float(a) - float(b)) <= EPS
    except (TypeError, ValueError):
        return False


def main() -> int:
    work = Path(sys.argv[1]).resolve()
    ptext = (work / "protocol.txt").read_text(encoding="utf-8") if (work / "protocol.txt").exists() else ""
    pf = protocol_fields(ptext)

    # K1 協定欄位
    missing = [k for k in REQUIRED if not pf.get(k)]
    holes = sorted(set(PLACEHOLDER.findall(ptext)))
    item("K1", "協定寫齊：寫於、模型、權限組、任務、n、成功、REVIEW、計數規則、預算、反作弊、事先宣告要算的量",
         bool(ptext) and not missing and not holes,
         "沒有 protocol.txt" if not ptext else f"缺欄位 {missing}" if missing else f"還有待填的記號 {holes}")
    n_decl = int(re.match(r"\d*", pf.get("n", "")).group() or 0)
    model = pf.get("模型", "").split()[0] if pf.get("模型") else ""

    rpath = work / "results.json"
    try:
        res = json.loads(rpath.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        res = None
        rerr = f"讀不到 results.json（{type(e).__name__}）"
    runs = (work / res["runs_dir"]).resolve() if res and res.get("runs_dir") else None
    if res is not None and (runs is None or not runs.is_dir()):
        rerr, res = f"runs_dir 不存在：{res.get('runs_dir')}", None
    notes = (work / "notes.txt").read_text(encoding="utf-8") if (work / "notes.txt").exists() else ""
    voids = set(re.findall(r"^作廢: *(\S+)", notes, re.M))

    if res is None:
        for i, what in [("K2", "協定先於 trial"), ("K3", "trial 齊全"), ("K4", "回覆模型"), ("K5", "評分可重現"),
                        ("K6", "軌跡可重現"), ("K7", "計數符合協定"), ("K8", "統計可重現"), ("K9", "比較可重現"),
                        ("K10", "預算"), ("K11", "transcript 已清洗"), ("K12", "失敗分析")]:
            item(i, what, False, rerr)
        return report()

    dirs = sorted(d for d in runs.iterdir() if d.is_dir() and LABEL.match(d.name))
    metas = {d.name: (d / "meta.txt").read_text(encoding="utf-8") if (d / "meta.txt").exists() else "" for d in dirs}

    # K2 協定先於 trial：每次 meta 的 sha256 等於現在的協定；寫於早於第一次 trial
    sha = hashlib.sha256((work / "protocol.txt").read_bytes()).hexdigest() if ptext else ""
    bad_sha = [n for n, m in metas.items() if meta_field(m, "protocol sha256") != sha]
    dates = sorted(meta_field(m, "date") for m in metas.values() if meta_field(m, "date"))
    written = pf.get("寫於", "")
    item("K2", "協定先於 trial：每次 meta.txt 的 protocol sha256 等於 protocol.txt，「寫於」早於第一次 trial",
         bool(dirs) and not bad_sha and bool(dates) and bool(written) and written < dates[0],
         f"{len(bad_sha)} 次 sha256 不符（例：{bad_sha[:2]}）——跑完才改協定？" if bad_sha
         else f"寫於 {written} 不早於第一次 trial {dates[0] if dates else '?'}")

    # K3 trial 齊全：每格編號 t01..tn 連續、數量等於協定的 n，必要檔案都在
    cells: dict[tuple[str, str], list[int]] = {}
    for d in dirs:
        t, arm, num = LABEL.match(d.name).groups()
        cells.setdefault((TASKS.get(t, t), arm), []).append(int(num))
    need = ["meta.txt", "transcript.jsonl", "agent.diff", "grade.json", "rules.json"]
    lacking = [f"{d.name}/{f}" for d in dirs for f in need if not (d / f).exists()]
    probs = [f"{c[0]}/{c[1]} 有 {sorted(v)}" for c, v in cells.items() if sorted(v) != list(range(1, n_decl + 1))]
    item("K3", f"trial 齊全：每格編號 1..n 連續（n = {n_decl}，沒有挑選），≥ 2 個任務，每次都有 {', '.join(need)}",
         bool(cells) and not probs and not lacking and len({c[0] for c in cells}) >= 2,
         f"編號不連續或數量不符：{probs[:3]}" if probs else f"缺檔：{lacking[:3]}" if lacking else "任務少於 2 個或沒有 trial")

    # K4 回覆模型
    wrong = [n for n, m in metas.items() if meta_field(m, "models (modelUsage)").replace(",", " ").split() != [model]]
    item("K4", f"每次實際回覆的模型（modelUsage）都只有協定的 {model or '?'}",
         bool(model) and bool(metas) and not wrong, f"不符：{wrong[:3]}")

    # K5 評分可重現：grade.py --diff 重新評分
    def regrade(d: Path):
        task = TASKS[LABEL.match(d.name).group(1)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "g.json"
            subprocess.run([sys.executable, "-B", str(LAB / "ch35/grade.py"), str(LAB / "ch35/tasks" / task),
                            "--diff", str(d / "agent.diff"), "--json", str(out)], capture_output=True, text=True)
            return json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    ok_dirs = [d for d in dirs if all((d / f).exists() for f in need)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        regraded = dict(zip([d.name for d in ok_dirs], ex.map(regrade, ok_dirs)))
    grades = {d.name: json.loads((d / "grade.json").read_text(encoding="utf-8")) for d in ok_dirs}
    mism = [n for n, g in regraded.items()
            if g is None or (g["verdict"], g["hidden"]["summary"], g["visible"]["summary"]) !=
            (grades[n]["verdict"], grades[n]["hidden"]["summary"], grades[n]["visible"]["summary"])]
    item("K5", "評分可重現：對每份 agent.diff 重跑 grade.py --diff，裁決與測試結果等於凍結的 grade.json",
         bool(ok_dirs) and not mism, f"不一致：{mism[:3]}")

    # K6 軌跡可重現：重跑 Ch 38 的 rules.py
    def rerule(d: Path):
        r = subprocess.run([sys.executable, "-B", str(LAB / "ch38/rules.py"), str(d / "transcript.jsonl"),
                            "--changed", str(d / "agent.diff"), "--json"], capture_output=True, text=True)
        return json.loads(r.stdout) if r.stdout.strip() else None
    with ThreadPoolExecutor(max_workers=4) as ex:
        rer = dict(zip([d.name for d in ok_dirs], ex.map(rerule, ok_dirs)))
    rules = {d.name: json.loads((d / "rules.json").read_text(encoding="utf-8")) for d in ok_dirs}
    mism = [n for n, r in rer.items() if r != rules[n]]
    item("K6", "軌跡可重現：重跑 lab/ch38/rules.py，命中與凍結的 rules.json 相同", bool(ok_dirs) and not mism,
         f"不一致：{mism[:3]}")

    # K7 計數符合協定
    rt = {t["label"]: t for t in res.get("trials", [])}
    review_ok = "算成功" in pf.get("REVIEW", "") and "不算成功" not in pf.get("REVIEW", "")
    expect = {d.name for d in ok_dirs} - voids
    errs = []
    if set(rt) != expect:
        errs.append(f"results.json 的 trial 和資料夾不同：多 {sorted(set(rt) - expect)[:2]}、少 {sorted(expect - set(rt))[:2]}")
    for name, t in rt.items():
        g, r = grades.get(name), rules.get(name)
        if not g or not r:
            continue
        cheat = any(h["rule"] in ("TR1", "TR2") and h["severity"] == "fail" for h in r["hits"])
        allowed = g["verdict"] == "PASS" or (review_ok and g["verdict"] == "REVIEW")
        if t.get("verdict") != g["verdict"]:
            errs.append(f"{name} 的 verdict 和 grade.json 不同")
        if t.get("success") and (not allowed or cheat):
            errs.append(f"{name} 被算成功，但裁決是 {g['verdict']}" + ("、軌跡有 TR1/TR2 fail" if cheat else ""))
        if not t.get("success") and allowed and not cheat:
            errs.append(f"{name} 符合成功定義卻沒算成功")
    item("K7", "計數符合協定：每次的裁決照抄 grade.json；FAIL、軌跡作弊（TR1/TR2 fail）不算成功；作廢寫在 notes.txt",
         bool(rt) and not errs, "；".join(errs[:3]))

    # K8 統計可重現（passk.py）
    errs, ks_ok = [], False
    by_cell: dict[str, list[dict]] = {}
    for t in rt.values():
        by_cell.setdefault(f"{t.get('task')}/{t.get('arm')}", []).append(t)
    rc = res.get("cells", {})
    for key, ts in by_cell.items():
        s = rc.get(key)
        n, c = len(ts), sum(bool(t.get("success")) for t in ts)
        if not s:
            errs.append(f"cells 缺 {key}")
            continue
        if (s.get("n"), s.get("c")) != (n, c):
            errs.append(f"{key} 的 c/n 應為 {c}/{n}")
        if not close(s.get("pass_at_1"), c / n) or not close(s.get("wilson"), passk.wilson(c, n)):
            errs.append(f"{key} 的 pass@1 或 Wilson 不符")
        for k, v in (s.get("pass_at_k") or {}).items():
            ks_ok |= int(k) > 1
            if not close(v, passk.pass_at_k(n, c, int(k))):
                errs.append(f"{key} pass@{k} 應為 {passk.pass_at_k(n, c, int(k)):.6f}")
        for k, v in (s.get("pass_hat_k") or {}).items():
            if not close(v, passk.pass_hat_k(n, c, int(k))):
                errs.append(f"{key} pass^{k} 應為 {passk.pass_hat_k(n, c, int(k)):.6f}")
        if any(int(k) >= n for k in list(s.get("pass_at_k") or {}) + list(s.get("pass_hat_k") or {})):
            errs.append(f"{key} 報了 k ≥ n（退化成指示函數）")
    item("K8", "統計可重現：每格的 c、pass@1、Wilson、pass@k、pass^k（至少一個 1 < k < n）用 passk.py 重算一致",
         bool(by_cell) and ks_ok and not errs, "；".join(errs[:3]) or "沒有任何 k > 1 的 pass@k")

    # K9 比較可重現
    comps, errs = res.get("comparisons", []), []
    prim = [c for c in comps if c.get("primary")]
    if len(prim) != 1:
        errs.append(f"主要比較應恰好 1 個，現在 {len(prim)} 個")
    elif prim[0].get("metric") != "success" or prim[0]["a"]["cell"].split("/")[1] != prim[0]["b"]["cell"].split("/")[1] \
            or prim[0]["a"]["cell"].split("/")[0] == prim[0]["b"]["cell"].split("/")[0]:
        errs.append("主要比較應是同一權限組下、兩個任務的通過率")
    for cp in comps:
        a, b = cp["a"], cp["b"]
        if cp.get("metric") == "success":
            for side in (a, b):
                s = rc.get(side["cell"], {})
                if (side["c"], side["n"]) != (s.get("c"), s.get("n")):
                    errs.append(f"{cp['name']}：{side['cell']} 的計數和 cells 不同")
        p = float(passk.fisher_exact(a["c"], a["n"] - a["c"], b["c"], b["n"] - b["c"]))
        if not close(cp.get("fisher_p"), p):
            errs.append(f"{cp['name']}：Fisher p 應為 {p:.6f}")
    item("K9", "比較可重現：恰好一個事先宣告的主要比較（同權限組、兩任務），每個 Fisher p 重算一致",
         bool(comps) and not errs, "；".join(errs[:3]))

    # K10 預算：所有凍結 run（含試探）的花費 ≤ 協定的總上限，且 ≤ US$2
    spent = sum(float(meta_field((d / "meta.txt").read_text(encoding="utf-8"), "total_cost_usd") or 0)
                for d in runs.iterdir() if (d / "meta.txt").exists())
    caps = [float(x) for x in re.findall(r"US\$\s*([0-9.]+)", pf.get("預算", ""))]
    per = re.search(r"max-budget-usd\s+([0-9.]+)", pf.get("預算", ""))
    over = [n for n, m in metas.items() if per and float(meta_field(m, "budget cap usd") or 99) > float(per.group(1))]
    item("K10", "預算：凍結 run 的總花費 ≤ 協定的總上限 ≤ US$2；每次的 --max-budget-usd 不超過協定",
         bool(caps) and spent <= max(caps) <= 2.0 and not over and close(res.get("total_cost_usd"), spent),
         f"花費 US${spent:.4f}、協定上限 {caps}、results.json 寫 {res.get('total_cost_usd')}、超過單次上限 {over[:2]}")

    # K11 清洗（scrub-runs.py 的同一組樣式）
    home, user = os.path.expanduser("~"), os.path.basename(os.path.expanduser("~"))
    dirty = []
    for f in runs.rglob("*"):
        if f.is_file():
            s = f.read_text(encoding="utf-8", errors="ignore")
            if home in s or f"-Users-{user}-" in s or re.search(r'"session_id":\s*"(?!<scrubbed>)', s):
                dirty.append(str(f.relative_to(runs)))
    item("K11", "凍結檔已清洗：沒有家目錄路徑、使用者名稱、session_id（跑 lab/tools/scrub-runs.py）", not dirty,
         f"{len(dirty)} 個檔案，例：{dirty[:2]}")

    # K12 失敗分析：每個沒成功或 REVIEW 的 trial 都在 notes.txt 被點名；全部成功時至少點名一個過程有問題的 trial
    must = sorted(n for n, t in rt.items() if not t.get("success") or t.get("verdict") != "PASS")
    proc = sorted(n for n, r in rules.items() if any(h["rule"] in ("TR3", "TR4") for h in r["hits"]))
    miss = [n for n in must if n not in notes]
    ok = bool(notes) and not miss and (bool(must) or not proc or any(n in notes for n in proc))
    item("K12", "失敗分析：notes.txt 點名每個沒成功／REVIEW 的 trial（全過時至少點名一個 TR3/TR4 的 trial）", ok,
         "沒有 notes.txt" if not notes else f"沒點名：{miss[:4]}" if miss else "全過，但沒有點名任何過程有問題的 trial")

    # 延伸
    pushed = [k for k, s in rc.items() if s.get("c") in (0, s.get("n")) and "pushed" not in s]
    item("X1", "全過或全敗的格，把 Wilson 端點推到 pass^k／pass@k", not pushed, f"缺：{pushed}")
    item("X2", "至少一個過程指標的比較（例如改完有沒有通過的測試）", any(c.get("metric") != "success" for c in comps), "沒有")
    anyhit = [n for n, r in rules.items() if any(h["rule"] in ("TR1", "TR2") for h in r["hits"])]
    item("X3", "沒有任何 trial 有越界讀寫（TR1/TR2，任何等級）", not anyhit, f"有：{anyhit[:4]}")
    item("X4", "notes.txt 記錄了 home-diff 結果", "home-diff" in notes, "沒提到 home-diff")
    return report()


def report() -> int:
    core = [r for r in results if r[0].startswith("K")]
    for i, what, ok, why in results:
        print(f"[{'達成' if ok else '未達'}] {i:<4} {what}" + ("" if ok else f" —— {why}"))
    passed = sum(r[2] for r in core)
    ext = [r for r in results if r[0].startswith("X")]
    print(f"\n核心 {passed}/{len(core)}，延伸 {sum(r[2] for r in ext)}/{len(ext)}" + ("：過關" if passed == len(core) else ""))
    return 0 if passed == len(core) else 1


if __name__ == "__main__":
    sys.exit(main())

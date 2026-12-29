"""把 rules.json 轉成 Prometheus 規則，再用 promtool 確認：平常不響，全部失敗十分鐘會叫人。需要 promtool。

用法：uv run python practice-b/export.py <資料夾> [輸出.yml]
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from srelab.traffic import NAMES, TARGET              # noqa: E402

TEXT = ("impact", "look", "first", "owner", "runbook")


def expr(r):
    j = r["journey"]
    if r["kind"] == "nodata":
        return f"absent({j}_total)"
    phase = "" if r.get("phase", "normal") == "all" else f'phase="{r.get("phase", "normal")}"'
    bad = f'{j}_total{{{phase}{"," if phase else ""}result="bad"}}'
    ratio = lambda w: f"sum(rate({bad}[{w}m])) / sum(rate({j}_total{{{phase}}}[{w}m]))"
    enough = lambda w: f"sum(increase({bad}[{w}m])) >= {r['min_bad']}"
    if r["kind"] == "ratio":
        w = r["window_min"]
        return f"{ratio(w)} > {r['above']} and {enough(w)}"
    limit = f"{r['burn']} * {round(1 - TARGET[j], 6)}"
    return f"{ratio(r['long_min'])} > {limit} and {ratio(r['short_min'])} > {limit} and {enough(r['long_min'])}"


def convert(d):
    """JSON 也是合法的 YAML，所以直接寫 JSON。上版檢查需要版本標籤，這裡不轉。"""
    out = []
    for r in d["rules"]:
        if r["kind"] != "release":
            rule = {"alert": r["name"], "expr": expr(r), "labels": {"severity": r["action"], "journey": r["journey"]},
                    "annotations": {k: r[k] for k in TEXT}}
            out.append(rule | ({"for": f"{r['minutes']}m"} if r["kind"] == "nodata" else {}))
    return {"groups": [{"name": "journeys", "interval": "1m", "rules": out}]}


def drill(j):
    """兩小時正常，接著全部失敗。問 ALERTS：有沒有任何一條叫人的在響。"""
    q = f'count(ALERTS{{alertstate="firing",severity="page",journey="{j}"}}) or vector(0)'
    ask = lambda at, op: {"expr": f"({q}) {op}", "eval_time": at, "exp_samples": [{"labels": "{}", "value": 1}]}
    return {"name": NAMES[j], "interval": "1m",
            "input_series": [{"series": f'{j}_total{{phase="normal",result="good"}}', "values": "0+20x120 2400x20"},
                             {"series": f'{j}_total{{phase="normal",result="bad"}}', "values": "0x120 20+20x20"}],
            "promql_expr_test": [ask("2h", "== bool 0"), ask("2h10m", "> bool 0")]}


def main(folder, target=None):
    d = json.loads((Path(folder) / "rules.json").read_text(encoding="utf-8"))
    made = convert(d)
    text = json.dumps(made, ensure_ascii=False, indent=1)
    if target:
        Path(target).write_text(text, encoding="utf-8")
    n = len(made["groups"][0]["rules"])
    if not n:
        sys.exit("沒有可以轉的規則，沒有檢查")
    skipped = [r["name"] for r in d["rules"] if r["kind"] == "release"]
    print(f"[轉成 Prometheus 規則] {n} 條" + (f"；沒有轉：{'、'.join(skipped)}（需要版本標籤）" if skipped else ""))
    bad = 0
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "rules.yml").write_text(text, encoding="utf-8")
        r = subprocess.run(["promtool", "check", "rules", str(Path(t) / "rules.yml")], capture_output=True, text=True)
        print(f"  promtool check rules：{'通過' if r.returncode == 0 else '失敗' + r.stdout + r.stderr}")
        bad += r.returncode != 0
        for j in TARGET:
            test = {"rule_files": ["rules.yml"], "evaluation_interval": "1m", "tests": [drill(j)]}
            (Path(t) / "test.yml").write_text(json.dumps(test, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["promtool", "test", "rules", str(Path(t) / "test.yml")], capture_output=True, text=True)
            print(f"  {NAMES[j]}：平常安靜、全部失敗十分鐘內叫人　{'通過' if r.returncode == 0 else '沒有通過'}")
            bad += r.returncode != 0
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("用法：uv run python practice-b/export.py <資料夾> [輸出.yml]")
    sys.exit(main(*sys.argv[1:]))

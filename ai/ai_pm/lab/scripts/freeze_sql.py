#!/usr/bin/env python3
"""把 SQL 查詢與確定性腳本的實跑輸出凍結到 runs/<run>/（Ch 38、Ch 39）。

  uv run python scripts/freeze_sql.py --run ch38_queries \
      --sql sql/funnel.sql --sql sql/ch38_ratio_denominator.sql \
      --cmd "ci=uv run python scripts/ci.py"

- SQL 一律用 macOS 的命令列 /usr/bin/sqlite3（作者環境 3.51.0）跑：`sqlite3 -header -column <db> < <sql>`；
  輸出存成 runs/<run>/<查詢檔名去掉 .sql>.txt。
- --cmd 是「名稱=指令」，指令在 LAB 目錄執行，輸出存成 runs/<run>/<名稱>.txt。
- runs/<run>/commands.sh 記每一支的實際指令；MANIFEST.json 記日期、sqlite3 版本、資料庫的 content_sha256
  （gen_events.content_hash，跨 SQLite 版本成立）、每個輸入檔與輸出檔的 sha256。
- 這些都是確定性輸出：同一個 events.db 重跑應該得到一模一樣的檔案。已存在的輸出不覆寫，除非加 --force；
  加 --check 則只重跑並比對，不寫檔。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import shlex
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from gen_events import content_hash  # noqa: E402

SQLITE = "/usr/bin/sqlite3"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run_sql(db: pathlib.Path, sql: pathlib.Path) -> tuple[str, bytes]:
    cmd = f"{SQLITE} -header -column {shlex.quote(str(db.relative_to(LAB)))} < {shlex.quote(str(sql.relative_to(LAB)))}"
    p = subprocess.run(cmd, shell=True, cwd=LAB, capture_output=True)
    if p.returncode != 0:
        raise SystemExit(f"{sql}: {p.stderr.decode()}")
    return cmd, p.stdout


def run_cmd(cmd: str) -> bytes:
    p = subprocess.run(cmd, shell=True, cwd=LAB, capture_output=True)
    if p.returncode != 0:
        raise SystemExit(f"{cmd}: {p.stderr.decode()}")
    return p.stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--db", default="data/events.db")
    ap.add_argument("--sql", action="append", default=[])
    ap.add_argument("--cmd", action="append", default=[], help="名稱=指令")
    ap.add_argument("--note", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check", action="store_true", help="重跑並和凍結的輸出比對，不寫檔")
    a = ap.parse_args()

    out = LAB / "runs" / a.run
    db = (LAB / a.db).resolve()
    jobs = []
    for s in a.sql:
        sp = (LAB / s).resolve()
        cmd, data = run_sql(db, sp)
        jobs.append({"name": sp.stem, "kind": "sql", "input": str(sp.relative_to(LAB)),
                     "input_sha256": sha(sp.read_bytes()), "command": cmd, "data": data})
    for spec in a.cmd:
        name, cmd = spec.split("=", 1)
        jobs.append({"name": name, "kind": "cmd", "input": None, "input_sha256": None, "command": cmd,
                     "data": run_cmd(cmd)})

    if a.check:
        bad = 0
        for j in jobs:
            f = out / f"{j['name']}.txt"
            same = f.exists() and f.read_bytes() == j["data"]
            bad += not same
            print(f"{'OK  ' if same else 'DIFF'} {f.relative_to(LAB)}")
        return 1 if bad else 0

    out.mkdir(parents=True, exist_ok=True)
    for j in jobs:
        f = out / f"{j['name']}.txt"
        if f.exists() and not a.force:
            raise SystemExit(f"{f} 已存在（凍結）；要覆寫請加 --force")
    for j in jobs:
        (out / f"{j['name']}.txt").write_bytes(j["data"])
    (out / "commands.sh").write_text(
        "#!/bin/sh\n# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出\n"
        + "".join(f"{j['command']} > runs/{a.run}/{j['name']}.txt\n" for j in jobs), encoding="utf-8")
    ver = subprocess.run([SQLITE, "--version"], capture_output=True, text=True).stdout.split()[0]
    manifest = {
        "run": f"runs/{a.run}",
        "created": dt.date.today().isoformat(),
        "started": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "kind": "deterministic（SQL 與腳本，沒有模型呼叫）",
        "sqlite3_cli": f"{SQLITE} {ver}",
        "db": a.db,
        "db_content_sha256": content_hash(db),
        "outputs": [{"name": f"{j['name']}.txt", "kind": j["kind"], "input": j["input"],
                     "input_sha256": j["input_sha256"], "command": j["command"], "output_sha256": sha(j["data"])}
                    for j in jobs],
        "reproduce": f"uv run python scripts/freeze_sql.py --run {a.run} --check " + " ".join(
            [f"--sql {j['input']}" for j in jobs if j["kind"] == "sql"]
            + [shlex.quote(f"--cmd={j['name']}={j['command']}") for j in jobs if j["kind"] == "cmd"]),
    }
    if a.note:
        manifest["note"] = a.note
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out.relative_to(LAB)), "files": [f"{j['name']}.txt" for j in jobs]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

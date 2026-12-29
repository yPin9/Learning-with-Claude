"""最小研究庫：五個 CSV → SQLite → 幾個固定的問題。
用法：uv run python ch07/repo.py [關鍵字]   只跑名稱含關鍵字的查詢"""
import csv
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
TODAY = "2026-12-02"  # 案例裡的今天
SCHEMA = """
PRAGMA foreign_keys = ON;   -- SQLite 預設不檢查外鍵，每次連線都要打開
CREATE TABLE observations (id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL, date TEXT NOT NULL, segment TEXT,
  quality TEXT CHECK (quality IN ('具體', '引導')), tag TEXT NOT NULL, observation TEXT NOT NULL, quote TEXT, raw_delete_by TEXT);
CREATE TABLE insights (id TEXT PRIMARY KEY, statement TEXT NOT NULL, written TEXT NOT NULL, review_by TEXT NOT NULL, recheck_when TEXT);
CREATE TABLE evidence (insight TEXT REFERENCES insights, observation TEXT REFERENCES observations, stance TEXT CHECK (stance IN ('支持', '反對')));
CREATE TABLE decisions (id TEXT PRIMARY KEY, backlog TEXT, title TEXT NOT NULL, decided_on TEXT NOT NULL, owner TEXT NOT NULL, reverse_if TEXT);
CREATE TABLE decision_insights (decision TEXT REFERENCES decisions, insight TEXT REFERENCES insights);
"""


def load():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    for t in ("observations", "insights", "evidence", "decisions", "decision_insights"):
        with open(HERE / "repo" / f"{t}.csv", encoding="utf-8") as f:
            rows = [[v or None for v in r] for r in csv.reader(f)][1:]
        db.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(rows[0]))})", rows)
    return db


def bad_quotes(db):
    """訪談的引文要真的出現在那一個回答裡。"""
    for oid, src, quote in db.execute("SELECT id, source, quote FROM observations WHERE kind = '訪談'"):
        doc, a = src.split("-A")
        text = Path(f"data/interviews/{doc}.md").read_text(encoding="utf-8")
        if quote not in re.search(rf"^- A{a}：(.+)$", text, re.M)[1]:
            yield oid


if __name__ == "__main__":
    db, only = load(), " ".join(sys.argv[1:])
    n = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("observations", "insights", "decisions")}
    if not only:
        print(f"觀察 {n['observations']} 筆、洞察 {n['insights']} 條、決定 {n['decisions']} 個；引文對不上原稿的：{list(bad_quotes(db)) or '無'}")
    for block in re.split(r"^-- name: ", (HERE / "queries.sql").read_text(encoding="utf-8"), flags=re.M)[1:]:
        name, sql = block.split("\n", 1)
        if only not in name:
            continue
        cur = db.execute(sql, {"today": TODAY} if ":today" in sql else {})
        print(f"\n[{name}]\n  " + " | ".join(c[0] for c in cur.description))
        for r in cur.fetchall() or [("（沒有）",)]:
            print("  " + " | ".join(str(v) for v in r))

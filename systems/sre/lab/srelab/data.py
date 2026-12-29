"""讀 data/ 的小工具：rows("incidents") 回傳 dict 清單；檔案是空的就報錯。"""
import csv
import json
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "data"


def rows(name):
    with open(DIR / f"{name}.csv", encoding="utf-8", newline="") as f:
        out = list(csv.DictReader(f))
    if not out:
        raise ValueError(f"{name}.csv 沒有資料")
    return out


def deps():
    return json.loads((DIR / "deps.json").read_text(encoding="utf-8"))

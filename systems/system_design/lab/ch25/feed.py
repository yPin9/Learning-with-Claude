"""合成的山羌檔案：五天、每天一個檔，藏著幾種真的會遇到的怪事。固定種子。"""
import random
from datetime import datetime, timedelta

from sdlab import case

WORDS = ["已收件", "運送中", "配送中", "已送達"]


def stamp(t, rng):
    """兩種時間格式：2026/12/20 14:20，或民國年 0115-12-20 142000。八成是前者。"""
    return t.strftime("%Y/%m/%d %H:%M") if rng.random() < .8 else f"{t.year - 1911:04d}{t:-%m-%d %H%M%S}"


def files(rows=400, seed=case.SEED):
    """{檔名: [一行一筆]}。第 4 天重送第 3 天的內容，換了檔名。"""
    rng = random.Random(seed); out = {}
    for d in range(5):
        day = datetime(2026, 12, 20) + timedelta(days=d); lines = []
        for i in range(rows):
            word = rng.choice(WORDS); r = rng.random()
            if r < .01: word = "已送達管理室待領"            # 還沒到收件人手上
            elif r < .015: word = "已送達."                   # 尾巴多一個點
            no = f"TW{rng.randrange(10**9):09d}" + ("  " if rng.random() < .02 else "")
            lines.append(f"{no}|{word}|{stamp(day + timedelta(minutes=rng.randrange(1_440)), rng)}")
        out[f"SQ{day:%Y%m%d}.txt"] = lines
    out["SQ20261223_r.txt"] = out["SQ20261222.txt"]
    return out

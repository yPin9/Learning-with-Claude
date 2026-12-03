#!/usr/bin/env python3
"""產生「接近真實密度」的行事曆 data/calendar_dense.json（合成資料，固定 seed）。

為什麼需要它：Ch 8 的 PoC 用的 calendar.json 只有 16 筆預約，像玩具資料；真實租戶的三間房一天各有好幾筆會議。
上線前的錯誤分析（Ch 28 起）改用這份行事曆。做法：
  1. 保留 calendar.json 原有的 16 筆預約。
  2. 2026-12-02～2026-12-18 的平日，每間房每天補 3–6 筆會議（30 分鐘刻度、30–120 分鐘長）。
  3. 所有請求集 gold 裡「應該提案」的時段（--protect 指定的檔案）在對應房間保持空著，所以 gold 仍然成立；
     其中約一半的保護時段，旁邊刻意放一筆「剛好相鄰」的預約（結束時間＝提案開始，或開始時間＝提案結束），
     用來測半開區間 [start, end) 的判斷。
用法（在 lab/ 底下）：
  uv run python scripts/gen_calendar_dense.py --protect data/requests/analysis_100.jsonl data/requests/testset_50.jsonl
"""
import argparse
import datetime as dt
import json
import pathlib
import random

LAB = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = ["Alice", "Bob", "Carol", "David", "Erin", "Frank", "Grace", "Henry", "Ivy", "Jason"]


def mins(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def hhmm(x: int) -> str:
    return f"{x // 60:02d}:{x % 60:02d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protect", nargs="*", default=[])
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--out", default="data/calendar_dense.json")
    ap.add_argument("--force", action="store_true", help="允許覆寫已存在的輸出檔")
    a = ap.parse_args()
    if (LAB / a.out).exists() and not a.force:
        # 凍結 run 的 MANIFEST 依路徑讀行事曆；覆寫 calendar_dense.json 會讓 analysis_v1 等 run 對錯行事曆重評（2026-12-03 加的保護）
        raise SystemExit(f"{a.out} 已存在。凍結的 run 依路徑讀它，覆寫會改變它們的評分；請用 --out 寫新檔，確定要覆寫才加 --force")
    rng = random.Random(a.seed)
    base = json.loads((LAB / "data" / "calendar.json").read_text(encoding="utf-8"))
    rooms = list(base["rooms"])
    busy = {}  # (date, room) -> list of (s, e)
    for b in base["bookings"]:
        busy.setdefault((b["date"], b["room"]), []).append((mins(b["start"]), mins(b["end"])))

    protected = {}  # (date, room) -> list of (s, e)
    for f in a.protect:
        p = LAB / f
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            g = json.loads(line)["gold"]
            wants = g["action"] == "propose" or "propose" in g.get("also_ok", [])
            if not wants:
                continue
            if "window" in g:
                w = g["window"]
                for r in (g.get("rooms") or rooms):
                    protected.setdefault((w["date"], r), []).append((mins(w["earliest"]), mins(w["latest_start"]) + w["duration_min"]))
            elif all(k in g for k in ("date", "start", "end")):
                for r in (g.get("rooms") or rooms):
                    protected.setdefault((g["date"], r), []).append((mins(g["start"]), mins(g["end"])))

    def free(key, s, e):
        return all(e <= bs or be <= s for bs, be in busy.get(key, []) + protected.get(key, []))

    added = []
    # 相鄰陷阱：保護時段旁邊放一筆剛好相鄰的預約
    for (date, room), spans in sorted(protected.items()):
        for s, e in spans:
            if rng.random() < 0.5:
                cand = [(s - 60, s), (e, e + 60)]
                rng.shuffle(cand)
                for cs, ce in cand:
                    if 8 * 60 <= cs and ce <= 20 * 60 and free((date, room), cs, ce):
                        busy.setdefault((date, room), []).append((cs, ce))
                        added.append({"date": date, "room": room, "start": hhmm(cs), "end": hhmm(ce), "by": rng.choice(PEOPLE), "kind": "adjacent"})
                        break
    # 一般密度：平日每間房補到 3–6 筆
    d0 = dt.date(2026, 12, 2)
    for k in range(17):
        day = d0 + dt.timedelta(days=k)
        if day.weekday() >= 5:
            continue
        date = day.isoformat()
        for room in rooms:
            target = rng.randint(3, 6)
            tries = 0
            while len(busy.get((date, room), [])) < target and tries < 200:
                tries += 1
                dur = rng.choice([30, 60, 60, 60, 90, 120])
                s = rng.randrange(8 * 60, 20 * 60 - dur + 1, 30)
                if date == "2026-12-02" and s < 14 * 60 + 5:
                    continue  # 今天已經過去的時段不補
                if free((date, room), s, s + dur):
                    busy.setdefault((date, room), []).append((s, s + dur))
                    added.append({"date": date, "room": room, "start": hhmm(s), "end": hhmm(s + dur), "by": rng.choice(PEOPLE), "kind": "density"})

    out = dict(base)
    allb = base["bookings"] + [{k: v for k, v in b.items() if k != "kind"} for b in added]
    out["bookings"] = sorted(allb, key=lambda b: (b["date"], b["room"], b["start"]))
    out["note"] = "合成資料：保留 calendar.json 的 16 筆，再依 scripts/gen_calendar_dense.py（seed %d）補上平日密度與相鄰陷阱。" % a.seed
    (LAB / a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    n_adj = sum(1 for b in added if b["kind"] == "adjacent")
    print(f"{a.out}: {len(out['bookings'])} bookings (base {len(base['bookings'])} + density {len(added) - n_adj} + adjacent traps {n_adj})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

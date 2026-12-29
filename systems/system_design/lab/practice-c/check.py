"""檢查練習 C 的三份交付。用法：uv run python practice-c/check.py practice-c/mine
看得到：漏掉的規則、沒有下落的列、數字對不上的報告、日期互相衝突的計畫、沒有退路的步驟。
看不到：判定對不對、簽名的人是不是真的問過、門檻合不合理。結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import ast
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path[:0] = [".", "practice-c"]
import _answers
import feed
import legacy
import shadow
from sdlab import doc

STATUS = {"created", "picked_up", "at_origin_hub", "line_haul", "at_dest_hub", "loaded", "out_for_delivery", "delivered", "returned", "unknown"}
START, PER_WEEK, SHADOW, ELEPHANT, FESTIVAL = date(2027, 2, 15), 6, 14, date(2027, 4, 1), date(2027, 6, 18)
ACTS = ("照舊", "改正", "先問")


def day(text):
    m = re.search(r"\d{4}-\d\d-\d\d", text or "")
    try: return date.fromisoformat(m[0]) if m else None
    except ValueError: return None


def filled(text): return len((text or "").strip(" —-")) >= 2


def adapter(r, folder):
    """一、轉接層：隱藏案例要和舊的一樣；唯一可以不同的，是看不懂的代碼改記 unknown。回傳 (read, 有沒有改成 unknown)。"""
    path = folder / "adapter.py"
    if not r.need(path.is_file(), "沒有 adapter.py"): return None, False
    try: tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as e: r.need(False, f"adapter.py 語法錯誤：第 {e.lineno} 行"); return None, False
    used = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    if not r.need(not used & {"legacy", "feed", "_answers", "shadow", "importlib"}, "adapter.py 不可以匯入舊匯入器或檢查用的程式"): return None, False
    try: read = shadow.load(folder)
    except Exception as e: r.need(False, f"adapter.py 載入失敗：{type(e).__name__} {e}"); return None, False
    changed = False
    for case, lines in _answers.hidden().items():
        try: events, dropped = read(case, list(lines)); got = [shadow.same(e) for e in events]
        except Exception as e: r.need(False, f"{case} 執行失敗：{type(e).__name__} {e}"); continue
        odd = Counter()
        for s, o, n in shadow.diff(legacy.run("企鵝冷鏈", case, lines), got):
            if o and n and (o[0], o[2], o[3]) == (n[0], n[2], n[3]) and (o[1], n[1]) == ("picked_up", "unknown") and any(e["tracking_no"] == n[0] and e["status"] == "unknown" and e["status_raw"].upper() not in ("P1", "H1", "T1", "D1", "D9", "R1") for e in events): changed = True
            else: odd[s] += 1
        r.need(not odd, f"{case} 和舊的不同：" + "；".join(f"{k} {v} 筆" for k, v in odd.most_common(3)))
        rows = sum(1 for x in lines[1:] if not x.startswith("#END"))
        r.need(len(events) + len(dropped) == rows, f"{case} 有 {rows} 列，只有 {len(events) + len(dropped)} 列有下落")
        r.need(all(len(d) == 2 and filled(str(d[1])) for d in dropped), f"{case} 沒收的列沒有寫原因")
        r.need(all(e["status"] in STATUS and e["status_raw"] and e["source"] == "企鵝冷鏈" and e["occurred_at"].endswith("+08:00") for e in events), f"{case} 的事件欄位不合規定")
    return read, changed


def rules(r, folder, changed):
    """二、規則清單：每條附一個最小範例，拿去跑舊匯入器，要剛好用到一條規則。"""
    path = folder / "rules.json"
    if not r.need(path.is_file(), "沒有 rules.json"): return
    try: rows = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e: r.need(False, f"rules.json 讀不懂：第 {e.lineno} 行"); return
    found = {}
    for x in rows:
        no, c = x.get("編號", "（沒有編號）"), x.get("物流商")
        if not r.need(c in legacy.CARRIERS, f"{no} 的物流商不認得：{c}"): continue
        try: hit = _answers.hits(c, x.get("範例", []))
        except Exception as e: r.need(False, f"{no} 的範例餵給舊匯入器會當掉：{type(e).__name__}"); continue
        r.need(len(hit) == 1, f"{no} 的範例" + ("沒有用到任何隱藏規則" if not hit else f"同時用到 {len(hit)} 條規則，請拆開"))
        if len(hit) == 1:
            k = hit.pop(); r.need(k not in found, f"{no} 和 {found.get(k, {}).get('編號')} 是同一條規則"); found[k] = x
        r.need(x.get("判定") in ACTS, f"{no} 的判定要是 {'、'.join(ACTS)}")
        r.need(all(filled(x.get(f)) for f in ("規則", "在哪裡看到", "理由", "誰決定")), f"{no} 有空白欄位")
        if x.get("判定") == "改正": r.need(day(x.get("誰決定")), f"{no} 要改掉舊行為，誰決定那一欄要有人名和日期")
    mine = [k for k in found if _answers.RULES[k][0] == "企鵝冷鏈"]; other = {_answers.RULES[k][0] for k in found} - {"企鵝冷鏈"}
    r.need(len(mine) >= 8, f"企鵝的規則找到 {len(mine)} 條，至少 8 條"); r.need(len(other) >= 3, f"其他五家只涵蓋 {len(other)} 家，至少 3 家")
    fixed = {k for k, x in found.items() if x.get("判定") == "改正"}
    r.need(changed == ("ELSE" in fixed), "轉接層改了看不懂的代碼，規則清單卻沒有寫「改正」" if changed else "規則清單寫了「改正」看不懂的代碼，轉接層卻沒有改")
    r.need(not {k for k in fixed if _answers.RULES[k][0] == "企鵝冷鏈"} - {"ELSE"}, "除了看不懂的代碼，這一次都先照舊；要改的寫「先問」，切換完再改")


def pick(tables, column): return next((t for t in tables if t and column in t[0]), [])


def plan(r, folder, read):
    """三、計畫：順序、退路、停止條件、搬移、影子報告。日期之間要對得起來，報告的數字會重算。"""
    path = folder / "plan.md"
    if not r.need(path.is_file(), "沒有 plan.md"): return
    t = doc.tables(path.read_text(encoding="utf-8"))

    order = pick(t, "切換日"); r.need(sorted(x["物流商"] for x in order) == sorted(legacy.CARRIERS), "順序表要六家各一列")
    done, prev, cuts = 12, None, []
    for x in order:
        c, d = x["物流商"], day(x["切換日"]); n = re.search(r"\d+", x.get("人日", ""))
        if not r.need(d and n, f"{c} 缺切換日或人日"): continue
        done += int(n[0]); ready = START + timedelta(days=done / PER_WEEK * 7 + SHADOW); cuts.append(d)
        r.need(d >= ready, f"{c} 的切換日太早：累計 {done} 人日，加上兩週影子，最快 {ready}")
        r.need(abs((d - ELEPHANT).days) > 7, f"{c} 切在大象上線前後一週內"); r.need(abs((d - FESTIVAL).days) > 7, f"{c} 切在檔期前後一週內")
        r.need(not prev or d > prev, f"{c} 的切換日沒有排在前一家之後"); prev = d; r.need(filled(x.get("為什麼排這裡")), f"{c} 沒寫為什麼排這裡")
    r.need(order and order[0]["物流商"] == "企鵝冷鏈", "第一家要是企鵝冷鏈，你只寫了它的轉接層")

    steps = pick(t, "誰算數"); r.need([x["誰算數"] for x in steps] == ["舊", "舊", "舊", "新", "新"], "退路表要五步（0 到 4），前三步算數的是舊的")
    for x in steps:
        s = x["步驟"]; r.need(filled(x.get("退回去")), f"步驟「{s}」沒寫怎麼退"); r.need(re.search(r"\d", x.get("要多久", "")) or "不用退" in x.get("退回去", ""), f"步驟「{s}」沒寫退回去要多久")
        r.need(filled(x.get("看到什麼就停")), f"步驟「{s}」沒寫看到什麼就停")
    if len(steps) == 5:
        r.need("處理過" in steps[3]["退回去"], "切換那一步的退路，沒寫新舊怎麼共用「處理過什麼」的紀錄"); d = day(steps[3].get("演練日"))
        r.need(d and cuts and d < min(cuts), "切換的退路要在第一家切換之前演練過")

    stop = pick(t, "門檻"); r.need(len(stop) >= 4, f"停止條件 {len(stop)} 條，至少 4 條")
    for x in stop: r.need(re.search(r"\d", x["門檻"]) and filled(x.get("誰看")) and filled(x.get("碰到之後")), f"停止條件「{x.get('看什麼')}」缺數字、人或動作")
    for w in ("看不懂", "筆數", "長相", "通知"): r.need(any(w in x.get("看什麼", "") for x in stop), f"停止條件沒有提到「{w}」")

    move = pick(t, "單向門"); dates = [day(x["日期"]) for x in move]; r.need(len(move) >= 5 and all(dates) and dates == sorted(dates), "搬移表至少 5 步，每步有日期，照先後排")
    for x in move: r.need(re.search(r"\d", x.get("做完的證據", "")), f"搬移「{x['動作']}」的證據沒有數字"); r.need(filled(x.get("退路")), f"搬移「{x['動作']}」沒寫退路")
    kill = [x for x in move if "刪" in x["動作"]]; replay = [day(x["日期"]) for x in move if "重播" in x["動作"]]
    r.need(kill and replay, "搬移表要有「重播」和「刪」這兩種步驟")
    for x in kill:
        d = day(x["日期"]); r.need(x["單向門"] == "是", f"「{x['動作']}」是單向門")
        if d and cuts and all(replay): r.need(d > max(replay) and d >= max(cuts) + timedelta(days=14), f"「{x['動作']}」太早：要在重播全部完成、最後一家切換滿兩週之後"); r.need(abs((d - FESTIVAL).days) > 7, f"「{x['動作']}」排在檔期前後一週內")

    if read is None: return
    total, heap, _ = shadow.compare(read, feed.history()); said = {x["長相"]: x for x in pick(t, "長相")}
    num = lambda x: int((re.sub(r"[^\d]", "", (x or {}).get("筆數", "")) or -1))
    r.need(num(said.pop("合計比對", None)) == total, f"影子報告的「合計比對」應該是 {total:,} 筆")
    for k, v in heap.items():
        if r.need(k in said, f"影子報告少了一種長相：{k}（{v} 筆）"): r.need(num(said[k]) == v, f"影子報告「{k}」寫 {num(said[k])} 筆，重算是 {v} 筆"); r.need(filled(said[k].get("判定")) and day(said[k].get("誰決定")), f"影子報告「{k}」缺判定、人名或日期")
    for k in said: r.need(k in heap, f"影子報告有一種長相，重跑沒有出現：{k}")


def check(folder):
    folder = Path(folder); r = doc.Report(folder.name)
    if not folder.is_dir() or not any(folder.iterdir()): return r
    read, changed = adapter(r, folder); rules(r, folder, changed); plan(r, folder, read); return r


if __name__ == "__main__": doc.run(check)

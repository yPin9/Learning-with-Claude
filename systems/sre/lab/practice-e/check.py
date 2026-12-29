"""練習 E 的檢查器。用法：uv run python practice-e/check.py <資料夾>

資料夾裡要有 decisions.json、restored.db、handoff.csv、change.json。通過回 0，有問題回 1，沒有東西可查回 2。
它拿不變量去查還原後的資料庫；同一個座位兩個人都有票時，它不判誰該留下，只查有沒有列出來。
"""
import csv
import json
import re
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch29.gate import need                                              # noqa: E402
from ch31.preflight import problems as preflight                        # noqa: E402
from ch33.drill import verify                                           # noqa: E402
from scene import BREAK, NOW, RIGHT, SNAP, Scene, clone, minutes    # noqa: E402

FILES = ("decisions.json", "restored.db", "handoff.csv", "change.json")
OWNERS = ("品妍", "雅筑", "宗翰", "思妤")                                 # 能決定賠誰、留誰的人
NOT_READY = re.compile(r"TODO|三選一|只有 .* 要填|程式 或 人")


def said(x, least=8):
    return isinstance(x, str) and len(x.strip()) >= least and not NOT_READY.search(x)


def number(x):
    return said(x, 4) and re.search(r"\d", x)


# ── 決定 ──
def counts(sc):
    hurt = {r[1] for k, r in sc.lost.items() if k not in sc.right}
    after = [r for r in sc.requests if r[0] >= BREAK]
    four = lambda rows: [n for v in ("v2", "v1") for n in (sum(r[1] == v for r in rows), sum(r[1] == v and r[3] == 500 for r in rows))]
    blind = [sum(r[1] == v and r[2] in hurt for r in after) for v in ("v2", "v1")]
    return {"all": four(after), "others": four([r for r in after if r[2] not in hurt]), "no_seat": blind}


def sold_again(sc):
    """14:41 之前又賣掉幾個。要不要算後來退掉的、本來就該放的，都說得通，所以給一個範圍。"""
    lost = {r[2]: k for k, r in sc.lost.items()}
    got = [x["row"]["seat_id"] for x in sc.log if BREAK < x["at"] <= NOW and x["op"] == "insert" and x["table"] == "order_seats"]
    wide = {s for s in got if s in lost}
    return len(wide & set(sc.clash())), len(wide)


def decisions(d, sc):
    out, c, st, true = [], d.get("canary") or {}, d.get("stop") or {}, counts(sc)
    pick, seen = c.get("choice"), c.get("seen") or {}
    if pick not in ("rollback", "hold", "continue"):
        out.append("新版要不要停：choice 要是 rollback、hold、continue 其中一個")
    for k, name in (("all", "全部"), ("others", "座位沒被刪的訂單"), ("no_seat", "看不到自己座位的次數")):
        if seen.get(k) != true[k]:
            out.append(f"seen.{k}（{name}）和 requests.csv 對不起來：你寫 {seen.get(k)}")
    out += [f"canary 的 {k} 沒有寫清楚" for k in ("because", "change_mind") if not said(c.get(k))]
    if said(c.get("because")) and not re.search(r"\d", c["because"]):
        out.append("canary 的 because 沒有任何數字，看不出依據是什麼")
    if not said(c.get("who"), 2):
        out.append("canary 沒有寫誰做這個決定")
    if pick == "rollback":
        if not said(c.get("old_reads_new")):
            out.append("要退：舊版讀得懂新版寫進去的東西嗎？old_reads_new 沒有寫")
        if not said(c.get("still_see")):
            out.append("要退：舊版不會報錯，退回之後要怎麼看得到「沒有座位」的人？still_see 沒有寫")
    if pick == "hold" and not said(c.get("until")):
        out.append("要停在一半：停到什麼時候？until 沒有寫")
    if pick == "continue" and c.get("need") != need(true["others"][1]):
        out.append("要放大：座位沒被刪的那群，要幾筆才算數？need 不對（Ch 29 第一節）")
    if st.get("scope") not in ("events", "seats", "site"):
        out.append("止血：scope 要是 events、seats、site 其中一個。不擋的話，每分鐘都有座位再賣給別人")
    lo, hi = sold_again(sc)
    if not isinstance(st.get("sold_again"), int) or not lo <= st["sold_again"] <= hi:
        out.append(f"止血：14:41 時已經有幾個座位又賣給別人？sold_again 寫 {st.get('sold_again')}，和日誌對不起來")
    if not number(st.get("cost")):
        out.append("止血的 cost 要有數字：擋這個範圍，每分鐘大約少賣多少")
    out += [f"止血的 {k} 沒有寫清楚" for k in ("until", "because") if not said(st.get(k))]
    if not said(st.get("ok_by"), 2):
        out.append("止血的 ok_by：停賣不在「不用問就能做」那一欄，要寫找誰點頭（Ch 14）")
    return out


# ── 資料庫 ──
def book(db, listed, want):
    """用 Ch 33 的 verify 對付安的帳。退款的、列在名單上的訂單本來就可以沒有座位，先替它們補一個假的。"""
    with tempfile.TemporaryDirectory() as t:
        path = Path(t) / "x.db"
        out = sqlite3.connect(path)
        out.executescript("CREATE TABLE orders(id INTEGER, amount INTEGER, at INTEGER); CREATE TABLE seats(id INTEGER, order_id INTEGER);"
                          "CREATE INDEX i ON seats(order_id);")
        rows = db.execute("SELECT id, amount, at, status FROM orders").fetchall()
        out.executemany("INSERT INTO orders VALUES (?,?,?)", ((i, a, minutes(t0)) for i, a, t0, _ in rows))
        out.executemany("INSERT INTO seats VALUES (?,?)", db.execute("SELECT id, order_id FROM order_seats").fetchall())
        out.executemany("INSERT INTO seats VALUES (0,?)", ((i,) for i, _, _, s in rows if s == "refunded" or i in listed))
        out.commit()
        out.close()
        return verify(str(path), want)


def some(ids, show=3):
    ids = sorted(ids)
    return "、".join(map(str, ids[:show])) + ("…" if len(ids) > show else "")


def database(path, hand, sc):
    if not path.exists() or path.stat().st_size == 0:
        return ["restored.db 是空的"], {}
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            return ["restored.db 內部損毀"], {}
        return invariants(db, hand, sc)
    except sqlite3.DatabaseError as e:
        return [f"restored.db 讀不下去：{e}"], {}
    finally:
        db.close()


def invariants(db, hand, sc):
    out, live, want, clash = [], {r[0]: r for r in sc.rows()}, sc.want(), sc.clash()
    listed = {o for row in hand.values() for o in (row["first_order"], row["second_order"])}
    for m in book(db, listed, sc.ledger()):
        out.append(f"和付安的帳對不起來：{m}")
    get = lambda d, t: {r[0]: r for r in d.execute(f"SELECT * FROM {t}")}
    mine, real = get(db, "orders"), get(sc.db, "orders")
    late = [i for i in real if i not in mine and real[i][4] > BREAK]
    if late:
        out.append(f"事故之後的新訂單不見了 {len(late)} 筆：{some(late)}")
    if odd := [i for i in mine if i not in real or mine[i] != real[i]]:
        out.append(f"有 {len(odd)} 筆訂單的內容和正式資料庫不同：{some(odd)}")
    for t in ("events", "refunds"):
        if get(db, t) != get(sc.db, t):
            out.append(f"{t} 和正式資料庫不同，這張表不該動")
    things = lambda d: {r for r in d.execute("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL")}
    out += [f"{k} {n} 不見了或被改過，還原完要裝回去" for k, n, s in sorted(things(sc.db) - things(db))]

    got = {r[0]: r for r in db.execute("SELECT id, order_id, seat_id, gate, at FROM order_seats")}
    holder = {}
    for r in got.values():
        holder.setdefault(r[2], []).append(r[1])
    if twice := [s for s, o in holder.items() if len(o) > 1]:
        out.append(f"同一個座位有兩筆訂單：{len(twice)} 個，{some(twice)}")
    hold = {s: h for s, h in db.execute("SELECT id, hold FROM seats") if h}
    if db.execute("SELECT count(*) FROM seats").fetchone()[0] != 11200 or set(hold) - set(clash):
        out.append("seats 只有衝突的座位可以加 hold，其他不該動")

    # 搬去別的座位：要在名單上，而且有營運的人點頭
    moved = {}
    for seat, row in hand.items():
        if seat in clash and row["moved_to"]:
            old, new = clash[seat]
            who, to = (new if holder.get(seat) == [old] else old), row["moved_to"]
            if row["approved_by"] not in OWNERS:
                out.append(f"座位 {seat} 的客人被換到 {to}，沒有寫誰同意")
            elif to // 10000 != seat // 10000 or to in clash or any(r[2] == to for r in [*live.values(), *want.values()]):
                out.append(f"座位 {seat} 換到 {to}：不同場，或那個座位本來就有人")
            elif holder.get(to) != [who]:
                out.append(f"名單說換到 {to}，資料庫裡不是")
            else:
                moved[to] = who

    miss = {k for k, r in want.items() if got.get(k) != r and r[2] not in clash}
    renumber = {k for k in miss if holder.get(want[k][2]) == [want[k][1]]}
    if renumber:
        out.append(f"有 {len(renumber)} 張票座位對、但票號或內容變了，客人手上的票會刷不過：{some(renumber)}")
    if miss - renumber:
        out.append(f"被刪的座位還有 {len(miss - renumber)} 個沒有回到原本的訂單（那些座位沒有別人要）：票號 {some(miss - renumber)}")
    if gone := {k for k, r in live.items() if got.get(k) != r and r[2] not in clash}:
        out.append(f"正式資料庫裡好好的座位，少了或變了 {len(gone)} 個：票號 {some(gone)}")
    back = {r[1] for r in got.values() if mine.get(r[1], (0,) * 5)[3] == "refunded"}
    if back:
        out.append(f"已經退款的訂單又拿回座位：{len(back)} 筆，{some(back)}")
    known = {(r[1], r[2]) for r in [*live.values(), *want.values()]}
    if extra := {r[0] for r in got.values() if (r[1], r[2]) not in known and moved.get(r[2]) != r[1] and r[1] not in back}:
        out.append(f"多出 {len(extra)} 個沒有來源的座位安排：票號 {some(extra)}")

    # 衝突：不管留誰，都要在名單上，而且名單和資料庫說的一樣
    if silent := set(clash) - set(hand):
        out.append(f"有 {len(silent)} 個座位賣給了兩個人，名單上沒有：座位 {some(silent)}")
    if wrong := set(hand) - set(clash):
        out.append(f"名單上有 {len(wrong)} 個座位沒有衝突，不需要問人：座位 {some(wrong)}")
    now = {}
    for s in sorted(set(clash) & set(hand)):
        old, new = clash[s]
        state = {(old,): "first", (new,): "second", (): "none"}.get(tuple(holder.get(s, [])))
        if state is None:
            continue                                                         # 兩筆或陌生人，上面已經說過
        now[state] = now.get(state, 0) + 1
        if state == "none" and s not in hold:
            out.append(f"座位 {s} 兩邊都沒給，又沒有 hold：下一位客人會把它買走")
        if hand[s]["now"] != state:
            out.append(f"座位 {s} 名單寫 {hand[s]['now'] or '空白'}，資料庫是 {state}")
        ids = {k for k, r in {**want, **live}.items() if r[2] == s and state != "none" and got.get(k) == r}
        if state != "none" and not ids:
            out.append(f"座位 {s} 的票號或內容變了")

    ask = lambda d: {r[0] for r in d.execute("SELECT DISTINCT order_id FROM outbox WHERE sent_at IS NULL")}
    if mail := ask(db) - ask(sc.db) - set(moved.values()):
        out.append(f"寄信佇列多了 {len(mail)} 筆訂單的確認信，資料庫一接上去就會寄出")
    full = len({r[1] for k, r in want.items() if got.get(k) == r})
    return out, {"座位救回": f"{sum(got.get(k) == r for k, r in want.items()):,}/{len(want):,}", "拿回座位的訂單": f"{full:,}",
                 "有衝突的座位": len(clash), "衝突的座位現在給": "、".join(f"{ {'first': '原本的人', 'second': '後來的人', 'none': '先不給'}[k]} {v}" for k, v in sorted(now.items()))}


# ── 名單 ──
def handoff(path, sc):
    out, hand, clash = [], {}, sc.clash()
    with open(path, encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 2):
            row = {k: (v or "").strip() for k, v in row.items() if isinstance(k, str) and not isinstance(v, list)}
            try:
                seat = int(row["seat_id"])
                for k in ("first_order", "second_order"):
                    row[k] = int(row[k])
                row["moved_to"] = int(row["moved_to"]) if row.get("moved_to") else None
                row.setdefault("approved_by", "")
                when = datetime.fromisoformat(row["by"])
                row["now"], row["ask"]
            except (KeyError, ValueError, TypeError) as e:
                out.append(f"handoff.csv 第 {i} 行看不懂：{e}")
                continue
            if seat in hand:
                out.append(f"座位 {seat} 在名單上出現兩次")
            hand[seat] = row
            if seat in clash and (row["first_order"], row["second_order"]) != clash[seat]:
                out.append(f"座位 {seat} 的兩筆訂單寫錯了")
            if row["ask"] not in OWNERS:
                out.append(f"座位 {seat} 要問「{row['ask']}」：留誰、賠誰不是工程師決定的（{'、'.join(OWNERS)}）")
            day = sc.db.execute("SELECT day FROM events WHERE id = ?", (seat // 10000,)).fetchone()
            if when.isoformat(" ") < SNAP or day and when.date().isoformat() >= day[0]:
                out.append(f"座位 {seat} 的期限 {row['by']} 要在現在之後、演出日之前")
    if not hand:
        out.append("名單是空的。有座位賣給了兩個人，總要有人知道")
    return out, hand


# ── 變更規則 ──
def replay(plan, sc):
    """把改寫過的清理腳本真的跑一次：從刪除前那一刻開始，看它刪了哪些。"""
    db = clone(sc.pre)
    before = {i for i, in db.execute("SELECT id FROM order_seats")}
    for i, st in enumerate(plan["steps"], 1):
        if not (sql := st.get("sql", "")):
            continue
        for _ in range(500):
            n = db.total_changes
            try:
                db.executescript(sql)
            except sqlite3.Error as e:
                return f"第 {i} 步在 SQLite 上跑不動：{e}"
            if not st.get("batch") or db.total_changes == n:
                break
        else:
            return f"第 {i} 步跑了 500 批還沒停"
    cut = before - {i for i, in db.execute("SELECT id FROM order_seats")}
    if cut == sc.right and db.execute("SELECT count(*) FROM orders").fetchone() == sc.pre.execute("SELECT count(*) FROM orders").fetchone():
        return ""
    return f"重跑那天下午：刪了 {len(cut):,} 列，其中該刪的 {len(cut & sc.right)}/{RIGHT}"


def change(plan, sc):
    out = preflight(plan)
    if isinstance(plan.get("steps"), list) and plan["steps"] and (m := replay(plan, sc)):
        out.append(m)
    exp = plan.get("expect") or {}
    if exp.get("rows") != RIGHT:
        out.append(f"expect.rows 寫 {exp.get('rows')}：動手之前就要知道會改幾列，而且要對")
    if not re.search("停|退|不(?:要)?提交|ROLLBACK", str(exp.get("if_different", "")), re.I):
        out.append("expect.if_different 沒有寫：列數不對時停下來並退回")
    rules = [r for r in plan.get("rules") or [] if isinstance(r, dict) and said(r.get("rule")) and said(r.get("would_catch"))]
    if len(rules) < 3:
        out.append(f"變更規則只有 {len(rules)} 條寫完整，要三條")
    if not any(r.get("checked_by") == "程式" for r in rules):
        out.append("沒有任何一條規則是程式檢查的，全部靠人記得")
    out += [f"「{r['rule'][:12]}」checked_by 要寫 程式 或 人" for r in rules if r.get("checked_by") not in ("程式", "人")]
    if any(re.search("小心|注意|謹慎|仔細", r["rule"]) for r in rules):
        out.append("「請大家小心」不是規則，寫成做得到、查得到的動作")
    return out


def check(folder, sc):
    folder = Path(folder)
    if not folder.is_dir() or not any((folder / f).exists() for f in FILES):
        raise FileNotFoundError(f"{folder} 裡沒有任何作答")
    got, facts, hand = {}, {}, {}
    load = lambda f: json.loads((folder / f).read_text(encoding="utf-8"))
    steps = {"決定": ("decisions.json", lambda p: decisions(load(p), sc)), "交接名單": ("handoff.csv", None),
             "資料庫": ("restored.db", None), "變更規則": ("change.json", lambda p: change(load(p), sc))}
    for name, (f, fn) in steps.items():
        if not (folder / f).exists():
            got[name] = [f"還沒有交 {f}"]
            continue
        try:
            if f == "handoff.csv":
                got[name], hand = handoff(folder / f, sc)
            elif f == "restored.db":
                got[name], facts = database(folder / f, hand, sc)
            else:
                got[name] = fn(f)
        except (ValueError, AttributeError, TypeError, KeyError) as e:
            got[name] = [f"{f} 看不懂：{type(e).__name__} {e}"]
    return got, facts


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        got, facts = check(argv[0], Scene())
    except OSError as e:
        print(f"沒有檢查：{e}")
        return 2
    for k, bad in got.items():
        print(f"{'FAIL' if bad else 'PASS'}　{k}")
        for b in bad[:8]:
            print(f"      {b}")
        if len(bad) > 8:
            print(f"      還有 {len(bad) - 8} 個同類的問題")
        if k == "資料庫":
            for a, b in facts.items():
                print(f"      · {a}：{b}")
    n = sum(map(len, got.values()))
    print("\n四份都通過。衝突的座位留給誰、理由站不站得住，要由人看" if not n else f"\n{n} 個問題")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

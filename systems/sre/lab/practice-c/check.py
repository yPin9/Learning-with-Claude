"""練習 C 的檢查器。用法：uv run python practice-c/check.py <資料夾>

資料夾裡要有 decisions.csv（play.py 產生）、record.md、updates.md、postmortem.md。
通過回 0，有問題回 1，讀不到或看不懂回 2。它不評你的決定好不好，只查紀錄、更新、檢討有沒有照實寫。
"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from play import DO, load, mins, play                                 # noqa: E402

NAMES = "冠宇|詠晴|立安|佩珊|品妍|雅筑|宗翰|思妤"
CLOCK = r"([01]\d|2[0-3]):([0-5]\d)"
NIGHT, LATEST = date(2027, 12, 31), date(2028, 6, 30)
IN_TASKS = {"加機器": "機器", "重啟": "重啟", "關開關": "開關", "北離線": "北門.*離線", "南離線": "南門.*離線", "南熱點": "熱點|更新名單",
            "南人工": "人工|紙本", "分流": "分流|帶去北門|帶到北門", "問延後": "延後"}
BAN = {"內部用語": r"CPU|SEV|INC-|資料庫|開關|離線|重啟|伺服器|熱點",
       "猜原因": r"應該是|可能是|好像是|疑似|估計是",
       "承諾時間或結果": r"分鐘(?:內|後|就)?(?:會|可以|能)?(?:恢復|修好|好|進場)|馬上|很快就|保證|不會再發生|一定(?:會|能)"}
FAULT = "沒有注意|沒注意|不小心|疏忽|粗心|忘記|忘了|經驗不足|判斷錯誤|誤判|不夠仔細|大意"
IF_ONLY = "應該要|應該早|早知道|如果當時|要是當時|未能及時|沒有及時"
CARE = r"(?:以後|今後|下次|更|多)(?:要|再)?(?:更|多)?(?:注意|小心|留意)"
NEED = ("影響", "時間軸", "當時看到什麼", "促成因素", "運氣", "還不知道", "行動項")


def sections(text):
    return {m[1].strip(): m[2] for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S)}


def bullets(body):
    return [b.strip() for b in re.findall(r"^- *(.*)$", body or "", re.M) if b.strip() and "TODO" not in b]


def at(line):
    m = re.match(CLOCK, line)
    return int(m[1]) * 60 + int(m[2]) if m else None


def record(text, rows, post):
    out, sec = [], sections(text)
    head = dict(re.findall(r"^(嚴重度|影響|宣告|結束)：[ \t]*(.*)$", text, re.M))
    for k in ("嚴重度", "影響", "宣告", "結束"):
        if not head.get(k) or "TODO" in head[k]:
            out.append(f"{k}沒有填")
    said = next((t for t, (_, do, _) in rows.items() if "宣告" in do), None)
    if said is None:
        return out + ["整場沒有宣告事故。另外複製一份 blank 再演一次，第一次的留著對照"]
    start, end = at(head.get("宣告", "")), at(head.get("結束", ""))
    if start is None or end is None:
        return out + ["宣告與結束要寫成 HH:MM"]
    if start != mins(said):
        out.append(f"宣告寫 {head['宣告'][:5]}，演練時是 {said}")
    if end < mins("19:30"):
        out.append("還沒開演就結束事故")
    if start > mins("18:42") and "宣告" not in post:
        out.append("18:37 就有兩邊反映同一個問題，宣告比 18:42 晚，檢討要寫到這件事")
    who = {}
    for r in bullets(sec.get("角色")):
        if m := re.match(CLOCK + r" (指揮|操作|溝通|記錄)：([^（\s]+)", r):
            who.setdefault(m[3], (int(m[1]) * 60 + int(m[2]), m[4]))
    out += [f"沒有人負責{r}" for r in ("指揮", "操作", "溝通") if r not in who]
    if "指揮" in who and who["指揮"][0] > start:
        out.append("宣告之後有一段時間沒有指揮")
    if "指揮" in who and "操作" in who and who["指揮"][1] == who["操作"][1]:
        out.append("指揮和操作是同一個人")
    tasks = bullets(sec.get("任務"))
    for x in tasks:
        f = [c.strip() for c in x.split("｜")]
        if len(f) != 4 or not re.match(CLOCK + r" \S+", f[0]) or not re.match(CLOCK + " 前", f[2]):
            out.append(f"任務要寫「HH:MM 名字｜做什麼｜HH:MM 前回報｜結果：」：{x[:22]}")
        elif not f[3].removeprefix("結果：").strip():
            out.append(f"任務沒有結果：{x[:22]}")
    for t, (_, do, _) in rows.items():
        out += [f"{t} 決定了「{DO[d]}」，任務裡找不到" for d in do if d in IN_TASKS and not any(
            re.search(IN_TASKS[d], x) and at(x) is not None and abs(at(x) - mins(t)) <= 5 for x in tasks)]
    if (road := play(rows)[0].road) and not re.search("馬路|動線|保全|封路", text):
        out.append(f"{road[0]} 場館說南門快排到馬路，紀錄裡沒有人處理")
    marks = [start, *sorted(u for x in bullets(sec.get("更新")) if (u := at(x)) is not None and start <= u <= end), end]
    for a, b in zip(marks, marks[1:]):
        if b - a > 15 and "內部沒有更新" not in post:
            out.append(f"{a // 60}:{a % 60:02}～{b // 60}:{b % 60:02} 沒有更新（{b - a} 分鐘）。真的漏了，就在檢討裡寫明哪一段「內部沒有更新」")
    return out


def updates(text, rows, rec):
    night, res = play(rows)
    names = "|".join([NAMES, *{re.escape(n) for n in re.findall(r"(?:指揮|操作|溝通|記錄)：([^（\s]+)", rec)}])
    said = next((mins(t) for t, (_, do, _) in rows.items() if "宣告" in do), None)
    got, out = [], []
    for x in bullets(text):
        m = re.match(CLOCK + r" ([^｜]+)｜(.+)$", x)
        if not m:
            out.append(f"更新要寫「HH:MM 給誰｜內容」：{x[:20]}")
            continue
        got.append((int(m[1]) * 60 + int(m[2]), m[3], m[4]))
    if len(got) < 3:
        out.append(f"對外更新只有 {len(got)} 則，要三則")
    if got != sorted(got):
        out.append("對外更新沒有照時間排")
    if got and said is not None and got[0][0] > said + 10:
        out.append("第一則對外更新比宣告晚超過 10 分鐘")
    for who in ("觀眾", "主辦"):
        if not any(who in g[1] for g in got):
            out.append(f"沒有一則是給{who}的")
    for i, (t, _, s) in enumerate(got):
        name = f"{t // 60}:{t % 60:02} 那則"
        if not (re.search("入場|驗票|進場|門", s) and re.search("變慢|很慢|等|排隊|擋|無法|不能|恢復|正常", s)):
            out.append(name + "沒有說什麼事受影響")
        if not re.search("請|可以先|不用(?!等|排)|不需要|不必", s):
            out.append(name + "沒有說對方現在該怎麼做")
        last = "最後一次更新" in s
        if last and i < len(got) - 1:
            out.append(name + "說是最後一次，後面卻還有")
        if not last and not re.search(CLOCK + r"[^。]{0,20}更新", s):
            out.append(name + "沒有說下次幾點更新")
        out += [f"{name}有{k}：「{h.group()}」" for k, r in {**BAN, "個人的名字": names}.items() if (h := re.search(r, s))]
        out_now = night.history.get(f"{t // 60:02}:{t % 60:02}", 0)
        if re.search(r"(?:已經?|全部|完全)恢復|恢復正常|不用排隊", s) and out_now > 300:
            out.append(f"{name}說恢復了，門外還有 {out_now:,} 人")
        if (h := re.search("部分|少數|輕微|零星", s)) and out_now > 300:
            out.append(f"{name}說「{h.group()}」，門外有 {out_now:,} 人")
    if got and "最後一次更新" not in got[-1][2]:
        out.append("最後一則要說這是最後一次更新")
    if res["有票卻被擋下"] and not any(re.search("擋|刷不過|無法入場|不能入場|顯示無效", g[2]) and re.search("請|到.{0,6}服務台", g[2]) for g in got if "觀眾" in g[1]):
        out.append(f"有 {res['有票卻被擋下']} 位有票的人被擋下，沒有任何一則告訴他們怎麼辦")
    return out


def postmortem(text, rows):
    sec, out = sections(text), []
    get = lambda k: next((b for t, b in sec.items() if k in t), "")
    out += [f"檢討缺「{k}」" for k in NEED if not bullets(get(k))]
    impact = get("影響").replace(",", "")
    for k, v in play(rows)[1].items():
        ok = re.search(rf"(?<!\d){re.escape(str(v))}(?!\d)", impact) if v != 0 else re.search(rf"(?<!\d)0(?!\d)|沒有人|沒有.{{0,6}}擋", impact)
        if not ok:
            out.append(f"影響沒有寫「{k}」：演練結果是 {v}")
    if len({x[:5] for x in bullets(get("時間軸")) if at(x) is not None}) < 5:
        out.append("時間軸不到五個時刻")
    if len(bullets(get("促成因素"))) < 3:
        out.append("促成因素不到三項")
    for s in re.split(r"[。；？\n]", text):
        if (m := re.search(FAULT, s)) and re.search(NAMES + "|人員|工程師|同仁|有人|指揮|值班", s) or (m := re.search(CARE, s)):
            out.append(f"在怪人：「{s.strip(' -')[:24]}」（{m.group()}）")
        if m := re.search(IF_ONLY, s):
            out.append(f"在寫沒有發生的事：「{s.strip(' -')[:24]}」（{m.group()}）")
    acts = [[c.strip() for c in x.split("｜")] for x in bullets(get("行動項"))]
    if not 2 <= len(acts) <= 5:
        out.append(f"行動項有 {len(acts)} 項，留 2 到 5 項")
    for f in acts:
        if len(f) != 5:
            out.append(f"行動項要有五格：種類｜做什麼｜負責人｜日期｜怎樣算做完：{f[0][:16]}")
            continue
        try:
            fine = NIGHT < date.fromisoformat(f[3]) <= LATEST
        except ValueError:
            fine = False
        out += [f"「{f[1][:14]}」{w}" for bad, w in (
            (f[0] not in ("防止", "偵測", "止血"), "種類要是防止、偵測、止血"),
            (not f[2] or re.search("全體|大家|團隊|、|TODO", f[2]), "要有唯一的負責人"),
            (not fine, "日期要在 2028 年上半年，寫 YYYY-MM-DD"),
            (len(f[4]) < 8, "看不出怎樣算做完")) if bad]
    if not any(f[0] == "防止" for f in acts):
        out.append("行動項沒有任何一項是防止")
    return out


def check(folder):
    folder = Path(folder)
    rows = load(folder / "decisions.csv")
    rec, ups, post = ((folder / f).read_text(encoding="utf-8") for f in ("record.md", "updates.md", "postmortem.md"))
    return {"紀錄": record(rec, rows, post), "對外更新": updates(ups, rows, rec), "檢討": postmortem(post, rows)}


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        got = check(argv[0])
    except OSError as e:
        print(f"沒有檢查：讀不到 {e.filename}")
        return 2
    except (ValueError, KeyError, AttributeError) as e:
        print(f"沒有檢查：{e}")
        return 2
    for k, bad in got.items():
        print(f"{'PASS' if not bad else 'FAIL'}　{k}")
        for b in bad:
            print(f"      {b}")
    n = sum(map(len, got.values()))
    print(f"\n{'三份都通過。決定好不好、語氣對不對，要由人看' if not n else f'{n} 個問題'}")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

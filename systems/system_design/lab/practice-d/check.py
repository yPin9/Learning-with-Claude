"""檢查練習 D 的決定文件。用法：uv run python practice-d/check.py 檔案.md [更多檔案]
看得到：算錯的格子、漏掉的選項、沒對到條件的淘汰、不在台灣的資料、沒寫的代價、排不進去的人日、缺的條款。
看不到：假設對不對、理由好不好、條件是不是為了結論湊出來的。選哪一個都可以過。結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path[:0] = [".", "practice-d"]
import tco
from ch03 import lint_scenarios
from sdlab import costs, doc

COLS = {"建置人日": "setup_days", "固定月費": "monthly_fixed", "每千則": "ntd_per_1000", "維運人日／月": "ops_days_per_month", "離開人日": "exit_days", "剩下的客服單": "tickets_left"}
PEOPLE = "佳穎 文彬 阿倫 若薇 柏翰 思妤 沛珊 宜蓁 國棟 雅筑".split()
CLAUSES = {"存放地點": "存放", "複委託": "複委託", "刪除與返還": "刪除", "事故通知": "事故", "漲價通知": "漲價", "匯出格式": "匯出", "檔期額度": "每秒", "重送時認得同一則": "編號"}
FIELDS = ("選", "決定", "因為", "多付", "穩定度", "沒選", "還沒查證", "改口條件", "上線日", "檢查日")
SPARE, TODAY = 40, date(2027, 1, 15)                     # 4/1 前剩下的人日；兩封信都收到的那天
FREEZE = [(date(2027, 3, 25), date(2027, 4, 8), "大象切換"), (date(2027, 6, 11), date(2027, 6, 25), "六月檔期")]
REF = r"(?<![A-Za-z0-9])(?:QS\d+|INC-\d+|ADR-\d+|S\d\d-A\d+|[DEKMNW]\d+)(?!\d)"


def num(t):
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", t or ""); return float(m[0].replace(",", "")) if m else None


def day(t):
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", t or "")
    try: return date(*map(int, m.groups())) if m else None
    except ValueError: return None


def known(ks):
    ok = set(lint_scenarios.known()) | {r["id"] for r in costs.read("incidents.csv")} | {r["id"] for r in costs.read("decisions.csv")} | ks
    return ok | {"E11"} | {f"QS{i}" for i in range(1, 9)} | {f"M{i}" for i in range(1, 6)} | {"W1", "W2"} | {f"N{i}" for i in range(1, 15)} | {f"ADR-{i:04d}" for i in range(1, 19)}


def setting(text):
    """「大象=1 客服單=240」→ tco 的設定；讀不懂回 None。"""
    try: return tco.world(**{k: float(v) for k, v in (p.split("=") for p in text.replace("`", "").split())}) if text.strip() else None
    except (ValueError, KeyError): return None


def options(rows, need):
    official = {o["short"]: o for o in tco.load()}; out = []
    for r in rows:
        n = r["選項"]; v = {k: num(r.get(c)) for c, k in COLS.items()}
        if not need(None not in v.values() and r.get("送什麼") in tco.SENDS and r.get("資料在哪裡"), f"選項「{n}」的輸入沒填完，或「送什麼」不是{'、'.join(tco.SENDS)}"): continue
        o = {"short": n, "option": n, "sends": r["送什麼"], "data_region": r["資料在哪裡"], **v}; out.append(o)
        if n in official: need(all(abs(o[k] - official[n][k]) < 1e-9 for k in tco.NUM) and o["sends"] == official[n]["sends"] and o["data_region"] == official[n]["data_region"], f"「{n}」的輸入和 options.csv 不一樣；想改假設，請另開一列")
    names = [o["short"] for o in out]
    for n in official: need(n in names, f"少了選項「{n}」")
    need(len(set(names) - set(official)) >= 1, "沒有你自己的混搭選項"); need(len(set(names)) == len(names), "選項名稱重複")
    return out


def check(path):
    path = Path(path); r = doc.Report(path.name); need = r.need
    if not path.exists(): return r
    text = path.read_text(encoding="utf-8"); T = doc.tables(text)
    pick = lambda c: [x for t in T if c in t[0] for x in t]
    if not T: return r
    opts = options(pick("送什麼"), need); by = {o["short"]: o for o in opts}
    if len(opts) < 2: need(False, "選項不足，後面沒辦法算"); return r
    # 二、三：先淘汰
    K = {k["編號"]: k for k in pick("怎麼查證")}; out = {x["選項"]: x for x in pick("結果")}
    need(len(K) >= 4, f"淘汰條件只有 {len(K)} 條，至少 4 條")
    for k, x in K.items(): need(all(x.get(c) for c in ("條件", "依據", "怎麼查證")), f"{k} 沒填完")
    for n in by:
        x = out.get(n, {}); hit = [k for k in re.findall(r"K\d+", x.get("對到", "")) if k in K]
        need(x.get("結果") in ("留下", "待查", "出局"), f"「{n}」沒有淘汰結果"); need(x.get("說明"), f"「{n}」的淘汰結果沒有說明")
        if x.get("結果") in ("出局", "待查"): need(hit, f"「{n}」{x['結果']}，卻沒有對到任何一條條件")
        if by[n]["data_region"] != "台灣": need(x.get("結果") == "出局" and any("台灣" in K[k]["條件"] for k in hit), f"「{n}」把資料放在{by[n]['data_region']}，信件二之後應該出局，並對到那一條")
    need(any(x.get("結果") != "出局" for x in out.values()), "全部出局，等於沒有決定")
    # 四：重算
    money = {x["選項"]: x for x in pick("建置")}
    for n, o in by.items():
        x = money.get(n)
        if not need(x, f"成本表少了「{n}」"): continue
        for c, v in [*tco.parts(o).items(), ("合計", tco.total(o) * 1e4)]:
            got = num(x.get(c)); need(got is not None and abs(got - v / 1e4) <= 1.5, f"「{n}」的{c}應該是 {v / 1e4:.0f} 萬，表上寫 {x.get(c) or '空白'}")
    # 五：敏感度
    base = tco.ranking(opts)[0][1]; seen, turned = set(), False
    for x in pick("設定"):
        w = setting(x["設定"])
        if not need(w and w != tco.BASE, f"敏感度「{x.get('改了什麼')}」的設定讀不懂或沒有改任何東西：{x['設定'] or '空白'}"): continue
        a, b = tco.ranking(opts, w)[:2]; seen |= {k for k in w if w[k] != tco.BASE[k]}; turned |= a[1] != base
        need(x.get("最便宜") == a[1], f"「{x['設定']}」時最便宜的是{a[1]}，表上寫 {x.get('最便宜') or '空白'}")
        got = num(x.get("贏第二名多少 萬")); need(got is not None and abs(got - (b[0] - a[0])) <= 1.5, f"「{x['設定']}」時贏 {b[0] - a[0]:.0f} 萬")
    for k in ("客服單", "大象", "甲價"): need(k in seen, f"敏感度沒有動過「{k}」")
    need(turned, "沒有任何一列讓最便宜的換人；繼續推，直到找到翻盤的地方")
    # 六：每個選項的條件
    why = {x["選項"]: x["什麼條件下選它"] for x in pick("什麼條件下選它")}
    for n in by: need(re.search(r"\d", why.get(n, "")), f"「{n}」沒寫什麼條件下選它，或條件裡沒有數字")
    need(len(set(why.values())) == len(why), "有兩個選項的條件一模一樣")
    # 十：建議
    F = {k: v.strip() for k, v in re.findall(r"^- (\S+?)：(.*)$", doc.sections(text).get("十、一頁建議", ""), re.M)}
    for k in FIELDS: need(F.get(k), f"建議少了「{k}」")
    need(sum(map(len, F.values())) <= 700, "建議超過 700 字，不是一頁"); me = F.get("選", "")
    if need(me in by, f"「選」要剛好是一個選項的名稱，現在是「{me}」"):
        need(out.get(me, {}).get("結果") != "出局", f"選了已經出局的「{me}」")
        extra = tco.total(by[me]) - tco.ranking(opts)[0][0]; got = num(F.get("多付"))
        need(got is not None and abs(got - extra) <= 1.5, f"「{me}」比最便宜的多付 {extra:.0f} 萬，要寫出來")
        if extra > 1.5: need(len(F.get("多付", "")) >= 15, "多付了錢，要寫換到什麼")
        s = tco.shake(opts)[me][0] * 100; got = num(F.get("穩定度")); need(got is not None and abs(got - s) <= 5, f"「{me}」在晃動 4,000 次裡最便宜的比例是 {s:.0f}%")
        need(sum(n in F.get("沒選", "") for n in by if n != me) >= 2, "「沒選」至少說明兩個別的選項")
        go = day(F.get("上線日"))
        if by[me]["setup_days"]:
            if need(go, "要動工的選項要有上線日"):
                need(by[me]["setup_days"] <= SPARE or go >= date(2027, 4, 1), f"4/1 前只剩約 {SPARE} 人日，放不下 {by[me]['setup_days']:.0f} 人日")
                for a, b, n in FREEZE: need(not a <= go <= b, f"上線日 {go} 落在{n}前後一週")
        need(re.search(r"\d", F.get("改口條件", "")), "改口條件沒有數字")
        due = day(F.get("檢查日")); need(due and TODAY < due <= date(2028, 1, 15), "檢查日要是一年內的日期")
    # 七：風險登記
    risks = pick("早期訊號"); need(len(risks) >= 5, f"風險只有 {len(risks)} 條，至少 5 條"); need(sum(x.get("跟著哪個選項") == me for x in risks) >= 3, "你選的那一個，風險至少要寫 3 條")
    for x in risks:
        n = x.get("編號", ""); need(all(x.get(c) for c in ("風險", "可能性", "影響", "處置")), f"{n} 沒填完"); need(re.search(r"\d", x["早期訊號"]), f"{n} 的早期訊號沒有數字，沒有人知道什麼時候算發生")
        need(any(p in x.get("負責", "") for p in PEOPLE), f"{n} 沒有負責的人"); need(re.search(r"\d+/\d+", x.get("期限", "")), f"{n} 沒有期限")
    # 八：合約附件
    cl = pick("對方做不到的話")
    for name, word in CLAUSES.items(): need(any(word in x.get("要求", "") for x in cl), f"合約附件少了「{name}」")
    for x in cl:
        need(x.get("依據") and x.get("對方做不到的話"), f"條款「{x.get('條款')}」沒填完")
        if x.get("條款") == "刪除與返還": need((num(re.search(r"\d+ ?(?:天|日)", x["要求"])[0]) if re.search(r"\d+ ?(?:天|日)", x["要求"]) else 999) <= 30, "供應商刪除的期限要在 30 天以內，不然做不到 E6")
    # 九：兩封信
    ch = {x["變化"]: x for x in pick("結論變了嗎")}
    for n in ("甲漲價三成", "個資留在台灣"): need(all(ch.get(n, {}).get(c) for c in ("動到哪一格", "結論變了嗎", "為什麼")), f"沒有回答「{n}」改變了什麼")
    ok = known(set(K))
    for x in sorted(set(re.findall(REF, text)) - ok): need(False, f"引用了不存在的 {x}")
    print(f"  選了「{me}」；出局：{'、'.join(n for n, x in out.items() if x.get('結果') == '出局') or '沒有'}")
    return r


if __name__ == "__main__": doc.run(check)

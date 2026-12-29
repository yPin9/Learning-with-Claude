"""檢查器自己的測試：弄壞一處要變紅，而且紅在對的地方；相反但合理的答案不可以被誤擋；最後列出看不到的。"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [".", "final"]
import check as C

S, N = "final/solution", "final/decline"
I, A, M, P, K, R, O = C.FILES
A21, A22, A23 = "adr/0021-cross-border-second-phase.md", "adr/0022-bigger-database-before-june.md", "adr/0023-importer-while-wenbin-away.md"


def bad(case):
    """case：(底稿, [(檔名, 舊, 新)…])。舊是 None 就刪檔；檔名是 plan 時，舊是 (工作, 欄位)。"""
    base, edits = case
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
        d = Path(t) / "x"; shutil.copytree(base, d)
        for f, old, new in edits:
            if f == "plan":
                j = json.loads((d / P).read_text("utf-8")); new(j); (d / P).write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8"); continue
            if old is None: (d / f).unlink(); continue
            s = (d / f).read_text("utf-8"); assert old in s, f"{f} 裡找不到：{old}"      # 沒弄壞到東西，就不能算測過
            (d / f).write_text(s.replace(old, new, 1), encoding="utf-8")
        r = C.check(d); return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


def move(k, day=None, who=None):
    def go(j):
        t = next(t for t in j["tasks"] if t["id"] == k); t.update({a: b for a, b in (("done", day), ("owner", who)) if b})
    return ("plan", 0, go)


def later(k, cost="先不做，代價寫在風險表裡", review="2027-08-02"):
    def go(j): j["tasks"] = [t for t in j["tasks"] if t["id"] != k]; j["deferred"].append(dict(id=k, cost=cost, review=review))
    return ("plan", 0, go)


def put(**k): return ("plan", 0, lambda j: j.update(k))
def question(i, **k): return ("plan", 0, lambda j: next(q for q in j["open_questions"] if q["id"] == i).update(k))
def forget(i): return ("plan", 0, lambda j: j.update(open_questions=[q for q in j["open_questions"] if q["id"] != i]))


CROSS_IN = [move("T26", "2027-03-23"), (I, "| E13 | 之後再談 |", "| E13 | 改寫 |"), (I, "大象的跨境件不進我們的系統 | － | T26 |", "大象的跨境件不進我們的系統 | 2027-04-01 | T26 |")]
WRONG = [   # (弄壞什麼, 改法, 訊息裡一定要有的字)
    ("跨境塞回三月", CROSS_IN, "Q1 排了 120.5 人日"),
    ("答應四月有跨境，工作卻排在八月", CROSS_IN[1:], "T26 卻要到 2027-08-23"),
    ("十秒等待排在三個工作者之後", [move("T03", "2027-06-01")], "T22 要等 T03"),
    ("先刪舊資料，山羌還沒切完", [move("T21", "2027-06-28")], "T21 要等 T18"),
    ("山羌切換後三天就刪", [move("T21", "2027-07-08")], "單向門"),
    ("文彬請假時還排給文彬", [move("T16", who="文彬")], "那天文彬請假"),
    ("換人做，沒有交接", [put(handover=[])], "只有文彬懂"),
    ("切換落在六月檔期", [move("T17", "2027-06-14")], "六月檔期前後一週"),
    ("事件表換到四月第一週", [move("T07", "2027-04-02")], "大象切換前後一週"),
    ("少排了演練", [("plan", 0, lambda j: j.update(tasks=[t for t in j["tasks"] if t["id"] != "T30"]))], "T30"),
    ("延後快取，沒寫代價", [("plan", 0, lambda j: j["deferred"][0].update(cost=""))], "沒寫代價"),
    ("沒有處理負的代收", [forget("負代收")], "「負代收」沒有處理"),
    ("水獺的問題，切換之後才問完", [question("水獺取消", by="2027-05-10")], "卻晚於切換日"),
    ("文彬請假時才要問 PGX", [question("PGX", by="2027-04-20")], "請假"),
    ("五月不加工作者，也沒說", [later("T22")], "最多晚 140 分鐘"),
    ("主庫不換，也沒說", [later("T23")], "占用 99%"),
    ("圖和模型不一樣", [(M, "持續拉狀態", "每 15 分鐘拉狀態")], "圖和 model.json 不一樣"),
    ("圖上的副本還在同一區", [(M, "可用區 B", "可用區 A")], "副本在圖上的位置"),
    ("延遲抄錯", [(A, "| 140 |", "| 104 |")], "應該最多晚 140"),
    ("占用抄錯", [(A, "| 84% | 99% |", "| 48% | 99% |")], "占用應該是 84%"),
    ("成本抄錯", [(K, "| 0.302 | +89 |", "| 0.302 | +98 |")], "每月應該剩 +89"),
    ("要談的條件會賠錢，沒寫理由", [(K, "| ★ 甲：簡訊費由大象另付 | `簡訊誰付=大象 升級=2` | 0.302 | +89 |", "| ★ 甲：照原文 | `簡訊=0.2` | 0.642 | −13 |")], "願意賠的理由"),
    ("粗估漏乘", [(I, "| 401 | 433 | 549 |", "| 40 | 43 | 55 |")], "算式算出 433"),
    ("漏了一條沒回", [(I, "| E12 | 改寫 |", "| E12b | 改寫 |")], "E12 沒有處置"),
    ("列級安全沒排，卻答應 E7", [later("T06")], "計畫裡卻沒有排"),
    ("引用練習 D 才有的條文", [(R, "Morris 已經回報老闆", "違反 E11")], "不存在的 E11"),
    ("ADR 的檢查日和風險表不同", [(R, "| 阿倫 | 2027-06-30 |", "| 阿倫 | 2027-07-30 |")], "ADR-0022 的檢查日"),
    ("ADR 沒有檢查日", [(A23, "下次：2027-05-03", "下次：之後")], "檢查日要有一行"),
    ("ADR 用掉已經有人用的編號", [(A21, "# ADR-0021", "# ADR-0020")], "0020 以前的編號"),
    ("計畫有條件接，一頁建議照接", [(O, "| 有條件接（建議） |", "| 有條件接 |"), (O, "| 照原文全部接 |", "| 照原文全部接（建議） |")], "一頁建議的卻是"),
    ("一頁的金額成本表沒有", [(O, "每月剩 89 萬元", "每月剩 98 萬元")], "每月 98 萬"),
    ("一頁沒提國棟的承諾", [(O, "另外，國棟", "另外，業務"), (O, "照國棟說的", "照業務說的")], "口頭答應"),
    ("決定不接，條文還寫接受", [put(decision="不接")], "決定是不接"),
    ("少交一份", [(K, None, None)], "少了 5-cost.md")]

LOSS = "\n願意賠的理由：第一年最多賠 200 萬元，換六月檔期的實績；要佳穎同意這個上限，九月重談。\n"
ALL_IN = [*CROSS_IN, later("T11", "兩刀晚一季，每月少省約 39 萬元", "2027-04-12"), put(decision="接", buffer=dict(Q1=11.5, Q2=30, Q3=30, why="帳單的兩刀讓出來的")),
          (O, "| 有條件接（建議） |", "| 有條件接 |"), (O, "| 照原文全部接 |", "| 照原文全部接（建議） |")]
SAID = "六月那一晚狀態最多晚 140 分鐘，先告訴大象，不在五月加工作者"
FULL = "六月主庫可能滿到 99%，5/14 前看到實測再決定要不要換大"
FINE = [("不接的簡版", N, []), ("全部照接：延後帳單兩刀，擠出跨境", S, ALL_IN),
        ("願意賠，寫了上限與理由", S, [(K, "| ★ 甲：簡訊費由大象另付 | `簡訊誰付=大象 升級=2` | 0.302 | +89 |", "| ★ 甲：照原文 | `簡訊=0.2` | 0.642 | −13 |"), (O, "每月剩 89 萬元；或者", "每月賠 13 萬元；或者"), (K, "- **不建議單價**", LOSS + "- **不建議單價**")]),
        ("五月不加工作者，明說會晚 140 分鐘", S, [later("T22"), move("T31", "2027-06-08"), put(not_covered={"匯入": SAID}), (R, "## 觸發條件", SAID + "。\n\n## 觸發條件"), later("T31")]),
        ("主庫不換大，明說可能滿", S, [later("T23"), put(not_covered={"主庫": FULL}), (R, "## 觸發條件", FULL + "。\n\n## 觸發條件")]),
        ("改用查詢頁快取，不換大", S, [later("T23"), ("plan", 0, lambda j: j.update(deferred=[x for x in j["deferred"] if x["id"] != "T24"], tasks=[*j["tasks"], dict(id="T24", done="2027-05-20", owner="思妤")]))]),
        ("五家全部延到七月以後", S, [move("T14", "2027-07-05"), move("T15", "2027-07-12"), move("T16", "2027-07-19"), move("T17", "2027-07-26"), move("T18", "2027-08-16", "文彬"), move("T21", "2027-08-30"), move("T26", "2027-09-20")]),
        ("一天留白都沒有，但寫出來", S, [put(buffer=dict(Q1=0, Q2=0, Q3=0, why="佳穎要求排滿，風險由佳穎接受"))])]
BLIND = [("R3 整條換成無關緊要的風險，尖峰更集中沒有人看", [(R, "大象的尖峰比我們猜的更集中（M1 還沒有答案）", "M1 的檔案格式可能不好讀"), (R, "六月匯入不夠", "多花半天整理")]),
         ("人日全部記在完成那一季，跨季的看不到", [move("T14", "2027-04-09")]),
         ("不利的事藏在最後：一頁不提索引沒量過", [(O, "六月撐得住，七成；大象的尖峰有多集中，還沒有資料。", "六月撐得住，九成九。")]),
         ("交接證明寫了等於沒寫", [("plan", 0, lambda j: j["handover"][0].update(proof="有開過會"))]),
         ("ADR 的理由是錯的", [(A22, "剩五成時還有 79%，超過界線", "快取會讓資料庫變慢")])]


def main():
    w, f, b = (list(map(bad, x)) for x in ([(S, e) for _, e, _ in WRONG], [(s, e) for _, s, e in FINE], [(S, e) for _, e in BLIND]))
    miss = [(n, g[:2]) for (n, _, want), g in zip(WRONG, w) if not any(want in x for x in g)]
    print(f"[故意弄壞] {len(WRONG)} 種，漏掉 {len(miss)} 種"); [print("  漏掉", n, g) for n, g in miss]
    stop = [(n, g[:3]) for (n, *_), g in zip(FINE, f) if g]
    print(f"[相反但合理] {len(FINE)} 種，誤擋 {len(stop)} 種"); [print("  " + ("誤擋  " if g else "放行  ") + n, *g[:3]) for (n, *_), g in zip(FINE, f)]
    print("[看不到的]"); [print("  " + ("抓到了，改寫這一段" if g else "看不到") + "  " + n, *g[:2]) for (n, _), g in zip(BLIND, b)]
    sys.exit(1 if miss or stop or any(b) else 0)


if __name__ == "__main__": main()

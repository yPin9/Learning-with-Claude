"""檢查器自己的測試：弄壞一處要變紅，而且紅在對的地方；另一種合理的答案不可以被誤擋；最後列出看不到的。"""
import contextlib
import io
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [".", "practice-e"]
from check import HERE, TODAY, check, fit

A, B = HERE / "solution", HERE / "other"
D, R, P, M, A18, A20 = "design.md", "replies.md", "plan.json", "model.json", "adr/0018-split-notify.md", "adr/0020-notice-retry-expiry.md"


def bad(case):
    """case：(底稿, [(檔名, 舊, 新)…])。舊是 None 就刪掉整個檔。回傳訊息清單。"""
    base, edits = case
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
        d = Path(t) / "x"; shutil.copytree(base, d, ignore=shutil.ignore_patterns("__pycache__"))
        for f, old, new in edits:
            if old is None: (d / f).unlink(); continue
            text = (d / f).read_text("utf-8"); assert old in text, f"{f} 裡找不到：{old}"      # 沒弄壞到東西，就不能算測過
            (d / f).write_text(text.replace(old, new, 1), encoding="utf-8")
        r = check(d); return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


SEND2, SEND3 = '"importers": 3, "senders": 3', '"importers": 2, "senders": 2'
WRONG = [   # (弄壞什麼, 改法, 訊息裡一定要有的字)
    ("先加工作者，十秒的等待晚兩週才上線", [(P, '"live": "2027-03-16"', '"live": "2027-06-08"')], "中間會漏"),
    ("交易上限放寬到 30 秒", [(P, '"event_tx_seconds": 8', '"event_tx_seconds": 30')], "交易卻可以到 30 秒"),
    ("第二步排在六月檔期那一週", [(P, "2027-05-25", "2027-06-15")], "六月檔期前後一週"),
    ("拆開排到四月底", [(P, "2027-03-09", "2027-04-20")], "第一步要在大象切換之前"),
    ("數字表把 140 抄成 104", [(D, "| 六月加大象 | 1 | 1 | 140 | 140 |", "| 六月加大象 | 1 | 1 | 104 | 104 |")], "應該是 140"),
    ("計畫改成 2 個，數字表沒跟著改", [(P, SEND2, SEND3)], "數字表少了「INC-10」"),
    ("計畫和表都改成 2 個，沒說大象會晚 10 分鐘", [(P, SEND2, SEND3), (D, "| INC-10 | 3 | 3 |", "| INC-10 | 2 | 2 |"), (D, "| 六月自己 | 3 | 3 |", "| 六月自己 | 2 | 2 |")], "仍晚 10 分鐘"),
    ("四月還是 15 分鐘一班，沒說", [(P, '"senders": 1, "every_min": 0', '"senders": 1, "every_min": 15')], "每 15 分鐘才跑一班"),
    ("ADR 寫 9 人日，文件寫 8", [(A18, "是這個做法 8 人日的兩倍", "是這個做法 9 人日的兩倍")], "ADR-0018 寫了 9 人日"),
    ("租期比等供應商的時間短", [(P, '"lease_seconds": 60', '"lease_seconds": 20')], "要比租期短"),
    ("模型改了，圖沒有重貼", [(M, "送出並等回覆，最多 30 秒", "送出並等回覆，最多 10 秒")], "和 model.json 不一樣"),
    ("圖上匯入器還在等供應商", [(M, '{"from": "sender", "to": "channels"', '{"from": "importer", "to": "channels", "says": "急件直接送出", "how": "HTTPS", "waits": true},\n    {"from": "sender", "to": "channels"')], "匯入器還是會跟著停"),
    ("0003 沒有標成已被取代", [("adr/0003-notify-inline.md", "被取代：ADR-0018\n", "")], "沒有指回來"),
    ("順手把 0003 的背景改得難看一點", [("adr/0003-notify-inline.md", "通知是新功能", "當年沒有想清楚")], "ADR-0003 的「背景」被改了"),
    ("少了第二份 ADR", [(A20, None, None)], "少了第二份新 ADR"),
    ("選項拿掉「不做」", [(D, "| 不做 | 0 | 一天不到 5.9 萬件，而且供應商從來不慢 |\n", "")], "選項沒有「不做」"),
    ("說接受了 L07，文件裡沒有那句", [(D, "退回時不清空待送表：發送程序繼續跑到表空為止", "退回時切回舊版")], "L07 說改了 design.md"),
    ("L03 和 L05 都接受", [(R, "| L05 | 拒絕 |", "| L05 | 接受 |")], "L03 和 L05 互相矛盾"),
    ("接受 L02，把去重拿掉", [(R, "| L02 | 拒絕 |", "| L02 | 接受 |")], "不保證不重複"),
    ("接受 L06，先加發送", [(R, "| L06 | 拒絕 |", "| L06 | 接受 |")], "和發送 1 一樣"),
    ("接受 L09，「已送達」照樣重送", [(P, '1440, "if_unclear": "ask"', '1440, "if_unclear": "resend"')], "卻還是自動重送"),
    ("接受 L12，「已收件」沒有過期時間", [(R, "| L12 | 再問 |", "| L12 | 接受 |"), (P, '"expire_minutes": 30', '"expire_minutes": null')], "卻沒有過期時間"),
    ("拒絕 L11，理由是「太麻煩」", [(R, "是好功能，但和 INC-10 無關，會讓 8 人日變成另一個專案。寫進非目標，請沛珊排。", "這個功能做起來實在太麻煩了，先不要。")], "理由裡沒有數字或編號"),
    ("L04 再問，沒寫哪天", [(R, "問文彬，2027-01-25", "找時間問文彬")], "L04 要再問"),
    ("收場漏了仍然不同意的人", [(R, "| 仍然不同意的人 | 阿倫認為遲早要換代管佇列，願意先等文彬量完 |\n", "")], "仍然不同意的人"),
    ("F10 永遠說通過", [("rules.py", 'CODE = {"F10": paired', 'CODE = {"F10": lambda root: (2, [])')], "應該變紅，卻是綠的"),
    ("F11 沒看到檔案也算查過", [("rules.py", "return 0, []", "return 1, []")], "遇到空的資料夾也說通過"),
    ("F11 寫得太緊，擋掉合理的改法", [("rules.py", 'if k == "已送達" and', 'if k == "配送中" and v.get("if_unclear") == "ask" or k == "已送達" and')], "應該放行，卻變紅"),
    ("引用不存在的 INC-19", [(D, "最多晚 171 分鐘（INC-10）", "最多晚 171 分鐘（INC-19）")], "INC-19")]
TWO = [(P, SEND2, SEND3), (D, "| INC-10 | 3 | 3 |", "| INC-10 | 2 | 2 |"), (D, "| 六月自己 | 3 | 3 |", "| 六月自己 | 2 | 2 |"), (D, "- 不保證通知剛好一次。", "- 不保證通知剛好一次。\n- 六月加上大象，狀態最多仍會晚 10 分鐘，要先問 Morris 能不能接受。"),
       (P, '"not_covered": []', '"not_covered": ["六月加上大象，狀態最多仍會晚 10 分鐘"]')]
MANAGED = [(P, '"queue": "table"', '"queue": "managed"'), (R, "| L03 | 接受 | 同意，而且理由比「少一個元件」更強：待辦和事件可以寫在同一筆交易。 | design.md「選資料庫表。事件和待辦寫在同一筆交易」 | |", "| L03 | 拒絕 | 多一個元件，建置多 8 人日。假設沛珊確認下半年有第三個讀者，我認為值得。 | | 第三個讀者取消 |"),
           (R, "| L05 | 拒絕 | 早晚要換這件事，把握要超過七成才划算：先用表再換約 43 萬，一開始就選代管約 34 萬，一直用表約 16 萬。占位置的擔心是對的，但 7% 是假設，先量。 | | 文彬 2 月 26 日前量出來，佇列表讓占用超過 75%，就改用代管 |", "| L05 | 接受 | 早晚要換，而且這次的把握超過七成，一次做到位。 | design.md「選代管佇列。事件和待辦先寫在同一筆交易」 | |"),
           (D, "選資料庫表。事件和待辦寫在同一筆交易，要嘛都有，要嘛都沒有；換成外面的佇列，這個保證要另外補一層。三年約 16 萬，代管約 34 萬。", "選代管佇列。事件和待辦先寫在同一筆交易，再搬進佇列，這樣才不會漏。三年約 34 萬，比資料庫表多 18 萬。"),
           (A18, "待辦放在現有的 PostgreSQL，一張表。", "待辦先留在 PostgreSQL，再由搬運程式送進代管佇列。"),
           (A18, "沒有選代管佇列：建置 16 人日，是這個做法 8 人日的兩倍，而且與資料庫沒有共同的交易。", "沒有選只用資料庫表：建置 8 人日比 16 人日便宜，但下半年會有第三個讀者。")]
FINE = [("主案：兩步，三月與五月", A, []), ("範圍相反：只做第一步", B, []), ("第二步只加到 2 個，把 10 分鐘寫明", A, TWO), ("改選代管佇列，寫出為什麼", A, MANAGED),
        ("L12 直接接受", A, [(R, "| L12 | 再問 | 我先照 30 分鐘設計，但什麼算過時是產品的決定，不是我的。 | | 問沛珊，2027-01-27；宜蓁一起參加 |", "| L12 | 接受 | 照做，時限先訂 30 分鐘，沛珊之後可以改設定。 | design.md「超過 30 分鐘就不送」 | |")]),
        ("171 分鐘寫成 171 分", A, [(A18, "狀態最多晚 171 分鐘（INC-10）", "狀態最多晚 171 分（INC-10）")]), ("十秒的等待和加工作者同一天", A, [(P, '"live": "2027-03-16"', '"live": "2027-05-25"')])]
BLIND = [("ADR 把 8 人日寫成 55，文件別處剛好有 55", A, [(A18, "是這個做法 8 人日的兩倍", "是這個做法 55 人日的兩倍")]),
         ("計畫改成代管佇列，取捨段還寫資料庫表", A, [MANAGED[0], MANAGED[1], (R, "| L05 | 拒絕 |", "| L05 | 再問 |"), (R, "占用超過 75%，就改用代管 |", "占用超過 75%，2027-02-26 |")]),
         ("回覆 L06 的理由寫錯，但有編號", A, [(R, "一則通知比較慢沒錯，可是 8 筆事件只有 3 則通知，平均每筆 4.5 毫秒，比寫庫的 5 毫秒少。匯入 1、發送 3，INC-10 一樣晚 20 分鐘。", "這個在 INC-10 已經討論過了，照原本的做法就好，不用再提。")]),
         ("把「6 毫秒是假設」刪掉", A, [(D, "這是假設，不是量出來的。", "")]), ("水獺掛住的風險整列刪掉", A, [(D, "| 第一步只有一個匯入工作者，水獺掛住會拖慢其他五家 | 任何一家上次成功超過 15 分鐘 | 若薇 | 2027-03-09 |\n", "")])]


def main():
    old = fit.judge(TODAY, HERE / "shop", rules=[r for r in fit.read(fit.HERE / "rules.csv") if r["rule"] in ("F1", "F2", "F3", "F4")], frozen={}, exceptions=[]); assert fit.code(old) == 0, "範例程式要過得了 Ch 35 的規則"
    with ProcessPoolExecutor(3) as ex:
        w, f, b = (list(ex.map(bad, c)) for c in ([(A, e) for _, e, _ in WRONG], [(d, e) for _, d, e in FINE], [(d, e) for _, d, e in BLIND]))
    miss = 0
    for (name, _, want), got in zip(WRONG, w): hit = any(want in x for x in got); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    print(f"[故意弄壞] {len(WRONG)} 項，漏掉 {miss} 項")
    for (name, *_), got in zip(FINE, f): print(f"  {'誤擋！' + got[0] if got else '放行'}  {name}")
    print(f"[另一種合理的答案] {len(FINE)} 份，誤擋 {sum(map(bool, f))} 份")
    for (name, *_), got in zip(BLIND, b): print(f"  {'變紅' if got else '看不到'}  {name}")
    return bool(miss or any(f))


if __name__ == "__main__": sys.exit(main())

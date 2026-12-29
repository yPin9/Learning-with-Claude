"""設計文件的結構檢查：該有的段落、選項、負責人與期限在不在。看不到設計對不對。
用法：python -m ch34.doc_lint 檔案.md…　其他章重用：from ch34.doc_lint import check
結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

SECTIONS = ["背景", "目標", "非目標", "選項", "取捨", "風險", "推出與退回", "未決問題"]
DAY, MAX_CHARS = r"\d{4}-\d{2}-\d{2}", 9_000          # 約六到八頁；再長就拆，或把細節移到附錄


def check(path):
    path = Path(path); r = doc.Report(path.name); need = lambda ok, msg: r.need(bool(ok), msg)
    if not path.exists() or not (text := path.read_text(encoding="utf-8")).strip(): return r
    sec = doc.sections(text)
    if not any(s in sec for s in SECTIONS): return r                  # 整份都不是設計文件：finish() 回 2
    head = text.split("\n## ")[0]
    for k in ("作者", "決定的人", "狀態"): need(re.search(rf"{k}：\S", head), f"開頭沒有「{k}：」")
    for s in SECTIONS: need(sec.get(s), f"缺少「{s}」或是空的")
    need(re.search(r"\d", sec.get("目標", "")), "目標沒有任何數字")
    opts = [x for t in doc.tables(sec.get("選項", "")) if "選項" in t[0] for x in t]
    need(len(opts) >= 3, f"選項只有 {len(opts)} 個，至少 3 個"); need(any("不做" in x["選項"] for x in opts), "選項沒有「不做」")
    for x in opts: need(x.get("什麼條件下它是對的"), f"「{x['選項']}」沒寫什麼條件下它是對的")
    need("退回" in sec.get("推出與退回", ""), "推出與退回沒有寫怎麼退回")
    for name in ("風險", "未決問題"):
        rows = [x for t in doc.tables(sec.get(name, "")) for x in t]; need(rows, f"「{name}」要用表格，至少一列")
        for i, x in enumerate(rows, 1): need(x.get("負責人") and re.search(DAY, x.get("期限", "")), f"「{name}」第 {i} 列缺負責人或期限")
    need(len(re.sub(r"\s", "", text)) <= MAX_CHARS, f"超過 {MAX_CHARS} 字")
    return r


if __name__ == "__main__": doc.run(check)

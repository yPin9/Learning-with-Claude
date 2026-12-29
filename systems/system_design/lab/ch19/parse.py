"""店家怎麼解析「已送達」，物流商改字之後各會怎樣；以及把 v1 的文字凍住之後。寫法是作者舉的例子。"""
import sys

sys.path.insert(0, ".")
from sdlab.stats import table

PARSERS = {'== "已送達"': lambda s: s == "已送達", '開頭是 "已送達"': lambda s: s.startswith("已送達"), '含有 "送達"': lambda s: "送達" in s}
# (物流商送來的文字, 真的送達了嗎)
TEXTS = [("已送達", True), ("已送達。", True), ("已完成送達", True), ("包裹已送達", True), ("未送達，改約", False), ("已送達管理室待領", False)]
MAP = {"已送達": "delivered", "已送達。": "delivered", "已完成送達": "delivered", "包裹已送達": "delivered", "未送達，改約": "out_for_delivery", "已送達管理室待領": "at_dest_hub"}
FROZEN = {"delivered": "已送達", "out_for_delivery": "配送中", "at_dest_hub": "抵達配送站"}      # v1 從此只說這幾句


def verdict(say, truth): return "對" if say == truth else ("漏掉送達" if truth else "誤判送達")


def show(title, shown):
    print(title); table([(raw, "是" if t else "否", *(verdict(f(shown(raw)), t) for f in PARSERS.values())) for raw, t in TEXTS], ["物流商的文字", "真的送達", *PARSERS])
    print(f"  錯 {sum(f(shown(raw)) != t for raw, t in TEXTS for f in PARSERS.values())} 格，共 {len(TEXTS) * len(PARSERS)} 格")


if __name__ == "__main__":
    show("[現在：原文直接給店家]", lambda raw: raw)
    show("[凍住：先對到代碼，再翻回 v1 一直以來的那句話]", lambda raw: FROZEN[MAP[raw]])
    new = "已投遞至智能櫃"
    print(f"[對照表沒有的字] {new!r} → v2 給 {MAP.get(new, 'unknown')}；v1 先維持上一個狀態；兩邊都要通知我們補對照表")

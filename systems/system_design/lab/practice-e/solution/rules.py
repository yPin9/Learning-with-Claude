"""兩條規則。每個函式收程式資料夾，回傳 (查了幾處, [違規的名稱])。名稱不要放行號。"""
import ast
import json
import re
from pathlib import Path

from ch35.fit import WRITE_EVENTS, calls, trees


def texts(node): return [x.value for x in ast.walk(node) if isinstance(x, ast.Constant) and isinstance(x.value, str)]


def paired(root):
    """F10：每一段 with event_tx(...) 裡，寫了事件就要排待辦。沒包在 event_tx 裡的寫入也算違規。"""
    n, bad = 0, []
    for where, tree in trees(root):
        blocks = [w for w in ast.walk(tree) if isinstance(w, ast.With) and any(True for i in w.items for _ in calls(i.context_expr, {"event_tx"}))]
        inside = 0
        for w in blocks:
            sql = " ; ".join(texts(w)); k = len(re.findall(WRITE_EVENTS, sql, re.I)); inside += k; n += bool(k)
            if k and not re.search(r"\bINSERT\s+INTO\s+jobs\b", sql, re.I): bad.append(f"{where}：寫了事件，同一筆交易沒有排待辦")
        if sum(len(re.findall(WRITE_EVENTS, s, re.I)) for s in texts(tree)) > inside: n += 1; bad.append(f"{where}：寫事件沒有包在 event_tx 裡")
    return n, bad


def answered(root):
    """F11：kinds.json 的每一種通知，兩個問題都要有答案；「已送達」不准自動重送。"""
    p = Path(root) / "notify" / "kinds.json"
    if not p.exists(): return 0, []
    kinds, bad = json.loads(p.read_text("utf-8")), []
    for k, v in kinds.items():
        if not (isinstance(v.get("expire_minutes"), int) and v["expire_minutes"] > 0): bad.append(f"{k}：沒寫多久過期")
        if v.get("if_unclear") not in ("resend", "ask"): bad.append(f"{k}：沒寫沒收到回覆時怎麼辦")
        if k == "已送達" and v.get("if_unclear") == "resend": bad.append(f"{k}：不可以自動重送")
    return len(kinds), bad


CODE = {"F10": paired, "F11": answered}

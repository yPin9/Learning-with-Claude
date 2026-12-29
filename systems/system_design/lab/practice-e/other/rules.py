"""兩條規則。每個函式收程式資料夾，回傳 (查了幾處, [違規的名稱])。"""
import ast

from ch35.fit import calls, trees


def outside(root):
    """F10：provider.send 不可以出現在 with tx(...) 或 with event_tx(...) 裡面。"""
    n, bad = 0, []
    for where, tree in trees(root):
        held = {id(x) for w in ast.walk(tree) if isinstance(w, ast.With) and any(True for i in w.items for _ in calls(i.context_expr, {"tx", "event_tx"})) for x in ast.walk(w)}
        for c in calls(tree, {"send"}):
            n += 1
            if id(c) in held: bad.append(f"{where}：在交易裡等供應商回覆")
    return n, bad


def dated(root):
    """F11：每次送出都要帶 at，讓內容寫得出「14:05 的狀態」。"""
    n, bad = 0, []
    for where, tree in trees(root):
        for c in calls(tree, {"send"}):
            n += 1
            if not any(k.arg == "at" for k in c.keywords): bad.append(f"{where}：送出通知沒有帶事件時間")
    return n, bad


CODE = {"F10": outside, "F11": dated}

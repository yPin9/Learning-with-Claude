"""你的兩條規則。每個函式收程式資料夾 root，回傳 (查了幾處, [違規的名稱])。
查了 0 處會被當成失敗。名稱不要放行號，不然多一行空白就變成新的違規。
可以重用：trees(root) 逐檔給 (套件名, 語法樹)；calls(樹, {"函式名"}) 找出呼叫。"""
from ch35.fit import calls, trees


def first(root): return 0, []


def second(root): return 0, []


CODE = {"F10": first, "F11": second}

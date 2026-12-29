"""實驗卡檢查：動手之前，紙上先過一次。

uv run python -m ch28.card 檔案.json     0 可以排時間；1 還不行；2 讀不懂
它只看得出「有沒有寫、有沒有數字」，看不出寫的是不是真的。
"""
import json
import re
import sys
from pathlib import Path

NEED = ("title", "environment", "tested_in", "steady_state", "hypothesis", "scope", "minutes", "stop_when", "no_data_means",
        "revert", "approved_by", "operator", "can_stop", "told", "days_to_big_onsale", "open_incident", "budget_used")


def problems(c):
    if miss := [k for k in NEED if k not in c]:
        return [f"缺少欄位：{'、'.join(miss)}"]
    bad, number = [], lambda s: bool(re.search(r"\d", str(s)))
    for k, name in (("steady_state", "穩定狀態"), ("hypothesis", "假設"), ("scope", "範圍"), ("stop_when", "停止條件"), ("revert", "復原方法")):
        if not number(c[k]):
            bad.append(f"{name}沒有數字，事後無法判斷：「{c[k]}」")
    if c["no_data_means"] != "停止":
        bad.append("看不到資料的時候要停止，不能繼續")
    if not isinstance(c["minutes"], (int, float)) or not 0 < c["minutes"] <= 30:
        bad.append("故障時間要在 1 到 30 分鐘之間")
    if len(set(c["can_stop"])) < 2:
        bad.append("至少要兩個人有權、也會操作停止")
    if c["environment"] == "production":
        if not c["tested_in"]:
            bad.append("還沒在測試環境做過")
        if not c["approved_by"] or c["approved_by"] == c["operator"]:
            bad.append("正式環境要有操作者以外的人書面同意")
        if not {"客服", "值班"} <= set(c["told"]):
            bad.append("客服與值班的人還不知道")
        if c["days_to_big_onsale"] < 3:
            bad.append("離大型開賣不到 3 天")
        if c["open_incident"]:
            bad.append("有事故還沒結束")
        if c["budget_used"] >= 0.75:
            bad.append("錯誤預算已用掉 75% 以上，先把力氣放在已知的問題")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("用法：python -m ch28.card 檔案.json …")
    rc = 0
    for f in sys.argv[1:]:
        try:
            c = json.loads(Path(f).read_text(encoding="utf-8"))
            bad = problems(c)
        except (OSError, ValueError, TypeError) as e:
            print(f"讀不懂 {f}：{type(e).__name__}")
            sys.exit(2)
        print(f"{'可以排時間' if not bad else f'還不行，{len(bad)} 件事'}：{c.get('title', f)}")
        for x in bad:
            print(f"  - {x}")
        rc = max(rc, bool(bad))
    sys.exit(rc)

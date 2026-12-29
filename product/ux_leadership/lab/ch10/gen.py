"""產生本章的合成資料：開放式卡片分類 30 人、樹狀測試每棵樹 50 人。固定種子，重跑結果相同。
所有傾向都是作者設定的參數。它們只能用來練分析方法，不能證明新導覽比較好。"""
import csv
import sys
from pathlib import Path
import numpy as np

# 卡片：放進各主題的傾向（B 訂房、M 我的預約、A 管理、P 帳務、H 求助）
CARDS = {
    "訂一間會議室": dict(B=.95, M=.05), "找空的會議室": dict(B=1), "看會議室有什麼設備": dict(B=.9, A=.1),
    "查哪間坐得下十個人": dict(B=.95, A=.05), "訂每週固定的例會": dict(B=.75, M=.25),
    "看我訂了哪些": dict(M=.95, B=.05), "改預約的時間": dict(M=.85, B=.15), "取消預約": dict(M=.85, B=.15), "邀請同事加入會議": dict(M=.55, B=.45),
    "新增會議室": dict(A=.9, B=.1), "設定可以預約的時段": dict(A=.85, B=.15), "新增同事帳號": dict(A=.95, P=.05), "決定誰可以訂": dict(A=.95, B=.05),
    "看會議室使用報表": dict(A=.6, B=.25, P=.15),
    "下載發票": dict(P=1), "看本月帳單": dict(P=1), "更新付款方式": dict(P=.95, A=.05), "升級方案": dict(P=.9, A=.1),
    "回報投影機壞掉": dict(H=.5, B=.4, A=.1), "聯絡客服": dict(H=.9, P=.1),
}
LABELS = {
    "B": {"訂會議室": .3, "會議室": .3, "預約": .2, "找會議室": .1, "開會": .1},
    "M": {"我的預約": .4, "我的會議": .25, "已預約": .15, "行程": .1, "預約管理": .1},
    "A": {"管理": .3, "設定": .3, "管理員": .2, "後台": .2},
    "P": {"帳務": .3, "方案與帳單": .25, "付款": .25, "訂閱": .2},
    "H": {"客服": .35, "幫助": .3, "問題回報": .2, "其他": .15},
}
# 樹狀測試：任務 → 正確的第一層、第一下點各選單的傾向、點對之後找到終點的機率
TREES = {
    "舊": {"資源管理": "R", "作業": "O", "系統": "S"},
    "新": {"訂會議室": "B", "我的預約": "M", "公司管理": "A", "方案與帳單": "P", "說明與協助": "H"},
}
TASKS = {
    "T-a 訂下週一的會議室": ("舊", "作業", (.45, .40, .15), .75, "新", "訂會議室", (.92, .05, .01, .01, .01), .95),
    "T-b 找坐得下 10 人的房間": ("舊", "資源管理", (.45, .40, .15), .75, "新", "訂會議室", (.88, .04, .05, .01, .02), .90),
    "T-c 取消週四的週會": ("舊", "作業", (.20, .62, .18), .85, "新", "我的預約", (.10, .87, .01, .01, .01), .95),
    "T-d 下載上個月的發票": ("舊", "系統", (.10, .15, .75), .85, "新", "方案與帳單", (.01, .02, .10, .85, .02), .95),
    "T-e 回報投影機壞了": ("舊", "資源管理", (.60, .15, .25), .80, "新", "說明與協助", (.35, .05, .15, .02, .43), .90),
    "T-f 讓新同事也能訂房": ("舊", "系統", (.25, .10, .65), .80, "新", "公司管理", (.15, .05, .72, .05, .03), .90),
}


def sort_cards(rng, n):
    """回傳 n 位參與者的分組：[{卡片: 組名}]。有些人會把訂房和我的預約合併，或把管理和帳務合併。"""
    people = []
    for _ in range(n):
        name = {t: str(rng.choice(list(v), p=list(v.values()))) for t, v in LABELS.items()}
        if rng.random() < .30:
            name["M"] = name["B"]
        if rng.random() < .20:
            name["P"] = name["A"]
        people.append({c: name[str(rng.choice(list(p), p=list(p.values())))] for c, p in CARDS.items()})
    return people


def main(out):
    rng = np.random.default_rng(20261010)
    with open(out / "card_sort.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["participant", "card", "group"])
        for i, p in enumerate(sort_cards(rng, 30), 1):
            w.writerows([f"C{i:02d}", c, g] for c, g in p.items())
    with open(out / "tree_test.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tree", "participant", "task", "first_click", "correct_menu", "direct", "success"])
        for k, tree in enumerate(TREES):
            menus = list(TREES[tree])
            for i in range(1, 51):
                for task, spec in TASKS.items():
                    _, right, probs, leaf = spec[k * 4:k * 4 + 4]
                    first = str(rng.choice(menus, p=probs))
                    direct = first == right and rng.random() < leaf
                    recovered = not direct and rng.random() < .45  # 走錯之後回頭找到
                    w.writerow([tree, f"{'OLD' if k == 0 else 'NEW'}{i:02d}", task, first, right, int(direct), int(direct or recovered)])


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)

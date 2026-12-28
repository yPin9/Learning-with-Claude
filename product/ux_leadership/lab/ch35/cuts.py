"""把 UX 問題對到「需要哪幾個小隊一起改」，換幾種切法各算一次。"""
import csv
import subprocess
import sys
from collections import Counter
sys.path.insert(0, "ch35")
from touch import PAGES, TOUCH, verify

tickets = Counter(r["ux_id"] for r in csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")))
total = sum(n for k, n in tickets.items() if k != "NA")

PAGE_BY_MENU = {"index": "系統隊", "rooms": "資源隊", "book": "作業隊", "mine": "作業隊", "upgrade": "系統隊"}
PAGE_BY_TASK = {"index": "訂房隊", "rooms": "訂房隊", "book": "訂房隊", "mine": "帳戶隊", "upgrade": "帳戶隊"}
page = lambda c: c.split(":")[-1].split(".")[0]


def menu(c):  # 現況：前端照選單分三隊，後端自成一組；樣式檔三隊都在改
    if c.startswith("api"): return {"後端組"}
    if c == "style.css": return {"資源隊", "作業隊", "系統隊"}
    return {PAGE_BY_MENU[page(c)]}


def menu_owned(c):  # 人不動，只替共用的東西找主人：導覽抽成一份，連同樣式交給平台組
    return {"平台組"} if c.startswith("nav") or c == "style.css" else menu(c)


def layer(c):  # 依技術層
    return {"後端隊"} if c.startswith("api") else {"前端隊"}


def task(c):  # 依使用者任務，加一個平台隊管共用樣式與元件；導覽列還是每頁一份
    if c == "style.css": return {"平台隊"}
    if c.startswith("api"): return {"訂房隊" if c == "api:訂房" else "帳戶隊"}
    return {PAGE_BY_TASK[page(c)]}


def task_nav(c):  # 同上，但先把五份導覽列抽成一份，交給平台隊
    return {"平台隊"} if c.startswith("nav") else task(c)


CUTS = [("A 照選單（現況）", menu), ("A＋共用檔有主人", menu_owned), ("B 照技術層", layer), ("C 照使用者任務", task), ("D ＝C＋導覽抽成一份", task_nav)]
teams = lambda f, ux: set().union(*(f(c) for c in TOUCH[ux]))
w = lambda s, n: s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))

if __name__ == "__main__":
    print(f"對照表 {verify()} 筆，每一筆都在程式裡找得到")
    navs = {open(f"app/public/{p}.html", encoding="utf-8").read().split("<nav>")[1].split("</nav>")[0] for p in PAGES}
    print(f"導覽列：{len(PAGES)} 個頁面各有一份，內容 {'完全相同' if len(navs) == 1 else '不一致'}")
    print(w("切法", 24) + "要跨隊的問題   這些問題的客服單   最多幾隊一起改")
    for name, f in CUTS:
        cross = [u for u in TOUCH if len(teams(f, u)) > 1]
        n = sum(tickets[u] for u in cross)
        print(f"{w(name, 24)}{len(cross):>4} / {len(TOUCH)}{n:>12} / {total}（{n / total:.0%}）{max(len(teams(f, u)) for u in TOUCH):>8}")
    print("\n逐條看（數字＝需要幾隊；只列任一切法要跨隊的）")
    print("        客服單  A  A＋ B  C  D")
    for u in TOUCH:
        k = [len(teams(f, u)) for _, f in CUTS]
        if max(k) > 1:
            print(f"  {u} {tickets[u]:>5}  " + "  ".join(map(str, k)))
    solo = Counter({u: tickets[u] for u in TOUCH if len(teams(menu, u)) == 1})
    print(f"\n現況只要一隊就能改的問題，仍然造成 {sum(solo.values())} 張客服單；最多的是 {'、'.join(f'{u}×{n}' for u, n in solo.most_common(3))}")

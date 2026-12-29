"""退回去的那一天：新的上線三天後切回舊的，舊的不知道這三天的檔案已經處理過。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

KEEP, SWITCH, BACK, END = 7, 10, 13, 16          # 物流商的資料夾留 7 天；第 10 天切到新的，第 13 天切回


def run(notices_per_day, shared):
    """shared：新舊共用同一份「處理過哪些檔案」的紀錄。回傳重複送出的通知數。"""
    seen = {"old": set(), "new": set()}; book = lambda who: seen["old"] if shared else seen[who]; sent, dup = set(), 0
    for day in range(1, END + 1):
        who = "new" if SWITCH <= day < BACK else "old"
        if day == SWITCH: book("new").update(range(1, day))                  # 切過去的時候記得搬紀錄；切回來時常常忘記
        for f in range(max(1, day - KEEP + 1), day + 1):
            if f in book(who): continue
            dup += notices_per_day * (f in sent); sent.add(f); book(who).add(f)
    return dup


def main():
    per_day = case.PARCELS_PER_MONTH / case.DAYS * case.NOTICES_PER_PARCEL; rows = []
    for r in costs.read("carriers.csv"):
        if r["pull"] == "檔案": n = per_day * float(r["share"]); rows.append((r["carrier"], f"{n:,.0f}", f"{run(n, False):,.0f}", f"{run(n, True):,.0f}"))
    print(f"[第 {SWITCH} 天切到新的，第 {BACK} 天切回舊的] 重複送出的通知")
    table(rows, ["物流商", "平日一天通知", "各記各的", "共用紀錄"], right=(1, 2, 3))


if __name__ == "__main__": main()

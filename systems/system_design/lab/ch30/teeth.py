"""弄壞改好的那張圖，看檢查器會不會變紅；最後一項示範它看不到的東西。"""
import copy
import sys

sys.path.insert(0, ".")
from ch30.dfd_lint import check, read

N, F = read("ch30/nodes_next.csv"), read("ch30/flows_next.csv")
assert not check(N, F).bad


def broken(kind):
    n, f = copy.deepcopy(N), copy.deepcopy(F); flow = {x["id"]: x for x in f}; node = {x["node"]: x for x in n}
    if kind == "客服後台的驗證改寫成「有」": flow["F08"]["auth"] = "有"
    if kind == "查詢頁又把電話放回去，驗證寫「不需要」": flow["F02"]["pii"] = "電話"; flow["F02"]["auth"] = "不需要"
    if kind == "照片忘了寫留幾天": node["簽收照片"]["keep_days"] = ""
    if kind == "存取紀錄整塊沒畫": n = [x for x in n if x["node"] != "存取紀錄"]; f = [x for x in f if x["to"] != "存取紀錄"]
    if kind == "一條線都沒有": f = []
    if kind == "客服主管把名單下載到筆電，沒有人畫": pass
    return check(n, f)


def main():
    red = 0; kinds = ["客服後台的驗證改寫成「有」", "查詢頁又把電話放回去，驗證寫「不需要」", "照片忘了寫留幾天", "存取紀錄整塊沒畫", "一條線都沒有"]
    for k in kinds:
        r = broken(k); hit = bool(r.bad) or not r.checked; red += hit
        print(f"  {'變紅' if hit else '漏掉！'}  {k}{'：' + r.bad[0] if r.bad else ''}")
    blind = broken("客服主管把名單下載到筆電，沒有人畫")
    print(f"  {'變紅' if blind.bad else '看不到'}  客服主管把名單下載到筆電，沒有人畫")
    print(f"該變紅的 {len(kinds)} 項，抓到 {red} 項"); return red != len(kinds)


if __name__ == "__main__": sys.exit(main())

"""買來的和拿來用的東西，換了什麼？逐項問：授權變了沒、誰決定、還有沒有人維護、離開要多久、多久沒查了。
deps.csv 是示範清單：兩個真實專案的授權欄查自官方頁面，其餘（天數、版本、人數）是虛構的。"""
import csv
import sys
from datetime import date

sys.path.insert(0, ".")
from sdlab import case, doc


def check(rows, today=case.NOW):
    r = doc.Report("依賴變動清單")
    for x in rows:
        n = x["name"]
        r.need(x["license_when_adopted"] == x["license_now"], f"{n}：授權從 {x['license_when_adopted']} 變成 {x['license_now']}，要有人讀過")
        r.need(x["owner"] != "個人" or int(x["maintainers"] or 0) >= 2, f"{n}：只有 {x['maintainers'] or '不知道幾'} 個人在維護")
        r.need(int(x["last_release_days"]) <= 365, f"{n}：{x['last_release_days']} 天沒有新版本")
        r.need(x["our_version_supported"] == "yes", f"{n}：我們用的版本已經沒有安全更新")
        r.need(bool(x["exit_path"] and x["exit_days"]), f"{n}：離開要幾人日沒有人估過（去處：{x['exit_path'] or '不知道'}）")
        r.need((today - date.fromisoformat(x["checked"])).days <= 200, f"{n}：上次查是 {x['checked']}")
    return r


if __name__ == "__main__":
    with open("ch27/deps.csv", encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    assert check(rows).finish() == 1
    assert check([]).finish() == 2

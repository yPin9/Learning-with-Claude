"""去年 12 件事故，各是哪一種東西壞掉？如果當時多一份一模一樣的，擋得住幾件？分類是本章作者的判斷。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import table

WHERE = {"INC-01": "程式或資料", "INC-02": "供應商", "INC-03": "容量", "INC-04": "程式或資料", "INC-05": "容量", "INC-06": "程式或資料", "INC-07": "供應商",
         "INC-08": "變更", "INC-09": "程式或資料", "INC-10": "容量", "INC-11": "容量", "INC-12": "供應商"}
COPY_HELPS = {"主機", "可用區"}                          # 只有這兩種，多一份一樣的才有用
WHY = {"程式或資料": "兩份跑同一版程式，錯的資料也會照抄", "供應商": "兩份打給同一家", "容量": "兩份碰到同一個尖峰；報表和熱點列也一樣", "變更": "改結構會跟著複寫過去"}


def main():
    inc = costs.read("incidents.csv"); assert {r["id"] for r in inc} == set(WHERE), "有事故沒分類"
    rows = []
    for d in ["主機", "可用區", *WHY]:
        got = [r for r in inc if WHERE[r["id"]] == d]
        rows.append((d, len(got), sum(int(r["minutes"]) for r in got), "可以" if d in COPY_HELPS else "不行：" + WHY[d]))
    print("[2026 年 12 件事故] 照壞掉的東西分"); table(rows, ["壞的是", "件數", "分鐘", "多一份擋得住嗎"], right=(1, 2))
    print(f"多一份擋得住的：{sum(r[1] for r in rows if r[0] in COPY_HELPS)} 件")


if __name__ == "__main__": main()

"""檢查對外更新的草稿。規則看字面，另外拿當時的指標比對「部分」「已恢復」這類說法。

uv run python -m ch17.lint_updates                    跑範例與誤判清單
uv run python -m ch17.lint_updates --at 12:47 "草稿"  檢查自己的草稿；0 通過、1 有問題、2 讀不懂
"""
import re
import sys

from ch17.gaps import facts

NAMES = "冠宇|詠晴|立安|佩珊|品妍|雅筑|宗翰|思妤"
WHAT = "買票|購票|下單|訂單|付款|活動頁|查票|驗票|入場"
STATE = "無法|不能|失敗|變慢|很慢|恢復|正常|成功|中斷|排隊"
BAN = {
    "內部用語": r"worker|CPU|INC-\d+|SEV\d|座位服務|訂單服務|資料庫|退版|重啟|隊伍",
    "猜原因": r"應該是|可能是|好像是|疑似|估計是|八成是",
    "承諾時間或結果": r"(?:分鐘|小時)(?:內|後|就)?(?:會|可以|能)?(?:恢復|修好|好)|馬上|很快就|保證|絕不|不會再發生|^\S{1,3}分鐘$",
    "提到個人": NAMES,
}


def lint(text, at=None):
    out = []
    if not (re.search(WHAT, text) and re.search(STATE, text)):
        out.append("沒有說什麼事受影響")
    if not re.search(r"請|可以先|不用|不需要|不必", text):
        out.append("沒有說對方現在該怎麼做")
    if not re.search(r"\d{1,2}:\d{2}[^。]{0,8}更新|更新[^。]{0,6}\d{1,2}:\d{2}|最後一次更新", text):
        out.append("沒有說下次更新的時刻")
    for name, rule in BAN.items():
        if hit := re.search(rule, text):
            out.append(f"{name}：「{hit.group()}」")
    if at:
        f = facts(at)
        if f is None:
            out.append(f"{at} 沒有指標，無法比對")
        else:
            ok, held = f
            if (hit := re.search(r"部分|少數|偶爾|輕微", text)) and ok is not None and ok < 0.5:
                out.append(f"說「{hit.group()}」，但當時送出的只有 {ok:.0%} 成功")
            if re.search(r"(?:已經?|全部|完全)恢復", text) and (held > 0.1 or ok is None or ok < 0.95):
                out.append(f"說恢復了，但當時還有 {held:.0%} 的人在排隊頁")
    return out


DAY = [("12:21", "給主辦單位（紀錄只有要說的意思）", "五分鐘"),
       ("12:32", "請客服轉告", "系統忙碌，正在處理，每 15 分鐘更新")]
NEW = [("12:15", "12:01 起，多數人送出訂單會失敗。原因還不知道，我們正在處理。請先不要重複送出；如果扣了款卻沒收到票，請留下訂單時間給客服，我們會逐筆核對。12:30 再更新。"),
       ("12:47", "正在分批放人進場，進場的人可以正常下單。大約十個人裡有九個還在排隊頁，請留在原頁，不需要重新整理。13:00 再更新。"),
       ("13:20", "購票恢復正常，不用再排隊。先前送出失敗的人，請重新下單。我們會繼續觀察，14:00 再更新。")]
TRICKY = [("12:15", True, "無法下單。我們不能保證幾點修好，請先不要重試。12:30 更新。"),
          ("12:15", True, "無法下單。有人說五分鐘就好，那不是我們的公告，請以本頁為準。12:30 更新。"),
          ("12:15", False, "部分使用者下單變慢，請稍後再試。12:30 更新。"),
          ("12:47", False, "購票已經恢復，造成不便請見諒。最後一次更新。"),
          ("12:15", False, "下單失敗的款項都已經退還，請放心。12:30 更新。"),
          ("12:15", False, "訂單系統正常，是您的網路無法連線，請換一個網路。12:30 更新。"),
          ("12:15", False, "購票失敗，請見諒，請耐心等候，請持續關注。12:30 更新。")]


def show(at, label, text):
    got = lint(text, at)
    print(f"  {at}　{label}" + ("：通過" if not got else ""))
    for g in got:
        print(f"    缺　{g}")


def main():
    print("[當天留下紀錄的兩則]")
    for at, who, text in DAY:
        show(at, f"{who}「{text}」", text)
    print("[改寫版]")
    for at, text in NEW:
        show(at, text[:18] + "…", text)
    print("[故意為難它] 人工判斷 / 程式判斷")
    wrong = 0
    for at, good, text in TRICKY:
        got = lint(text, at)
        same = good == (not got)
        wrong += not same
        print(f"  {'一致' if same else '誤判'}　人工 {'可以' if good else '不行'}／程式 {'可以' if not got else '不行'}　{text[:26]}")
    print(f"  {len(TRICKY)} 則裡誤判 {wrong} 則")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        main()
        sys.exit(0)
    at = a[a.index("--at") + 1] if "--at" in a and a.index("--at") + 1 < len(a) else None
    text = "".join(x for i, x in enumerate(a) if x != "--at" and (i == 0 or a[i - 1] != "--at")).strip()
    if not text or ("--at" in a and not re.fullmatch(r"\d\d:\d\d", at or "")):
        print("用法：--at HH:MM \"草稿\"", file=sys.stderr)
        sys.exit(2)
    got = lint(text, at)
    print("\n".join(f"缺　{g}" for g in got) or "通過")
    sys.exit(1 if got else 0)

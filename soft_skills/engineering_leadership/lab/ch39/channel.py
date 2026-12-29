"""把 4 月 16 日的頻道讀成三件事：誰問了承恩、哪些問題沒有人回、哪裡停住了。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import DATA

LINE = re.compile(r"^(\d\d):(\d\d)\s?(（系統）|[^：:\s]+)?[：:](.+)$", re.M)


def read(path):
    out = [(int(h) * 60 + int(m), (who or "").strip("（）"), s.strip()) for h, m, who, s in LINE.findall(Path(path).read_text(encoding="utf-8"))]
    if not out:
        raise ValueError(f"{path} 沒有讀到任何一則訊息")
    return out


hm = lambda t: f"{t // 60:02}:{t % 60:02}"
# 哪一則回答了哪一個問題，是人工判讀的；None＝整段頻道裡沒有人回答
ANSWER = {"06:19": "06:22", "06:41": None, "06:43": "06:44", "06:52": "07:33", "07:20": None, "07:21": None, "07:35": "07:36", "08:15": "08:17"}

if __name__ == "__main__":
    ms = read(DATA / "docs" / "incident_inc16_channel.md")
    human = [m for m in ms if m[1] != "系統"]
    asks = [m for m in human if re.search("[？?]", m[2])]
    assert {hm(m[0]) for m in asks} == set(ANSWER), "問句和人工判讀對不上"
    print(f"[人說的話] {len(human)} 則，其中 {len(asks)} 則是問句")
    for who in ("柏翰", "振宇", "你", "書豪"):
        q = [m for m in asks if m[1] == who]
        print(f"  {who}：{len(q)} 則　" + "、".join(hm(m[0]) + ("" if ANSWER[hm(m[0])] else "（沒有人回）") for m in q))
    a = [m for m in human if m[1] == "承恩"]; early = [m for m in a if m[0] <= 7 * 60 + 36]
    print(f"[承恩] {len(a)} 則；06:04 到 07:36 之間 {len(early)} 則，其中 {len(early) - 1} 則是在回答別人")
    print("[停住的地方]")
    for x, y, why in (("06:52", "07:33", "去查資料庫連線數，查完是沒問題"), ("07:36", "08:15", "頻道沒有任何一則訊息"), ("09:02", "09:19", "轉換寫好了，等承恩看到")):
        x2, y2 = (int(x[:2]) * 60 + int(x[3:]) for x in (x, y)); print(f"  {x} → {y}　{y2 - x2} 分鐘　{why}")
    say = [m for m in human if re.search("指揮|下一次更新|下次更新", m[2])]
    print(f"[有人說「我來指揮」或「幾點再更新」] {len(say)} 則")

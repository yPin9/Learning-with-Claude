"""一則通知要讓半夜剛醒來的人看得懂：影響、看哪裡、先做什麼、誰負責。"""
import json
import sys
from pathlib import Path

FIELDS = {"impact": "影響", "look": "看哪裡", "first": "先做什麼", "owner": "負責人"}
PEOPLE = ("下單", "買", "票", "查活動", "入場", "主辦", "訂單")       # 影響要說到人或生意
VAGUE = ("請查看", "看一下", "觀察", "注意", "確認狀況")
NOBODY = ("全體", "大家", "團隊", "值班群組")


def problems(p):
    out = [f"沒有寫{zh}" for k, zh in FIELDS.items() if not p.get(k, "").strip()]
    if p.get("impact") and not any(w in p["impact"] for w in PEOPLE):
        out.append("影響沒有說到人或生意")
    if p.get("first") and len(p["first"]) < 10 and any(w in p["first"] for w in VAGUE):
        out.append(f"「{p['first']}」不是動作")
    if any(w in p.get("owner", "") for w in NOBODY):
        out.append(f"負責人寫「{p['owner']}」等於沒有")
    if p.get("severity") not in ("page", "ticket"):
        out.append("沒有寫級別")
    return out


def main(path):
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    if not items:
        sys.exit("一則都沒有，沒有檢查")
    print(f"[檢查 {len(items)} 則通知的內容]")
    for p in items:
        print(f"  {p['name']}：{'、'.join(problems(p)) or '通過'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / "pages.json")

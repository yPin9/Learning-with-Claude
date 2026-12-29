"""把新儀表板做成一頁自足的 HTML。用法：python -m ch11.page 輸出.html"""
import json
import sys
from pathlib import Path

from ch11.model import CAPACITY, CHAT_EVENTS, ONSALE_TARGET, series


def build():
    d = series()
    data = {"t": list(d), "cap": CAPACITY, "target": ONSALE_TARGET * 100,
            "events": [{"t": t, "what": w} for t, w in CHAT_EVENTS.items()],
            "ok": [None if m["ok"] is None else round(m["ok"] * 100, 1) for m in d.values()],
            "held": [round(m["held"] * 100, 1) for m in d.values()], "seat": [m["seat"] for m in d.values()],
            "amp": [round(m["amp"], 1) for m in d.values()], "queue": [m["queue"] for m in d.values()]}
    html = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")
    return html.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def external(html):
    """頁面會不會去抓外部的東西。儀表板在事故中要能單獨打開。"""
    return [x for x in ("http://", "https://", "src=", "@import", "url(") if x in html.replace("http://www.w3.org/2000/svg", "")]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    html = build()
    if bad := external(html):
        raise SystemExit(f"頁面引用了外部資源：{bad}")
    Path(sys.argv[1]).write_text(html, encoding="utf-8")
    print(f"寫好了：{len(html.encode()) / 1024:.0f} KB，一個檔案，沒有引用任何外部資源")


if __name__ == "__main__":
    main()

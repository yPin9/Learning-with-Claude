"""每個 UX 問題要改到哪些元件。元件對應真實檔案，pattern 必須在檔案裡找得到，否則對照表就是錯的。
「要改哪些」是本課作者讀程式後的判斷。nav 指每一頁各自複製的導覽列。"""
import re
from pathlib import Path
APP = Path("app")
PAGES = ["index", "rooms", "book", "mine", "upgrade"]
FILES = {"nav:" + p: f"public/{p}.html" for p in PAGES} | {
    "rooms.js": "public/rooms.js", "book.html": "public/book.html", "book.js": "public/book.js", "mine.html": "public/mine.html",
    "mine.js": "public/mine.js", "upgrade.html": "public/upgrade.html", "style.css": "public/style.css",
    "api:訂房": "server.mjs", "api:取消": "server.mjs"}
NAV = {"nav:" + p: r"<nav>.*資源管理.*登記作業" for p in PAGES}
TOUCH = {
    "UX-01": NAV,
    "UX-02": {"book.js": r'addEventListener\("submit"'},
    "UX-03": {"book.js": r"E-4012 驗證失敗", "api:訂房": r'code: "E-4012", field, rule'},
    "UX-04": {"book.js": r"wipe\(\);\s*return"},
    "UX-05": {"book.html": r'placeholder="日期"', "book.js": r"\\d\{4\}\\/"},
    "UX-06": {"book.html": r'<input name="title" placeholder'},
    "UX-07": {"mine.js": r'method: "DELETE"', "api:取消": r'req\.method === "DELETE"'},
    "UX-08": {"book.html": r'class="btn" id="clear"', "style.css": r"\.btn \{"},
    "UX-09": {"book.html": r'data-v="taipei">Taipei</li>'},
    "UX-10": {"book.js": r"作業失敗", "api:訂房": r'code: "E-4090"'},
    "UX-11": {"style.css": r"\.status \{ color: #aaa"},
    "UX-12": {"book.html": r'<div class="select" id="room"', "book.js": r'room\.addEventListener\("click"', "style.css": r"nav \.menu:hover"},
    "UX-13": {"rooms.js": r'createElement\("img"\)'},
    "UX-14": {"rooms.js": r"performance\.now\(\) \+ 300"},
    "UX-15": {"upgrade.html": r'id="addon" checked'},
    "UX-16": NAV | {"book.html": r"申請單", "mine.html": r"個人單據", "mine.js": r"已登記"},
    "UX-17": {"book.html": r'name="cost"', "book.js": r'"cost"'},
    "UX-18": {"mine.js": r"replaceChildren"},
}


def verify():
    n = 0
    for ux, m in TOUCH.items():
        for comp, pat in m.items():
            if not re.search(pat, (APP / FILES[comp]).read_text(encoding="utf-8"), re.S):
                raise SystemExit(f"{ux}：在 {FILES[comp]} 找不到 {pat}")
            n += 1
    return n

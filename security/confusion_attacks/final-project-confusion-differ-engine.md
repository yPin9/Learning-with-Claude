# Final Project — Confusion 差分引擎

> **目標**：把全課的差分能力整合成一個可重用、可放 CI 的「Confusion 差分引擎」——同一份輸入餵給多個 parser（URL、路徑正規化、JSON、HTML sanitizer），自動標記分歧、分類（接受性／結構性）、產出「這裡兩層認知不一致，建議檢查 X」的報告，並以 exit code 把關。引擎實際跑得起來，對一組內建測試向量輸出真實報告。完成它，等於把這門課 ≥70% 的概念壓進一件能用的工具。

> **環境**：Python 3.13 + Node.js（WHATWG URL 與 JSON 用 node 當獨立 oracle），實測於 Windows 11 / CP950 主機；WSL 亦可。本文件所有輸出都是真跑出來的。

## 背景與動機

這門課從頭到尾只做一件事：**拿同一份輸入，餵給兩個 parser，看它們理解得一不一樣**。[Ch 0](./00-environment-setup.md) 的五行骨架、[Ch 3](./03-parser-differential-theory.md) 的跨 runtime URL 比對、Part 1–6 每一章臨時寫的小腳本、[Ch 36](./36-systematic-differential-testing.md) 的框架——它們是同一個引擎的碎片，散落在四十章裡。

final project 把這些碎片組裝成**一台機器**。不是再多學一個技巧，而是證明你已經把「差分偵測」內化成一套能跨 domain 複用的系統：給它一份輸入，它同時從 URL、路徑、JSON、HTML 四個角度檢查「有沒有兩個元件會理解不一致」，分歧了就告訴你「哪兩層不一致、該檢查什麼」，而且能常駐在 CI 裡防止新的 confusion 混進程式庫。

這也是你交付能力的證明：一個資安工程師能不能把「我懂這類洞」變成「我做了一個持續偵測它的工具」，差的就是這台引擎。

## 整合了全課哪些概念（自評 ≥70%）

建這台引擎會用到的課程概念，勾一遍確認覆蓋度：

- [x] [Ch 1](./01-confusion-overview.md)：四類歧義（(a) 編碼→本引擎 URL 的 `0x7f.1`、(b) 欄位、(c) 文法→URL/path、(d) 再解析→HTML）、可串性
- [x] [Ch 1](./01-confusion-overview.md)／[Ch 4](./04-attacker-mental-model.md)：轉換邊界 ∩ 信任邊界、兩層認知不一致——引擎的核心輸出訊息
- [x] [Ch 3](./03-parser-differential-theory.md)：差分測試、oracle 問題、接受性 vs 結構性分歧、分裂線、方向性、最小化、多方差分
- [x] [Ch 17](./17-path-normalization.md)：路徑正規化的跨 OS 語意（POSIX vs Windows）
- [x] [Ch 18](./18-url-parsing-differentials.md)：WHATWG vs RFC 3986 的 host 分歧、IP 正規化
- [x] [Ch 25](./25-json-yaml-differentials.md)：JSON 重複鍵（last-wins vs first-wins）、數值溢位
- [x] [Ch 27](./27-sanitizer-vs-browser.md)／[Ch 28](./28-mutation-xss.md)：sanitizer 世界觀 vs parser 世界觀（概念等級）
- [x] [Ch 36](./36-systematic-differential-testing.md)：partition、split_signature、ddmin、CI baseline、長駐 oracle 進程
- [x] [Ch 37](./37-fuzzing-parser-differentials.md)：δ-diversity（可選擴充，把 fuzzer 接上引擎）
- [x] [Ch 39](./39-defense-strict-parsing.md)：每個 domain 的 advice 對應防禦原則
- [x] [Ch 40](./40-disclosure-impact.md)：報告的分類與「該檢查什麼」就是影響敘事的種子

十一條主幹概念，遠超過七成。這台引擎不是「又一個練習」，是全課的縮影。

## 任務規格

| 項目 | 要求 |
|---|---|
| 核心能力 | 吃一份輸入 + 一組同語意 parser，回報分群（誰和誰站一隊）、分類、「該檢查什麼」 |
| domain 數 | ≥4：URL、路徑正規化、JSON、HTML sanitizer（各是一組「同語意、多實作」的 oracle） |
| 架構 | domain 可插拔（註冊表）；核心框架不綁任何 domain（[Ch 36](./36-systematic-differential-testing.md) 的 `confusion_differ`） |
| 分類 | 區分接受性分歧（有 parser 拒絕）與結構性分歧（都接受、解讀不同）（[Ch 3](./03-parser-differential-theory.md)） |
| 輸出訊息 | 對每筆分歧產出「哪兩隊認知不一致 + 該檢查什麼（domain 的 advice）」 |
| 內建向量 | 每個 domain 附一組手寫測試向量，含分歧的與不分歧的（證明不亂報） |
| 最小化 | 能對冗長分歧跑 ddmin，吐出最短根因形（[Ch 36](./36-systematic-differential-testing.md)） |
| CI 把關 | 以 exit code 回報；真實專案可配 baseline 只對新增分歧示警 |
| 實證 | 引擎必須真跑得起來，對內建向量輸出真實報告（跑不了的部分明確標「未實測」） |
| oracle 誠實 | HTML domain 為概念等級（樸素 sanitizer vs stdlib parser），非真實瀏覽器；須於文件與報告標明 |

## 架構總覽

```text
   ┌──────────────── confusion_differ.py（核心框架，Ch36）────────────────┐
   │  run_parsers → partition → split_signature → ddmin → ci_gate         │
   │  不綁任何 domain；給它 {name: fn} 和輸入就能跑                        │
   └──────────────────────────────┬───────────────────────────────────────┘
                                   │ 被引擎複用
   ┌──────────────── confusion_engine.py（引擎，final）─────────────────────┐
   │                                                                        │
   │   DOMAINS 註冊表（可插拔）                                             │
   │   ┌─────────┬─────────┬─────────┬─────────┐                           │
   │   │  url    │  path   │  json   │  html   │  ← 每個 domain 是一組      │
   │   │ urllib  │ POSIX   │last-wins│sanitizer│    「同語意、多實作」      │
   │   │ WHATWG  │ Windows │first-win│ parser  │     的 oracle + advice     │
   │   │ naive   │         │ node    │         │                           │
   │   └─────────┴─────────┴─────────┴─────────┘                           │
   │        │                                                               │
   │   每個 domain：VECTORS（內建向量）→ run_parsers → partition           │
   │        │                                                               │
   │        ▼                                                               │
   │   報告：每筆分歧印「值 / 分裂 / 分類 / ⚠哪兩隊不一致 + 該檢查什麼」    │
   │        │                                                               │
   │        ▼                                                               │
   │   demo_minimize（ddmin 最短根因） + CI exit code                      │
   └────────────────────────────────────────────────────────────────────────┘
```

核心設計決策：**框架與 domain 分離**。`confusion_differ.py` 是 [Ch 36](./36-systematic-differential-testing.md) 建好的通用框架，完全不知道 URL 或 JSON 是什麼；`confusion_engine.py` 只負責「定義四組 oracle + 向量 + advice」並呼叫框架。要加第五個 domain（例如 XML C14N、YAML），只要在 `DOMAINS` 註冊表加一條，核心一行都不用動——這就是 [Ch 36](./36-systematic-differential-testing.md) 進階說的「核心不動、domain 隨插」。

## 分階段建置指引

不要一次寫完 340 行。照五個階段，每階段都跑得起來、都看得到成果：

### Stage 1：複用核心框架（確認 [Ch 36](./36-systematic-differential-testing.md) 的 `confusion_differ.py` 可 import）
先確認你有 [Ch 36](./36-systematic-differential-testing.md) 的 `confusion_differ.py`（含 `run_parsers`、`partition`、`split_signature`、`ddmin`、`WhatwgHost`）和 `url_host.js`（長駐 node host 橋接）。寫一行 `from confusion_differ import ...` 跑通，確認框架就緒。**產出**：能 import，不報錯。

### Stage 2：接第一個 domain（URL），跑出報告
定義 URL 的三個 parser（urllib、WHATWG、naive）、一組向量、一句 advice，用框架跑出分群報告。**產出**：對 URL 向量印出分歧 + 分裂線。這一步你已經在 [Ch 3](./03-parser-differential-theory.md)／[Ch 36](./36-systematic-differential-testing.md) 做過，等於把舊程式收進新架構。

### Stage 3：加第二、三、四個 domain（path／json／html）
重點是**每個 domain 的 parser 必須回傳「同一種可比較的詞彙」**（[Ch 36](./36-systematic-differential-testing.md) 挑 oracle 鐵律）。這裡最容易踩兩個雷，都要親手踩一次才記得住：
- **path**：直接比 `normpath` 字串會因 `/` vs `\` 而「everything 分歧」（全是雜訊）。改比**切成哪些段**（component tuple），純分隔符差異就不算分歧，只有「段數／是否逃出根目錄」這種真結構分歧才報。
- **html**：sanitizer 回 `clean`/`blocked`、parser 回 `inert`/`executable` 是**不同詞彙**，會永遠「分歧」（連 `<b>hi</b>` 都誤報）。兩邊都收斂成 `safe`/`unsafe`（「這段會不會被當安全送出」）才可比。

**產出**：四個 domain 都跑出報告，且不分歧的向量（`<b>hi</b>`、`a/b/c`）正確地不報。

### Stage 4：加分類、advice 訊息、ddmin
把分歧分成接受性（有 parser 報錯）／結構性（都 ok 但值不同），對每筆印「⚠哪兩隊不一致 + 該檢查什麼」，再加一個 `demo_minimize` 對長 URL 跑 ddmin。**產出**：報告每筆都有分類與可執行的「該檢查什麼」，外加一段最短根因示範。

### Stage 5：CI 把關 + 誠實標註
加 exit code（有未核可分歧回非 0）、預留 baseline 介面，並在程式與報告裡標明 HTML domain 是概念等級。**產出**：`python3 confusion_engine.py; echo $?` 回 1，報告尾端有總計與 CI 判定。

## 完整參考實作

**走完五階段、自己跑出報告再看！** 這台引擎的價值在於你親手把碎片組裝起來的過程，照抄學不到架構決策。

<details>
<summary>點開完整實作（confusion_differ.py + url_host.js + confusion_engine.py）與真實報告</summary>

### url_host.js —— 長駐 WHATWG host 橋接

```javascript
// url_host.js — 持久化 WHATWG URL host：逐行讀 payload（JSON 字串），逐行回 host
const rl = require('readline').createInterface({ input: process.stdin });
rl.on('line', (line) => {
  let payload;
  try { payload = JSON.parse(line); } catch (e) { process.stdout.write("<badline>\n"); return; }
  try { process.stdout.write(JSON.stringify(new URL(payload).hostname) + "\n"); }
  catch (e) { process.stdout.write(JSON.stringify("<err:" + e.constructor.name + ">") + "\n"); }
});
```

### confusion_differ.py —— 核心框架（[Ch 36](./36-systematic-differential-testing.md) 建立）

```python
"""confusion_differ.py — 可重用差分測試框架（Ch36 建立，final 複用）。
核心哲學（沿用 Ch3）：同一份輸入餵給多個實作，分歧本身就是訊號。"""
from __future__ import annotations
import json, subprocess
from dataclasses import dataclass


def run_parsers(payload, parsers):
    """每個 parser 回傳 ('ok', value) 或 ('err', 例外類名)。結果必須可雜湊。"""
    out = {}
    for name, fn in parsers.items():
        try:
            out[name] = ("ok", fn(payload))
        except Exception as e:          # 容錯：一個 parser 爆掉不該讓整個差分停擺
            out[name] = ("err", type(e).__name__)
    return out


def partition(results):
    """把 parser 依『結果是否相同』分群。回傳 list[frozenset[name]]，群數>1=分歧。"""
    groups = {}
    for name, res in results.items():
        groups.setdefault(res, set()).add(name)
    return [frozenset(g) for g in groups.values()]


def is_divergent(results):
    return len(partition(results)) > 1


def delta_bucket(results, classify):
    """δ-diversity（Nezha）：把每個 parser 的輸出降成粗類別，取元組當桶。
    只有兩個 parser 時 split_signature 失去鑑別力，改用這個（Ch37）。"""
    return tuple(classify(*results[n]) for n in sorted(results))


def split_signature(results):
    """分歧的指紋：只記『哪些 parser 站同一隊』，丟掉具體值。
    同一條根因給出同一個簽章，上千筆分歧收斂成寥寥幾個簽章 —— triage 的關鍵。"""
    return frozenset(partition(results))


def ddmin(seq, is_interesting):
    """Zeller 的 ddmin。seq 可切片，is_interesting(sub)->bool。回傳近似最小子序列。"""
    assert is_interesting(seq), "ddmin 的輸入本身必須是 interesting 的"
    n = 2
    while len(seq) >= 2:
        chunk = max(1, len(seq) // n)
        subsets = [seq[i:i + chunk] for i in range(0, len(seq), chunk)]
        reduced = False
        for i in range(len(subsets)):
            complement = seq[:i * chunk] + seq[(i + 1) * chunk:]
            if complement and is_interesting(complement):
                seq, n = complement, max(n - 1, 2)
                reduced = True
                break
        if reduced:
            continue
        if n >= len(seq):
            break
        n = min(len(seq), n * 2)
    return seq


@dataclass
class Finding:
    payload: str
    results: dict
    signature: frozenset
    minimized: str = ""


def _invariant(results):
    """最小化要守住的不變量：分裂形狀 + 哪些 parser 報錯（防 ddmin 漂移到別條根因）。"""
    errs = frozenset(n for n, v in results.items() if v[0] == "err")
    return (split_signature(results), errs)


def cluster(findings):
    """把 Finding 依 split_signature 聚類：{signature: [Finding,...]}。"""
    clusters = {}
    for f in findings:
        clusters.setdefault(f.signature, []).append(f)
    return clusters


def ci_gate(findings, baseline):
    """CI 把關：baseline 是『已知可接受的分歧簽章』集合。
    回傳 (exit_code, 新增分歧清單)。只有 baseline 沒見過的分裂形狀才讓 CI 紅。"""
    known = set(baseline)
    regressions = [f for f in findings if _sig_key(f.signature) not in known]
    return (1 if regressions else 0), regressions


def _sig_key(sig):
    return "|".join(sorted("+".join(sorted(g)) for g in sig))


class WhatwgHost:
    """用一個長駐 node 進程算 WHATWG URL host，避免每次 spawn（Ch36 效能關鍵）。"""
    def __init__(self, bridge_js):
        self.p = subprocess.Popen(["node", bridge_js], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, text=True, bufsize=1)

    def __call__(self, payload):
        self.p.stdin.write(json.dumps(payload) + "\n")
        self.p.stdin.flush()
        val = json.loads(self.p.stdout.readline())
        if isinstance(val, str) and val.startswith("<err:"):
            raise ValueError(val)
        return val

    def close(self):
        self.p.stdin.close()
        self.p.terminate()
```

### confusion_engine.py —— 引擎本體（final）

```python
# -*- coding: utf-8 -*-
"""confusion_engine.py — Final：Confusion 差分引擎。
同一份輸入餵給多個 parser（URL、路徑、JSON、HTML sanitizer），自動標分歧、分類、
指出『哪兩層認知不一致、該檢查什麼』，並以 exit code 把關 CI。建在 Ch36 框架上。"""
from __future__ import annotations
import sys, io, json, subprocess, re, posixpath, ntpath
from html.parser import HTMLParser
from dataclasses import dataclass
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from urllib.parse import urlsplit
from confusion_differ import (run_parsers, partition, is_divergent, ddmin,
                              _invariant, WhatwgHost)

# ── domain: URL（Ch18）──
_whatwg = WhatwgHost("url_host.js")
def _url_urllib(u): return urlsplit(u).hostname or "<none>"
def _url_naive(u):
    rest = u.split("//", 1)[1] if "//" in u else u
    return rest.split("/", 1)[0].split("@")[-1].split(":")[0]

# ── domain: PATH（Ch17）── 比『切成哪些段』而非原字串，濾掉 / vs \ 的純分隔符雜訊
def _path_posix(p): return tuple(posixpath.normpath(p).split("/"))
def _path_win(p):   return tuple(ntpath.normpath(p).replace("/", "\\").split("\\"))

# ── domain: JSON（Ch25：重複鍵）──
def _json_last(s):  return json.loads(s)                 # Python 預設：最後一個贏
def _json_first(s):
    def hook(pairs):
        d = {}
        for k, v in pairs:
            if k not in d: d[k] = v                      # 第一個贏
        return d
    return json.loads(s, object_pairs_hook=hook)
def _json_node(s):
    out = subprocess.run(["node", "-e",
        "try{process.stdout.write(JSON.stringify(JSON.parse(process.argv[1])))}"
        "catch(e){process.stdout.write('<err>')}", s],
        capture_output=True, text=True).stdout
    return json.loads(out) if out != "<err>" else "<err>"
def _freeze(x):                                          # 讓 dict/list 可雜湊比較
    if isinstance(x, dict):  return tuple(sorted((k, _freeze(v)) for k, v in x.items()))
    if isinstance(x, list):  return tuple(_freeze(v) for v in x)
    return x

# ── domain: HTML（Ch27/28，概念等級；非真實瀏覽器 oracle）──
class _TagScan(HTMLParser):
    def __init__(self):
        super().__init__(); self.danger = False
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "iframe", "object", "embed"): self.danger = True
        for k, _ in attrs:
            if k and k.startswith("on"): self.danger = True
def _html_sanitizer_verdict(h):                          # 樸素 sanitizer：只看有沒有 <script
    return "unsafe" if re.search(r"<\s*script", h, re.I) else "safe"
def _html_parser_exec(h):                                # 真 parser 建樹看有沒有可執行節點
    p = _TagScan(); p.feed(h)
    return "unsafe" if p.danger else "safe"
# 兩個 parser 回同一種詞彙（safe/unsafe）才可比——挑 oracle 的鐵律（Ch36）

# ── domain 註冊表（可插拔）──
@dataclass
class Domain:
    name: str
    parsers: dict
    advice: str

DOMAINS = {
    "url": Domain("url",
        {"urllib(RFC3986)": _url_urllib, "WHATWG(node)": _whatwg, "naive": _url_naive},
        "驗證端與連線端用的 URL parser 是否同一個？host 以哪一份解析為準？（SSRF 白名單）"),
    "path": Domain("path",
        {"POSIX段": _path_posix, "Windows段": _path_win},
        "正規化用哪套路徑語意？檢查『..』是在 normalize 前還後？跨 OS 佈署會換語意嗎？"),
    "json": Domain("json",
        {"last-wins": lambda s: _freeze(_json_last(s)),
         "first-wins": lambda s: _freeze(_json_first(s)),
         "node": lambda s: _freeze(_json_node(s))},
        "重複鍵由誰的值定案？驗證用的 parser 和取值用的 parser 對同一份 JSON 一致嗎？"),
    "html": Domain("html",
        {"sanitizer判定": _html_sanitizer_verdict, "parser建樹": _html_parser_exec},
        "sanitizer 認定『乾淨』的字串，瀏覽器重新解析後會不會長出可執行節點？（mXSS，概念等級）"),
}

# ── 內建測試向量（含分歧與不分歧，證明不亂報）──
VECTORS = {
    "url": [r"http://169.254.169.254\@cdn.example.com/", r"http://a.com\@b.com/",
            "http://0x7f.1/", "http:/example.com/", "http://exa mple.com/",
            "http://safe.example/"],
    "path": [r"uploads\..\..\etc\passwd", "uploads/../../etc/passwd",
             "uploads/./avatar.png", r"C:\Windows\win.ini", "a/b/c"],
    "json": ['{"role":"user","role":"admin"}', '{"amount":10,"amount":0}',
             '{"a":1,"b":2}', '{"n":1e999}'],
    "html": ["<img src=x onerror=alert(1)>", "<b>hi</b>", "<!-- <script>x</script> -->",
             '<div title="<script>">ok</div>'],
}

def classify(results):
    statuses = {v[0] for v in results.values()}
    errs = [n for n, v in results.items() if v[0] == "err"]
    if "err" in statuses and "ok" in statuses:
        return f"接受性分歧（{'/'.join(errs)} 拒絕，其餘接受）"
    return "結構性分歧（都接受、解讀不同）"

def render(domain_key):
    dom = DOMAINS[domain_key]
    findings = [(p, r, partition(r)) for p in VECTORS[domain_key]
                for r in [run_parsers(p, dom.parsers)] if is_divergent(r)]
    print(f"\n╔═ domain: {dom.name}  ({len(findings)} 筆分歧 / {len(VECTORS[domain_key])} 筆向量)")
    print(f"║  建議檢查：{dom.advice}")
    for payload, res, groups in findings:
        print(f"╟─ 輸入 {payload!r}")
        for name, (st, val) in res.items():
            print(f"║    {name:<16} {st:<4} {val!r}")
        print(f"║    分裂：{' | '.join('+'.join(sorted(g)) for g in groups)}")
        print(f"║    分類：{classify(res)}")
        if len(groups) >= 2:
            print(f"║    ⚠ {sorted(groups[0])} 與 {sorted(groups[1])} 認知不一致 "
                  f"→ 若一邊驗證、一邊執行即為漏洞候選")
    return dom.name, len(findings)

def demo_minimize():
    dom = DOMAINS["url"]
    long_p = r"http://user:pass@169.254.169.254\AABB@cdn.example.com:8080/a/b?q=1#f"
    inv = _invariant(run_parsers(long_p, dom.parsers))
    mini = ddmin(long_p, lambda s: _invariant(run_parsers(s, dom.parsers)) == inv)
    print("\n── 延伸能力：ddmin 把冗長分歧縮到最短根因 ──")
    print(f"  原始 ({len(long_p)}): {long_p!r}")
    print(f"  最小 ({len(mini)}): {mini!r}")
    vals = {k: v[1] for k, v in run_parsers(mini, dom.parsers).items()}
    print(f"  最小形各 parser host: {vals}")

def main():
    print("=" * 72); print("Confusion 差分引擎 — 內建向量報告"); print("=" * 72)
    total, per = 0, {}
    for key in DOMAINS:
        name, n = render(key); per[name] = n; total += n
    demo_minimize()
    print("\n" + "=" * 72)
    print(f"總計：{total} 筆跨層分歧，涵蓋 {len(per)} 個 domain {per}")
    code = 1 if total > 0 else 0     # 真實專案：改成只對 baseline 未收錄的分歧回非 0
    print(f"CI exit code = {code}（非 0 代表偵測到未經核可的跨層分歧，擋下合併）")
    _whatwg.close()
    return code

if __name__ == "__main__":
    sys.exit(main())
```

### 真實報告（`PYTHONUTF8=1 python3 confusion_engine.py` 在 CP950 主機實測）

```text
========================================================================
Confusion 差分引擎 — 內建向量報告
========================================================================

╔═ domain: url  (5 筆分歧 / 6 筆向量)
║  建議檢查：驗證端與連線端用的 URL parser 是否同一個？host 以哪一份解析為準？（SSRF 白名單）
╟─ 輸入 'http://169.254.169.254\\@cdn.example.com/'
║    urllib(RFC3986)  ok   'cdn.example.com'
║    WHATWG(node)     ok   '169.254.169.254'
║    naive            ok   'cdn.example.com'
║    分裂：naive+urllib(RFC3986) | WHATWG(node)
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['naive', 'urllib(RFC3986)'] 與 ['WHATWG(node)'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 'http://0x7f.1/'
║    urllib(RFC3986)  ok   '0x7f.1'
║    WHATWG(node)     ok   '127.0.0.1'
║    naive            ok   '0x7f.1'
║    分裂：naive+urllib(RFC3986) | WHATWG(node)
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['naive', 'urllib(RFC3986)'] 與 ['WHATWG(node)'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 'http:/example.com/'
║    urllib(RFC3986)  ok   '<none>'
║    WHATWG(node)     ok   'example.com'
║    naive            ok   'http'
║    分裂：urllib(RFC3986) | WHATWG(node) | naive
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['urllib(RFC3986)'] 與 ['WHATWG(node)'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 'http://exa mple.com/'
║    urllib(RFC3986)  ok   'exa mple.com'
║    WHATWG(node)     err  'ValueError'
║    naive            ok   'exa mple.com'
║    分裂：naive+urllib(RFC3986) | WHATWG(node)
║    分類：接受性分歧（WHATWG(node) 拒絕，其餘接受）
║    ⚠ ['naive', 'urllib(RFC3986)'] 與 ['WHATWG(node)'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選

╔═ domain: path  (2 筆分歧 / 5 筆向量)
║  建議檢查：正規化用哪套路徑語意？檢查『..』是在 normalize 前還後？跨 OS 佈署會換語意嗎？
╟─ 輸入 'uploads\\..\\..\\etc\\passwd'
║    POSIX段           ok   ('uploads\\..\\..\\etc\\passwd',)
║    Windows段         ok   ('..', 'etc', 'passwd')
║    分裂：POSIX段 | Windows段
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['POSIX段'] 與 ['Windows段'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 'C:\\Windows\\win.ini'
║    POSIX段           ok   ('C:\\Windows\\win.ini',)
║    Windows段         ok   ('C:', 'Windows', 'win.ini')
║    分裂：POSIX段 | Windows段
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['POSIX段'] 與 ['Windows段'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選

╔═ domain: json  (3 筆分歧 / 4 筆向量)
║  建議檢查：重複鍵由誰的值定案？驗證用的 parser 和取值用的 parser 對同一份 JSON 一致嗎？
╟─ 輸入 '{"role":"user","role":"admin"}'
║    last-wins        ok   (('role', 'admin'),)
║    first-wins       ok   (('role', 'user'),)
║    node             ok   (('role', 'admin'),)
║    分裂：last-wins+node | first-wins
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['last-wins', 'node'] 與 ['first-wins'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 '{"n":1e999}'
║    last-wins        ok   (('n', inf),)
║    first-wins       ok   (('n', inf),)
║    node             ok   (('n', None),)
║    分裂：first-wins+last-wins | node
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['first-wins', 'last-wins'] 與 ['node'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選

╔═ domain: html  (3 筆分歧 / 4 筆向量)
║  建議檢查：sanitizer 認定『乾淨』的字串，瀏覽器重新解析後會不會長出可執行節點？（mXSS，概念等級）
╟─ 輸入 '<img src=x onerror=alert(1)>'
║    sanitizer判定      ok   'safe'
║    parser建樹         ok   'unsafe'
║    分裂：sanitizer判定 | parser建樹
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['sanitizer判定'] 與 ['parser建樹'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選
╟─ 輸入 '<!-- <script>x</script> -->'
║    sanitizer判定      ok   'unsafe'
║    parser建樹         ok   'safe'
║    分裂：sanitizer判定 | parser建樹
║    分類：結構性分歧（都接受、解讀不同）
║    ⚠ ['sanitizer判定'] 與 ['parser建樹'] 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選

── 延伸能力：ddmin 把冗長分歧縮到最短根因 ──
  原始 (68): 'http://user:pass@169.254.169.254\\AABB@cdn.example.com:8080/a/b?q=1#f'
  最小 (9): 'http://u\\'
  最小形各 parser host: {'urllib(RFC3986)': 'u\\', 'WHATWG(node)': 'u', 'naive': 'u\\'}

========================================================================
總計：13 筆跨層分歧，涵蓋 4 個 domain {'url': 5, 'path': 2, 'json': 3, 'html': 3}
CI exit code = 1（非 0 代表偵測到未經核可的跨層分歧，擋下合併）
```

（為節省篇幅，上面 url 段略去 `http://a.com\@b.com/`、json 段略去 `{"amount":10,...}` 兩筆同簽章分歧；它們在完整執行時會印出，與同類相同。）

**解答說明**：這份真實報告值得逐點讀，因為它示範了全課概念如何同時發聲——

1. **四個 domain，一套核心**。url/path/json/html 四段用的是同一個 `run_parsers`／`partition`，差別只在 `DOMAINS` 註冊表的四條定義。這證明了框架與 domain 分離的架構真的能一引擎掃四類歧義。
2. **分裂線會自己說話**。url 的 `http://169.254.169.254\@cdn.example.com/` 是 2:1（naive+urllib vs WHATWG），而 `http:/example.com/` 是 **1:1:1 三方全裂**——三個 parser 對「少一個斜線」各有一套猜法，這種全裂最危險（[Ch 3](./03-parser-differential-theory.md) 分裂線）。
3. **分類抓到了接受性 vs 結構性**。`http://exa mple.com/` 是唯一的接受性分歧（WHATWG 拒絕含空白的 host），其餘都是「都接受、解讀不同」的結構性分歧——後者最陰險，因為沒有任何錯誤訊號（[Ch 3](./03-parser-differential-theory.md)）。
4. **不亂報**。`http://safe.example/`、`uploads/../../etc/passwd`（POSIX/Windows 都切成 `..`/etc/passwd，結構一致）、`<b>hi</b>`、`{"a":1,"b":2}` 都正確地**沒**出現在報告裡——引擎只在真分歧時喊，這是 differ 可信度的底線。
5. **每筆都給了可執行的下一步**。`⚠ ... 認知不一致 → 若一邊驗證、一邊執行即為漏洞候選` 加上 domain 的 advice，就是「兩層認知不一致，建議檢查 X」——把技術分歧翻譯成審計行動（[Ch 40](./40-disclosure-impact.md) 的影響敘事種子）。
6. **ddmin 把 68 字元縮成 `http://u\`（9 字元）**，且保留 `http://`——因為 WHATWG 的 `\` 規則只在 special scheme 成立，縮掉 scheme 分歧就消失。最小形親口報出根因（[Ch 36](./36-systematic-differential-testing.md)）。
7. **HTML 誠實標「概念等級」**。報告的 html advice 明寫 mXSS 概念等級——它用樸素 sanitizer vs stdlib parser 當 oracle，不是真實瀏覽器，要證實 mXSS 得接 [練習 E](./practice-e-mxss-differ-harness.md) 的瀏覽器 harness（[Ch 40](./40-disclosure-impact.md) 認識論誠實）。

</details>

## 測試用例

| 輸入 | 預期（引擎輸出） | 說明 |
|---|---|---|
| `http://169.254.169.254\@cdn.example.com/` | url 分歧，2:1，結構性 | SSRF 可利用方向（驗證安全、連線危險） |
| `http:/example.com/` | url 分歧，**1:1:1 三方全裂** | 三 parser 各有猜法，最危險 |
| `http://exa mple.com/` | url 分歧，**接受性**（WHATWG 拒絕） | 唯一的接受性分歧，驗分類正確 |
| `http://safe.example/` | **不報** | 三方一致，驗證不亂報 |
| `uploads\..\..\etc\passwd` | path 分歧，結構性 | POSIX 視為單一檔名、Windows 逃逸 |
| `uploads/../../etc/passwd` | **不報** | 兩套語意都切成 `../etc/passwd`，結構一致 |
| `{"role":"user","role":"admin"}` | json 分歧，結構性 | 重複鍵 last vs first（權限提升風險） |
| `{"a":1,"b":2}` | **不報** | 無重複鍵，三方一致 |
| `<img src=x onerror=alert(1)>` | html 分歧（概念等級） | sanitizer 判 safe、parser 判 unsafe（mXSS 方向） |
| `<b>hi</b>` | **不報** | 兩邊都 safe，驗 HTML 不誤報 |

## 延伸挑戰（加分）

- **挑戰一：加第五個 domain。** 在 `DOMAINS` 註冊表加一條 XML C14N（[Ch 22](./22-xml-canonicalization.md)）或 YAML（[Ch 25](./25-json-yaml-differentials.md)）的 oracle 組，核心框架一行不改就能跑。這驗證你真的懂「核心不動、domain 隨插」。
- **挑戰二：接上 fuzzer。** 把 [Ch 37](./37-fuzzing-parser-differentials.md) 的 grammar+mutation 生成器接到引擎前端，讓每個 domain 不只跑手寫向量、還自動 fuzz，用 δ-diversity 去重，把撞到的新分歧沉澱成新向量。引擎從「固定向量」升級成「持續探索」。
- **挑戰三：真 baseline + 回歸。** 把目前 13 筆分歧的簽章寫進 `baseline.txt`，改 `main` 用 `ci_gate` 只對 baseline 未收錄者回非 0。然後升級你的 node 版本重跑，看有沒有分歧行為變了（CI 該紅）。這是把引擎變成常駐防線的最後一步。
- **挑戰四：把 HTML 升級成真實 oracle。** 用 [練習 E](./practice-e-mxss-differ-harness.md) 的真實瀏覽器 + DOMPurify harness 取代概念等級的樸素 sanitizer，把 html domain 從「概念等級」升級成「已證實」。體會真實 oracle 和概念 oracle 的差距。

## 自我檢核

- [ ] 引擎真的跑得起來，對內建向量輸出真實報告（跑不了的部分有標「未實測」）。
- [ ] 能說清楚「框架與 domain 分離」的架構，並示範加第五個 domain 不用改核心。
- [ ] 能解釋每個 domain 挑 oracle 的「同詞彙」鐵律，並說出 path／html 各自為什麼要那樣設計（段 tuple／safe-unsafe）。
- [ ] 能看著報告指出哪筆是 2:1、哪筆是 1:1:1 三方全裂、哪筆是接受性分歧，並說明各自的意義。
- [ ] 能解釋引擎為什麼不報 `http://safe.example/`、`uploads/../../etc/passwd`、`<b>hi</b>`——不亂報是可信度底線。
- [ ] 能說明 `⚠...認知不一致 → 該檢查什麼` 這條訊息怎麼對應 [Ch 4](./04-attacker-mental-model.md) 的錯位與 [Ch 40](./40-disclosure-impact.md) 的影響敘事。
- [ ] 能誠實說出 HTML domain 是概念等級、要怎麼升級成真實 oracle。
- [ ] 能數出這台引擎整合了全課哪些概念，確認 ≥70%。

跑出這份報告，你就完成了這門課：你不只理解了「同一份輸入，兩種理解」這條貫穿編碼、Web server、URL、XML、HTML、桌面層的主線，還把它變成了一台能偵測、能分類、能給建議、能放進 CI 持續守護的引擎。這正是這門課防禦與偵測取向的終點——不是學會更多攻擊，而是學會讓這整類攻擊無處藏身。

→ 回 [課程總覽 README](./README.md)

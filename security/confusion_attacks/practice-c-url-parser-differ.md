# 練習 C — URL parser 差分測試器

> **目標**：把 Ch 17–20 學到的「同一份輸入、兩個 parser、比對分歧」做成一個真正能用的工具——`urldiff`：餵一組測試向量給 ≥2 個 URL parser（Python `urllib`、Node WHATWG `URL`，可再加 `yarl`/`urllib3`），自動標出 **host / scheme / path** 的分歧並產出報告，而且能以非零 exit code 放進 CI。完成後你驗證的能力是：**把一次性的「發現分歧」固化成一個會持續守望 URL 攻擊面的自動化偵測。**

## 背景與動機

[Ch 18](./18-url-parsing-differentials.md) 讓你親眼看到 RFC 3986 風格的 `urllib` 和 WHATWG 的 Node `URL` 對同一個 URL 解出不同的 host——backslash、少/多斜線、IP 進制、IDNA 映射……每一條都可能是 SSRF 或開放重導的入口。但「親眼看到」還不夠：真實系統會升級 parser、換函式庫、加新的 endpoint，攻擊面一直在變。你需要的不是「跑過一次」，而是**一個每次提交都會跑、會明確指出「哪個 URL、哪兩個 parser、在哪個欄位分歧」的工具**。

這正是防禦取向的核心動作：把「這裡有分歧」從一次性的手動發現，變成 CI 裡一條會紅燈的檢查。做法就是 [Ch 3](./03-parser-differential-theory.md) 差分骨架的工程化——把「驗證用的 parser」和「連線用的 parser」兩個真實實作接進來，餵一組已知會分家的向量，任何一條分歧都讓 build 失敗。你交付的這個工具，和資安團隊真的會放進 pipeline 的東西是同一個形狀。

注意這是一個**偵測工具**的練習，不是攻擊工具。它產出的是「你系統的兩個 parser 在哪裡分家」這份清單，用途是讓你把分歧修掉（統一 parser、解析後比對白名單），而不是拿去打誰。全程只在你自己機器上對你自己的 parser 跑。

這個練習模擬的真實情境：你負責一個會「先用某個 lib 驗證 URL 的 host 是否在白名單、再用另一個 lib 實際抓取」的服務（SSRF 防護）。你想確保這兩個 lib 對任何輸入都解出相同的 host，否則就有繞過。`urldiff` 就是你用來持續驗證這件事的工具。

為什麼值得特別把它做成**工具**而不只是一次性腳本？因為 confusion 類漏洞的防禦最怕「補過一次就以為永遠安全」。URL parser 的行為會隨版本漂移（Node 升級一次 WHATWG 實作、Python 改一次 `urlsplit` 的控制字元處理，分歧清單就可能變），你的程式碼也會長出新的 endpoint。一個固化成 CI gate 的差分器，能在這些變動**悄悄引入新分歧的當下**就讓 build 紅燈——這是「偵測」相對於「稽核」的根本優勢：它不是某個時間點的快照，而是持續的守望。這一課 README 的學習建議第 2 條「故意製造歧義來偵測」，在這個練習裡會變成你手上一個真的在跑的東西。

## 任務規格

工具不大（參考解答約百餘行），但每個規格背後都有一個 Ch 18 的教訓。邊做邊對照那章，你會更清楚「為什麼要這樣設計」。

| 項目 | 要求 |
|---|---|
| 輸入 | 一組 URL 字串（內建預設向量 + 可從檔案讀，每行一個、`#` 開頭為註解）|
| parser | **至少 2 個**：Python `urllib.parse.urlsplit`（RFC 風格）與 Node 的 WHATWG `URL`。可選加 `yarl` / `urllib3` 湊成多方 |
| 比對欄位 | `scheme`、`host`、`path` 三個；任一欄位分歧即標記該向量 |
| 文字報告 | 每個向量標 `[DIFF]` 或 `[ok]`；分歧的向量要列出**哪個欄位、每個 parser 各解成什麼** |
| JSON 報告 | `--json` 輸出結構化報告，方便其他工具/CI 消費 |
| exit code | 有任何分歧 → 非零（CI 失敗）；全部一致 → 0 |
| 編碼 | 向量含非 ASCII（IDNA 向量），跨 runtime 傳遞時必須明確用 UTF-8，否則 Windows 的 cp950 會把資料弄壞 |
| 禁止 | 不要用正規表達式自己「解析」URL 充當 parser——那不是真實 parser，分歧沒有意義。必須用真正的 parser 實作 |

**驗收標準**：對內建向量，正常 URL（`http://allow.example/`）要標 `[ok]`、不計入分歧；backslash、少/多斜線、IP 進制、IDNA 等向量要正確標出分歧欄位；整體 exit code 非零。

**為什麼禁用 regex 要特別強調**：很多人第一反應是 `re.match(r'^\w+://([^/]+)', url)` 抓 host——但這個「土炮 parser」在 `\`、`@`、`#`、空白上和任何真實 parser 都不一樣，它不是「第三個觀點」，而是「第三種 bug」。差分測試的前提是**每個 parser 都是某個系統真的會用的實作**；放一個沒人用的 regex 進去，報出來的分歧對應不到任何真實信任邊界，純屬雜訊。你要比的是「我系統裡驗證用的 parser」對上「連線用的 parser」，兩個都得是真貨。

## 期望輸出範例

以下輸出都來自參考解答在 Python 3.13 + Node v22 上的實測，可當你的驗收基準。

文字報告（節錄，**真實輸出**）：

```text
[ok  ] 'http://allow.example/'
[DIFF] 'http://allow.example\\@169.254.169.254/'
        host: urllib='169.254.169.254'  whatwg='allow.example'
        path: urllib='/'  whatwg='/@169.254.169.254/'
[DIFF] 'http://2130706433/'
        host: urllib='2130706433'  whatwg='127.0.0.1'

9/10 向量分歧
```

文字報告給人看（`[DIFF]` 一眼掃到哪裡有問題），JSON 報告給機器看（CI、其他工具消費）。兩種格式服務不同讀者，但資料來源是同一份——這是工具設計的常見取捨：先算出結構化結果，再依讀者渲染成不同形狀。

JSON 報告（`--json`，節錄一個向量）：

```json
{
  "url": "http://allow.example\\@169.254.169.254/",
  "results": {
    "urllib": {"scheme": "http", "host": "169.254.169.254", "path": "/"},
    "whatwg": {"scheme": "http", "host": "allow.example", "path": "/@169.254.169.254/"}
  },
  "diffs": {
    "host": {"urllib": "169.254.169.254", "whatwg": "allow.example"},
    "path": {"urllib": "/", "whatwg": "/@169.254.169.254/"}
  }
}
```

注意 JSON 報告裡的 `results` 保留了**每個 parser 的完整解析結果**（不只分歧欄位），`diffs` 才是分歧摘要。保留完整結果是刻意的：事後 triage 時你常需要看「不分歧的那些欄位長怎樣」來判斷這個分歧的脈絡，只存摘要會丟掉這個上下文。

CI 用法（shell）：

```bash
PYTHONIOENCODING=utf-8 python3 urldiff.py && echo "URL parser 一致" || echo "偵測到分歧，build 失敗"
```

放進 GitHub Actions（概念示意，實際路徑依你的 repo 調整）：

```yaml
# .github/workflows/url-parser-differ.yml
name: url-parser-differ
on: [push, pull_request]
jobs:
  differ:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.13" }
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      # 餵「你系統實際用的向量檔」；分歧即讓 build 紅燈
      - run: PYTHONIOENCODING=utf-8 python3 urldiff.py -f url_vectors.txt
```

這裡有個設計決策要想清楚：**你的 CI gate 該在「有任何分歧」就紅燈，還是只在「出現向量檔裡沒標成預期的新分歧」才紅燈？** 前者適合「我的兩個 parser 應該完全一致」的情境（例如驗證與連線該用同一套）；後者適合「我知道有些分歧但已評估無害，只想在**新**分歧出現時被通知」。挑戰三會帶你做後者——把「預期分歧」寫成基準，只對偏離基準告警。

## 動手前先確認環境

這個工具需要 Python 3（有標準庫 `urllib.parse`，不用裝額外東西）與 Node.js（提供 WHATWG `URL`）。先確認兩個都在：

```bash
python3 --version      # 3.x 即可
node --version         # v18+ 都有穩定的 WHATWG URL
node -e "console.log(new URL('http://a\\\\b/').hostname)"   # 快速確認 WHATWG 可用
```

WSL 與 Windows 兩側都可以跑（本練習在 Windows 側實測）；若你在 WSL 跑，`node`／`python3` 用發行版內建的即可，不需要 Docker。唯一要留意的仍是編碼：Windows 的主控台若是 cp950，記得 `PYTHONIOENCODING=utf-8`，否則光是把 `⓪` 印到螢幕就會拋 `UnicodeEncodeError`。

若 `node` 不在，Part 3 的 URL 差分就少了最具代表性的一方；可改用 Python 的 `yarl`（`pip install yarl`，它也相當接近 WHATWG）當第二個 parser，但建議至少裝 Node，因為它就是瀏覽器那套、最貼近「實際連線端」的行為。

## 如果你卡住了

卡關時先別看參考解答——下面的提示按「最常卡的順序」排好了，對照你卡在哪一步看對應那條就好。

1. **怎麼讓 Python 呼叫 Node 的 WHATWG parser？** 用 `subprocess` 叫 `node -e <script>`，讓 Node 把解析結果以 JSON 印到 stdout，Python 再 `json.loads` 回來。這是 [Ch 3](./03-parser-differential-theory.md) 和 [Ch 18](./18-url-parsing-differentials.md) 用的招——差分器只要求 parser 是「吃字串、吐可比較結果」的函式，它在哪個 runtime 不重要。
2. **一個一個 URL 叫 node 太慢？** 把整組 URL 一次用 stdin 餵給 node，node 逐行解析後一次吐回——減少 subprocess 啟動成本。
3. **非 ASCII 向量（`⓪`、全形句點）跑出 `error`？** 幾乎一定是編碼：Python 用系統預設（Windows cp950）編 stdin、Node 用 utf8 解，兩邊對不上就 mojibake。`subprocess.run(..., encoding="utf-8")` 強制兩邊都 UTF-8。
4. **怎麼判斷「分歧」？** 對每個欄位，把各 parser 的值收集起來，用 `len(set(...)) > 1` 判斷（沿用 [Ch 0](./00-environment-setup.md) 的 `distinct` 哲學）；注意 `None` 和字串要能區分，可用 `repr` 當 key。
5. **exit code 怎麼接 CI？** `sys.exit(1 if 有分歧 else 0)`；shell 的 `&&`/`||` 就會依 exit code 分支。

## 實作步驟建議

### Step 1：兩個 parser 函式，各吃 URL 吐 `{scheme, host, path}`
先寫 `parse_urllib(u)`（用 `urlsplit`，取 `scheme`/`hostname`/`path`），再寫 `parse_whatwg` 用 subprocess 叫 `node -e`，讓 node 建 `new URL(...)`、把 `protocol`/`hostname`/`pathname` 以 JSON 印出。先讓單一 URL 能跑通、兩邊都吐出同形狀的 dict。這一步的關鍵心法：**兩個 parser 的回傳格式要一模一樣**，差分器才能無腦比對——這也是為什麼之後加第三個 parser 很容易。

### Step 2：WHATWG 改成批次
把「一次一個 node 行程」改成「一次餵整組、node 逐行解析吐回」。做法：node 用 `readFileSync(0,'utf8')` 讀 stdin、按 `\n` 切、逐行解析、結果用 `\n` 接起來印出；Python 這邊 `input="\n".join(urls)`。**務必 `subprocess.run(..., encoding="utf-8")`**，否則含非 ASCII 的向量會因 Windows cp950 編碼而壞掉——這是本練習最容易卡住的點，卡住就回去看「如果你卡住了」第 3 點。

> 小技巧：先只比 `host` 把流程打通，再擴到 `scheme`/`path`。host 是最關鍵的欄位（信任決策看它），先把它弄對，其餘欄位是一樣的套路。

### Step 3：欄位差分
寫 `diff_fields(results)`：對 `scheme/host/path` 每個欄位，收集各 parser 的值，用 `len(set(map(repr, vals)))>1` 判斷是否分歧（用 `repr` 當 key 才能穩定區分 `None` 和字串）。回傳「分歧欄位 → 各 parser 的值」，方便報告直接印。

### Step 4：報告與 exit code
文字報告：每個向量印 `[DIFF]` 或 `[ok]`，分歧的向量縮排列出「欄位: parser1=值 parser2=值」。`--json`：把每個向量的 `url`/`results`/`diffs` 組成一個 list 丟 `json.dumps(ensure_ascii=False, indent=2)`。最後統計分歧數，`sys.exit(1 if n_diff else 0)`。

> 每完成一步就跑一次、看輸出符不符合預期，別等五步都寫完才第一次執行——差分器的 bug（尤其編碼）很容易在前面幾步就潛伏，愈晚發現愈難定位。

### Step 5：向量管理與 CI
內建一組預設向量（涵蓋 Ch 18 的分歧類型：backslash、少/多斜線、IP 三進制、scheme 無 `//`、IDNA），支援 `-f/--file` 從檔案讀（忽略空行與 `#` 註解），讓團隊能持續往裡面加新向量。最後用 `python3 urldiff.py && ... || ...` 驗證 exit code 能驅動 CI 分支。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（urldiff.py，已在 Python 3.13 + Node v22 實測）</summary>

```python
#!/usr/bin/env python3
"""urldiff — URL parser 差分測試器：餵測試向量給多個 parser，標出 host/scheme/path 分歧。

用法：
    PYTHONIOENCODING=utf-8 python3 urldiff.py            # 跑內建向量
    PYTHONIOENCODING=utf-8 python3 urldiff.py -f vec.txt # 從檔案讀向量
    PYTHONIOENCODING=utf-8 python3 urldiff.py --json     # JSON 報告（給 CI）
exit code：有任何分歧回 1，全一致回 0。
"""
import argparse, json, subprocess, sys
from urllib.parse import urlsplit

# ---- parser 1：Python urllib（RFC 3986 風格）----
def parse_urllib(u):
    try:
        s = urlsplit(u)
        return {"scheme": s.scheme or None, "host": s.hostname, "path": s.path or None}
    except Exception as e:
        return {"error": type(e).__name__}

# ---- parser 2：Node 的 WHATWG URL（瀏覽器那套），批次解析 ----
_NODE_JS = r'''
let out = [];
for (const line of require('fs').readFileSync(0, 'utf8').split('\n')) {
  if (!line) continue;
  try {
    const x = new URL(line);
    out.push(JSON.stringify({
      scheme: x.protocol.replace(/:$/, '') || null,
      host: x.hostname || null,
      path: x.pathname || null,
    }));
  } catch (e) {
    out.push(JSON.stringify({error: e.constructor.name}));
  }
}
process.stdout.write(out.join('\n'));
'''
def parse_whatwg_batch(urls):
    # encoding="utf-8" 是關鍵：避免 Windows cp950 把非 ASCII 向量弄壞
    p = subprocess.run(["node", "-e", _NODE_JS], input="\n".join(urls),
                       capture_output=True, text=True, encoding="utf-8")
    res = []
    for line in p.stdout.split("\n"):
        try:
            res.append(json.loads(line))
        except Exception:
            res.append({"error": "noparse"})
    return res

FIELDS = ("scheme", "host", "path")

def diff_fields(results):
    """results: {parser 名: {field: val}}；回傳 {field: (是否分歧, {parser: val})}。"""
    out = {}
    for f in FIELDS:
        vals = {name: r.get(f) for name, r in results.items()}
        # 用 repr 當 key 以區分 None 與字串 "None"，沿用 Ch0 的 distinct 哲學
        distinct = len(set(map(repr, vals.values())))
        out[f] = (distinct > 1, vals)
    return out

def run(vectors, want_json=False):
    urllib_res = [parse_urllib(u) for u in vectors]
    whatwg_res = parse_whatwg_batch(vectors)
    report, n_diff = [], 0
    for u, a, b in zip(vectors, urllib_res, whatwg_res):
        results = {"urllib": a, "whatwg": b}
        fd = diff_fields(results)
        diffs = {f: fd[f][1] for f in FIELDS if fd[f][0]}
        if diffs:
            n_diff += 1
        report.append({"url": u, "results": results, "diffs": diffs})

    if want_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for item in report:
            mark = "DIFF" if item["diffs"] else "ok  "
            print(f"[{mark}] {item['url']!r}")
            for f, vals in item["diffs"].items():
                detail = "  ".join(f"{k}={v!r}" for k, v in vals.items())
                print(f"        {f}: {detail}")
        print(f"\n{n_diff}/{len(vectors)} 向量分歧")
    return 1 if n_diff else 0

# 內建向量：涵蓋 Ch 18 的各類分歧（可持續往裡面加）
DEFAULT_VECTORS = [
    "http://allow.example/",                       # 正常，應不分歧
    r"http://allow.example\@169.254.169.254/",     # backslash 當 /
    "http:/allow.example/",                        # 少一斜線
    "http:///allow.example/",                      # 多一斜線
    "http://0x7f.0.0.1/",                          # 十六進位 IP 片段
    "http://0177.0.0.1/",                          # 八進位 IP
    "http://2130706433/",                          # 十進位整數 IP
    "http://0xc0.0xa8.0.1/",                       # 全十六進位 IP
    "https:example.com/path",                      # scheme 後無 //
    "http://100.com\u3002evil.example/",           # 全形句點當標籤分隔
]

def main():
    ap = argparse.ArgumentParser(description="URL parser 差分測試器")
    ap.add_argument("-f", "--file", help="向量檔，每行一個 URL；# 開頭為註解")
    ap.add_argument("--json", action="store_true", help="輸出 JSON 報告（給 CI）")
    args = ap.parse_args()
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            vectors = [ln.strip() for ln in fh
                       if ln.strip() and not ln.lstrip().startswith("#")]
    else:
        vectors = DEFAULT_VECTORS
    sys.exit(run(vectors, want_json=args.json))

if __name__ == "__main__":
    main()
```

**解答說明**：

- **為什麼 WHATWG 走 subprocess + 批次**：WHATWG 最具代表性的實作在 JS runtime，不在 Python。用 `subprocess` 把它當外部 parser、一次批次解析整組 URL（而非一個一個開 node），兼顧「用真實實作」與「效能」。差分器完全不在乎 parser 在哪個語言——它只認「吃字串、吐可比較 dict」的函式，所以你要加第三個 parser（`yarl`、`urllib3`）只需再寫一個同形狀的函式。
- **為什麼 `encoding="utf-8"` 是關鍵**：這是最容易踩的坑。`subprocess.run(text=True)` 預設用系統 locale 編碼（Windows 常是 cp950）編 stdin，而 node 用 utf8 解 stdin——兩邊不一致，含 `⓪`、全形句點的向量就 mojibake、解析成 error，你會誤以為「這些向量不分歧」。明確指定 UTF-8 才對。
- **為什麼用 `repr` 當 distinct 的 key**：`host` 可能是 `None`（urllib 的 `http:/x`）或字串，直接丟進 set 有時能分、有時會混淆；用 `repr(None)`（`'None'`）vs `repr('None')`（`"'None'"`）能穩定區分「真的沒有 host」和「host 是字串 'None'」。
- **exit code**：`run()` 回 `1 if n_diff else 0`、`main()` 用 `sys.exit()` 傳出去，CI 的 `&&`/`||` 就能依它分支。這讓工具天然適合當 pipeline 的一個 gate。
- **向量是活的**：`DEFAULT_VECTORS` 是種子，真實用法是持續往裡面（或 `--file` 的向量檔）加新發現的畸形 URL，每條附上「預期哪兩個 parser 分歧」。久了它就成了你團隊對「URL 這個格式在我們系統裡的攻擊面」的活文件。

</details>

把你的 urldiff 輸出和下表逐列對照，就是最直接的驗收。若有一列對不上，先別急著改表——多半是你的 parser 函式取錯欄位（例如用了 `netloc` 而非 `hostname`，`netloc` 會含 userinfo 和 port）或 distinct 判斷沒處理好 `None`。

## 測試用例

下表每一列是一個向量、預期分歧欄位、以及「哪兩個 parser 站哪邊」。host/path 欄為 urllib 與 whatwg 實測值（Python 3.13 + Node v22）。這張表就是你驗收工具正確性的黃金對照——你的 urldiff 跑完，每一列的標記與分歧欄位都該和它一致。它同時也是一份「教材」：每一列背後都是 Ch 18 的一條分歧機制，讀表等於複習一遍 URL 分歧的全貌。

| 向量 | 預期分歧欄位 | urllib（RFC 風格）| whatwg（瀏覽器那套）| 分裂線說明 |
|---|---|---|---|---|
| `http://allow.example/` | 無（對照）| host=`allow.example` | host=`allow.example` | 正常 URL，兩邊一致，證明不亂報 |
| `http://allow.example\@169.254.169.254/` | host, path | host=`169.254.169.254` | host=`allow.example` | WHATWG 把 `\` 當 `/`，孤立出 WHATWG |
| `http:/allow.example/` | host, path | host=`None` | host=`allow.example` | 少斜線，WHATWG 容錯補齊 |
| `http:///allow.example/` | host, path | host=`None` | host=`allow.example` | 多斜線，同上 |
| `http://0x7f.0.0.1/` | host | host=`0x7f.0.0.1` | host=`127.0.0.1` | WHATWG 解十六進位 IP 片段 |
| `http://0177.0.0.1/` | host | host=`0177.0.0.1` | host=`127.0.0.1` | WHATWG 解八進位 IP |
| `http://2130706433/` | host | host=`2130706433` | host=`127.0.0.1` | WHATWG 解十進位整數 IP |
| `http://0xc0.0xa8.0.1/` | host | host=`0xc0.0xa8.0.1` | host=`192.168.0.1` | WHATWG 解全十六進位 → 內網 |
| `https:example.com/path` | host, path | host=`None` | host=`example.com` | scheme 後無 `//`，WHATWG 容錯 |
| `http://100.com。evil.example/` | host | host=`100.com。evil.example` | host=`100.com.evil.example` | WHATWG 把全形句點當標籤分隔，真網域變 `evil.example` |

> 執行 `PYTHONIOENCODING=utf-8 python3 urldiff.py` 的實測結果：**9/10 向量分歧**（只有第一列對照不分歧），exit code 非零。每一條分歧的「分裂線」都是 WHATWG 的容錯規則比 urllib 多——這正是 [Ch 18](./18-url-parsing-differentials.md) 的核心結論：愈容錯的 parser 愈會把畸形 URL「救」成一個合法 host。

### 建議再加進向量檔的 IDNA 向量（實測值）

上表那組已經夠你驗證工具正確，但真實攻擊面還有一整類最隱蔽的 IDNA/Unicode host 映射值得加進你的向量檔。把這幾條丟給 urldiff，**真實輸出**：

```text
[DIFF] 'http://⓪.example/'
        host: urllib='⓪.example'  whatwg='0.example'
[DIFF] 'http://ex\xadample.com/'
        host: urllib='ex\xadample.com'  whatwg='example.com'
```

- `⓪`（U+24EA，圈圈零）被 WHATWG 的 IDNA 映射成 `0`；urllib 原樣。
- `ex\u00adample.com`（host 中間藏軟連字號 U+00AD）被 WHATWG **整個移除**成 `example.com`——這正是 [Part 1](./06-best-fit-mapping.md) 那個軟連字號在 URL 層的化身。一個字元、兩門課、同一個骨架。

把這兩條加進你的向量檔（記得檔案用 UTF-8 存），重跑 urldiff 就會看到它們被標成 `[DIFF]`。這也順便驗證了你的工具真的有處理好編碼——如果它們被標成 `error`/`noparse`，就是 Step 2 的 UTF-8 沒設對。

這兩條之所以值得特別收進向量庫，是因為它們不像 backslash 那麼「看起來就有問題」——host 白名單用 urllib 字面比對時，`⓪.example`、`ex\xadample.com` 都不像任何已知 host，很容易被當成「不危險」放過，但瀏覽器/抓取器用 WHATWG 解出來的卻是 `0.example`、`example.com`。把它們放進 CI gate，就能在這類「視覺上看不出問題」的分歧出現時自動抓到。

### 把向量檔養大：讓它成為攻擊面的活文件

內建 10 條向量只是起點。真正讓這個工具有長期價值的，是你持續往向量檔裡加東西：

- 每次讀到一篇 URL parser 分歧的研究或 CVE，把它的 payload 加進來，附註「預期哪個 parser 怎麼解」。
- 每次你的系統換了 parser 或加了新的 URL 處理路徑，先跑一遍現有向量看有沒有新分歧。
- fuzz（挑戰四）撞出來的新樣態，triage 後把代表性的加進來。

久而久之，這個向量檔就從「練習的測資」長成「我們團隊對 URL 這個格式的攻擊面的正式清單」——它比任何文件都誠實，因為它是可執行的：清單上的每一條都會在 CI 裡被真的跑一次。這就是偵測取向最漂亮的地方：你的理解不會停留在某個人腦袋裡或一份過期的 wiki，而是變成一個每天都在工作的程式。

### 差分器的設計哲學（為什麼這個骨架能一路複用）

值得停下來體會：這個工具的骨架——`{parser 名: 吃字串吐可比較 dict 的函式}` + `len(set(...))>1` 判分歧——和 [Ch 17](./17-path-normalization.md) 比路徑正規化、[Ch 19](./19-request-smuggling-as-differential.md) 比 HTTP 框界，用的是**同一個模板**。差別只在「可比較結果」是什麼：這裡是 `{scheme,host,path}`，Ch 17 是 `normpath` 結果，Ch 19 是 `trailing_len`。你寫完這個練習，等於同時寫好了一個能套到任何格式的差分測試模板——這就是 final project 要把它一般化成「Confusion 差分引擎」的底氣。

具體說，把 `urldiff` 的三個可替換零件抽出來看：**(1) parser 集合**（一組「吃輸入吐可比較結果」的函式）、**(2) 比較粒度**（要比哪些欄位、用什麼當 distinct 的 key）、**(3) 報告與 gate**（文字/JSON、exit code）。這三個零件換掉 (1) 和 (2)，同一個骨架立刻變成 XML 差分器（Part 4）或 mXSS 差分 harness（Part 5）。final project 做的就是把這三個零件做成明確的介面，讓你不用為每個格式重寫骨架。所以這個練習別只當成「寫一個 URL 工具」，要當成「寫一次差分器、理解它的三個可替換零件」。

## 延伸挑戰（加分）

這些挑戰大致由易到難、也由「單純偵測」往「對準信任邊界」推進。做完核心工具後，挑一兩個最貼近你實際工作的做，比全做完更有收穫。

- **挑戰零（暖身）**：把 `path` 欄位的比對關掉、只比 `host`，看報告少了哪些分歧列——體會「比較粒度」怎麼決定你看到多少訊號，太粗會漏、太細會吵。
- **挑戰一（多方差分）**：加入第三個 parser（Python 的 `yarl` 或 `urllib3.util.parse_url`，或 Go 的 `net/url` 經 subprocess）湊成三方。把報告從「是否分歧」升級成「分群：誰和誰站一邊」——這正是 final project（[Confusion 差分引擎](./final-project-confusion-differ-engine.md)）要的能力。對 `http://example.com#@evil/` 這類向量，看看分裂線會不會落在不同的 parser 上。
  做這條時你會第一次感受到「分群比布林有訊息」：兩方差分只能說「不一樣」，三方以上才能說「誰和誰站一邊」，而分裂線往往直接指向可利用的那一刀（[Ch 3](./03-parser-differential-theory.md) 的多方差分）。
- **挑戰二（接上信任邊界）**：讓工具除了標分歧，還能讀一份「host 白名單」，對每個向量判斷「這個分歧會不會造成白名單繞過」（例如 urllib 判的 host 在白名單、whatwg 判的不在，或反之）。這把「有分歧」升級成「有可利用的分歧」——對準信任邊界的那一步。
- **挑戰三（pytest + CI）**：把 `urldiff` 包成 pytest 測試，對內建向量斷言預期的分歧欄位（參考上表）；再寫一個「反向測試」——故意把其中一個 parser 換成另一套，確認工具能偵測到新的分歧。把它掛進 GitHub Actions，讓每次 PR 都跑。
- **挑戰四（fuzz 向量）**：接一個簡單的 URL 變異器（隨機插入 `\`、`@`、`%2f`、控制字元），自動產生大量向量餵進 urldiff，triage 出新的分歧樣態——這是通往 [Ch 37](./37-fuzzing-parser-differentials.md) 的橋。注意 fuzz 會讓分歧爆量，你需要「分歧指紋」（例如「哪些欄位分歧 + 哪個 parser 孤立」）來把相似的分歧歸類，才不會被淹沒——這個 triage 的設計本身就是一門功夫。
- **挑戰五（port 與 userinfo）**：目前只比 `scheme/host/path`，加上 `port` 和 `username`/`password`（userinfo）欄位。`@` 的切法、`:port` 的解讀在兩套 parser 下也會分歧，而 userinfo 常被用在開放重導的偽裝上。
- **挑戰七（雙重編碼）**：加入 `%252f`（`%25`=`%`，解一次變 `%2f`、再解一次變 `/`）之類的雙重編碼向量，觀察各 parser 解碼幾次——這是 [Ch 20](./20-proxy-path-confusion.md) 踩雷第 8 條在 URL 層的對應，也是鏈路解碼次數不一致的經典來源。
- **挑戰六（報告可讀性）**：給文字報告加上「分裂線」摘要——對多方差分，一眼標出「這條向量把 whatwg 孤立出來」或「2:1，urllib+yarl vs whatwg」。這會讓報告從「有分歧」進化成「分歧長什麼樣」，對 triage 幫助極大。

## 實作時幾個會咬人的細節

- **`urlsplit` 的 `hostname` 會小寫化、但不解 IP 進制**：所以 `2130706433` 在 urllib 下就是字串 `2130706433`，不會變 IP——這正是分歧來源，別「幫」它轉。保持 parser 原汁原味才是對的。
- **空字串與 `None` 要分清**：`http:/x` 在 urllib 下 host 是 `None`，而某些向量可能給出空字串 `''`。報告與 distinct 判斷要能區分這三種狀態（有值 / 空字串 / None），否則「host=None（拒絕）」和「host=''（怪東西）」會被混為一談。
- **node 不在 PATH 或版本太舊**：`parse_whatwg_batch` 要對 `subprocess` 失敗、node 不存在有合理的降級（例如印一個清楚的錯誤而非安靜地把所有向量當 `noparse`），否則工具會「看起來跑了、其實 WHATWG 那側全掛」，給你假的「不分歧」。
- **向量檔的編碼**：讀向量檔時 `open(..., encoding="utf-8")`，別讓系統預設編碼在讀取階段就把 IDNA 向量弄壞——編碼問題會在「讀檔」和「傳給 node」兩個地方各埋一顆雷。

## 把它變成回歸測試（pytest 骨架）

偵測工具自己也需要回歸測試——否則哪天你改壞了 parser 函式、它靜靜地不再報分歧，你卻以為一切安好。把「每個向量預期的分歧欄位」寫死成斷言：

```python
# test_urldiff.py
import urldiff

EXPECTED = {   # 向量 -> 預期分歧的欄位集合
    "http://allow.example/": set(),                              # 不該分歧
    r"http://allow.example\@169.254.169.254/": {"host", "path"},
    "http://2130706433/": {"host"},
    "http://0xc0.0xa8.0.1/": {"host"},
}

def test_expected_diffs():
    urls = list(EXPECTED)
    ur = [urldiff.parse_urllib(u) for u in urls]
    wh = urldiff.parse_whatwg_batch(urls)
    for u, a, b in zip(urls, ur, wh):
        fd = urldiff.diff_fields({"urllib": a, "whatwg": b})
        got = {f for f in urldiff.FIELDS if fd[f][0]}
        assert got == EXPECTED[u], f"{u!r}: 預期 {EXPECTED[u]}, 實得 {got}"
```

（`EXPECTED` 的斷言值已對照參考解答實測過：`http://allow.example/` 不分歧、backslash 那條分歧欄位是 `{host, path}`、兩條 IP 向量是 `{host}`——你的工具若與此不符，先檢查是不是 parser 函式或 distinct 判斷寫錯了。）

這個測試有兩個價值：一是**防止工具退化**（parser 函式被改壞會立刻紅燈）；二是**把你對攻擊面的理解寫成可執行的文件**——`EXPECTED` 這張表就是「我知道這些向量在這兩個 parser 下會這樣分歧」的正式記錄，新人讀它就懂你系統的 URL 攻擊面。挑戰三要你把它掛進 CI，等於讓這份理解每次提交都被重新驗證一次。

## 自我檢核

- [ ] 能用 subprocess 把「另一個 runtime 的 parser」接進差分器，並說明為什麼差分器不在乎 parser 在哪個語言
- [ ] 知道跨 runtime 傳非 ASCII 向量時為什麼必須明確 UTF-8，不然會誤判「不分歧」
- [ ] 工具能正確標出 host/scheme/path 分歧、輸出文字與 JSON 報告、以 exit code 接 CI
- [ ] 能說出自己的實作和參考解答的差異（例如你用了幾個 parser、怎麼管理向量），並解釋各自取捨
- [ ] 理解這個工具為什麼是「偵測」而非「攻擊」——它量的是你系統兩個 parser 的分歧，不需要預知 payload
- [ ] 知道為什麼不能用 regex 充當 parser，以及「比的兩個 parser 都得是真實系統會用的實作」這個前提
- [ ] 能把工具包成 pytest 回歸測試，解釋「偵測工具自己也需要回歸測試」的理由
- [ ] 想清楚你的 CI gate 要「任何分歧即紅燈」還是「只對新分歧告警」，並能說出各自適用的情境

最後一個提醒：這個練習的產出不是「一個跑過的腳本」，而是「一個你願意放進 CI、而且會持續餵它新向量的工具」。前者做完就忘，後者會在未來某次 parser 升級時替你擋下一個你根本沒想到的 SSRF——那一刻，你才真正體會到把分歧固化成偵測的價值。

做完這個偵測工具，你已經把 Part 3 的差分心法變成了一件會持續工作的東西。下一個 Part 我們把同一把尺對準**標記語言與序列化**——XML 的 entity/DTD、XML 簽章、SAML 的 parser differential，以及 JSON/YAML 的解析差異。那裡的分歧藏得更深，但你用的還是這一套。

→ [Ch 21 XML 解析深淵：entity、DTD、XXE](./21-xml-parsing-abyss.md)

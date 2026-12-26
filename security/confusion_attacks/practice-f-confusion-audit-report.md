# 練習 F — confusion 審計與報告

> **目標**：把 Part 7 學到的東西拼成一次完整的實戰——對一個你有授權的專案（教材用一個小型自架範例）做「confusion 面向」的審計，用 [Ch 36](./36-systematic-differential-testing.md) 的差分工具把靜態撈到的可疑點證成真分歧，最後產出一份結構化審計報告（範圍／方法／發現／影響評估／修補建議／偵測規則）。完成後你驗證了「從讀碼找樣態 → 差分證分歧 → 寫成能推動修復的報告」這條完整鏈路。

## 背景與動機

前面六章都在教單項技能：[Ch 36](./36-systematic-differential-testing.md) 的差分框架、[Ch 37](./37-fuzzing-parser-differentials.md) 的 fuzzing、[Ch 38](./38-confusion-in-code-audit.md) 的靜態樣態、[Ch 39](./39-defense-strict-parsing.md) 的防禦原則、[Ch 40](./40-disclosure-impact.md) 的影響敘事。但真實的安全審計不是單項技能，是把它們串成一條流水線：讀碼找可疑樣態 → 用差分工具證明真的分歧 → 評估影響 → 寫成讓人願意修的報告。

這個練習模擬你被委託審計一個小服務的「confusion 面向」——不是全面滲透，而是專門看「有沒有兩個元件對同一份輸入理解不一致」這一類結構性風險。這是資安顧問、紅隊、甚至認真的 code reviewer 真實會接到的任務。產出不是「我打穿了」，而是一份結構化、有實證、可執行的報告。

> **授權與邊界**：本練習的審計對象是**你自己架的範例**（下方提供）。對真實開源專案做審計前，務必確認其授權政策（多數開源專案歡迎 security report，但要走它的 security.txt／SECURITY.md 管道）。**未授權掃描或測試他人線上服務在多數國家是刑事犯罪**（本課 README 的邊界）。本練習全程只碰自架程式。

## 任務規格

| 項目 | 要求 |
|---|---|
| 審計對象 | 一個小型自架專案（教材用下方 `sample_app`，含刻意埋入的 confusion 樣態；你也可換成自己有授權的小專案） |
| 審計範圍 | 只看「confusion 面向」：多 parser 讀同一輸入、驗證/轉換順序、normalize 錯位；不要求全面審計 |
| 必用工具 | [Ch 38](./38-confusion-in-code-audit.md) 的 grep/樣態掃描 + [Ch 36](./36-systematic-differential-testing.md) 的差分框架（證分歧） |
| 證據標準 | 每個「發現」都要有 differ 跑出的**真實輸出**；只有「可疑」沒有實證的，標為「候選，未證實」 |
| 誠實要求 | 明確區分「已證實可利用」「結構性候選（未證實）」「無害」；不誇大（[Ch 40](./40-disclosure-impact.md)） |
| 報告結構 | 範圍 / 方法 / 發現（含證據）/ 影響評估（四層敘事）/ 修補建議（對應 [Ch 39](./39-defense-strict-parsing.md) 原則）/ 偵測規則（可放 CI） |
| 篇幅 | 報告本體 1–2 頁即可；重點是結構完整、每項有實證，不是長 |

審計對象 `sample_app`（兩檔，刻意各埋樣態；照抄即可）：

```python
# sample_app/avatar.py
import requests
from urllib.parse import urlsplit
ALLOW = {"cdn.example.com", "img.example.com"}

def fetch_avatar(url):
    host = urlsplit(url).hostname            # 驗證用 urllib
    if host not in ALLOW:
        raise ValueError("host not allowed")
    return requests.get(url, timeout=3).content   # 連線用 HTTP client（另一套 URL 處理）

def load_upload(user_path):
    # 服務端把使用者給的相對路徑接到上傳目錄下讀檔
    import os
    base = "/srv/uploads"
    return os.path.join(base, user_path)     # 沒有對 user_path 做任何路徑語意正規化
```

```javascript
// sample_app/upload.js
function render(userHtml) {
  const clean = DOMPurify.sanitize(userHtml);
  document.getElementById('out').innerHTML = clean;   // sanitize 輸出被 innerHTML 再解析
}
```

## 期望輸出範例

一個「發現」條目在報告裡長這樣（這是你要產出的格式，不是答案）：

```
發現 F-1：fetch_avatar 的 URL 雙重解析（SSRF 候選）
  嚴重性：High（結構性，已證實分歧）
  樣態：多 parser 讀同一輸入（Ch38 樣態 1）
  證據（differ 真實輸出）：
    'http://169.254.169.254\@cdn.example.com/avatar.png'
      驗證host='cdn.example.com'(放行)  連線host='169.254.169.254'  ⚠繞過
  影響：驗證通過（白名單內），實際連線到 metadata IP → SSRF
  修補：single source of truth（Ch39 原則1）——用解析結果重建 URL 再連線
  偵測：CI 差分規則，監控 urllib 與連線端對同一 URL 的 host 是否分歧
```

```
發現 F-x：（無害範例，也要寫，證明你刷掉了假陽性）
  'http://cdn.example.com/avatar.png' → 兩端 host 一致 → 非分歧，無風險
```

## 如果你卡住了

1. **不知道從哪下手**：先跑 [Ch 38](./38-confusion-in-code-audit.md) 的三組 grep，把「解析/轉換/驗證」的出現點撈出來。grep 撈到的每一行，問一句「同一個變數是不是也流向另一個會解析它的函式？」
2. **撈到可疑點但不知道算不算洞**：把那兩個解析行為抽成兩個函式，餵進 [Ch 36](./36-systematic-differential-testing.md) 的 `differential()`，用含 `\`、`@`、`..` 的輸入試。分歧且跨信任邊界才是發現；分歧但碰不到信任邊界，標「無害」。
3. **differ 報分歧但方向不對（驗證端看到危險值、被擋下）**：回 [Ch 3](./03-parser-differential-theory.md)「分歧有方向性」——構造輸入讓**驗證端看到安全值、執行端看到危險值**。`http://危險\@安全/` 和 `http://安全\@危險/` 方向相反。
4. **報告不知道怎麼評嚴重性**：用 [Ch 40](./40-disclosure-impact.md) 的四層敘事（前提/分歧/信任邊界/後果）先把影響講清楚，嚴重性自然浮現。講不出第 3、4 層的，多半是「候選未證實」。
5. **路徑那條想不清楚**：`os.path.join(base, user_path)` 若 `user_path` 含 `../` 或絕對路徑會怎樣？用差分比「服務端驗證用的路徑語意」和「OS 實際解析的語意」。

## 實作步驟建議

### Step 1：定範圍與方法（輸出：報告的前兩節）
寫清楚你審計哪些檔、只看 confusion 面向、用哪些工具、證據標準是什麼。範圍寫窄比寫寬好——誠實的「我只看了這三個函式」勝過含糊的「全面審計」。

### Step 2：靜態掃描撈候選（輸出：一張「可疑點」清單）
對 `sample_app` 跑 [Ch 38](./38-confusion-in-code-audit.md) 的 grep 樣態，列出每個解析/轉換/驗證的出現點，標注它屬於哪種樣態、同一變數是否流向第二個解析器。

### Step 3：差分證分歧（輸出：每個候選的 differ 真實輸出）
把每個候選的「兩個解析行為」接進 [Ch 36](./36-systematic-differential-testing.md) 的框架，跑出真實輸出。分歧且跨信任邊界 → 升級成「發現」；分歧但無害 → 記為「已刷掉的假陽性」；證不出分歧 → 記為「候選，未證實」。

### Step 4：評估影響（輸出：每個發現的四層敘事 + 嚴重性）
對每個發現套 [Ch 40](./40-disclosure-impact.md) 四層：前提條件、分歧本身、跨越的信任邊界、最終後果。據此定嚴重性，並誠實標限制。

### Step 5：修補建議 + 偵測規則（輸出：報告最後兩節）
每個發現對應 [Ch 39](./39-defense-strict-parsing.md) 的哪條防禦原則、具體怎麼改；再給一條可放 CI 的差分偵測規則（[Ch 36](./36-systematic-differential-testing.md)）。審計報告的價值不只在「找到什麼」，更在「怎麼修 + 怎麼確保不復發」。

## 完整參考解答

**自己先走完五步再看！** 審計能力是練出來的，偷看等於沒練。

<details>
<summary>點開參考審計報告與支撐工具</summary>

### 支撐工具：audit_sample.py（把靜態候選接差分工具證分歧）

```python
# -*- coding: utf-8 -*-
import sys, io, posixpath, ntpath
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from urllib.parse import urlsplit
from confusion_differ import run_parsers, partition, WhatwgHost   # Ch36 框架

whatwg = WhatwgHost("url_host.js")

# 發現 1：fetch_avatar —— 驗證用 urllib、連線用容錯 client（以 WHATWG 為代表 oracle）
print("=== 發現 1：fetch_avatar 的 URL 雙解析（SSRF 候選）===")
parsers = {"urllib(驗證)": lambda u: urlsplit(u).hostname or "<none>",
           "WHATWG(連線端代表)": whatwg}
ALLOW = {"cdn.example.com", "img.example.com"}
for u in [r"http://169.254.169.254\@cdn.example.com/avatar.png",
          "http://cdn.example.com/avatar.png"]:
    res = run_parsers(u, parsers)
    vh = res["urllib(驗證)"][1]; eh = res["WHATWG(連線端代表)"][1]
    verdict = "放行" if vh in ALLOW else "擋下"
    print(f"  {u!r}")
    print(f"    驗證host={vh!r}({verdict})  連線host={eh!r}  "
          f"{'⚠繞過' if verdict=='放行' and eh not in ALLOW else 'ok'}")

# 發現 2：load_upload 的路徑 —— 服務端驗證語意 vs OS 實際語意（跨 OS 示範）
print("\n=== 發現 2：路徑正規化的跨 OS 語意分歧 ===")
pparsers = {"POSIX段": lambda p: tuple(posixpath.normpath(p).split("/")),
            "Windows段": lambda p: tuple(ntpath.normpath(p).replace("/", "\\").split("\\"))}
for p in [r"uploads\..\..\etc\passwd", "uploads/avatar.png"]:
    res = run_parsers(p, pparsers); groups = partition(res)
    print(f"  {p!r}")
    for k, v in res.items():
        print(f"    {k:<10} {v[1]}")
    print(f"    分裂: {[set(g) for g in groups]} => "
          f"{'⚠結構分歧' if len(groups)>1 else '一致'}")
whatwg.close()
```

這支工具的真實輸出（CP950 主機實測）：

```text
=== 發現 1：fetch_avatar 的 URL 雙解析（SSRF 候選）===
  'http://169.254.169.254\\@cdn.example.com/avatar.png'
    驗證host='cdn.example.com'(放行)  連線host='169.254.169.254'  ⚠繞過
  'http://cdn.example.com/avatar.png'
    驗證host='cdn.example.com'(放行)  連線host='cdn.example.com'  ok

=== 發現 2：路徑正規化的跨 OS 語意分歧 ===
  'uploads\\..\\..\\etc\\passwd'
    POSIX段     ('uploads\\..\\..\\etc\\passwd',)
    Windows段   ('..', 'etc', 'passwd')
    分裂: [{'POSIX段'}, {'Windows段'}] => ⚠結構分歧
  'uploads/avatar.png'
    POSIX段     ('uploads', 'avatar.png')
    Windows段   ('uploads', 'avatar.png')
    分裂: [{'POSIX段', 'Windows段'}] => 一致
```

---

### 審計報告：sample_app 的 confusion 面向審計

**1. 範圍（Scope）**

本次審計限定「confusion／parser-differential 面向」，對象為自架 `sample_app`，檔案 `avatar.py`、`upload.js`。審計目標：找出「同一份輸入被兩個元件理解不一致」的結構性風險。**不涵蓋**：記憶體安全、認證授權邏輯、依賴套件 CVE、全面注入面。環境：Python 3.13 + Node.js，CP950 主機。

**2. 方法（Methodology）**

(a) 以 [Ch 38](./38-confusion-in-code-audit.md) 的三組 grep 樣態掃描，撈出所有解析/轉換/驗證的出現點；(b) 對每個候選，把兩個解析行為接入 [Ch 36](./36-systematic-differential-testing.md) 的差分框架，跑出真實輸出；(c) 分歧且跨信任邊界者升級為「發現」，分歧但無害者記為刷掉的假陽性，證不出分歧者記為「候選未證實」；(d) 對每個發現套 [Ch 40](./40-disclosure-impact.md) 四層影響敘事。**證據標準**：所有「已證實」發現附 differ 真實輸出。

**3. 發現（Findings）**

**F-1　fetch_avatar 的 URL 雙重解析 → SSRF（嚴重性：High，已證實分歧）**
- 樣態：多 parser 讀同一輸入（[Ch 38](./38-confusion-in-code-audit.md) 樣態 1）。驗證用 `urlsplit(url).hostname`，連線用 HTTP client 對同一 `url` 字串再解析。
- 證據：見上方 differ 輸出。`http://169.254.169.254\@cdn.example.com/avatar.png` 使驗證端 host=`cdn.example.com`（白名單內，放行），而連線端（以 WHATWG 為代表 oracle）host=`169.254.169.254`。
- 限制（誠實聲明）：連線端以 WHATWG `URL` 作代表 oracle；`requests`／`urllib3` 的實際解析行為需在目標環境以相同 payload 再確認（**此環節未對 requests 實測，標理論預期**；審計建議附「請在真實 client 上複現」）。分歧方向已確認為可利用方向（驗證安全、連線危險）。

**F-2　load_upload 的路徑語意分歧 → 可能路徑逃逸（嚴重性：Medium，結構性候選）**
- 樣態：normalize 缺失 + 跨語意（[Ch 38](./38-confusion-in-code-audit.md) 樣態 3 的變體）。`os.path.join(base, user_path)` 未對 `user_path` 做任何路徑語意正規化與驗證。
- 證據：見上方 differ 輸出。同一個 `uploads\..\..\etc\passwd`，POSIX 視為單一檔名（不逃逸），Windows 語意視為 `..\etc\passwd`（逃逸）。若驗證（若有）以 POSIX 語意判安全、而某層（Windows 部署、SMB、前端 JS path lib）以 `\` 為分隔符，即逃逸。
- 限制（誠實聲明）：本函式目前**無任何驗證**，所以「跨 OS 繞過」是假設有驗證時的風險；當前更直接的問題是 `user_path` 含 `../`（POSIX 下）或絕對路徑即可逃逸。列為「結構性候選」是因為最嚴重的跨 OS 情境依部署而定，未在單一環境證實端到端可利用（[Ch 3](./03-parser-differential-theory.md)：分歧是候選，不是漏洞）。

**F-3　render 的 sanitize → innerHTML 再解析 → mXSS（嚴重性：候選，未證實）**
- 樣態：先淨化後轉換（[Ch 38](./38-confusion-in-code-audit.md) 樣態 2）。`DOMPurify.sanitize` 的輸出字串被 `innerHTML` 再解析一次。
- 證據：本次未架設真實瀏覽器 + DOMPurify 環境，**未實測**。此為靜態樣態命中，需用 [練習 E](./practice-e-mxss-differ-harness.md) 的 mXSS 差分 harness（真實瀏覽器 oracle）證實。列為「候選，未證實」。
- 說明：誠實標「未證實」比硬湊一個未驗證的 PoC 更有價值——它明確告訴委託方「這裡要用瀏覽器 oracle 進一步驗」。

**已刷掉的假陽性**：`http://cdn.example.com/avatar.png` 兩端 host 一致（見 differ 輸出），非分歧；`uploads/avatar.png` 的 POSIX/Windows 段一致，非分歧。列出它們以證明審計刷過假陽性、非只報可疑。

**4. 影響評估（四層敘事，以 F-1 為例）**
- 前提：預設組態，攻擊者可控制 `avatar_url`（如使用者設定頭像）。
- 分歧：含 `\` 的 URL 使驗證 parser 看到白名單內 host、連線 parser 連到攻擊者指定 host（附 differ 兩行輸出）。
- 信任邊界：繞過 SSRF 白名單——這是本服務唯一的對外連線控制。
- 後果：可令服務對內部地址（如雲端 metadata `169.254.169.254`）發起請求，進而可能取得 IAM 憑證、橫向移動。CVSS 初評 `AV:N/AC:H/PR:L/UI:N/S:C/C:H/I:L/A:N`（Scope:Changed 因跨元件；AC:H 因需特定 payload 形狀，但組態符合即穩定觸發）。

**5. 修補建議（對應 [Ch 39](./39-defense-strict-parsing.md) 原則）**
- F-1：**原則 1（single source of truth）**——`urlsplit` 解析一次，用解析結果**重建**無歧義 URL（`f"{scheme}://{host}{path}"`）再交給 client，執行端不得重新解析原始字串。輔以**原則 2**：含 `\`、控制字元的 URL 直接 fail closed。
- F-2：**原則 3 + 5**——指定一套權威路徑語意（伺服器用 `posixpath`），normalize 後驗證「正規化結果不含 `..` 段、且落在 base 下」，並用 `os.path.realpath` 確認最終路徑仍在 `base` 之內。
- F-3：**原則 1**——不要信任「sanitize 後的字串」，改用 sanitizer 回傳的 DOM 節點直接掛載（或確保 sanitizer 與渲染用同一解析器），避免 serialize→re-parse 的不動點被打破（[Ch 28](./28-mutation-xss.md)）。

**6. 偵測規則（可放 CI，[Ch 36](./36-systematic-differential-testing.md)）**
- 差分 CI：對 `avatar_url` 的驗證 parser 與連線 client，用一組含 `\@`、`#@`、`0x` host 的向量跑 `differential()`，host 分歧即 fail（baseline 收錄已知可接受者）。
- 靜態 CI：[Ch 38](./38-confusion-in-code-audit.md) 的 Semgrep 規則 `url-parsed-by-two-impls`，PR 階段攔「同一 URL 變數餵進兩個解析/連線函式」。
- 日誌告警（[blue_team_dfir](../blue_team_dfir/README.md)）：記錄驗證 host 與實際連線 host，兩者不一致即告警。

**報告結論**：F-1 為已證實的結構性高風險，建議優先修（原則 1）。F-2、F-3 為結構性候選/未證實，建議補上對應環境的 oracle（真實 client／真實瀏覽器）進一步驗證後定級。

**解答說明**：這份報告的價值不在「找到三個洞」，在**三種誠實分級**——F-1 已證實（附實證）、F-2 結構候選（說清未證實的原因與前提）、F-3 未實測（明說要用什麼 oracle 才能證）。[Ch 40](./40-disclosure-impact.md) 反覆強調誠實標限制增加可信度；一份把「候選」誇成「已證實」的報告，會在委託方複現失敗時失去全部信任。同樣重要的是列出刷掉的假陽性——它證明你的審計有鑑別力，不是看到解析函式就喊洞（[Ch 4](./04-attacker-mental-model.md) 刷無害轉換點的肌肉）。

</details>

## 測試用例

| 輸入 / 情境 | 預期分類 | 說明 |
|---|---|---|
| `http://169.254.169.254\@cdn.example.com/` 進 fetch_avatar | 已證實發現（High） | 驗證放行、連線到別臺，附 differ 輸出 |
| `http://cdn.example.com/avatar.png` 進 fetch_avatar | 假陽性（無害） | 兩端一致，必須列出以證明刷過 |
| `uploads\..\..\etc\passwd` 進 load_upload | 結構候選（Medium） | POSIX/Windows 段分歧，端到端依部署 |
| `render` 的 sanitize→innerHTML | 候選未證實 | 需瀏覽器 oracle（練習 E），誠實標未實測 |
| 任一「只找到一個 parser、無第二解析」的點 | 非發現 | 無空間錯位，不報 |

## 延伸挑戰（加分）

- **挑戰一**：把 F-3 真的用 [練習 E](./practice-e-mxss-differ-harness.md) 的 mXSS 差分 harness（真實瀏覽器 + DOMPurify）證實或證偽，把它從「候選」升級成「已證實」或「已排除」。
- **挑戰二**：把本練習的審計流程寫成一個半自動腳本——吃一個 repo 路徑，跑 grep 樣態 + 對撈到的 URL/路徑候選自動跑差分，吐出「待人工確認的候選清單」。這是 [final](./final-project-confusion-differ-engine.md) 的前身。
- **挑戰三**：換一個你有授權的真實小型開源專案（走它的 SECURITY.md 管道），對它做同樣的 confusion 面向審計。體會真實專案的 parser 比玩具多、資料流比玩具長，以及「選對揭露對象」（[Ch 40](./40-disclosure-impact.md)）的實戰。

## 自我檢核

- [ ] 能把「讀碼找樣態 → 差分證分歧 → 寫報告」串成一條完整流水線，而非孤立技能。
- [ ] 每個「已證實」發現都附得出 differ 的真實輸出，而非只憑直覺說「可疑」。
- [ ] 能誠實三分級（已證實／結構候選／未證實），並說清每級的證據狀態與限制。
- [ ] 報告裡列出了刷掉的假陽性，證明審計有鑑別力。
- [ ] 每個發現都對應得到 [Ch 39](./39-defense-strict-parsing.md) 的具體防禦原則與一條可放 CI 的偵測規則。
- [ ] 能解釋自己的報告和參考解答的差異，並說明各自取捨（例如你是否找到額外候選、分級是否更嚴）。

把單項技能串成一條完整的審計流水線之後，最後一步是把其中「差分證分歧」這個核心能力，從「針對單一專案手工接」升級成「一個通用、可重用、可放 CI 的引擎」——那就是 final project。

→ [Final Project：Confusion 差分引擎](./final-project-confusion-differ-engine.md)

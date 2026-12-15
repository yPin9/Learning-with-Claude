# Ch 10 — 供應鏈：lockfile、slopsquatting、OSV-Scanner、SBOM

> **目標**：把「agent 新增了一個依賴」當成一份需要驗證的輸入：會用一支只讀不裝的腳本確認套件存在、年齡與名稱可疑度；知道 lockfile 的版本與雜湊各自擋什麼；會用 OSV-Scanner、pip-audit 掃已知漏洞並讀懂它們的輸出與結束碼；會用 cyclonedx-py 產 SBOM；並且親眼看過這幾個工具對「不存在的套件」集體沉默的樣子。

> **環境**：osv-scanner 2.7.1（osv-scalibr 0.5.3）、pip-audit 2.10.1、cyclonedx-py 9.0.2（套件名 cyclonedx-bom）、uv 0.13.1、Python 3.13.16，macOS 26.6 arm64。所有輸出是 2026-12-09 實際跑的，只有 `lab/package-lock.json` 那一段（osv-scanner 與 `npm audit`，npm 11.20.0、Node 26.11.0）是 2026-12-15 對這份 lockfile 跑過 `npm audit fix` 之後重跑的；範例在 [`lab/ch10/`](./lab/ch10/)，`bash lab/ch10/run.sh` 可以重現。這章的工具都要連網（PyPI、osv.dev、deps.dev，`npm audit` 查 npm registry），**漏洞數量、套件年齡、最新版本每天都在變**，你重跑時數字不同是正常的；章節裡的數字是那一天的快照。本章**沒有安裝任何套件**：所有依賴清單只被讀取、查詢、掃描。

## 為什麼需要這個？

前三章的護欄（型別、linter、SAST）看的都是 agent 寫的那幾百行程式。但 agent 在 PR 裡加的一行 `requests==2.19.0` 或 `fastapi-money-helper`，帶進來的是別人寫的幾萬行，而且其中一部分在安裝當下就會執行（從 sdist 建置時跑的 build backend 與 `setup.py`），其餘在第一次 import 時執行。在依賴這件事上，agent 有三個人類比較少犯的毛病：

1. **它會發明套件名。** 模型從訓練資料學到「做 X 通常 import 某某」，但會拼出一個看起來合理、實際上不存在的名字。攻擊者把這些名字搶先註冊、放進惡意程式，就是 **slopsquatting**（AI slop + typosquatting）。Socket 2025 年 4 月的文章說這個詞由 PSF 的 Seth Larson 提出、經 Andrew Nesbitt 的貼文流傳開來。
2. **它的知識有截止日。** 訓練資料裡的範例常是舊版本。`requests==2.19.0` 是 2018 年的版本，照 2026-12-09 的 OSV 資料，它有五個已知漏洞。
3. **它會順手改依賴設定而沒人細看。** 一個「加匯出報表功能」的 PR 改了 `pyproject.toml` 的一行，reviewer 的注意力全在功能程式碼上。`tabsplit` 的 B11 就是這樣埋的：`report` extra 依賴一個 PyPI 上不存在的套件。

這三件事都不是「程式碼寫錯」，所以 Ch 7–9 的工具全部看不到。這一章的工具看的是**依賴的宣告與解析結果**。

> 已經熟悉 SBOM 格式與漏洞資料庫的讀者：[security/sbom](../../security/sbom/README.md) 這門課有完整的 CycloneDX 欄位拆解（[Ch 6](../../security/sbom/06-cyclonedx-deep-dive.md)）、CVE/NVD/OSV 生態（[Ch 14](../../security/sbom/14-vulnerability-databases.md)）、grype/trivy/osv-scanner 並排比較（[Ch 15](../../security/sbom/15-scanning-in-practice.md)）和 SLSA（[Ch 22](../../security/sbom/22-slsa-framework.md)）；[security/ai_security Ch 12](../../security/ai_security/12-supply-chain.md) 講模型檔（pickle、SafeTensors）的供應鏈與 pip-audit 入門。這裡不重講格式，焦點放在「agent 加依賴」這個入口，以及每個工具在這個入口上的盲點。

## 先建立直覺

把每個新依賴想成海關要過的一件貨。海關依序問五個問題，每個問題由不同的工具回答，而且**前一關沒過，後面的關卡給的「沒問題」沒有意義**：

```
 agent 的 PR：pyproject.toml / requirements.txt 多了一行
      │
      ▼
 ① 這個名字存在嗎？是你要的那個嗎？   ← 存在性檢查（本章的 check_deps.py）
      │   不存在 → 幻覺或打錯；存在但很新 / 名字很像熱門套件 → 可能是搶註
      ▼
 ② 解析到哪一版？位元組是哪一份？     ← lockfile（版本 + 雜湊）
      │   沒鎖 → 每次安裝可能不同；雜湊不符 → 拒絕安裝
      ▼
 ③ 這一版有已知漏洞嗎？               ← OSV-Scanner、pip-audit（查 OSV / PyPI 漏洞資料）
      │   注意：資料庫沒有紀錄 ≠ 安全；不存在的套件當然「沒有紀錄」
      ▼
 ④ 交得出完整清單嗎？                 ← SBOM（CycloneDX）
      │
      ▼
 ⑤ 這份東西是誰、在哪裡建出來的？     ← provenance / SLSA（Ch 43）
```

最常見的錯誤是只裝第 ③ 關：CI 跑 `osv-scanner` 綠燈，就以為依賴沒問題。下面會實測，第 ③ 關對第 ① 關的問題是**完全看不見**的。

## 套件幻覺有多常見

這個問題一篇常被引用的實證，是 Spracklen 等人的〈We Have a Package for You!〉（USENIX Security 2025，arXiv 2406.10279）。數字先講清楚條件：他們用 16 個 2023–2024 年的模型（GPT-3.5、GPT-4、GPT-4 Turbo、CodeLlama、DeepSeek Coder 等），以兩組 prompt 資料集產生 576,000 段 Python 與 JavaScript 程式，從生成程式裡的 `pip install` / `npm install` 指令，以及事後追問模型「跑這段程式／完成這個任務需要哪些套件」抽出套件名，再和 **2024-01-10** 的 PyPI、npm 套件總表比對；不在總表上就算幻覺。模型是單純生成程式碼，沒有搜尋或查詢套件庫的工具。

| 結果（論文原文） | 數字 |
|---|---|
| 推薦的套件總數 / 其中幻覺 | 約 2.23 百萬 / 440,445（19.7%） |
| 不重複的幻覺名稱 | 205,474 |
| 商業模型 vs 開源模型平均幻覺率 | 5.2% vs 21.7% |
| 最低的模型 | GPT-4 Turbo，3.59% |
| Python vs JavaScript | 15.8% vs 21.3% |
| 同一個 prompt 重問 10 次（抽 500 個） | 43% 的幻覺 10 次全部重現，39% 一次都沒重現；58% 重現超過一次 |
| 幻覺名稱和最接近的真套件，編輯距離 1–2 | 只有 13.4%（10,263 / 76,489）；48.6% 距離 ≥ 6 |
| Python 幻覺名稱剛好是 npm 上的真套件 | 8.7% |

三個數字對設計檢查最重要。第一，**幻覺會重現**：攻擊者可以反覆問同一個問題，收集穩定出現的假名去註冊，這讓 slopsquatting 成為可行的攻擊，而不只是偶發錯誤。第二，**只有 13.4% 的幻覺名稱和真套件差 1–2 個字元**，所以傳統 typosquatting 的「名字很像熱門套件」偵測抓不到大部分幻覺，一定要做存在性檢查。第三，8.7% 是跨語言混淆：模型在寫 Python 時給了一個 npm 套件名，這個名字在 PyPI 上可能空著，等人去搶。

這些數字**不能直接套到今天的 coding agent**：模型世代不同，而且 agent 通常能執行 `pip install` 並看到錯誤訊息、能搜尋網路。這反而帶來另一個風險：agent 遇到 `No matching distribution` 時可能換一個「看起來類似」的名字重試，或者在名字已經被搶註之後安裝成功、不再回報任何異常。論文也測了緩解：把熱門套件名加進 prompt（RAG）、讓模型自我檢查、微調，在 DeepSeek 上把幻覺率從 16.14% 降到 12.24%、13.04%、2.66%，但微調讓 pass@1 從 51.4% 掉到 25.3%。結論和本課一致：**不能靠產生端變乾淨，要在驗證端檢查**。

## 第一關：存在性檢查（只讀不裝）

PyPI 有一個公開的 JSON API：`GET https://pypi.org/pypi/<套件名>/json`，套件存在時回傳所有版本與每個檔案的上傳時間，不存在時回 404。這就夠做一支 CI 檢查了。`lab/ch10/check_deps.py` 讀 `pyproject.toml`（`dependencies`、`optional-dependencies`、`dependency-groups`、`build-system.requires`）或 `requirements.txt`，對每個名字查一次 API，**不安裝、不解析依賴樹**。

先看餵給它的輸入，一份手寫的「agent PR 新增的依賴」：

> **語法速讀（requirements.txt）**：pip 的依賴清單格式，一行一個需求。`名稱==版本` 釘死版本，`名稱>=版本` 是範圍，只寫名稱表示任何版本。`#` 之後是註解。名稱比對不分大小寫，`-`、`_`、`.` 視為相同（PEP 503 正規化）。

```
requests>=2.32
pydantic==9.0
jwt>=1.4
sklearn
reqeusts==2.32.3
fastapi-money-helper==0.3.1
```

核心邏輯在 `check()`：

> **語法速讀（Python）**：`Requirement(line)` 來自 `packaging` 函式庫（pip 本身用的解析器），把 `"pydantic==9.0"` 拆成名稱與版本範圍（`req.specifier`）；`specifier.contains(Version(v))` 判斷某個版本是否落在範圍內。`min(...)` 對 ISO 8601 時間字串取最早的一個（這種格式按字典序比較就等於按時間比較）。`[p for p in POPULAR if ...]` 是串列推導式（list comprehension）：從清單篩出符合條件的元素。

```python
def check(req: Requirement, min_age_days: int, downloads: bool) -> tuple[list[str], str]:
    name = canonicalize_name(req.name)
    data = get_json(f"https://pypi.org/pypi/{name}/json")
    if data is None:                                   # 404
        near = [p for p in POPULAR if 0 < levenshtein(name, p) <= 2]
        hint = f" (close to: {', '.join(near)})" if near else ""
        return ["MISSING"], f"404 on PyPI{hint}"
    releases = {v: files for v, files in data["releases"].items() if files}
    uploads = [f["upload_time_iso_8601"] for files in releases.values() for f in files]
    first = min(uploads) if uploads else None
    ...
    if req.specifier and not matching:
        flags.append("NO_MATCHING_VERSION")
    if age < min_age_days:
        flags.append("NEW")
    if len(releases) < 3:
        flags.append("FEW_RELEASES")
    ...
```

> **語法速讀（shell）**：輸出區塊裡 `$` 開頭的行是指令，其餘是輸出；`[exit=N]` 是 `run.sh` 印的結束碼。`python -I` 是隔離模式：不把目前目錄加進模組搜尋路徑、忽略 `PYTHON*` 環境變數，避免被同目錄的同名檔案劫持 import。`env 變數=值 指令` 只對這一次執行設定環境變數。

```
$ python -I check_deps.py agent_pr/requirements.txt
== requirements.txt
  requests      [OK] first upload 2011-02-14 (5777 d), 160 releases, latest 2.34.2, 9 match '>=2.32'
  pydantic      [NO_MATCHING_VERSION] first upload 2017-05-03 (3506 d), 212 releases, latest 2.14.4, 0 match '==9.0'
  jwt           [NEAR:pyjwt] first upload 2014-04-16 (4620 d), 18 releases, latest 1.4.0, 1 match '>=1.4'
  sklearn       [SUMMARY_WARNS] first upload 2015-07-15 (4165 d), 10 releases, latest 0.0.post12 | "deprecated sklearn package, use scikit-learn inste"
  reqeusts      [MISSING] 404 on PyPI (close to: requests)
  fastapi-money-helper [MISSING] 404 on PyPI
FAIL
[exit=2]
```

（為了排版，這裡刪掉了「來源區段」欄，以及 sklearn 以外各列結尾的套件摘要；完整輸出見 `run.sh` 第 1 節。）六行各示範一種情況：

- `requests`：正常。
- `pydantic==9.0`：套件存在，但**版本是幻覺**。只查名字的檢查會放過它；`pip install` 會失敗，所以它的風險是「agent 接著亂改版本號」，不是被搶註。
- `jwt`：**存在、而且不新**，但很可能不是你要的。常用的 JWT 函式庫是 PyJWT（`import jwt`），PyPI 上另外有一個名字就叫 `jwt` 的不同專案。agent 從 `import jwt` 反推套件名就會選錯。它被標 `NEAR:pyjwt` 純屬運氣：兩者剛好差兩個字元。
- `sklearn`：存在，摘要寫著「deprecated sklearn package, use scikit-learn instead」。這種「佔位套件」是 import 名和套件名不一致時的典型陷阱。
- `reqeusts`：打錯字，404。提示說它接近 `requests`。
- `fastapi-money-helper`：幻覺，404，而且**和任何熱門套件都不像**，正好是論文那 86.6% 的情況。

結束碼分三級：2 = 硬失敗（不存在、沒有符合的版本），1 = 只有警告、需要人看，0 = 通過。另外還有一個 3：

```
$ env https_proxy=http://127.0.0.1:9 python -I check_deps.py agent_pr/requirements.txt
  requests      [ERROR] lookup failed: <urlopen error [Errno 61] Connection refused>
  ...
ERROR (could not verify)
[exit=3]
```

這是刻意的 **fail closed**（失敗時關門）：網路斷了、PyPI 回 5xx，檢查器不能回 0。如果查詢失敗時印個警告就放行，CI 在 PyPI 當機那天就會讓所有東西通過——而那天正好沒人在看。

### 閾值是怎麼定的

這些門檻**沒有業界標準值**，以下是本課的選擇與理由，請依你的風險承受度調整：

| 門檻 | 本課的值 | 理由 |
|---|---|---|
| `NEW` | 首次上傳 < 90 天 | 讓「最近才註冊的名字」一定經過人看。uv 文件的依賴冷卻（cooldown）範例用的是 7 天、1 週、30 天這種量級，90 天是更保守的人工審查門檻，不是自動拒絕 |
| `FEW_RELEASES` | 有檔案的版本 < 3 | 剛被搶註的名字通常只有一個版本；這是經驗法則，誤報會落在新開的正當小套件上 |
| `NEAR` | 和熱門套件編輯距離 1–2 | 對齊 Spracklen 論文對「off-by-one」的定義（差 1–2 個字元） |
| 熱門清單 | 寫死 30 個 | 示意用。真實部署應該定期抓前幾千名的熱門套件清單 |

下載量呢？PyPI JSON API 的 `downloads` 欄位，官方文件寫明「always `-1` and should not be used」。腳本的 `--downloads` 選項改查 pypistats.org，但它有 IP 層級的限速（實測連查幾個就回 HTTP 429，所以腳本遇到錯誤時降級成 `n/a`），而且資料每天只更新一次，`run.sh` 把它放在選用的第 8 節。那次實測拿到的上月下載量：`jwt` 約 305 萬、已棄用的 `sklearn` 約 163 萬。**下載量高不代表是你要的套件**，更不代表安全；它能擋的只有「下載量接近零的新搶註」。

## 第三關對第一關是瞎的

先跳到第 ③ 關，因為這是本章最重要的實測：把不存在的套件丟給漏洞掃描器，會發生什麼事？

```
$ curl -s -X POST https://api.osv.dev/v1/query -d '{"package":{"name":"fastapi-money-helper","ecosystem":"PyPI"},"version":"0.3.1"}'
{}[exit=0]
$ pip-audit ... -r agent_pr/only-missing.txt --no-deps --disable-pip
...
No known vulnerabilities found
Name                 Skip Reason
-------------------- -----------------------------------------------------------------------------------
fastapi-money-helper Dependency not found on PyPI and could not be audited: fastapi-money-helper (0.3.1)
[exit=0]
$ pip-audit ... --strict -r agent_pr/only-missing.txt --no-deps --disable-pip
...
ERROR:pip_audit._cli:fastapi-money-helper: Dependency not found on PyPI and could not be audited: fastapi-money-helper (0.3.1)
[exit=1]
```

（指令裡的 `...` 是省略的 `--cache-dir` 等固定參數；輸出裡單獨一行的 `...` 是省略的兩行 WARNING，內容是建議改用帶雜湊的清單。）把三個工具的反應排在一起：

| 工具 | 遇到不存在的套件 | 結束碼 |
|---|---|---|
| OSV API | 回 `{}`，和「這一版沒有已知漏洞」**長得一模一樣** | — |
| pip-audit（預設） | 印「No known vulnerabilities found」，另外在 Skip Reason 表裡說查不到 | **0** |
| pip-audit `--strict` | 直接報錯 | 1 |
| osv-scanner（`requirements.txt` 裡有它） | 該套件**完全不出現在報告裡** | 只看其他套件的結果 |
| osv-scanner（專案裡只有 `pyproject.toml`） | `No package sources found` | 128；加 `--allow-no-lockfiles` 變 **0** |

漏洞資料庫回答的問題是「這個名字的這個版本，有沒有人回報過漏洞」。剛被搶註的惡意套件、還沒被搶註的幻覺名稱，答案都是「沒有」。CI 如果只看 pip-audit 的結束碼，`fastapi-money-helper` 會安靜通過；等它哪天被人註冊、你的 CI 又真的去安裝，那就是一次完整的 slopsquatting。這不是工具的 bug，是**問題問錯了層**：存在性要用第 ① 關的檢查。

## 第二關：lockfile 釘住版本與位元組

lockfile 解決兩件事：**選哪一版**（resolution 的結果）和**裝哪一份位元組**（雜湊）。uv 的 `uv.lock` 對每個套件記錄來源、版本，以及每個 sdist / wheel 檔案的 URL 與 SHA-256：

> **語法速讀（TOML）**：`name = "iniconfig"` 是鍵值對；`{ url = "...", hash = "..." }` 是行內表格（inline table），等同一個小物件；`[ ... ]` 是陣列。`uv.lock` 裡每個 `[[package]]`（雙層方括號 = 表格陣列的一個元素）是一個套件。

```toml
name = "iniconfig"
version = "2.3.1"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/.../iniconfig-2.3.1.tar.gz", hash = "sha256:67f4b9c5...878960", size = 21209, upload-time = "2026-10-06T22:48:38.076Z" }
wheels = [
    { url = "https://files.pythonhosted.org/.../iniconfig-2.3.1-py3-none-any.whl", hash = "sha256:9121e2c1...0d7a7", size = 7552, upload-time = "2026-10-06T22:48:36.959Z" },
]
```

雜湊在驗什麼？`lab/ch10/lock_hash_check.py` 把 lockfile 記錄的 wheel 下載到記憶體（不寫檔、不安裝），重算 SHA-256；`--tamper` 在比對前翻轉一個位元：

```
$ python -I lock_hash_check.py ../uv.lock iniconfig
iniconfig 2.3.1  iniconfig-2.3.1-py3-none-any.whl  (7552 bytes)
  lock   sha256:9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7
  actual sha256:9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7
  MATCH
[exit=0]
$ python -I lock_hash_check.py ../uv.lock iniconfig --tamper
iniconfig 2.3.1  iniconfig-2.3.1-py3-none-any.whl  (7552 bytes)
  lock   sha256:9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7
  actual sha256:ad8180696c68d3aeae89984ed38c1bad7a9e17a45f990a878253eefb2be50310
  MISMATCH: refuse to install
[exit=1]
```

這支腳本是**示範雜湊的語意**，不是 uv 本身的行為實測。安裝器那一側：pip 的 hash-checking mode（`--require-hashes`）會在下載後比對、不符就中止；uv 這邊，我們在文件（GitHub main 分支的 indexes 一節）只找到一句相關描述，而且是在講代理鏡像（proxy）上的檔案：`uv sync --frozen`「verifies the hash when one is present」；它是否適用於一般安裝、是否適用於本機的 0.13.1，我們沒有找到更直接的文件。本機沒有跑竄改後的 `uv sync`（那會改動課程共用的 venv），這一點**未實測**。npm 的 `package-lock.json` 是同一個概念，欄位叫 `integrity`，例如 `lab/package-lock.json` 裡 fast-check 那一筆是 `"sha512-V4Uc238r..."`。

雜湊擋的是「同一個版本號底下換了位元組」：鏡像站被竄改、傳輸中被改、套件庫被入侵後覆寫檔案。它**不擋**「lockfile 本身被改成指向惡意版本」：agent 如果連 lockfile 一起改，雜湊會跟著換成惡意檔案的雜湊，整份 lockfile 依然自洽。所以 lockfile 的 diff 要被 review，至少要被機器摘要成「新增了哪些套件」。

### 漂移：宣告和 lockfile 對不上

agent 最常做的是改了 `pyproject.toml` 卻沒重新產 lockfile（或反過來）。`uv lock --check` 只檢查、不寫入；在 `/tmp` 的副本刪掉一個依賴來模擬：

```
$ uv lock --check --offline
Resolved 153 packages in 13ms
[exit=0]
$ sed -i '' '/"syrupy",/d' pyproject.toml && uv lock --check --offline
Resolved 152 packages in 29ms
error: The lockfile at `uv.lock` needs to be updated, but `--check` was provided.

hint: To update the lockfile, run `uv lock`.
[exit=1]
```

（`--offline` 讓 uv 只用快取，確保這個檢查不連網；刪依賴不需要下載新東西，所以離線就能判斷。實際 `run.sh` 把 `sed` 和第二次檢查分成兩行。）uv 文件說 `uv lock --check` 等同其他指令的 `--locked`：lockfile 不是最新就報錯；`--frozen` 則是「不檢查、直接照 lockfile 裝」。**CI 該用 `--locked`**；`--frozen` 適合已經另外驗過 lockfile 的部署階段。

Python 生態從 PEP 751 開始有標準格式的 lockfile `pylock.toml`。uv 可以從既有的 `uv.lock` 匯出（`--frozen` 表示不重新解析），pip-audit 的 `--locked` 能直接稽核它：

```
$ uv export -q --frozen --format pylock.toml -o pylock.toml
$ pip-audit ... --locked .
No known vulnerabilities found
[exit=0]
```

## 底層機制：漏洞比對怎麼運作

OSV（Open Source Vulnerabilities）是一個漏洞格式（規格在 OpenSSF 的 `ossf/osv-schema`）和同名的資料庫 osv.dev（程式碼在 `google/osv.dev`），用「生態系 + 套件名 + 版本範圍」描述漏洞，不經過 NVD 那套 CPE 對映（為什麼這很重要，見 [security/sbom Ch 14](../../security/sbom/14-vulnerability-databases.md)）。一筆真實紀錄的骨架：

> **語法速讀（JSON）**：`{ "鍵": 值 }` 是物件，`[ ... ]` 是陣列，字串一律雙引號。OSV 紀錄裡 `ranges[].events` 是一串事件：`introduced` 表示從這版開始受影響，`fixed` 表示這版修好了；`type: "ECOSYSTEM"` 表示用該生態系自己的版本排序規則（PyPI 用 PEP 440）比較。

```json
{
 "id": "PYSEC-2020-96",
 "aliases": ["CVE-2020-1747", "GHSA-6757-jp84-gxfx"],
 "affected": [
  {
   "package": {"name": "pyyaml", "ecosystem": "PyPI", "purl": "pkg:pypi/pyyaml"},
   "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "5.1"}, {"fixed": "5.3.1"}]}]
  }
 ]
}
```

（`run.sh` 輸出是縮排展開的版本，這裡壓成較短的行。）掃描器做的事可以畫成一條管線：

```
 lockfile / requirements.txt / SBOM
        │  ① 抽取（extract）：檔名決定解析器；pyproject.toml 不在支援清單
        ▼
 [(PyPI, pyyaml, 5.3), (PyPI, requests, 2.19.0), ...]
        │  ② （osv-scanner 對 manifest）用 deps.dev 補上遞移依賴；--no-resolve 關掉
        ▼
 POST api.osv.dev/v1/querybatch     ← 每個 (生態系, 名稱, 版本) 問一次
        │  ③ OSV 端：版本是否落在某筆紀錄的 [introduced, fixed) 區間
        ▼
 依 aliases 分組（PYSEC-… 與 GHSA-… 是同一個洞）→ 表格、JSON、SARIF；有發現就 exit 1
```

三個會咬人的細節都從這張圖來。第 ① 步只認檔名：把清單取名 `pinned.txt`，osv-scanner 回 `could not determine extractor suitable to this file`（exit 127），要寫成 `-L requirements.txt:agent_pr/pinned.txt` 指定解析器；它也不讀 `pyproject.toml`（官方支援清單沒有它，實測 0 Extract calls）。第 ② 步只在**沒鎖死的清單**上才有差別，下一節實測。第 ③ 步的區間比對依賴「版本」準確：範圍寫法（`>=2.10`）沒有單一版本可比，工具只能猜。

## osv-scanner 與 pip-audit 實測

先掃課程自己的兩個 lockfile：

```
$ osv-scanner scan source -L ../uv.lock
...
Scanned lab/uv.lock file and found 152 packages
No issues found
[exit=0]
$ osv-scanner scan source -L ../package-lock.json
...
Scanned lab/package-lock.json file and found 839 packages
Total 2 packages affected by 5 known vulnerabilities (1 Critical, 2 High, 2 Medium, 0 Low, 0 Unknown) from 1 ecosystem.
| OSV URL                             | CVSS | ECOSYSTEM | PACKAGE           | VERSION | FIXED VERSION |
| https://osv.dev/GHSA-ghv9-86vm-4v8m | 9.2  | npm       | cross-spawn (dev) | 7.0.6   | 7.1.0         |
| https://osv.dev/GHSA-c859-jr93-m5j4 | 5.4  | npm       | minimatch (dev)   | 10.2.6  | 11.0.8        |
...
[exit=1]
```

（osv-scanner 每次都先印 `Starting filesystem walk` 與 `End status` 兩行進度訊息，本章一律以 `...` 省略；這張表只留每個套件一列，並省略表框與 SOURCE 欄。）這是真實發現：本課 `lab/node_modules` 的開發工具鏈遞移依賴到兩個有已知漏洞的版本（cross-spawn 3 個洞、minimatch 2 個）。它們全標 `(dev)`，是 promptfoo、Stryker 這些開發工具拉進來的；風險評估要看它們在不在執行路徑上（這是 VEX 與可達性分析的題目，見 [security/sbom](../../security/sbom/README.md) Ch 16、Ch 34）。這份 lockfile 其實已經修過一次，修掉什麼、留下什麼放在本節最後。

再來是「agent 從舊教學抄來」的手寫清單，`vuln/requirements.txt` 內容是 `requests==2.19.0`、`pyyaml==5.3`、`jinja2>=2.10`。同一份檔案用兩種模式掃：

```
$ osv-scanner scan source --no-resolve -L vuln/requirements.txt
...
Total 3 packages affected by 13 known vulnerabilities (2 Critical, 3 High, 8 Medium, 0 Low, 0 Unknown) from 1 ecosystem.
| https://osv.dev/PYSEC-2019-217      | 8.6  | PyPI      | jinja2   | 2.10    | 2.10.1        |
...
$ osv-scanner scan source -L vuln/requirements.txt
...
Total 5 packages affected by 22 known vulnerabilities (3 Critical, 8 High, 11 Medium, 0 Low, 0 Unknown) from 1 ecosystem.
| https://osv.dev/PYSEC-2020-96       | 9.8  | PyPI      | pyyaml   | 5.3.0     | 5.3.1         |
| https://osv.dev/PYSEC-2026-4320     | 9.1  | PyPI      | certifi  | 2026.7.22 | 2026.10.18    |
| https://osv.dev/PYSEC-2024-60       | 7.5  | PyPI      | idna     | 2.7.0     | 3.7           |
| https://osv.dev/PYSEC-2019-132      | 6.1  | PyPI      | urllib3  | 1.23.0    | 1.24.3        |
...
```

用 `--format json --all-packages` 看預設模式實際掃了什麼：

```
jinja2     3.1.6      0 records
pyyaml     5.3.0      4 records
requests   2.19.0     10 records
certifi    2026.7.22  2 records
chardet    3.0.4      0 records
idna       2.7.0      4 records
markupsafe 3.0.4      0 records
urllib3    1.23.0     24 records
```

（`records` 是 JSON 裡的條目數，同一個洞的 PYSEC 與 GHSA 各算一筆，所以是表格列數的兩倍。）兩種模式的差別整理如下：

- **`--no-resolve`：`jinja2>=2.10` 被當成 2.10**，也就是取範圍的下界，報了 6 個 jinja2 漏洞。沒有任何警告說「這是猜的」。
- **預設模式：做遞移解析**（`--data-source` 的預設值是 deps.dev），`jinja2` 解到 3.1.6（同一天 PyPI 的最新版，0 漏洞），而且補上 `requests 2.19.0` 的遞移依賴：`urllib3 1.23.0`（requests 2.19 限制 `urllib3<1.24`）一個就貢獻 12 個漏洞。
- **實測與文件不一致**：osv-scanner 文件的「Transitive dependency scanning」一節只說支援 Maven `pom.xml`，但 2.7.1 對 `requirements.txt` 確實做了遞移解析。
- **解析結果跟著資料來源走**：`certifi` 被解到 2026.7.22（2 筆紀錄），同一天 PyPI 上的最新版是 2026.11.20。改用 `--data-source native`（直接查 PyPI）重掃，certifi 變成 2026.11.20、0 筆紀錄，其他套件不變。同一份清單，換資料來源就少一個漏洞。
- **有上界的範圍直接被略過**：`vuln/ranged/requirements.txt` 只有一行 `jinja2>=2.10,<3`（2.x 全系列都有已知漏洞）。兩種模式都印 `Filtered 1 local/unscannable package/s from the scan.`、`No issues found`，**exit 0**。

結論：**沒有鎖死的清單，掃描結果取決於掃描器怎麼猜版本**，而兩種猜法都不一定是你部署的那一版。官方文件的建議是掃 lockfile，或至少掃 `pip freeze` 產生的完全釘死清單。

pip-audit 對同一份檔案的態度比較保守：

```
$ pip-audit ... -r vuln/requirements.txt --no-deps --disable-pip
...
ERROR:pip_audit._cli:requirement jinja2 is not pinned to an exact version: jinja2>=2.10 (...)
[exit=1]
$ pip-audit ... -r vuln/pinned.txt --no-deps --disable-pip
...
Found 14 known vulnerabilities in 2 packages
Name     Version ID              Fix Versions
-------- ------- --------------- ------------
requests 2.19.0  PYSEC-2018-28   2.20.0
requests 2.19.0  PYSEC-2018-28   2.20.0
...
pyyaml   5.3     PYSEC-2020-96   5.3.1
[exit=1]
```

`--no-deps --disable-pip` 是本章刻意的組合：pip-audit 處理 `-r` 時預設會建一個暫時 venv、用 pip 把清單**裝起來**再稽核；這兩個旗標讓它只查表、不安裝，代價是清單必須完全釘死，所以它拒絕 `jinja2>=2.10`，而不是像 `--no-resolve` 那樣默默取下界。「14 known vulnerabilities」要小心讀：每個 ID 都出現兩次，實際是 7 個不同的洞。PyPI 的 `/pypi/requests/2.19.0/json` 對 requests 回了 10 筆紀錄（每個洞的 PYSEC 和 GHSA 各一筆），pip-audit 印了 10 列。osv-scanner 的表格依 aliases 分組，同一份清單（轉成 SBOM 後）算出 7 個，兩者一致。**比較工具時要比去重後的漏洞，不要比列數。**

最後，不給檔案時 pip-audit 稽核**它自己所在的環境**：課程 venv 的 150 個套件，實測 `No known vulnerabilities found`，那次（快取是空的）花了約 23 秒，逐一查 PyPI；之後有快取會快很多，`run.sh` 會印出每次的實際秒數。

### 修過一次的 lockfile：`npm audit fix` 修掉什麼、留下什麼

本節開頭 `package-lock.json` 的掃描是**修過一次之後**的結果。2026-12-09 第一次掃這份 lockfile 時是 841 packages、4 個套件 10 個漏洞（1 Critical、3 High、6 Medium），多的是 `qs 6.15.1`（4 個）與 `ws 8.21.3`（1 個）。12-15 對它跑了一次 `npm audit fix`（**不帶 `--force`**）：`package.json` 與 11 個直接依賴的版本都沒變，lockfile 的 diff 是 +13／−68 行。把修補前的 lockfile 從 git 取出來在同一天重掃，仍是 4 個套件 10 個漏洞，所以下表的差異來自 lockfile，不是資料庫更新。表格之後是 npm 對剩下兩個套件的說法（`run.sh` 用 `--package-lock-only`，只讀 lockfile；這裡只留關鍵的幾行，省略處不另外標 `...`）：

| 套件 | 修補前 | 修補後 | 實際發生的事 |
|---|---|---|---|
| qs | 6.15.1（4 個洞）、另有兩份 6.17.1 | 一份 6.17.2 | 6.15.1 是被 `typed-rest-client` 2.3.1 寫死的（Stryker 的依賴）；npm 把它**降版**成 2.3.0（宣告 `qs ^6.14.1`），三份 qs 併成一份 |
| ws | 8.21.3（1 個洞）、另有 8.23.1 | 一份 8.23.1 | `engine.io-client` 6.6.8 宣告 `~8.21.0`；升到 6.6.9（`^8.23.0`）後併入既有的那一份 |
| cross-spawn | 7.0.6（3 個洞） | 沒變 | `@opencode-ai/sdk` 1.19.6（promptfoo 0.127.0 帶進來）把它寫死成 `7.0.6`；樹裡其他地方用的已經是 7.1.2 |
| minimatch | 10.2.6（2 個洞） | 沒變 | `@stryker-mutator/core` 10.1.1 宣告 `~10.2.4`，修好的版本在 11.x；樹裡其他地方用的已經是 11.0.12 |

```
$ npm audit --package-lock-only
cross-spawn  7.0.0 - 7.1.0
fix available via `npm audit fix --force`
Will install promptfoo@0.128.0, which is a breaking change
minimatch  7.0.0 - 11.0.7
No fix available
6 vulnerabilities (3 moderate, 3 critical)
[exit=1]
```

- **兩個工具數的不是同一種東西。** osv-scanner 的 5 是 5 筆 advisory；npm 的 6 是 6 個受影響的套件：cross-spawn、`@opencode-ai/sdk`、promptfoo 這條鏈，加上 minimatch、`@stryker-mutator/core`、`@stryker-mutator/vitest-runner` 這條鏈，背後是同樣那 5 筆。嚴重度也不同：osv-scanner 依每筆的 CVSS 分成 1 Critical、2 High、2 Medium，npm 報的是 3 critical、3 moderate，也就是整條鏈都跟著鏈上最嚴重的那一筆走。
- **「有修補版」不等於「你修得掉」。** osv-scanner 的完整輸出有一行 `5 vulnerabilities can be fixed.`，FIXED VERSION 欄也都有值，但那些版本落在上層套件宣告的範圍之外。不帶 `--force` 的 `npm audit fix` 只在既有範圍內重新解析，所以修得掉 qs 與 ws、修不掉這兩個。npm 對 minimatch 說 `No fix available`，它列的受影響範圍是 `@stryker-mutator/core >=6.4.2`，意思是上層沒有可換的版本，不是 minimatch 沒修。`--force` 則是拿另一種風險來換：它會把 promptfoo 升到 0.128.0，Ch 37 的輸出就得全部重跑；本課沒有這樣做。剩下的路是等上層套件發新版，或在 `package.json` 用 `overrides` 強制指定遞移依賴的版本（本課**未實測**）。agent 看到掃描紅燈時，最省事的動作正是 `--force`；連「修補」都可能是降版（上表的 typed-rest-client）。所以修補 PR 的 lockfile diff 一樣要有人看。

## SBOM：把清單交出去

SBOM（Software Bill of Materials，軟體物料清單）是「這份軟體由哪些元件組成」的機器可讀清單；CycloneDX 是 OWASP 主導的格式，目前版本 1.7，標準化為 ECMA-424。格式細節見 [security/sbom Ch 6](../../security/sbom/06-cyclonedx-deep-dive.md)；這裡關心的是它在 agent 迴圈裡的用途：**把第 ② 關的解析結果凍結成一份可交付、可重掃的文件**。

```
$ cyclonedx-py requirements --output-reproducible --sv 1.6 -o sbom/pinned.cdx.json vuln/pinned.txt
[exit=0]
CycloneDX 1.6
  pyyaml 5.3 pkg:pypi/pyyaml@5.3
  requests 2.19.0 pkg:pypi/requests@2.19.0
$ osv-scanner scan source -L sbom/pinned.cdx.json
...
Total 2 packages affected by 7 known vulnerabilities (2 Critical, 1 High, 4 Medium, 0 Low, 0 Unknown) from 1 ecosystem.
...
[exit=1]
```

每個元件帶一個 PURL（Package URL，`pkg:生態系/名稱@版本`），這是掃描器比對的鍵。`--output-reproducible` 拿掉時間戳和隨機序號，讓同樣的輸入產生同樣的檔案，CI 才能 diff。注意 osv-scanner 2.7.1 的 `--sbom` 旗標已標為 DEPRECATED，SBOM 改用 `-L` 傳入，檔名要符合規範（`*.cdx.json`）；[security/sbom Ch 15](../../security/sbom/15-scanning-in-practice.md) 用的是舊版的 `--sbom` 寫法。

SBOM 的來源決定它說的是什麼。對課程 venv 產一份，和 `uv.lock` 比：

```
uv.lock: 152 packages, venv SBOM: 150 components
  only in lock: httpx2-jsfetch  (needed by httpx2, marker: sys_platform == 'emscripten')
  only in lock: colorama        (needed by pytest, marker: sys_platform == 'win32')
```

`uv.lock` 是跨平台的解（universal lockfile），包含只在 Windows、Emscripten 才裝的套件；從環境產的 SBOM 只描述**這台機器實際裝了什麼**。兩者都對，回答的是不同問題。交付給客戶的 SBOM 應該從建置產物所在的環境產，見 [security/sbom Ch 11](../../security/sbom/11-build-time-generation.md)。

SBOM 回答「裡面有什麼」，不回答「這份東西是誰建的、建置過程有沒有被動手腳」。後者是 SLSA（Supply-chain Levels for Software Artifacts）的範圍：v1.2 的 Build track 從 L1「有 provenance 說明怎麼建的」、L2「由託管建置平台產生並簽章的 provenance」到 L3「強化過的建置平台」。agent 產出的程式碼怎麼標記來源、怎麼用 Sigstore / in-toto 做 attestation，是 [Ch 43](./43-provenance-attestation.md) 的主題；SLSA 等級的完整拆解在 [security/sbom Ch 22](../../security/sbom/22-slsa-framework.md)。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測對象：`lab/ch10/tabsplit/`（副本）。**沒有**對它執行 `uv lock`、`uv sync`、`pip install` 或 `pip-audit <專案路徑>`：它的 `report` extra 依賴一個不存在的套件，任何會解析依賴的指令都可能去抓它。

```
$ python -I check_deps.py tabsplit/pyproject.toml
== pyproject.toml
  py-banker-rounding     extra:report   [MISSING] 404 on PyPI
  hatchling              build-system   [OK] first upload 2022-01-09 (1794 d), 86 releases, latest 1.33.0 | ...
FAIL
[exit=2]
$ osv-scanner scan source -r tabsplit
...
No package sources found, --help for usage information.
[exit=128]
$ osv-scanner scan source --allow-no-lockfiles -r tabsplit
...
No package sources found

No issues found
[exit=0]
$ cyclonedx-py environment --output-reproducible --pyproject tabsplit/pyproject.toml -o sbom/tabsplit.cdx.json <空 venv 的 python>
[exit=0]
root: tabsplit 0.1.0
components: 0
```

| 編號 | 結果 | 哪個工具、為什麼 |
|---|---|---|
| **B11** | **抓到** | 只有 `check_deps.py`：它讀 `optional-dependencies`，查到 404，exit 2 |
| B11 | 漏（osv-scanner） | 不讀 `pyproject.toml`；exit 128，CI 若加了 `--allow-no-lockfiles` 就是 exit 0 |
| B11 | 漏（cyclonedx-py） | 環境 SBOM 只列裝了什麼；extra 沒裝，SBOM 0 個元件、全文沒有這個套件名 |
| B11 | 漏（pip-audit，推論） | 沒有對 tabsplit 跑（見上）；替代實測是同為 404 的 `fastapi-money-helper`：預設 exit 0、只在 Skip Reason 表提一句，`--strict` 才 exit 1 |
| B1–B10、B12 | 全漏 | 這一層只看依賴宣告，不看程式碼 |

兩個注意事項。第一，`check_deps.py` 抓到 B11 是**今天的快照**：如果明天有人註冊了這個名字，它會從 `MISSING`（exit 2）變成 `NEW FEW_RELEASES`（exit 1，只是警告）。這正是第 ① 關要有年齡與版本數門檻、而且警告要有人看的原因。第二，「把 extra 也納入檢查」是這支腳本刻意的設計；只檢查 `dependencies` 的實作會在 `tabsplit` 上回 PASS。

## 對比與取捨

| 工具 / 做法 | 回答的問題 | 擋得住 | 擋不住 | 成本 |
|---|---|---|---|---|
| 存在性檢查（自寫，查 PyPI JSON） | 名字存在嗎？多新？像不像熱門套件？ | 幻覺名稱、打錯字、版本幻覺、新搶註（警告） | 存在但選錯的套件（`jwt`）、老牌套件被接管 | 每個套件一次 HTTP；要自己維護 |
| lockfile + 雜湊 | 裝哪一版、哪一份位元組 | 版本漂移、同版本換位元組 | lockfile 本身被改成惡意版本 | 幾乎零；要在 CI 用 `--locked` |
| osv-scanner | 已知漏洞（多生態系） | 有 OSV 紀錄的舊版本 | 不存在 / 新搶註套件、零時差漏洞 | 秒級；結果隨資料庫每天變 |
| pip-audit | 已知漏洞（Python） | 同上；加 `--no-deps --disable-pip` 時，未釘死的需求直接報錯而不猜版本 | 同上；預設對查不到的套件 exit 0 | `-r` 預設會安裝，要加旗標避免 |
| SBOM（cyclonedx-py） | 交得出清單嗎 | 稽核、事後追查「哪些服務用了 X」 | 本身不判斷好壞；只反映產生它的來源 | 低；難在決定從哪裡產 |
| SLSA / provenance（Ch 43） | 誰、在哪建的 | 建置過程與發佈被竄改 | 上游套件本來就是惡意的 | 高；要建置平台配合 |

## 踩雷集錦

1. **「osv-scanner 綠燈 = 依賴沒問題」**：漏洞資料庫對不存在的套件回 `{}`，和「沒有漏洞」一模一樣；osv-scanner 不讀 `pyproject.toml`，加了 `--allow-no-lockfiles` 就連 exit 128 都沒有。存在性要另外檢查。
2. **pip-audit 的 `-r` 預設會安裝清單**：它的 README「Security Model」一節寫明 `pip-audit -r INPUT`「is functionally equivalent to `pip install -r INPUT`」，只多了一點「non-security isolation」（暫時 venv），sdist 的建置腳本照樣會在你的 CI 上執行。只想查表就加 `--no-deps --disable-pip`（要求完全釘死）；同理，不要用 `pip-audit <專案路徑>` 稽核依賴裡可能有幻覺套件的專案。
3. **沒釘死的範圍被默默猜版本或略過**：`osv-scanner --no-resolve` 把 `jinja2>=2.10` 當 2.10，預設模式依資料來源解成某一版，兩者都不一定是你部署的版本；`jinja2>=2.10,<3` 更糟，被當成「無法掃描」略過、exit 0。掃 lockfile，不要掃 manifest；CI 要把 `Filtered ... unscannable` 當成失敗。
4. **把列數當漏洞數**：pip-audit 那 14 列是 7 個洞；osv-scanner 的 JSON 裡同一個洞的 PYSEC 與 GHSA 各一筆。跨工具比較前先依 `aliases` 去重。
5. **檔名決定解析器**：`-L pinned.txt` 得到 exit 127，要寫 `-L requirements.txt:pinned.txt`。CI 腳本如果把 127 當成「掃描失敗、忽略」，等於沒掃。
6. **查詢失敗時放行**：存在性檢查、漏洞掃描都依賴網路。任何「查不到就印警告繼續」的寫法，都會在服務當機那天讓所有東西通過；結束碼要能區分「通過」和「沒查成」。
7. **只檢查 `dependencies`**：extras、dependency groups、`build-system.requires` 都會在某個時間點被安裝。B11 就藏在 extra 裡。

## 進階：再往深一層

**把四關排進 CI 的順序。** 存在性檢查最便宜、最該先跑，而且只在依賴檔有變動時跑（看 diff 是否碰到 `pyproject.toml`、`requirements*.txt`、lockfile）。接著 `uv lock --check`（漂移），再掃 lockfile（漏洞），最後在建置產物上產 SBOM。Ch 12 會把前兩關掛進 pre-commit 與 agent hook，讓 agent 在加依賴的當下就收到錯誤訊息；Ch 41 處理整條 CI 的速度預算。

**給 agent 一份允許清單。** 比「事後抓幻覺」更強的做法是「事前限制」：在 agent 的指示（CLAUDE.md）與 hook 裡規定新依賴必須在一份經過審查的清單上，或必須附上理由由人核准。存在性檢查是安全網，允許清單是護欄。

**依賴冷卻（cooldown）。** uv 的 `exclude-newer` 讓解析器忽略某個時間點之後上傳的檔案。uv 文件（main 分支）描述可以寫成相對時間（`"7 days"`、`"1 week"`），用意是讓新版本先經過社群幾天的檢驗；本機 0.13.1 的 `--help` 只寫「given date」，相對時間寫法**未實測**。同一份文件還描述了 sync 時比對 OSV 惡意套件（MAL）紀錄的 preview 功能，0.13.1 的 `--help` 裡沒有對應選項，也**未實測**。

**私有套件庫與 dependency confusion。** 公司內部套件名如果在公開 PyPI 上沒人註冊，攻擊者可以搶註同名套件，讓設定不當的安裝器從公開源拉到它。這和 slopsquatting 是同一類「名稱解析」問題，防法是固定 index 來源（uv 的 `[[tool.uv.index]]` 與 `explicit`）與命名空間保留。完整的攻擊面全景見 [security/sbom Ch 18](../../security/sbom/18-supply-chain-attack-surface.md)；版本解析為什麼是約束求解問題見 [Ch 31](../../security/sbom/31-naming-version-resolution.md)。

## 動手練習

1. 在 `lab/ch10/agent_pr/requirements.txt` 加一行 `beautifulsoup`（注意沒有 4），跑 `python -I check_deps.py agent_pr/requirements.txt`。它為什麼不是 `MISSING`？它被標成什麼、版本數是多少？（提示：PyPI 上有些版本沒有任何檔案，腳本不算它們。）然後把 `beautifulsoup4` 從 `POPULAR` 拿掉再跑一次：這一行的結論變成什麼？這說明名稱相似度檢查有多依賴那份清單？
2. 把 `check_deps.py` 的 `--min-age-days` 設成 `10000` 跑一次，數有幾個套件變成 `NEW`。這說明門檻設太嚴會怎樣？在你的團隊，警告（exit 1）該擋 merge 還是只留言？
3. 在 `/tmp/av-scratch/ch10/lockcopy` 裡，把 `uv.lock` 中 `iniconfig` wheel 的 hash 改掉一個字元，然後跑 `uv lock --check --offline`。它會發現嗎？想一想為什麼（提示：`--check` 檢查的是什麼一致性？）。**不要**在這個副本裡跑 `uv sync`，它會改到課程共用的 venv。
4. 把 `vuln/ranged/requirements.txt` 改成 `jinja2==2.11.3`，再改成 `jinja2~=2.10`，各用 osv-scanner 掃一次，記下哪些寫法會被 `Filtered`。接著寫一個包裝腳本：osv-scanner 輸出裡只要出現 `unscannable` 就讓結束碼變成非 0。
5. 擴充 `check_deps.py`：當套件存在但**目前最新版是在 90 天內上傳、而前一版超過兩年前**時發出警告（長期沉寂後突然發新版，是帳號被接管的常見樣子）。用 PyPI JSON 的 `releases` 欄位實作。

## 本章重點整理

- agent 加依賴有三種特有風險：發明不存在的名字（slopsquatting 的入口）、用舊版本、順手改依賴設定。Spracklen 等人在 2023–24 年的模型上量到 19.7% 的推薦套件是幻覺，43% 的幻覺在重問時 10 次全部重現，只有 13.4% 和真套件差 1–2 個字元。
- 存在性檢查（查 PyPI JSON、只讀不裝）是唯一能抓到幻覺名稱的一關；它也要看版本是否存在、年齡、版本數、名稱相似度，並且在查詢失敗時 fail closed。
- 漏洞掃描器對不存在的套件沉默：OSV 回 `{}`、pip-audit 預設 exit 0、osv-scanner 不讀 `pyproject.toml`。
- lockfile 釘住版本與位元組（雜湊），擋漂移與同版本換檔，擋不住 lockfile 本身被改；CI 用 `uv lock --check` / `--locked`。
- 沒釘死的清單會被掃描器猜版本（`--no-resolve` 取下界、預設依資料來源解析）或整個略過（有上界的範圍，exit 0）；比較工具時依 aliases 去重，也要先確認它數的是 advisory 還是受影響的套件。「有修補版」也不等於修得掉：不帶 `--force` 的 `npm audit fix` 只在上層套件宣告的範圍內重解，被寫死或被舊範圍卡住的遞移依賴會留下來。
- SBOM 是可交付、可重掃的清單，內容取決於從哪裡產；provenance 與 SLSA 留給 Ch 43。
- 在 `tabsplit` 上：只有自寫的存在性檢查抓到 B11；osv-scanner、cyclonedx-py 實測都漏，pip-audit 依替代實測推論也漏。

## 自我檢核

- [ ] 不看本章，畫出「五關」的順序，並說出為什麼第 ③ 關（漏洞掃描）綠燈不能推論第 ① 關（存在性）沒問題
- [ ] 同事說「我們 CI 有 pip-audit，agent 亂加套件會被擋」。用本章的實測反駁他，並說出要加什麼旗標、還缺哪一層
- [ ] 解釋 lockfile 的雜湊擋得住哪種攻擊、擋不住哪種，並舉一個 agent 能讓雜湊檢查失效的操作
- [ ] 用自己的話說明為什麼 Spracklen 論文的「13.4%」讓 typosquatting 偵測不足以處理幻覺套件，以及「43% 十次全部重現」對攻擊者的意義
- [ ] 想一個你工作中的 repo：它的依賴宣告散在哪些檔案（manifest、extras、build requires、CI 腳本裡的 `pip install`）？哪些目前沒有任何檢查？

## 延伸閱讀

- **[We Have a Package for You! A Comprehensive Analysis of Package Hallucinations by Code Generating LLMs](https://arxiv.org/abs/2406.10279)** — Joseph Spracklen 等，USENIX Security 2025（[會議頁](https://www.usenix.org/conference/usenixsecurity25/presentation/spracklen)）
  - **讀哪裡**：Section 4（怎麼從程式碼抽出套件名、怎麼判定幻覺）、5.1（盛行率）、5.3（重現性）、5.4 的 Levenshtein 與跨語言分析、6.2 的 Table 4 與 Table 5。前提：知道 PyPI / npm 是什麼
  - **學到什麼**：本章所有幻覺數字的出處與條件；資料集與程式碼在 [GitHub](https://github.com/Spracks/PackageHallucination)，可以拿來測你自己的 agent
- **[Slopsquatting: How AI Hallucinations Are Fueling a New Class of Supply Chain Attacks](https://socket.dev/blog/slopsquatting-how-ai-hallucinations-are-fueling-a-new-class-of-supply-chain-attacks)** — Socket（2025-04-08）
  - **讀哪裡**：全文，短。前提：無
  - **學到什麼**：這個詞的由來與傳播，以及供應鏈安全廠商怎麼看這個問題；注意這是廠商部落格，立場上會強調自家產品的必要性
- **[OSV-Scanner 文件](https://google.github.io/osv-scanner/)** 與 **[OSV Schema](https://ossf.github.io/osv-schema/)**
  - **讀哪裡**：文件的「Supported Languages and Lockfiles」（支援哪些檔案、遞移掃描的範圍）、「Output」末尾的 Return Codes 表；Schema 的 `affected[].ranges` 與 `aliases` 兩節。前提：本章的管線圖
  - **學到什麼**：exit 0/1/127/128 的精確定義（CI 必讀）；`introduced` / `fixed` 事件怎麼表達版本區間
- **[pip-audit README](https://github.com/pypa/pip-audit)** 與 **[pip：Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/)**
  - **讀哪裡**：pip-audit 的「Usage」選項表、「Exit codes」與「Security Model」；pip 那頁的 hash-checking mode。前提：用過 pip
  - **學到什麼**：`--no-deps`、`--disable-pip`、`--strict`、`--locked` 的語意，以及 pip-audit 自己承認的限制；`--require-hashes` 怎麼保證位元組一致
- **[PyPI JSON API](https://docs.pypi.org/api/json/)**
  - **讀哪裡**：Project 與 Release 兩個端點、Deprecated keys。前提：會用 curl
  - **學到什麼**：存在性檢查腳本用的每個欄位；`downloads` 為什麼永遠是 -1；`vulnerabilities` 欄位的格式
- **[uv：Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)**、**[Resolution](https://docs.astral.sh/uv/concepts/resolution/)** 與 **[PEP 751](https://peps.python.org/pep-0751/)**
  - **讀哪裡**：sync 頁的「Checking the lockfile」與「Malware checks」；Resolution 頁的「Dependency cooldowns」；PEP 751 的 Rationale。前提：用過 uv 或 pip-tools
  - **學到什麼**：`--locked` 與 `--frozen` 的差別；冷卻期的設定方式；為什麼 Python 需要一個標準的 lockfile 格式
- **[SLSA v1.2 — Build track basics](https://slsa.dev/spec/v1.2/build-track-basics)**
  - **讀哪裡**：Build L0–L3 的表格。前提：知道 CI 建置流程
  - **學到什麼**：本章第 ⑤ 關的分級；接 Ch 43 前先讀這一頁

依賴這一層守住之後，下一個 agent 很容易越過的邊界在程式碼內部：哪一層可以 import 哪一層。B10 已經在 Ch 7 被 pyright 間接碰到過一次，下一章用 import-linter 把它寫成正式的合約。

→ [Ch 11 架構約束測試：import-linter、dependency-cruiser](./11-architecture-constraints.md)

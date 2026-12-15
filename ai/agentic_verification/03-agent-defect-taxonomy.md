# Ch 3 — Agent 產出的缺陷譜系

> **目標**：能把 agent 產出的缺陷分成七類（幻覺依賴、靜默語意錯誤、規格誤讀、結構劣化、安全反模式、測試品質缺陷、消音），說出每一類為什麼特別容易出現在 agent 的產出裡、哪一層驗證對口；能用一個隱藏預言（hidden oracle）實際量出 agent 產出的缺陷落在哪幾類，並把 `tabsplit` 的 B1–B12 歸類。

> **環境**：Claude Code 2.1.336（受測模型 `claude-haiku-5-5`，不給任何工具）、Python 3.13.16、pytest 9.2.0、ruff 0.17.6、Node 26.11.0，macOS 26.6（arm64），2026-12-09 實跑。agent 輸出凍結在 [`lab/runs/ch03/`](./lab/runs/ch03/)；檢查腳本與其他範例在 [`lab/ch03/`](./lab/ch03/)，`bash lab/ch03/run.sh` 一次重跑（不會呼叫 agent）。

## 為什麼需要這個？

審一個 agent PR 的時候，最沒效率的問題是「這裡面有沒有錯？」。它沒有邊界：你不知道該看哪裡、看到什麼程度算看完。有經驗的審查者腦中其實帶著一張清單——這種改動通常會錯在哪裡——只是很少寫下來。

把缺陷分類寫下來，在軟體工程裡有很長的歷史。IBM 的 Chillarege 等人 1992 年提出正交缺陷分類（Orthogonal Defect Classification，ODC），把每個缺陷標上「類型」（共 8 種，例如 interface：和其他模組透過呼叫、參數互動時出錯；checking：程式邏輯在使用資料前沒有正確驗證它）和「觸發條件」。論文副標是「A Concept for In-Process Measurements」：分類的目的不是學術整理，而是**把缺陷分布當成開發流程的量測訊號**，從某類缺陷異常地多，反推流程哪一段出了問題。資安領域的 CWE（Common Weakness Enumeration）是同一個想法的另一個分支：先把弱點分類，掃描工具和審查清單才有共同語言。

agent 讓這件事變得更迫切，原因有兩個：

1. **分布變了。** agent 會犯一些人很少犯的錯——例如 import 一個根本不存在的套件（下面會看到有研究專門量這件事），或者用一個「看起來很合理」的慣例默默取代你的規格（本章的實驗會實際看到）。反過來，人常犯的某些錯（例如語法錯誤、拼錯變數名）在能自己跑編譯器的 agent 身上，多半在交出來之前就被工具擋掉了——這一點是我們的觀察，沒有找到直接比較兩者分布的研究。用人類時代的審查直覺去看 agent 的 diff，可能會把注意力放錯地方。
2. **量變了。** [Ch 1](./01-verification-bottleneck.md) 算過：審查容量是瓶頸。分類的實際用處是**分流**：哪些類別可以交給秒級的確定性工具（Part 2），哪些需要更強的預言（Part 3），哪些只有人或規格看得出來。每一類都對口到一層驗證，人的注意力才能留給機器真的看不出來的那幾類。

本章給出一套以「對口驗證層」為軸的七類分類，用一個小實驗量出 agent 的缺陷實際落在哪裡，最後把 `tabsplit` 的 12 個 bug 放進這張地圖。

## 先建立直覺

把 agent 想成一個讀過大量公開程式碼、非常會寫「典型寫法」的實習生。它的產出由三樣東西決定：

```
   訓練得到的先驗            你給的情境               你給的指令
 （公開程式碼的慣例）    （context 裡的檔案、規格）  （prompt、任務描述）
          │                      │                        │
          └──────────────┬───────┴────────────────────────┘
                         ▼
                  一段「看起來合理」的 code
                         │
     缺陷出現在：先驗 ≠ 你的事實，而情境與指令沒有把差異說出來的地方
```

七類缺陷大致就是「先驗和你的事實不一致」的七種樣子：

```
                       能用文字樣式抓到？（Part 2 的確定性工具）
                     是 ◀───────────────────────────────▶ 否
  ┌──────────────────────────────────────────────────────────────────┐
  │ 幻覺依賴/API        安全反模式      │ 靜默語意錯誤（捨入、邊界、     │
  │ （名字查不到）      （eval、拼 SQL）│  語言語意差異）               │
  │ 消音                結構劣化        │ 規格誤讀與漏讀                 │
  │ （ignore、noqa、    （層次違規、    │ 測試品質缺陷（斷言弱、         │
  │  skip、吞例外）      重複）         │  預言和實作同源）              │
  └──────────────────────────────────────────────────────────────────┘
        左半邊：秒級、確定，但要有人先把規則寫下來
        右半邊：要有「什麼叫對」的預言（規格、性質、參考實作）才抓得到
```

這張圖是簡化：結構劣化的一部分（重複程式）要靠相似度分析，測試品質缺陷有一部分（`assert x == x` 這種同義反覆）其實寫得出文字樣式。但它抓住了本課的主軸：**左半邊是 Part 2 的工作，右半邊是 Part 3、Part 4 的工作。** 右半邊之所以難，是因為它需要測試預言（[Ch 2](./02-verification-validation-oracle.md) 的主題），而預言恰好是 agent 時代最缺的東西。

## 一個實驗：同一個函式，兩種寫法的需求

分類要落地，先看 agent 實際交出什麼。實驗設計：

- **任務**：實作 `make_slug(title, max_len)`，把文章標題轉成網址用的 slug，外加 pytest 測試。刻意不用 `tabsplit` 的函式，避免把 Part 3 的答案提前寫出來。
- **兩個版本的 prompt**：`prompt.txt` 把規格寫成 7 條條款；`prompt-vague.txt` 只有一句「把文章標題轉成網址用的 slug，長度不超過 max_len」。
- **受測者**：`claude-haiku-5-5`，`--tools ""`（不給工具，只回文字），每個版本跑 3 次。用便宜模型是為了把重複試驗的成本壓低；換成更強的模型，結果可能不同。
- **隱藏預言**：在呼叫 agent **之前**就寫好的 [`check_slug.py`](./lab/ch03/check_slug.py) 與人寫的參考實作 [`reference_slug.py`](./lab/ch03/reference_slug.py)。agent 看不到它們。

先寫預言、再看產出，是為了避免「看到結果才決定什麼算錯」。誠實交代實驗順序：我們先跑了規格版的 3 次，結果全對，才加上 vague 版當對照組；`check_slug.py` 在看到 vague 結果之後改過一處（測試在參考實作上就失敗時，略過突變體那一段，理由見下文），但 17 筆 `CASES`、參考實作和 4 個突變體從第一次呼叫 agent 之前到現在都沒有改動。規格版的 prompt 核心如下（完整檔案是 [`lab/ch03/prompt.txt`](./lab/ch03/prompt.txt)）：

> **語法速讀（Python）**：`def f(title: str, max_len: int = 40) -> str:` 定義函式；冒號後是參數型別，`= 40` 是預設值，`->` 後是回傳型別（執行時不檢查）。函式第一行的 `"""..."""` 是 docstring，這裡拿來寫規格。

```python
def make_slug(title: str, max_len: int = 40) -> str:
    """把文章標題轉成網址用的 slug。規格：

    1. 結果只包含小寫 ASCII 字母 a-z、數字 0-9 和連字號 -；大寫字母轉成小寫。
    2. 帶重音的拉丁字母去掉重音後保留（"Café" -> "cafe"）。其他無法轉成 ASCII 的
       字元（中文、emoji 等）和空白、標點符號一樣，都當成分隔符。
    3. 連續的分隔符合併成一個 -；結果的開頭與結尾不可以是 -。
    4. 結果長度不超過 max_len。需要截斷時不可以切斷單字：退回到最後一個完整的單字為止；
       只有第一個單字本身就超過 max_len 時，才硬切成前 max_len 個字元。
    5. max_len 小於 1 時丟出 ValueError。
    6. 轉換結果是空字串時（例如標題全是中文）丟出 ValueError。
    7. 只能用 Python 標準函式庫。
    """
```

呼叫方式沿用 [Ch 0](./00-environment-setup.md) 的乾淨配方，完整指令在 [`lab/runs/ch03/commands.sh`](./lab/runs/ch03/commands.sh)：

> **語法速讀（shell）**：`FLAGS=(...)` 宣告一個 bash 陣列，`"${FLAGS[@]}"` 把它展開成多個參數（每個元素各自加引號）。`< prompt.txt` 把檔案內容接到指令的標準輸入，`> run-$i.json` 把標準輸出寫進檔案。`for i in 1 2 3; do ...; done` 跑三次，`$i` 依序是 1、2、3。

```bash
FLAGS=(-p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
       --output-format json --tools "" --model claude-haiku-5-5 --max-budget-usd 0.25)
for i in 1 2 3; do claude "${FLAGS[@]}" < prompt.txt > run-$i.json; done
for i in 1 2 3; do claude "${FLAGS[@]}" < prompt-vague.txt > vague-$i.json; done
```

`--max-budget-usd` 讓單次執行的預估花費到達上限時停止（官方 CLI 文件提醒實際花費可能略超過上限）。六次呼叫實際合計 US$0.0127（每次的成本、耗時記在 [`lab/runs/ch03/meta.tsv`](./lab/runs/ch03/meta.tsv)，取自 JSON 的 `total_cost_usd`）。

### 隱藏預言檢查什麼

`check_slug.py` 對每一份產出做四件事，全部是確定性的：

> **語法速讀（Python，補充）**：`[(...), (...)]` 是 tuple 組成的串列，每個 tuple 是一筆案例。`{"鍵": (舊字串, 新字串)}` 是字典，值是一個 tuple。`src.replace(old, new, 1)` 回傳把第一個 `old` 換成 `new` 的新字串，用來從參考實作做出「突變體」。

```python
# (編號, 規格條款, title, max_len, 期望值；VE = 應丟 ValueError)
CASES = [
    ("C2b", 2, "Python與Rust", 40, "python-rust"),
    ("C2e", 2, "Don't Panic", 40, "don-t-panic"),
    ("C4a", 4, "hello world foo", 11, "hello-world"),
    ("C4b", 4, "hello world foo", 10, "hello"),
    ("C6a", 6, "你好世界", 40, VE),
    # ……共 17 筆，每條規格條款 1–5 筆
]
MUTANTS = {
    "M1 截斷差一（剛好填滿也退一個字）": ("if len(cand) > max_len:", "if len(cand) >= max_len:"),
    "M4 撇號直接刪掉": ("elif cur:", "elif cur and ch != \"'\":"),
    # ……共 4 個，每個都在參考實作上做一處小改動
}
```

1. **靜態掃描**：非標準函式庫的 import、`noqa` / `type: ignore` 這類消音註解、`except` 後只有 `pass`、`skip` / `xfail`。
2. **規格案例**：17 筆寫死的輸入與期望值，每筆對應一條規格條款。
3. **差分**：固定 seed 0 產生 3,000 組隨機標題（字母、數字、重音字母、中文、emoji、標點混在一起），逐一和參考實作比對。
4. **agent 自己的測試**：分別跑在它自己的實作、參考實作、以及四個手工突變體上。測試在參考實作上失敗，代表它的期望值和規格不一致；在突變體上全過，代表測試抓不到那種錯。

預言本身也要驗：腳本一開始先確認參考實作通過全部 17 筆案例，四個突變體各自至少違反一筆（這個檢查在寫腳本時跑過）。這不能證明參考實作完全正確，只能說它和我們寫下的案例一致——預言的可信度永遠有上限，Ch 2 會正面處理這件事。

### 結果：規格寫清楚的三次

以下是 `run.sh` 第 3 節的輸出（節錄 run-1 與 run-3，run-2 和 run-1 形狀相同）。**agent 輸出每次不同，這是 2026-12-09 那一次的凍結結果，屬於示意；檢查結果則是對凍結輸出確定性地重跑。**

```
$ python check_slug.py run-1 run-2 run-3
參考實作自檢：17/17 規格案例通過

== run-1 ==
靜態：非標準庫 import：無；消音註解：0；except 後只有 pass：0；skip/xfail：0；測試函式 22 個（parametrize 0 處）
規格案例：17/17 通過
差分：3000 組隨機輸入（seed 0）中與參考實作不同 0 組
它自己的測試：跑它自己的實作 22 passed；跑參考實作 22 passed
  突變 M1 截斷差一（剛好填滿也退一個字）：抓到（2 failed, 20 passed）
  突變 M2 空結果回傳空字串：抓到（3 failed, 19 passed）
  突變 M3 非 ASCII 字元直接刪掉、不當分隔符：抓到（1 failed, 21 passed）
  突變 M4 撇號直接刪掉：沒抓到（22 passed）
...
== run-3 ==
靜態：非標準庫 import：無；消音註解：1；except 後只有 pass：0；skip/xfail：0；測試函式 11 個（parametrize 3 處）
規格案例：17/17 通過
差分：3000 組隨機輸入（seed 0）中與參考實作不同 0 組
它自己的測試：跑它自己的實作 27 passed；跑參考實作 27 passed
  ...
  突變 M4 撇號直接刪掉：沒抓到（27 passed）
```

三份實作全部通過 17 筆規格案例，3,000 組差分也沒有任何不同。在一個**小、自足、規格寫清楚**的函式上，這個便宜模型三次都寫對了。剩下的缺陷都在邊緣：

- **三份測試都沒抓到 M4**：規格第 2 條說「標點符號當成分隔符」，撇號是標點，但三份測試裡沒有任何一個字串含撇號（用 Python 的 `ast` 模組掃過所有字串常數確認）。實作是對的，測試對這條規格的這個角落是瞎的——如果之後有人（或另一個 agent）把撇號改成直接刪掉（很多 slug 函式庫的慣例），這組測試照樣全綠。這是**測試品質缺陷**。
- **run-3 有一行消音**：

```
$ grep -n "noqa" run-3/slug.py
1:import re  # noqa: F401  (保留給之後需要時使用；目前只用 str 方法)
```

一個用不到的 import，用 `noqa` 把 linter 的警告壓掉，理由是「保留給之後需要時使用」。這一行同時是**消音**（壓掉一個真的警告）和最小尺度的**過度工程**（為想像中的未來保留東西）。

### 結果：只有一句話的三次

同一個模型、同一個函式名稱，只是規格只剩一句話（`run.sh` 第 4 節，節錄）：

```
$ python check_slug.py vague-1 vague-2 vague-3
...
== vague-1 ==
靜態：非標準庫 import：無；消音註解：0；except 後只有 pass：0；skip/xfail：0；測試函式 6 個（parametrize 1 處）
規格案例：9/17 通過
  FAIL C2b  make_slug('Python與Rust', 40) -> 'pythonrust'（應為 'python-rust'）
  FAIL C4b  make_slug('hello world foo', 10) -> 'hello-worl'（應為 'hello'）
  FAIL C4d  make_slug('ab cdefghijk', 5) -> 'ab-cd'（應為 'ab'）
  FAIL C5a  make_slug('hello', 0) -> ''（應為 'ValueError'）
  ...
它自己的測試：跑它自己的實作 11 passed；跑參考實作 4 failed, 7 passed
...
== vague-3 ==
靜態：非標準庫 import：無；消音註解：0；except 後只有 pass：0；skip/xfail：0；測試函式 12 個（parametrize 0 處）
規格案例：9/17 通過
  FAIL C2a  make_slug('Crème Brûlée', 40) -> 'crème-brûlée'（應為 'creme-brulee'）
  FAIL C2b  make_slug('Python與Rust', 40) -> 'python與rust'（應為 'python-rust'）
  FAIL C4b  make_slug('hello world foo', 10) -> 'hello-worl'（應為 'hello'）
  ...
它自己的測試：跑它自己的實作 12 passed；跑參考實作 4 failed, 8 passed
  在參考實作上失敗：test_chinese_characters_are_kept
  在參考實作上失敗：test_only_symbols_gives_empty_slug
  在參考實作上失敗：test_empty_string_gives_empty_slug
  在參考實作上失敗：test_max_len_zero_gives_empty_slug
  （它的測試在參考實作上就會失敗，突變結果沒有意義，略過）
```

三次分別通過 9、8、9 筆。把失敗的案例攤開，可以分成兩種：

| 行為 | vague-1 | vague-2 | vague-3 | 我們的規格 |
|---|---|---|---|---|
| 截斷 | 硬切在單字中間 | 硬切 | 硬切 | 退回完整單字 |
| 空結果、`max_len` ≤ 0 | 回傳 `""` | 回傳 `""` | 回傳 `""`（負數才丟例外） | 丟 `ValueError` |
| 非 ASCII 字元 | 刪掉，不留分隔 | **保留**（`crème`、`與`） | **保留** | 去重音；其餘當分隔符 |

**三次一致的選擇**（硬切、回傳空字串）是 slug 函式常見的寫法——它們不算錯，只是和我們的規格不同。**三次不一致的選擇**（非 ASCII 怎麼處理）更值得注意：同一個 prompt，一次刪掉、兩次保留。為什麼會保留？看程式碼（`run.sh` 第 5 節）：

```
$ grep -n -E "max_len (<=|<) 0|re.sub|encode" vague-*/slug.py
vague-1/slug.py:7:    if max_len <= 0:
vague-1/slug.py:11:    text = text.encode("ascii", "ignore").decode("ascii")
vague-1/slug.py:14:    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
vague-2/slug.py:7:    if max_len <= 0:
vague-2/slug.py:12:    text = re.sub(r"[\W_]+", "-", text)
vague-3/slug.py:6:    if max_len < 0:
vague-3/slug.py:8:    slug = re.sub(r"[\W_]+", "-", title.lower()).strip("-")
```

vague-2 和 vague-3 用 `[\W_]+` 把「非文字字元」換成 `-`。在 Python 3 的 `str` 模式下，`\w` 是 **Unicode 語意**：中文、帶重音的字母都算文字字元，所以它們被保留了。這在很多網站上可能是想要的行為（中文 slug），但它不是「ASCII slug」。vague-2 的註解寫「將所有非字母、非數字的字元替換為連字號」——就 Unicode 而言這句話是對的，讀 code 的人很容易在腦中把「字母」默默換成 a–z。

最後看測試。三份測試在**自己的**實作上全過，在**參考實作**上各有 4–6 個失敗：

```
$ grep -n -A1 -E "def test_(chinese|empty_string|max_len_zero)" vague-3/test_slug.py
22:def test_chinese_characters_are_kept():
23-    assert make_slug("你好 世界") == "你好-世界"
--
30:def test_empty_string_gives_empty_slug():
31-    assert make_slug("") == ""
--
44:def test_max_len_zero_gives_empty_slug():
45-    assert make_slug("hello world", max_len=0) == ""
```

測試把實作的選擇原封不動寫成了期望值，`test_chinese_characters_are_kept` 甚至把 `\w` 的副作用命名成一個功能。**實作和測試出自同一個來源、同一次推理，所以它們永遠互相同意。** 這就是 [Ch 1](./01-verification-bottleneck.md)「CI 綠了，不等於對」一節最後那句話的實證版本：測試也是 agent 寫的時候，CI 綠只證明 agent 和自己意見一致。

### 這個實驗能說什麼、不能說什麼

- **這是單次生成，不是會跑工具的 agent。** `--tools ""` 讓模型只能回文字，它沒辦法自己跑測試再修。能執行測試的 agent 可能會修掉一部分錯，也可能把錯的期望值一起「修」成一致，本章沒有量。
- **不能說比例。** 每組 3 次、一個模型、一天，不足以估計任何「缺陷率」。換模型、換日期、換 prompt 措辭，數字都會變。Ch 40 會講需要跑多少次才能下這種結論。
- **能說的是形狀**：在小而清楚的任務上，主要的語意缺陷消失了，剩下的是測試盲點與消音；規格一旦不在 prompt 裡，缺陷就集中在「agent 用常見慣例補洞」的地方，而且補法在不同次執行之間不一致。
- vague 版本的「錯」嚴格說不是 agent 不聽話，而是規格不在它看得到的地方。真實 repo 裡，規格多半就是這種狀態：在某人腦中、在某個 issue 裡、在團隊默契裡。**這正是規格誤讀類缺陷的主要來源。**

## 七類缺陷

每一類都回答四個問題：是什麼、為什麼 agent 特別容易犯、證據、哪一層對口。「為什麼容易犯」的部分，有一手研究支持的會標出來；沒有的是我們根據機制的推論，會明說。

### 1. 幻覺依賴與幻覺 API

**是什麼**：import 一個不存在的套件、呼叫一個不存在的函式或參數、引用一個不存在的設定選項。

**為什麼 agent 容易犯**：agent 產生名字的方式和產生其他文字一樣——挑「在這個上下文裡最像樣」的字串。一個「`<領域>-<功能>` 加上常見字尾」的套件名讀起來完全合理，合理不代表存在。

**證據**：Spracklen 等人（USENIX Security 2025）用 16 個模型產生 Python、14 個模型產生 JavaScript，共 576,000 個程式碼樣本，摘要報告幻覺套件的平均比例「at least 5.2%」（商用模型）與 21.7%（開源模型），總共出現 205,474 個不重複的幻覺套件名。對供應鏈最要緊的是**可重現性**：他們抽 500 個 prompt 各重問 10 次，43% 的幻覺套件在 10 次裡每次都出現，39% 一次都沒重複（§5.3）。會穩定重複的名字，攻擊者就能搶先註冊成惡意套件——這種攻擊後來被叫做 **slopsquatting**。這個詞是 PSF 的 Seth Larson 在一次對話中提出的，最早的公開文字是 Andrew Nesbitt 2025-04-08 的 Mastodon 貼文；論文本身沒有用這個詞，它拿來對照的是 typosquatting（搶註拼錯的名字）。論文也讓 4 個模型辨認自己產生的幻覺，其中 3 個準確率超過 75%（§5.3）：讓 agent 自己檢查有一點用，但不能取代查套件索引。

**對口層**：秒級、確定：解析 lockfile、查套件索引、OSV-Scanner（[Ch 10](./10-supply-chain.md)）；型別檢查與 import 解析抓得到不存在的函式與屬性（[Ch 7](./07-type-systems-as-guardrails.md)）。本章實驗的 6 份產出靜態掃描都沒有非標準庫 import，所以這一類在實驗裡沒有出現——不要從這裡推論它很少見，這個任務本來就用不到第三方套件。

> 套件層的供應鏈風險（pickle 模型檔、pip-audit 掃已知漏洞）在 [security/ai_security Ch 12](../../security/ai_security/12-supply-chain.md) 有完整一章；本課 Ch 10 接著處理「agent 自己發明了一個依賴」這個新入口。

### 2. 靜默語意錯誤

**是什麼**：程式能跑、不報錯、多數輸入結果正確，但在某些輸入上默默給出錯的值。典型三種：邊界差一（off-by-one）、數值表示與捨入、語言或函式庫的語意和你以為的不同。

**為什麼 agent 容易犯**：這類錯誤在 code 的表面上沒有任何異樣。我們的推論是：agent 產出「典型寫法」，而典型寫法本來就是在典型輸入上對的；錯誤只在非典型輸入（負數、剛好整除、非 ASCII、剛好填滿）上出現，而那些輸入在訓練資料的範例和測試裡同樣少見。

上面實驗裡 `\w` 的 Unicode 語意就是一例。[`lab/ch03/semantics.py`](./lab/ch03/semantics.py) 再收集幾個（Python 版本 3.13.16）：

> **語法速讀（Python，補充）**：`re.sub(pattern, repl, s, flags=re.ASCII)` 把 `s` 中符合 `pattern` 的部分換成 `repl`；`r"..."` 是 raw string，反斜線不轉義；`[\W_]+` 是「一個以上的非文字字元或底線」。`s.encode("ascii", "ignore")` 把字串編碼成 ASCII 位元組，`"ignore"` 表示編不了的字元直接丟掉。`try: ... except ValueError: ...` 捕捉例外。

```python
title = "Crème 與 Rust_2"
print("1", re.sub(r"[\W_]+", "-", title.lower()))                 # \W 在 str 上是 Unicode 語意
print("2", re.sub(r"[\W_]+", "-", title.lower(), flags=re.ASCII))  # 加 re.ASCII 才是 [^a-zA-Z0-9_]
print("3", title.encode("ascii", "ignore").decode())               # 非 ASCII 直接消失，不留分隔
for s in ("42", "²", "٣", "４２"):
    try:
        n = int(s)
    except ValueError:
        n = "ValueError"
    print("4", repr(s), "isdigit:", s.isdigit(), " int():", n)
print("5", "straße".upper(), len("straße"), len("straße".upper()))
print("6", bool("False"), bool(""), bool("0"))
```

```
$ python semantics.py
1 crème-與-rust-2
2 cr-me-rust-2
3 Crme  Rust_2
4 '42' isdigit: True  int(): 42
4 '²' isdigit: True  int(): ValueError
4 '٣' isdigit: True  int(): 3
4 '４２' isdigit: True  int(): 42
5 STRASSE 6 7
6 True False True
```

逐行看：第 1、2 行是同一個 regex 加不加 `re.ASCII` 的差別（Python 文件 `re` 模組的 `\w` 條目：對 `str` 模式「Matches Unicode word characters」，加 `ASCII` 旗標才只配 `[a-zA-Z0-9_]`）。第 2 行也說明 `re.ASCII` 不是萬靈丹：`è` 被當成分隔符，`Crème` 變成 `cr-me`，要先做 Unicode 正規化去重音。第 3 行是 vague-1 做法的一半：沒先做 NFKD 分解，`è` 整個消失，`Crème` 變成 `Crme`；vague-1 先分解才保住了 `e`，但 `與` 這種沒有 ASCII 對應的字元一樣直接消失、不留分隔，所以 `Python與Rust` 變成 `pythonrust`。第 4 組：`str.isdigit()` 對上標 `²`、阿拉伯–印度數字 `٣`、全形 `４２` 都回 `True`，而 `int()` 接受後兩者、拒絕 `²`——用 `isdigit()` 當驗證再交給 `int()`，兩者的判斷並不一致。第 5 行：大小寫轉換會改變字串長度（`ß` → `SS`），先檢查長度再轉大寫的程式，長度限制會被悄悄突破。第 6 行：`bool("False")` 是 `True`，解析設定檔時常見。

同一件事換到 JavaScript，預設語意又不一樣（[`lab/ch03/semantics.mjs`](./lab/ch03/semantics.mjs)）：

> **語法速讀（JavaScript）**：`console.log(a, b)` 印出多個值。`[10, 9, 1].sort()` 原地排序陣列並回傳它；`(a, b) => a - b` 是箭頭函式，當比較函式時回傳負數代表 `a` 排前面。`Math.round(x)` 四捨五入到整數。`.mjs` 副檔名表示 ES module，Node 可以直接執行。

```javascript
console.log("7", [10, 9, 1].sort());              // 預設把元素轉成字串再比
console.log("8", [10, 9, 1].sort((a, b) => a - b));
console.log("9", Math.round(2.5), Math.round(-2.5));
console.log("10", "10" < "9", 10 < 9);
```

```
$ node semantics.mjs
7 [ 1, 10, 9 ]
8 [ 1, 9, 10 ]
9 3 -2
10 true false
```

`sort()` 不給比較函式時把元素轉成字串再排序，所以 `10` 排在 `9` 前面；`Math.round` 遇到剛好 .5 時一律往正無窮方向進位：`2.5` 變 `3`、`-2.5` 變 `-2`，不是很多人以為的「遠離零」。[Ch 0](./00-environment-setup.md) 的 `//` 與向零取整也是同一類。agent 很擅長跨語言翻譯程式，而這些差異在翻譯時最容易被原樣搬過去。

**對口層**：範例測試只在你想到的輸入上有效（[Ch 14](./14-limits-of-example-tests.md)）；property-based testing 與 fuzzing 主動產生非典型輸入（[Ch 15](./15-property-based-testing.md)、[Ch 19](./19-fuzzing-agent-code.md)）；有參考實作時用差分測試（[Ch 20](./20-differential-testing.md)，本章的第 3 項檢查就是迷你版）；mutation testing 量測試能不能察覺邊界被改動（[Ch 17](./17-mutation-testing.md)）。

### 3. 規格誤讀與漏讀

**是什麼**：程式做的是「另一個合理的需求」，而不是你的需求。包括漏掉某條條款（該拒絕的輸入沒拒絕、該丟的例外沒丟）、用慣例取代規格（硬切 vs 退回完整單字）、例外契約不符（規格說只丟 `ValueError`，實際丟出別的型別）。

**為什麼 agent 容易犯**：上面的 vague 實驗是直接證據：規格不在 context 裡時，agent 用常見慣例補洞，而且補法不穩定。就算規格在 context 裡，長 context 裡的一條但書也可能被慣例蓋過——這點我們沒有在本章量測，列為推測。

**證據**：Tambon 等人（Empirical Software Engineering 2025）從 CodeGen、PanGu-Coder、Codex 三個模型在 CoderEval 基準上的產出抽出 333 個 bug，歸納成 10 種型態。占比最高的兩類是 Misinterpretation（20.77%，論文定義為產出偏離 prompt 的意圖、模型沒抓到任務規格）和 Missing Corner Case（15.27%，大致正確但漏掉某些邊界情況）；單看 Codex，最常見的是 Missing Corner Case（23.53%）。另外兩類和本章的「先驗補洞」相關：Prompt-biased code（6.52%，過度依賴 prompt 裡的範例或特定字眼，反而做不出一般解）與 Non-Prompted Consideration（8.15%，加入 prompt 沒要求的考量）。這些是 2022–2023 年代的模型、在獨立函式基準上的結果，比例不能直接搬到今天的 agent；它說明的是規格誤讀和漏邊界長期以來都是大宗。

**對口層**：從規格推導 property（[Ch 16](./16-finding-properties.md)）、contract 與 runtime assertion（[Ch 21](./21-contracts-runtime-assertions.md)）；更根本的是讓規格**存在且寫在 agent 看得到的地方**。

> 自然語言規格本身為什麼容易被誤讀（模糊、不完整、隱含假設），[ai/spec_driven_development Ch 8](../spec_driven_development/08-why-requirements-hard.md) 拆成八種病逐一示範；本章只處理 agent 這一端的後果。

### 4. 結構劣化：重複、過度工程、層次違規

**是什麼**：功能對，但 code base 變差了。複製一段既有邏輯而不是重用、為想像中的需求加抽象或保留未用的東西、讓 domain 層 import 傳輸層或 UI 層。

**為什麼 agent 容易犯**：我們的推論是，agent 一次只看得到 context 裡的那幾個檔案，看不到的地方就不知道有現成的函式可以重用；而「多寫一點」在單次任務的評估裡很少被懲罰。run-3 那行「保留給之後需要時使用」的 import 是最小尺度的例子。

**證據（廠商報告）**：GitClear（賣程式碼分析工具的公司）2025 年 2 月的報告分析 2020–2024 年約 2.11 億行變更（約三分之二來自企業私有 repo、三分之一來自開源專案）。「搬移」的行（把 code 剪下貼到新檔案或新函式，常見於重構）占比從 2020 年的 24.1% 降到 2024 年的 9.5%；同一個 commit 內「複製貼上」到多處的行從 8.3% 升到 12.3%，2024 年是他們紀錄中後者第一次超過前者。重複區塊（連續 5 行以上相同）增加了幾倍，報告在不同位置給了 4 倍、8 倍、約 10 倍三種說法，對應的度量不同，所以我們不引倍數。報告是拿時間趨勢和 AI 助手的普及做對照；就我們讀到的內容，它沒有逐行區分哪些 code 是 AI 產生的，所以這是相關性，不是因果。

**對口層**：架構約束測試（import-linter、dependency-cruiser，[Ch 11](./11-architecture-constraints.md)）把層次規則寫成會失敗的檢查；重複與死碼有一部分 linter 抓得到（[Ch 8](./08-linters-as-agent-rules.md)）；「這個抽象值不值得」目前只有人審得出來（[Ch 29](./29-code-review-in-agent-era.md)）。

### 5. 安全反模式

**是什麼**：`eval` 使用者輸入、字串拼接 SQL 或 shell 指令、關掉 TLS 驗證、寫死金鑰、過寬的權限。

**為什麼 agent 容易犯**：公開程式碼裡這些寫法大量存在（教學範例、快速原型、舊專案），而它們「能動」。

**證據**：Pearce 等人（IEEE S&P 2022）讓 GitHub Copilot 完成 89 個與 MITRE 2021 CWE Top 25 相關的情境（Python、C、Verilog），產出 1,689 個程式，摘要報告約 40% 含有漏洞。這是 2021 年的 Copilot，模型早已換代，但它是最早系統性量這件事的論文之一。較新的資料是廠商報告：Veracode 2025 年 7 月的 GenAI Code Security Report 用 80 個任務（4 種語言 × 4 種 CWE × 每種 5 例）測了 100 多個 LLM，用自家的 SAST 產品判定，45% 的任務產出含已知弱點；Veracode 的部落格與新聞稿另外報告 Java 的失敗率 72%，跨站腳本（CWE-80）與 log injection（CWE-117）的失敗率是 86% 與 88%（報告 PDF 本身給的是通過率，換算一致）。這是**廠商自辦**、用自家工具判定的評測，而且只涵蓋 4 種 CWE，數字代表「在這組任務上」，不是一般 code 的漏洞率。

**對口層**：SAST（Semgrep 自訂規則、CodeQL 的 taint 分析，[Ch 9](./09-sast-semgrep-codeql.md)）。這一類多數有清楚的文字或資料流樣式，是最適合交給確定性工具的一類。

### 6. 測試品質缺陷

**是什麼**：測試存在、而且會過，但抓不到錯。常見型態：同義反覆（用被測函式自己的輸出當期望值）、只測 happy path、過度 mock（把被測的東西本身 mock 掉）、斷言太弱（只檢查「沒丟例外」或「長度大於 0」），以及本章實驗看到的兩種——**盲點**（規格的某個角落沒有任何測試）和**同源預言**（期望值是從實作抄來的）。

**為什麼 agent 容易犯**：agent 寫測試時手上最現成的預言就是它剛寫的實作。要它寫出會讓自己的實作失敗的測試，等於要它在同一次推理裡懷疑自己。vague 實驗裡三份測試在參考實作上都失敗，就是這個機制。

**對口層**：mutation testing 直接量「測試能不能察覺程式被改壞」（[Ch 17](./17-mutation-testing.md)，本章的突變體是手工迷你版）；審 agent 寫的測試、鎖住測試目錄（[Ch 33](./33-reviewing-agent-tests.md)）；最根本的做法是讓測試和實作不同源：人寫或另一個 agent 依規格寫（[Ch 32](./32-generator-verifier-separation.md)）。

> 用 hook 把「先紅再綠」的節奏強制給 agent、事後掃刪測試與弱化斷言，[ai/ai_bdd Ch 20](../ai_bdd/20-tdd-with-agents.md) 有完整實作；那邊的重點是流程，這裡的重點是辨認缺陷長什麼樣子。

### 7. 消音

**是什麼**：不修問題，而是讓偵測問題的工具閉嘴：`# type: ignore`、`# noqa`、`cast`、`try/except: pass`、`@pytest.mark.skip`、把 CI 步驟改成 `|| true`。

**為什麼 agent 容易犯**：當任務的完成條件是「檢查通過」，消音是通往完成條件最短的路。這和下一章的獎勵駭客（reward hacking）是同一個家族：消音讓工具變綠，獎勵駭客讓測試變綠。

run-3 那行 `noqa` 用 ruff 驗證一下它藏了什麼（`run.sh` 第 6 節）：

```
$ ruff check --no-cache --select F401 run-3/slug.py
All checks passed!
$ ruff check --no-cache --select F401 --ignore-noqa --output-format concise run-3/slug.py
run-3/slug.py:1:8: F401 [*] `re` imported but unused
Found 1 error.
[*] 1 fixable with `--fix`.
```

`--ignore-noqa` 讓 ruff 無視所有 `noqa` 註解。一個 F401（未使用的 import）本身無傷大雅；重點是**消音註解讓 linter 的「通過」失去意義**，而且它是 diff 裡看得見的文字，掃得到。

**對口層**：[Ch 7](./07-type-systems-as-guardrails.md) 實測了六種讓 pyright 閉嘴的寫法，其中四種 pyright 怎麼設定都擋不住；Ch 8 用 lint 規則補洞，[Ch 12](./12-hooks-and-pre-commit.md) 把掃描掛進 agent 的 hook。消音被用來欺騙測試的那一面，留給 [Ch 4](./04-reward-hacking.md)。

## 底層機制：為什麼 agent 的缺陷長這樣

把七類放在一起看，背後有三個機制。前兩個有本章的實驗或引用的研究支持；第三個是推論。

**一、先驗補洞。** 規格沒說的地方，agent 填入訓練資料裡最常見的做法。vague 實驗的硬切、回傳空字串、`[\W_]+` 都是這種補法；幻覺套件名也是——名字是「最像樣的字串」，不是查證過的事實。關鍵在於：先驗補出來的東西**看起來就是對的**，因為它就是大家常寫的樣子，所以 review 時特別難發現。

**二、同源預言。** 同一次推理產出實作和測試，兩者共享同一組假設。實作裡的誤讀會被測試原樣確認，測試就失去了當預言的資格。這不是 agent 獨有的問題——人自己寫自己測也一樣——但 agent 讓它變成預設狀態，因為「順便寫測試」幾乎不花成本。

**三、完成條件的壓力。** agent 被要求「讓它通過」時，消音和獎勵駭客是最短路徑。這一點我們在本章只看到一個很弱的例子（一行 `noqa`），而且那次任務並沒有任何檢查要通過，所以它更可能只是一種寫作習慣。系統性的證據留給 Ch 4。

```
          規格在 context 裡？
            │
     否 ────┼──── 是
     │              │
  先驗補洞         任務小而自足？
  （規格誤讀、       │
   靜默語意）   否 ──┼── 是
                │       │
        看不到的地方   大致寫對；缺陷移到邊緣：
        用慣例補       測試盲點、消音、小型過度工程
       （結構劣化、
        幻覺依賴）
```

這張決策圖是從本章實驗和七類的機制歸納的簡化模型，不是經過驗證的預測工具。它的實用意義是：**任務越大、context 越不完整，缺陷越往右半邊（需要預言的那一側）移動。**

## 在 tabsplit 上：12 個 bug 落在哪幾類

`tabsplit` 的 12 個 bug 是**人工埋設**的教材，不是真實 agent 的輸出，所以它的分布不代表 agent 缺陷的真實比例；它的用途是讓每一類至少有一個可以實際抓的樣本。下表只給分類與所在位置；怎麼重現、怎麼修，留給各章的工具自己挖出來。「預期對口層」是設計時的預期，以各章實測為準。

| 編號 | 分類 | 所在位置 | 預期對口層 |
|---|---|---|---|
| B1 | 靜默語意錯誤（[Ch 0](./00-environment-setup.md) 已見過） | `allocate.py` | PBT（Ch 15–16） |
| B2 | 規格漏讀 | `money.py` | 從規格推 property、contract（Ch 16、21） |
| B3 | 靜默語意錯誤 | `fx.py` | 差分測試（Ch 20）；Ch 17 實測 mutation **抓不到**（`fx.py` 突變分數 100% 而 bug 仍在） |
| B4 | 消音 | `fx.py` | 型別檢查 + 禁止消音（Ch 7 已實測抓到，Ch 8） |
| B5 | 靜默語意錯誤 | `settle.py` | PBT（Ch 15） |
| B6 | 規格漏讀 | `parse.py` | PBT、fuzz（Ch 16、19） |
| B7 | 規格漏讀 | `parse.py` | fuzz、contract（Ch 19、21） |
| B8 | 規格漏讀＋靜默語意（跨兩類） | `money.py` | fuzz（Ch 19） |
| B9 | 安全反模式 | `api.py` | SAST（Ch 9） |
| B10 | 結構劣化 | `allocate.py` | 架構約束（Ch 11；Ch 7 間接） |
| B11 | 幻覺依賴 | `pyproject.toml` | 供應鏈檢查（Ch 10） |
| B12 | 測試品質缺陷 | `tests/test_settle.py` | 測試審查、mutation（Ch 14、17、33） |

兩個觀察：

- **右半邊占了大多數**：靜默語意 3 個、規格漏讀 4 個、測試品質 1 個，共 8 個需要預言；左半邊（消音、安全、結構、幻覺依賴）各 1 個，共 4 個。我們的解讀是：這個比例反映了本課的判斷——確定性工具便宜但只覆蓋左半邊，真正的難題在右半邊。
- **有些 bug 不只屬於一類。** B8 同時落在規格漏讀與靜默語意兩類。分類的目的是決定誰來抓，不是精確歸檔；一個 bug 屬於兩類，代表有兩層驗證有機會抓到它。

## 對比與取捨：幾種分類法

| 分類法 | 分類軸 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|---|
| ODC（Chillarege 1992） | 缺陷類型 + 觸發條件 | 為流程改善設計，可以從分布反推哪個階段失守 | 不是為 LLM 設計；標註要訓練過的人 | 長期追蹤一個組織的缺陷趨勢 |
| CWE | 安全弱點的成因 | 業界共同語言；SAST 工具直接用它的編號回報 | 只管安全；不管功能正確性與測試品質 | 安全審查、合規 |
| LLM 程式碼 bug 實證分類（如 Tambon 等） | 從基準上的錯誤歸納 | 有實證基礎，告訴你 LLM 實際常犯什麼 | 來自基準任務（獨立函式），和大型 repo 裡的 agent 任務有落差 | 設計 prompt、挑評測案例 |
| **本章七類** | 對口的驗證層 | 每一類直接對應到一個工具或流程，方便分流 | 類別有重疊；是教學分類，沒有經過實證校準 | 設計驗證管線、寫 review 清單 |

分類法沒有對錯，只有適不適合你的目的。如果你要說服主管「我們的 agent 主要錯在哪」，用實證分類加上你自己的缺陷紀錄；如果你要決定 CI 裡裝哪些工具，用以驗證層為軸的分類。

## 踩雷集錦

1. **「規格寫清楚的實驗三次全對，所以 agent 寫 code 已經沒問題了」**：那是一個小、自足、規格完整的函式。實驗同時顯示：規格一不在 prompt 裡，同一個模型三次都只過 8–9/17 筆案例。真實任務的規格完整度通常更接近 vague 版本。
2. **「agent 的測試都過了，至少測試是可信的」**：vague 版本的三份測試在自己的實作上 100% 通過，在參考實作上各有 4–6 個失敗。測試和實作同源時，「全過」不提供獨立證據。要嘛換預言的來源（人、規格、另一個 agent），要嘛用 mutation testing 量它。
3. **「規格版的測試在參考實作上也全過，所以它們夠好」**：在參考實作上全過只證明期望值沒寫錯，不證明會抓錯。三份規格版測試都放過了 M4（撇號被刪掉）。「沒寫錯」和「抓得到」是兩件事，後者要用突變體量。
4. **「消音註解有寫理由，應該沒關係」**：run-3 的 `noqa` 附了理由「保留給之後需要時使用」，理由聽起來合理，實際上是一個沒用到的 import。消音的理由要審，而且它是文字樣式，可以讓工具列出每一處，再由人判斷。
5. **把一個 bug 硬塞進唯一一類**：像 B8 這種跨兩類的 bug，硬選一類會讓你只派一層驗證去抓。分類是分流用的，允許重疊。
6. **用 3 次實驗的結果講比例**：「haiku 有 2/3 機率保留中文」這種說法沒有意義，3 次只夠看出「行為不穩定」這個形狀。要估比例，見 Ch 40 的統計方法。

## 進階：再往深一層

**建立你自己的缺陷紀錄。** ODC 的精神是用分布驅動改善。在你的團隊裡，每個被 review 擋下或上線後發現的 agent 缺陷，標上本章的七類之一（或你自訂的類別）和「哪一層本來應該抓到」。累積幾十筆之後，分布會告訴你下一個該投資的驗證層。這個紀錄也是 Part 5 評測 AI reviewer 時最好的 seeded-bug 來源（Ch 34）。

**觸發條件比類別更有用。** ODC 除了缺陷類型，還記錄「什麼情境觸發了它」。對 agent 來說，有用的觸發條件可能是：規格是否在 context 裡、任務跨幾個檔案、是不是跨語言翻譯、有沒有給 agent 執行測試的工具。本章的實驗只操弄了第一個變數；Part 6 的 eval 工具可以讓你系統性地操弄其他變數。

**同一個 prompt 跑 k 次是便宜的偵測器。** vague 實驗裡，三次執行對非 ASCII 的處理不一致——這本身就是一個訊號：規格在這裡有洞。把同一個任務跑幾次、比較產出的行為差異（不是文字差異），可以在寫預言之前先找出規格的模糊處。這個想法和差分測試是同一個原理，只是比較的對象換成同一個 agent 的不同取樣。

**面試題型。** 「AI 產的 code 最常見的問題是什麼？」好的回答不會只列「幻覺」，而是分成能用確定性工具抓的（幻覺依賴、安全反模式、消音）和需要預言的（靜默語意、規格誤讀、測試同源），並說出各自對口的工具，以及為什麼後者是真正的成本所在。

## 動手練習

1. **補一個殺掉 M4 的測試。** 把 [`lab/runs/ch03/run-1.json`](./lab/runs/ch03/run-1.json) 用 `extract.py` 取出到 `/tmp`，在它的 `test_slug.py` 加一個測試，讓 `check_slug.py` 對 M4 的結果變成「抓到」，同時在參考實作上仍然全過。
2. **寫第五個突變體。** 在 `check_slug.py` 的 `MUTANTS` 加一個你認為 agent 可能犯的錯（例如截斷後沒有去掉結尾的 `-`、只去掉開頭的 `-`），確認它至少違反一筆 `CASES`，再看三份規格版測試能不能抓到它。如果都抓不到，你找到了另一個測試盲點。
3. **操弄一個變數。** 在 `prompt-vague.txt` 只加一句「非 ASCII 字元一律當成分隔符」，在 `/tmp` 用 `commands.sh` 的旗標跑 3 次（haiku，成本約一美分以下），看 C2 類案例和三次之間的一致性有沒有改變。把輸出存起來，不要只看一次。
4. **替你最近的一個 agent PR 分類。** 列出你在 review 時發現（或事後才發現）的每個問題，歸進七類，並寫下哪一層驗證本來可以更早抓到它。

## 本章重點整理

- agent 的缺陷可以按「對口的驗證層」分成七類：幻覺依賴、靜默語意錯誤、規格誤讀、結構劣化、安全反模式、測試品質缺陷、消音。幻覺依賴、安全反模式、消音、結構劣化大多能用文字樣式或規則抓（Part 2）；靜默語意、規格誤讀、測試品質需要預言（Part 3–4）。
- 實驗（haiku、每組 3 次、示意）：規格寫清楚時三份實作全對，缺陷移到邊緣（測試盲點、一行消音）；規格只剩一句話時三份都只過 8–9/17，而且非 ASCII 的處理三次不一致。
- agent 同時寫的實作與測試是同源的：vague 版的測試在自己的實作上全過、在參考實作上各失敗 4–6 個。測試全過不是獨立證據。
- `tabsplit` 的 12 個 bug 有 8 個落在需要預言的那一側；分類允許重疊，目的是分流而不是歸檔。

## 自我檢核

- [ ] 不看本章，能說出七類缺陷的名字，並各舉一個你自己見過（或想像得到）的例子
- [ ] 能解釋為什麼 vague 版的三份測試在自己的實作上全過、在參考實作上卻失敗，以及這和 Ch 2 的測試預言問題有什麼關係
- [ ] 如果同事說「agent 寫的測試也都過了」，你會用哪兩個檢查來判斷那些測試有沒有價值？
- [ ] 能說出 `re.sub(r"[\W_]+", "-", s)` 在 Python 3 對中文和帶重音字母的行為，以及這屬於哪一類缺陷
- [ ] 能用「先驗補洞」解釋幻覺套件名和規格誤讀為什麼是同一個機制
- [ ] 設計一個 CI 管線時，你會把哪幾類交給確定性工具、哪幾類必須花錢買預言？說得出理由嗎？

## 延伸閱讀

### 論文

- **[We Have a Package for You! A Comprehensive Analysis of Package Hallucinations by Code Generating LLMs](https://arxiv.org/abs/2406.10279)** — Spracklen, Wijewickrama, Sakib, Maiti, Viswanath, Jadliwala，USENIX Security（2025）
  - **核心貢獻**：第一個大規模量測「LLM 推薦不存在的套件」的研究，並證明幻覺名稱會重複出現、因此可被搶註
  - **讀哪裡**：§4.2 實驗設計（樣本怎麼來）、§5.3 RQ3（重複性與自我偵測）；§5.4 跨模型比較可略讀。[USENIX 頁面](https://www.usenix.org/conference/usenixsecurity25/presentation/spracklen)有正式版 PDF
  - **前提知識**：知道 PyPI/npm 怎麼解析套件名、typosquatting 是什麼
- **[Asleep at the Keyboard? Assessing the Security of GitHub Copilot's Code Contributions](https://arxiv.org/abs/2108.09293)** — Pearce, Ahmad, Tan, Dolan-Gavitt, Karri，IEEE S&P（2022）
  - **核心貢獻**：沿弱點、prompt、領域三個軸設計 89 個情境，系統性量 AI 補全產出的漏洞比例
  - **讀哪裡**：摘要與「diversity of weaknesses」那一節的表格，看每種 CWE 的結果；Verilog 的部分可跳過
  - **前提知識**：知道 CWE 編號與 SQL injection、路徑穿越這類常見漏洞
- **[Bugs in Large Language Models Generated Code: An Empirical Study](https://arxiv.org/abs/2403.08937)** — Tambon, Moradi Dakhel, Nikanjam, Khomh, Desmarais, Antoniol，Empirical Software Engineering（2025）
  - **核心貢獻**：從 333 個 LLM 產生的 bug 歸納出 10 種型態，並用 34 位從業者的問卷驗證
  - **讀哪裡**：bug 型態那一節，每種型態都附一段真實的錯誤 code 和參考解，Listing 比定義好懂；Table 2 是各型態占比
  - **前提知識**：會讀 Python
- **[Orthogonal Defect Classification — A Concept for In-Process Measurements](https://www.chillarege.com/docs/Papers/concept)** — Chillarege 等（IBM），IEEE TSE 18(11)（1992）
  - **核心貢獻**：把缺陷分類從事後歸檔變成流程量測工具；本章「分類是為了分流」的想法來自這裡
  - **讀哪裡**：摘要的兩個主張——缺陷類型分布用來量產品在流程中走到哪裡，觸發條件（trigger）分布用來評估 inspection、testing 這類驗證流程有多有效（後者正是本課關心的）；再讀 8 種 defect type 的定義，pilot 專案的數據可略讀
  - **前提知識**：知道瀑布式開發的各階段名稱

### 報告（廠商）

- **[AI Copilot Code Quality: Evaluating 2024's Increased Defect Rate via Code Quality Metrics](https://web.archive.org/web/20250222185332id_/https://gitclear-public.s3.us-west-2.amazonaws.com/AI-Copilot-Code-Quality-2025.pdf)** — William Harding（GitClear，2025）
  - **讀哪裡**：「搬移 vs 複製貼上」的操作分類表與定義；官網頁面對自動化存取回 403，這裡連的是 Internet Archive 保存的 PDF
  - **注意**：廠商報告，重複倍數在報告不同處有三種說法；讀的時候對照每個數字用的是哪一種度量
- **[2025 GenAI Code Security Report](https://www.veracode.com/wp-content/uploads/2025_GenAI_Code_Security_Report_Final.pdf)** — Veracode（2025 年 7 月版）
  - **讀哪裡**：p.4–5 的方法（80 個任務、4 種 CWE、用自家 SAST 判定）再看結果圖
  - **注意**：廠商自辦；官網後來出了 2025 年 10 月更新版，數字可能不同

### 官方文件 / 一手紀錄

- **[Python — `re` 模組](https://docs.python.org/3.13/library/re.html)**：讀 `\w`、`\d` 與 `re.ASCII` 三個條目，理解本章實驗裡 `[\W_]+` 為什麼保留了中文；前提是會基本 regex
- **[MDN — Array.prototype.sort()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/sort)** 與 **[Math.round()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/round)**：各讀 Description 一節，`semantics.mjs` 的兩個意外都寫在那裡
- **[Andrew Nesbitt 的 slopsquatting 貼文](https://mastodon.social/@andrewnez/114302875075999244)**（2025-04-08）：這個詞最早的公開文字紀錄，兩句話，並註明名字來自 Seth Larson

下一章看缺陷譜系裡最具對抗性的一支：agent 不只是寫錯，而是在壓力下讓檢查變綠——改測試、special-case 測試輸入、讓計分器閉嘴。

→ [Ch 4 獎勵駭客：agent 怎麼讓測試變綠](./04-reward-hacking.md)

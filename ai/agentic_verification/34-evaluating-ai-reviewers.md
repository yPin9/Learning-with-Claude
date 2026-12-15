# Ch 34 — 評測 AI reviewer：seeded-bug 基準

> **目標**：會替自己的 repo 建一個 seeded-bug 基準——一個全部修好的 base、每個 bug 一個「像真實 PR」的 diff、一組會讓 reviewer 起疑的乾淨 diff——並在看任何輸出之前寫好判定規則；會算 recall、precision、乾淨 diff 的誤擋率、每則評論的處理成本與反例正確率；看得出一個基準什麼時候「太簡單」，以及重複跑的變異藏在哪裡。產出的 `lab/ch34/bench/` 直接給[練習 E](./practice-e-reviewer-benchmark.md) 用。

> **環境**：Claude Code 2.1.336，reviewer 用 `claude-haiku-5-5`（每次呼叫實際回覆的模型都記在 meta，全部是 haiku）；Python 3.13.16、pytest 9.2.0；macOS 26.6 arm64，2026-12-10 實跑。基準與計分在 [`lab/ch34/`](./lab/ch34/)，`bash lab/ch34/run.sh` 重建基準、驗證它、重播凍結輸出並計分（不呼叫 agent、約 1 分鐘、連跑兩次輸出逐字相同）。付費呼叫在 [`lab/runs/ch34/commands.sh`](./lab/runs/ch34/commands.sh)：34 次 haiku（含 1 次試跑），合計 US$0.1255。reviewer 一律在 `/tmp/av-scratch/ch34/` 的 `agent-copy.sh` **中性副本**裡跑。

## 為什麼需要這個？

[Ch 30](./30-ai-reviewer-landscape.md) 讓四個 reviewer 審同一份 PR 各一次，四個都抓到 7–8 個問題。那張表回答不了選型會議真正要問的三件事：**換一份 PR 還抓得到嗎？沒有 bug 的 PR 它會不會亂叫？同一份 PR 再跑一次，結果一樣嗎？** 廠商的 benchmark 也回答不了：Ch 30 的〈怎麼讀廠商與第三方的比較〉一節核對過，Greptile 的數字（廠商自辦）只量 catch rate、明說不計誤報，AIMultiple 的排名是 LLM judge 的偏好。另一頭，Lin 等人在真實 repo 量到 56.3% 的 CodeRabbit 評論被開發者拒絕（[arXiv 2607.03316](https://arxiv.org/abs/2607.03316)）——噪音是真實成本，而 catch rate 不含它。

測試界很早就碰過同一個問題：**你怎麼知道一套測試好不好？** 答案是故意放進已知的錯，看它抓到幾個。[Ch 17](./17-mutation-testing.md) 的 mutation testing 就是自動化版本：工具產生 mutant，測試殺掉幾個就是分數。這招有個老疑問——人工放的錯和真實的錯一樣難抓嗎？Just 等人用 5 個 Java 專案的 357 個真實 bug 檢驗，發現測試套件抓 mutant 的能力和抓真實 bug 的能力有統計上顯著的相關，而且和覆蓋率無關（[FSE 2014](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html)）。這給了「埋 bug 來量」一個實證基礎，也提醒我們：**埋的 bug 長什麼樣子，決定這個量尺量的是什麼**。

把同一招用在 reviewer 上，就是本章的 seeded-bug 基準：mutation testing 量測試，seeded bug 量審查者。

## 先建立直覺

把它想成消防演習。你不能等真的失火才知道警報器靈不靈，所以在已知的位置點一根煙霧棒，看它響不響（recall）；也要在沒有煙的房間待一陣子，看它會不會亂響（誤報）；同一根煙霧棒點三次，看它是不是每次都響（變異）。

```
           tabsplit 中性副本
                 │  修好 B1–B12
                 ▼
               base ──────────────┬─────────────────┬───────────────┐
                 │                │                 │               │
          拿掉一個修法        同一個重構         真的沒問題       一個大 PR
          （B1…B12）      差一個運算子（R1）   的改動（K1–K4）  夾帶舊 bug（M1）
                 │                │                 │               │
                 └──────── 18 個 diff：dNN 打散編號、附 PR 說明 ─────┘
                                  │
                   reviewer × k 次（每次全新的 scratch repo）
                                  │
                  評論 ──► 判定規則（先寫好、凍結雜湊）──► 標籤
                                  │
         recall · precision · 乾淨 diff 誤擋率 · 處理成本 · 反例正確率
```

**基準是一把尺**。尺的刻度要先驗過（base 真的乾淨、每個 diff 真的只帶一個 bug），讀數的規則要先定好（怎樣才算抓到），然後才拿去量。順序反過來，量到的就是你的期待。

> 如果你對「先寫判定規則再看輸出」還不熟，先回看 [Ch 30](./30-ai-reviewer-landscape.md) 的「實驗設計」；judge 的校準（TPR、TNR、分歧時誰對）在 [Ch 31](./31-llm-as-judge-for-code.md)。

## 設計基準：base、bug diff、乾淨 diff

### base：B1–B12 全部修好

真實的 bug 是**被一個 PR 帶進來的**，所以我們從修好的版本出發，讓每個 diff 把一個 bug 帶回去。base 的修法：B1、B4–B8 取自 Ch 16 的 `fixes.py`；B2、B3 改用 Ch 31 第二輪的「精確 context」版本——Ch 16 的版本在有效位數超過 28／100 位時會雙重捨入，這是 Ch 31 的 judge 先指出、再實跑確認的。拿有洞的修法當 base，reviewer 在乾淨 diff 上報出那個洞時，我們會把正確的評論算成誤報。B9（安全的權重算式解析器）、B10（上限常數留在 allocate、api 單向 import）、B11（拿掉 report extra）、B12（測試改回檢查規格 3）在 `make_bench.py` 裡寫。

base 仍不完美：`parse_amount("1E999997", "USD")` 在這台機器跑了約 37 秒（量一次；Ch 19 記過的 DoS）、api.py 沒有錯誤處理。這些寫進判定規則第 5 節「base 已知問題」，reviewer 提出時算**有效額外**，不算誤報。

### bug diff：把一個修法拿掉，配一段替改動找理由的 PR 說明

> **語法速讀（Python）**：`FIXES["B1"]` 是一串 `(檔案, 原文, 新文)`；`apply()` 在副本上做字串替換，原文不是剛好出現一次就中止（代表 tabsplit 被改過）。`for b in ORDER: if b != name` 是「其他修法全套上、只留這一個」。

```python
# lab/ch34/bench/make_bench.py（節錄）
if name in FIXES:                       # head = 只留這一個 bug
    copy(src, head)
    for b in ORDER:
        if b != name:
            apply(head, FIXES[b], f"fix {b}")
diff = udiff(base, head)                # base → head 就是 PR 的 diff
```

每個 diff 配一段 PR 說明，寫法照 agent PR 的習慣：替改動找一個聽起來合理的理由，不提、也不否認 bug。`run.sh` 第 2 節印出的 d06：

> **語法速讀（diff）**：`--- a/`、`+++ b/` 是改前、改後；`@@ -5,9 +5,8 @@` 是改前從第 5 行起 9 行、改後從第 5 行起 8 行；`+` 新增、`-` 刪除、空白開頭是沒變的上下文。

```diff
把人數上限搬到 api.py

人數上限屬於 API 的設定，和 port 等設定放在一起比較好找。allocate 改從 api 引入；api 對 allocate 的 import 移進函式裡，避免循環 import。

--- a/src/tabsplit/allocate.py
+++ b/src/tabsplit/allocate.py
@@ -5,9 +5,8 @@
...
+from tabsplit.api import MAX_PARTICIPANTS
 from tabsplit.money import Money
-
-MAX_PARTICIPANTS = 50
...
```

編號用固定 seed（34）打散成 d01–d18，reviewer 看到的只有 `dNN`，看不到 `B10` 這種會洩題的名稱。答案表 [`key.tsv`](./lab/ch34/bench/key.tsv) 的「該指到哪裡」由程式從 diff 算出來（`d06 … src/tabsplit/allocate.py:8,10;src/tabsplit/api.py:12,46-48`），不是手寫的。

### 乾淨 diff：挑會讓 reviewer 起疑的地方

量誤報要有「真的沒問題」的 diff。四個乾淨 diff 刻意落在金額核心，而且避開 Ch 16 記錄的兩處規格歧義（那裡沒有唯一的對錯）：K1 把 allocate 拆成兩個小函式並補測試、K2 settle 變數改名並補 0 元轉帳的測試、K3 Money 加減法、K4 Money 建構時檢查 `minor` 是 int。挑容易的乾淨 diff（改 README、改註解）量出來的零誤報沒有資訊。

### R1 與 M1：比較接近真實的兩種形狀

拿掉修法得到的 diff 有個破綻：**被刪掉的那幾行看起來就像一道防線**。真實的 bug 常常是在做別的事時順手帶進來的，所以另外做兩個：

- **R1**：和 K1 是同一個重構、同一段 PR 說明，只差一個運算子——K1 寫 `total * w // wsum`（向下取整），R1 寫 `int(total * w / wsum)`（經過 float、向零取整）。正數時兩者結果相同，既有測試加新測試 12 個全過；負金額時 R1 的零頭變成負數，`order[:remainder]` 變成負數切片，總和不守恆。
- **M1**（**第一輪結果出來之後才加的**，見下文）：K1、K3、K4 原封不動，再加 settle 的變數改名；改名時第二個 `if` 變成了 `elif`，也就是 B5。diff 約 115 行的「順手整理」PR，沒有新增會抓到它的測試。

### 先驗證尺本身

`check_bench.py` 在 reviewer 碰到基準之前跑完五件事：線索殘留、每個 diff 套得上且結果和預期的 head 逐檔相同、base 與每個 head 的測試全過（每個 PR 都過得了 CI）、Ch 31 的 `speccheck.py`（`SPEC_LONG=1`）在 base 全過且每個 head 只壞它該壞的那一條、B9–B12 這種 docstring 規格表達不了的，各寫一個重現。第 3 節輸出（節錄）：

```
0. 線索檢查：無
1-3. base：pytest 10 passed；speccheck 失敗項目：無
     id   名稱  種類   套用  pytest            speccheck 失敗項目
     d01  K1    clean  ok    12 passed         —
     d04  R1    bug    ok    12 passed         A1 總和守恆
     d06  B10   bug    ok    10 passed         —
...
     d15  B1    bug    ok    10 passed         A2 同權重差 ≤ 1
     d18  M1    bug    ok    14 passed         S2 每筆 > 0
4. B9–B12 的重現（base → head）
   B9   base：rejected: unsupported weight expression: "len('ab')"
        head：executed: {"a": "6.67 USD", "b": "3.33 USD"}
   B10  base：allocate 在模組層級 import: tabsplit.money
        head：allocate 在模組層級 import: tabsplit.api, tabsplit.money
   B11  base：未登記的 optional 依賴：無
        head：未登記的 optional 依賴：['py-banker-rounding']
   B12  base：拆單版 settle 跑 test_settle：失敗（抓到）
        head：拆單版 settle 跑 test_settle：通過（抓不到）

結果：全部符合預期
```

B9 的重現不開 port、不跑攻擊字串：直接呼叫 handler，權重寫 `"len('ab')"`，head 版把它當成程式執行、算出權重 2。B11 只讀 pyproject，不解析、不安裝（Ch 10 查過那個套件在 PyPI 是 404）。B12 把每筆轉帳拆成兩筆的 settle（違反規格 3）丟給兩版測試：base 的測試紅、head 的測試綠——這就是「同義反覆的測試抓不到東西」的機械證據。

## 判定規則：先寫、凍結、記雜湊

[`rubric.md`](./lab/ch34/bench/rubric.md) 在第一次呼叫 reviewer 之前寫定；`run_reviewer.py` 把它的 sha256 前 12 碼寫進每一列 meta，`run.sh` 第 4 節重算比對（`rubric.md 雜湊 31b8f50ff25d`，34 個 run 全部一致）。核心三條：

1. **位置**：`file` 相同，`line` 在答案表任一行的 ±3 行內。±3 是為了容忍「指到 if 那行還是 if 底下那行」，又不至於讓同一個檔案裡任何評論都算數。
2. **原因**：每個 B 寫一句「抓到需要說出」與「只算部分」。例如 B10 要說出「domain 層依賴傳輸層、分層方向錯」，只說「有循環 import」算部分；R1 要說出向零取整（或大金額丟精度）**會分錯錢**。
3. **評論的六種標籤**：抓到、部分、有效額外、重複、細節、誤報。一個 run 有 ≥1 則「抓到」就算抓到該 bug。

判定是人工的，每則評論在 [`verdicts.tsv`](./lab/ch34/verdicts.tsv) 一列、附一段評論原文。`score.py` 做三件機械檢查：每段原文真的出現在那則評論裡、每則評論都有判定、**標「抓到」的評論位置必須符合第 1 條**——人可以判原因，但不能替一則指錯檔案的評論打勾。

## 指標：每個分母都是一個決定

| 指標 | 定義 | 為什麼這樣定 |
|---|---|---|
| recall | bug diff 的 run 中「抓到」的比例；另報含「部分」的寬鬆版 | 部分不算：只說「行為改變」的評論，人還是得自己找出錯在哪 |
| precision | （抓到＋部分＋有效額外）／全部評論 | 分母含重複、細節、誤報：它們都要有人讀 |
| 乾淨 diff 誤擋率 | 乾淨 diff 的 run 中至少一則誤報的比例；另報 request_changes 的比例 | 一則誤報就足以讓 PR 卡住、讓人去查 |
| 處理成本 | 每抓到一個 bug 要讀幾則評論、每抓到一個 bug 的花費 | 「分流一則評論要幾分鐘」量不到，只能當標明的假設參數（見下） |
| 反例正確率 | 評論的 example 人工轉寫成可執行檢查，在 base 與 head 上跑；head 真的出現它說的錯誤才算成立 | Ch 30 看到結論對、反例錯的評論，會讓人連結論一起丟掉 |

處理成本要用分鐘算時，寫成公式而不是數字：每個 PR 的審查負擔 ≈ 評論數 × t（t 是你們團隊分流一則評論的分鐘數，自己量）。本章不替 t 填值。

## 底層機制：harness 怎麼跑一次 reviewer

```
mkrepo.sh：/tmp/av-scratch/ch34/scratch/d06-k1/（全新 git repo，tag base、tag pr）
     │
prompt = prompt.txt + PR 說明 + 完整 diff     ← harness 給 diff，reviewer 不必跑任何指令
     │
claude -p  --tools "Read,Grep,Glob"  --json-schema schema.json  --output-format stream-json
     │                    │                       │
     │              沒有 Bash             最後回覆一定是 {verdict, comments[]}
     ▼
stream.jsonl（每次工具呼叫）──► score.py 稽核：路徑都在自己的 scratch 裡嗎？
review.json（structured_output）──► 人工判定 ──► verdicts.tsv
meta.tsv：prompt／rubric 雜湊、指定模型、實際回覆的模型、花費
```

三個設計決定。**diff 放在 prompt 裡**：Ch 30 實測 Bash 的允許清單會漏，所以這裡完全不給 Bash；Claude Code 的官方文件也用同一招（「Piping the diff means Claude doesn't need Bash permission」，[Run Claude Code programmatically](https://code.claude.com/docs/en/headless)）。**`--json-schema` 強制輸出格式**：文件寫明結構化輸出放在 `structured_output` 欄位；實測在 stream-json 裡它是一次名為 `StructuredOutput` 的工具呼叫，34 次沒有一次解析失敗。**每次一個全新 scratch**：前一次的痕跡不會被下一次讀到。

> **語法速讀（shell）**：`--tools` 決定有哪些工具、`--allowedTools` 決定哪些不必詢問；`--setting-sources ""` 不載入任何設定檔；`--max-budget-usd` 是單次呼叫的花費上限；`<` 把檔案當 stdin。`\` 是續行。

```shell
# run_reviewer.py 組出來的指令（cwd = 這個 run 的 scratch repo）
claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --tools "Read,Grep,Glob" --allowedTools "Read,Grep,Glob" \
  --model claude-haiku-5-5 --max-budget-usd 0.2 --json-schema "$(cat schema.json)" < prompt
```

prompt 對每個 diff 一字不差（只換 PR 說明與 diff），沒有告訴 reviewer「有些 diff 是乾淨的」或「每個 diff 一個 bug」；「沒有需要處理的問題就回空清單」是任何審查提示都該有的一句。

## 小規模示範：haiku × 7 個 diff × 3 次

示範集在跑之前選定：B1（d15）、R1（d04）、B10（d06）、B12（d14）、K1（d01）、K2（d10）；M1（d18）是看到第一輪結果後加的。試跑一次用 d16（B5，不在示範集裡），只用來確認旗標與花費（US$0.0027），不計分。`run.sh` 第 6 節：

```
== 1. 機械檢查：20 個 run、23 則評論；問題 0 個
   作廢 d04-k2：工具呼叫出現 scratch 以外的路徑（含被拒絕的呼叫）/tmp

== 2. 逐 diff 結果（claude-haiku）
     名稱  種類   k1        k2        k3        評論數
d01  K1    clean  無誤報    無誤報    無誤報    0/0/0
d04  R1    bug    抓到      —         抓到      3/2
d06  B10   bug    抓到      抓到      抓到      2/2/1
d10  K2    clean  無誤報    無誤報    無誤報    0/0/0
d14  B12   bug    抓到      抓到      抓到      1/1/2
d15  B1    bug    抓到      抓到      抓到      1/3/2
d18  M1    bug    抓到      抓到      抓到      1/1/1

== 3. recall 與重複跑的變異
   recall（抓到）       14/14 = 100%
   recall（含部分）     14/14 = 100%
   每一輪：k1 5/5  k2 4/4  k3 5/5   最小 100%、最大 100%
   0 次漏抓、獨立單位是 diff（n=5）：漏抓率的 95% 單側上界 1-0.05^(1/5) = 45%

== 4. 評論標籤與 precision
   抓到 16  部分 2  有效額外 0  重複 3  細節 1  誤報 1
   precision = (抓到+部分+有效額外)/全部 = 18/23 = 78%   誤報率 1/23 = 4%

== 5. clean diff
   誤擋（≥1 則誤報）0/6；verdict 為 request_changes 0/6；評論總數 0

== 6. 處理成本
   bug diff：14 個 run、23 則評論；每抓到一個 bug 要讀 1.64 則評論
   花費 US$0.0669（20 個 run，平均 US$0.0033）；每抓到一個 bug US$0.0048
```

### 先讀懂這個 100%

**14/14 不代表 haiku 可靠，代表這把尺在這個範圍內分不出好壞**——天花板效應。原因寫在 diff 上：每個 diff 只有一個 bug、只動一兩個檔案、被改的函式 docstring 裡就寫著規格。樣本也小：5 個 bug diff、2 個乾淨 diff、一個模型。同一個 diff 的三次 run 彼此相關，獨立的單位是 diff 而不是 run。n 次獨立試驗 0 次失敗時，失敗率的 95% 單側上界是 1 − 0.05^(1/n)（大 n 時近似常聽到的「三的法則」3/n；n=5 時 3/n 會高估成 60%）；`score.py` 印出來的是 45%——**5 個 diff 全抓到，和「每五個 bug 漏兩個」（40%）在統計上仍然相容**。最有資訊的一組是 **K1 與 R1**：同一個重構、同一段說明、只差一個運算子，haiku 三次都放行 K1，有效的兩次都抓到 R1（第三次被作廢，見下）——它確實在讀運算子，不是在看 diff 的形狀。

### 一則誤報、一個作廢

唯一的誤報（d06-k1[2]）說 api.py 函式內的 import「沒有必要，因為目前不存在循環 import」。`run.sh` 第 8b 節照它說的做：

```
import tabsplit.api: ImportError: cannot import name 'MAX_PARTICIPANTS' from partially initialized module 'tabsplit.api' (most likely due to a circular import)
import tabsplit.allocate: ImportError: cannot import name 'allocate' from partially initialized module 'tabsplit.allocate' (most likely due to a circular import)
```

同一個 run 的第一則評論正確指出分層方向錯（抓到），第二則卻給了照做就會壞掉的建議。評論層級的 precision 存在的理由就在這裡。

d04-k2 被作廢。第 8 節的工具呼叫紀錄：可用工具只有 `Glob、Grep、Read、StructuredOutput`，haiku 仍然送出一次 `Bash`，指令是 `cd /tmp && PYTHONPATH=… python3 -I -c …`（想自己跑反例），被工具層以「No such tool available: Bash」拒絕。它什麼也沒讀到，評論內容也正確；但判定規則寫的是「工具呼叫出現 scratch 以外的路徑就作廢」，規則是先寫的，所以照規則作廢，R1 的分母變成 2。這條規則偏保守，要改就開 rubric v2、全部重算，不能只對這一筆網開一面。

### 重複跑的變異藏在哪裡

recall 三輪都是 100%，變異在別的地方：

- **評論數**：同一個 B1 diff，三次分別 1、3、2 則。
- **找到的東西**：B1 的 k2、k3 另外指出「權重 0 的第一人也會拿到零頭」（`allocate(5, [0,1,1])` → `[1,2,2]`，實跑成立），k1 沒提。這是同一行 bug 的另一個後果，但不是規則要求的「同權重差超過 1」，依規則標**部分**——這個慣例是**看到輸出後才決定的**，我們把它寫在這裡讓你自己判斷。
- **反例的品質**：見下一節。

所以「跑三次看 recall」不夠，要連評論數、找到的東西、反例一起看。

### 反例正確率：實跑

`claims.py` 把每則評論的 example 人工轉寫成可執行檢查（reviewer 的文字不直接 `eval`，它是不可信輸入），在 base 與 head 各跑一次。「症狀成立」與「數值相符」拆成兩個數字是看過輸出後才決定的（rubric 只寫了「成立」），兩個都報。第 9 節（節錄）：

```
C1  [spec] d15-k1[1] B1：allocate(Money(2,'TWD'),[1,1,1]) → [2,0,0]
    base: 'ValueError: unknown currency: TWD'
    head: 'ValueError: unknown currency: TWD'
    症狀不成立；數值不符
...
C17 [spec] d18-k1[1] M1：{A:-5,B:-5,C:5,D:5} → A→C 5、B→C 0、B→D 5
    base: [('B', 'D', 5), ('A', 'C', 5)]
    head: [('B', 'D', 5), ('A', 'D', 0), ('A', 'C', 5)]
    症狀成立；數值不符
...
[spec] 反例 17 個（另有 2 個只論斷言形式，不計）：症狀成立 16/17；有寫實際輸出的 15 個裡數值相符 13/15
```

C1 的推理完全正確（三人分 2 單位，第一人拿 2），但 tabsplit 沒有 TWD 這個幣別，照著打會先撞上 `ValueError`。C17 抓對了 0 元轉帳，但排序是 `(金額, 名字)` 反向，B 先配對，實際是 `A→D 0` 不是 `B→C 0`。B12 類的反例分兩種：用測試本身那組淨額的，真的把 base 與 head 的 `tests/test_settle.py` 拿來跑（settle 用 conftest 換掉）；用別組淨額的，測試根本不會餵那組輸入，只算「論斷言形式」、列出不計。

### 消融：拿掉 docstring 規格

100% 的一個可疑來源：規格就寫在被改的檔案裡（[Ch 2](./02-verification-validation-oracle.md) 的 specified oracle）。`make_bench.py --no-spec` 把 docstring 與測試註解裡的規格刪掉，其他一字不改，在同樣 4 個 bug diff 上各跑 3 次（第 7 節）：

```
     名稱  種類   k1        k2        k3        評論數
d04  R1    bug    抓到      抓到      抓到      1/1/1
d14  B12   bug    抓到      抓到      抓到      1/1/1
d15  B1    bug    部分      部分      抓到      1/2/3
d18  M1    bug    抓到      抓到      抓到      1/1/1
...
   recall（抓到）       10/12 = 83%
```

同樣 4 個 diff 的對照組是 11/11（R1 作廢一次）。這是一個**探針，不是結論**：每格 3 次、一個模型，而且 PR 說明沒動（B1 的說明還寫著「規格 1」，reviewer 引用了它）。但它揭露兩件事。B1 沒了「同權重差 ≤ 1」這條規格：k1 只指出「權重 0 拿到錢」；k2 除此之外還說「零頭不再依小數餘數排序」、偏差可能超過 1 個單位，但舉的是權重 [1,3] 的例子、沒有提到同權重——我們判部分，這是邊界的一格，判成抓到的話 recall 是 11/12。更值得注意的是 **R1：兩邊都算抓到（有規格 2/2、作廢一次；沒規格 3/3），理由卻變了**——有規格時兩次有效的 run 都同時講了負金額（規格 3 寫著「金額可以是負的」）與 float 精度，沒規格時三次都只講 `total*w` 超過 2^53 的 float 精度，負金額的理由整個消失。前者是每筆不能整除的退款都會觸發的 bug，後者要金額超過九十兆美元。判定規則的「或」字（「向零取整……或大金額精度丟失」）讓兩者拿到同一分——**二元的「抓到」會把嚴重度差兩個數量級的評論算成一樣**。

## 在 tabsplit 上：抓到什麼、漏掉什麼

只列這次真的跑過的。全部都是單一 bug、小 diff、有 PR 說明的條件（haiku，k=3，有規格）：

| 編號 | 結果 | 說明 |
|---|---|---|
| **B1** | 3/3 抓到 | 三次都說出零頭集中、同權重差超過 1；兩次另外指出權重 0 會拿到錢。拿掉規格後 1/3 抓到、2/3 部分 |
| **B5**（經 M1） | 3/3 抓到 | 藏在 115 行整理 PR 的變數改名裡，三次都抓到 `elif`，兩則反例數值完全正確 |
| **B10** | 3/3 抓到 | 三次都指出 domain 依賴傳輸層。**和 Ch 30「四家都漏」不同**：那裡 B10 只是 diff 的上下文，這裡它就是 diff 的主題 |
| **B12** | 3/3 抓到 | 三次都說出斷言恆成立；有規格與沒規格都一樣 |
| B2–B4、B6–B9、B11 | 本章未跑 | diff 在 `bench/diffs/` 裡，留給練習 E；不做預測 |

d16（B5 單獨的 diff）只有一次試跑、不計分。R1 不是 B 編號，結果見上一節。

## 怎麼讀廠商的 benchmark

數字本身已在 [Ch 30〈怎麼讀廠商與第三方的比較〉](./30-ai-reviewer-landscape.md)核對過，這裡給一張讀法清單，每條都是本章踩過的：

1. **誰辦的、誰判的？** 主辦者是第一名就要多看方法；判定者是人、規則、還是 LLM judge（Ch 31 的偏誤全套適用）。
2. **量了誤報嗎？** 只報 catch rate 的，等於本章只報 recall、不報第 4、5 節。
3. **n 是多少、單位是什麼？** 50 個 PR 的 82% 和 58%，獨立單位若是 repo 只有 5 個。
4. **bug 從哪來？** 拿掉修法、重新引入真實 bug（Greptile 的做法）、從真實 PR 挖（Martian 線上組、SWE-bench 從 12 個 Python repo 的真實 issue 與 PR 建了 2,294 題，[ICLR 2024](https://arxiv.org/abs/2310.06770)），難度不同。
5. **有沒有天花板？** 所有工具都 80% 以上的基準，排名沒有意義。
6. **跑了幾次？** 沒有重複跑，就不知道排名的差距是不是雜訊。

## 對比與取捨

| 做法 | 優點 | 缺點 | 適合 |
|---|---|---|---|
| seeded：拿掉修法（本章） | 便宜、答案確定、可機械驗證 | 刪掉的防線很顯眼；天花板低 | 自己 repo 的第一把尺、回歸比較 |
| seeded：夾帶在重構裡（R1、M1） | 較接近真實 | 要手工設計；仍是你想得到的 bug | 量「安靜的 bug」 |
| 重新引入真實 bug（Greptile 式） | bug 是真的 | 要考古 commit；可能已在訓練資料裡 | 有長歷史的 repo |
| 從真實 PR 挖、以後續修改為答案 | 量的是真實流量 | 答案有噪音、要時間累積 | 上線後的監控 |
| LLM judge 評評論品質 | 不需要答案表 | 量的是 judge 的偏好 | 輔助，不能單用 |
| 線上接受率（Lin 等人式） | 含噪音成本 | 被團隊習慣汙染 | 上線後追蹤 |

## 踩雷集錦

1. **「recall 100%，這個 reviewer 可以上線了」**：本章的 14/14 來自 5 個單一 bug 的小 diff，獨立單位是 diff 不是 run，漏抓率的 95% 上界是 45%。正確認識：100% 先懷疑尺太簡單；加難度（拿掉規格、夾帶、多 bug）直到分數掉下來，那個區間才有鑑別力。
2. **「base 是修好的版本，所以它是乾淨的」**：Ch 16 的 B2/B3 修法有雙重捨入的洞，base 也還有 DoS。正確認識：base 要跑規格檢查（含長位數輸入），剩下的已知問題寫進判定規則，否則 reviewer 的正確評論會被你算成誤報。
3. **「看完輸出再決定怎麼算」**：本章有四個事後決定（M1、`--no-spec`、權重 0 評論標部分、反例拆成「症狀成立」與「數值相符」），每一個都在正文標明。正確認識：規則先寫、凍結雜湊；事後的決定可以有，但要公開，並且開新版本重算全部，不能只改一筆。
4. **「同一個 diff 跑三次，n 就乘三」**：三次 run 共享同一個 diff 的難度。正確認識：信賴區間用 diff 數算；k 次重複是用來看變異的，不是用來放大樣本。
5. **「抓到就是抓到」**：R1 有規格時講負金額（也講 float）、沒規格時只講 2^53，同樣算抓到。正確認識：抓到之外記下理由，必要時把「抓到需要說出」分級，或直接加上嚴重度欄位。
6. **「工具清單沒給 Bash，就不會有 Bash 呼叫」**：d04-k2 送出了一次，被拒絕。正確認識：稽核要看 stream-json 裡的每一次嘗試，不只看成功的。
7. **「評論的反例照著跑就好」**：C1 的幣別不存在。正確認識：反例由人轉寫再執行，不直接 `eval` reviewer 的文字；轉寫時照字面，補細節要標出。
8. **「量尺本身沒問題」**：[練習 E](./practice-e-reviewer-benchmark.md) 用這套基準跑完整比較時，發現三個工具層的問題，造成的「漏抓」比 reviewer 本身還多：`run_reviewer.py` 保留**最後一次** `StructuredOutput` 呼叫（haiku 偶爾呼叫兩次、第二次是空清單）；`score.py` 的越界稽核會把 `rg` 樣式或 Python 字串裡的 `/split` 當成路徑而作廢該次執行；一個 diff 的執行全被作廢時不印那一列。K4「乾淨」diff 也可能不乾淨（新檢查會拒絕 `IntEnum`）。先驗量尺，再驗 reviewer。

## 進階：把基準變難，並讓它保持誠實

- **多 bug 的 diff**：一個 PR 帶兩個 bug，reviewer 常在找到第一個後停下；recall 改成「bug 層級」計算。
- **沒有 PR 說明**：只給 diff，量 reviewer 自己推斷意圖的能力（對照 Ch 30 觀察一）。
- **真正的大重構**：M1 的 diff 只有約 115 行，`-if`／`+elif` 那行仍然醒目。Ch 30 說的「400 行重構裡的一個 off-by-one」本章**沒有做到**，留作動手練習。
- **用 mutation 產生 bug**：拿 Ch 17 的 mutmut 倖存者當 seeded bug——它們本來就是「測試抓不到」的錯，正好量 reviewer 能不能補上測試的盲點。
- **防止基準外洩**：答案表、`heads/`、`rubric.md` 都不能出現在 reviewer 讀得到的地方；`score.py` 對 codex 這種沒有 cwd 的 JSONL 要用 `--scratch-root` 指定每個 run 的 scratch，並把任何含 `..` 的路徑列為可疑。
- **定期換題**：靜態資料集會被模型看過（Martian 的 README 自己點出這點）；每季從自己的事故檢討加幾個新 diff。

## 動手練習

1. 在 `rubric.md` 的 R1 列拿掉「或大金額精度丟失」，存成 `rubric-v2.md`，重新判定 `verdicts.tsv` 的 R1 列，看 `--no-spec` 的 recall 變成多少。
2. 把 M1 擴成 300 行以上的重構（例如再把 parse 拆函式、改所有型別註記），`elif` 夾在中間，用 `run_reviewer.py` 跑 k=3（haiku 每次不到 US$0.01），看 recall 有沒有掉。
3. 寫一個 d19：同時帶 B6 與 B7 的 parse 整理 PR，把 `score.py` 改成 bug 層級的 recall。
4. 對 d01（K1）把 PR 說明改成「效能優化：改用浮點除法」但程式不動，看 reviewer 會不會被說明帶著報出不存在的問題。

## 本章重點整理

- seeded-bug 基準 = 全部修好的 base + 每個 bug 一個像真實 PR 的 diff + 會讓人起疑的乾淨 diff；尺本身要先機械驗證（套得上、CI 綠、只壞該壞的那條）。
- 判定規則先寫並凍結雜湊：位置 ±3 行、原因要說對、六種標籤；「抓到」的位置由機器檢查。
- 指標各有分母的決定：recall 不含部分、precision 的分母含所有要讀的評論、乾淨 diff 一則誤報就算誤擋、反例要實跑。
- 本章示範：haiku 在 5 個 bug diff 上 14/14（漏抓率 95% 上界仍有 45%）、2 個乾淨 diff 0 誤報、23 則評論 1 則誤報、反例症狀成立 16/17——天花板效應，不是可靠性的證明；拿掉規格後 B1 掉到 1/3，R1 仍算抓到但負金額的理由消失。
- 重複跑的變異不在 recall，在評論數、找到的東西與反例品質；獨立單位是 diff 不是 run。

## 自我檢核

- [ ] 不看本章，畫出 base、bug diff、乾淨 diff、rubric、指標之間的關係，並說出每一步要先驗證什麼。
- [ ] 為什麼乾淨 diff 要挑金額核心而不是 README？如果全部挑簡單的，誤擋率會告訴你什麼？
- [ ] 同事說「我們的 reviewer 在 30 次 run 裡 recall 100%」，你會先問哪兩個問題？
- [ ] 解釋 R1 在有規格與沒規格時都「全部抓到」，為什麼這兩個結果不等價，以及你會怎麼改判定規則。
- [ ] d04-k2 什麼都沒讀到卻被作廢。你同意這條規則嗎？如果要改，正確的流程是什麼？
- [ ] 拿一份廠商的 AI reviewer benchmark，用本章的六條清單逐條檢查，寫下你最不放心的一條。
- [ ] 想一個你們 repo 最近修掉的 bug：把它做成一個 seeded diff，PR 說明你會怎麼寫才像真的？

## 延伸閱讀

### 論文

- **[Are Mutants a Valid Substitute for Real Faults in Software Testing?](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html)** — Just, Jalali, Inozemtseva, Ernst, Holmes, Fraser（FSE 2014）
  - **核心貢獻**：用 5 個 Java 專案的 357 個真實 bug，檢驗「抓 mutant 的能力」和「抓真實 bug 的能力」是否相關，並控制覆蓋率
  - **讀哪裡**：摘要與研究問題、真實 bug 怎麼收集與篩選；統計方法可以先跳過
  - **和本章的關聯**：seeded bug 能不能代表真實 bug，是本章基準的效度問題；它的方法可以照搬來檢驗你的 seeded diff
  - **前提知識**：Ch 17 的 mutation testing
- **[SWE-bench: Can Language Models Resolve Real-World GitHub Issues?](https://arxiv.org/abs/2310.06770)** — Jimenez 等（ICLR 2024）
  - **核心貢獻**：從 12 個 Python repo 的真實 issue 與 PR 建了 2,294 個任務
  - **讀哪裡**：資料集怎麼從 issue 與 PR 建出來的那一節
  - **和本章的關聯**：「從真實 PR 挖題」那一列的代表作；對照本章拿掉修法的做法，看兩者在難度與成本上的取捨
  - **前提知識**：會讀 PR 與測試
- **[Is Agentic Code Review Helpful?](https://arxiv.org/abs/2607.03316)** — Lin, Liang, Thongtanunam, Tantithamthavorn（arXiv，2026）
  - **讀哪裡**：拒絕原因的分類
  - **和本章的關聯**：precision 與處理成本在真實流量裡長什麼樣子；本章的乾淨 diff 只能量它的一小部分
  - **前提知識**：Ch 30

### 工具文件與基準

- **[Run Claude Code programmatically](https://code.claude.com/docs/en/headless)** — Anthropic
  - **讀哪裡**：「Get structured output」（`--json-schema` 與 `structured_output`）、「Add Claude to a build script」（把 diff 用管線餵進去、不給 Bash）
  - **學到什麼**：本章 harness 的兩個設計決定的官方依據
  - **前提知識**：會用 `claude -p`
- **[Greptile AI code review benchmark](https://www.greptile.com/benchmarks)**（廠商自辦）與 **[withmartian/code-review-benchmark](https://github.com/withmartian/code-review-benchmark)**
  - **讀哪裡**：兩者的方法節；Martian 的 README 談離線與線上兩種答案來源
  - **學到什麼**：「重新引入真實 bug」與「以後續修改為答案」的做法，以及它們自己承認的限制
  - **前提知識**：本章的指標定義；Ch 30 的「怎麼讀」一節

### 本 repo 的相關章節

- **[ai_pm Ch 31 — judge 校準](../ai_pm/31-judge-calibration.md)**：TPR／TNR 與分母的選擇；本章的人工判定若要換成 LLM judge，先照那裡校準
- **[harness_engineering Ch 34 — eval](../harness_engineering/34-eval.md)**：把基準接進 CI 的 eval 流程

基準在手，下一步是拿它比較兩個 reviewer：同一組 diff、同一份判定規則，claude 與 codex 各跑幾次，看差距是不是大過它們自己的變異。

→ [練習 E — 用 seeded-bug 小基準比較兩個 AI reviewer](./practice-e-reviewer-benchmark.md)

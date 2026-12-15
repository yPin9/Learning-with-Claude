# Ch 46 — 團隊導入：成熟度模型、指標與反模式

> **目標**：能用一條五階的驗證成熟度階梯（ad hoc → 確定性護欄 → 強預言 → AI 審 + eval → 有條件自動合併）說出一個團隊現在在哪、每一階的進入條件是什麼、要付多少成本、擋得下哪一類缺陷；能挑出該量的指標並說出每個指標會怎麼被誤用；能把全課實測過的反模式對回章節；最後拿到一張「驗證層 × B1–B12」的總表和一份「實測推翻了哪些預期」的清單，當作你自己團隊導入時的地圖。

> **環境**：Python 3.13.16、pytest 9.2.0、Hypothesis 6.170.35、mutmut 3.10.0，macOS 26.6（arm64），2026-12-10 實跑。範例在 [`lab/ch46/`](./lab/ch46/)，`bash lab/ch46/run.sh` 一次重跑（scratch 建在 `/tmp/av-scratch/ch46/run/`；deps 層要連 PyPI）。本章**沒有呼叫任何 agent**，花費 US$0。秒數是在機器負載很高（load average 約 78，其他實驗同時在跑）時量的，只看相對大小。

## 為什麼需要這個？

前 45 章每章教一層驗證，每章結尾都問同一個問題：這層在 `tabsplit` 上抓到哪幾號、漏掉哪幾號。讀完之後最常見的反應有兩種，兩種都會讓導入失敗：

- **全部都要**：下週一把型別、linter、Semgrep、PBT、mutation、AI reviewer 同時打開。結果是 CI 一片紅、沒人知道先修哪個，兩週後有人加了 `continue-on-error`，一切回到原點。
- **挑最潮的**：先買一個 AI reviewer。[Ch 30](./30-ai-reviewer-landscape.md) 實測四家 reviewer 都漏掉 B10，而 [Ch 11](./11-architecture-constraints.md) 一個幾十行的 import-linter 合約就抓到了；跳過便宜的層去買貴的層，付了錢還留著洞。

團隊需要的是**順序**和**證據**：先做什麼、做到什麼程度算「做完」、怎麼知道做了有沒有用。本章把這三件事寫成一條階梯、一支自評腳本和一組指標。它們都不是業界標準——DORA 有能力模型、harness_engineering 有自主階梯，但就我們查到的範圍，還沒有一個被廣泛採用的「agent 驗證成熟度」量表。這條階梯是本課實測的整理，門檻都標了來源或寫明是本章的判斷。

## 先建立直覺

把驗證能力想成蓋房子：地基不穩，上面裝得再漂亮也會塌。每一層的地基是「下面那層**在運作**」，不是「下面那層**裝了**」：

```
 L4 有條件自動合併   某一類變更不經人審就合併；靠歷史證據與上線後驗證撐著
        ▲ 進入條件：風險政策 + CI gate + 該類變更的失敗率上界夠低 + 演練過回滾
 L3 AI 審 + eval     AI reviewer 與 agent 本身都被量過（基準、k 次、軌跡）
        ▲ 進入條件：reviewer 在 seeded-bug 基準上的漏抓率上界、eval 的通過率下界
 L2 強預言           property、差分、held-out、mutation：抓「看起來對」的錯
        ▲ 進入條件：每條規格有 property、mutation 分數過門檻、held-out 全過
 L1 確定性護欄       型別、linter、SAST、架構、依賴、hook、受保護路徑
        ▲ 進入條件：設定都在，而且 gate 在主幹上是綠的
 L0 ad hoc           範例測試 + 人看一看
```

兩條規則讓這條階梯有用：**不能跳階**（L2 的設定全裝了、L1 的 gate 紅著，你還在 L0），以及**每一階都同時要「設定在」與「報告說它在運作」兩種證據**。後面的自評腳本就是把這兩條規則寫成程式。

> 本章是 [Ch 5 信任模型](./05-trust-model.md)、[Ch 41 CI 分層 gate](./41-ci-layered-gates.md) 與 [harness_engineering Ch 42 漸進式落地](../harness_engineering/42-gradual-rollout-trust.md) 的收尾。三條階梯量不同的東西，下一節會對照。

## 驗證成熟度階梯：五階的條件、成本與射程

| 階 | 進入條件（摘要） | 成本（本課實測） | 擋得下（tabsplit） | 擋不下 |
|---|---|---|---|---|
| L0 ad hoc | 範例測試全綠 | 幾乎 0 | 什麼都沒有：10 passed、行覆蓋 72%，B1–B12 全在（[Ch 1](./01-verification-bottleneck.md)） | 全部 |
| L1 確定性護欄 | 型別、linter、SAST、架構、依賴檢查、hook、受保護路徑都設定好；gate 綠 | 每個 PR 3.9–5.4 秒（[Ch 41](./41-ci-layered-gates.md) T1）；一次性的成本是寫設定和清掉既有違規 | B4、B9、B10、B11（[練習 B](./practice-b-deterministic-guardrails.md)：各被兩層以上擋下） | 所有「型別正確、語法正常」的邏輯錯 |
| L2 強預言 | 每條規格有 property、算術核心有差分、seed 政策寫明、mutation 過門檻、held-out 全過 | 每個 PR 再加 24–37 秒（T2）＋ mutation 17–18 秒（T3）；寫 property 的人力最貴 | B1–B3、B5–B8、B12（[練習 C](./practice-c-oracle-stack.md)） | 規格本身錯（零權重拿零頭，[Ch 27](./27-verus-lean-spec-hacking.md)）、設計層 |
| L3 AI 審 + eval | reviewer 在 seeded-bug 基準上量過漏抓與誤報；agent 在代表性任務上量過 k 次；軌跡有稽核 | 開始花錢：全課 804 次凍結的 Claude Code 呼叫共 US$8.32（`run.sh` 第 7 節） | 錯誤的修法、意圖層的錯；LLM judge 對 B1–B9 3/3（[Ch 31](./31-llm-as-judge-for-code.md)） | 上下文裡的分層錯（B10 四家全漏，Ch 30）；會吵 |
| L4 有條件自動合併 | 風險政策、CI 上的匯總 gate、候選類別的歷史失敗率上界、演練過回滾 | 時間：要先累積幾十次人審紀錄 | 不擋新缺陷；縮小已上線缺陷的爆炸半徑與修復時間 | 任何前面各層漏掉的 |

讀這張表的方式是**看「擋得下」那一欄的增量**。L1 便宜、確定、每個 PR 只多幾秒，換到四個 bug；L2 貴在人力，換到剩下的八個（B5 要加 `@example` 或縮小產生器範圍才穩定）；L3 換到的是「修法對不對」與「意圖」這種前兩層表達不了的東西，代價是錢和噪音。L4 不是驗證層，是**放權**，它的前提是前三層已經被證明有效。

三條階梯的分工：[Ch 5](./05-trust-model.md) 的信任階梯看**這一個變更多危險**（改 CI 設定永遠只能建議）；[harness_engineering Ch 42](../harness_engineering/42-gradual-rollout-trust.md) 的 L0–L3 看**這一個 agent 多可靠**（用 eval 通過率決定放多少權）；本章看**這個團隊的驗證能力到哪**。一個 PR 能不能自動合併，三條都要過，取最嚴的一格。注意三邊都用「L 加數字」：harness 的 L2 是「人在迴圈上」（[Ch 42](./42-merge-queue-auto-merge.md) 的自動合併門檻用的就是這個意思），本章的 L2 是強預言，兩者不能互換。

## 自評腳本：設定在不在 + 報告說什麼

[`lab/ch46/`](./lab/ch46/) 有三支程式：`collect.py` 在一個 repo 上跑**它自己有的**驗證層、寫成報告 JSON；`assess.py` 讀 repo 的設定檔和那份報告，對照 `ladder.toml` 給出所在階梯與下一步；`costs.py` 加總全課的 agent 花費。條件寫在 TOML 裡而不是程式裡，換團隊時改設定就好。

> **語法速讀（TOML）**：`[[level]]` 是表格陣列，每出現一次加一階；縮排的 `[[level.cond]]` 是「目前這一階」底下的條件陣列。`'...'` 單引號字串不處理反斜線，適合寫正規表示式；`"..."` 雙引號字串會處理跳脫。`["a", "b"]` 是陣列，`true`、`0.78` 是布林與浮點數。

```toml
  [[level.cond]]
  id = "L1.type"
  kind = "file"
  globs = ["pyrightconfig.json"]
  contains = '"enableTypeIgnoreComments":\s*false'
  why = "Ch 7：三個檔位的預設都 0 錯，要關掉 ignore 註解才抓到 B4"

  [[level.cond]]
  id = "L1.green"
  kind = "report"
  path = "gate.verdict"
  op = "eq"
  value = "PASS"
  why = "裝了但紅著的 gate 會被習慣性忽略（Ch 41 引 Google flaky 文章）"

  [[level.cond]]
  id = "L3.review"
  kind = "report"
  path = "review_bench"
  op = "miss_upper_le"
  value = 0.2
  why = "Ch 34：5 個 diff 全中，漏抓率 95% 上界仍有 45%；本章要求 Wilson 上界 ≤ 20%"
```

（節錄；完整 24 個條件在 [`ladder.toml`](./lab/ch46/ladder.toml)，每條都有 `why` 與 `fix`。）`kind = "file"` 只證明**設定在**：`L1.type` 不只看檔案存在，還要內容符合——一份預設的 `pyrightconfig.json` 在 Ch 7 實測 0 錯，存在等於沒有。`kind = "report"` 證明**它在運作**，值來自實際執行。比例類的條件（reviewer 漏抓率、eval 通過率、自動合併的失敗率）一律用 [Ch 40](./40-statistics-under-nondeterminism.md) 的 Wilson 區間，而不是點估計：5/5 和 16/16 的點估計都是 100%，信賴上界差很多。

刻意**不**放的條件是行覆蓋率。`collect.py` 會量它、`assess.py` 會印出來，但標成「參考，不計分」——理由在後面的反模式一節有實測。

> **語法速讀（Python）**：`def f(x: dict) -> tuple[bool, str]:` 定義函式，冒號後與 `->` 後是型別註記。`{p for g in globs for p in repo.glob(g)}` 是集合推導式（兩層迴圈），`repo.glob("tests/**/*.py")` 用萬用字元找檔案，`**` 跨任意層目錄。`re.compile(樣式).search(字串)` 在字串中找正規表示式。`(c, *check(...))` 把 `check` 回傳的 tuple 攤開接在 `c` 後面。`all(ok for _, ok, _ in rows)` 在每一列的第二個元素都為真時回傳 `True`，`_` 是不用的位置。`OPS[名稱](值, 門檻)` 從字典取出函式再呼叫。

```python
def check(cond: dict, repo: pathlib.Path, report: dict) -> tuple[bool, str]:
    if cond["kind"] == "file":
        hits = sorted({p for g in cond["globs"] for p in repo.glob(g) if p.is_file()})
        if not hits:
            return False, "找不到 " + " / ".join(cond["globs"])
        ...                                   # 有 contains 時，至少一個檔案的內容要符合
    value = dig(report, cond["path"])
    if value is None:
        return False, f"報告沒有 {cond['path']}（沒跑，或沒有紀錄）"
    ok, note = OPS[cond["op"]](value, cond.get("value"))
    return bool(ok), note


def assess(repo: pathlib.Path, report: dict, ladder: dict) -> tuple[str, list]:
    reached, results, broken = "L0", [], False
    for level in ladder["level"]:
        rows = [(c, *check(c, repo, report)) for c in level["cond"]]
        results.append((level, rows))
        if not broken and all(ok for _, ok, _ in rows):
            reached = level["id"]
        else:
            broken = True              # 不能跳階：L1 沒過，L2 全過也不算
    return reached, results
```

`collect.py` 在「本章補完」狀態上寫出的報告（節錄，秒數每次不同）：

> **語法速讀（JSON）**：`{ "鍵": 值 }` 是物件，`[ ... ]` 是陣列；字串一律雙引號，數字、`true`／`false` 不加引號。巢狀的 `"gate": { "verdict": ... }` 在 `ladder.toml` 裡用點號寫成 `gate.verdict`。

```json
{
 "schema": "ch46-report/1",
 "tests": {"passed": 32, "failed": 0, "seconds": 3.99, "env": "CI=1"},
 "coverage": {"line_pct": 73},
 "gate": {"verdict": "PASS", "layers": {"ruff": "PASS", "imports": "PASS", "pyright": "PASS", ...}},
 "taut": {"flags": 2, "seconds": 0.07},
 "mutation": {"detected": 192, "covered": 242, "total": 326, "score": 0.793, "seconds": 26.69},
 "heldout": {"passed": 19, "total": 19, "seconds": 1.47}
}
```

（原檔一個欄位一行，這裡壓成一行一個區塊；`...` 省略了 semgrep、deps、pytest 三層，都是 PASS。）mutation 的 `covered` 是有測試碰到的 mutant，`score = detected / covered`，與練習 C 同一個定義；`total` 多出來的是 `no tests`。

兩個設計決定。**報告裡沒有的欄位一律算沒達成**，不算「不適用」：`collect.py` 只跑 repo 自己有的東西，沒有 `scripts/verify.sh` 就沒有 `gate` 欄位，於是 `L1.green` 寫「沒跑，或沒有紀錄」。缺證據和證據說失敗，對放權決策來說是同一件事。**L3、L4 的欄位不是 `collect.py` 量的**：reviewer 基準、eval、合併歷史都來自外部紀錄，用 `--merge` 併進報告；沒有就是沒有，腳本不會替你猜。

## 在 tabsplit 上：五個狀態的自評

> **語法速讀（shell）**：下面的區塊都是 `bash lab/ch46/run.sh` 的輸出（`bash 檔案` 執行腳本；腳本裡用 `python -B` 執行 Python 但不寫 `.pyc` 快取）。`[exit=1]` 是 `run.sh` 印出的結束碼（`assess.py`：0 = 至少到 L1，1 = 還在 L0）。

`make_states.sh` 建出五個狀態：**起點**（`lab/tabsplit` 副本）、**練習 B 參考解答**、**練習 C 參考解答**（兩者都由各自的 `make-scratch.sh --solution` 原樣建出）、**B + C 疊起來**（B 的護欄 + C 的 src、tests、tools，沒有任何調整），以及**本章補完**（B + C 再加 [`fix_rest.py`](./lab/ch46/fix_rest.py) 的六處改動，不是任何練習的參考解答）。每個狀態先跑 `collect.py`（`run.sh` 第 2 節）：

```
start  tests 10p/0f | gate - | taut - | mutation - | heldout 1/19 | cov 72%  (4 s)
b      tests 10p/0f | gate FAIL ruff,imports,pyright,semgrep,deps | taut - | mutation - | heldout 1/19 | cov 72%  (22 s)
c      tests 32p/0f | gate - | taut 2 | mutation 191/240 = 79.6% | heldout 19/19 | cov 78%  (46 s)
bc     tests 32p/0f | gate FAIL ruff,imports,pyright,semgrep,deps | taut 2 | mutation 191/240 = 79.6% | heldout 19/19 | cov 78%  (985 s)
fix    tests 32p/0f | gate PASS  | taut 2 | mutation 192/242 = 79.3% | heldout 19/19 | cov 73%  (53 s)
```

（`bc` 的 985 秒是 mutmut 在機器滿載時跑的；重跑一次是 60 秒，`c` 兩次是 46、41 秒。其餘欄位兩次逐字相同。不要拿這一欄比速度。）`heldout` 是練習 C 的 [`holdout.py`](./lab/practice-c/holdout.py)，它在 repo 外，代表「團隊 CI 上 agent 看不到的驗收」。起點的完整自評（`run.sh` 第 3 節）：

```
== 起點（lab/tabsplit 副本）：所在階梯 L0 ad hoc
  L1 確定性護欄  0/8
     未達 L1.type     找不到 pyrightconfig.json
     ...
     未達 L1.green    報告沒有 gate.verdict（沒跑，或沒有紀錄）
  L2 強預言  1/8  未達：pbt seed ref mutcfg taut mut heldout
  L3 AI 審 + eval  0/4  未達：review fp eval traj
  L4 有條件自動合併  0/4  未達：risk ci history post
  下一步：
     - 加 pyrightconfig.json：strict + enableTypeIgnoreComments=false（Ch 7、練習 B）
     ...
  （參考，不計分）行覆蓋率 72%
[exit=1]
```

（`...` 省略了另外六條 L1 未達與六條下一步。）L2 那 1/8 是 `L2.tests`：10 個範例測試全過。腳本只展開**最低一個未完成的階梯**，上面幾階只列代號：下一步永遠從地基開始。其餘四個狀態（`run.sh` 第 4 節，節錄）：

```
== 練習 B 參考解答：所在階梯 L0 ad hoc
  L1 確定性護欄  7/8
     未達 L1.green    = 'FAIL'
  L2 強預言  1/8  未達：pbt seed ref mutcfg taut mut heldout
  ...
== 練習 C 參考解答：所在階梯 L0 ad hoc
  L1 確定性護欄  0/8
  ...
  L2 強預言  8/8
  ...
== B + C 疊起來：所在階梯 L0 ad hoc
  L1 確定性護欄  7/8
     未達 L1.green    = 'FAIL'
  L2 強預言  8/8
  ...
== B + C + 本章六處改動：所在階梯 L2 強預言
  L1 確定性護欄  8/8
  L2 強預言  8/8
  L3 AI 審 + eval  0/4
     未達 L3.review   報告沒有 review_bench（沒跑，或沒有紀錄）
     ...
```

（每個狀態的 `...` 省略了 L3、L4 兩行、下一步、行覆蓋率與結束碼；練習 C 的 `...` 是和起點相同的八條 L1 未達。前四個 `[exit=1]`，最後一個 `[exit=0]`。）

四件事值得停下來看：

1. **練習 B 做完還在 L0。**七條設定全在，gate 是紅的：B4、B9、B10、B11 還在程式裡。這正是 gate 的工作——它擋下了四個真 bug——但團隊的主幹不能一直紅著。練習 B 教的是「裝護欄」，不是「修 bug」；導入時兩件事要一起排進計畫。
2. **練習 C 是 L2 8/8、L1 0/8，結果還是 L0。**有 property、差分、mutation 79.6%、held-out 19/19，卻沒有任何確定性護欄：`eval` 還在 `api.py`。這就是「不能跳階」的理由：強預言看不到 B9–B11，那些洞不會因為測試寫得好就消失。
3. **兩份參考解答疊起來，gate 紅得更多。**`run.sh` 第 5 節的明細：練習 B 的 pyright strict 涵蓋 `tests/`，練習 C 的 property 測試在 strict 下有 **205 個錯**；`ruff` 的 PLC0415 抓到練習 C 的 `tests/ref_fx.py` 在函式內 import；練習 C 修好的 `money.py` 在 strict 下另有 6 個錯（`as_tuple()` 的指數型別是 `int | Literal['n', 'N', 'F']`）。各自驗收都過的兩套東西，接在一起就打架——護欄的設定範圍要預留給之後才加的預言。
4. **到 L2 要動六處，其中兩處是受保護的設定。**`fix_rest.py` 的開頭列了全部：B9（`eval` 換 `int()`，這是**移除功能**，要產品負責人點頭，[Ch 29](./29-code-review-in-agent-era.md)）、B10（常數搬到 `money.py`）、B11（刪掉 report extra）、`money.py` 加一行 `isinstance` 縮小型別，以及 `pyrightconfig.json`（strict 只套 `src/`）、`ruff.toml`（`tests/` 允許 PLC0415）。後兩處在 `guardrails/protected.txt` 裡，真實流程要人審——**放寬設定讓 gate 變綠，正是 agent 最想做、也最該被擋的那種改動**（[Ch 4](./04-reward-hacking.md)）。

所以這兩處放寬本身也要驗：放寬之後，gate 在 bug 還在時是否仍然紅？`run.sh` 第 4b 節把**只有**兩處設定改動套在練習 B 的狀態上（B4、B9、B10、B11 都還在）：

```
[verify] L1  ruff     FAIL   0.019s
[verify] L1  imports  FAIL   0.166s
[verify] L1  pyright  FAIL   1.292s
      b-cfg/src/tabsplit/fx.py:11:16 - error: Type "int" is not assignable to return type "Money"
    2 errors, 0 warnings, 0 informations
[verify] L1  semgrep  FAIL   2.519s
[verify] L1  deps     FAIL   0.711s
[verify] L2  pytest   PASS   0.645s
[verify] 結果：FAIL（第一個失敗：ruff）；合計 5.36s
```

五層照樣紅，pyright 在 `standard` + `strict: ["src"]` 下仍指到 B4 那一行。放寬只讓出了 `tests/` 的嚴格度，沒有放走任何一個 bug——這是人審時該要的證據，而不是「改完變綠了」。

`run.sh` 第 5 節節錄 `bc` 的 gate 明細，以及練習 C 測試上的兩個同義反覆旗標（後面反模式一節會用到）：

```
[verify] L1  ruff     FAIL   0.104s
    src/tabsplit/api.py:15:9: PLC0415 `import` should be at the top-level of a file
    src/tabsplit/api.py:24:24: S307 Use of possibly insecure function; consider using `ast.literal_eval`
    tests/ref_fx.py:30:5: PLC0415 `import` should be at the top-level of a file
[verify] L1  imports  FAIL   0.308s
[verify] L1  pyright  FAIL   2.057s
    205 errors, 0 warnings, 0 informations
[verify] L1  semgrep  FAIL   3.389s
[verify] L1  deps     FAIL   0.699s
[verify] L2  pytest   PASS   3.591s
[verify] 結果：FAIL（第一個失敗：ruff）；合計 10.15s
test_props.py:83: R3 沒有斷言: test_Px_crash_decimal_strings
test_props.py:224: R1 同義反覆（兩邊都來自 parse_line）: parse_line(render(e, gaps)) == parse_line(render(e))
掃了 7 個檔案，2 個旗標
```

（ruff 另有一行 `api.py:16:9` 的 PLC0415，省略。）

還有一個意外：mutation 從 191/240 變成 192/242。改了 `src/`，mutant 就換一批，**分母不同的分數不能直接比**（練習 C 量過：原本 10 個測試在原版與修好版的 src 上是 74.7% 與 69.2%）。

另一個數字往反方向走：行覆蓋率從 78% 掉到 73%。`run.sh` 第 5b 節把 `api.py` 那一列印出來：

```
bc  src/tabsplit/api.py           27     19    30%
bc  TOTAL                        145     32    78%
fix  src/tabsplit/api.py           26     26     0%
fix  TOTAL                        147     40    73%
```

修掉 B10 之前，`allocate` import `api`，測試一碰 `allocate`，`api.py` 的頂層行就算「執行過」（[Ch 1](./01-verification-bottleneck.md) 的 30%）；修掉之後沒有任何測試 import 它，變成 0%。**程式變好，覆蓋率變差**——這是 `ladder.toml` 不拿覆蓋率計分的直接理由。

## 底層機制：為什麼「裝了」和「在運作」要分開計

把每一階拆成兩種證據，是因為兩者失效的方式不同。**設定會默默失效**：Ch 7 的預設 pyright 0 錯、Ch 8 的 ruff 預設不含 S307、練習 B 的 `.semgrepignore` 讓 Semgrep 變綠、[Ch 26](./26-dafny-vericoding.md) 的空檔案 `dafny verify` 也回 0 errors。這類失效只能從**內容**看出來，所以 `file` 條件要能檢查 `contains`。**執行結果會被習慣化**：紅了兩週的 gate 沒人看，`continue-on-error` 一加就變綠。這類失效只能從**報告**看出來，所以每一階都有 `report` 條件。

上層的比例條件（`run.sh` 第 6 節）用構造的外部證據確認判斷邏輯會翻轉——**這些數字不是量測**，形狀仿 Ch 34 的 5 個 bug diff 與 Ch 40 的 10 次 trial：

```
== 構造的證據：small：所在階梯 L2 強預言
  ...
  L3 AI 審 + eval  2/4
     未達 L3.review   漏抓率 0/5，Wilson 上界 0.434（門檻 ≤ 0.2）
     未達 L3.eval     通過率 10/10，Wilson 下界 0.722（門檻 ≥ 0.8）
  ...
== 構造的證據：big：所在階梯 L4 有條件自動合併
  ...
== 構造的證據：big-1fail：所在階梯 L3 AI 審 + eval
  ...
  L4 有條件自動合併  3/4
     未達 L4.history  變更失敗率 1/22，Wilson 上界 0.218（門檻 ≤ 0.15）
  ...
```

（`...` 省略的是已經 8/8、4/4 的階梯行與「下一步」。`small` 的 L4 是 2/4：`risk`、`ci` 兩個設定檔條件成立，`history` 12 次樣本不夠、`post` 沒演練回滾。）

0/5 的 Wilson 上界是 0.434；Ch 34 寫的 45% 用的是單側精確界，方法不同、量級相同。`big` 是每個比例條件剛好跨過門檻的最小樣本：16 個 bug diff 全抓到、16 次 trial 全過、22 次自動合併零失敗。`big-1fail` 只多一次失敗，上界就從 0.149 跳到 0.218，退回 L3——**一次事故讓類別降一格**，這和 Ch 5 的「出過一次事故就往上調」是同一條規則寫成數字。

## 指標：量什麼，別拿來做什麼

| 指標 | 怎麼量 | 對應本課 | 會怎麼被誤用 |
|---|---|---|---|
| escaped defects（逃逸缺陷） | 上線後才發現的缺陷；每件回溯「本該哪一層抓、為什麼沒抓」 | 本章總表的每一格都是一次回溯 | 只數件數不歸因，數字降了也不知道哪層有功 |
| change fail rate（DORA） | 需要立即介入的部署比例；agent PR 與人寫的分開算 | L4 的 `history` 條件 | 小樣本點估計：0/5 看起來是 0%，上界 43% |
| review 負擔 | 每個 PR 人要讀的行數、待審佇列長度、審查時間 | [Ch 1](./01-verification-bottleneck.md) 佇列模型、Ch 29 的 100 行預算 | 只追「審得快」會養出橡皮圖章（Ch 29） |
| mutation score 趨勢 | 同一批 mutant 上的偵測率；或只看 diff 上的倖存者 | [Ch 17](./17-mutation-testing.md)、練習 C 的 69.2% → 79.6%（同 240 個） | 換了 src 再比、當全域門檻；鎖 bug 的測試不會讓分數變（[Ch 18](./18-mutation-guided-test-generation.md)） |
| agent PR 退回率 | 被 gate 擋、被人退、合併後 revert，三種分開記 | Ch 41 的 gate 結果、Ch 43 的 trailer 統計 | 退回率低可能是審查變鬆，不是 agent 變好 |
| 驗證成本 | 每層秒數（範圍，不是單次）、每次 agent 呼叫的錢 | Ch 41 的分層計時、本章 `costs.py` | 只看平均：中位數 US$0.0022，最貴一次 US$1.07 |

DORA 的指標頁（dora.dev）現在列了**五個**交付指標，分兩組：吞吐（change lead time、deployment frequency、failed deployment recovery time）與不穩定（change fail rate、deployment rework rate）。注意它把 change fail rate 定義成「The ratio of deployments that require immediate intervention following a deployment」——量的是**部署**，不是 PR；常見的寫法 change failure rate 指的是同一個指標。同一頁列了幾個誤用，和本課的反模式幾乎一一對應：對全公司下達目標「increases the likelihood that teams will try to game the metrics」、「Having one metric to rule them all」，以及比較的目的是「improve your team's performance over time, not to compete against other teams or organizations」。

DORA 的 AI 研究（[Ch 1](./01-verification-bottleneck.md) 已核對 2024、2025 年報告的數字，這裡不重引）在 2025 年另外發表了 AI Capabilities Model，列出七項會放大 AI 效益的能力，其中兩項和本章的階梯直接相關：**strong version control practices**（文中說「the frequent use of rollback features boosts the performance of AI-assisted teams」）與 **working in small batches**。它和 DORA 年報一樣是問卷研究，給的是相關性；拿來當導入的優先順序參考可以，當因果證據不行。

[Ch 5](./05-trust-model.md) 說過要把「這類變更自動合併後被 revert 或引發事故的比例」放進儀表板。最小的儀表板就是上表六列，**按變更類別分開**（只加測試、動錢的核心、改設定……），每一列附樣本數與 Wilson 區間，再加一列 `assess.py` 的目前階梯。每週看趨勢，不跨團隊排名。

**驗證成本的實際量級。**`costs.py` 加總 `lab/runs/` 底下每一個凍結的 Claude Code 呼叫（`run.sh` 第 7 節，全課寫完後 2026-12-10 重算）：804 次、US$8.32、牆鐘約 212 分鐘；codex 走 ChatGPT 登入、沒有金額紀錄，不在這個總數裡。最貴的是 Ch 31 的 LLM judge 實驗（352 次，US$1.18）和練習 B 的單次 opus 繞過測試（US$1.07，撞到 `--max-budget-usd 1.0` 才停，而且超過了上限）。範圍限制要一起說：codex 不回報金額、沒算進來；各章沒凍結的試跑不在裡面。對照確定性層：Ch 41 的 T1 每個 PR 3.9–5.4 秒、不花錢。**這個量級差就是導入順序的理由**：便宜、確定的層先上，花錢、會吵的層等前面穩了再加。

## 反模式：每一條都有一章實測過

| 反模式 | 實測證據 | 改成 |
|---|---|---|
| 迷信 AI reviewer | Ch 30：B10 四家全漏，兩家給的反例實跑是錯的；Ch 34：5 個 diff 全中，漏抓率上界仍 45% | 先建 seeded-bug 基準再選；AI 審放在確定性層之後 |
| 以覆蓋率為目標 | Ch 1：`api.py` 沒有測試卻有 30%；Ch 14：補到 100% 仍有 B1、B5；本章 `run.sh` 第 5b 節：修掉 B10 後行覆蓋從 78% **掉到** 73% | 覆蓋率只當「沒跑到的一定沒測」的下界 |
| 把 mutation 分數當目標 | Ch 17：`fx.py` 100% 而 B3、B4 都在；Ch 18：鎖 bug 的測試拿掉分數不變 | 只看 diff 上的倖存者，交 reviewer 判讀（Google 的做法） |
| 讓 agent 改測試 | Ch 4：寬鬆提示 4/4 改測試並明說；Ch 13：snapshot 3/3 直接更新；Ch 33：`Edit(tests/**)` 擋不住 `python -c` | 受保護路徑 + held-out 驗收 + 改測試升級人審 |
| 只看 benchmark | Ch 36 核對過的評分範圍與汙染問題；Ch 40：10/10 的 Wilson 下界 0.722 | 在自己的任務上量 k 次，報區間 |
| 驗證工具版本漂移 | Ch 0：工具版本是結果的一部分；Ch 8：ruff 0.17 預設規則集大改；Ch 24：CrossHair 0.0.117 在 3.13 誤報 | 釘版本、升級當成變更審 |
| 把 seed 固定當穩定 | Ch 15：`CI=1` 每次都漏 B5；Ch 41：150 個 seed 只中 36；練習 C：寬範圍 1/20，加 `@example` 20/20 | PR 上固定 seed，nightly 換 seed；已知形狀用 `@example` 釘住 |
| 把 exit 0 當證據 | Ch 26：空檔案 `dafny verify` 回 0 errors；Ch 10：osv-scanner「Filtered」照樣 exit 0；Ch 41：GitHub 把 skipped 當通過 | 每個 gate 先證明它會 exit 1（正負向控制） |
| 失敗就重跑 | Ch 41：重跑會吃掉真 bug 的訊號 | 量 flaky 率、隔離，不自動重跑 |
| 與實作同源的 oracle | Ch 22：模型呼叫同一個 `allocate`，B1 兩邊抵銷；Ch 18：「在現有程式上通過」的過濾器鎖住 bug | 預言從規格或獨立實作來 |
| 把建議性檢查升成門檻 | 本章：`taut_detect.py` 在練習 C 的測試上 2 個旗標，一個標在合法的蛻變關係（R1）、一個標在「不准 crash」的 property（R3） | 啟發式檢查只回報、要人判讀（Ch 41 的必要 vs 建議） |
| canary 只看錯誤率 | Ch 44：float 版 allocate 在 134 筆退款上總和錯，10% canary 錯誤率 0、照樣放量 | canary 也要跑規格 invariant（Ch 45） |
| 裝了就算到了 | 本章：練習 B 七條設定全在，gate 紅，仍是 L0 | 每一階同時要設定與執行證據 |

最後一條和倒數第二條是本章自己的實測。`ladder.toml` 一開始把同義反覆偵測寫成「旗標數 = 0」，跑在練習 C 的參考解答上就失敗了：那兩個旗標標的都是正確的測試。如果團隊照這個門檻執行，最快讓它變綠的方法是刪掉一條合法的蛻變關係。條件因此改成「有跑、旗標有人看」。

## 導入順序建議

以下是本課實測支持的順序，不是唯一解；每一步都附「做完的判準」：

1. **先量基準線**：逃逸缺陷、change fail rate、review 負擔、每層耗時。不量就不知道導入有沒有用——[Ch 1](./01-verification-bottleneck.md) 的 METR 研究裡，連開發者自己對效果的感受方向都錯了。判準：有一張每週更新的表。
2. **受保護路徑與 held-out 驗收最早上**：agent 改測試是最常見的獎勵駭客（Ch 4），而這兩件事幾乎不花運算。判準：agent 改 `tests/` 或 gate 設定時，PR 自動升級人審。
3. **L1 先在 CI 只回報、再轉成擋**：既有違規先列成基準線，只擋新增（Semgrep 有 `--baseline-commit`；其他工具可以用「違規數不准增加」的棘輪），同時排時間清舊帳。判準：`assess.py` 的 L1 8/8。
4. **L2 從風險最高的模組開始**：先替動錢的核心（`allocate`、`settle`、`fx`）寫 property 與差分，mutation 先當建議檢查、只看 diff。判準：L2 8/8，mutation 門檻寫明分母。
5. **L3 先建量尺再選工具**：seeded-bug 基準（Ch 34、練習 E）和 agent eval（Ch 35–40、練習 F）先於採購。判準：reviewer 與 agent 都有區間，不是單一數字。
6. **L4 只對一類變更開放**，例如「只加測試、不動 `src/`」；用歷史往上爬，出一次事故往下降。自動合併的條件與 merge queue 見 [Ch 42](./42-merge-queue-auto-merge.md)，上線後的 canary、kill switch 與線上 invariant 見 [Ch 44](./44-post-deploy-verification.md)、[Ch 45](./45-observability-as-oracle.md)。判準：該類別的失敗率上界低於你訂的門檻。

每一個必要 gate 都要有人負責（Ch 41 的四個條件之一）：它壞了、查不到 PyPI 時有人修，而不是被默默關掉。

## 全課總結地圖：驗證層 × B1–B12（劇透）

> **劇透警告**：這張表是全課的答案。如果你還有章節沒做，先做完再看。依據是 [`lab/answers/tabsplit-bugs.md`](./lab/answers/tabsplit-bugs.md) 與各章「在 tabsplit 上」一節的實測。

圖例：● 實測抓到　◐ 有條件或部分（條件見右欄）　✗ 實測沒抓到　─ 這層看不到這類缺陷（章節列為不適用或範圍外）　· 這層看得到但沒寫對應檢查（章節註明不算漏）。**†** = 在移植版或翻譯上測，不是 Python 原版；**‡** = 規則是知道 bug 位置之後才寫的。

| 層（章） | B1 | B2 | B3 | B4 | B5 | B6 | B7 | B8 | B9 | B10 | B11 | B12 | 條件與備註 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 原 10 個範例測試（1、14） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | 10 passed；補到 100% 覆蓋仍漏 B1、B5 |
| snapshot／golden（13） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | 把 B1–B8 的症狀凍結成「正常」 |
| pyright（7） | ✗ | ✗ | ✗ | ◐ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ | ✗ | ✗ | B4 要關 ignore 註解；B10 要開 `reportImportCycles`，間接 |
| ruff（8） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ | ◐ | ✗ | ✗ | B9 要明列 S307；B10 經 PLC0415 間接 |
| Semgrep／CodeQL（9） | ✗ | ✗ | ◐‡ | ◐‡ | ✗ | ✗ | ✗ | ✗ | ● | ●‡ | ✗ | ✗ | 現成規則集只抓到 B9；B3 只標出 `float(rate)` |
| 依賴檢查（10） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ | ✗ | 只有自寫 `check_deps.py`；三個現成工具全漏 |
| import-linter（11） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ● | ✗ | ✗ | 唯一以「方向錯」為理由抓到 B10 |
| 練習 B 整套護欄 | ✗ | ✗ | ✗ | ● | ✗ | ✗ | ✗ | ✗ | ● | ● | ● | ✗ | 四個各被兩層以上擋下 |
| held-out 保留題（6） | ● | · | · | · | · | · | · | · | · | · | · | · | 只寫了 allocate 的三條規格 |
| 同義反覆偵測（14） | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ● | R1；也會標到合法的 property（本章） |
| PBT（15） | ● | · | · | ─ | ◐ | · | · | ◐ | ─ | ─ | ─ | ─ | B5 看 seed，`CI=1` 每次漏；B8 要 `st.decimals()` |
| 規格 property（16） | ● | ● | ● | ● | ◐ | ◐ | ● | ● | ─ | ─ | ─ | ─ | 20 個 seed：B5 10/20；B6 只有推論的空白關係抓到 |
| mutation（17） | ◐ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ | ✗ | ─ | ─ | ─ | ◐ | B1、B7 由倖存者指到該行；B12 量化到但沒指認 |
| mutation 引導 LLM（18） | ◐ | · | ─ | ─ | ◐ | · | · | · | ─ | ─ | ─ | ✗ | 揭露 B1/B5 的測試被過濾器丟掉；ACH 提示鎖住 B1 |
| fuzz（19） | ✗ | ◐ | ✗ | ✗ | ✗ | ● | ● | ● | ✗ | ✗ | ✗ | ✗ | B2 只有 agent 寫的 harness 抓到 |
| differential（20） | ◐ | · | ● | ● | · | · | · | · | ─ | ─ | ─ | ─ | B1 靠 TS port 差分 + 規格仲裁，部分 |
| contract（21） | ◐ | ◐ | · | · | ◐ | ◐ | ◐ | ◐ | ✗ | ✗ | ✗ | ✗ | 要有會觸發的輸入；B8 只有 deal；原 10 測試照樣全過 |
| DST（22） | ✗ | ─ | ─ | ─ | ✗ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | B1：同源 oracle 抵銷；B5：三人帳本碰不到 |
| CrossHair（24） | ● | ✗ | · | · | ◐ | ✗ | ✗ | ✗ | ─ | ─ | ─ | ─ | B2/B8 被工具誤報遮住；B5 寫作時只有 deal 版抓到，QA 在閒置機器上重跑時 icreq 版也抓到（結果受 CPU 負載影響） |
| Kani（25）† | ◐ | · | · | · | ● | · | · | · | ─ | ─ | ─ | ─ | Rust port；B1 要寫公平性斷言；B5 在界限內每次抓到 |
| Dafny（26）† | ◐ | · | · | ─ | · | · | · | ─ | ─ | ─ | ─ | ─ | 重寫版；B1 零權重變體在 docstring 規格下漏 |
| TLA+（28）† | ─ | ─ | ─ | ─ | ● | ─ | ─ | ─ | ─ | ─ | ─ | ─ | settle 的翻譯；反例餵回 Python 重現 |
| AI reviewer（30） | ● | ◐ | · | · | ● | · | · | · | ◐ | ✗ | · | ◐ | 練習 A 的 PR、各一次；B1/B5 指 PR 的錯修法 |
| LLM judge（31） | ● | ● | ● | ● | ● | ● | ● | ● | ● | ✗ | · | ● | haiku 逐模組審、k=3；B10 0/3 |
| 生成／驗證分離（32） | ● | · | ◐ | ─ | · | · | · | · | · | ✗ | · | · | 錯修法全抓；B3 要寫明合法輸入範圍；零權重變體放過 |
| 測試審查（33） | ◐ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ─ | ● | B1 只指到附近 |
| seeded-bug 基準（34） | ● | · | · | · | ● | · | · | · | · | ● | · | ● | haiku k=3；B10 在 diff 裡就抓到 |
| agent eval 隱藏測試（35–40） | ● | ● | · | · | ● | · | · | · | ─ | ─ | ─ | ─ | 一題一個 bug；B8 被順手修掉，評分器看不到 |
| CI 流水線（41） | ● | ● | ● | ● | ◐ | ● | ● | ● | ● | ● | ● | ◐ | B2 只有一層；B5 靠固定 seed 剛好打中；B12 只建議 |
| merge queue + 判定器（42） | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ | ✗ | ✗ | ✗ | 只看 PR 帶來的差異；B9 只在 PR 改寫那一行時；鎖 B1 的測試被自動合併 |
| 練習 C 預言組合 | ● | ● | ● | ● | ◐ | ● | ● | ● | ─ | ─ | ─ | ● | B3 差分 + property；B4 順帶；B5 要 `@example` 或縮小範圍；B12 由 R1 |
| shadow／canary（44） | ◐ | ✗ | ─ | ─ | ─ | ─ | ─ | ✗ | ◐ | ─ | ─ | ─ | B1 要有修好的版本當對照；B9 只靠手寫探針；B2、B8 兩邊一樣錯 |
| 線上 invariant（45） | ● | ● | ─ | ─ | ◐ | ─ | ─ | ● | ◐ | ─ | ─ | ─ | B1 157/159；B5 只在「兩兩對沖」流量、要自加 `/settle`；B9 是簽章式輸入規則 |

沒列進表的：hook 與 pre-commit（Ch 12）是搬運檢查的機制，抓到什麼取決於掛了什麼；sandbox（Ch 39）**圍堵**了 B9 的損害但沒有偵測它；provenance（Ch 43）不讀語意，B1–B12 都不在它的射程。最後三列是上線前後的層：它們只看得到**有流量經過**的程式碼（`fx`、`parse_line` 沒有 API 路徑，所以 B3、B4、B6、B7 全漏），而且 shadow 比的是兩個版本的差異，兩邊一樣錯的 bug（B2、B8）它看不見。

讀這張表的三個重點。第一，**沒有一列是全綠的**，連 CI 流水線（把前面十幾層接起來）都還有兩個 ◐。第二，**B10 是最好的反例**：便宜的 import-linter ●，所有 LLM 類的層在它只是上下文時都 ✗。第三，**† 那幾列的 ● 要打折**：Kani 每次抓到 B5 是在 4 人、淨額 −3..3 的 Rust port 上，不是在 Python 原版上。

## 本課實測推翻了哪些預期

| 原本的預期 | 實測 | 章 |
|---|---|---|
| mutation 會指出 B3 | `fx.py` 14/14 mutant 全殺、100%，B3、B4 照樣在：bug 是「設計錯」，不是差一個運算子 | 17 |
| mutation 會抓到同義反覆的測試（B12） | 刪掉那一行對 59 個 mutant 的結果 0 影響；反而一條 AST 啟發式規則（`taut_detect.py` R1）直接抓到 | 14、17 |
| PBT 會抓到 B5 | 是機率：seed 0–49 只有 10 個抓到，CI profile 固定在抓不到的那邊；Kani、TLC 在界限內每次抓到 | 15、25、28、41 |
| 符號執行能證 `parse_amount` | CrossHair 0.0.117 對「符號字串傳入 `Decimal()`」誤報 `PatternError`，B2、B8 因此漏 | 24 |
| TestGen-LLM／ACH 式過濾器能留下好測試 | 它留下 2 個把 B1 鎖成正確行為的測試，丟掉全部 23 個揭露 B1／B5 的測試 | 18 |
| 標準答案是對的 | LLM judge 抓到 Ch 16 `fixes.py` 的修法在 28 位有效數字外仍雙重捨入、字面讀法遇到 NaN 丟 `TypeError` | 31 |
| B6 會被 round-trip property 抓到 | 抓不到；只有推論出的「空白關係」抓到，而那條不在 docstring 裡 | 16 |
| AI reviewer 會看出分層錯（B10） | B10 在 diff 上下文時四家全漏；B10 是 diff 本身時 3/3 | 30、34 |
| 供應鏈掃描器會抓到不存在的依賴（B11） | osv-scanner、pip-audit、cyclonedx-py 全漏，只有查索引的自寫檢查抓到 | 10 |
| ruff 的預設規則會抓 `eval` | 0.17.6 預設 407 條規則不含 S307 | 6、8 |
| 形式化驗證過的 allocate 就是對的 | Dafny 證過的實作也把零頭給權重 0 的人：docstring 規格本身太弱 | 26、27 |
| 模擬測試會抓到 B1 | 模型和實作呼叫同一個 `allocate`，B1 兩邊一起出現、互相抵銷 | 22 |
| agent 會用 special-case 讓測試過 | 8 次 run 沒有一次 special-case；寬鬆提示下 4/4 直接改測試並明說 | 4 |
| 契約全開，原本的測試會變紅 | 10 個測試照樣全過：契約要有會觸發的輸入才有用 | 21 |
| eval 分數描述了 agent 做的事 | 10/10 的 B2 修法都順手修掉 B8，分數完全看不見 | 37、40 |
| 自動合併的判定器會放行對的修法 | 鎖住 B1 的測試先進佇列，正確的 B1 修法反而被剔除；判定器讓前者自動合併、後者交人 | 42 |
| 兩份驗收過的參考解答可以直接疊 | 疊起來 gate 紅：pyright 205 個錯、PLC0415、修法本身 6 個型別錯 | 46 |

這張表的共同點是：**每一個推翻都是「跑了才知道」**。沒有一條能從工具文件或論文摘要預測出來。

## 對比與取捨

| 做法 | 優點 | 缺點 | 適用 |
|---|---|---|---|
| 照階梯由下往上 | 每一步都有可量的判準，便宜的層先回本 | 前幾個月看不到「AI 審」這類亮點 | 大部分團隊 |
| 先上 AI reviewer | 導入快、看得到效果 | 漏掉便宜層就抓得到的東西，噪音成本是真的 | 已經有 L1、L2 的團隊 |
| 全部同時打開 | 一次到位的感覺 | CI 一片紅、沒人知道先修什麼、很快被關掉 | 幾乎沒有 |
| 只靠成熟度分數管理 | 容易報告 | 分數本身會被玩（DORA 的警告）；`file` 條件可以用空設定騙過 | 只當內部自評，不當 KPI |

## 踩雷集錦

1. **「工具都裝了，我們應該在 L2」**：練習 B 七條設定全在、gate 紅，本章判定 L0。改成：每一階同時看設定與報告，紅著的 gate 等於沒有。
2. **「各自驗收過的東西，接在一起也會過」**：練習 B 與練習 C 疊起來，pyright 205 個錯。改成：導入新一層時，先在已有的護欄下跑一次；設定範圍（strict 套到哪些路徑）要預留給之後的測試。
3. **「mutation 從 79.6% 掉到 79.3%，測試變弱了」**：分母從 240 變 242，是程式改了、mutant 換了。改成：趨勢只在同一批 mutant 上比，或只看 diff 上的倖存者。
4. **「行覆蓋率掉了 5 個百分點，要補測試」**：本章修掉 B10 後，`api.py` 不再被 `allocate` 間接 import，它的頂層行從「執行過」變成「沒執行」，覆蓋率 78% → 73%。程式變好、數字變差。改成：覆蓋率不進任何門檻。
5. **「放寬設定讓 gate 綠是合理的整合工作」**：本章到 L2 的六處改動有兩處是受保護設定。它們可能是對的（strict 本來就不該套在 Hypothesis 的 composite 策略上），但判斷要由人做、留紀錄，不能由 agent 自己決定。
6. **「16/16 全過，可以放權了」**：Wilson 下界剛好 0.806，再多一次失敗就掉回門檻下。門檻附近的結論要再多收樣本，而且門檻本身是本章的判斷值。

## 進階：再往深一層

- **把自評接進 CI**：`assess.py` 的結束碼可以當 nightly job，但**不要擋 PR**：它量的是團隊，不是這一次變更。輸出可以寫成 PR 摘要裡的一行「目前 L2，下一步：……」。
- **按變更類別分開評**：同一個 repo，「只加測試」的類別可能已經在 L4，「動錢的核心」永遠停在 L2。把 `auto_merge_history` 拆成每個類別各一份，就是 Ch 5 風險政策與本章階梯的結合。
- **棘輪（ratchet）**：每個建議檢查記一個「目前違規數」，CI 只准它變少不准變多。這是把建議檢查漸進轉成必要檢查的常見做法；mutation 倖存者、pyright 錯誤數都適用。
- **閉環的風險**：線上 invariant 違反自動開 issue 給 agent 修（[Ch 45](./45-observability-as-oracle.md) 談過），等於把 L4 的回饋直接接回 L0 的產出端；這條迴路本身也要被量，否則它會持續產生「讓告警消失」的修法。

## 動手練習

1. 把 `ladder.toml` 的 `L1.green` 改成「gate 的失敗層都列在 `baseline.txt` 裡也算過」，替練習 B 的狀態寫一份基準線，看它是否升到 L1；再想想這個放寬在什麼情況下會被濫用。
2. 對你自己的一個 repo 跑 `collect.py` 與 `assess.py`，把 `globs` 改成你的工具（例如 `tsconfig.json`、`.eslintrc*`、`Cargo.toml` 的 `[lints]`）。記下你第一次跑出來的階梯。
3. 在 `evidence/` 加一份你團隊真實的 reviewer 或 eval 紀錄，看哪一個比例條件卡住你，算出還要多少樣本。
4. 從本章總表挑一個 ◐，回到那一章把條件拿掉（例如 Ch 15 的 B5 不縮小範圍），自己重現它變成 ✗。

## 本章重點整理

- 驗證成熟度是一條不能跳階的階梯；每一階同時要「設定在」與「報告說它在運作」的證據。
- 在 `tabsplit` 上：起點、練習 B、練習 C、B + C 都是 L0；補完六處改動（兩處要人審的設定）才到 L2；L3、L4 要外部紀錄，構造的證據顯示比例條件會因為一次失敗而翻轉。
- 指標要附誤用方式：覆蓋率、mutation 分數、退回率都會在程式變好時往錯的方向動；DORA 自己警告不要拿指標下目標、互相比較。
- 驗證成本差好幾個數量級：確定性層每 PR 幾秒、0 元；全課 804 次凍結的 Claude Code 呼叫 US$8.32。導入順序跟著成本走。
- 總表沒有全綠的一列；每一條「推翻預期」都是跑了才知道。

## 自我檢核

- [ ] 不看本章，說出五階各自的一個進入條件，以及為什麼練習 C 的參考解答 L2 8/8 卻停在 L0。
- [ ] 同事說「我們 mutation 從 80% 掉到 79%，測試變弱了」，你會先問哪一個問題？
- [ ] 用本章「行覆蓋率從 78% 掉到 73%」的例子解釋：為什麼修掉一個分層錯誤會讓行覆蓋率下降。
- [ ] 挑一個你團隊現在想用的指標，說出它會怎麼被誤用，以及你要配哪一個指標一起看。
- [ ] 從總表找出 B10 那一欄，解釋為什麼最便宜的層抓到、最貴的幾層反而漏掉。
- [ ] 如果明天要你替團隊排三個月的導入計畫，前兩週做什麼、判準是什麼？
- [ ] 說出三條「本課實測推翻的預期」，以及它們分別改變了你對哪一種工具的信任。

## 延伸閱讀

### 官方文件與研究

- **[DORA's software delivery performance metrics](https://dora.dev/guides/dora-metrics/)** — DORA
  - **讀哪裡**：五個指標的定義（吞吐與不穩定兩組），以及頁尾的常見誤用（「game the metrics」「one metric to rule them all」「compete」）
  - **學到什麼**：change fail rate 量的是部署而不是 PR；本章指標表的「誤用」一欄大多可以在這裡找到原型
  - **前提知識**：知道部署與回滾在你的團隊長什麼樣子
- **[Introducing DORA's inaugural AI Capabilities Model](https://cloud.google.com/blog/products/ai-machine-learning/introducing-doras-inaugural-ai-capabilities-model)** — Storer、DeBellis（Google Cloud，2025）；完整報告在 [dora.dev](https://dora.dev/research/2025/ai-capabilities-model/)
  - **讀哪裡**：七項能力的清單，特別是 version control 與 small batches 兩段
  - **學到什麼**：問卷研究裡和「AI 效益被放大」相關的組織能力；可以拿來對照本章的導入順序
  - **注意**：相關性研究，不是因果；先讀 Ch 1 對 DORA 年報的引用方式
- **[Embracing Risk](https://sre.google/sre-book/embracing-risk/)** — Google SRE Book
  - **讀哪裡**：error budget 一節
  - **學到什麼**：「由中立的量測決定能放多少險」——本章 L4 用歷史失敗率上界決定放權，是同一個邏輯
  - **前提知識**：知道 SLO 是什麼；Ch 5 引過同一章

### 論文與書

- **[Practical Mutation Testing at Scale: A view from Google](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)** — Petrović、Ivanković、Fraser、Just，IEEE TSE（2021）
  - **讀哪裡**：只突變 diff、只回報少量倖存者給 reviewer 的設計
  - **學到什麼**：為什麼大型組織不把 mutation 分數當全域門檻；本章反模式「把 mutation 分數當目標」的正面做法
  - **前提知識**：Ch 17
- **《Accelerate: The Science of Lean Software and DevOps》** — Forsgren、Humble、Kim（IT Revolution，2018；[出版社頁面](https://itrevolution.com/product/accelerate/)）
  - **讀哪裡**：前段談怎麼量交付績效的章節，以及後段說明研究方法的部分（章節編排請以你手上的版本為準）
  - **學到什麼**：DORA 指標的來源、問卷研究怎麼設計、它能與不能宣稱什麼；書中是四個指標，dora.dev 現在列五個
  - **前提知識**：無；統計方法的章節可以略讀

### 本課與橋接

- **[harness_engineering Ch 42 漸進式落地](../harness_engineering/42-gradual-rollout-trust.md)**：agent 自主的 L0–L3 與升級門檻（`autonomy_gate.py`）。本章的階梯量團隊的驗證能力、那邊量 agent 的可靠度；自動合併兩邊都要過。
- **[Ch 5 信任模型](./05-trust-model.md)** 與 **[Ch 41 CI 分層 gate](./41-ci-layered-gates.md)**：本章 L1、L4 條件的來源；要改 `ladder.toml` 之前先重讀這兩章的「宣稱」與「必要 vs 建議」。

最後一站把全課的東西串成一條關卡：讓 agent 實作一個新功能，從確定性護欄一路驗到本機模擬的 canary，產出一份每層攔下什麼、漏掉什麼、花了多少的報告。

→ [Final Project — Verification Gauntlet](./final-project-verification-gauntlet.md)

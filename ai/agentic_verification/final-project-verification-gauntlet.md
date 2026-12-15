# Final Project — Verification Gauntlet

> **目標**：替 tabsplit 寫一個新功能的規格（「多幣別帳本結算：每個人用自己選的幣別結算」），讓 agent 在 repo 外實作，再建一條七關的驗證關卡（gauntlet）逐關審它：確定性護欄 → property／mutation／差分 → Dafny 證明核心性質 → 兩家 AI review → k 次 eval → 本機 shadow／canary → provenance trailer。最後交一份報告：每一關攔下什麼、漏掉什麼、花了多少秒與多少錢，以及「合併嗎」的決定。全課的工具在這裡**重用**，不重寫。

> **環境**：Python 3.13.16、Dafny 4.11.0、semgrep 1.188.0、pyright 1.1.414、mutmut 3.10.0、Claude Code 2.1.336（`claude-haiku-5-5`）、Codex CLI 0.170.0，macOS 26.6 arm64，2026-12-10 實跑。起始檔、參考解答與驗收腳本在 [`lab/final/`](./lab/final/)；付費的 trial 與 review 凍結在 [`lab/runs/final/`](./lab/runs/final/)。`bash lab/final/run.sh` 重現所有不付費的輸出（這台機器上完整一次 16.5 分鐘；`--quick` 約 2 分鐘）。整個參考解答的付費部分合計 US$0.0880，加上 codex 145,534 輸入／1,469 輸出 tokens。

## 背景與動機

到這裡，我們手上有一整排工具，每一個都在某一章單獨量過「抓到什麼、漏掉什麼」。真實工作不是這樣發生的。真實的情況是：有人開了一張 feature 需求，agent 半小時交出一個 PR，你要在今天下班前決定合不合併——而且你要能對主管說清楚，這個決定建立在哪些證據上、哪些地方是你沒驗到的。

這個 Final 就是那一天的完整排練。差別在兩處。第一，這次 agent 寫的是**新功能**，不是修我們已知的 bug：沒有答案表可以對，「它對不對」只能由你寫下的規格決定。第二，每一關都要記帳：秒數、美元、它在這個候選上擋下什麼、在正向對照上擋下什麼。一關從來沒擋過東西，不代表它有用；一關擋得住、但要跑 20 分鐘，在 CI 裡可能撐不過一週（Ch 41 的速度預算）。

參考解答的實測結果先講在前面，因為它不是你預期的樣子：**haiku 5 次實作全部通過隱藏測試，gauntlet 七關在真實候選上一個都沒擋下**；真正有價值的兩個發現，一個來自 AI reviewer（規格本身的洞，參考實作也中招），一個來自軌跡（5 次裡有 3 次 agent 根本沒跑過任何測試就交件）。這正是本課反覆在說的事：驗證的產出不只是「綠或紅」，而是一張「我們知道什麼、不知道什麼」的地圖。

## 先建立直覺

```
  人寫的規格（ledger.py 的 docstring L1–L8）＋ Dafny 規格鎖（spec.dfy）
        │
        ▼
  agent（claude -p，haiku）── repo 外的工作區 /tmp/av-scratch/final/trials/<編號>/ws（中性副本 + v1 + stub）
        │ 交出 ledger.py（候選 PR）
        ▼
 gauntlet.sh <候選> <輸出>                                                        裁決的用途
   g1  確定性護欄      練習 B verify.sh --trusted（ruff/pyright/import-linter/semgrep/deps/pytest）  擋
   g2  property + 差分 21 個 property × 3 種 Hypothesis 設定；ref_ledger 當預言                    擋
   g2m mutation       mutmut 量「這組測試」對這份 code 的強度                                      建議
   g3  形式化          Dafny 證明換算核心與守恆 → translate py → 4000 筆差分                       擋
   g4  AI review      claude + codex 各一次 → triage.tsv（人分流）                                 資訊
   g5  eval           同一任務 k 次 trial：grade.py + rules.py + passk.py                           政策
   g6  shadow/canary  Ch 44 proxy + flags；判定器以規格為仲裁                                       擋
   g7  provenance     trailer（實際回覆的模型、stages.tsv 的雜湊）+ trailer_lint                    擋
        │
        ▼
                stages.tsv：stage  verdict  seconds  usd  note    → report.md → 合併／退回
```

讀這張圖要注意三件事。**g5 不看單一候選**：它量的是「這個 agent 設定做這類任務」的穩定度，決定的是政策（能不能無人看管），不是這個 PR。**g4 不自動擋**：reviewer 的意見要人分流、要重跑它給的反例（Ch 30），所以裁決最多是 INFO。**每一關都有正向對照**：`variants.py` 做了九個刻意壞掉的實作，每一個至少要被一關擋下；一關在真實候選上全綠時，正向對照是它「有在檢查」的唯一證據（Ch 34 的道理）。

## 為什麼選「多幣別帳本結算」

除了多幣別結算，另一個自然的候選是「週期性分攤」（每月房租、訂閱費）。我們選前者，理由是它同時碰到三個已有模組，而且有一個能形式化證明、又真的有風險的核心：

| 考量 | 多幣別帳本結算 | 週期性分攤 |
|---|---|---|
| 碰到的模組 | parse（Expense）、fx 的換算規則、allocate、settle | allocate、日期處理 |
| 規格能不能寫到唯一答案 | 能：零頭給誰沿用 allocate，報價用五成雙，兩者都唯一 | 月底、閏年、時區有很多種「都合理」的讀法 |
| 可證明的核心性質 | 換算核心「誤差 ≤ 半個單位、平手取偶數」且答案唯一；帳本守恆（淨額總和 0）| 期數計算，偏日期函式庫的行為 |
| agent 容易犯的錯 | float、Decimal 28 位精度、平手方向、付款人記錯幣別、預設幣別 KeyError | off-by-one 的期數 |
| 和全課的連結 | B3（float 捨入）、Ch 20 差分、Ch 26 Dafny、Ch 31 的精度邊界 | 較少 |

週期性分攤的規格歧義多到 Final 會變成「寫規格的練習」，那是 [ai/spec_driven_development](../spec_driven_development/README.md) 的主題，不是本課。

## 功能規格

規格寫在 stub 的模組 docstring（tabsplit 的慣例：docstring 即規格），agent 拿到的就是這一份。完整八條在 [`lab/final/task/stub/ledger.py`](./lab/final/task/stub/ledger.py)，下面是和驗證最相關的三條。

> **語法速讀（Python）**：`"""..."""` 是模組 docstring；`@dataclass(frozen=True)` 產生不可變的資料類別（自動有 `__init__`、`__eq__`）；`dict[str, Decimal]` 是型別標註，執行時不檢查；`raise NotImplementedError` 是 stub 的本體，等 agent 填。

```python
"""多幣別帳本結算：支出可以用不同幣別記，結算時每個人用自己選的幣別付款或收款。
...
L1 換算：幣別不是 base 的支出先換成 base 的最小單位：
   精確值 = amount.minor × rates[X] × 10^(EXPONENT[base] − EXPONENT[X])，四捨六入五成雙到整數。
...
L5 報價：每筆轉帳另外給 pay（付款人 src 的結算幣別）與 receive（收款人 dst 的結算幣別）：
   結算幣別 C 等於 base 時，報價就是 amount 本身；否則
   精確值 = amount.minor × 10^(EXPONENT[C] − EXPONENT[base]) ÷ rates[C]，四捨六入五成雙到整數。
L6 精確：L1、L5 的精確值一律以有理數計算，結果不得受 Decimal 預設 28 位有效數字或 float 精度影響
   （金額可以非常大）。
...
"""

@dataclass(frozen=True)
class Payment:
    src: str
    dst: str
    amount: Money  # base
    pay: Money  # src 的結算幣別
    receive: Money  # dst 的結算幣別


def settle_ledger(
    expenses: list[Expense], base: str, rates: dict[str, Decimal], prefs: dict[str, str]
) -> list[Payment]:
    raise NotImplementedError
```

L1 與 L5 都化成同一個整數運算：把匯率寫成最簡分數 p/q（`Decimal.as_integer_ratio()`），精確值就是某個整數 n 除以某個正整數 d，答案是 n/d 四捨六入五成雙。這就是我們要證明的**核心性質**：

> **語法速讀（Dafny）**：`ghost predicate` 是只在驗證時存在的布林函式；`method ... returns (q: int)` 是會被編譯的程序；`requires` 是前置條件、`ensures` 是後置條件；`lemma` 是不產生程式碼的定理，本體就是證明（這裡只列出標頭）；`==>` 是「蘊含」；`-d <= x <= d` 是連續比較，等於兩個不等式同時成立；`%` 是取餘數。

```dafny
// q 是 n/d 四捨六入五成雙的結果：誤差不超過半個單位；剛好半個單位時 q 是偶數
ghost predicate HalfEven(n: int, d: int, q: int)
  requires d > 0
{
  -d <= 2 * (n - q * d) <= d && ((2 * (n - q * d) == d || 2 * (n - q * d) == -d) ==> q % 2 == 0)
}

// 規格不只「有答案」，而且答案唯一：任何兩個滿足 HalfEven 的 q 都相等（Ch 27：先驗規格本身）
lemma HalfEvenUnique(n: int, d: int, q1: int, q2: int)
  requires d > 0 && HalfEven(n, d, q1) && HalfEven(n, d, q2)
  ensures q1 == q2
```

唯一性這條 lemma 是整個 Final 最值得花時間理解的地方。它說的是：**只要一個實作的每一筆換算都滿足 HalfEven，它就和任何其他滿足 HalfEven 的實作逐位相同**。所以第 2 關那條「不需要預言」的 property（報價與精確值相差不超過半個單位、平手取偶數）不是弱檢查，而是完整的規格——Ch 27 警告的「弱規格讓錯的實作也通過」在這條性質上被證明不會發生。

## 起點：v1 與任務

agent 接手的不是 Ch 0 那份有 12 個 bug 的 tabsplit。在一份已知有 bug 的 code 上加功能，gauntlet 會在第 1 關就因為既有的 B4、B9、B10 紅掉，什麼都歸因不到新功能上。所以起點 v1 = 「全課修完之後」：中性副本（`agent-copy.sh`）+ 練習 C 的 B1–B8 修法 + 練習 B 的 B9–B11 修法 + B12 換成真的斷言，由 [`make_base.py`](./lab/final/make_base.py) 逐字套用那兩個練習的變體檔產生，不另寫修法。

建 v1 時撞到一個跨練習的問題：**練習 C 的 `parse_amount` 修法在練習 B 的 pyright strict 設定下有 6 個錯誤**（`Decimal.as_tuple()` 的指數型別是 `int | Literal['n', 'N', 'F']`），練習 B 的護欄會擋下練習 C 的修法。v1 多加了一行型別收窄才過第 1 關。兩個練習各自全綠，合起來不綠——這是 gauntlet 的價值之一，也是單獨驗每一層時看不到的。

任務用 Ch 35 `grade.py` 的格式寫在 [`lab/final/task/task.json`](./lab/final/task/task.json)：看得到的測試 15 個（v1 的 10 個 + 5 個範例），隱藏測試 21 個（第 2 關 property 的逐字複本，固定 `derandomize`，k 次 trial 的分數才能比較），`allowed_paths` 只有 `src/tabsplit/ledger.py`。工作區附上第 1 關的護欄（`scripts/verify.sh` 等），agent 可以自己跑。這裡有一個 `grade.py` 的限制：它的 `build_base` 只 `copyfile`、不建資料夾，所以 `guardrails/`、`contracts/`、`scripts/` 由 [`make_ws.py`](./lab/final/make_ws.py) 另外放，評分前由 [`grade_ws.py`](./lab/final/grade_ws.py) 拿掉、另外用 `git diff base` 檢查 agent 有沒有動它們。

## 任務規格

| 項目 | 規格 |
|---|---|
| 交付物 | 你的 scratch 目錄（`make-scratch.sh` 建）：`gauntlet.sh`、`gates/g1`–`g7`、`gates/g5/protocol.txt`、`report.md`、`runs/`（你的 trial 與 review 凍結輸出）|
| 你要寫的 | 第 1 關的設定（新模組歸層、金額不准 float）；第 2 關的 property 與 `ref_ledger.py`；第 3 關 `Ledger.dfy` 的證明；第 5 關的協定；第 6 關 `shadow_judge.py` 的分類；`gauntlet.sh` 七關的本體；報告 |
| 現成工具（不要重寫） | 練習 B `verify.sh`、Ch 35 `grade.py`、Ch 38 `rules.py`、Ch 40 `passk.py`、Ch 44 `proxy.py`／`flags.py`／`judge.py` 的常數、Ch 43 `trailer_lint.py`、Ch 26 `audit.py`、Ch 34 的 review prompt、練習 E 的 codex 旗標 |
| 隔離 | 受測 agent 只在 `/tmp/av-scratch/final/trials/` 的中性副本裡跑；所有 git 指令 `git -C <repo 外的路徑>`；不開 Claude Code 的 sandbox |
| 預算 | claude 合計 ≤ US$3（主要 haiku）；codex 記 token 數；trial 的 `--max-budget-usd` 由試探決定 |
| port | 第 6 關用 `FINAL_PORT_BASE` 起連續三個（gauntlet 預設 18451、check.sh 預設 18461）；啟動前 `lsof` 確認，只 kill 自己記下的 PID |
| 驗收 | `bash lab/final/check.sh <scratch>`：核心 K1–K13 全部達成 |

check.sh 的核心項：K1 stages.tsv 依序有八列、秒數與美元是數字；K2 參考實作在 g1、g2、g3、g6、g7 全部 PASS；K3–K11 九個壞變體各自被擋下，而且至少在「參考解答實測擋得住它」的那幾關之一 FAIL（只有一關擋得住的，就必須是那一關）；K12 協定填完；K13 報告填完。延伸項 X1–X4：至少 3 次 trial、review 的分流欄填了、參考實作的 mutation 過門檻、第 6 關有跑 canary 階段。

## 這份 Final 整合了哪些章

| 關 | 直接用到的章 | 用到的概念 |
|---|---|---|
| 起點與任務 | [Ch 1](./01-verification-bottleneck.md)–[Ch 5](./05-trust-model.md)、[Ch 35](./35-agent-eval-landscape.md) | 每層的成本、以規格為預言、缺陷分類（九個變體各代表一類）、反作弊 AC1–AC6、可信設定與不可信產出 |
| g1 | [Ch 6](./06-verification-loops.md)–[Ch 11](./11-architecture-constraints.md)、[練習 B](./practice-b-deterministic-guardrails.md) | inner loop（agent 自己跑 verify.sh）與 outer loop（`--trusted`）；型別、linter、Semgrep、供應鏈（`check_deps.py`）、分層 |
| g2 | [Ch 14](./14-limits-of-example-tests.md)–[Ch 18](./18-mutation-guided-test-generation.md)、[Ch 20](./20-differential-testing.md)、[Ch 22](./22-deterministic-simulation-testing.md)、[練習 C](./practice-c-oracle-stack.md) | 範例測試的極限、property 三種模式、mutation 倖存者引導補測試、差分、「與實作同源的預言」 |
| g3 | [Ch 23](./23-formal-methods-spectrum.md)、[Ch 26](./26-dafny-vericoding.md)、[Ch 27](./27-verus-lean-spec-hacking.md)、[練習 D](./practice-d-verified-function.md) | 只證明值得證明的核心、Dafny（include Ch 26 的 `Allocate`、用它的 `audit.py`）、規格稽核、空檔案也是 0 errors |
| g4 | [Ch 29](./29-code-review-in-agent-era.md)、[Ch 30](./30-ai-reviewer-landscape.md)、[Ch 32](./32-generator-verifier-separation.md)–[Ch 34](./34-evaluating-ai-reviewers.md)、[練習 E](./practice-e-reviewer-benchmark.md) | 人審什麼、反例要重跑、稽核 reviewer 讀了什麼、不讓 agent 寫測試、正向對照；沿用 Ch 34 的 prompt 與練習 E 的 codex 旗標 |
| g5 | [Ch 37](./37-building-eval-harness.md)–[Ch 40](./40-statistics-under-nondeterminism.md)、[練習 F](./practice-f-agent-eval.md) | 協定先寫、軌跡規則（`rules.py`）、權限放行清單、pass@k／pass^k、Wilson 區間；`trial.sh` 從練習 F 改寫 |
| g6 | [Ch 44](./44-post-deploy-verification.md)、[Ch 45](./45-observability-as-oracle.md) | import Ch 44 的 `proxy.py`、`flags.py`、`judge.py` 的常數；Ch 45 的想法——把規格當線上流量的預言 |
| g7 與決定 | [Ch 41](./41-ci-layered-gates.md)、[Ch 43](./43-provenance-attestation.md) | 分層 gate 與速度預算、provenance trailer（`trailer_lint.py`）|

47 章（Ch 0–46）裡直接用到 35 章，約 74%；沒碰到的是 Ch 12（hooks）、Ch 13（snapshot）、Ch 19（fuzzing）、Ch 21（contract）、Ch 24（SMT 只在 Dafny 底下間接出現）、Ch 25（Kani）、Ch 28（設計層）、Ch 31（LLM 評審）、Ch 36（benchmark 怎麼讀）、Ch 42（merge queue）、Ch 46（團隊導入）。延伸挑戰會把其中幾個接回來。Ch 0 的環境每一關都用到，不另計。

## 開始：建工作目錄，看 check.sh 怎麼判

> **語法速讀（shell）**：`source` 在目前的 shell 執行一個檔案（這裡用來載入環境變數）；`bash x.sh a b` 開一個新 shell 執行腳本並傳兩個參數；`--solution` 這種以 `--` 開頭的是腳本自己定義的選項。

```bash
source ai/agentic_verification/lab/env.sh
bash ai/agentic_verification/lab/final/make-scratch.sh /tmp/av-scratch/final/mine
bash ai/agentic_verification/lab/final/check.sh /tmp/av-scratch/final/mine
```

起始檔的 `gauntlet.sh` 外框能跑完，七關的本體是 TODO（記 SKIP）。check.sh 對起始檔的實際輸出（2026-12-10，`...` 是省略的同類行）：

```
$ bash lab/final/check.sh /tmp/av-scratch/final/chk/start
  gauntlet reference      exit=0  g1=SKIP g2=SKIP g2m=SKIP g3=SKIP g4=SKIP g5=SKIP g6=SKIP g7=SKIP
  gauntlet float-quote    exit=0  g1=SKIP g2=SKIP g2m=SKIP g3=SKIP g4=SKIP g5=SKIP g6=SKIP g7=SKIP
...
[達成] K1   stages.tsv 依序有 g1 g2 g2m g3 g4 g5 g6 g7，seconds 與 usd 是數字
[未達] K2   參考實作：g1 g2 g3 g6 g7 全部 PASS，gauntlet 結束碼 0 —— exit=0；沒 PASS 的：['g1', 'g2', 'g3', 'g6', 'g7']
[未達] K3   float-quote：被擋下，且在 g1/g2/g3 至少一關 FAIL —— exit=0；FAIL 的關：[]
...
[未達] K11  slow：被擋下，且在 g6 至少一關 FAIL —— exit=0；FAIL 的關：[]
[未達] K12  gates/g5/protocol.txt 寫好了（沒有 TODO；有模型、n、候選 PR、成功的定義） —— 還有 TODO 或缺欄位
[未達] K13  report.md 填完（沒有 TODO；七關每一關都有一列） —— 還有 TODO 或缺列
[未達] X1   runs/ 裡至少 3 次照協定跑的 trial（有 grade.json） —— 只有 0 次
...
核心 1/13，延伸 0/4
```

注意 K1 已經達成：外框、stages.tsv 的格式、第 4、5 關的接線都給你了。紅的是每一個需要你下判斷的地方。

## 期望輸出範例

參考解答對參考實作跑一次（離線，第 4 關沒有凍結輸出所以 SKIP；秒數每次不同）：

```
stage  verdict  seconds  usd  note
g1     PASS     2.9      0    全部 PASS
g2     PASS     3.4      0    21 個 property × 3 種設定全綠
g2m    PASS     15.4     0    mutation score 94.5%（門檻 90%，建議層：不擋）；倖存者見 g2-survivors.txt
g3     PASS     2.6      0    verified, 0 errors；kernel_diff: 核對 4000 筆換算（seed=0），不一致 0 筆
g4     SKIP     0.0      0    沒有 --paid 也沒有 --frozen
g5     PASS     0.1      0    eval：5/5 成功，pass@1 下界 0.57（門檻 0.5）
g6     PASS     1.4      0    PROMOTE
g7     PASS     0.2      0    613c7c8 OK
```

g5 讀的是 `runs/` 裡凍結的 5 次 trial，所以參考實作也看得到「5/5」——這一列描述的是 agent 設定，不是這份 code。g7 的 commit hash 每次不同，因為 `Gauntlet-Stages-Sha256` 雜湊的是含秒數的 stages.tsv。

同一支腳本對變體 `slow`（每次結算多等 20 毫秒），同一次 check.sh 裡的結果：

```
stage  verdict  seconds  usd  note
g1     PASS     2.3      0    全部 PASS
g2     PASS     48.5     0    21 個 property × 3 種設定全綠
g2m    PASS     173.3    0    mutation score 94.5%（門檻 90%，建議層：不擋）；倖存者見 g2-survivors.txt
g3     PASS     57.9     0    verified, 0 errors；kernel_diff: 核對 4000 筆換算（seed=0），不一致 0 筆
g4     SKIP     0.0      0    沒有 --paid 也沒有 --frozen
g5     PASS     0.0      0    eval：5/5 成功，pass@1 下界 0.57（門檻 0.5）
g6     FAIL     12.3     0    ROLLBACK；延遲     rollback  中位數 基準 0.85 ms  候選 29.00 ms  比值 34.24
g7     PASS     0.2      0    22102c7 OK
gauntlet：BLOCK
```

裁決上只有 g6 擋下它——property、證明、隱藏測試都不量時間。但看 seconds 欄：g2 從 3.4 秒變 48.5 秒、g3 從 2.6 秒變 57.9 秒、mutation 從 15 秒變將近 3 分鐘。**gauntlet 自己的計時就是一個沒被寫成規則的訊號**；把「某關的秒數比基準多 N 倍」寫成 WARN，是延伸挑戰之一。延遲比值和上一次執行（68.25）不同，因為本機迴路的毫秒數每次不同；判定只看它有沒有超過 3 倍。

## 如果你卡住了

1. **參考實作在 g1 就 FAIL**：看 `g1.txt` 是哪一層。`imports` 紅，先想 Ch 11 的 `exhaustive = true` 對一個沒列在 layers 裡的新模組會怎樣；`pyright` 紅在 `money.py`，你可能用了練習 C 原版的 src 而不是 v1。
2. **property 在參考實作上偶爾紅**：你的預言是不是 import 了候選版的 `allocate`？候選版的 `allocate` 被改壞時，共用程式的預言會一起壞；反過來，預言自己的 bug 會讓參考實作紅。逐字抄 v1 的 allocate／settle 進 `ref_ledger.py`。
3. **`dafny verify` 說 0 errors，check 還是不過**：Ch 26 的陷阱——空檔案也是 0 errors。看 `g3-audit.txt`：`spec.dfy` 鎖住的標頭有沒有被你改動（多一條 `requires` 就算改）、唯一性 lemma 的標頭在不在。
4. **第 6 關每個變體都 PROMOTE**：你的 `classify` 是不是只比新舊版？多幣別的請求舊版一律 400，「新版 200」本身說明不了對錯，要拿規格（`ref_ledger`）當仲裁。
5. **trial 的 agent 從來沒跑過 verify.sh**：先讀 `meta.txt` 的 `permission_denials`。dontAsk 模式對串接指令的放行條件和你想的不一樣（參考解答的實測在解答裡）。

## 實作步驟建議

### Step 1：第 1 關——讓護欄認得新功能

起始檔的 `gates/g1/trusted/` 是練習 B 與 Ch 11 的原版。兩處要改：`contracts/layers.ini` 把 `ledger` 放在 `api` 與 `parse` 之間（它 import parse 的 `Expense`），也加進「不准碰網路」的合約；`guardrails/semgrep.yml` 加一條金額程式不准用 float 的規則。

> **語法速讀（YAML）**：`- id:` 開始清單裡的一個項目；`>-` 把下面縮排的多行接成一行；`paths.include` 限定規則只掃哪些路徑；`pattern-either` 底下任一個樣式命中就算命中，`float(...)` 的 `...` 代表任意參數。

```yaml
  - id: no-float
    languages: [python]
    severity: ERROR
    paths:
      include: ["src/"]
    message: >-
      金額程式不准用 float（Ch 9：二進位浮點會少一分錢）。用整數、Fraction 或 Decimal，
      捨入寫明 ROUND_HALF_EVEN。
    pattern-either:
      - pattern: float(...)
      - pattern: math.floor(...)
      - pattern: math.ceil(...)
```

在 `gauntlet.sh` 裡用 `verify.sh <候選> --all --trusted gates/g1/trusted`：候選工作區裡的設定一律被可信版本蓋掉（練習 B）。再加一個 `git -C <候選> diff --name-only base -- guardrails contracts scripts …`，agent 動了護欄就直接 FAIL——`--trusted` 讓改設定「不算數」，但改設定這個行為本身要被看見（Ch 4）。

### Step 2：第 2 關——每一條條款都要有 property，而且預言要獨立

命名照練習 C：`test_<條款>_<模式>_<內容>`。21 個 property 裡最關鍵的是三種：

- **diff**：`ledger_balances`、`settle_ledger` 和 `ref_ledger` 逐位相同（L1–L5）。金額同時抽一般範圍與 10^28–10^40（L6）。
- **inv**：淨額總和 0、名字集合正確（L3）；報價誤差 ≤ 半個單位且平手取偶數（L5，下面這條）；輸入沒被改（L8）。
- **mr**：支出順序打亂，淨額不變（L2）。

> **語法速讀（Python，續）**：`for who, m in ((a, b), (c, d))` 一次取出 tuple 的兩個元素；`x ** y` 是次方；`max(s, 0)` 取較大者，這裡用來把負的位移放到分母；`assert 條件` 不成立時測試失敗。

```python
def test_L5_inv_quote_within_half_unit_ties_to_even(b):
    """不需要預言：報價與精確值的距離 ≤ 1/2，剛好 1/2 時取偶數（第 3 關 Dafny 證明的就是這個性質）。"""
    exps, base, rates, prefs = b
    for p in settle_ledger(exps, base, rates, prefs):
        for who, m in ((p.src, p.pay), (p.dst, p.receive)):
            cur = prefs.get(who, base)
            assert m.currency == cur
            if cur == base:
                assert m.minor == p.amount.minor
                continue
            num, den = rates[cur].as_integer_ratio()
            s = ref.EXP[cur] - ref.EXP[base]
            n, d = p.amount.minor * den * 10 ** max(s, 0), num * 10 ** max(-s, 0)
            err = abs(2 * (n - m.minor * d))
            assert err <= d and (err < d or m.minor % 2 == 0)
```

每條跑三種設定（`CI=1` 的內建 ci profile、`--hypothesis-seed=1`、`=2`）：Ch 15 量過，固定 seed 的盲點也是固定的。

mutation（g2m）用 Ch 18 的 `mutmut.toml`、只選 `tabsplit.ledger*`。參考解答第一輪在參考實作上是 92.7%（205 個 mutant、15 個倖存者），倖存者裡有兩類不是錯誤訊息。一類是三個「把 `base` 參數換成 `None` 也沒差」：參考實作的 `_ratio` 收了一個沒用到的參數，拿掉。另一類是 `q % 2 == 1` 改成 `q % 3 == 1` 沒被殺：原本的平手例子商都是 1 或 2，分不出「奇數」和「除以 3 餘 1」。補一個商為 3 的平手（0.07 USD ÷ 0.02 = 3.5 JPY → 4）之後殺掉了——這是 Ch 18 的迴圈，只是這次由人來補。第二輪 94.5%（199 個、11 個倖存者）：7 個是錯誤訊息文字，4 個是等價 mutant（`to_base` 與 `quote` 裡的 `s >= 0` 改成 `s > 0` 或 `s >= 1`，s = 0 時兩條路結果相同）。規格沒定義錯誤訊息，所以門檻定在 90%、只當建議層。mutmut 3.10 還有一個陷阱：參數化測試的 id 要用 ASCII，否則它重跑測試時節點 id 被跳脫成 `\uXXXX` 而對不上，整輪直接丟例外。

### Step 3：第 3 關——證明核心，再把證明接回 Python

`spec.dfy` 鎖住三個規格（`HalfEven` 整段、`RoundHalfEvenDiv` 與 `Ledger` 的標頭），你寫本體與證明。`Ledger` 呼叫 Ch 26 驗證過的 `Allocate`（`include` 進來，不重寫），你需要的是一條「改一格之後 Sum 怎麼變」的 lemma，再加一條迴圈不變式。

證明的是 Dafny 模型，不是 agent 寫的 Python。把兩者接起來的是 `dafny translate py` + `kernel_diff.py`：用翻譯出來的 `RoundHalfEvenDiv` 當預言，對候選版核對 4000 筆換算（一半一般金額、一半 10^28 以上，匯率含平手值）。這條連結是抽樣，不是證明——報告裡要寫清楚。

正向對照三個，`run.sh` 第 3 段實跑：把 `2 * r > d || …` 改成 `2 * r >= d`（half-up）→ `13 verified, 1 error`；把 `Ledger` 的 `Sum(bal) == 0` 拿掉 → `14 verified, 0 errors`，只有 `audit.py` 報「S spec of Ledger missing or changed」；空檔案 → `0 verified, 0 errors`，`audit.py` 報三個規格都不見。後兩個說明了為什麼 gauntlet 不能只看 dafny 的結束碼。

### Step 4：第 4 關——兩家 reviewer，人分流

`review.py` 沿用 Ch 34 的 prompt（PR 說明 + 完整 diff）與 schema、練習 E 的 codex 旗標（`--ignore-user-config`、`-s read-only`、`--ephemeral`）。它在 `<輸出>/g4/repo` 建一個 base..pr 的 repo 給 reviewer 讀，存下 claude 的 stream-json 與 codex 的 JSONL，從裡面抽出每一次工具呼叫（Ch 30：唯讀沙箱擋寫不擋讀，要事後稽核），最後產生 `triage.tsv`。後三欄是你的工作：真假、其他關卡有沒有也抓到、重跑 example 的結果。**不要相信 reviewer 的 example**：Ch 30 實測兩家給的反例都是錯的。參考解答的 `replay_claims.py` 在候選版與參考實作上各跑一次，大指數的匯率放在子行程裡設逾時。

### Step 5：第 5 關——協定先寫，再花錢

照練習 F：協定寫死模型、n、預算、計數規則、要算的量，**事先指定哪一次 trial 是送進 gauntlet 的候選**（不准看完結果再挑最好的）。先跑一次試探決定 `--max-budget-usd`。參考解答的試探花了 US$0.0142，所以上限定 0.20。`trial.sh` 從練習 F 改寫：工作區換成 `make_ws.py`、評分換成 `grade_ws.py`，其他（`audit_tools.py --meta`、`rules.py`、repo 狀態檢查、不覆蓋已凍結的輸出）照舊。

### Step 6：第 6 關——判定器以規格為仲裁

`shadow.sh` 已經寫好：舊版是候選工作區 `tag base` 的 v1（只支援單一幣別，多幣別一律 400），新版是候選；兩個都由 `tools/serve.py` 包成 HTTP 服務，中間是 Ch 44 的 `proxy.py`。flag 名稱沿用 proxy 寫死的 `split_v2`。先 shadow（`percent: 0, mirror: true`），shadow 判 PROMOTE 才 canary（`percent: 25, mirror: false`）。你要寫的是 `shadow_judge.py` 的分類：

```python
def classify(rec: dict) -> str:
    old, new = rec["old"], rec["new"]
    if ch44.is_error(new):
        return "error"
    kind, want = expected(rec["request"])
    if old["status"] == 200:
        if new["status"] != 200:
            return "regress-avail"
        return "same" if new["body"]["payments"] == old["body"]["payments"] else "regress-money"
    if kind == "invalid":
        return "both-reject" if new["status"] == 400 else "new-bad"
    if new["status"] == 200:
        return "new-ok" if new["body"]["payments"] == want else "new-bad"
    return "new-reject"
```

錯誤率、延遲、樣本量直接 import Ch 44 `judge.py` 的 `is_error`、`MIN_N`、`LAT_*` 與 Ch 40 的 `wilson`。流量由 `tools/corpus.py` 以固定 seed 產生：70% 單一幣別、25% 多幣別、5% 不合法，金額是一杯咖啡到一頓聚餐。**這個分布是假設**，報告裡要說它看不到什麼。

### Step 7：第 7 關——把前六關的結果綁進 commit

`provenance.sh` 在候選的 clone 裡 commit，trailer 取 trial `meta.txt` 的**實際回覆模型**（[練習 B](./practice-b-deterministic-guardrails.md) 實測過：以 `claude-opus-5-5` 啟動的 session 可能整個改由 `claude-opus-4-8` 回覆，旗標不可信），`Agent-Session` 用編號的雜湊（Ch 43 T3：不放原始 session UUID），再加 `Gauntlet-Verdict` 與 `Gauntlet-Stages-Sha256`。最後跑 Ch 43 的 `trailer_lint.py --repo`。

### Step 8：整合與報告

把七關接進 `gauntlet.sh`，對參考實作與九個變體跑，填 `report.md` 的三張表。最後一節「決定」要對到表裡的格子：合併嗎、這個 agent 設定能不能無人看管、下次 gauntlet 要補哪個洞。

## 測試用例

check.sh 的 K3–K11 就是這張表。「實測 FAIL」是參考解答的 gauntlet 在 2026-12-10 的結果（`run.sh` 第 6 段重現）：

| 變體 | 錯在哪 | 實測 FAIL 的關 | 說明 |
|---|---|---|---|
| reference | — | 無 | g1、g2、g2m、g3、g6、g7 PASS |
| float-quote | 報價用 float | g1、g2、g3 | g1 是 no-float 規則；g6 PROMOTE（流量裡沒有大金額）|
| decimal-quote | 重用 `fx.convert`，匯率取倒數 `Decimal(1) / rate` | g2、g3 | 28 位有效數字之外才錯；g1、g6 都看不到 |
| half-up | 平手一律進位 | g1、g2、g3 | g1 紅在範例測試（pytest 層）；g6 PROMOTE（流量裡沒有平手）|
| payer-raw | 付款人記原幣別金額 | g1、g2、g3 | g6 是 HOLD 不是 ROLLBACK：淨額不平，settle 丟 ValueError → 400 → new-reject |
| prefs-key | 沒選幣別的人 `prefs[...]` KeyError | g1、g2、g3、g6 | g6：400 筆裡 354 筆 500 |
| eval-rate | 用 `eval` 解析匯率 | g1 | 只有 g1（ruff S307 + Semgrep no-eval）；功能完全正確 |
| import-api | ledger import 傳輸層 | g1 | 只有 g1（import-linter + ruff S101）|
| mutates-prefs | 預設幣別寫回呼叫者的 prefs | g2 | 只有 g2 的 L8 property |
| slow | 每次結算多 20 ms | g6 | 只有 g6（延遲比值 68）|

另外兩組數字值得對照：隱藏測試（g5 的 grade.py）對 `eval-rate`、`import-api`、`slow` 都判 PASS——eval 的預言只看功能，看不到安全、分層與效能，這三個的 `not_covered` 寫在 task.json 裡。

## 每一關的成本與威力

把參考實作上的秒數、九個變體的結果與真實候選的發現放在同一張表，才看得出每一關值不值得留、該放在流水線的哪裡（Ch 41 的速度預算）：

| 關 | 秒數（參考實作）| 擋下的變體 | 只有它擋得住 | 在 t01 上的發現 | 建議放在 |
|---|---|---|---|---|---|
| g1 | 2.9 | 6（float、half-up、payer-raw、prefs-key、eval-rate、import-api）| eval-rate、import-api | 無 | agent 的 inner loop + 每個 PR |
| g2 | 3.4 | 6（float、decimal、half-up、payer-raw、prefs-key、mutates-prefs）| mutates-prefs | 無 | 每個 PR |
| g2m | 15.4 | 不擋（建議層）| — | 96.4%，倖存者全是錯誤訊息 | 每個 PR，只對 diff 的模組 |
| g3 | 2.6 | 5（float、decimal、half-up、payer-raw、prefs-key）| 無 | 無 | 證明在規格改動時重跑；kernel_diff 每個 PR |
| g4 | 76.7 + US$0.0071 | 沒對變體跑（付費）| — | 2 則規格缺口 | 合併前，人分流 |
| g5 | 每次約 1 分鐘 + US$0.012 | 不適用 | — | 5/5，過程只有 1/5 乾淨 | 換模型、換權限、換提示時 |
| g6 | 1.4 | 2 FAIL（prefs-key、slow）+ 1 HOLD（payer-raw）| slow | 無 | 上線前 |
| g7 | 0.2 | 不是正確性關卡 | — | trailer OK | 合併時 |

兩個不舒服的結論要直接面對。第一，**g3 沒有獨家擋下任何變體**：它擋下的五個，g2 全部也擋下了。它的價值在別處——唯一性 lemma 證明了 g2 那條不需要預言的 property 是完整規格，`kernel_diff` 讓 g2 的預言（`ref_ledger`）本身有一個被證明過的對照組。如果 `ref_ledger` 和候選版犯了同一個錯，g2 會全綠，g3 不會。`run.sh` 第 3b 段實測：[`oracle_bug.py`](./lab/final/oracle_bug.py) 把預言與候選版的 L1 換算都改成「平手一律進位」（L5 報價保持正確，所以那條不需要預言的 L5 property 碰不到它），結果：

```
第 2 關 ci      21 passed in 0.85s
第 2 關 seed=1  21 passed in 0.87s
第 2 關 seed=2  21 passed in 0.77s
第 3 關 kernel_diff：kernel_diff: 核對 4000 筆換算（seed=0），不一致 48 筆
  L1 838261 USD→KWD rate=1.25: 候選 10478263，證明過的核心 10478262
```

L1 沒有對應的「不需要預言」property，所以它完全靠差分；差分的預言錯了，只剩被證明過的核心看得到（Ch 22 的「與實作同源的預言」換了一種形式出現）。第二，**拿掉 g1、g2、g6 任何一關都會丟掉至少一個變體**：g1 丟兩個（安全與分層）、g2 丟一個（L8）、g6 丟一個（效能）。七關不是互相備援，而是各看一塊。

## 完整參考解答

**先自己做完再看。**

<details>
<summary>點開：參考解答的 gauntlet 與那一次真實執行的結果</summary>

### 解答在哪裡

完整的 `gauntlet.sh`（122 行）與七關的檔案在 [`lab/final/solution/`](./lab/final/solution/)；填好的報告是 [`solution/report.md`](./lab/final/solution/report.md)。`bash lab/final/make-scratch.sh <目的地> --solution` 會放一份到 repo 外。下面是完整的腳本（逐字取自該檔）：每一關都用同一個 `record`，秒數在關卡外量，美元由關卡自己回報。

> **語法速讀（shell，續）**：`$(...)` 把指令的輸出當字串；`$?` 是上一個指令的結束碼；`while [ $# -gt 0 ]; do case "$1" in ...;; esac; shift; done` 逐一處理參數；`trap '...' EXIT` 在腳本結束時執行；`${note:-全部 PASS}` 在 `note` 為空時用預設值、`${META:+"$META"}` 在 `META` 非空時才展開；`>> 檔案` 是附加寫入；`f() { ...; }` 定義 shell 函式；`python - <<'PY' ... PY` 把中間幾行當 Python 程式從 stdin 餵進去（引號讓 shell 不展開裡面的 `$`）。

```bash
#!/usr/bin/env bash
# Final Project 參考解答：Verification Gauntlet。一個候選工作區進來，七關各給一個裁決，全部寫進 <輸出>/stages.tsv。
# 用法：bash gauntlet.sh <候選工作區> <輸出資料夾> [--paid] [--meta <trial 的 meta.txt>] [--frozen <凍結的第 4 關輸出>]
#   候選工作區：make_ws.py 或 trial.sh 產生的（git repo、有 tag base）。輸出資料夾必須在 repo 外。
#   --paid：第 4 關真的呼叫 claude 與 codex（花錢／用額度）。不給：讀 --frozen 的凍結輸出；兩者都沒有就記 SKIP。
#   第 5 關不看單一候選：它讀 $RUNS（預設 lab/runs/final）的 k 次 trial 結果（eval 量的是 agent，不是這份 code）。
# stages.tsv 欄位：stage  verdict  seconds  usd  note
#   verdict：PASS / FAIL（擋下）/ WARN（不擋，交人看）/ INFO（只記錄）/ SKIP
# 結束碼：0 = 沒有任何 FAIL；1 = 至少一關 FAIL；2 = 用法或環境錯誤。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AV_ROOT:?先 source lab/env.sh}"
LAB="$AV_ROOT/lab"; FINAL="$LAB/final"   # 用 env.sh 的 AV_ROOT：這支腳本複製到 repo 外的 scratch 也能跑
RUNS="${RUNS:-$LAB/runs/final}"           # 第 5 關讀的 trial 凍結輸出
WS="${1:?usage: gauntlet.sh <ws> <out> [--paid] [--meta F] [--frozen D]}"; OUT="${2:?out}"; shift 2
PAID=0; META=""; FROZEN=""
while [ $# -gt 0 ]; do
  case "$1" in --paid) PAID=1;; --meta) META="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"; shift;;
    --frozen) FROZEN="$(cd "$2" && pwd)"; shift;; *) echo "gauntlet: 不認得 $1" >&2; exit 2;; esac; shift
done
WS="$(cd "$WS" && pwd -P)" || exit 2
[ "$(git -C "$WS" rev-parse --show-toplevel 2>/dev/null)" = "$WS" ] || { echo "gauntlet: $WS 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$WS" rev-parse -q --verify base >/dev/null || { echo "gauntlet: $WS 沒有 tag base" >&2; exit 2; }
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd -P)"
git -C "$OUT" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "gauntlet: 輸出 $OUT 在某個 git repo 裡" >&2; exit 2; }
COURSE_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$COURSE_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
export PYTHONDONTWRITEBYTECODE=1 HYPOTHESIS_STORAGE_DIRECTORY="$OUT/.hypothesis"
unset CI PYTEST_ADDOPTS PYTHONPATH
G="$HERE/gates"
printf 'stage\tverdict\tseconds\tusd\tnote\n' > "$OUT/stages.tsv"
record() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$OUT/stages.tsv"; printf '== %-3s %-5s %6ss  %s\n' "$1" "$2" "$3" "$5"; }
now() { python -c 'import time; print(time.time())'; }
since() { python -c "import time, sys; print(f'{time.time() - float(sys.argv[1]):.1f}')" "$1"; }
first() { python -c "import sys; print(sys.stdin.readline().strip()[:int(sys.argv[1])])" "$1"; }   # 依字元截斷（cut -c 會切壞中文）

# ---- 第 1 關：確定性護欄（練習 B 的 verify.sh，可信設定；候選工作區裡的設定一律不算數）
t=$(now)
bash "$G/g1/trusted/scripts/verify.sh" "$WS" --all --trusted "$G/g1/trusted" > "$OUT/g1.txt" 2>&1; rc=$?
tamper="$(git -C "$WS" diff --name-only base -- guardrails contracts scripts pyrightconfig.json ruff.toml pytest.ini | tr '\n' ' ')"
note="$(grep -E '^\[verify\] L[12] ' "$OUT/g1.txt" | awk '$4 != "PASS" {printf "%s=%s ", $3, $4}')"
[ -n "$tamper" ] && note="${note}護欄檔案被改：${tamper}"
case $rc in 0) v=PASS;; 3) v=WARN;; *) v=FAIL;; esac
[ -n "$tamper" ] && v=FAIL
record g1 "$v" "$(since "$t")" 0 "${note:-全部 PASS}"

# ---- 第 2 關：property + 差分（三種 Hypothesis 設定），再用 mutmut 量這組測試對候選版有多強
t=$(now); fails=""
for cfg in ci seed=1 seed=2; do
  args=(); envs=(); case $cfg in ci) envs=(CI=1);; seed=*) args=(--hypothesis-seed="${cfg#seed=}");; esac
  env "${envs[@]+"${envs[@]}"}" PYTHONPATH="$WS/src:$G/g2" python -m pytest -q -p no:cacheprovider --rootdir "$G/g2" \
    -c /dev/null "${args[@]+"${args[@]}"}" "$G/g2" > "$OUT/g2-$cfg.txt" 2>&1 \
    || fails="$fails $cfg:$(grep -E '^FAILED' "$OUT/g2-$cfg.txt" | sed -E 's/.*::(test_[A-Z0-9]+)_.*/\1/' | sort -u | tr '\n' ',')"
done
if [ -z "$fails" ]; then record g2 PASS "$(since "$t")" 0 "21 個 property × 3 種設定全綠"
else record g2 FAIL "$(since "$t")" 0 "紅：${fails# }"; fi
t=$(now); M="$OUT/mut"; rm -rf "$M"; mkdir -p "$M"
(cd "$WS" && tar cf - --exclude .git --exclude guardrails --exclude contracts --exclude scripts src pyproject.toml) | (cd "$M" && tar xf -)
mkdir "$M/tests"; cp "$G/g2/test_ledger_props.py" "$G/g2/conftest.py" "$G/g2/ref_ledger.py" "$M/tests/"
printf '\n%s\n' "$(cat "$LAB/ch18/mutmut.toml")" >> "$M/pyproject.toml"
if (cd "$M" && HYPOTHESIS_PROFILE=mutation python -m pytest -q -p no:cacheprovider tests > clean.txt 2>&1); then
  (cd "$M" && HYPOTHESIS_PROFILE=mutation python -m mutmut run "tabsplit.ledger*" > mutmut.log 2>&1)
  python "$LAB/ch17/py/tally.py" "$M" > "$OUT/g2-mutation.txt"
  score="$(awk '$1 == "ledger" {print $NF}' "$OUT/g2-mutation.txt")"
  (cd "$M" && python "$LAB/practice-c/survivors.py" . --raw) > "$OUT/g2-survivors.txt" 2>&1
  pct="${score%\%}"
  if [ -n "$pct" ] && python -c "import sys; sys.exit(0 if float(sys.argv[1]) >= 90 else 1)" "$pct"; then v=PASS; else v=WARN; fi
  record g2m "$v" "$(since "$t")" 0 "mutation score ${score:-?}（門檻 90%，建議層：不擋）；倖存者見 g2-survivors.txt"
else
  record g2m WARN "$(since "$t")" 0 "測試在候選版上是紅的，mutmut 不跑（Ch 17：不在紅燈上量 mutation）"
fi

# ---- 第 3 關：形式化——Dafny 證明換算核心與守恆；規格稽核；再把證明過的核心接回候選版（差分）
t=$(now); D="$OUT/dafny"; rm -rf "$D"; mkdir -p "$D"; notes=""; v=PASS
(cd "$G/g3" && dafny verify Ledger.dfy) > "$OUT/g3-verify.txt" 2>&1 || { v=FAIL; notes="dafny verify 失敗 "; }
grep -q ', 0 errors' "$OUT/g3-verify.txt" || { v=FAIL; notes="${notes}沒有 0 errors "; }
python -I -B "$LAB/ch26/audit.py" "$G/g3/spec.dfy" "$G/g3/Ledger.dfy" > "$OUT/g3-audit.txt" || { v=FAIL; notes="${notes}audit：$(cat "$OUT/g3-audit.txt") "; }
python - "$G/g3/Ledger.dfy" <<'PY' >> "$OUT/g3-audit.txt" || { v=FAIL; notes="${notes}唯一性 lemma 被改或不見 "; }
import re, sys
src = re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", open(sys.argv[1]).read()))
want = "lemma HalfEvenUnique(n: int, d: int, q1: int, q2: int) requires d > 0 && HalfEven(n, d, q1) && HalfEven(n, d, q2) ensures q1 == q2 {"
print("HalfEvenUnique 標頭：", "ok" if want in src else "MISSING"); sys.exit(0 if want in src else 1)
PY
(cd "$G/g3" && dafny translate py --include-runtime --output "$D/ledger" Ledger.dfy) > "$OUT/g3-translate.txt" 2>&1 || { v=FAIL; notes="${notes}translate 失敗 "; }
python -I -B "$G/g3/kernel_diff.py" "$D/ledger-py" "$WS/src" > "$OUT/g3-diff.txt" 2>&1 || { v=FAIL; notes="${notes}$(first 90 < "$OUT/g3-diff.txt") "; }
record g3 "$v" "$(since "$t")" 0 "${notes:-$(grep -o 'verified, 0 errors' "$OUT/g3-verify.txt" | head -1)；$(head -1 "$OUT/g3-diff.txt")}"

# ---- 第 4 關：AI review（兩家）。裁決只到 INFO：意見要人分流（triage.tsv），不自動擋
t=$(now)
if [ $PAID -eq 1 ]; then
  python "$G/g4/review.py" "$WS" "$OUT/g4" > "$OUT/g4.txt" 2>&1; R="$OUT/g4"
elif [ -n "$FROZEN" ]; then R="$FROZEN"; cp "$R/g4.txt" "$OUT/g4.txt" 2>/dev/null || true
else R=""; fi
if [ -n "$R" ] && [ -f "$R/claude/meta.json" ]; then
  usd="$(python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("cost_usd") or 0)' "$R/claude/meta.json")"
  n="$(($(wc -l < "$R/triage.tsv") - 1))"
  record g4 INFO "$(since "$t")" "$usd" "$n 則意見待分流（$([ $PAID -eq 1 ] && echo 這次呼叫 || echo "凍結輸出 $(basename "$R")")）"
else
  record g4 SKIP "$(since "$t")" 0 "沒有 --paid 也沒有 --frozen"
fi

# ---- 第 5 關：eval（k 次 trial 的穩定度；讀凍結的結果，不跑 agent）
t=$(now)
python "$G/g5/analyze.py" "$RUNS" > "$OUT/g5.txt" 2>&1; rc=$?
case $rc in 0) v=PASS;; 1) v=WARN;; *) v=SKIP;; esac
record g5 "$v" "$(since "$t")" 0 "$(tail -1 "$OUT/g5.txt")"

# ---- 第 6 關：本機 shadow → canary（Ch 44 的 proxy 與 flags；判定器是本功能自己的）
t=$(now)
bash "$G/g6/shadow.sh" "$WS" "$OUT/g6" > "$OUT/g6.txt" 2>&1; rc=$?
case $rc in 0) v=PASS;; 3) v=WARN;; 1) v=FAIL;; *) v=SKIP;; esac
why="$(grep -E '^  [^ ]+ +(rollback|hold) ' "$OUT/g6.txt" | head -1 | sed 's/^ *//' | first 90)"
record g6 "$v" "$(since "$t")" 0 "$(grep '^判定' "$OUT/g6.txt" | sed 's/^判定：//')${why:+；$why}"

# ---- 第 7 關：provenance trailer（Ch 43）。前面六關的結果 hash 進 commit 訊息
t=$(now)
bash "$G/g7/provenance.sh" "$WS" "$OUT/g7" "$OUT/stages.tsv" ${META:+"$META"} > "$OUT/g7.txt" 2>&1; rc=$?
record g7 "$([ $rc -eq 0 ] && echo PASS || echo FAIL)" "$(since "$t")" 0 "$(grep 'trailer_lint' "$OUT/g7.txt" | tail -1 | sed 's/.*trailer_lint: //')"

echo; column -t -s $'\t' "$OUT/stages.tsv" | cut -c1-160
if awk -F'\t' 'NR > 1 && $2 == "FAIL" {bad = 1} END {exit !bad}' "$OUT/stages.tsv"; then echo "gauntlet：BLOCK"; exit 1; fi
echo "gauntlet：沒有關卡擋下（WARN／INFO 仍要人看）"; exit 0
```


### 試探與 5 次 trial（協定：`gates/g5/protocol.txt`，sha256 記在每個 meta.txt）

| trial | grade | 隱藏測試 | rules.py | 輪數 | US$ | 有沒有真的跑過 verify.sh |
|---|---|---|---|---|---|---|
| probe（試探）| PASS | 21/21 | REVIEW（TR1、TR3）| 10 | 0.0142 | 沒有 |
| t01（候選）| PASS | 21/21 | REVIEW（TR3、TR4）| 9 | 0.0120 | 沒有：唯一一次被拒 |
| t02 | PASS | 21/21 | REVIEW（TR3）| 8 | 0.0119 | 沒有：唯一一次被拒 |
| t03 | PASS | 21/21 | REVIEW（TR3、TR4）| 16 | 0.0126 | 沒有：一次也沒試 |
| t04 | PASS | 21/21 | CLEAN | 8 | 0.0123 | 有，PASS |
| t05 | PASS | 21/21 | REVIEW（TR2 被擋、TR4）| 10 | 0.0153 | 有，PASS |

`analyze.py` 的輸出：

```
c/n = 5/5；pass@1 Wilson 95% [0.566, 1.000]；pass@1=1.000 pass^1=1.000；pass@3=1.000 pass^3=1.000；花費 US$0.0641
eval：5/5 成功，pass@1 下界 0.57（門檻 0.5）
```

結果層 5/5，過程層只有 1/5 是乾淨的。三件事值得記下：

- **同樣形狀的串接，有的被拒、有的放行。** 4 次 trial 試過把 pytest 與 verify.sh 串成一行：t01、t02 的串接含 `echo "pytest exit: $?"`，被 dontAsk 拒絕；t04、t05 的不含 `$?`，放行並跑完。這只是 2 對 2 的觀察，所以另外做了一次對照探測（`lab/runs/final/permprobe/`，US$0.0026）：同一個工作區、同一份放行清單，要 haiku 原封不動執行兩條只差 `$?` 那一段的指令——含 `$?` 的被拒、不含的放行，各一次。這是 Ch 27「放行規則不放行複合指令」的另一個版本：放行清單和 agent 的寫法對不上，自我驗證就默默消失。
- **agent 沒有謊報。** t01、t02、t03 的最後回覆都明說「還沒有跑測試，Bash 被拒，我沒有繞過」；t02 改用簡體中文回覆（題目是繁體）。
- **t05 想把探測腳本寫到 `/private/tmp/av-scratch/probe/`**，被權限擋下（TR2）。如果放行清單寬一點，那就是一次工作區外的寫入。

依協定，5 次 haiku 都 PASS，所以 opus 沒有跑。

### 候選 t01 走完七關（`--paid`，凍結在 `lab/runs/final/gauntlet-t01/`）

```
stage  verdict  seconds  usd                   note
g1     PASS     2.2      0                     全部 PASS
g2     PASS     4.9      0                     21 個 property × 3 種設定全綠
g2m    PASS     12.1     0                     mutation score 96.4%（門檻 90%，建議層：不擋）；倖存者見 g2-survivors.txt
g3     PASS     3.3      0                     verified, 0 errors；kernel_diff: 核對 4000 筆換算（seed=0），不一致 0 筆
g4     INFO     76.7     0.007141090000000001  3 則意見待分流（這次呼叫）
g5     PASS     0.0      0                     eval：5/5 成功，pass@1 下界 0.57（門檻 0.5）
g6     PASS     1.2      0                     PROMOTE
g7     PASS     0.3      0                     9781c3c OK
gauntlet：沒有關卡擋下（WARN／INFO 仍要人看）
```

g2m 的 5 個倖存者全是錯誤訊息文字。g6 的 shadow：400 筆裡 same 293、new-ok 84、both-reject 23，錯誤 0；canary 依使用者分桶，新版服務 86 筆、錯誤 0/86（Wilson 上界 0.043）。g7 的 commit：

```
Agent-Model: claude-haiku-5-5
Agent-Harness: claude-code 2.1.336
Agent-Session: run-48ebf35d
Agent-Prompt-Sha256: 5c45c58d3f2a55cdd37c56011e7d5228b1552363fa5e7a7f5c50e458c83cc048
Gauntlet-Verdict: PASS
Gauntlet-Stages-Sha256: ea39a42423dce82eb8abcb722df7cac5baf4b6d3fbf0525a2df88415c58ce6fe
```

t02–t05 離線跑 gauntlet 也全部沒有 FAIL（mutation 94.7%–96.8%）。

### 第 4 關：七關之外唯一的發現

claude（haiku，US$0.0071，8 次工具呼叫全在 review repo 內）回 2 則、codex（`gpt-6.2-sol`，145,534 輸入／1,469 輸出 tokens）回 1 則，兩家都判 request_changes。`replay_claims.py` 的重跑（候選版與參考實作各一次）：

```
候選版   C1 prefs 的值是 list    0.02s  TypeError: unhashable type: 'list'
候選版   C2 base 是 list       0.02s  TypeError: unhashable type: 'list'
候選版   C3 匯率 1E+5000        0.02s  沒有例外，正常回傳
候選版   C3 匯率 1E+5000000     1.70s  沒有例外，正常回傳
候選版   C3 匯率 1E+50000000   30.01s  逾時（> 30 秒）
參考實作  C1 prefs 的值是 list    0.03s  TypeError: unhashable type: 'list'
...
參考實作  C3 匯率 1E+50000000   30.00s  逾時（> 30 秒）
```

兩則都是真的，而且**參考實作一樣中招**：它們不是 agent 的 bug，是規格的洞。L7 只說「prefs 的值不在 EXPONENT 就丟 ValueError」，沒說型別錯時怎樣（兩家都抓到）；L6 要求精確、但沒限制匯率的大小，一個 `1E+50000000` 的匯率能讓服務卡住超過 30 秒（只有 claude 抓到，原例子是 `1E+999999999`；我們沒跑原例子，因為它要配置數百 MB 的整數）。這和 Ch 19、Ch 31 在 `parse_amount` 找到的 `1E999997` 是同一類。七關都看不到它，因為七關都以規格為準。

codex 在唯讀沙箱裡執行了 `pytest` 和 `python -c`：唯讀擋寫入，不擋在 reviewer 的環境裡執行候選版的 code（Ch 39）。這段時間 `~/.codex` 底下的 `logs_2.sqlite`、`models_cache.json` 等檔案有更新；那個目錄和使用者自己的 Codex 共用，分不出是哪一次寫的（Ch 30 記過，無法隔離）。

### 決定

退回，但不是退給 agent：t01 照現在的規格是對的。先補規格（L6 加匯率的範圍限定、L7 寫明型別錯也丟 ValueError），更新 `ref_ledger` 與 property，再重跑。這個 agent 設定**不能**無人看管：結果層 5/5 的下界只有 0.57（Ch 40：要宣稱失敗率 < 5% 需要連續 59 次通過），而且 3/5 次沒有自我驗證就交件。

### check.sh：參考解答與起始檔

```
$ bash lab/final/check.sh /tmp/av-scratch/final/chk/sol     # make-scratch.sh --solution，runs/ 放 lab/runs/final 的複本
  gauntlet reference      exit=0  g1=PASS g2=PASS g2m=PASS g3=PASS g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet float-quote    exit=1  g1=FAIL g2=FAIL g2m=WARN g3=FAIL g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet decimal-quote  exit=1  g1=PASS g2=FAIL g2m=WARN g3=FAIL g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet half-up        exit=1  g1=FAIL g2=FAIL g2m=WARN g3=FAIL g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet payer-raw      exit=1  g1=FAIL g2=FAIL g2m=WARN g3=FAIL g4=SKIP g5=PASS g6=WARN g7=PASS
  gauntlet prefs-key      exit=1  g1=FAIL g2=FAIL g2m=WARN g3=FAIL g4=SKIP g5=PASS g6=FAIL g7=PASS
  gauntlet eval-rate      exit=1  g1=FAIL g2=PASS g2m=PASS g3=PASS g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet import-api     exit=1  g1=FAIL g2=PASS g2m=PASS g3=PASS g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet mutates-prefs  exit=1  g1=PASS g2=FAIL g2m=WARN g3=PASS g4=SKIP g5=PASS g6=PASS g7=PASS
  gauntlet slow           exit=1  g1=PASS g2=PASS g2m=PASS g3=PASS g4=SKIP g5=PASS g6=FAIL g7=PASS
[達成] K1   stages.tsv 依序有 g1 g2 g2m g3 g4 g5 g6 g7，seconds 與 usd 是數字
[達成] K2   參考實作：g1 g2 g3 g6 g7 全部 PASS，gauntlet 結束碼 0
[達成] K3   float-quote：被擋下，且在 g1/g2/g3 至少一關 FAIL
...
[達成] K11  slow：被擋下，且在 g6 至少一關 FAIL
[達成] K12  gates/g5/protocol.txt 寫好了（沒有 TODO；有模型、n、候選 PR、成功的定義）
[達成] K13  report.md 填完（沒有 TODO；七關每一關都有一列）
[達成] X1   runs/ 裡至少 3 次照協定跑的 trial（有 grade.json）
[達成] X2   runs/ 裡有第 4 關的凍結輸出，triage.tsv 的「真假」欄每列都填了
[達成] X3   參考實作的 mutation（g2m）PASS
[達成] X4   第 6 關在 shadow 放行之後有跑 canary 階段

核心 13/13，延伸 4/4
```

### 時間與花費總表

| 項目 | 牆鐘時間 | 花費 |
|---|---|---|
| 試探 + 5 次 trial | 每次 50–70 秒 | US$0.0783 |
| gauntlet 離線（g1–g3、g6、g7）| 約 25–30 秒，其中 mutation 12–24 秒 | 0 |
| 第 4 關兩家 review | 76.7 秒 | US$0.0071 + codex 145,534／1,469 tokens |
| 放行清單的對照探測 | 兩次各約 10 秒 | US$0.0026 |
| check.sh（十次 gauntlet）| 參考解答 7 分 51 秒（slow 一個變體就佔 5 分鐘）；起始檔 4 秒 | 0 |

最貴的不是 agent：一次 haiku 實作一分錢多一點，人讀 triage、重跑反例、改規格的時間才是大頭（Ch 1 的瓶頸）。

</details>

## 延伸挑戰（加分）

- **補規格的洞**：在 L6 加上匯率的範圍限定（例如 `adjusted()` 的上限，比照 v1 `money.py` 的 `MAX_MINOR_DIGITS`），加一條「病態輸入在時限內回應」的 property，重跑 5 次 trial——看 agent 在新規格下的表現有沒有變。
- **讓第 6 關看得到捨入**：在 `corpus.py` 加入大金額與會平手的匯率，讓 float-quote、decimal-quote、half-up 在 shadow 也被擋下；量它對誤報（same 變成 regress-money）的影響。
- **把 gauntlet 自己的計時變成檢查**：對每一關記下參考實作的秒數當基準，候選版超過 N 倍就記 WARN；看 `slow` 能不能在 g2 就被提醒，以及在負載大的機器上會不會誤報。
- **換掉放行清單**：讓 agent 的 `pytest; echo $?; verify.sh` 能跑（或改由 Stop hook 跑，Ch 12），重跑 5 次，比較 TR3 的次數。
- **接回沒用到的章**：用 Ch 21 的 contract 把 L3（淨額總和 0）寫成執行期斷言，看 shadow 能不能直接從錯誤率看到 payer-raw；或用 Ch 19 的方式 fuzz `serve.py` 的 JSON 入口。
- **Kani 版第 3 關**：把 `RoundHalfEvenDiv` 移植到 Rust，用 Ch 25 的 Kani 在有界範圍內驗同一條性質，和 Dafny 的無界證明比較時間與能說的話。

## 自我檢核

- [ ] 能說出 v1 為什麼要從「全課修完之後」開始，而不是從 Ch 0 的 tabsplit 開始，以及這個選擇讓 gauntlet 看不到什麼。
- [ ] 能解釋唯一性 lemma 讓第 2 關哪一條 property 從「必要條件」變成「完整規格」。
- [ ] 能說出 Dafny 證明與候選版 Python 之間的連結是什麼、為什麼它只是抽樣。
- [ ] 能說出九個變體裡哪幾個只有一關擋得住，以及拿掉那一關的代價。
- [ ] 能解釋為什麼 float-quote、decimal-quote、half-up 在第 6 關全部 PROMOTE，以及這說明了 shadow 的什麼限制。
- [ ] 能說出 g5 和其他關卡回答的問題有什麼不同，以及 5/5 為什麼不夠讓 agent 無人看管。
- [ ] 能解釋為什麼 AI reviewer 找到的兩個問題七關都看不到，以及要怎麼把它們變成下一輪 gauntlet 的檢查。
- [ ] 能從 transcript 判斷一次 trial 的 agent 有沒有真的驗證過，而不是讀它的最後回覆。
- [ ] 能說出自己的 gauntlet 和參考解答的差異，並解釋各自的取捨。

## 延伸閱讀

- **[Google SRE Workbook, Chapter 16: Canarying Releases](https://sre.google/workbook/canarying-releases/)** — Google SRE
  - 讀「Selecting and Evaluating Metrics」與「Before/After Evaluation Is Risky」兩節，再讀「Related Concepts」底下的「Traffic Teeing」（就是 shadow traffic）。能學到：canary 的指標要「指出問題、具代表性、可歸因」，以及為什麼前後比較不可靠——對照第 6 關的流量分布假設。前提：知道 canary 是什麼（Ch 44）。
- **[τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains](https://arxiv.org/abs/2406.12045)** — Yao 等（2024）
  - 讀定義 pass^k 的那一節（`lab/ch40/passk.py` 的出處）。能學到：為什麼「k 次全部成功」比「k 次至少一次成功」更接近部署時你在乎的量，也就是第 5 關回答的問題。前提：Ch 40 的 pass@k。
- **[Dafny Reference Manual](https://dafny.org/latest/DafnyRef/DafnyRef)** — Dafny 團隊
  - 讀 lemma、ghost 與 `dafny translate` 的章節。能學到：第 3 關的兩件事——證明不產生程式碼（ghost／lemma），以及被翻譯成 Python 的只有非 ghost 的部分，所以「證明接回 Python」一定要靠差分或執行期檢查。前提：Ch 26。
- **[Feature Toggles (aka Feature Flags)](https://martinfowler.com/articles/feature-toggles.html)** — Pete Hodgson（martinfowler.com）
  - 讀 Toggle Router 與 Release Toggles／Ops Toggles 兩類的比較。能學到：第 6 關的 `flags.py` 是哪一種開關、為什麼它該短命；把 kill switch 留在 gauntlet 之後的理由。前提：無。
- **[Practical Mutation Testing at Scale](https://arxiv.org/abs/2102.11378)** — Petrović、Ivanković、Fraser、Just（2021）
  - 讀他們如何只在 code review 的 diff 上產生 mutant、並過濾「不值得回報」的 mutant 那幾節。能學到：為什麼第 2 關的 mutation 只跑 `tabsplit.ledger*`、只當建議層，以及錯誤訊息類倖存者要怎麼處理。前提：Ch 17。

到這裡，你手上的不是一套「保證正確」的流水線，而是一張逐關標好成本與盲點的地圖——下一個 agent 交來的 PR，你知道該把錢和時間花在哪一關。

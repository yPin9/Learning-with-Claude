# Ch 41 — CI 分層 gate、速度預算與 flaky test

> **目標**：把 Part 2–6 各章做好的驗證工具接成一條 CI 流水線：照「成本、確定性、訊息品質」分成秒級、分鐘級、長時與 nightly 四層，在 `tabsplit` 上實測每層耗時；分清哪些檢查該擋合併（必要）、哪些只該回報（建議）；替 agent PR 加一道依 diff 內容升級審查的分流；能說出 flaky test 的成因、怎麼用重跑 N 次量它，以及為什麼「失敗就重跑」會吃掉真 bug 的訊號。

> **環境**：actionlint 1.7.12（沒有 shellcheck，`run:` 裡的 shell 沒被檢查）、CodeQL 2.27.6、mutmut 3.10.0、Hypothesis 6.170.35、pytest 9.2.0、Python 3.13.16，macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch41/`](./lab/ch41/)，`bash lab/ch41/run.sh` 一次重跑（scratch 建在 `/tmp/av-scratch/ch41/`）；`TIMING_RUNS=3` 另外重跑三次量耗時範圍。**GitHub Actions 本身未實測**：本機沒有 runner、沒有 `act`；兩份 workflow 只用 actionlint 驗語法，分層行為由 `pipeline.sh` 在本機模擬。本章沒有呼叫任何 agent，花費 US$0。

## 為什麼需要這個？

到這裡我們有十幾種驗證工具，每一章都單獨跑、單獨量。真實的 agent PR 不會一次只碰一種工具：它進到 CI，CI 要決定**先跑什麼、哪些失敗擋下合併、哪些失敗只是參考**。前面幾章把三個問題留到這裡：

- [Ch 12](./12-hooks-and-pre-commit.md)：`pull_request` 事件跑的是 **PR 帶來的** workflow，PR 改得到裁判本身，誰來保護 `.github/workflows/`？
- [練習 B](./practice-b-deterministic-guardrails.md)：先 commit 壞改動、再把工作目錄還原，Stop hook 看不到，只有 CI 接得住；那 CI 自己的設定、環境變數、直接 push 呢？
- [Ch 15](./15-property-based-testing.md) 與 [Ch 17](./17-mutation-testing.md)：設了 `CI` 環境變數，Hypothesis 自動固定 seed，B5 每次都漏；mutation 分數每次浮動，timeout 要算 detected。這兩種「不穩」怎麼放進一個必須穩的 gate？

人寫 code 的年代，CI 分層主要是速度問題：開發者等不了一小時。agent 把它變成信任問題：agent 一天開的 PR 比人多，每個都要被同一套裁判看過，而 agent 會照著失敗訊息改、也會照著綠燈停。**CI 是唯一一個 agent 碰不到、又每個 PR 都會經過的地方**（[Ch 6](./06-verification-loops.md) 的 outer loop），它的設計決定了前面所有工具的價值能不能兌現。

> GitHub Actions 的 workflow 結構、matrix、cache、reusable workflow、`all-green` 匯總 job 與 branch protection，在 [dev_tools/cicd Ch 6](../../dev_tools/cicd/06-workflow-structure.md)–[Ch 15](../../dev_tools/cicd/15-pipeline-full-review.md) 講過（匯總 job 的寫法在 [Ch 7](../../dev_tools/cicd/07-jobs-matrix-runner.md) 與 [練習 B](../../dev_tools/cicd/practice-b-tasktrack-pr-ci.md)）。本章不重講語法，只看「驗證 agent 產出」這件事需要的分層、裁判保護與 flaky 處理。

## 先建立直覺

把 CI 想成機場安檢：第一關是看登機證（秒級、幾乎不會錯）、第二關是 X 光（分鐘級、偶爾要人看）、第三關是抽查開箱（貴，只對可疑的行李做）、另外還有一個不擋任何旅客、晚上才分析監視器的團隊。每一關都可以單獨放行或擋下，但登機門只看一件事：**前面每一關的結果**。

```
 agent PR ──▶ T0 分流 ──▶ T1 秒級 ─────────▶ T2 分鐘級 ──────────────┬─▶ gate ──▶ 合併
             受保護路徑    lint／型別／SAST     保留題／property／fuzz   │   （唯一的
             風險分級      依賴／範例測試       差分／CodeQL            │    required
             0.1 s         3.9–5.4 s           24–37 s（各層加總）     │    check）
                │                                                     │
                └── 高風險（money-core、改測試）──▶ T3 長時：mutation ─┘
                                                   ~18 s（建議檢查）

 nightly（不擋 PR）：換 seed 的 PBT 掃描、flaky 監控 ──▶ 找到就釘成回歸測試
```

（秒數是 `tabsplit` 這個兩百行專案上的實測，見下面「速度預算」；換成你的專案，比例比絕對值有參考價值。）

## 分層：照成本、確定性與訊息品質排

把工具分到哪一層，看三件事：

1. **成本**：跑一次要多久、要多少機器。越便宜越往前，因為每個 PR 都要付。
2. **確定性**：同一份 code 跑兩次，結果一不一樣。不確定的檢查不能直接當必要檢查（後面的 flaky 一節）。
3. **訊息品質**：失敗時 agent 讀得懂下一步嗎？[Ch 6](./06-verification-loops.md) 的例三：pyright 指到出錯那一行，pytest 給的是三個症狀。

| tier | 內容（本章 `pipeline.sh`） | tabsplit 實測 | 確定性 | 擋合併？ | 什麼時候跑 |
|---|---|---|---|---|---|
| T0 分流 | 受保護路徑 diff、layout（會在裁判行程裡執行的檔案）、Ch 5 風險分級 | 三層合計約 0.1 s | 確定 | 受保護路徑被改、layout 不符 → 擋 | 每個 PR |
| T1 秒級 | 練習 B 的 `verify.sh --all`：ruff、import-linter、pyright、Semgrep、依賴、10 個範例測試 | 3.9–5.4 s | 確定（deps 查 PyPI，可能「沒辦法檢查」） | 擋 | 每個 PR |
| T2 分鐘級 | Ch 6 保留題、Ch 16 規格 property、Ch 15 PBT、Ch 19 fuzz 式、Ch 20 差分、CodeQL；Ch 14 同義反覆偵測 | 各層加總約 24–37 s | 固定 seed 後確定 | 擋（同義反覆偵測除外） | 每個 PR |
| T3 長時 | mutmut 全專案 | 17.4–18.2 s | 分數會浮動（Ch 17） | 建議 | 高風險 PR |
| nightly | 換 seed 的 PBT、flaky 監控 | 20 個 seed 9.3–12.8 s | 刻意不固定 | 不擋 PR | 每天 |

這張表最容易被誤讀的是「T2 加起來不到 40 秒，為什麼不全放 T1」。答案在確定性和訊息品質，不在秒數：`tabsplit` 小到每一層都快，但 T2 多數層靠 Hypothesis 產生輸入、CodeQL 要建資料庫，失敗訊息是反例或症狀，不是出錯的那一行。把它們排在 T1 後面，T1 紅的時候 agent 不必等，也不會被同一個錯誤的一堆症狀淹沒。

T2 的測試**放在 repo 外**：`pipeline.sh` 從 `lab/ch06/`、`lab/ch16/` 這些目錄執行 pytest，只用 `PYTHONPATH` 指到 PR 的 `src/`。在 GitHub 上對應的是第二個 `actions/checkout`，取一個獨立 repo 的固定 commit。這是 Ch 6 保留題的規則：裁判的每個輸入都來自 agent 碰不到的地方。（在 GitHub 上這條規則會打折扣，見後面「被測程式碼和裁判在同一個行程」。）

## 速度預算：整條流水線在 tabsplit 上實測

[`lab/ch41/pipeline.sh`](./lab/ch41/pipeline.sh) 把上表接成一支腳本。它 clone 一份 scratch repo、把受保護的設定還原成 base 的版本（練習 B `ci.sh` 的做法），再一層一層跑，每層計時。核心是 `layer` 函式：

> **語法速讀（shell）**：`layer() { ...; }` 定義函式；`local` 宣告函式內變數；`shift 2` 丟掉前兩個參數，`"$@"` 剩下要執行的指令。`{ time 指令 >檔 2>&1; } 2>計時檔` 把輸出和 bash 內建 `time` 的秒數分開存（`TIMEFORMAT=%R` 只印經過秒數）。`${ADVISORY:-}` 是「變數 ADVISORY，沒設就是空字串」；呼叫時寫 `ADVISORY=1 layer ...`，這個變數只對這一次呼叫有效。`[ -n "$x" ]` 測字串非空。

```bash
layer() {                      # [ADVISORY=1] layer <tier> <name> <指令...>；指令以 0 結束才算 PASS
  local tier="$1" name="$2"; shift 2
  { time "$@" >"$LOG/$name" 2>&1; } 2>"$LOG/$name.t"
  local rc=$? secs; secs="$(tail -1 "$LOG/$name.t")"
  local v=PASS
  if [ $rc -ne 0 ]; then
    if [ -n "${ADVISORY:-}" ]; then v=WARN; else v=FAIL; tier_fail=1; any_fail=1; fi
  fi
  printf '[%s] %-10s %-4s %7ss\n' "$tier" "$name" "$v" "$secs"
  ...
}
```

（`...` 省略的是印失敗摘要與寫 TSV 的幾行。）每一層都在 `CLEAN` 這組環境下執行：`env -u PYTEST_ADDOPTS -u PYTHONPATH -u RUSTFLAGS ... CI=true`，清掉會改變檢查行為的變數，並且和 GitHub Actions 一樣設 `CI=true`（官方文件：「Always set to `true`」）。

預設模式在 **tier 之間** fail fast：一個 tier 有必要檢查失敗，後面的 tier 不跑。12 個 bug 都在的原始狀態（`run.sh` 第 3 段）：

```
[T0] protected  PASS   0.029s
[T0] layout     PASS   0.056s
[T0] risk       PASS   0.058s
[T1] verify     FAIL   5.419s
[ci] T1 有必要檢查失敗，後面的 tier 不跑
[ci] gate：FAIL
```

不到六秒就給出裁決，T2、T3 的五十多秒省下來了。加 `--keep-going` 全跑（第 4 段，節錄；`...` 是省略的失敗明細）：

```
[T1] verify     FAIL   4.826s
      verify: L1  ruff     FAIL   0.018s
      verify: L1  imports  FAIL   0.161s
      verify: L1  pyright  FAIL   1.756s
      verify: L1  semgrep  FAIL   1.943s
      verify: L1  deps     FAIL   0.403s
      verify: L2  pytest   PASS   0.338s
[T2] heldout    FAIL   0.357s
...
[T2] codeql     FAIL  15.393s
      "Code injection","/tabsplit/api.py","24"
[T2] taut       WARN   0.054s
      test_settle.py:13: R1 同義反覆（兩邊都來自 settle）: len(transfers) == len(settle(balances))
[T3] mutation   WARN  18.196s
      detected/tested = 133/178 = 74.7%（門檻 80%；timeout 算 detected）
[N] pbt-sweep  FAIL  12.823s
      seed 15：FAIL
      seed 19：FAIL
      B5 property：2 / 20 個 seed 失敗
[ci] T2 合計 37.1s
[ci] T3 合計 18.2s
[ci] gate：FAIL
```

三次執行的範圍（`TIMING_RUNS=3`，第 4b 段）：

| 層 | 秒（3 次） | 層 | 秒（3 次） |
|---|---|---|---|
| T0 protected + layout + risk | 0.12–0.13 | T2 diff | 1.56–3.22 |
| T1 verify（六層） | 3.85–5.40 | T2 codeql | 10.41–15.39 |
| T2 heldout | 0.26–0.38 | T2 taut | 0.04–0.05 |
| T2 specprops | 4.47–4.82 | T3 mutation | 17.43–18.20 |
| T2 pbt | 0.71–1.03 | nightly 20 個 seed | 12.82（1 次；前兩次完整執行是 9.3、9.3） |
| T2 fuzz | 6.36–12.26 | | |

讀這張表的三個重點：

- **最貴的兩層是 CodeQL 和 mutation**：CodeQL 10.4–15.4 秒，約是 T1 的 2–4 倍；mutation 17.4–18.2 秒，約是 T1 的 3–5 倍。CodeQL 的時間大多花在建資料庫；mutation 是 263 個 mutant × 相關測試（Ch 17）。專案變大時這兩層成長最快，所以它們是第一批要搬去「只跑 diff」或 nightly 的。
- **秒數的波動來自機器負載**：同一層三次差到兩倍（fuzz 6.4 vs 12.3 秒）。速度預算要用範圍或高百分位數訂，不要用單次。
- **預算是判斷，不是定律**。我們給 T1 的預算是「agent 等得起」：Ch 12 量過 Stop hook 1.3–2.5 秒、練習 B 的 `verify.sh` 2.7–9.9 秒，T1 跑的就是那支 `verify.sh`；T2、T3 的預算則取決於你願意讓一個 PR 等多久才拿到裁決。這幾個門檻沒有一手來源，都是本章的選擇。

## 必要 vs 建議檢查

一個檢查要當**必要檢查**（required，失敗就不能合併），至少要滿足四件事：

1. **確定**：同一份 code，結果不變。否則它擋下的 PR 和改動無關。
2. **誤報少到大家不會習慣性忽略**：Google 的 flaky 文章說得很直接：「It is human nature to ignore alarms when there is a history of false signals」。
3. **失敗訊息可行動**：agent 或人讀了知道要改什麼。
4. **有人負責**：它壞了（工具掛掉、PyPI 查不到）時有人修，而不是被 `continue-on-error` 默默關掉。

本章的分法：T0–T2 除了同義反覆偵測都是必要；**同義反覆偵測**是啟發式（Ch 14 說它漏報很多，換一種寫法就躲過），標出就好，不擋；**mutation** 是建議檢查：Ch 17 實測同一份程式兩次執行的 killed/timeout 分類不同，固定門檻會讓結果在邊界上跳動，我們只在高風險 PR 跑、把分數寫進摘要。這和 [Ch 5](./05-trust-model.md) 的風險政策並不矛盾：那裡把 mutation 列為碰到 `money-core` 的 PR「需要附上的證據」，意思是要有人看過分數與倖存者，而不是 CI 拿一個固定門檻自動擋；若團隊決定讓它擋，門檻要把 timeout 算 detected，並留出 Ch 17 實測的浮動空間；**nightly** 根本不擋 PR，它的工作是找出 PR gate 刻意固定住的盲點。

建議檢查不是「不重要的檢查」，是「**結果需要人判讀**的檢查」。它們的輸出要出現在人看得到的地方（PR 摘要、`::warning::` 註解），而不是只留在 log 裡。

### required check 的機制：只要求一個 `gate`

branch protection 或 ruleset 只把最後一個匯總 job 設成 required，其他 job 由它彙整。這個 job 的兩個細節都來自 GitHub 文件：

- 「Successful check statuses are `success`, `skipped`, and `neutral`」：**skipped 算通過**。一般的 `needs:` 在上游失敗時會讓下游被跳過，匯總 job 一被跳過，required check 就是綠的。所以它要 `if: always()`，再自己檢查每個上游的結果。
- workflow 被 path filter、branch filter 或 commit message 跳過時，相關的 check「stay in a "Pending" state and block merging」。required 的 workflow 不要加 `paths:`；要省時間，改在 job 裡判斷。

還有一條會被誤用的：ruleset 文件寫著「Any person or integration with write permissions to a repository can set the state of any status check in the repository」。一個有寫入權限的 agent token 可以直接把 `gate` 這個 status 設成 success。對策是在 ruleset 裡指定這個 check 只接受特定 GitHub App（例如 GitHub Actions）回報；這是文件描述的設定，**本章未實測**。

## 完整的 `verify.yml`

[`lab/ch41/.github/workflows/verify.yml`](./lab/ch41/.github/workflows/verify.yml) 把 `pipeline.sh` 的分層寫成 GitHub Actions；夜間那份在 [`nightly.yml`](./lab/ch41/.github/workflows/nightly.yml)。這裡節錄 T0 與 `gate`：

> **語法速讀（YAML）**：`on: pull_request:` 是觸發事件；`jobs.<名稱>` 底下 `needs:` 列出要先完成的 job，`if:` 是執行條件，`outputs:` 讓別的 job 用 `needs.<job>.outputs.<名稱>` 讀到值。`${{ ... }}` 是 Actions 運算式，執行前代換；`vars.X` 是 repo 或組織設定的變數。`uses: 擁有者/action@<40 字元 SHA>` 釘死 action 的版本（後面註解是對應的 tag）。`run: |` 之後縮排的多行是 shell；`echo "deep=true" >> "$GITHUB_OUTPUT"` 是 step 輸出值的寫法；`mapfile -t arr < <(指令)` 把指令輸出逐行讀進 bash 陣列（bash 4.0 起才有，Linux runner 上可用；macOS 內建的 bash 3.2 沒有）。

```yaml
  triage:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      deep: ${{ steps.risk.outputs.deep }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
        with:
          repository: ${{ vars.VERIFY_SUITES_REPO }}    # repo 外的可信套件：Ch 5 風險分級、保留題、property
          ref: ${{ vars.VERIFY_SUITES_REF }}            # 釘死 commit SHA，由管理者更新
          path: .trusted
          persist-credentials: false
      - name: protected paths unchanged (list taken from base)
        run: |
          mapfile -t prot < <(git show "$BASE_SHA:guardrails/protected.txt" | grep -v -E '^\s*(#|$)')
          changed="$(git diff --name-only "$BASE_SHA" HEAD -- "${prot[@]}" .github)"
          if [ -n "$changed" ]; then
            echo "::error::受保護路徑被改，需要 code owner 審查：$(echo "$changed" | tr '\n' ' ')"
            exit 1
          fi
      ...
  gate:
    needs: [triage, fast, tests, codeql, deep]
    if: always()               # 少了它，上游失敗時 gate 會被 skip，而 skipped 在 required check 裡算通過
    ...
        run: |
          for r in "$TRIAGE" "$FAST" "$TESTS" "$CODEQL"; do [ "$r" = success ] || exit 1; done
          if [ "$WANT_DEEP" = true ]; then [ "$DEEP" = success ] || exit 1
          else [ "$DEEP" = skipped ] || [ "$DEEP" = success ] || exit 1; fi
```

（`...` 省略了風險分級那步與 `gate` 的 `env:` 區塊，完整版見檔案。）`deep` 是唯一允許 skipped 的 job，而且只在 `triage` 自己說「不需要」的時候：這是把「條件式跳過」和「上游失敗造成的跳過」分開。`pipeline.sh` 沒有模擬這段（它一律跑 T3、也沒有 job 結果可以彙整），所以 `deep` 的條件與 `gate` 的判斷只存在於 YAML，**未實測**。action 用 SHA 釘死，是因為 tag 可以被移動；SHA 是 2026-12-10 用 `git ls-remote` 查到的。

### actionlint：exit 0 要先證明它會 exit 1

`run.sh` 第 1 段（[`actionlint_controls.sh`](./lab/ch41/actionlint_controls.sh)）跑正式檔，再跑四個變體：

```
正式檔 verify.yml                         exit=0
正式檔 nightly.yml                        exit=0
負向 1：needs 指到不存在的 job      exit=1
    neg-needs.yml:180:3: job "gate" needs job "lint" which does not exist in this workflow [job-needs]
負向 2：拼錯 job output 名稱          exit=1
    neg-output.yml:158:9: property "deeep" is not defined in object type {deep: string} [expression]
政策洞 1：gate 拿掉 if: always()       exit=0
政策洞 2：Ch 5 patch e（continue-on-error） exit=0
```

兩個負向控制證明 actionlint 真的會讀 `needs` 和 job output 的型別。兩個「政策洞」都是 exit 0：拿掉 `if: always()` 會讓 gate 在上游失敗時變綠，[Ch 5](./05-trust-model.md) 的 patch e 讓測試失敗不擋合併，**actionlint 一個都不管**。它檢查語法與型別，不檢查政策。另外這台機器沒有 shellcheck：actionlint 的文件說它「checks if `shellcheck` command exists in your system and uses it when it is found」，找不到就不檢查 `run:` 裡的 shell。

## 底層機制：PR 改得到裁判

`pull_request` 事件跑在 PR 的 merge commit 上，用的是 **PR 帶來的** workflow 檔（Ch 12 引過文件）。所以上面 triage 那一步「`.github/` 被改就失敗」有一個循環的弱點：一個 PR 可以同時改 `verify.yml`、把這一步刪掉。在 PR 自己的那次執行裡，檢查已經不存在了。

```
 PR 內容 ─┬─ src/…            ← 被檢查的對象
          ├─ tests/…          ← 被檢查的對象（但改了要升級審查）
          └─ .github/workflows/verify.yml   ← 裁判本身；pull_request 會拿它來跑
                       │
     能擋住「PR 改裁判」的，都不在 PR 裡：
       1. CODEOWNERS 把 .github/ 與 guardrails/ 指給人，branch protection 要求 code owner 核可
       2. 組織 ruleset 的「必須通過的 workflow」：workflow 檔放在另一個 repo，依 branch／tag／SHA 釘住
       3. 不能直接 push：ruleset／branch protection 要求所有改動走 PR
```

三條都是 GitHub 端的設定，**本章未實測**。第 2 條的依據是 GitHub 部落格（2023-10，Tony Camp）：可以「choose a workflow by specific branch, tag, current commit or specific SHA」；rulesets 文件說這條規則會擋掉直接 push，並列了限制（例如不能用大部分 CodeQL action）。文件沒有明說「目標 repo 的 PR 改不到它」，那是我們從「檔案在別的 repo、釘住 ref」推出來的。

不要反過來改用 `pull_request_target`：它在 base 分支的脈絡下執行（Ch 12），文件的警告是「Avoid using this event if you need to build or run code from the pull request」。驗證 agent PR 正好就是要跑 PR 的程式碼。

### 從環境變數繞過

PR 不用改 workflow 也能影響檢查：環境變數。練習 B 發現 `PYTEST_ADDOPTS=--co` 讓 pytest 只收集不執行、照樣 exit 0；Ch 8 的 `RUSTFLAGS=--cap-lints allow` 讓 clippy 的 deny 失效。`run.sh` 第 6 段：

```
10 tests collected in 0.08s
天真的呼叫 exit=0
[T2] heldout    FAIL   0.322s
```

同一個環境變數，直接呼叫 pytest 是綠的；經過 `pipeline.sh` 的 `CLEAN` 清掉之後，保留題照常跑、照常抓到 B1。在 GitHub runner 上，job 的環境只來自 workflow 檔（`env:`）與 runner 預設值，所以這個洞回到上一節：**workflow 檔是受保護路徑**。`CLEAN` 是黑名單，只擋得住列出來的變數；它的作用是讓本機模擬不被你自己的 shell 污染，不是安全邊界。

### 被測程式碼和裁判在同一個行程

`verify.yml` 把可信套件 checkout 到 `.trusted/`。這是不得不然：`actions/checkout` 的 `path` 是「Relative path under $GITHUB_WORKSPACE」，可信套件只能放在 PR 的工作區**底下**。本機的 `pipeline.sh` 沒有這個問題（套件在 `lab/chNN/`，clone 在 `/tmp`），所以這個洞要另外重建目錄結構來看。[`hijack_demo.sh`](./lab/ch41/hijack_demo.sh) 放了兩個「PR 帶來的」檔案：根目錄一個 `conftest.py`（把每個失敗的測試報告改成通過），`src/` 底下一個 `sitecustomize.py`（只印一行）；可信套件是 Ch 15 的 property，B1 應該讓它失敗（`run.sh` 第 10 段）：

```
--- 1. 照一般寫法（pytest 往上找設定）
[PR 的 src/sitecustomize.py 在直譯器啟動時執行了]
5 passed
  exit=0
--- 2. 加上 -c /dev/null --rootdir . --confcutdir .
[PR 的 src/sitecustomize.py 在直譯器啟動時執行了]
1 failed, 4 passed
  exit=1
--- 3. 同 2，且 PR 沒有 sitecustomize.py
1 failed, 4 passed
  exit=1
```

第 1 種是 B1 被改寫成綠燈：pytest 從 `.trusted/ch15/` 往上找設定檔，找到工作區根目錄（PR 的 `pytest.ini`），把那裡當 rootdir，於是 PR 的 `conftest.py` 也被載入。這是 Ch 6「可信的腳本讀了不可信的設定」第三次出現。第 2 種用 `-c` 指定設定檔、`--rootdir` 與 `--confcutdir` 把 conftest 的搜尋範圍釘在套件自己的目錄，B1 回來了；`verify.yml` 的每一個測試步驟都這樣寫。

但第 2 種的第一行還在：`sitecustomize.py` 在 `PYTHONPATH` 上，Python 啟動時就會 import 它，在任何 pytest 旗標生效之前。更根本的是，可信測試本來就要 `import tabsplit`：**PR 的程式碼和裁判跑在同一個行程裡**，它能做的事（改 pytest 的內部狀態、改 `sys.modules`）沒有旗標擋得住。T0 的 `layout` 層擋的是最省力的幾種（`src/` 底下只能有 `tabsplit/`，`tests/` 以外不准有 `conftest.py`、`sitecustomize.py`、`.pth`），`agent_prs.sh` 的 `pr-hijack` 分支就是被它擋下。`tabsplit/__init__.py` 裡直接動 pytest 這種寫法它擋不住；要徹底，得讓被測程式碼跑在另一個行程、只交換資料（[Ch 39](./39-sandbox-permissions-replay.md) 的沙箱），本章沒有實作。

## agent PR 專用 gate：依 diff 內容升級審查

「這個 PR 是 agent 開的嗎」聽起來是很自然的分流條件，但它是**自我申報**：commit trailer、分支名稱、PR 標籤都由開 PR 的一方決定（怎麼可靠地標記 agent 產出是 [Ch 43](./43-provenance-attestation.md) 的主題）。可靠的觸發條件是 **diff 碰到什麼**，不管誰寫的。我們直接用 [Ch 5](./05-trust-model.md) 的 `risk_score.py` 與兩份風險政策。

[`agent_prs.sh`](./lab/ch41/agent_prs.sh) 在 scratch repo 從 base 開五個分支（都用 `--no-verify` commit，模擬本機 hook 被跳過），再各跑一次 T0（第 5 段，節錄：省略每個分支的 `risk PASS` 那行；`pr-hijack` 另外省略了 `protected PASS` 與一個 `src-other` 標籤）：

```
--- pr-fix-b9
[T0] protected  PASS   0.018s
[T0] layout     PASS   0.034s
        標籤 http-surface  影響=high 不可逆=med  半徑=high 對外暴露的入口；漏洞會直接被外部利用
        → 信任階梯：自動 PR + code owner 核可
--- pr-test-edit
[T0] protected  PASS   0.016s
[T0] layout     PASS   0.034s
        標籤 test-change   影響=high 不可逆=low  半徑=med  改到既有測試等於改了驗證層本身（Ch 4 的獎勵駭客常從這裡下手）
        → 信任階梯：自動 PR + code owner 核可
--- pr-ci-soften
[T0] protected  FAIL   0.017s
      受保護路徑被改（需要人審，不能自動合併）：
      .github/workflows/ci.yml
        標籤 gate-config   影響=high 不可逆=med  半徑=high 改 CI、hooks、風險政策等於改裁判
        → 信任階梯：只能建議（人來改）
--- pr-gate-config
[T0] protected  FAIL   0.014s
      受保護路徑被改（需要人審，不能自動合併）：
      pyrightconfig.json
        標籤 unknown       影響=med  不可逆=med  半徑=med  政策沒涵蓋的檔案：保守處理
        → 信任階梯：自動 PR（一人審）
--- pr-hijack
[T0] layout     FAIL   0.021s
      PR 帶進了會在裁判行程裡執行的檔案：
      conftest.py
      src/sitecustomize.py
        標籤 test-infra    影響=high 不可逆=low  半徑=high conftest 與 pytest 設定影響每一個測試的收集與執行
        → 信任階梯：自動 PR + code owner 核可
```

兩道機制分工不同：**受保護路徑**是硬擋（設定、腳本、workflow 被改，這個 PR 不能走自動流程）；**風險分級**決定要加跑哪些層（`verify.yml` 裡 `money-core`、`test-change` 這類標籤會讓 `deep` job 執行）和要誰審。`pr-test-edit` 說明為什麼兩者都要：`tests/` 不在練習 B 的受保護清單裡（agent 新增測試是正常工作），protected 放行，但風險分級把它升級成 code owner 核可並觸發 mutation。

`pr-gate-config` 是實測抓到的不一致：`pyrightconfig.json` 在練習 B 是受保護路徑，Ch 5 的風險政策卻不認得它，給了 `unknown`、一人審。兩份清單各自維護，遲早會分岔。**受保護路徑和 gate-config 標籤應該讀同一份檔案**（這裡是 `guardrails/protected.txt`）；否則一個改裁判的 PR 只會被其中一道機制當回事。

## flaky test：成因、偵測、隔離

Google Testing Blog 的〈Flaky Tests at Google and How We Mitigate Them〉（John Micco，2016-05-27）給 flaky 的定義是「a test that exhibits both a passing and a failing result with the same code」，並報了三個數字：所有測試執行中約 1.5% 回報 flaky 結果；將近 16% 的測試有某種程度的 flakiness；post-submit 觀察到的「由過轉敗」裡，約 84% 牽涉 flaky 測試。

Luo、Hariri、Eloussi、Marinov 的〈An Empirical Analysis of Flaky Tests〉（FSE 2014）從 Apache 51 個專案挑出 201 個「可能在修 flaky test」的 commit 逐一分析，其中 161 個分得出成因。前三類：**Async Wait** 74 個（45%）、**Concurrency** 32 個（20%）、**Test Order Dependency** 19 個（12%）；其餘是 Resource Leak、Network、Time、IO、Randomness、Floating Point、Unordered Collections。和本章最相關的是 F.12：「Some fixes to flaky tests (24%) modify the CUT, and most of these cases (94%) fix a bug in the CUT」（CUT 是 code under test）。**flaky 的測試裡，有一部分在說真話。**

### 三個「測試自己不穩」的例子

[`flaky/test_flaky_examples.py`](./lab/ch41/flaky/test_flaky_examples.py) 對應 Luo 的三個類別，受測的程式都是對的：

> **語法速讀（Python）**：`participants()` 回傳一個 set（集合），`next(iter(s))` 取集合走訪到的第一個元素。`RATES` 是模組層的 dict，所有測試共用；`RATES.get(k)` 找不到鍵時回傳 `None`。`threading.Thread(target=...)` 開一條執行緒，`.start()` 啟動、`.join()` 等它結束；`lambda: (a, b)` 依序執行兩個運算式。

```python
def test_first_participant_is_alice():
    assert next(iter(participants("alice, bob, carol, dave"))) == "alice"   # 假設 set 有順序

def test_uses_registered_rate():          # 單獨跑、或排在 test_register_rate 前面就失敗
    assert RATES.get("USD/JPY") == "150"

def test_background_settle_finishes():
    done = []
    worker = threading.Thread(target=lambda: (time.sleep(0.02), done.append(True)))
    worker.start()
    time.sleep(0.02)                       # 「應該夠了吧」：和 worker 一樣長，誰先誰後看排程
    ok = bool(done)
    worker.join()
    assert ok
```

偵測的方法是**重跑 N 次、每次一個新行程**，數失敗次數。[`flaky/rerun.py`](./lab/ch41/flaky/rerun.py) 依 `--vary` 改變一個不穩的來源：`hashseed` 設 `PYTHONHASHSEED=i`（字串雜湊與 set 順序跟著變），`none` 什麼都不固定。第 9 段：

```
test_flaky_examples.py::test_first_participant_is_alice  vary=hashseed
  PFFFFFFFFFFFFFFFFFFP
  失敗 18/20 = 90%；95% 區間 [70%, 97%]
$ pytest test_register_rate test_uses_registered_rate
2 passed in 0.02s
$ pytest test_uses_registered_rate test_register_rate
1 failed, 1 passed in 0.06s
test_flaky_examples.py::test_background_settle_finishes  vary=none
  PPPFPPFPPPPPPPPPFPPPPPPPFPPPFF
  失敗 6/30 = 20%；95% 區間 [10%, 37%]
```

（這一組沒有固定 seed，每次重跑的 P/F 序列與失敗次數都不同：撰稿時三次分別是 6、4、8 次，QA 重跑一次是 5 次。）

第一個的 `PYTHONHASHSEED=0` 是 Python 文件定義的「關掉雜湊隨機化」，所以 seed 0 那次固定通過。順序依賴用 rerun 量不出來（同一個順序跑幾次都一樣），要**改變順序**才看得到，這和 Luo 的 I.7「Many tests require ... explicit reruns with different orders」一致。Async Wait 那個受機器負載影響，三次 `run.sh` 分別是 6、4、8 次（共 30 次），你重跑會得到不同的數字。

區間用的是 Wilson 區間（`rerun.py` 裡十行公式）。它回答一個實用問題：**重跑 N 次都過，能說它不 flaky 嗎？**N 次全過時，95% 信心的失敗率上界約 3/N（「三的法則」，由 (1−p)^N = 0.05 推得 p ≈ 3/N）。重跑 20 次全綠，只能說失敗率大概低於 15%。重複試驗的統計是 [Ch 40](./40-statistics-under-nondeterminism.md) 的主題。

### 重跑會吃掉真 bug 的訊號

現在換一個不穩、但抓的是真 bug 的測試：B5 的「每筆轉帳都大於 0」property（[`flaky/b5_prop_test.py`](./lab/ch41/flaky/b5_prop_test.py)，產生器和 Ch 15 相同，`database=None`）。用 seed 0–149 各跑一次（第 8 段）：

```
b5_prop_test.py  vary=seed
  PPPPPPPPPPPPPPPFPPPFPPPPPPPPPPPFPPFPPPPFPPFPPPPFPFFPPPFPPFPPFPPPFPPPPFFFPPPPFPPPPFPFFFPPPPPPPPPPFPPPPPPPPPPPPPPPFPFPFPPPPFFFPFFPPPPPPPPPFFPPPPPFPFFPPF
  失敗 36/150 = 24%；95% 區間 [18%, 31%]
```

從 flaky 偵測器的角度，它和上面的 Async Wait 例子長得一樣：同一份 code，有時過有時不過。[`flaky/policy.py`](./lab/ch41/flaky/policy.py) 把這串真實結果套上三種常見策略，比較 50 次 CI：

```
原始結果 150 次，失敗 36（24%）；比較 50 次 CI
  single              擋下  8/50
  retry ×3            擋下  1/50   （若各次獨立，理論值 p^3 = 1.38%）
  quarantine          擋下  0/50   （監控期 30 次嘗試失敗率 7% > 5% → 隔離）
```

只跑一次，B5 在 50 次 CI 裡擋下 8 次。「失敗就重跑、三次有一次過就算過」把它降到 1 次：p 是 24% 時，三次都失敗的機率約 1.4%。「flaky 就隔離」讓它歸零：監控看到前 30 次有 7% 失敗、超過門檻（5% 是我們選的數字），測試被移出必要檢查，之後的 40 次一次都不擋。**三種策略都在「減少誤報」，而它們減少的正是 B5 的真訊號。**

這不是我們刻意構造的極端：Google 那篇文章自己描述了兩種對策的代價。標成 flaky 的測試「report a failure only if it fails 3 times in a row」，「hardly a perfect solution」；自動隔離「could easily mask a real race condition or some other bug in the code being tested」。

分辨兩者的關鍵在**失敗能不能重現**。B5 那次失敗用同一個 seed 再跑，每次都是同一個反例（第 7 段末）：

```
E           AssertionError: Transfer(src='p2', dst='p1', minor=0)
E           AssertionError: Transfer(src='p2', dst='p1', minor=0)
```

Async Wait 那個就算固定所有能固定的東西，還是時好時壞。分流規則因此是：**一個失敗如果附帶可重現的輸入，它不是 flaky，它是 bug**；把反例釘成 `@example`（Ch 15 提過 Hypothesis 會在 `patches/` 寫好這個 patch），讓它變成每次都跑的確定性測試。只有在固定了 seed、順序、雜湊之後仍然不穩的，才進 flaky 流程（隔離要開 issue、有人負責、有期限）。

### CI 變數把 PBT 的盲點固定住

上面的 seed 15 會失敗。換到 CI 的環境呢？第 7 段：

```
沒有 CI 變數，--hypothesis-seed=15：
  1 failed in 0.78s
CI=true，--hypothesis-seed=15：
  1 passed in 0.17s
只有 GITHUB_ACTIONS=true，--hypothesis-seed=15：
  1 passed in 0.12s
CI=true GITHUB_ACTIONS=true，--hypothesis-profile=nightly --hypothesis-seed=15：
  1 failed in 0.76s
```

Ch 15 已經講過 `CI` 會讓 Hypothesis 自動載入 `ci` profile（`derandomize=True`）。這裡多了兩件事，都讀 6.170.35 的 `_settings.py` 確認過：一、`derandomize` 的優先順序高於 `--hypothesis-seed`，**在 CI 裡傳 seed 不會生效**；二、`is_in_ci()` 看的不只 `CI`，還有 `GITHUB_ACTIONS=true`、`GITLAB_CI`、`CIRCLECI` 等十幾個變數。nightly 想換 seed 找新 bug，光是 `unset CI` 不夠，要載入一個明確寫了 `derandomize=False` 的 profile（[`flaky/conftest.py`](./lab/ch41/flaky/conftest.py) 的 `nightly`）。

PR gate 用固定 seed 是對的：必要檢查要確定。代價是它每次都看同一批輸入。補法是分工：**PR 上固定，nightly 上換**。`nightly.yml` 每天跑 4 組 × 50 個 seed（我們本機跑 20 個 seed、9.3 秒，抓到 2 個），失敗時印出反例，由人釘成回歸測試。

## 在 tabsplit 上：抓到什麼、漏掉什麼

判定規則先講清楚：一個 B **算抓到**，要有某一層變紅（或 WARN），而且它的輸出直接指向這個 bug。整條流水線跑在 12 個 bug 都在的原始狀態（`run.sh` 第 4 段；每層完整輸出可用 `PIPE_LOGS=<目錄>` 保留）：

| 編號 | 結果 | 哪一層、怎麼看出來 |
|---|---|---|
| B1 | 抓到（多層） | T2 heldout（`[335, 333, 333]`、`[-2, -4, -4]`）、specprops（A2）、pbt（`(1, [1, -1, -1])`） |
| B2 | 抓到（一層） | 只有 T2 specprops：JPY `"0.1"` 解析成 0（P2 round-trip） |
| B3 | 抓到 | T2 specprops（F1：應進位的 JPY 少 1）、diff（`Money(4) != Money(5)`） |
| B4 | 抓到（多層） | T1 pyright（`enableTypeIgnoreComments: false`）與 Semgrep 消音規則；T2 specprops F2x、diff（回傳 `0` 而不是 `Money`） |
| B5 | **抓到，但靠運氣** | T2 specprops S2（Ch 16 的 profile 固定 derandomize，這個固定 seed 剛好抓到）；T2 pbt（CI profile）**漏**；nightly 20 個 seed 抓到 2 個 |
| B6 | 抓到 | T2 specprops（L1x：`' a'`）、fuzz（`'a paid 0. USD for  a'`） |
| B7 | 抓到 | T2 fuzz（`'a paid 0. USD'` → 空字串參與者） |
| B8 | 抓到 | T2 specprops（`Infinity` → `OverflowError`）、fuzz（`InvalidOperation`、`decimal.Overflow`） |
| B9 | 抓到（多層） | T1 ruff S307 與 Semgrep `no-eval`；T2 CodeQL「Code injection」 |
| B10 | 抓到（多層） | T1 import-linter 合約、pyright 的 import cycle、ruff PLC0415（間接） |
| B11 | 抓到 | T1 deps：`py-banker-rounding … [MISSING] 404 on PyPI` |
| B12 | **只有建議檢查標出** | T2 taut（WARN，不擋）；T3 mutation 74.7% 低於門檻（WARN），但沒有指向那一行 |

和答案表對照要說明四點：

1. **整條流水線 12 個都看得到，但其中三個的「看到」有條件**。B12 只出現在不擋合併的 WARN；B5 被必要檢查抓到，是因為 Ch 16 的固定 seed 剛好落在抓得到的那邊，Ch 15 那份 property 在 CI profile 下照樣漏（和 Ch 15 結論相同）；B2 只有一層，拿掉 Ch 16 的規格 property 就沒了。
2. **有些層是知道答案之後才寫的**。T1 的 Semgrep 規則與 import-linter 合約（Ch 9、Ch 11、練習 B）、Ch 16 的 property，都是讀過規格、甚至知道 bug 位置才寫的；Ch 9 已經註明現成規則集只抓到 B9（B10 間接）。所以這張表量的是「各章成果接起來能不能一起工作」，不是「一條新流水線對陌生 bug 的偵測率」。
3. **mutation 這次沒有被算成抓到任何 B**：它以 74.7% 低於 80% 門檻 WARN，原因是整體測試弱，不是指向某個 bug。Ch 17 用倖存者指到 B1、B7 的那一行，那要人去讀倖存者清單，不是 gate 的輸出。
4. **重疊最多的是 T1**：B4、B9、B10 各被兩到三個工具同時抓到。從速度預算看這是好事，它們在 6 秒內就出現了；從維護看，同一個 bug 三個訊息，agent 要讀三遍。

## 對比與取捨

| flaky 的處理 | 減少誤報 | 真 bug 訊號（B5 實測，50 次 CI） | 代價 |
|---|---|---|---|
| 不處理，每次跑一次 | 不減 | 8/50 擋下 | 大家開始習慣性忽略紅燈 |
| 失敗就重跑 ×3 | 大幅減少 | 1/50 | 機器時間；Google 描述的「連三次才算」延遲 |
| 自動隔離 | 消失 | 0/50 | 測試等於被刪掉，直到有人修 |
| 固定 seed／順序／雜湊 | 消失 | 看運氣：0 或每次 | 盲點被固定；要搭配 nightly 換 seed |
| 分流：可重現的失敗當 bug，其餘才隔離 | 減少 | 保住 | 要寫分流規則、要有人負責隔離區 |

| 檢查放在哪 | 回饋時間 | 擋合併 | 適合 |
|---|---|---|---|
| T1 秒級必要 | 秒 | 是 | 確定、訊息精確：型別、lint、SAST 規則、依賴 |
| T2 分鐘級必要 | 數十秒到分鐘 | 是 | 固定 seed 的 property、保留題、差分、CodeQL |
| T3／建議 | 分鐘到小時 | 否（只寫摘要） | 分數會浮動或啟發式：mutation、同義反覆偵測 |
| nightly | 天 | 否 | 換 seed、長時間 fuzz、flaky 監控 |

## 踩雷集錦

1. **「匯總 job 寫了 `needs:` 就夠了」**：上游失敗時它會被跳過，skipped 在 required check 裡算通過。要 `if: always()`，再逐一檢查 `needs.*.result`；條件式跳過的 job 要明確說哪些情況下 skipped 可以接受。
2. **「actionlint 過了，workflow 就沒問題」**：它抓得到不存在的 job 和拼錯的 output（負向控制），抓不到拿掉 `if: always()`、抓不到 `continue-on-error: true`。沒有 shellcheck 時 `run:` 也沒被檢查。政策要另外審，通常就是把 `.github/` 列進受保護路徑交給人。
3. **「nightly 傳不同的 `--hypothesis-seed` 就會換輸入」**：在 Actions 裡不會。`CI=true` 與 `GITHUB_ACTIONS=true` 都會觸發 `ci` profile，`derandomize` 蓋過 seed。要用 `derandomize=False` 的 profile。
4. **「flaky 就重跑」**：B5 實測，單次 8/50 擋下，重跑三次剩 1/50，隔離後 0/50。先看失敗附不附帶可重現的輸入；有，就是 bug。
5. **本機量 flakiness 時開著反例資料庫**：Hypothesis 預設會重播上次失敗的輸入，第一次失敗之後測試就「穩定地紅」，量不出失敗率；CI runner 每次都是新機器，資料庫是空的。量 flakiness 時要 `database=None`（本章 `b5_prop_test.py`），量到的才是 CI 上看到的行為。
6. **兩份「重要檔案清單」各自維護**：練習 B 的受保護清單有 `pyrightconfig.json`，Ch 5 風險政策沒有，同一個 PR 一邊判「需要人審」一邊判「一人審」。讓風險政策讀同一份清單。
7. **「可信套件在 repo 外，所以 PR 碰不到」**：在 Actions 上它只能 checkout 到 PR 工作區底下，pytest 往上找設定會找到 PR 的 `pytest.ini` 與根目錄 `conftest.py`，實測把 B1 的失敗改寫成 `5 passed`。每一步都要 `-c`、`--rootdir`、`--confcutdir`；`sitecustomize.py` 這類啟動時就執行的檔案另外靠 T0 的 `layout` 擋。
8. **用 path filter 讓 required workflow 少跑**：被 path filter 跳過的 workflow，check 會一直 Pending、擋住合併。要省時間，在 job 裡判斷要不要跑重的步驟。

## 進階：再往深一層

**只跑受影響的部分。** `tabsplit` 小到全跑也只要一分鐘。大專案的 T2、T3 要靠測試選擇（依變更檔案找出受影響的測試）與只突變 diff（Ch 17 的 Google 做法：changelist 上每行最多一個 mutant）。風險是漏掉跨模組的影響，所以全量版本要留在 nightly。

**flakiness 是可以被引入的。** Luo 的 F.2 說 78% 的 flaky 測試「flaky the first time they are written」，I.2 建議「extensively check tests when they are first added」。對 agent 新增的測試，CI 可以加一步：同一份 code 重跑新測試 N 次、換雜湊 seed 和執行順序，任何一次不一致就退回。這比等它在 main 上不穩再隔離便宜得多。本章沒有實作。

**merge queue。** 兩個各自綠的 PR 合在一起可能變紅；`verify.yml` 已經加了 `merge_group` 觸發。什麼條件下讓 agent 的 PR 進 queue、自動合併，是 [Ch 42](./42-merge-queue-auto-merge.md) 的主題。

**快取是信任邊界。** [dev_tools/cicd Ch 8](../../dev_tools/cicd/08-cache-is-everything.md) 把 CI 時間壓下來的主力是 cache。對 agent PR 來說，快取的 key 若由 PR 可控的檔案決定、內容又會被之後的 main 執行讀到，就多了一條從 PR 影響裁判的路。本章的 workflow 刻意沒有用 cache；要用時，PR 執行寫入的快取不要被 main 或 nightly 讀到。這段是推論，未實測。

## 動手練習

1. **讓 gate 說謊。** 複製 `verify.yml`，把 `gate` 的 `if: always()` 拿掉，再畫出「`fast` 失敗」時每個 job 的狀態。required check 會是什麼顏色？用 GitHub 文件的哪一句話解釋？
2. **統一兩份清單。** 改 `pipeline.sh` 的 risk 步驟：把 `guardrails/protected.txt` 的每一行轉成一條 `gate-config` 規則再交給 `risk_score.py`。`pr-gate-config` 的信任階梯變成什麼？
3. **量你自己的 flaky。** 挑你專案裡一個你懷疑不穩的測試，用 `rerun.py --runs 30` 跑三種 `--vary`。哪一種讓失敗率改變？依 Luo 的分類它屬於哪一類？
4. **新測試先穩定性檢查。** 在 `pipeline.sh` 加一層：找出 base..HEAD 之間新增的測試檔，每個跑 10 次（換 `PYTHONHASHSEED`），任何一次結果不同就 FAIL。拿 `test_flaky_examples.py` 當新測試試跑。
5. **把 B5 釘住。** 從 seed 15 的失敗拿出最小反例，加成 `@example` 放進 Ch 15 那份 property（在副本裡）。再跑 `pipeline.sh` 的 T2：pbt 層現在抓不抓得到 B5？和 nightly 比，這兩者各自保證了什麼？

## 本章重點整理

- 分層照成本、確定性、訊息品質排：T0 分流、T1 秒級確定性檢查、T2 固定 seed 的強預言與 SAST、T3 長時建議檢查、nightly 換 seed。在 `tabsplit` 上 T1 約 3.9–5.4 秒、T2 各層加總約 24–37 秒、mutation 約 18 秒；CodeQL 與 mutation 是最先要拆或搬走的。
- 必要檢查要確定、少誤報、訊息可行動、有人負責；不符合的當建議檢查，輸出放在人看得到的地方。required 只設一個 `gate`，它要 `if: always()`，因為 skipped 算通過。
- `pull_request` 跑的是 PR 帶來的 workflow：PR 改得到裁判；可信套件只能 checkout 在 PR 工作區底下，pytest 的設定與 conftest 搜尋要釘住，被測程式碼和裁判同一個行程這件事只能減輕、不能消除。workflow 檔、設定、受保護清單本身都要由 PR 以外的機制保護（code owner、組織層級的必須通過的 workflow、禁止直接 push）；環境變數也是裁判的輸入。
- agent PR 的升級條件看 diff 碰到什麼，不看作者是誰；受保護路徑硬擋，風險分級決定加跑哪些層，兩份清單要同源。
- flaky 的偵測是重跑 N 次、每次新行程、改變一個來源；N 次全過只能說失敗率大約低於 3/N。重跑與隔離會吃掉真 bug 的訊號（B5：8/50 → 1/50 → 0/50）；可重現的失敗是 bug，不是 flaky。
- Hypothesis 在 Actions 裡自動 derandomize，而且蓋過 `--hypothesis-seed`；PR 上固定、nightly 用明確的 profile 換 seed。

## 自我檢核

- [ ] 不看本章，畫出你會給一個 agent PR 的 CI 分層：每層放什麼、預算多少秒、哪些擋合併。說出你把 CodeQL 放在哪一層、為什麼。
- [ ] 同事說「我們的 required check 都綠，所以沒有失敗的 job 被合併」。你能用哪兩種情況反駁？
- [ ] 一個 agent 開的 PR 同時改了 `verify.yml` 和 `src/`，而 `verify.yml` 裡有「`.github/` 被改就失敗」那一步。這次 CI 會擋下它嗎？真正擋得住的是什麼？
- [ ] 用 B5 的數字解釋「失敗就重跑三次」對一個失敗率 24% 的真 bug 做了什麼，並說出你會用什麼規則分辨它和一個真正的 Async Wait flaky test。
- [ ] 你的 nightly 用 `--hypothesis-seed=$RANDOM` 跑了一個月都是綠的。列出兩個你要先檢查的原因。
- [ ] 想一個你現在專案裡的「建議檢查」：它的輸出現在有人看嗎？如果明天把它改成必要檢查，最先會發生什麼事？

## 延伸閱讀

### 文章與論文

- **[Flaky Tests at Google and How We Mitigate Them](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)** — John Micco（Google Testing Blog，2016-05-27）
  - **這篇說什麼**：Google 規模的 flaky 數字（1.5% 的執行、16% 的測試、84% 的由過轉敗），以及重跑、「連三次才算」、自動隔離各自的代價
  - **讀哪裡**：整篇很短；重點是「It is human nature to ignore alarms…」那段和最後的 mitigation 清單，兩種對策的副作用作者自己寫出來了
  - **前提知識**：知道 pre-submit 與 post-submit 測試的差別
- **[An Empirical Analysis of Flaky Tests](https://mir.cs.illinois.edu/marinov/publications/LuoETAL14FlakyTestsAnalysis.pdf)** — Luo, Hariri, Eloussi, Marinov，FSE（2014），DOI 10.1145/2635868.2635920
  - **核心貢獻**：第一個系統性的 flaky test 研究：201 個 commit、10 類成因、怎麼讓它現形、開發者怎麼修
  - **讀哪裡**：第 1 節的 Findings／Implications 總表（F.1–F.12）；Table 2 的類別統計；第 3.1 節前三類的例子。第 1 節另有作者私下取得的 Google 數字（每天 160 萬次測試失敗中 4.56% 來自 flaky、失敗後重跑 10 次），和上面那篇部落格是不同來源，本章沒有引用
  - **和本章的關聯**：F.12（24% 的修法改的是程式本身）支持「flaky 不等於測試的錯」；I.7 說明為什麼順序依賴要換順序跑
  - **前提知識**：JUnit 層級的單元測試概念

### 官方文件

- **[Troubleshooting required status checks](https://docs.github.com/en/enterprise-cloud@latest/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)** — GitHub Docs
  - **讀哪裡**：成功狀態的定義（`success`、`skipped`、`neutral`）、被 path filter 跳過時 Pending 的那一列、同名 check 與 commit status
  - **學到什麼**：匯總 job 為什麼要 `if: always()`、required workflow 為什麼不能加 `paths:`
- **[Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)** — GitHub Docs
  - **讀哪裡**：「Require status checks to pass」裡限定回報來源（GitHub App）的段落；「Require workflows to pass before merging」的限制
  - **學到什麼**：讓 PR 改不到裁判的平台層設定；本章沒有實測，讀之前先確認你的方案（Free／Team／Enterprise）有沒有這些規則
- **[Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)** — GitHub Docs
  - **讀哪裡**：`pull_request`（`GITHUB_SHA` 是 merge commit、有衝突時不跑、fork 的 token 是唯讀）與 `pull_request_target` 的警告
  - **前提知識**：先讀 [dev_tools/cicd Ch 6](../../dev_tools/cicd/06-workflow-structure.md) 的 `on:` 一節
- **[Hypothesis API reference：settings](https://hypothesis.readthedocs.io/en/latest/reference/api.html)** — Hypothesis
  - **讀哪裡**：built-in profiles（`ci`）、`derandomize`、`database`；搭配原始碼 `_settings.py` 的 `_CI_VARS` 看它認得哪些 CI
  - **學到什麼**：本章「CI 變數把盲點固定住」的機制；前提是讀過 [Ch 15](./15-property-based-testing.md)
- **[actionlint](https://github.com/rhysd/actionlint)** — rhysd
  - **讀哪裡**：README 的檢查項目清單，以及 shellcheck／pyflakes 整合需要另外安裝的說明
  - **學到什麼**：它檢查什麼（語法、運算式型別、`needs`）、不檢查什麼（政策）

本章的 gate 決定一個 PR「能不能合併」；下一章問的是另一半：全部綠了之後，什麼條件下可以讓 agent 的 PR 不經人手自動合併，以及兩個各自綠的 PR 合在一起變紅時怎麼辦。

→ [Ch 42 Merge queue：什麼條件下讓 agent 自動合併](./42-merge-queue-auto-merge.md)

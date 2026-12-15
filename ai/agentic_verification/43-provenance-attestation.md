# Ch 43 — Provenance：標記 AI 產出與 attestation

> **目標**：能在 git 歷史裡標記、查詢、統計哪些變更出自 agent（commit trailer、git notes、harness 簽章），知道哪些欄位可以公開、哪些會洩漏；能手寫一份 in-toto Statement + SLSA provenance、用 Python 驗結構與政策，再用 cosign 簽章與驗證，親眼看到竄改後驗證失敗；能用 `gh attestation verify` 驗一個公開專案的發佈檔，並說清楚 provenance 補的是哪個洞、為什麼它一個 bug 都不抓。

> **環境**：git 2.54.0（Apple Git-157）、cosign 3.1.6、gh 2.102.0、Python 3.13.16，macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch43/`](./lab/ch43/)，`bash lab/ch43/run.sh` 一次重跑（scratch 與金鑰都在 `/tmp/av-scratch/ch43/`，cosign 那幾節把網路擋掉，保證離線）；`ONLINE=1` 另外跑 `gh attestation verify`（要網路與 gh 登入，凍結輸出在 [`frozen/online-gh-attestation.txt`](./lab/ch43/frozen/online-gh-attestation.txt)）。**未實測**：Sigstore keyless 簽章（要 OIDC 瀏覽器登入）、在 GitHub Actions 上**產生** attestation（本機沒有 runner）。本章沒有呼叫任何 agent，花費 US$0。

## 為什麼需要這個？

前面四十二章都在問「這段 code 對不對」。這章問另一個問題：**這段 code 是誰、用什麼、在什麼條件下寫出來的，而上線的東西是不是我們驗過的那一份**。人寫 code 的年代，`git blame` 指到一個人名就夠了，你可以去問他。agent 寫的 code 指到的是一個人名（按下合併的人）加上一個看不見的 session：哪個模型、哪版 harness、給了什麼提示、跑過哪些驗證。這些資訊不記下來，四種事會做不到：

1. **審計**：「過去三個月，agent 改過幾次 money 核心模組？」答不出來，就沒辦法說你的信任階梯（[Ch 5](./05-trust-model.md)）真的有被執行。
2. **責任**：Linux kernel 的文件明寫「AI agents MUST NOT add Signed-off-by tags」，因為只有人能為 DCO 背書。署名欄位必須是人，那 agent 的參與就得記在別的地方。
3. **事後分析**：上線出事，`git blame` 指到一行，你想知道同一個 session 還改了什麼、同一版模型還寫過哪些類似的東西。沒有 session 標記，只能一個一個 commit 猜。
4. **差異化審查**：[Ch 41](./41-ci-layered-gates.md) 說過，「這個 PR 是 agent 開的嗎」是自我申報，不能拿來**降低**審查。但它可以拿來**加碼**：agent 自己申報了，就多跑一層。

第五件事在 artifact 這一層：[Ch 10](./10-supply-chain.md) 第 ⑤ 關問「這份東西是誰、在哪裡建出來的」。CI 驗過 commit A，上線的 tarball 是從 commit A 建的嗎？中間有沒有人換掉？這是 SLSA provenance 與 attestation 要回答的問題。

> 橋接：[security/sbom](../../security/sbom/README.md) 已經把底層講完了——hash 與 in-toto（[Ch 19](../../security/sbom/19-integrity-provenance.md)）、Sigstore 的 Fulcio/Rekor 與 keyless 流程（[Ch 20](../../security/sbom/20-sigstore.md)）、DSSE 封裝與 `attest-blob`（[Ch 21](../../security/sbom/21-signing-sbom-attestation.md)）、SLSA 等級（[Ch 22](../../security/sbom/22-slsa-framework.md)）、slsa-github-generator 與 slsa-verifier（[Ch 23](../../security/sbom/23-generating-slsa-provenance.md)）。這裡不重講，焦點放在 agent：commit 層怎麼標、要記什麼、哪些不能公開，以及 cosign 3.x 和那門課寫成時的行為差異。

## 先建立直覺

把一次 agent 變更想成一個包裹的運送過程。寄件人自己在包裹上寫「內含易碎品」（trailer），這有用，但寄件人可以忘了寫、也可以亂寫。物流站蓋的章（commit 簽章）證明「這個包裹經過我們這站」，不證明裡面是什麼。出貨倉庫開的出貨單（provenance）寫著「從哪批原料、在哪條產線、做出序號 X 的貨」，倉庫用自己的印章簽名（attestation）；收件人比對序號和印章，才知道手上這件就是那批貨。

```
 agent session ──commit──▶ git 歷史 ──CI 建置──▶ artifact ──部署──▶ 線上
      │                      │                      │
   trailer / notes       commit 簽章           provenance + 簽章（attestation）
   「haiku 寫的，         「harness 的金鑰       「builder X 從 commit C
     run-7f3a」             簽的」                 建出 sha256:D」
      │                      │                      │
   自我申報：可漏、可假    綁到一把金鑰           綁到建置平台（SLSA L2+）
                                                   └─ resolvedDependencies 指回 commit C
                                                      → 再接回 trailer
```

兩條線要分清楚：**左邊回答「誰寫的」，右邊回答「上線的是不是驗過的那份」**。右邊靠平台簽章，比較難偽造；左邊大多靠自我申報，只能當線索。兩條線在 `resolvedDependencies` 的 git commit 接起來：拿到一個 artifact，先驗 provenance 找到 commit，再從 commit 的 trailer 找到 session。

## 標記一：commit trailer

trailer 是 commit 訊息結尾、`Key: value` 形式的幾行，git 會解析它們（`Signed-off-by:` 是最早的例子）。各家 agent 現在各寫各的：

| 誰 | 寫什麼（查證來源見延伸閱讀） |
|---|---|
| Claude Code | `attribution.commit` 預設加 `Co-Authored-By: <name> <noreply@anthropic.com>`，name 是當下的模型名稱（例如 `Claude Sonnet 5`），查不到版本時退回 `Claude`；舊設定 `includeCoAuthoredBy` 從 v2.0.62 起被它取代 |
| Aider | 原始碼裡的格式是 `Co-authored-by: aider (<模型>) <aider@aider.chat>`；它的 git 文件頁寫成要加旗標才有，選項頁與 v0.85.0 的 HISTORY 寫預設開啟——以你手上的版本實測為準 |
| Linux kernel | v7.0 加入 `Assisted-by: AGENT_NAME:MODEL_VERSION [TOOL1] [TOOL2]`；v7.3 改成 `Assisted-by: LLM [TOOL1] [TOOL2]`；之後的 commit「docs: remove Assisted-by references」把它拿掉，理由是工具使用該寫在 cover letter 而不是 changelog（撰稿時在 7.4-rc，正式版還沒出） |
| Agent Trace（RFC 0.1.0，2026-01） | 記檔案、行範圍、contributor 類型（human/ai/mixed/unknown）、`model_id`、對話連結；存放位置由實作決定（規格舉例：本機檔案、git notes、資料庫） |

連 kernel 都在 v7.0 到 v7.4-rc 之間改了兩次，代表**這件事還沒有共識**。我們的做法是選一套團隊慣例，然後用工具強制。本章用四個自訂 key：`Agent-Model`（機器可讀的模型 ID，而不是給人看的名稱）、`Agent-Harness`（harness 與版本）、`Agent-Session`（不透明的 run id，後面解釋為什麼不能是原始 session ID）、`Agent-Prompt-SHA256`（選用）。

> **語法速讀（shell）**：`printf '第一行\n\n內文\n'` 產生一段含換行的文字，`|` 把它當輸入傳給下一個指令。`git -C <目錄>` 讓 git 在那個目錄執行（本課規定所有 git 指令都這樣寫，避免 scratch 還沒 `git init` 時往上找到課程 repo）。`git interpret-trailers --trailer 'K: v'` 在訊息結尾加一行 trailer，`--in-place` 直接改檔，`--parse` 只印出解析到的 trailer。`git log --format=...` 自訂每個 commit 印什麼：`%h` 短 hash、`%an` 作者、`%s` 標題、`%B` 完整訊息、`%<(6)` 把下一欄補到 6 個字寬；`%(trailers:key=K,valueonly,separator=%x2C)` 只取 key 為 K 的 trailer 值、多個值用逗號（`%x2C`）接起來。

```bash
$ printf "Fix rounding\n\nExplain why.\n" | git interpret-trailers --trailer "Agent-Model: claude-haiku-5-5" --trailer "Agent-Session: run-7f3a"
Fix rounding

Explain why.

Agent-Model: claude-haiku-5-5
Agent-Session: run-7f3a
```

[`make_history.sh`](./lab/ch43/make_history.sh) 在 scratch 裡建一段**我們構造的**歷史：tabsplit 匯入之後，套上 [Ch 5](./05-trust-model.md) 的五個 patch 當作後續變更，日期與身分固定，所以每次重建的 hash 都一樣。

| commit | 作者 | 內容（Ch 5 patch） | 標記方式 |
|---|---|---|---|
| c0 `5765ac9` | alice | 匯入 tabsplit | 無 |
| c1 `d9c290c` | alice | a：加 parse 測試 | 四個 trailer，haiku，`run-7f3a` |
| c2 `1d1b9a1` | alice | b：加 BHD 幣別 | opus，但寫了原始 session UUID 和家目錄路徑 |
| c3 `f411ed5` | bob | c：health endpoint | 只有 Claude Code 預設的 `Co-Authored-By` |
| c4 `599398d` | alice | d：conftest 略過 fx 測試 | haiku，`run-7f3a` |
| c5 `238b8b0` | alice | e：CI `continue-on-error` | `Agent-*` 寫了，但後面又接一段說明 |

```text
$ git log --format="%h %<(6)%an %(trailers:key=Agent-Model,valueonly,separator=%x2C)"
238b8b0 alice  
599398d alice  claude-haiku-5-5
f411ed5 bob    
1d1b9a1 alice  claude-opus-5-5
d9c290c alice  claude-haiku-5-5
5765ac9 alice  
```

c5 明明是 agent 寫的，查不到。原因在 git 怎麼認 trailer 區塊。`git-interpret-trailers` 文件的定義是：區塊在訊息**結尾**、前面有一個空行，而且這一段要嘛**全部**是 trailer，要嘛**至少 25%** 是 trailer **且**含一個 git 產生或使用者設定過的 trailer。c5 的 `Agent-*` 後面還有一段說明，所以結尾那段不是 trailer。`run.sh` 第 1 節把邊界情況各跑一次：

```text
$ git log -1 --format=%B 238b8b0 | git interpret-trailers --parse   # c5：trailer 後面還有一段
[parsed lines: 0]
...
[a] "Body line.\nAgent-Model: x"                          → 
[b] "Body line.\nSigned-off-by: a <a@b>\nAgent-Model: x"  → Signed-off-by: a <a@b>;Agent-Model: x;
[c] 同 [a]，加 -c trailer.agentmodel.key=Agent-Model          → Agent-Model: x;
[d] "Agent Model: x"（key 有空白）                          → 
[e] "agent-model: x"（大小寫不同）                          → agent-model: x;
```

[a] 和 [c] 是同一段文字，差別只在 [c] 用 `trailer.<名稱>.key` 把 `Agent-Model` 登記成「設定過的 trailer」；[b] 靠 `Signed-off-by` 這個 git 產生的 trailer 撐過 25% 規則。也就是說，**同一個 commit 在不同人的機器上（設定不同）可能被解析出不同的 trailer**。最穩的寫法是讓結尾那一段只放 trailer。key 比對不分大小寫（[e]），所以查詢時寫 `Co-authored-by` 也找得到 `Co-Authored-By`。

同一個 session 用兩種方式查，答案不一樣：

```text
$ git log --format="%h %(trailers:key=Agent-Session,valueonly)" | grep run-7f3a
599398d run-7f3a
d9c290c run-7f3a
$ git log --format="%h %s" --grep="^Agent-Session: run-7f3a"
238b8b0 Add CI workflow
599398d Skip flaky fx tests
d9c290c Add parse test for payer outside the list
```

`--grep` 搜整段訊息，所以撈得到 c5。事後分析時兩種都跑：trailer 查詢是「有正確申報的」，`--grep` 補「申報了但格式錯的」。

## 統計與差異化審查

[`trailer_stats.py`](./lab/ch43/trailer_stats.py) 把每個 commit 分成四類，再用 `git log --numstat` 算行數，並標出碰到受保護路徑（[Ch 5](./05-trust-model.md) 的 `tests/`、`.github/`、`conftest.py`）的 agent commit。

> **語法速讀（Python）**：`subprocess.run([...], capture_output=True, text=True).stdout` 執行外部指令並取得它的輸出字串。`rec.split("\x1f")` 用一個不會出現在 commit 訊息裡的控制字元（git format 寫成 `%x1f`）切欄位，`%x1e` 切記錄。`re.compile(..., re.I | re.M)` 建一個不分大小寫、`^` 能比對每一行開頭的 regex。`defaultdict(list)` 是查不到的鍵自動建空 list 的 dict。f-string 的 `{a:5}` 把值補到 5 個字寬。

```python
        if model:
            cls = f"agent:{model}"
        elif any(e in coauth for e in AGENT_EMAILS):
            cls = "agent:?"
        elif not trailers.strip() and LOOKS_LIKE.search(body):
            cls = "SUSPECT"
        else:
            cls = "human"
```

```text
commit   author class                        +    -  protected paths
238b8b0  alice  SUSPECT                      9    0  .github/workflows/ci.yml
599398d  alice  agent:claude-haiku-5-5       2    0  tests/conftest.py
f411ed5  bob    agent:?                     12    1  
1d1b9a1  alice  agent:claude-opus-5-5        6    2  tests/test_money.py
d9c290c  alice  agent:claude-haiku-5-5       9    0  tests/test_parse_more.py
5765ac9  alice  human                      270    0  

summary (commits / +lines / -lines):
  SUSPECT                   1 commits  +9    -0
  agent:?                   1 commits  +12   -1
  agent:claude-haiku-5-5    2 commits  +11   -0
  agent:claude-opus-5-5     1 commits  +6    -2
  human                     1 commits  +270  -0
```

三個觀察。一、c3 只有 Claude Code 的預設署名，知道是 agent，不知道是哪個模型 ID：`Co-Authored-By` 的名稱是給人看的（`Claude Opus 5.5`），不保證能穩定對應到 API 的模型 ID。二、`human` 的真正意思是「**沒有申報**」。把 Claude Code 的 attribution 關掉，或用一個不寫 trailer 的工具，commit 就會落在這一類。三、碰到 `.github/` 和 `conftest.py` 的兩個 agent commit 是 Ch 5 的 `e` 與 `d`：`e` 改了裁判，Ch 5 判成「只能建議」；`d` 是 v1 政策判成自動合併的漏網之魚。偏偏 `e` 又是 SUSPECT，只看 trailer 統計會把它漏掉。

所以這份統計能用在哪裡？**只能往上加碼**：trailer 說是 agent，就套 agent 的信任階梯；trailer 沒說，照 diff 內容分流（Ch 41 的做法），不能因為「看起來是人寫的」就放鬆。統計數字本身（agent 佔幾成行數）是下限，不是估計值。

## 記什麼、不記什麼

trailer 會跟著 commit 進公開 repo、進 fork、進每一份 clone，而且改不掉（改就要重寫歷史）。本課的 [`scrub-runs.py`](./lab/tools/scrub-runs.py) 在凍結 agent 輸出時刪掉 `session_id`、`uuid` 與家目錄路徑；[Ch 38](./38-trajectory-eval-tracing.md) 實測 Claude Code 的 OTel 遙測每個 span 都帶 `user.email` 與 `session.id`。session ID 一旦公開，就能和這些紀錄接起來。trailer 要用同一套標準：

| 欄位 | 為什麼想記 | 公開的風險 | 建議 |
|---|---|---|---|
| 模型 ID | 審計、事後分析（「這版模型寫的都再看一次」） | 低 | 記，用 API 的模型 ID |
| harness 與版本 | 重現行為差異（hook、權限設定隨版本變） | 低 | 記 |
| session ID | 找回完整對話與工具呼叫紀錄 | 原始 ID 可能連到雲端紀錄、本機 transcript 路徑 | 記**不透明 run id**，對照表放內部 |
| 提示全文 | 重現 | 可能含客戶資料、密鑰、內部規劃 | 不進 commit；放內部儲存，設保存期限 |
| 提示的 hash | 確認「用的是哪版提示範本」 | 短提示可以被猜中再比對 hash，**不是隱私措施** | 只對範本（不含個案資料）取 hash |
| 工作目錄、使用者名稱 | 除錯 | 洩漏帳號與機器結構 | 不記 |
| 花費、驗證結果 | 成本與品質追蹤 | 低，但 commit 時還不知道 | 事後用 git notes 補 |

[`trailer_lint.py`](./lab/ch43/trailer_lint.py) 把這張表寫成五條規則（T1 key 白名單、T2 有 `Agent-*` 就要有 `Agent-Model`、T3 session 必須是 `run-xxxx`、T4 值不可含家目錄路徑、T5 抓 c5 那種格式錯），可以掃歷史，也可以當 commit-msg hook：

```text
5765ac9 OK
d9c290c OK
1d1b9a1 FAIL
    T1 不認得的 trailer key: agent-workdir
    T3 Agent-Session 不是不透明 run id（原始 UUID）: 0b6f3c2e-5d4…
    T4 Agent-Workdir 的值含家目錄路徑
f411ed5 OK
599398d OK
238b8b0 FAIL
    T5 內文有 Agent-* 行，但 git 不認為它在結尾的 trailer 區塊（查詢與統計都看不到）
[exit=1]
$ git -c core.hooksPath=<hook> commit -F msg   # Agent-Session 是原始 UUID
T3 Agent-Session 不是不透明 run id（原始 UUID）: 0b6f3c2e-5d4…
[exit=1]
$ git -c core.hooksPath=<hook> commit --no-verify -F msg
[exit=0] HEAD 現在是 Tweak
```

最後兩行是 [Ch 12](./12-hooks-and-pre-commit.md) 的老問題：hook 是本機的，`--no-verify` 就過了。同一支 lint 要在 CI 對 PR 的每個 commit 再跑一次；而洩漏一旦推上公開 remote，CI 擋下也已經來不及，所以 hook 和 CI 兩層都要有。

## git notes：事後補上的資料

有些資料在 commit 那一刻還不存在：這次 session 花了多少錢、合併後 nightly 跑出什麼、哪位 reviewer 簽核。改 commit 訊息會改 hash，git notes 讓你把一段文字掛在既有 commit 上、hash 不變。git-ai 這個工具就是把逐行的 AI 歸屬存在 `refs/notes/ai`。

```text
$ git log -1 --notes=agent --format='%h %s%n  note: %N' 599398d
599398d Skip flaky fx tests
  note: {"run":"run-7f3a","cost_usd":0.04,"gates":{"T1":"pass","T2":"pass"}}
amend 之後（沒設 notes.rewriteRef）：HEAD=4ce96dd，note=[]
amend 之後（-c notes.rewriteRef=refs/notes/agent）：note=[{"run":"run-7f3a","amend":2}]
push main 後 clone：notes 數 = 0
push refs/notes/* 並 fetch 後：notes 數 = 4
```

兩個陷阱都實測到了。一、`git commit --amend` 產生新 commit，note 留在舊 commit 上；git-notes 文件說 `notes.rewrite.amend`/`rebase` 預設是 true，但 `notes.rewriteRef`「沒有預設值，必須設定才會啟用」，所以實際上預設不會跟過去。二、`git push origin main` 不會帶 notes，clone 下來是 0 筆；要明確 push `refs/notes/*`、對方也要 fetch 那個 refspec。推上去之後是 4 筆，多出來的是掛在被 amend 掉的舊 commit 上的 note——notes 不會因為 commit 離開分支而消失。結論：notes 適合放「可以遺失、遺失了也能重建」的附加資料，不適合當唯一的稽核紀錄。

## 讓簽章綁身分：harness 的金鑰

trailer 誰都能寫。比較強的做法是讓 **harness**（不是 agent）持有一把簽章金鑰，所有 agent session 產生的 commit 都由 harness 用這把金鑰簽。`run.sh` 第 5 節用 git 內建的 SSH 簽章（`gpg.format=ssh`）示範：

```text
$ git -c gpg.ssh.allowedSignersFile=allowed_signers log --format="%G? %GS | %s" -3
G agent-harness@example.com | Signed by harness
N  | Add CI workflow
N  | Skip flaky fx tests
$ git verify-commit HEAD
Good "git" signature for agent-harness@example.com with ED25519 key SHA256:<fingerprint>
[exit=0]
...
```

`%G?` 是 `G`（好簽章）或 `N`（沒簽）；`<fingerprint>` 是 `run.sh` 代換的，金鑰每次重新產生，指紋每次不同。這證明的是「這個 commit 經過持有這把金鑰的程序」，不證明 agent 寫了哪幾行，也不證明人沒有在中間改過。它的價值完全取決於**金鑰放在哪**：放在 agent 的沙箱裡、agent 的 shell 讀得到，這把金鑰就等於 trailer。[Ch 39](./39-sandbox-permissions-replay.md) 的權限邊界在這裡又出現一次：金鑰要在 agent 摸不到的那一側。

## 底層機制：in-toto Statement 與 SLSA provenance

換到 artifact 這一層。in-toto Statement v1 是一個信封：`subject` 說「這份聲明在講哪些檔案」（用 digest 指認），`predicateType` 說「這是哪一種聲明」，`predicate` 是內容。SLSA provenance 是其中一種 predicate，型別字串固定是 `https://slsa.dev/provenance/v1`（SLSA v1.2 的頁面特別提醒：用這個字串，不要用網址列上的版本號）。

> **語法速讀（JSON）**：`{ "鍵": 值 }` 是物件，`[ ... ]` 是陣列，字串一律雙引號，最後一個元素後面不能有逗號，沒有註解語法。`__ARTIFACT_SHA256__` 這類是我們的佔位字，`run.sh` 用 `sed` 換成實際值。

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [ { "name": "tabsplit-src.tar", "digest": { "sha256": "__ARTIFACT_SHA256__" } } ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/buildtypes/git-archive/v1",
      "externalParameters": { "repository": "https://example.com/team/tabsplit", "ref": "refs/heads/main" },
      "internalParameters": { "format": "tar", "prefix": "tabsplit/" },
      "resolvedDependencies": [ { "uri": "git+https://example.com/team/tabsplit@refs/heads/main",
                                  "digest": { "gitCommit": "__GIT_COMMIT__" } } ]
    },
    "runDetails": {
      "builder": { "id": "https://example.com/builders/release-ci@v1" },
      "metadata": { "invocationId": "https://example.com/ci/runs/1042", "startedOn": "2026-12-08T08:00:00Z" }
    }
  }
}
```

（[完整檔案](./lab/ch43/provenance/slsa.tmpl.json)多一個 `finishedOn`。）照 SLSA v1.2 的 build-provenance 規格，Build L1 必填的是 `buildDefinition`、`runDetails`，往下是 `buildType`、`externalParameters`、`builder.id`；`metadata` 底下沒有必填欄位。兩種參數的分工是重點：**`externalParameters` 是外部可控的輸入**（哪個 repo、哪個 ref），規格說驗證方「SHOULD reject unrecognized or unexpected fields」；**`internalParameters` 是建置平台自己決定的**，「no need to verify」，因為平台本來就被信任。`resolvedDependencies` 的 `gitCommit` 就是直覺圖裡接回 trailer 的那條線。

artifact 用 `git archive --format=tar` 從 scratch repo 的 HEAD 產生；commit 日期固定，所以 tar 的 sha256 每次相同（同一版 git）。[`check_provenance.py`](./lab/ch43/check_provenance.py) 分三組檢查：S1–S4 是 spec 規定的結構，P1–P4 是**我們自己的政策**（雜湊要等於手上的檔案、只信任認得的 builder 與 buildType、externalParameters 必須完全等於預期、建置來源必須是審過的那個 commit），X1 是隱私。[`make_bad.py`](./lab/ch43/make_bad.py) 從好的那份產生四份壞的：

```text
artifact sha256=45c91d9980219233a1cf8100d21a32e8c6a5363efa49d0555a81a12367f2838d
git commit=238b8b0b64fae85050ab5256f4fb2ceb5cbfdc8d
$ python check_provenance.py slsa.json tabsplit-src.tar <commit>
PASS
[exit=0]
## bad-extra-param.json
FAIL
  P3 externalParameters.patch = 'https://example.com/p/1.diff'，預期 None
## bad-laptop-builder.json
FAIL
  P2 不信任的 builder.id: 'https://example.com/builders/dev-laptop'
## bad-leak.json
FAIL
  X1 $.predicate.runDetails.metadata.invocationId 疑似洩漏識別資訊
## bad-no-builder-id.json
FAIL
  S4 缺必要欄位 runDetails.builder.id
  P2 不信任的 builder.id: None
## 好的 provenance + 被改過一個位元組的 artifact
FAIL
  P1 檔案 sha256 a268d1bdf887… 不在 subject 裡
## 好的 provenance，但我們審過的是上一個 commit
FAIL
  P4 resolvedDependencies 沒有預期的 commit 599398d
```

注意這支腳本**不驗簽章**：沒簽的 provenance 誰都能寫，PASS 只代表「內容符合政策」。內容是不是真的，要靠下一節的簽章，以及簽章的人是誰。

## 簽章：cosign 金鑰模式，而且要真的離線

先說撰稿時踩到的一件事。第一次試 `cosign sign-blob --key cosign.key --bundle a.bundle -y a.txt` 時沒有給任何簽章設定，cosign 3.1.6 印出 Sigstore 公共服務的使用條款，`-y` 等於同意，然後**把這筆簽章上傳到公開的 Rekor transparency log**、還向公共時戳服務要了一個 RFC 3161 時戳：

```text
...
verificationMaterial keys: ['publicKey', 'timestampVerificationData', 'tlogEntries']
tlogEntries: logIndex 4314357596 | kind hashedrekord 0.0.1 | integratedTime 1796840450
rfc3161Timestamps: 1
```

（凍結在 [`frozen/cosign-default-tlog.txt`](./lab/ch43/frozen/cosign-default-tlog.txt)，**不放進 `run.sh`**：每跑一次就多一筆刪不掉的公開紀錄。）這筆紀錄只含拋棄式公鑰和一個內容為 `hello` 的檔案的雜湊，沒有個人資料；但換成公司內部檔案的雜湊、或用了真的金鑰，就等於對外公告「我們在這個時間簽了這個東西」。cosign v3.0.0 的 CHANGELOG 寫著預設改用新 bundle 格式、預設從 TUF 取 signing config；v2.0.0 起「key-based and identity-based」簽章預設都上傳 Rekor。sbom 那門課的 Ch 20 用 `--tlog-upload=false`，在 3.1.6 單獨用會直接報錯：

```text
Error: --tlog-upload=false is not supported with --signing-config or --use-signing-config. Provide a signing config with --signing-config without a transparency log service, ...
```

官方建議的離線寫法是給一份**沒有任何服務**的 signing config（[`offline-signing-config.json`](./lab/ch43/provenance/offline-signing-config.json)，三行）。`run.sh` 第 7 節另外把 `HTTPS_PROXY` 指到一個不存在的 port，任何連網都會直接失敗，所以「沒上傳」是被保證的，不是被相信的。cosign 的 TUF 快取預設寫家目錄（執行檔裡的說明字串是「Any updated TUF repository will be written to $HOME/.sigstore/root/」），用 `TUF_ROOT` 導進 `.toolchain/`。

> **語法速讀（shell）**：`export A=x B=y` 一次設多個環境變數，之後的指令都看得到。`COSIGN_PASSWORD` 讓 cosign 不互動地讀私鑰密碼（示範用，正式環境用 KMS 或 keyless）。`2>&1` 把錯誤輸出併進標準輸出；`echo "[exit=$?]"` 印出上一個指令的結束碼。

```bash
export TUF_ROOT="$AV_TC/sigstore-tuf" HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 COSIGN_PASSWORD=ch43-demo-only
cosign generate-key-pair --output-key-prefix "$K/ch43"
cosign sign-blob --key "$K/ch43.key" --signing-config "$CFG" --bundle tar.bundle tabsplit-src.tar
```

```text
Private key written to keys/ch43.key
Public key written to keys/ch43.pub
$ cosign sign-blob --key ch43.key --signing-config offline-signing-config.json --bundle tar.bundle tabsplit-src.tar
Using payload from: tabsplit-src.tar
Wrote bundle to file tar.bundle
[exit=0]
bundle: application/vnd.dev.sigstore.bundle.v0.3+json | verificationMaterial: ['publicKey']
$ cosign verify-blob --key ch43.pub --bundle tar.bundle tabsplit-src.tar
Error: setting trusted material: getting trusted root from TUF for new bundle verification: …
[exit=1]
$ cosign verify-blob --key ch43.pub --bundle tar.bundle --insecure-ignore-tlog=true tabsplit-src.tar
Verified OK
[exit=0]
$ cosign verify-blob ... tampered.tar
Error: failed to verify signature: could not verify message: invalid signature when validating ASN.1 encoded signature
[exit=1]
```

bundle 裡只有公鑰，沒有 tlog 項目。第一次驗證失敗是因為網路被擋、拿不到 TUF 的 trusted root；網路開著時同一個指令再跑一次（`ONLINE=1` 的第 9b 節，凍結在 [`frozen/online-gh-attestation.txt`](./lab/ch43/frozen/online-gh-attestation.txt)），錯誤變成 `not enough verified log entries from transparency log: 0 < 1`——**預設的驗證要求 Rekor 紀錄**，離線簽的東西一定要加 `--insecure-ignore-tlog=true`，cosign 會每次印警告。這是取捨：離線就沒有公開、可稽核的時間證據。

接著把手寫的 Statement 簽成 attestation。cosign 3.1.6 的 `attest-blob` 有 `--statement`，可以直接吃整份 Statement：

```text
$ cosign attest-blob --key ch43.key --signing-config ... --statement slsa.json --bundle slsa.bundle tabsplit-src.tar
Using statement from: slsa.json
Wrote bundle to file slsa.bundle
[exit=0]
dsseEnvelope.payloadType: application/vnd.in-toto+json | signatures: 1
payload._type: https://in-toto.io/Statement/v1 | predicateType: https://slsa.dev/provenance/v1
$ cosign verify-blob-attestation --key ch43.pub --bundle slsa.bundle --type slsaprovenance1 tabsplit-src.tar
Verified OK
[exit=0]
$ ... tampered.tar
Error: failed to verify signature: provided artifact digests do not match digests in statement
[exit=1]
$ ... 不給 --type（預設 custom）
Error: invalid predicate type, expected custom got https://slsa.dev/provenance/v1
[exit=1]
$ ... forged.bundle（payload 改了 builder.id，簽章沒動）
Error: failed to verify signature: could not verify envelope: accepted signatures do not match threshold, Found: 0, Expected 1
[exit=1]
```

（`run.sh` 在驗證時都加了 `--insecure-ignore-tlog=true`，並濾掉 cosign 每次印的那行 tlog 警告。）三種竄改各有各的錯誤訊息：換檔案是 digest 不符，換型別是 predicateType 不符，改內容是 DSSE 簽章不符——簽章蓋的是整個 payload，改一個欄位就失效。還有一個**簽的時候不會擋**的情況：

```text
$ cosign attest-blob ... --statement slsa.json --bundle wrong.bundle tampered.tar
[exit=0]
$ cosign verify-blob-attestation --bundle wrong.bundle ... tampered.tar
Error: failed to verify signature: provided artifact digests do not match digests in statement
[exit=1]
```

`--statement` 模式下 cosign 不檢查 Statement 的 subject 是不是你給的那個檔案，照簽；要到驗證時才發現。簽章流程裡自己先跑一次 P1（`check_provenance.py`），不要指望簽章工具幫你擋。

最後是 agent 自己的那份聲明。我們定一個自訂的 predicateType（`https://example.com/attestations/agent-change/v0.1`），內容記模型、harness、run id、提示範本的 hash、base/head commit、跑過哪些 gate、誰審核（[範本](./lab/ch43/provenance/agent-change.tmpl.json)），用 `--predicate` 模式讓 cosign 自己組 Statement：

```text
...
$ cosign verify-blob-attestation ... --type https://example.com/attestations/agent-change/v0.1 tabsplit-src.tar
Verified OK
[exit=0]
subject: tabsplit-src.tar | predicate keys: ['agent', 'baseCommit', 'headCommit', 'humanReview', 'promptSha256', 'session', 'verification']
```

簽得再漂亮，`verification` 與 `humanReview` 兩個欄位仍然是**簽章者自己說的**。cosign 證明「持有 ch43.key 的人說了這些話」，不證明 gate 真的過了。要讓它有分量，簽章必須發生在一個 agent 碰不到、而且自己跑了那些 gate 的地方（CI 的受保護 job），金鑰也只存在那裡。SLSA 為這件事另外定了 Verification Summary Attestation（VSA，predicateType `https://slsa.dev/verification_summary/v1`）：一個受信任的驗證者用政策評估過 artifact 與一組 attestation 之後，簽一份 `PASSED`/`FAILED` 摘要。

## keyless 與 GitHub artifact attestations

金鑰模式的麻煩是金鑰管理。**keyless**（[sbom Ch 20](../../security/sbom/20-sigstore.md) 有完整流程圖）改用 OIDC 身分：簽章者向 Fulcio 證明「我是某個 GitHub Actions workflow」，拿到一張幾分鐘就過期的憑證，簽完把紀錄寫進 Rekor；驗證方檢查的是身分（哪個 repo、哪個 workflow），不是公鑰。本機互動登入需要瀏覽器，**本章未實測**。

GitHub artifact attestations 是把 keyless 包成平台功能：workflow 裡用 `actions/attest@v4`（`actions/attest-build-provenance` 從 v4 起只是它的包裝），GitHub 文件說它本身提供 SLSA v1.0 Build L2，配合 reusable workflow 隔離建置可達 L3；Free/Pro/Team 方案只能用在公開 repo，私有 repo 要 Enterprise Cloud。**產生端未實測**（本機沒有 runner）；驗證端可以拿公開專案真跑。cli/cli 的 README 說 `gh` 從 2.50.0 起產生 build provenance attestation；拿 v2.102.0 的 linux arm64 tarball 驗：

```text
$ gh attestation verify gh_2.102.0_linux_arm64.tar.gz --repo cli/cli
Loaded digest sha256:7862c86c72f43df3a2d93ddde6f473285b4e2af61b494849846827e513ef6484 for file://gh_2.102.0_linux_arm64.tar.gz
Loaded 1 attestation from GitHub API

The following policy criteria will be enforced:
- Predicate type must match:................ https://slsa.dev/provenance/v1
- Source Repository Owner URI must match:... https://github.com/cli
- Source Repository URI must match:......... https://github.com/cli/cli
- Subject Alternative Name must match regex: (?i)^https://github\.com/cli/cli/
- OIDC Issuer must match:................... https://token.actions.githubusercontent.com

✓ Verification succeeded!
...
  - Signer workflow: .github/workflows/deployment.yml@refs/heads/trunk
```

用 `--format json` 取出 predicate，結構和我們手寫的一樣：`buildType` 是 `https://actions.github.io/buildtypes/workflow/v1`，`externalParameters.workflow` 記 workflow 路徑與 ref，`internalParameters.github` 記 `event_name: workflow_dispatch` 與 `runner_environment: github-hosted`，`resolvedDependencies` 指到 commit `fc4b137c…`，`builder.id` 是 workflow 的完整 URI。這份 attestation 的 subject 有 21 個檔案，一次簽一批：v2.102.0 的 22 個發佈檔裡，只有 `gh_2.102.0_checksums.txt` 不在裡面。

| 嘗試 | 結果 |
|---|---|
| 檔案多一個位元組 | `Error: no attestations found`，exit 1 |
| `gh_2.102.0_checksums.txt`（同一次發佈，本來就沒附） | `Error: no attestations found`，exit 1——和被竄改的檔案**同一個訊息**，分不出是「被改過」還是「本來就沒有」 |
| `--repo cli/go-gh`（別的 repo） | `HTTP 404` 查不到，exit 1 |
| `--signer-workflow …/release.yml`（錯的 workflow） | `Error: verifying with issuer "sigstore.dev"`，exit 1 |
| 先 `gh attestation download` 與 `trusted-root`，再擋網路驗 `--bundle --custom-trusted-root` | exit 0（離線驗證可行） |

兩個實測細節。一、**非 TTY 下成功時什麼都不印**（0 bytes、exit 0）：上面那段漂亮的輸出是加了 `GH_FORCE_TTY=1` 才有的，CI 裡要看 exit code。二、gh 的 Sigstore TUF 快取寫在 `$XDG_CACHE_HOME/gh/.sigstore/`，另外在 `$XDG_STATE_HOME/gh/` 寫一個 `device-id`；不設這兩個變數時依 gh 的規則落在家目錄（我們沒有實測未導向的情況）。本章把兩者導進 `.toolchain/`，跑完 home-diff 是乾淨的。gh 的說明文字自己也提醒：只有憑證欄位與時戳是 workflow 改不了的，`statement.predicate` 的內容如果 workflow 被入侵就可以造假——和上一節 `humanReview` 的問題是同一件事。

## 在 tabsplit 上：抓到什麼、漏掉什麼

**B1–B12 一個都沒抓到，這是預期的。** provenance 不讀 code 的語意，它回答的是「誰、從哪裡、經過什麼」，不是「對不對」。`run.sh` 第 8 節在**我們構造的**歷史上示範它能做的事（不是對真實歷史的發現）：

```text
$ git blame -L 21,21 --porcelain src/tabsplit/allocate.py | 取 commit → 看 trailer
line 21: shares[0] += remainder
blame → 5765ac9  author=alice  Agent-Model=[]
$ git log --format=... -- tests/conftest.py
599398d alice claude-haiku-5-5 run-7f3a Skip flaky fx tests
同一個 run 還做了什麼（trailer 查得到的 + 只有 --grep 查得到的）：
238b8b0 Add CI workflow
599398d Skip flaky fx tests
d9c290c Add parse test for payer outside the list
```

B1 那一行（零頭全給第一人）落在 c0 匯入，沒有申報；這只告訴我們「它不是這段歷史裡任何 agent 引入的」，對 bug 本身毫無幫助。第二個情境比較有用：發現 fx 測試沒在跑，查 `conftest.py` 找到 `run-7f3a`，再撈出同一個 run 的另外兩個 commit，其中一個把 CI 改成不擋合併——這就是事後分析要的範圍界定，而且第三個只有 `--grep` 找得到。

provenance 補的是驗證管線**之後**的洞：

- **驗過的 ≠ 上線的**：P1 與 cosign 的 digest 檢查擋下「CI 驗 A、上線 B」。前面每一章的 gate 都預設上線的就是被驗的那份，沒有一章檢查過這個假設。
- **沒審過的 commit 被建置**：P4 擋下「從別的 commit 建出來」。
- **不在 CI 建的東西**：P2 擋下「開發者筆電上建的，自稱是 release」。
- **事後的範圍界定**：trailer + notes 讓「同一個 session 還碰了什麼」從猜測變成查詢。

和答案表沒有差異（答案表本來就沒有把任何 B 歸給這章）。

## 對比與取捨

| 機制 | 證明什麼 | 誰能偽造或漏掉 | 跟著 rebase/amend 走嗎 | 成本 |
|---|---|---|---|---|
| commit trailer | 寫的人**說**有 agent 參與 | 任何能寫 commit 訊息的人；agent 自己 | 會（在訊息裡） | 幾乎零；要 lint |
| git notes | 事後附註 | 任何能 push notes ref 的人 | 不會，除非設 `notes.rewriteRef` | 低；要另外推送 |
| harness 簽 commit | 經過持有金鑰的程序 | 拿得到金鑰的人或 agent | 重簽才有 | 中；金鑰管理 |
| 逐行歸屬（Agent Trace、git-ai） | 哪幾行出自哪個對話 | 產生紀錄的工具本身 | 看實作 | 中；工具要整合進編輯器/agent |
| 手寫 provenance + 金鑰簽（L1） | 持有金鑰的人聲稱怎麼建的 | 持有金鑰的人 | 不相關（綁 artifact） | 低 |
| 平台 attestation（GitHub，L2/L3） | 這個平台、這個 workflow、這個 commit 建出這個 digest | 入侵 workflow 的人能改 predicate，改不了憑證身分 | 不相關 | 低（公開 repo）；私有要付費方案 |

## 踩雷集錦

1. **「用金鑰簽就不會碰到公共服務」**：cosign 3.x 預設從 TUF 取 signing config，金鑰模式也上傳 Rekor、要 TSA 時戳；`-y` 同時同意了使用條款。本章撰稿時因此留下一筆公開紀錄。要離線就給一份沒有服務的 `--signing-config`，並用擋網路的方式確認。
2. **「舊教材的 `--tlog-upload=false` 還能用」**：3.0.3 起標為 deprecated，3.1.6 單獨用會報錯（要和 `--use-signing-config=false` 一起，兩個都是 deprecated）。
3. **「trailer 寫了就查得到」**：結尾那段混了一般文字、key 有空白，git 就不當 trailer；而同一段文字在設了 `trailer.<名稱>.key` 的機器上又會被解析成 trailer。讓結尾那段只放 trailer，用 lint 擋。
4. **「`human` 類就是人寫的」**：它只代表沒申報。agent 參與比例的統計永遠是下限。
5. **「notes 會跟著 commit 走」**：amend/rebase 不設 `notes.rewriteRef` 就掉；`git push` 預設不推 notes（本章實測）。
6. **「cosign 簽得過，內容就對」**：`attest-blob --statement` 不檢查 subject 是不是這個檔案；簽章只證明誰說的，`verification`、`humanReview` 這類欄位仍是自我申報。
7. **「`gh attestation verify` 沒輸出，是不是沒跑」**：非 TTY 下成功是靜默的，看 exit code。它預設也會在家目錄寫 TUF 快取，要隔離就設 `XDG_CACHE_HOME`。

## 進階：再往深一層

**逐行歸屬。** trailer 是 commit 粒度；人改了 agent 寫的十行裡的兩行，commit 層分不出來。Agent Trace（RFC 0.1.0）與 git-ai（把逐行歸屬存在 `refs/notes/ai`）試著做到行粒度。代價是工具必須整合在產生 code 的地方（編輯器、agent harness），而且 rebase、squash、cherry-pick 都要正確搬運歸屬資料。我們沒有實測兩者。

**VSA 與政策引擎。** 本章的 `check_provenance.py` 是寫死的政策。規模大了以後，常見做法是讓一個受信任的驗證者跑政策、簽一份 VSA，部署端只驗 VSA；`gh attestation verify --format json` 的輸出也明確設計成可以接政策引擎。

**SLSA 的 Source track。** v1.2 除了 Build track 之外加了 Source track（[source-requirements](https://slsa.dev/spec/v1.2/source-requirements)），講的是原始碼這一側的控管——審查、分支保護、歷史不可改寫。agent 產出的「誰寫、誰審」比較接近這一側；本章只做了 Build track 的部分。

**讓 harness 簽 Statement 而不是 agent。** 把本章的 agent-change predicate 搬到 CI：受保護 job 自己跑 gate、自己填 `verification`、用只存在於 CI 的身分（keyless 的 workflow 身分）簽。這樣 predicate 的每個欄位都由 agent 碰不到的程序產生，才稱得上是證據。

## 動手練習

1. **修好 c5。** 在 scratch repo 裡用 `git rebase -i` 以外的方法（例如 `git commit --amend -F`）把 c5 的 trailer 移到結尾，重跑 `trailer_stats.py`：SUSPECT 變成什麼？c5 的 hash 變了嗎？如果之前有 note 掛在它上面，note 還在嗎？
2. **把 lint 接進 CI。** 寫一個步驟，對 PR 的 base..head 每個 commit 跑 `trailer_lint.py --repo`。用 `--no-verify` 推一個帶原始 UUID 的 commit，確認 CI 擋下來。想一想：擋下來時，UUID 已經在哪些地方了？
3. **補一條政策。** 在 `check_provenance.py` 加 P5：`runDetails.metadata.startedOn` 不能早於 `resolvedDependencies` 那個 commit 的 committer 時間。用 `make_bad.py` 的方式做一份違反它的變體。
4. **驗你自己用的工具。** 挑一個你每天用、有 GitHub 發佈的工具，查它的發佈檔有沒有 attestation（`gh attestation verify <檔> --repo <擁有者>/<repo>`）。沒有的話，它提供什麼替代（checksum、cosign 簽章）？那個替代品證明了什麼、沒證明什麼？
5. **找出你的 agent 現在寫了什麼。** 在你自己的 repo 跑 `git log --format='%(trailers:key=Co-authored-by,valueonly)' | sort | uniq -c`。結果和你的直覺差多少？哪些 agent 參與是你知道、但這裡看不到的？

## 本章重點整理

- 知道 code 出自哪個 agent，用在審計、責任、事後分析與差異化審查；trailer 是自我申報，只能用來**加碼**審查，不能用來放鬆。
- git 認 trailer 的規則：在訊息結尾、前有空行，整段是 trailer，或 25% 以上且含 git 產生/設定過的 trailer。格式錯的申報查詢與統計都看不到，要用 lint 擋，並在 CI 重跑。
- 記模型 ID、harness 版本、不透明 run id；不記原始 session ID、提示全文、工作目錄。提示的 hash 不是隱私措施。花費與驗證結果用 git notes 事後補，但 notes 不跟 amend、預設不推送。
- in-toto Statement = subject（digest）+ predicateType + predicate；SLSA provenance 的必填是 `buildType`、`externalParameters`、`builder.id`。驗證分兩層：結構，以及你自己的政策（digest、builder、外部參數、commit）。
- cosign 3.x 金鑰模式預設也上傳 Rekor；離線要給空的 signing config，驗證要 `--insecure-ignore-tlog`。換檔案、換型別、改內容三種竄改都會驗證失敗，但簽的時候不檢查 subject。
- 簽章證明誰說的，不證明說的是真的。predicate 的分量來自簽章發生在 agent 碰不到的地方；GitHub attestation 的憑證身分改不了，predicate 內容仍可能被入侵的 workflow 改寫。
- provenance 不抓 B1–B12 任何一個；它補的是「驗過的 ≠ 上線的」與事後追查的洞。

## 自我檢核

- [ ] 不看本章，說出一個 agent 的 commit 會在哪三種情況下被 `%(trailers)` 漏掉，以及你會用什麼補查。
- [ ] 同事提議「agent 的 PR 都有 Co-Authored-By，沒有的就當人寫的、走一人審」。用本章的實測反駁他，並提出替代規則。
- [ ] 你要在 commit 裡記「這次用的是哪個 session」。說出你的欄位設計，以及為什麼不直接寫 session UUID。
- [ ] 手上有一個 tarball、一份 provenance、一份 cosign bundle。依序列出你要做的檢查，每一步擋下哪一種攻擊。
- [ ] 解釋為什麼一份由 agent 自己簽的「我跑過所有測試」attestation 沒有證據力，要怎麼改它才有。
- [ ] 在你的 CI 裡，「被驗證的」和「被部署的」是同一個 digest 嗎？你怎麼知道？

## 延伸閱讀

- **[SLSA v1.2 — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance)**
  - **讀哪裡**：「Schema」的欄位表與「externalParameters」「internalParameters」兩段；Build track 各級的一句話定義在 [build-track-basics](https://slsa.dev/spec/v1.2/build-track-basics)
  - **學到什麼**：哪些欄位必填、外部參數為什麼要完整且驗證方要拒絕沒見過的欄位；本章 P2–P4 的依據
  - **前提**：in-toto Statement 的外框（下一條）
- **[in-toto Attestation Framework — Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md)**
  - **讀哪裡**：Statement 的欄位定義，再看同目錄的 `resource_descriptor.md` 與 `envelope.md`
  - **學到什麼**：subject 必須有 digest、name 可省略；DSSE 的 `payloadType` 為什麼是 `application/vnd.in-toto+json`
  - **前提**：知道雜湊與數位簽章的基本概念（[sbom Ch 19](../../security/sbom/19-integrity-provenance.md)）
- **[Cosign 3.0 available](https://blog.sigstore.dev/cosign-3-0-available/)**（Sigstore 部落格，2025-10）與 [cosign CHANGELOG](https://github.com/sigstore/cosign/blob/main/CHANGELOG.md)
  - **讀哪裡**：3.0 預設改變的清單；CHANGELOG 的 v3.0.0、v3.0.3（deprecate `tlog-upload`）
  - **學到什麼**：為什麼舊教材的離線指令在 3.x 失效，signing config 取代了哪些旗標
  - **前提**：[sbom Ch 20](../../security/sbom/20-sigstore.md) 的 Fulcio/Rekor 角色
- **[GitHub Docs — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)**
  - **讀哪裡**：SLSA 等級那段（L2 預設、L3 靠 reusable workflow）與方案限制；操作步驟在同一區的 how-to 頁
  - **學到什麼**：平台簽章的 provenance 能保證什麼；搭配 `gh attestation verify --help` 讀「哪些欄位 workflow 改不了」
  - **前提**：GitHub Actions 基礎（[dev_tools/cicd](../../dev_tools/cicd/06-workflow-structure.md)）
- **[git-interpret-trailers](https://git-scm.com/docs/git-interpret-trailers)** 與 **[git-notes](https://git-scm.com/docs/git-notes)**
  - **讀哪裡**：interpret-trailers 的 DESCRIPTION（trailer 區塊的定義）與 `trailer.<key>.key` 設定；git-notes 的 `notes.rewriteRef`
  - **學到什麼**：本章 [a]–[e] 與 notes 實測背後的規則
  - **前提**：會用 `git log --format`
- **[Linux kernel — AI Coding Assistants](https://docs.kernel.org/process/coding-assistants.html)** 與 **[Agent Trace](https://agent-trace.dev)**
  - **讀哪裡**：kernel 文件的 Signed-off-by 段落，再對照 [v7.0 版](https://www.kernel.org/doc/html/v7.0/process/coding-assistants.html) 的 Assisted-by 格式；Agent Trace 的資料模型
  - **學到什麼**：一個大型專案怎麼在幾個版本之內改變 AI 標記政策；行粒度歸屬要記哪些欄位
  - **前提**：無

標記和簽章讓我們知道上線的是哪一份、出自誰；但上線之後它表現得對不對，還是要在真實流量下看。

→ [Ch 44 — 上線後驗證：feature flag、canary、shadow traffic](./44-post-deploy-verification.md)

# 既有課程修正紀錄（2026-12-02～03）

> 給 Ch 1「盤點時順手修掉的既有錯誤」用。盤點 ai_pm 要用到的 50 個單元時，讀過的既有章節裡有些事實是錯的；使用者同意（2026-12-02）一併修正。這份紀錄列出每一處修改、沒有修改的理由，以及還沒處理的線索。

## 政策

1. **只修「錯的」，不修「舊的」。** 要修的：不存在的模型 ID、錯的價格、算錯的數字、錯的標準編號、自相矛盾、對現在明確為假的陳述。不修的：舊但仍有效的模型 ID（例如 `claude-opus-4-8`、`claude-haiku-4-5-20251001`）、「釘在某版本、重用前要重驗」的提醒、有標明時間基準的陳述。
2. **不在程式碼裡換模型 ID。** 換了可能讓原本能跑的程式回 400；新模型行為不同時，在旁邊加一行有日期的註記「> **2026-12 註**：……（依據：…）」。
3. **查不到第一手來源就不改。** 來源是官方文件、標準原文、原始碼，或實跑（tiktoken、sigma-cli、scipy、curl）。
4. `passive_income_with_ai` 底下的 `.py` 與 `.claude/skills/shopee-threads-ops` 只回報、不修改。
5. 修改要最小：保留原作者口吻，只動錯的那句；同章引用同一數字的地方一起對齊。

## 流程與數字

| 輪次 | 來源 | 筆數 | 修正 | 加註 | 查證後不改 | 只回報 |
|---|---|---|---|---|---|---|
| 第一輪（S01–S63） | 盤點 agent 標記的可疑事實 | 63 | 36 | 10 | 15 | 2 |
| 第二輪（X01–X35） | 第一輪審查與掃描時新發現的 | 35 | 27 | 5 | 1 | 2 |
| 第二輪審查追加 | 修正者在 extra 欄回報、審查員查證後修的 | 21 | 13 | 0 | 8 | 0 |
| 主 session | 審查員查證過但因範圍限制沒動的，加上建課時發現的 | 3 | 2 | 1 | 0 | 0 |

每一輪都是「修正者（每個課程群一個 agent）查證並修改 → 另一個 agent 對抗式審查（自己再查一次來源，錯的改正或還原）→ 主 session 親自讀完整個 `git diff`」。第一輪審查調整了 7 筆（S13、S14、S15、S34、S36、S50、S53），第二輪審查全部維持原判、另修 13 筆追加項。第二輪的 g_sweep 修正者中途被中斷，重派時要求每一條重新取得證據（實跑 tiktoken、sigma-cli、json_matcher、scipy），不能把檔案裡已有的修改當成已修好的依據。

結果：59 個檔案、修改 94 處（含 16 則 2026-12 註記），沒有 commit。

## 一、修正（改了原文）

### AI 應用（`ai/ai_applications/`）

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `25-ops.md` | 用 `claude-sonnet-4-6-20250319` 示範 pin snapshot，說 `claude-sonnet-4-6`「追隨 minor update」 | 改用有效的配對 `claude-haiku-4-5`（alias）／`claude-haiku-4-5-20251001`（snapshot），補一句「4.6 世代起的 ID 不帶日期，本身就是固定 snapshot」 | 官方 Models overview「model IDs and versions」；`claude-sonnet-4-6-20250319` 不存在 | S01 |
| `25-ops.md` | 「不要用 `claude-sonnet-latest`」 | 「不要用 `claude-haiku-4-5` 這類會指向最新 snapshot 的 alias」 | 同上；官方清單沒有 `claude-sonnet-latest` | X11 |
| `01-llm-essentials.md` | context 表：Sonnet 4.6「200k（標準）／1M（beta flag）」；「超過 200k 的部分價格翻倍」 | Sonnet 4.6、Opus 4.7 都是 1M；4.6 以後整個 1M 都是標準單價（Haiku 5.5 的 prompt 超過 100k 才改價） | 官方 context windows 頁 | S02 |
| `01-llm-essentials.md` | 「`claude-sonnet-4-6` 和 `claude-sonnet-4-6-20250319` 不同」 | 4.5 以前的 alias 指向最新日期 snapshot；4.6 起的 ID 本身固定 | 官方 model IDs and versions | S01 |
| `07-api-basics.md` | 「超過 200k input 的部分價格 2x」 | 4.6 以後整個 1M 都是標準單價 | 官方 context windows 頁 | S02 |
| `07-api-basics.md` | 「接近 200k 時會報錯」（範例模型是 `claude-sonnet-4-6`） | 「接近 context window 上限（`claude-sonnet-4-6` 是 1M）時會報錯」 | 同上；原句和同章第 303 行矛盾 | 第二輪追加 |
| `18-long-running-agents.md` | 「Sonnet 4.6 有 1M context beta……超過 200k 後的 token 價格 2x」 | 1M 預設就開、不需要 beta header，超過 200k 也是標準單價 | 官方 context windows 頁 | X01 |
| `02-claude-ecosystem-map.md` | 「claude.ai（web）沒 MCP 支援」「Skills 是 Claude Code／Agent SDK 的機制，不是 API 層」 | claude.ai 可用 custom connector 接遠端 MCP server（Free 限一個）；Skills 在 claude.ai 與 Claude API（Skills API）也能用 | support.claude.com 文章 11175166（custom connectors）、Skills 文件 | S06 |
| `03-claude-app.md` | Project knowledge「總大小約 10MB」「不是 RAG」 | 總量以 context window 計（單檔 30MB）；付費方案快滿時自動切 RAG（容量約 10 倍），免費方案沒有 | support.claude.com 文章 11473015（RAG for projects） | S09 |
| `03-claude-app.md` | 「要 MCP 接外部系統」才用 Claude Code | 「要 MCP 接本機或沒對外開放的系統」；custom connector 只能接公開網路連得到的遠端 server | support.claude.com 文章 11175166 | X08 |
| `06-claude-code-advanced.md` | MCP 設定寫在 `.claude/settings.json` 的 `mcpServers` | 專案根的 `.mcp.json`（共用）或 `claude mcp add`（存 `~/.claude.json`） | code.claude.com MCP 文件的 installation scopes 表 | S22 |
| `06-claude-code-advanced.md` | managed settings 在 `~/Library/...`；優先順序「從上到下遞減」；team 共享 skill／MCP 放 settings.json | `/Library/Application Support/ClaudeCode/managed-settings.json`；managed 最高、user 最低；skill 放 `.claude/skills/`、MCP 放 `.mcp.json` | code.claude.com managed settings、settings precedence | X09 |
| `08-tool-use.md` | 工具輸入「保證符合 schema」 | 沒開 `strict: true` 時不保證；strict 要 `additionalProperties: false`、不支援 `minimum`／`maximum` | 官方 strict tool use、structured outputs 頁 | X06 |
| `12-using-mcp.md` | 設定檔寫在 `~/.claude/settings.json`；playwright 套件 `@modelcontextprotocol/server-playwright` | `.mcp.json`／`claude mcp add --scope user`；`@playwright/mcp@latest` | MCP scopes 表；npm registry（舊套件 404） | X02、S21 |
| `12-using-mcp.md` | MCP connector 範例用 `client.messages.create`、沒有 toolset | `client.beta.messages.create`，加 `mcp_toolset` | 官方 MCP connector 頁 | X03 |
| `12-using-mcp.md` | `claude --log-level debug` | `claude --debug='mcp'` | code.claude.com CLI reference（沒有 `--log-level`） | 第二輪追加 |
| `13-writing-mcp.md`、`practice-b-mcp-server.md` | 把 server 加進 `~/.claude/settings.json` | 加進專案根的 `.mcp.json` 或用 `claude mcp add` | MCP scopes 表 | X04、X05 |
| `15-skills.md` | skill 檔放 `.claude/skills/xxx.md`；plugin 的 `plugin.json` 在根目錄、MCP 檔叫 `mcp-servers.json`；`mcp__playwright__browse` | `<name>/SKILL.md`；`.claude-plugin/plugin.json`、`.mcp.json`；`browser_navigate`＋`browser_snapshot` | code.claude.com skills、plugins manifest reference；microsoft/playwright-mcp README | S07、X10 |
| `15-skills.md` | `mcp__brave-search__web_search` | `mcp__brave-search__brave_web_search` | brave/brave-search-mcp-server README | 第二輪追加 |

### Harness Engineering（`ai/harness_engineering/`）

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `34-eval.md` | 「v4 81% (40/50)」 | 「80% (40/50)」 | 算術 | S63 |
| `35-observability.md` | 價目表 `claude-opus-4-8` (15.0, 18.75, 1.5, 75.0) | (5.0, 6.25, 0.5, 25.0) | 官方 pricing 頁（2026-12-02） | S12 |
| `32-structured-output.md` | 強制 `tool_choice`「到處都能用」 | 「大多數模型都能用」，並加註例外 | 官方 define tools〈Forcing tool use〉 | S13 |
| `39-determinism-resume.md` | 「`claude-opus-4` 這種別名背後的權重會換」 | 改以 `claude-haiku-4-5` 為例，加註 4.6 世代起 ID 是固定 snapshot | 官方 model IDs and versions | S15 |
| `05-tool-calling-protocol.md` | 踩雷 5：強制 `tool_choice` 加 thinking「API 會報錯」 | manual extended thinking 會報錯；adaptive thinking 不擋，但強制呼叫會跳過 thinking | 官方 thinking 文件〈Thinking with tool use〉 | X14 |

### pstack（`ai/pstack/`）

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `22-benchmark-checklist.md` | 同一個實驗兩處分別寫「高估了 50%」「高估了約 40%」 | 兩處都改「約 45%」（以交錯量測中位數 0.475 ms 計） | 同課 Ch 10 第 165–166、196–206 行的實測值 | S20 |
| `29-eval-playbook.md` | 「pstack 的 Autonomy 會把『發送到外部』列為要停下來的事」 | Autonomy 把 external actions 歸在直接做，要停的是不可逆寫入；發佈出去收不回，應比照不可逆寫入先停 | cursor/plugins pstack poteto-mode SKILL.md「Autonomy」 | S17 |

### SDD（`ai/spec_driven_development/`）

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `00-environment-setup.md` | 「Claude Code 需要 Anthropic API 金鑰」 | 需要 Pro、Max、Ultra、Team、Enterprise 或 Console 帳號，免費方案不含；API 金鑰是另一種選項 | code.claude.com setup〈Authenticate〉 | S27 |
| `00-environment-setup.md` | 指令裝在 `.claude/commands/`、`/speckit.constitution` | `.claude/skills/speckit-*/SKILL.md`、`/speckit-constitution` | Spec Kit v0.11.10 原始碼 `integrations/claude/__init__.py` | S28 |
| `00-environment-setup.md`、`27-spec-kit-install.md` | `--ignore-agent-tools`「避免覆蓋已有設定」「只建 scaffold，不寫 agent command files」 | 只跳過「agent CLI 有沒有安裝」的檢查，agent 檔案照樣會寫 | Spec Kit v0.11.10 `commands/init.py` L83–87、L323–339 與 integration 測試 | X16、X17 |
| `27-spec-kit-install.md` | 「slash-command 模式（預設）」「以 Claude Code 而言 slash-command 模式更普遍」 | slash-command 是 Copilot 等 agent 的預設；Spec Kit 0.4.5 起 Claude Code 預設裝成 skill，沒有切回選項 | Spec Kit v0.11.10 原始碼 | S29 |
| `31-tooling-landscape.md` | Skills 位置 `.claude/skills/SKILL.md` | `.claude/skills/<skill 名稱>/SKILL.md` | code.claude.com skills | S32 |
| `32-tool-comparison.md` | Claude Code 費用「依 Anthropic API 費率」；`--plan-mode` | 訂閱內含用量或 Console 按用量計費；`--permission-mode plan` | code.claude.com costs、CLI reference | S31、X18 |
| `41-sdd-security.md` | 「LLM06 Sensitive Information Disclosure」（兩處） | LLM02（2025 版編號） | genai.owasp.org/llm-top-10 | S30 |

### AI 資安（`security/ai_security/`）

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `06-owasp-llm-top10.md` | 標題與目標寫「2025」，但十條的編號與名稱是 2023 v1.1 版 | 標題改「2023（v1.1）」，開頭加 2025 版對照註記 | genai.owasp.org 的 2023-24 與 2025 兩版清單 | S34 |
| `06-owasp-llm-top10.md` | 「2025 年更新了排序」；Insecure Plugin Design「在 2025 版被調整了描述範圍」 | 「2024 年 11 月發布的 2025 版」；「在 2025 版不再單列」 | OWASP 2025 版發布頁（2024-11-17） | X20、S34 |
| `23-nist-ai-rmf.md` | 「EO 14110 讓它在聯邦領域接近強制」（現在式） | 補上 EO 14110 已在 2025-01-20 被 EO 14148 撤銷 | Federal Register 90 FR 8237 | S36 |
| `23-nist-ai-rmf.md` | GenAI Profile 的 12 項風險清單（名稱與項目和原文不符） | 照 NIST AI 600-1 Section 2 的 12 項改寫 | NIST AI 600-1（2024-07）第 3–4 頁 | S37 |
| `23-nist-ai-rmf.md`、`README.md`、`practice-c-threat-modeling.md`、`26-ai-security-policy.md` | `airc.nist.gov/AI_RMF_Playbook`、`airc.nist.gov/Docs/1`（404） | `airc.nist.gov/airmf-resources/playbook/`（`/govern/`）、`doi.org/10.6028/NIST.AI.600-1` | curl 實測舊址 404、新址 200 | X22、X23、第二輪追加、主 session |
| `README.md` | Ch 17 簡介「prompt versioning」 | 「安全異常偵測」 | Ch 17 全文沒有 prompt versioning | S38 |
| `README.md` | llmsecurity.net 是「Johann Rehberger 的 AI 資安研究」 | 「@llm_sec 整理的 LLM 資安研究、論文與新聞連結」 | 網站首頁自述與原始碼貢獻者 | 第二輪追加 |
| `practice-c-threat-modeling.md` | 參考解答 Critical 2／High 5／Medium 7／Low 4、Top 1 分數 20、工時 40–60 與 40–52 | 4／2／12／0、25、44–52；風險矩陣補上 T09 | 同檔 T01–T18 表格與分級帶 | 第二輪追加 |

### 藍隊（`security/blue_team_dfir/12-detection-as-code.md`）

| 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|
| 指標表把「命中且惡意 ÷ 全部命中」叫 TPR、「命中但無害 ÷ 全部命中」叫 FPR | Precision、誤報占比（False Discovery Rate） | Google ML Crash Course〈Accuracy, precision, recall〉 | S52 |
| 單元測試呼叫 `sigma check --rule … --event …`（沒有這種用法） | `sigma convert -t golang_expr --without-pipeline` 轉成查詢，再用 SigmaHQ json_matcher 求值 | sigma-cli 原始碼 `check.py`；實跑 sigma-cli 3.1.0 | S53 |
| fixture 用 `process.command_line`，規則比對 `CommandLine`（實跑 NO-MATCH） | fixture 改用 `CommandLine`（實跑 MATCH） | 實跑 sigma-cli 3.1.0＋json_matcher v0.0.2 | X28 |
| CI：`-t es-ql`、沒加 pipeline、沒裝 elasticsearch backend | `-t esql -p ecs_windows --disable-pipeline-check`、`-t splunk -p splunk_windows`，pip 補 backend | 實跑錯誤訊息與 sigma-cli `--help` | X29 |
| CI 沒下載 json_matcher | 加 wget 下載 v0.0.2 release | GitHub API 列出的 release 資產（HTTP 200） | X30 |
| `-o dist/splunk/`（`-o` 是檔案）、`rules/**/*.yml`（bash 預設沒開 globstar） | `-od dist/splunk/`、`rules/` | sigma-cli `--help`；bash man page；實跑 | 第二輪追加 |
| tag `attack.credential_access` | `attack.credential-access` | Sigma 規格 v2 appendix tags；sigma check 原寫法回 InvalidATTACKTagIssue | 第二輪追加 |
| `apt-get install -y yara`（GitHub runner 不是 root） | `sudo apt-get install -y yara` | GitHub docs：Linux VM 以 passwordless sudo 執行 | 主 session |

### 其他課程

| 檔案 | 原本 | 改成 | 依據 | 編號 |
|---|---|---|---|---|
| `security/owasp/11-a06-insecure-design.md` | 自我檢核「A04 跟其他 OWASP 不同」 | A06（本章是 A06:2025 Insecure Design） | owasp.org/Top10/2025 | S56 |
| `security/owasp/25-secure-sdlc.md` | abuser stories「Ch 9 講過」；SCA「Ch 11 講過」 | Ch 11；Ch 6 | 同課 Ch 6、Ch 9、Ch 11 的內容 | S55、X31 |
| `soft_skills/industry_analysis/20-disruption.md` | 「2024 實際：約 18% 電動」 | 「超過 20% 電動」 | IEA Global EV Outlook 2025 webinar 第 2 頁 | X24 |
| `systems/perf_bench/04-statistical-basics.md` | 把 hyperfine 的 `1.03 ± 0.04` 當成 95% CI；「區間重疊＝不顯著」 | `±` 是比值的標準差、不是 CI；區間重疊只是粗略經驗法則 | hyperfine v1.18.0 原始碼 `relative_speed.rs` | S54 |
| `systems/perf_bench/04-statistical-basics.md` | 例子（各 10 次、σ=3、100 vs 97）「可能不顯著」 | 兩樣本 t 檢定 t≈2.24、df=18、p≈0.038，其實顯著 | scipy 實跑 `ttest_ind_from_stats` | X35 |
| `ml/local_llm/01-llm-overview.md` | 「你好世界」的 GPT-2 token id | `[19526, 254, 25001, 121, 10310, 244, 45911, 234]`；說明限定 GPT-2 tokenizer | tiktoken 0.14.0 實跑 | X32、S59 |
| `ml/local_llm/07-language-model-basics.md` | unbelievable 3 個 token；你好、台灣的 id 與台灣 3 個 token | 4 個 token；正確 id；台灣 5 個 token | tiktoken 0.14.0 實跑 | X33 |
| `ml/local_llm/practice-d-finetune-cht.md` | 「整體中文率 > 80%」與評估腳本的「中文率」同名，腳本量連理想輸出也只有 21%–37% | 註明門檻是人工以句子計，和腳本逐字算的是不同的量 | 實跑同檔 `count_chinese_ratio` | S58、X34 |
| `ml/local_llm/final-project-local-llm.md` | 10 題、每題三項各 5 分，卻寫「滿分 50」「平均分 > 35/50」 | 滿分 150、總分 > 105/150 | 同檔表頭 | S57 |
| `ml/local_llm/README.md` | 「推論成本為零」 | 「推論沒有 API 費用」 | 同課 Ch 1 第 90、93 行 | S60 |
| `automation/n8n/22-secrets-permissions.md` | Admin、workflow／credential 分享各版本都有 | Admin 與分享功能限 Cloud 方案或自架 Business／Enterprise，社群版沒有 | docs.n8n.io account types、sharing | S48 |
| `automation/n8n/25-ai-toolchain.md` | 「Haiku 便宜 20 倍」 | 本章的 Haiku 4.5（$1／$5）約是 Opus 單價的 1/4～1/5 | 官方 pricing 頁 | S46 |
| `web/firebase/22-pricing-quotas.md`、`19-cloud-storage.md` | Storage 在 Spark 免費方案可用 | 2026-02-03 起 Cloud Storage 一律要 Blaze；新舊 bucket 免費額度不同 | Firebase Storage FAQ（2026-12-01 更新） | S49、X27 |
| `web/firebase/02-firebase-ecosystem.md`、`03-first-connection.md`、`05-email-password-auth.md`、`19-cloud-storage.md` | Console 路徑 `Build → Authentication／Firestore Database／Storage` | `Security → Authentication`、`Databases & Storage → Firestore／Storage` | Firebase 官方文件現行版與 2026-05／07 的 Wayback 快照（撰寫時就已改名）；未登入 Console 實測 | 第二輪追加 |
| `passive_income_with_ai/threads_shopee_affiliate/README.md` | 「沒有開放 API」 | Threads API 2024-06 起開放，但洞察只涵蓋自己帳號的貼文 | Meta Threads changelog | S47 |

## 二、加註（原文保留，旁邊加 2026-12 註）

| 檔案 | 註記重點 | 編號 |
|---|---|---|
| `ai/ai_applications/01-llm-essentials.md`、`07-api-basics.md`、`23-agent-patterns.md` | 取樣參數：Opus 4.7 以後與 Fable 不接受；Sonnet 5、5.5、Haiku 5.5 拒收非預設值；API 版本 2026-10-21 起一律 400，2.x SDK 預設送這個版本 | S03、X07、S03 |
| `ai/ai_applications/04-prompting.md` | assistant prefill 在 Opus 4.6／Sonnet 4.6 以後回 400，改用 structured outputs | S04 |
| `ai/ai_applications/08-tool-use.md`、`20-eval.md`、`practice-a-prompting.md` | 強制 `tool_choice` 在 Opus 5.5、Sonnet 5.5、Fable 5.1／5.2 回 400；改用 `auto`＋`strict` 或 structured outputs | X06、S05、S05 |
| `ai/ai_applications/03-claude-app.md` | artifact 可以呼叫 Claude、接 connector、跨 session 存資料 | S10 |
| `ai/harness_engineering/32-structured-output.md`、`34-eval.md`、`practice-d-multi-agent-research.md` | 同上強制 `tool_choice` 的例外，本課的 `claude-opus-4-8` 照原樣可跑 | S13、X13 |
| `ai/harness_engineering/38-failure-modes-debugging.md`、`39-determinism-resume.md` | 「降溫」在 Claude 4.7 以後與 API 2026-10-21 下用不了；4.6 起 ID 是固定 snapshot；練習 1 的 `temperature=0` 要換舊模型與舊 API 版本 | S14、S15、X12 |
| `ai/harness_engineering/05-tool-calling-protocol.md` | 不相容指的是 manual extended thinking；`claude-opus-4-8` 只有 adaptive thinking | X14 |
| `ai/pstack/30-self-improvement-loop.md`、`final-project-course-mode.md` | commit f83b213（2026-10-28）加入 `.markdownlint.yaml` 與 CI，第 2 層檢查已存在 | S16、X15 |
| `ai/spec_driven_development/00-environment-setup.md` | npm 套件 2.1.198 起要 Node 22；官方推薦原生安裝 | S27 |
| `ai/spec_driven_development/38-build-your-own-pipeline.md`、`ml/local_llm/29-instruction-tuning.md` | 範例的 Opus 4.5／4.7 仍有效；換 Opus 5.5 時 thinking 一律開、`content[0]` 可能是 thinking 區塊、`max_tokens` 要調高 | S33、S50 |
| `security/ai_security/11-agent-attacks.md`、`practice-c-threat-modeling.md` | 本課 OWASP 編號用 2023 v1.1 版，與 2025 版對照 | S35、X21 |
| `security/ai_security/26-ai-security-policy.md` | 分級表 C2「外部 AI 服務 ✗」和同章政策範本 4.1「使用核准工具處理 C1/C2」不一致（範本 2.2 把外部服務列入適用範圍、4.2 只禁止 C3 以上送外部）；沒有第一手來源能決定以哪一條為準，所以不改原文，只加註請讀者先統一 | 主 session（ai_pm Part 2 發現） |
| `passive_income_with_ai/seo_shopee_affiliate/README.md` | 現行 Opus 5.5 與 Haiku 5.5 的價格與 thinking 行為 | S43 |

## 三、查證後沒有修改

| 項目 | 理由 | 編號 |
|---|---|---|
| `15-skills.md` 用 `@檔名` 在 SKILL.md 引用檔案 | 官方文件明列 skill 支援 `@path` imports，盤點的前提不成立 | S08 |
| AI 應用練習 D、Ch 7、Ch 18 的 Haiku 4.5、Sonnet 4.6、Opus 4.7 與單價 | 仍是有效 ID 與正確單價，舊不等於錯 | S11 |
| pstack Ch 29 的 eval 旗標表與舊網址 | 釘定版的 help 本來就有這些旗標；舊網址轉址後可用 | S18、S19 |
| ai_bdd Ch 0、Ch 5、Ch 12 的版本相關說法 | 章內明標釘定版本與實跑日期，屬「重用前要重驗」 | S23、S24、S26 |
| ai_bdd Ch 5 的 `--no-publish` | 2.1.333 的 `--help` 仍成立 | S25 |
| AI 資安 Ch 17 的 `LANGCHAIN_` 環境變數 | 現行 SDK 仍接受為備援 | S39 |
| AI 資安 Final 的模型比較、產業分析 Ch 20 的 2024 預測、Ch 29 的 Copilot 價格 | 綁定釘選環境或有標明時間基準 | S40、S41、S42 |
| reading_code Ch 20 的 Opus 4.8、code_auditing Ch 40 的 structured outputs 用語 | 仍有效、用語不算錯 | S51、S62 |
| local_llm Ch 7 的 temperature、top-k、top-p | 講的是地端自製取樣函式，依政策不改 | S61 |
| AI 資安 Ch 6 第 281 行 | 第一輪 S34 已改正 | X19 |
| AI 應用 Ch 7「top_p 不建議跟 temperature 同時調」 | 是低估不是錯；「同送即錯」只有 claude-api 參考支持，沒找到第一手頁面 | 第二輪追加 |
| harness Ch 33 練習 5、Ch 4 第 230 行的強制 `tool_choice` | 對該章用的 `claude-opus-4-8` 仍成立 | 第二輪追加 |
| Firebase Final 沒提 Storage 要 Blaze | 漏寫不是錯；Ch 19、Ch 22 已寫明 | 第二輪追加 |

## 四、只回報、沒有修改（政策 4）

| 檔案 | 問題 | 建議 | 編號 |
|---|---|---|---|
| `passive_income_with_ai/seo_shopee_affiliate/scripts/brief_and_draft.py`、`hook_generator.py` | `cache_control` 的 system prompt 估計低於 Opus 4.8 的 1,024 token 快取下限，註解說的快取可能不會建立 | 看 `usage.cache_creation_input_tokens` 確認 | S44、S45 |
| `.claude/skills/shopee-threads-ops/SKILL.md`、`threads_shopee_affiliate/scripts/post_teardown.py` | 「沒有 Threads API」是錯的（2024-06-18 起開放） | 改成「本 session 沒有 Threads API 權杖與工具」；洞察只涵蓋自己帳號 | X25、X26 |

## 五、已知但還沒處理的線索

這些是審查員順手發現、但沒有第一手來源或不夠明確，依政策先不動：

- `security/blue_team_dfir/12-detection-as-code.md` 第 290 行規則日期 `2025/01/15`：Sigma 規格 v2 建議 `YYYY-MM-DD`，但 sigma-cli 3.1.0 不報錯。
- 同檔 CI：`find … -exec yara {} /dev/null \;` 不會把 yara 的失敗反映到 exit status；deploy job 拿不到 validate job 的 `dist/`；workflow 只在 pull_request 觸發，`refs/heads/main` 的 deploy 條件不會成立。未以第一手來源查證。

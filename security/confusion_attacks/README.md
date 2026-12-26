# 語意混淆攻擊學習筆記：一份輸入，兩種理解

> 給已經懂一般 Web / 系統漏洞、想**搞懂「解析差異」這一類漏洞怎麼產生、並學會偵測與阻擋它**的人。防禦與偵測取向，跨平台案例，程式碼審計 / 藍隊 / 安全設計 / 面試導向。

這門課只圍繞一個模型：**同一份位元組，流過系統時被兩個元件理解成不一樣的東西**。Orange Tsai 的 WorstFit（Windows Best-Fit 編碼）、Apache 的 Confusion Attacks（模組對 `r->filename` 各說各話）、mutation XSS（淨化器與瀏覽器對同一段 HTML 解析不同）、SAML 的 parser differential（兩個 XML parser 對同一份簽章文件不一致）——表面上是四種不同的漏洞，骨架是同一個。看懂這條線，你就看懂了近十年一大類高含金量研究的共同結構。

它在你的學習版圖裡的位置：[`web_exploitation`](../web_exploitation/README.md) 從攻擊視角把 Web primitive 串成鏈，這門課補上其中「解析差異」這一條專線、改用**防禦與偵測視角**，並往 OS、桌面、編碼層延伸；[`code_auditing`](../code_auditing/README.md) 教你用工具審計，這門課教你審計那種「兩層認知不一致」——工具不會自動報的洞；[`advanced_fuzzing`](../advanced_fuzzing/README.md) 教你 fuzz，這門課的 final 是一個**差分偵測引擎**，把 fuzz 的精神用在找歧義上。

## 為什麼學這個？

- **這是防不住就會一直中的一類洞**：confusion 的特性是「同一個觀念能套到大量不相干的軟體」。只要你負責的系統裡有「先驗證、後轉換」或「多個元件各自解析同一份輸入」的結構，它就可能中。看懂這條線，你才知道該在哪一層、用什麼方式把歧義擋掉。
- **工具掃不到，所以要靠人去設計偵測**：SAST / fuzzer 擅長找記憶體錯誤和污點流，但「兩個 parser 對同一份輸入看法不同」通常落在單一工具的視野之外——每個工具只看一個 parser。本課教你用**差分測試（differential testing）**把這個盲點補起來，做成可以放進 CI 的偵測。
- **設計與審計的硬功夫**：知道歧義怎麼產生，你設計協定、寫驗證、設 WAF 規則、做 code review 時，才知道該在哪一層 normalize、哪一層拒絕歧義、哪種寫法天生就是地雷。
- **面試與研究**：parser differential、request smuggling、mXSS 的**成因與防禦**是 Web / 應用安全與藍隊職缺的高頻深水題。

## 這門課的邊界（請先讀）

這門課的目的是**理解機制、建立偵測與防禦能力**，不是提供攻擊操作手冊。具體來說：

- **會做的**：把每一類歧義的**成因**拆到底；用**差分測試**讓你親眼看到「兩個元件對同一份輸入分歧」；說清楚被利用後的**影響等級**；每一章收在**怎麼偵測、怎麼在正確的層級修掉**。
- **不會做的**：不提供可直接套用的完整攻擊鏈、不帶你一步步打到 RCE、不產出針對任何真實目標的武器化 payload。需要展示「危險輸入長怎樣」時，是為了讓你**寫得出偵測規則與修補**——就像 WAF 規則需要知道惡意樣態一樣。
- **所有動手**只在你自己擁有或授權的環境（自架 Docker、自寫的最小重現程式）。**未授權存取他人系統在多數國家是刑事犯罪。**

## 先修知識

- **一般 Web 漏洞基礎**（程度：知道 path traversal、SSRF、XSS、SQLi 是什麼，HTTP 請求長怎樣）。沒有的話先看 [`owasp`](../owasp/README.md)。
- **讀得動多種語言**（程度：能跟著讀 C、PHP、Python、JS、一點 Go）。不用都會寫。
- **命令列 + Docker**（程度：會起容器、會進 shell）。
- **不需要**先會 pwn / 組語——本課幾乎不碰記憶體破壞，走的是邏輯與解析層。

## 環境

- **跨兩邊**：Windows 11（ACP = 950／CP950）這一側跑 Best-Fit、protocol handler、Electron 的實驗；WSL2 Ubuntu 22.04 + Docker 這一側跑 httpd / PHP / XML / sanitizer 靶場。Ch 0 會把兩邊一次架好。
- **差分測試是主軸工具**：本課自備一套「同一份輸入餵多個 parser、自動標分歧」的小工具，從 Ch 3 開始用，final 把它做大。
- **版本強相關**：confusion 的可利用性和 code page、httpd 版本、sanitizer / parser library 版本綁得很死，每章都會釘明在什麼版本上重現。

> **驗證說明（認識論誠實）**：可在本機 Windows / Docker 重現的段落，作者實測後才貼真實輸出。牽涉**特定語系、特定商業軟體、需要外部主機（如 UNC / Collaborator）的 blind 技巧、真實 target** 的段落，會明確標「**未實測，理論預期**」並說明你自己該怎麼驗證。本機 ACP 為 950，其他 code page（1252、932、949、1250）的行為差異會標為理論或請你自行以該語系驗證。

## 課程地圖

### Part 0 — 地基：歧義從哪來（Ch 0–4）
- [Ch 0 環境搭建](./00-environment-setup.md)
- [Ch 1 總覽：一份輸入，兩種理解](./01-confusion-overview.md)
- [Ch 2 字元、編碼與正規化簡史](./02-encoding-normalization-history.md)
- [Ch 3 解析器差異的理論](./03-parser-differential-theory.md)
- [Ch 4 攻擊者心智模型：找轉換邊界](./04-attacker-mental-model.md)

### Part 1 — 編碼與字元集混淆：Windows Best-Fit（Ch 5–10）
- [Ch 5 Windows 的 ANSI／Unicode 雙軌與 ACP](./05-windows-ansi-unicode-acp.md)
- [Ch 6 Best-Fit 映射：怎麼產生、怎麼列舉](./06-best-fit-mapping.md)
- [Ch 7 命令列解析：CreateProcess、CRT startup 與 argv](./07-command-line-parsing.md)
- [Ch 8 Filename smuggling：全形斜線與 yen／won](./08-filename-smuggling.md)
- [Ch 9 Argument injection：全形引號破壞 escape](./09-argument-injection.md)
- [Ch 10 案例重現：CVE-2024-4577（PHP-CGI）](./10-case-cve-2024-4577.md)
- [練習 A：Best-Fit 列舉器與參數注入防護](./practice-a-best-fit-enumerator.md)

### Part 2 — Web server 的欄位混淆：Apache（Ch 11–16）
- [Ch 11 httpd 的 request_rec 與模組管線](./11-httpd-request-rec-pipeline.md)
- [Ch 12 Filename Confusion](./12-filename-confusion.md)
- [Ch 13 DocumentRoot Confusion 與 local gadgets](./13-documentroot-confusion.md)
- [Ch 14 Handler Confusion](./14-handler-confusion.md)
- [Ch 15 CGI local redirect：任意 handler 與 SSRF](./15-cgi-local-redirect-ssrf.md)
- [Ch 16 案例：在舊版靶上偵測並修補一處分歧](./16-case-apache-chain.md)
- [練習 B：httpd confusion 靶場重現](./practice-b-httpd-confusion-lab.md)

### Part 3 — 路徑與 URL 解析差異（Ch 17–20）
- [Ch 17 路徑正規化：.. 、符號連結、UNC、裝置名](./17-path-normalization.md)
- [Ch 18 URL 解析差異：WHATWG vs RFC 3986](./18-url-parsing-differentials.md)
- [Ch 19 Request smuggling 當作解析差異](./19-request-smuggling-as-differential.md)
- [Ch 20 Proxy／path confusion 的 parser 視角](./20-proxy-path-confusion.md)
- [練習 C：URL parser 差分測試器](./practice-c-url-parser-differ.md)

### Part 4 — 標記語言與序列化（Ch 21–25）
- [Ch 21 XML 解析深淵：entity、DTD、XXE](./21-xml-parsing-abyss.md)
- [Ch 22 XML canonicalization（C14N）與簽章](./22-xml-canonicalization.md)
- [Ch 23 XML signature wrapping（XSW）](./23-xml-signature-wrapping.md)
- [Ch 24 SAML 實戰：parser differential 繞過驗證](./24-saml-parser-differential.md)
- [Ch 25 JSON／YAML 解析差異](./25-json-yaml-differentials.md)
- [練習 D：XML／JSON round-trip 差分](./practice-d-xml-json-roundtrip.md)

### Part 5 — 淨化器 vs 瀏覽器：Mutation XSS（Ch 26–30）
- [Ch 26 HTML 容錯解析：foster parenting 與 foreign content](./26-html-tolerant-parsing.md)
- [Ch 27 Sanitizer 的世界觀 vs 瀏覽器的世界觀](./27-sanitizer-vs-browser.md)
- [Ch 28 Mutation XSS：解析序列化的不動點問題](./28-mutation-xss.md)
- [Ch 29 案例：Joplin 與 Trix 編輯器的 mXSS](./29-case-joplin-xmind.md)
- [Ch 30 DOMPurify 繞過史與防禦](./30-dompurify-bypass-defense.md)
- [練習 E：mXSS 差分 harness](./practice-e-mxss-differ-harness.md)

### Part 6 — 桌面與 OS 層（Ch 31–35）
- [Ch 31 Protocol handler 攻擊面](./31-protocol-handler-surface.md)
- [Ch 32 %1 替換與參數注入（Electron／Chromium）](./32-percent1-argument-injection.md)
- [Ch 33 Electron 信任模型與 file:// origin collapse](./33-electron-trust-model.md)
- [Ch 34 案例：Logseq runCli 與 Paint.NET /setenv](./34-case-logseq-paintnet.md)
- [Ch 35 檔案類型與副檔名混淆（polyglot）](./35-file-type-extension-confusion.md)

### Part 7 — 方法論、工具與防禦（Ch 36–40）
- [Ch 36 系統化找 confusion：差分測試的工程做法](./36-systematic-differential-testing.md)
- [Ch 37 用 fuzzing 找 parser differential](./37-fuzzing-parser-differentials.md)
- [Ch 38 把 confusion 納入 code audit](./38-confusion-in-code-audit.md)
- [Ch 39 防禦：單一真相來源與嚴格解析](./39-defense-strict-parsing.md)
- [Ch 40 揭露與影響評估](./40-disclosure-impact.md)
- [練習 F：confusion 審計與報告](./practice-f-confusion-audit-report.md)
- [Final Project：Confusion 差分引擎](./final-project-confusion-differ-engine.md)

## 學習方式建議

1. **讀完一章就動手看歧義**：confusion 類漏洞光讀會覺得「這也行？」，自己把那個字元餵進差分測試器、看兩個元件給出不同結果，才會真的相信。
2. **故意製造歧義來偵測**：每章都試著自己造一個新的歧義輸入，餵給兩個元件看它們是否分歧——這就是你之後要寫進 CI 的偵測邏輯，是本課的核心肌肉。
3. **每個機制都想「該在哪一層修」**：看完一個歧義怎麼產生，立刻想「正確的 normalize 應該放在哪一層、驗證和轉換的順序該怎麼排」。

## 精選資料庫

### 必讀基礎

- **[WHATWG URL Standard](https://url.spec.whatwg.org/)** 與 **[HTML Standard（parsing）](https://html.spec.whatwg.org/multipage/parsing.html)**
  - 本課一半的「差異」來自實作沒有完全照這兩份 spec，或照了不同版本。遇到行為爭議時這裡是仲裁。
- **[The Unicode Standard — ch 2、3](https://www.unicode.org/versions/latest/)** 與 Unicode.org 的 `WindowsBestFit/` 映射檔
  - Part 1 的編碼轉換根據；Best-Fit 表就在這裡。

### 推薦研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - Part 1 的主軸來源。Best-Fit 如何把精心做好的 escape 整個解除。
- **[Confusion Attacks: Exploiting Hidden Semantic Ambiguity in Apache HTTP Server](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai（DEVCORE / Black Hat USA 2024）
  - Part 2 的主軸來源，也是「confusion attack」這個詞的出處。
- **[Mutation XSS via mXSS](https://research.securitum.com/the-curious-case-of-copy-paste/)** 一類 Michał Bentkowski 的 mXSS 研究
  - Part 5 的主軸：parse → serialize → re-parse 的不動點問題。

### 讀完本課之後

- **[PortSwigger Research](https://portswigger.net/research)**（尤其 request smuggling、parser differential 系列）——把 Web 這一側推到最前沿。
- **[Project Zero blog](https://projectzero.google/)** 的 parser / 格式研究——把同樣的思路帶到更底層的二進位格式。

---

- 全部以繁體中文（台灣）撰寫，協作夥伴是 [Claude Code](https://claude.com/claude-code)。
- 範例盡量在本機（Windows ACP 950 / WSL Docker）實際跑過；跑不了的明確標注。

# 延伸閱讀候選池（已查證）

這份清單是 ai/ai_pm 全課「延伸閱讀」的唯一來源（課程的寫作規則）：章節的延伸閱讀只能從這裡挑；要用清單外的資源，先照下面的方法查證、補進來，再引用。

## 怎麼查證的

- 查證日期是 **2026-12-02**（Asia/Taipei），條目內另註 2026-12-03 的除外（續跑時補查或改寫的地方）。網頁會改版、文章會改名，章節引用前若距查證日太久，請重新查一次。
- 每個網址都用 `curl -sL` 抓過頁面，記錄 HTTP 狀態、轉址後的最後網址與頁面 `<title>`，並確認標題和題名相符。預設帶瀏覽器的 User-Agent；條目寫「curl 預設 UA」的，是因為瀏覽器 UA 被擋（Cloudflare 或 cookie 挑戰頁），改用 curl 自己的 UA 才拿到頁面。
- 「讀哪裡」寫到的章名、節名、小標，全部來自查證當天抓到的頁面、出版社的目錄 PDF、論文 PDF 或 Google 圖書／Open Library 的目錄。拿不到目錄的書會在該條明寫，不憑記憶寫章號。
- 少數學術出版社（Taylor & Francis、Oxford Academic、Project Euclid、MIT Press）對腳本一律回 403 或挑戰頁。這幾篇改用 Crossref REST API（DOI 註冊機構的書目資料，HTTP 200）核對題名、作者、年份與卷期頁，並在該條寫明「只核對到書目、沒讀到出版社頁」。讀者用瀏覽器開 DOI 連結可以看到出版社頁，全文多半要訂閱。
- 題名保留原文；中文資源用中文原題。
- 作者、日期取自頁面本身（作者欄、`datePublished`、出版社書目）。頁面沒有日期的官方文件寫「持續更新」。
- 2026-12-03 用同一支腳本把查證紀錄裡的 151 個網址重跑一次（本檔列出的網址除了 NCBI efetch 以外都在內，另加 Wilson 1927 的 Crossref 書目與 Working Backwards 的 Amazon 頁；efetch 另外單獨重抓，HTTP 200）：HTTP 狀態與 `<title>` 全部和 12-02 相同；只有兩處最後網址不同：Wiley 的兩個書頁（INSPIRED、Testing Business Ideas）12-03 會再轉址到多了 `/shop/...` 分類路徑的新網址；Springer 的三個頁面每次轉址帶的 cookie 參數不同。條目裡保留 12-02 記錄的網址，兩天都會到同一本書或同一篇論文的頁面。條目上的查證日期仍寫 12-02，12-03 新查或改寫的地方會在該條寫明日期。
- 前端路由的網站（例如 PAIR Guidebook）對任何路徑都回 HTTP 200，HTTP 狀態證明不了子頁存在；這類網站只列首頁網址。
- 本檔沒有呼叫任何模型，也不含合成資料。

## 怎麼讀這份清單

- 第 1～14 節是本課必須涵蓋的 14 個主題；第 15、16 節是為了補足 Ch 0、Ch 7、Ch 10、Ch 16、Ch 36 等章另外加的主題。
- 每個小節 2～5 條；一個主題超過 5 條時拆成 a、b、c 小節。
- 「學到什麼」裡的 Ch N 對照課程 README 的課程地圖；練習 A～E 與 Final Project 也用同樣寫法。檔尾有「依章節索引」與「查證失敗而沒有收錄的資源」。
- 每條的格式固定五行：作者／來源與年份、類型；網址與查證；讀哪裡；學到什麼；前提知識。

## 1 產品探索與回饋整理

### Continuous Discovery Habits: Discover Products that Create Customer Value and Business Value

- **作者／來源**：Teresa Torres，Product Talk LLC｜**年份**：2021｜**類型**：書（244 頁）
- **網址**：<https://www.producttalk.org/continuous-discovery-habits/>（作者 2021-05-19 的出書公告）；書目見 <https://books.google.com.tw/books?vid=ISBN9781736633304&redir_esc=y>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Continuous Discovery Habits (the Book) is Finally Here!」；Google 圖書頁 HTTP 200，記載 Product Talk LLC、2021、244 頁
- **讀哪裡**：作者公告列出的四條主軸：從明確的 outcome 開始、用訪談找機會（opportunity）、用機會解法樹（opportunity solution tree）把探索畫出來、用假設測試（assumption test）快速評估解法。先讀訪談與機會解法樹兩部分。本清單沒有取得這本書的目錄，章名以書為準；這兩部分的免費長文見本節〈Customer Interviews〉與第 4 節〈Opportunity Solution Trees〉
- **學到什麼**：每週接觸使用者的固定節奏，以及「機會」與「解法」分開寫的習慣；用在 Ch 4（整理回饋）、Ch 12（問題陳述）、Ch 13（三個解法）、Ch 15（驗證計畫）、Ch 35（30 天行動計畫）
- **前提知識**：無；知道 PM、設計、工程三人小組（作者稱 product trio）怎麼分工會更好讀

### The Mom Test: How to talk to customers & learn if your business is a good idea when everyone is lying to you

- **作者／來源**：Rob Fitzpatrick，Robfitz Ltd｜**年份**：2013｜**類型**：書（136 頁）
- **網址**：<https://www.momtestbook.com/>；章節頁碼見 <https://www.momtestbook.com/teachers>；目錄見 <https://books.google.com.tw/books?vid=ISBN9781492180746&redir_esc=y>｜**查證**：2026-12-02，三頁皆 `curl -sL` HTTP 200，`<title>` 依序為「The Mom Test by Rob Fitzpatrick」「Teacher Resources | The Mom Test」與 Google 圖書書名頁；Google 圖書記載 Robfitz Ltd、2013、136 頁
- **讀哪裡**：第 1 章 The Mom Test（第 11–26 頁，把壞問題改成好問題）、第 2 章 Avoiding bad data（第 27–46 頁，三種讓資料失真的來源）、第 5 章 Commitment and advancement（第 73–84 頁，用承諾與推進判斷興趣是不是真的）。章名來自 Google 圖書目錄，頁碼與各章重點來自作者的 teachers 頁
- **學到什麼**：讚美、「我會用」這類假設性說法、對未來的承諾，都不能當成需求證據；Ch 4 拆觀察時區分事實與意見、Ch 12 支持則數不足就降為假設、Ch 15 用「對方願意付出什麼」設計最便宜的驗證、練習 A
- **前提知識**：無

### Customer Interviews: How to Recruit, What to Ask, and How to Synthesize What You Learn

- **作者／來源**：Teresa Torres，Product Talk｜**年份**：2022（2022-12-07 發布，頁面標示 2026-09-29 更新）｜**類型**：部落格（長篇指南）
- **網址**：<https://www.producttalk.org/customer-interviews/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>` 與題名相同
- **讀哪裡**：「How do you collect a specific story?」「How do you synthesize what you learn from each customer interview?」「Can you use AI to analyze customer interviews?」「How do you synthesize what you are learning across your customer interviews?」四段
- **學到什麼**：問過去發生的具體經驗、每次訪談後立刻整理；作者對 AI 分析訪談的回答是「可以，但現成的 AI 做不好，要給它情境、你想學到什麼、要怎麼分析」，正好是 Ch 4 寫給 Claude 的指示要包含的東西；Ch 2（回饋怎麼來）、Ch 4、Ch 5、Ch 12、練習 A
- **前提知識**：無

### INSPIRED: How to Create Tech Products Customers Love（2nd Edition）

- **作者／來源**：Marty Cagan，Wiley（Silicon Valley Product Group 系列）｜**年份**：2017（第 2 版）｜**類型**：書（368 頁）
- **網址**：<https://www.wiley.com/en-us/INSPIRED%3A+How+to+Create+Tech+Products+Customers+Love%2C+2nd+Edition-p-9781119387503>；目錄 PDF <https://media.wiley.com/product_data/excerpt/07/11193875/1119387507-209.pdf>；作者公司頁 <https://www.svpg.com/books/inspired-how-to-create-tech-products-customers-love-2nd-edition/>｜**查證**：2026-12-02，Wiley 頁 HTTP 200，`<title>`「Inspired: How to Create Tech Products Customers Love, 2nd Edition | Wiley」，記載 December 2017、368 pages；2026-12-03 重跑時同一網址轉址到 <https://www.wiley.com/en-us/shop/general-introductory-business-management/inspired-how-to-create-tech-products-customers-love-2nd-edition-p-9781119387503>（HTTP 200，標題相同）；目錄 PDF HTTP 200（application/pdf）；SVPG 頁 HTTP 200
- **讀哪裡**：第 10 章 The Product Manager、第 35 章 Opportunity Assessment Technique、第 36 章 Customer Letter Technique、第 46 章 Feasibility Prototype Technique、第 47 章 User Prototype Technique，以及第 50、51、55、56 章（Testing Usability／Testing Value／Testing Feasibility／Testing Business Viability）
- **學到什麼**：第 10 章對照 Ch 1 的分工；Opportunity Assessment 與 Customer Letter 可以當 Ch 6 起點卡與一頁需求的參考範本；Feasibility Prototype 對應 Ch 8 文字 PoC、User Prototype 對應 Ch 23；第 50–56 章四種測試對應 Ch 11（可行性 × 價值）與 Ch 15
- **前提知識**：無

### Know Your Customers' "Jobs to Be Done"

- **作者／來源**：Clayton M. Christensen、Taddy Hall、Karen Dillon、David S. Duncan，Harvard Business Review｜**年份**：2016（9 月號）｜**類型**：期刊文章（商業期刊）
- **網址**：<https://hbr.org/2016/09/know-your-customers-jobs-to-be-done>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Know Your Customers’ “Jobs to Be Done”」，頁面 `datePublished` 為 2016-09-01；全文需 HBR 訂閱，摘要免費
- **讀哪裡**：先讀頁面摘要：顧客是「僱用」產品去完成一件工作；工作不只有功能面，還有社會與情感面；顧客所處的情境比顧客屬性更關鍵。再讀摘要裡的退休族換屋案例（開發商發現自己做的不是蓋房子，而是協助人生轉換）
- **學到什麼**：把回饋裡的「想要 X 功能」改寫成「在什麼情境下想完成什麼事」；Ch 4（需求句）、Ch 12（把解法句改成問題句）、Ch 13
- **前提知識**：無

## 2a 定性資料分析：主題分析與親和圖

### Using thematic analysis in psychology

- **作者／來源**：Virginia Braun、Victoria Clarke，Qualitative Research in Psychology 3(2): 77–101｜**年份**：2006｜**類型**：論文
- **網址**：<https://doi.org/10.1191/1478088706qp063oa>（轉址到 tandfonline.com）｜**查證**：2026-12-02，出版社頁對 `curl -sL` 回 HTTP 403（Cloudflare「Just a moment...」），作者任職的 UWE 典藏庫同樣 403；改以 Crossref REST API <https://api.crossref.org/works/10.1191/1478088706qp063oa>（HTTP 200）核對題名、作者、年份、卷期頁。只核對到書目，沒讀到出版社頁；全文需訂閱
- **讀哪裡**：論文提出的六階段主題分析流程。作者網站說明這六個階段是 2006 年首次提出、後來改過名稱，現行名稱與說明見下一條
- **學到什麼**：主題分析的原始出處與術語（code、theme）；Ch 4 主題表、Ch 5 回原始資料核對、Ch 28 開放式標註的方法論依據
- **前提知識**：先讀下一條的六階段說明再讀原文

### Doing Reflexive TA

- **作者／來源**：Virginia Braun、Victoria Clarke（作者本人維護的 thematicanalysis.net，掛在奧克蘭大學網站）｜**年份**：持續更新（頁面無日期）｜**類型**：官方網站（作者本人）
- **網址**：<https://www.thematicanalysis.net/doing-reflexive-ta/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Doing Reflexive TA | Thematic Analysis」
- **讀哪裡**：「Six phases for analysis」：Familiarising yourself with the dataset、Coding、Generating initial themes、Developing and reviewing themes、Refining, defining and naming themes、Writing up；以及緊接著說明「階段會來回反覆、不是死規則」的那一段
- **學到什麼**：Ch 4 讓 Claude 逐則拆觀察（Coding）、由人定主題表（Generating／Reviewing themes），分工正好落在不同階段；Ch 5、Ch 12、Ch 28
- **前提知識**：無

### Analyze Qualitative Data: Thematic Analysis

- **作者／來源**：Maria Rosala，Nielsen Norman Group｜**年份**：2022（2022-08-17 發布，頁面標示 2026-09-02 更新）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/thematic-analysis/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Analyze Qualitative Data: Thematic Analysis - NN/G」
- **讀哪裡**：「Codes and Coding」「Code Types: Descriptive and Interpretive」與「Steps to Conduct a Thematic Analysis」的六步，特別是 Step 5（Take a Break for a Day, then Return to the Data）與 Step 6（Evaluate Your Themes for Good Fit）
- **學到什麼**：描述性代碼與詮釋性代碼的區別，對應 Ch 4 的「觀察」與 Ch 12 的「推論」要分開寫；Step 6 的檢查方式可以直接變成 Ch 5 的核對清單；Ch 28
- **前提知識**：無

### Affinity Diagramming for Collaboratively Sorting UX Findings and Design Ideas

- **作者／來源**：Kara Pernice、Rachel Krause，Nielsen Norman Group｜**年份**：2024（2024-04-26 發布，頁面標示 2026-08-19 更新）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/affinity-diagram/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Affinity Diagramming for Sorting UX Findings and Ideas - NN/G」
- **讀哪裡**：「Steps to Affinity Diagramming」三步（Generate Ideas as Sticky Notes、Organize Notes into Clusters or Themes、Prioritize Clusters and Next Steps）與「Dos and Don’ts」
- **學到什麼**：人工分群的標準做法，拿來對照 Claude 產出的主題表哪裡分得太細或太粗；Ch 4、Ch 13（收斂方案）、Ch 24（整理設計回饋）
- **前提知識**：無

## 2b 定性資料分析：紮根理論的編碼

### An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm

- **作者／來源**：Maike Vollstedt、Sebastian Rezat，收於《Compendium for Early Career Researchers in Mathematics Education》（ICME-13 Monographs，Springer）第 81–100 頁｜**年份**：2019｜**類型**：書中章節（開放取用）
- **網址**：<https://link.springer.com/chapter/10.1007/978-3-030-15636-7_4>｜**查證**：2026-12-02，`curl -sL`（curl 預設 UA；瀏覽器 UA 拿到 Springer 的挑戰頁）HTTP 200，`<title>`「An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm | Springer Nature Link」，頁面標示 Open Access。curl 不帶 cookie 時網址會被加上 `?error=cookies_not_supported` 參數，內容正常
- **讀哪裡**：4.3.3 Data Analysis 底下的 4.3.3.1 Open Coding、4.3.3.2 Axial Coding、4.3.3.3 Selective Coding、4.3.3.4 Memos and Diagrams
- **學到什麼**：open coding 把資料拆小、逐段命名並互相比較異同，靠一組追問（What／Who／How／When／Why／Whereby／What for）找代碼；axial coding 找出類別之間的關係；最後整合到一個核心類別。Ch 28 先開放標註 100 筆輸出、Ch 29 再收斂成失敗分類表，就是這個順序
- **前提知識**：無；有讀過上一節的主題分析更容易對照兩者差異

### Grounded theory research: Procedures, canons, and evaluative criteria

- **作者／來源**：Juliet M. Corbin、Anselm Strauss，Qualitative Sociology 13(1): 3–21｜**年份**：1990｜**類型**：論文
- **網址**：<https://link.springer.com/article/10.1007/BF00988593>｜**查證**：2026-12-02，`curl -sL`（curl 預設 UA）HTTP 200，`<title>`「Grounded theory research: Procedures, canons, and evaluative criteria | Qualitative Sociology」；Crossref 書目相符。全文需訂閱
- **讀哪裡**：摘要提出的三個問題：一般科學準則在質性研究裡要怎麼重新詮釋、研究者該怎麼報告自己用的程序、評斷研究成果該用什麼標準；全文以紮根理論示範
- **學到什麼**：「標註程序要寫出來、評斷標準要事先講清楚」這條原則，是 Ch 29 寫通過／不通過判準、Ch 31 讓 AI 評審照判準打分的方法論來源；Ch 28
- **前提知識**：讀過上一條，知道 open／axial／selective coding 各在做什麼

## 3a 去識別化與資料分級：方法與工具

### De-Identification of Personal Information（NIST IR 8053）

- **作者／來源**：Simson Garfinkel，美國國家標準與技術研究院（NIST）｜**年份**：2015（2015-10-22）｜**類型**：官方文件（技術報告）
- **網址**：<https://csrc.nist.gov/pubs/ir/8053/final>；PDF <https://nvlpubs.nist.gov/nistpubs/ir/2015/NIST.IR.8053.pdf>｜**查證**：2026-12-02，CSRC 頁 HTTP 200，`<title>`「IR 8053, De-Identification of Personal Information | CSRC」；PDF HTTP 200
- **讀哪裡**：1.4.1（de-identification、redaction、pseudonymization、anonymization 四個詞的區別）、3.1 Removal of Direct Identifiers、3.2 Pseudonymization、3.3 Re-identification through Linkage Attacks、3.4 De-identification of Quasi-Identifiers、第 4 章 Challenges in De-Identifying Unstructured Data
- **學到什麼**：遮掉姓名電話不等於匿名；代號對照表屬於假名化（pseudonymization），準識別資訊（部門、職稱、時間）串起來仍可能認出人。Ch 3 的「可貼／去識別後可貼／不可貼」與代號對照表、Ch 10 資料分級
- **前提知識**：無

### De-Identifying Government Datasets: Techniques and Governance（NIST SP 800-188）

- **作者／來源**：Simson Garfinkel、Joseph Near、Aref Dajani、Phyllis Singer、Barbara Guttman，NIST｜**年份**：2023（2023-09-14）｜**類型**：官方文件（特別出版品）
- **網址**：<https://csrc.nist.gov/pubs/sp/800/188/final>；PDF <https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-188.pdf>｜**查證**：2026-12-02，CSRC 頁 HTTP 200，`<title>`「SP 800-188, De-Identifying Government Datasets: Techniques and Governance | CSRC」；PDF HTTP 200
- **讀哪裡**：3.5 The Five Safes、4.3.1 Removing or Transforming of Direct Identifiers、4.3.2 Special Security Note Regarding the Encryption or Hashing of Direct Identifiers、4.3.7 De-Identifying Text Narratives and Qualitative Information、4.4 Synthetic Data（含 4.4.3 Realistic Test Data）
- **學到什麼**：4.3.7 談的正是使用者回饋這類自由文字；4.3.2 說明為什麼把識別碼雜湊掉不一定安全；4.4 是 Ch 2 合成資料的背景。用在 Ch 2、Ch 3、Ch 10
- **前提知識**：先讀上一條 IR 8053 的術語

### Presidio（文件）

- **作者／來源**：Presidio 專案，原為 Microsoft 開源專案，已移交社群組織 Data Privacy Stack 維護｜**年份**：持續更新｜**類型**：官方文件（開源工具）
- **網址**：<https://presidio.dataprivacystack.org/>（舊網址 microsoft.github.io/presidio 會轉到 data-privacy-stack.github.io/presidio/，再轉到此處）；支援實體表 <https://presidio.dataprivacystack.org/supported_entities/>；自訂辨識器教學 <https://presidio.dataprivacystack.org/analyzer/adding_recognizers/>；程式庫 <https://github.com/data-privacy-stack/presidio>｜**查證**：2026-12-02，四頁皆 `curl -sL` HTTP 200，`<title>` 依序為「Home - Presidio」「Supported entities - Presidio」「Tutorial - Presidio」「GitHub - data-privacy-stack/presidio: …」；程式庫的 docs/project_transition.md 說明已從 Microsoft 擁有轉為社群治理，仍採 MIT 授權
- **讀哪裡**：首頁的 Main features 與那段警告（自動偵測不保證找出所有敏感資訊）；Supported entities 的國別清單；自訂辨識器教學的「Supporting detection of new types of PII entities」與「Simple example」
- **學到什麼**：查證當天的 Supported entities 沒有台灣分區，身分證字號、統一編號這類台灣格式要自己寫 pattern recognizer；這正是 Ch 3「台灣格式 PII 遮罩腳本」要自己寫正規表示式的原因，也說明為什麼要有「貼上前檢查」這一關。Ch 3、Ch 10
- **前提知識**：Python 基礎、正規表示式

## 3b 去識別化與資料分級：台灣法規

### 個人資料保護法

- **作者／來源**：法務部全國法規資料庫（法規類別列在「個人資料保護委員會籌備處」之下）｜**年份**：修正日期民國 114 年 11 月 11 日｜**類型**：官方文件（法律）
- **網址**：<https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=I0050021>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「個人資料保護法-全國法規資料庫」；頁面標示「本法規部分或全部條文尚未生效，最後生效日期：未定」
- **讀哪裡**：第 2 條（「個人資料」定義，含「其他得以直接或間接方式識別該個人之資料」）、第 6 條（病歷、醫療、基因、性生活、健康檢查、犯罪前科等特種個資）、第 19 條與第 20 條（非公務機關蒐集、處理、利用要有特定目的，原則上在目的必要範圍內利用）、第 20-1 條（114 年增訂的非公務機關安全維護義務）。注意：114 年 11 月 11 日修正刪除了第 27 條、增訂第 20-1 條等條文，這批修正的施行日期由行政院定之；引用條號前先看頁面最上方的沿革說明
- **學到什麼**：「間接識別」也算個資，所以部門加職稱加時間的組合同樣要處理；Ch 3 去識別化、Ch 10 資料分級、Ch 24（原型分享時的資料）
- **前提知識**：無

### 個人資料保護法施行細則

- **作者／來源**：法務部全國法規資料庫｜**年份**：修正日期民國 105 年 3 月 2 日｜**類型**：官方文件（法規命令）
- **網址**：<https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=I0050022>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「個人資料保護法施行細則-全國法規資料庫」
- **讀哪裡**：第 17 條：本法所稱「無從識別特定當事人」，指個人資料以代碼、匿名、隱藏部分資料或其他方式，無從辨識該特定個人者
- **學到什麼**：法規層次的「去識別」判準是「無從辨識」，不是「把欄位遮掉」；Ch 3 判斷「去識別後可貼」時以此為標準、Ch 10
- **前提知識**：先讀上一條第 2 條

## 3c 去識別化與資料分級：Anthropic 的資料使用與保留

### Is my data used for model training?（消費者方案）

- **作者／來源**：Anthropic Privacy Center｜**年份**：2026（頁面日期 2026-03-16）｜**類型**：官方文件（隱私說明）
- **網址**：<https://privacy.claude.com/en/articles/10023580-is-my-data-used-for-model-training>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Is my data used for model training? | Anthropic Privacy Center」
- **讀哪裡**：開頭的適用範圍（Claude Free、Pro、Max，以及這些方案的帳號使用 Claude Code）、會用對話訓練的三種情況（使用者允許、被標記安全審查、主動加入測試計畫），以及「Incognito chats」「Feedback」兩段（按讚／倒讚會把整段對話存最多 5 年）
- **學到什麼**：用個人訂閱登入 Claude Code 跑本課的實驗，屬於消費者方案，是否用於訓練取決於隱私設定；Ch 0（帳號與方案）、Ch 3（貼上前要先知道資料會去哪裡）、Ch 10
- **前提知識**：無

### How long do you store my data?（消費者方案）

- **作者／來源**：Anthropic Privacy Center｜**年份**：2026（頁面日期 2026-07-01）｜**類型**：官方文件（隱私說明）
- **網址**：<https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-my-data>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「How long do you store my data? | Anthropic Privacy Center」
- **讀哪裡**：「Controlling Your Chats」（刪除後 30 天內從後端刪除）、「If You Allow Us to Use Your Data to Improve Claude」（去識別後在訓練管線保留最多 5 年）、「Usage Policy Violations」（輸入輸出最多 2 年、分類分數最多 7 年）、「Feedback Data」（5 年）
- **學到什麼**：Ch 10 資料分級表裡「送給模型的資料落在哪裡、留多久」一欄要怎麼填；Ch 3、Ch 22（執行紀錄要不要存原文）
- **前提知識**：無

### Is my data used for model training?（商業方案）

- **作者／來源**：Anthropic Privacy Center｜**年份**：2026（頁面日期 2026-08-18）｜**類型**：官方文件（隱私說明）
- **網址**：<https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Is my data used for model training? | Anthropic Privacy Center」
- **讀哪裡**：開頭兩段：商業產品（Claude for Work、Anthropic API、Claude Gov 等）的輸入輸出預設不用於訓練；明確回報意見或錯誤、或另外同意時例外；「Disabling Feedback」說明 Team／Enterprise 管理者可以關掉回饋按鈕
- **學到什麼**：和上面消費者方案那條對照，就是 Ch 10「這個功能能把什麼送給模型」要先問的問題：正式產品走 API（商業條款），PM 個人試做走訂閱（消費者條款），兩者規則不同；Ch 3、Ch 10、Ch 26（提案裡的資料承諾）
- **前提知識**：讀過上面兩條

### How long do you store my organization’s data?（商業方案）

- **作者／來源**：Anthropic Privacy Center｜**年份**：2026（頁面日期 2026-07-01）｜**類型**：官方文件（隱私說明）
- **網址**：<https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「How long do you store my organization’s data? | Anthropic Privacy Center」
- **讀哪裡**：「Standard Retention Timeframe」（API 的輸入輸出 30 天內刪除，以及 Files API、零資料保留協議、違反使用政策、法律要求四種例外）、「Covered Models」、「Usage Policy Violations」
- **學到什麼**：Ch 10 資料分級表與 Ch 27 試點計畫裡寫「資料保留」時引用的依據；Ch 33 上線後觀測要不要存原文也受它影響
- **前提知識**：無

## 4 問題定義、方案比較、優先排序

### Opportunity Solution Trees: Visualize Your Discovery to Stay Aligned and Drive Outcomes

- **作者／來源**：Teresa Torres，Product Talk｜**年份**：2023（2023-12-06 發布，頁面標示 2026-09-29 更新）｜**類型**：部落格（長篇指南）
- **網址**：<https://www.producttalk.org/opportunity-solution-trees/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>` 與題名相同
- **讀哪裡**：「Understanding the Opportunity Space」裡的「What’s the difference between an opportunity and a solution?」「How do you test to make sure your opportunity is not a solution in disguise?」；「Choosing a Target Opportunity」裡的「Why don’t you include effort when assessing opportunities?」；「Understanding Solutions」裡的「Why should you consider multiple solutions for the same target opportunity?」
- **學到什麼**：「偽裝成機會的解法」檢查法可直接用在 Ch 12 把解法句改寫成問題句；同一個機會至少比三個解法對應 Ch 13；評估機會時不看工作量，可以和 Ch 14 的 RICE 對照
- **前提知識**：無

### RICE: Simple prioritization for product managers

- **作者／來源**：Sean McBride，Intercom｜**年份**：2018（頁面 `datePublished` 2018-01-05，2025-01-03 更新）｜**類型**：部落格（公司官方部落格）
- **網址**：<https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers>（結尾斜線會被轉掉）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「RICE Prioritization Framework for Product Managers [+Examples]」，頁內 h1 為「RICE: Simple prioritization for product managers」，作者欄 Sean McBride
- **讀哪裡**：「RICE: Four factors for assessing priority」（Reach、Impact、Confidence、Effort 各附例子）、「How is a RICE score calculated?」、「How to use RICE scores effectively」
- **學到什麼**：RICE 的原始定義，以及 Confidence 這一項怎麼把「沒把握」折進分數；Ch 14 要拆的盲點（AI 功能的 Impact 與 Confidence 多半來自尚未驗證的假設）從這裡開始
- **前提知識**：無

### What is MoSCoW Prioritization?

- **作者／來源**：Agile Business Consortium（DSDM 方法論的維護組織）｜**年份**：2026（頁面 `datePublished` 2026-05-28）｜**類型**：官方文件（方法論官方說明）
- **網址**：<https://www.agilebusiness.org/resource/what-is-moscow-prioritization/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「What is MoSCoW Prioritization? - Agile Business Consortium」
- **讀哪裡**：「The MoSCoW Rules」四類定義（Must／Should／Could／Won’t Have this time）、「MoSCoW Relating to a Specific Timeframe」、「Ensuring Effective Prioritisation」底下的「Balancing the Priorities」（DSDM 建議 Must Have 的工作量通常不超過 60%）
- **學到什麼**：MoSCoW 要綁定時間範圍才有意義，Must 比例過高等於沒有排序；Ch 14、Ch 16（PRD 的範圍）、Ch 27（試點範圍）
- **前提知識**：無

### 魅力的品質と当り前品質

- **作者／來源**：狩野紀昭、瀬楽信彦、高橋文夫、辻新一，《品質》（日本品質管理學會）14 卷 2 號 147–156 頁｜**年份**：1984（1984-04-15）｜**類型**：論文（日文，Kano 模型原始論文）
- **網址**：<https://www.jstage.jst.go.jp/article/quality/14/2/14_KJ00002952366/_article/-char/ja/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「魅力的品質と当り前品質」，J-STAGE 書誌頁列出作者、卷期頁與 DOI 10.20684/quality.14.2_147；全文 PDF 標示需認證
- **讀哪裡**：書誌頁確認出處即可；讀不到全文時改讀下一條的英文轉述
- **學到什麼**：Kano 模型的原始出處與「魅力品質」「當然品質」兩個原始用語；Ch 14 寫 Kano 時引用這篇作為出處
- **前提知識**：日文閱讀能力（讀全文時）

### The Complete Guide to the Kano Model

- **作者／來源**：Daniel Zacarias，Folding Burritos｜**年份**：2015（2015-06-05 發布，2022-09-29 更新）｜**類型**：部落格（具名作者的完整教學）
- **網址**：<https://foldingburritos.com/blog/kano-model/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「The Complete Guide to the Kano Model | Folding Burritos」
- **讀哪裡**：「The Four Categories of Features」、「The Natural Decay of Delight」、「The Question Pair that Uncovers Customer Perceptions」與「Evaluation table」、「Step 3: Analyze the Results」的 Discrete／Continuous Analysis
- **學到什麼**：Kano 問卷要用正反兩題成對問；「驚喜會隨時間退化成基本要求」可用來討論 AI 功能新鮮感消退後的評價；Ch 14、Ch 15
- **前提知識**：無

## 5 驗證與實驗

### Testing Business Ideas: A Field Guide for Rapid Experimentation

- **作者／來源**：David J. Bland、Alexander Osterwalder，Wiley（Strategyzer 系列）｜**年份**：2019｜**類型**：書（368 頁）
- **網址**：<https://www.wiley.com/en-us/Testing+Business+Ideas%3A+A+Field+Guide+for+Rapid+Experimentation-p-9781119551447>；目錄 PDF <https://media.wiley.com/product_data/excerpt/47/11195514/1119551447-10.pdf>｜**查證**：2026-12-02，Wiley 頁 HTTP 200，`<title>`「Testing Business Ideas: A Field Guide for Rapid Experimentation | Wiley」，記載 November 2019、368 pages；2026-12-03 重跑時同一網址轉址到 <https://www.wiley.com/en-us/shop/general-introductory-business-management/testing-business-ideas-a-field-guide-for-rapid-experimentation-p-9781119551447>（HTTP 200，標題相同）；目錄 PDF HTTP 200
- **讀哪裡**：第 2 部 Test 的 Hypothesize（第 27 頁）、Experiment（第 41 頁）、Learn（第 49 頁）、Decide（第 59 頁）；第 3 部 Experiments 的 Select an Experiment（第 91 頁）；第 4 部的 Avoid Experiment Pitfalls（第 313 頁）
- **學到什麼**：先寫假設、再挑最便宜的實驗、事先定好怎麼判讀與決策；Ch 15 最小驗證計畫與停損線、Ch 11、Ch 26（提案裡的驗證證據）
- **前提知識**：無；聽過 Business Model Canvas 更好

### Assumption Testing: Everything You Need to Know to Get Started

- **作者／來源**：Teresa Torres，Product Talk｜**年份**：2023（2023-10-18 發布，頁面標示 2026-09-30 更新）｜**類型**：部落格（長篇指南）
- **網址**：<https://www.producttalk.org/assumption-testing/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>` 與題名相同
- **讀哪裡**：「What are the types of assumptions that product teams tend to make?」「How do you identify the riskiest assumptions?」「Are assumption tests the same as experiments?」「How do you evaluate the results of your assumption tests?」「What do you do if an assumption test fails?」
- **學到什麼**：把一個解法拆成多個假設、只測最危險的那個；Ch 15、Ch 11、練習 B
- **前提知識**：無

### Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing

- **作者／來源**：Ron Kohavi、Diane Tang、Ya Xu，Cambridge University Press｜**年份**：2020｜**類型**：書
- **網址**：<https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59>；作者的書籍網站 <https://experimentguide.com/>｜**查證**：2026-12-02，Cambridge Core 頁 HTTP 200，`<title>`「Trustworthy Online Controlled Experiments」，記載 2020 年出版與完整目錄（分兩頁）；experimentguide.com HTTP 200
- **讀哪裡**：第 1 章 Introduction and Motivation、第 3 章 Twyman’s Law and Experimentation Trustworthiness、第 6 章 Organizational Metrics、第 7 章 Metrics for Experimentation and the Overall Evaluation Criterion、第 13 章 Instrumentation、第 15 章 Ramping Experiment Exposure: Trading Off Speed, Quality, and Risk、第 17 章 The Statistics behind Online Controlled Experiments、第 21 章 Sample Ratio Mismatch and Other Trust-Related Guardrail Metrics
- **學到什麼**：第 6–7 章的目標指標、驅動指標、護欄指標對應 Ch 18 指標字典；第 13 章對應 Ch 19 事件規格；第 15 章對應 Ch 27 試點的放量；第 17、21 章對應 Ch 32、Ch 33；第 3 章「結果好得不像真的就先懷疑」適用所有評測數字
- **前提知識**：機率與信賴區間的基本概念（第 9 節）

### Feature Toggles (aka Feature Flags)

- **作者／來源**：Pete Hodgson，刊於 martinfowler.com｜**年份**：2016（2016-02-08 完整刊出，2017-10-09 最後一次修訂）｜**類型**：部落格（業界長文）
- **網址**：<https://martinfowler.com/articles/feature-toggles.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Feature Toggles (aka Feature Flags)」，頁內作者欄 Pete Hodgson，文末「Significant Revisions」列出修訂日期
- **讀哪裡**：「A Toggling Tale」裡的 Canary releasing 與 A/B testing；「Categories of toggles」四類（Release／Experiment／Ops／Permissioning Toggles）；「Managing the carrying cost of Feature Toggles」
- **學到什麼**：試點與灰度上線靠什麼機制實作、為什麼開關用完要拆；Ch 25 工程交付、Ch 27 試點計畫、Ch 33 上線門檻與回滾
- **前提知識**：寫過程式、知道設定檔與部署的概念

## 6a PRD 與規格：從新聞稿往回寫

### Working Backwards: Insights, Stories, and Secrets from Inside Amazon

- **作者／來源**：Colin Bryar、Bill Carr，St. Martin’s Press｜**年份**：2021（2021-02-09）｜**類型**：書（304 頁）
- **網址**：<https://workingbackwards.com/buy-working-backwards-the-book/>（作者網站的書籍頁）；書目見 <https://books.google.com.tw/books?vid=ISBN9781250267597&redir_esc=y>｜**查證**：2026-12-02，作者書籍頁 HTTP 200，`<title>`「Buy the Book - Working Backwards」；Google 圖書頁 HTTP 200，記載 St. Martin's Publishing Group、2021-02-09、304 頁；Amazon 商品頁 HTTP 200、出版日相同；出版社 Macmillan 的頁面對 curl 回 403（Cloudflare）
- **讀哪裡**：講 PR/FAQ（Working Backwards 流程）與六頁敘事文件（narratives）的部分。本清單拿不到目錄，章名以書為準；作者網站把這兩個主題各列為一項（Working Backwards PR/FAQ Process、Narratives & Decision Making），PR/FAQ 的完整寫法見下一條
- **學到什麼**：用寫給顧客看的新聞稿逼自己先講清楚問題與好處，再往回推需求；Ch 6 一頁需求、Ch 16 PRD、Ch 26 一頁商業提案、Ch 34 案例
- **前提知識**：無

### Working Backwards PR/FAQ Instructions & Template

- **作者／來源**：Colin Bryar、Bill Carr（作者網站，頁面說明這套流程就是他們書名的由來）｜**年份**：持續更新（頁面無日期）｜**類型**：官方文件（作者提供的範本與說明）
- **網址**：<https://workingbackwards.com/resources/working-backwards-pr-faq/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Working Backwards PR/FAQ Instructions & Template - Working Backwards」
- **讀哪裡**：「Press Release Components」（Heading、Subheading、Summary、Problem、Solution、Quotes & Getting Started 各段寫法）、「The FAQ」、「The PR/FAQ Review/Meeting」、「Appendix 1: Watch Outs & Common Mistakes」（含 Great product, Wrong Problem、Customer Backwards, Not Skills Forward）、「Appendix 2: Standard Frequently Asked Questions」
- **學到什麼**：Problem 段要用顧客的角度寫、Solution 段要寫出和現有做法的差異；Appendix 2 的標準問題可以拿來當 Ch 20 冷讀的提問清單；Ch 6、Ch 16、Ch 20、Ch 26
- **前提知識**：無

### Working Backwards（All Things Distributed）

- **作者／來源**：Werner Vogels（Amazon CTO），All Things Distributed｜**年份**：2006（2006-11-01）｜**類型**：部落格（一手經驗）
- **網址**：<https://www.allthingsdistributed.com/2006/11/working_backwards.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Working Backwards | All Things Distributed」，頁面標示 579 words
- **讀哪裡**：全文；重點是四步：Start by writing the Press Release、Write a Frequently Asked Questions document、Define the customer experience、Write the User Manual
- **學到什麼**：Amazon CTO 本人在 2006 年寫的一手描述，比書短很多，適合在 Ch 6 開頭當直覺；Ch 16、Ch 23（先畫出顧客經驗再做原型）
- **前提知識**：無

## 6b PRD 與規格：用例子寫規格

### Specification by Example: How Successful Teams Deliver the Right Software

- **作者／來源**：Gojko Adzic，Manning｜**年份**：2011（2011-06）｜**類型**：書（296 頁）
- **網址**：<https://www.manning.com/books/specification-by-example>；試讀章（含 Brief Contents）<https://manning-content.s3.amazonaws.com/download/0/e31349c-e7f9-457d-834d-3a29e71e9136/adzic_ch01.pdf>；作者書籍頁 <https://gojko.net/books/specification-by-example/>｜**查證**：2026-12-02，Manning 頁 HTTP 200，`<title>`「Specification by Example - Gojko Adzic | Manning」，記載 June 2011、296 pages；試讀 PDF HTTP 200；作者頁 HTTP 200，記載出版日 2011-06-06 並列出繁體中文版《團隊如何交付正確的軟體》
- **讀哪裡**：第 2 章 Key process patterns、第 3 章 Living documentation、第 5 章 Deriving scope from goals、第 6 章 Specifying collaboratively、第 7 章 Illustrating using examples、第 8 章 Refining the specification（章名取自試讀 PDF 的 Brief Contents）
- **學到什麼**：用具體例子而不是抽象描述寫規格、從目標推範圍；第 7、8 章是 Ch 17 驗收情境與 Ch 30 測試題的寫法基礎，第 3 章對應 Ch 22、Ch 25 的「文件要能被執行驗證」
- **前提知識**：知道什麼是驗收測試

### Reference（Gherkin）

- **作者／來源**：Cucumber 官方文件｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://cucumber.io/docs/gherkin/reference/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Reference | Cucumber」，內文為 Gherkin 語法參考
- **讀哪裡**：Feature、Rule、Scenario（Example）、Given／When／Then、Background、Scenario Outline 與 Examples 的語法說明
- **學到什麼**：Ch 17 把 AI 功能的驗收情境寫成 Given／When／Then；可斷言的不變條件（例如「不得提案衝突時段」）適合寫成 Scenario Outline 加例子表；Ch 25 交付給工程
- **前提知識**：無；讀過本 repo 的 ai_bdd 課程更好

### Introducing BDD

- **作者／來源**：Dan North｜**年份**：2006（2006-09-20）｜**類型**：部落格（Dan North 介紹 BDD 的文章）
- **網址**：<https://dannorth.net/blog/introducing-bdd/>（舊網址 dannorth.net/introducing-bdd/ 會轉到這裡）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Introducing BDD | Dan North & Associates Limited」
- **讀哪裡**：「Requirements are behaviour, too」「BDD provides a “ubiquitous language” for analysis」「Acceptance criteria should be executable」三段
- **學到什麼**：文中提出 given-when-then 範本（Given some initial context…），以及「驗收標準要能執行」的論證；Ch 17、Ch 29（判準要能被腳本或人逐條檢查）
- **前提知識**：寫過單元測試更好讀

## 6c PRD 與規格：版本與決策紀錄

### Semantic Versioning 2.0.0

- **作者／來源**：Tom Preston-Werner（semver.org）｜**年份**：持續更新（規格版本 2.0.0）｜**類型**：官方文件（規格）
- **網址**：<https://semver.org/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Semantic Versioning 2.0.0 | Semantic Versioning」
- **讀哪裡**：「Summary」（MAJOR.MINOR.PATCH 各在什麼情況下遞增）、「Semantic Versioning Specification (SemVer)」、FAQ 的「How should I deal with revisions in the 0.y.z initial development phase?」
- **學到什麼**：skill 與 prompt 的版本號怎麼定：改輸出格式算 MAJOR、加功能不破壞舊用法算 MINOR；Ch 22 執行紀錄與版本管理、練習 C
- **前提知識**：無

### Keep a Changelog 1.1.0

- **作者／來源**：Olivier Lacan 建立並維護的社群慣例（keepachangelog.com）｜**年份**：持續更新（版本 1.1.0）｜**類型**：官方文件（社群慣例）
- **網址**：<https://keepachangelog.com/en/1.1.0/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Keep a Changelog」
- **讀哪裡**：「How do I make a good changelog?」底下的「Guiding Principles」與「Types of changes」，以及「Can changelogs be bad?」
- **學到什麼**：變更紀錄是寫給人看的，不是把 git log 倒進去；Ch 22 每次改 skill 或 prompt 留一段變更說明、Ch 25 交付文件附變更紀錄
- **前提知識**：無

### Documenting Architecture Decisions

- **作者／來源**：Michael Nygard，Cognitect 部落格｜**年份**：2011（2011-11-15）｜**類型**：部落格（介紹架構決策紀錄 ADR 的文章）
- **網址**：<https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Documenting Architecture Decisions」
- **讀哪裡**：全文；重點是決策紀錄的四欄：Context、Decision、Status、Consequences，以及文末的 Experience Report
- **學到什麼**：Ch 11 的 go／有條件 go／no-go、Ch 14 的排序取捨、Ch 25 的技術決策，都可以用同一個四欄格式留下理由；Ch 33 上線決策
- **前提知識**：無

## 7a 指標與事件：指標

### Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications

- **作者／來源**：Kerry Rodden、Hilary Hutchinson、Xin Fu（Google），CHI 2010 論文集 2395–2398 頁｜**年份**：2010｜**類型**：論文（HEART 框架原始論文）
- **網址**：<https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>` 與題名相同，頁面附摘要與 PDF 連結；Crossref 書目（DOI 10.1145/1753326.1753687）相符；ACM 數位圖書館頁對 curl 回 403
- **讀哪裡**：摘要與全文（4 頁）；摘要說明兩件事：HEART 這組以使用者為中心的指標，以及「把產品目標對應到指標」的流程
- **學到什麼**：先寫目標、再找訊號、最後才定指標的順序，正是 Ch 18 指標字典每一列的寫法；Ch 33 上線後觀測、Ch 38
- **前提知識**：無

### North Star Playbook

- **作者／來源**：Amplitude（共同作者之一為 John Cutler）｜**年份**：2024（頁面 `datePublished` 2024-06-24）｜**類型**：官方文件（電子書）
- **網址**：<https://amplitude.com/books/north-star>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「North Star Playbook - Amplitude | Amplitude」
- **讀哪裡**：「Why should you read this playbook?」列出的學習目標：北極星框架的要素、怎麼定義與命名北極星指標和輸入指標（inputs）、什麼時候該換北極星指標
- **學到什麼**：北極星指標與輸入指標的分層，對應 Ch 18 指標字典的北極星、AI 品質訊號、護欄三層；Ch 26、Ch 33
- **前提知識**：無

### Categorizing Variants of Goodhart's Law

- **作者／來源**：David Manheim、Scott Garrabrant，arXiv:1803.04585｜**年份**：2018（v4 為 2019-02-24）｜**類型**：論文（預印本）
- **網址**：<https://arxiv.org/abs/1803.04585>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「[1803.04585] Categorizing Variants of Goodhart's Law」；PDF 同樣可下載
- **讀哪裡**：第 1 頁腳註 1（Goodhart 原始說法「any observed statistical regularity will tend to collapse once pressure is placed upon it for control purposes」，以及 Campbell’s law 等相關說法）與四種類型：Regressional、Extremal、Causal、Adversarial Goodhart
- **學到什麼**：指標被當成目標後失效的四種機制；Ch 18 指標字典「可能被灌水的方式」一欄、Ch 31 AI 評審被針對性迎合、Ch 33 上線門檻
- **前提知識**：無

### ‘Improving ratings’: audit in the British University system

- **作者／來源**：Marilyn Strathern，European Review 5(3): 305–321｜**年份**：1997（1997-07）｜**類型**：論文
- **網址**：<https://www.cambridge.org/core/journals/european-review/article/abs/improving-ratings-audit-in-the-british-university-system/FC2EE640C0C44E3DB87C29FB666E9AAB>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「‘Improving ratings’: audit in the British University system | European Review | Cambridge Core」；全文需購買或訂閱，本清單只讀到摘要
- **讀哪裡**：摘要：評鑑程序本身會產生一套期待與技術，「audit does more than monitor」。通行的「When a measure becomes a target, it ceases to be a good measure」這句就出自這篇（文中轉述 Keith Hoskin 對 Goodhart 定律的表述；本清單以英文維基百科 Goodhart's law 條目交叉核對，未讀到全文）
- **學到什麼**：Goodhart 定律通俗版的出處，Ch 18、Ch 33 引用那句話時要寫對出處
- **前提知識**：無

## 7b 指標與事件：事件與追蹤計畫

### Data Collection Best Practices（Segment）

- **作者／來源**：Twilio Segment 官方文件｜**年份**：持續更新（頁面標示 2026-03-25 修改）｜**類型**：官方文件
- **網址**：<https://www.twilio.com/docs/segment/protocols/tracking-plan/best-practices>（舊網址 segment.com/docs/protocols/tracking-plan/best-practices/ 會轉到這裡）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Data Collection Best Practices | Twilio」
- **讀哪裡**：「Formalize your naming and collection standards」「Create a Tracking Plan」「Define your Track events」「Define your Track event properties」
- **學到什麼**：先定業務目標再定事件、命名規範要統一；Ch 19 事件規格的命名與必帶屬性
- **前提知識**：無

### Spec: Track（Segment）

- **作者／來源**：Twilio Segment 官方文件｜**年份**：持續更新（頁面標示 2026-03-25 修改）｜**類型**：官方文件
- **網址**：<https://www.twilio.com/docs/segment/connections/spec/track>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Spec: Track | Twilio」
- **讀哪裡**：「Event」底下的「Segment recommends event names built from a noun and past-tense verb」，以及「Properties」「Context」
- **學到什麼**：事件名稱用「名詞＋過去式動詞」（例如 Booking Proposed）、哪些資訊放屬性、哪些放 context；Ch 19 事件規格、Ch 38 讀懂事件資料
- **前提知識**：無

### Protocols Tracking Plan（Segment）

- **作者／來源**：Twilio Segment 官方文件｜**年份**：持續更新（頁面標示 2026-03-25 修改）｜**類型**：官方文件
- **網址**：<https://www.twilio.com/docs/segment/protocols/tracking-plan/create>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Protocols Tracking Plan | Twilio」
- **讀哪裡**：「Edit underlying JSON Schema」與「Track event JSON schema」、「Tracking Plan Event Versioning」
- **學到什麼**：追蹤計畫可以寫成 JSON Schema 讓機器驗證、事件也要有版本；對應 Ch 19「腳本檢查指標算得出來」與事件必帶 prompt／skill 版本的要求、Ch 22
- **前提知識**：看得懂 JSON Schema（本課 `schema/booking.schema.json` 就是一例）

## 8a LLM 產品評測：流程與錯誤分析

### Your AI Product Needs Evals

- **作者／來源**：Hamel Husain，個人部落格｜**年份**：2024（2024-03-29）｜**類型**：部落格
- **網址**：<https://hamel.dev/blog/posts/evals/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Your AI Product Needs Evals – Hamel’s Blog」
- **讀哪裡**：「Case Study: Lucy, A Real Estate AI Assistant」、「The Types Of Evaluation」的三層（Level 1: Unit Tests、Level 2: Human & Model Eval、Level 3: A/B Testing），特別是「Looking At Your Traces」與「How much data should you look at?」
- **學到什麼**：評測分三層、先讀 trace 再寫評分器；Level 1 的斷言式測試對應 `scripts/grade.py` 的確定性檢查、Level 2 對應 Ch 31 的 AI 評審；Ch 8、Ch 28、Ch 30
- **前提知識**：知道 prompt 與模型呼叫是什麼

### A Field Guide to Rapidly Improving AI Products

- **作者／來源**：Hamel Husain，個人部落格｜**年份**：2025（2025-03-24）｜**類型**：部落格
- **網址**：<https://hamel.dev/blog/posts/field-guide/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「A Field Guide to Rapidly Improving AI Products – Hamel’s Blog」
- **讀哪裡**：「1. The Most Common Mistake: Skipping Error Analysis」（含 Bottom-Up vs. Top-Down Analysis）、「2. The Most Important AI Investment: A Simple Data Viewer」、「4. Bootstrapping Your AI With Synthetic Data Is Effective」、「5. Maintaining Trust In Evals Is Critical」、「6. Your AI Roadmap Should Count Experiments, Not Features」
- **學到什麼**：錯誤分析先由下而上讀資料再歸類，對應 Ch 28 與 Ch 29；第 4 節是 Ch 2 合成請求的依據；第 5 節的 binary 判斷與對齊人工標註對應 Ch 29、Ch 31；第 6 節可用在 Ch 35 的 30 天計畫
- **前提知識**：讀過上一條更好

### An LLM-as-Judge Won't Save The Product—Fixing Your Process Will

- **作者／來源**：Eugene Yan（Ziyou Yan），個人部落格｜**年份**：2025（2025-04-20）｜**類型**：部落格
- **網址**：<https://eugeneyan.com/writing/eval-process>（結尾斜線會被轉掉）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「An LLM-as-Judge Won't Save The Product—Fixing Your Process Will · eugeneyan」
- **讀哪裡**：全文（約 5 分鐘）：評測是科學方法的循環（看資料、標註、提出假設、做實驗、量測）、eval-driven development，以及「有了自動評審仍需要人定期抽樣標註」
- **學到什麼**：標註資料時盡量讓通過與失敗各半；「先寫評測再改系統」對應 Ch 30 先建測試集、Ch 32 再比較版本；Ch 28、Ch 31
- **前提知識**：無

### Task-Specific LLM Evals that Do & Don't Work

- **作者／來源**：Eugene Yan，個人部落格｜**年份**：2024（2024-03-31）｜**類型**：部落格
- **網址**：<https://eugeneyan.com/writing/evals>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Task-Specific LLM Evals that Do & Don't Work · eugeneyan」
- **讀哪裡**：「Classification/Extraction: ROC, PR, class distributions」、「Nonetheless, we still need human evaluation」、「Calibrate your evaluation bar to the level of risk」
- **學到什麼**：「一句話訂會議室」輸出是結構化 JSON，屬於分類／抽取類任務，可以用精確度、召回率這類確定性指標；門檻高低依風險決定，對應 Ch 29 判準與 Ch 33 上線門檻
- **前提知識**：知道 precision、recall 的定義

### Define success criteria and build evaluations

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/test-and-evaluate/develop-tests>（舊的兩頁 define-success 與 develop-tests 都轉到這一頁）｜**查證**：2026-12-02，兩個舊網址 `curl -sL` 都是 HTTP 200 並落在同一個最後網址，`<title>`「Define success criteria and build evaluations - Claude Platform Docs」；加 `.md` 可取得 Markdown 版
- **讀哪裡**：「Define your success criteria」（Specific、Measurable、Achievable、Relevant 四原則）與「Common success criteria」、「Build evaluations」底下的「Eval design principles」（Be task-specific、Automate when possible、Prioritize volume over quality）、「Grade your evaluations」（依最快、最可靠、最可擴充挑方法：程式判定優先，人工評分盡量避免，LLM 評分要先驗證可靠度）與「Tips for LLM-based grading」
- **學到什麼**：Ch 8 事先寫 go／no-go 門檻、Ch 16 PRD 的品質門檻都照四原則寫；「程式判定優先」對應本課 `scripts/grade.py` 的確定性評分；「題數優先於品質」和 Ch 30 只做 50 題、每題附人工 gold 的做法互相拉扯，值得在 Ch 30 討論；Ch 29、Ch 31
- **前提知識**：無

## 8b LLM 產品評測：AI 評審與校準

### Using LLM-as-a-Judge For Evaluation: A Complete Guide（原題 Creating a LLM-as-a-Judge That Drives Business Results）

- **作者／來源**：Hamel Husain，個人部落格｜**年份**：2024（2024-10-29 發布，2026-09-01 更新並改題）｜**類型**：部落格
- **網址**：<https://hamel.dev/blog/posts/llm-judge/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Using LLM-as-a-Judge For Evaluation: A Complete Guide – Hamel’s Blog」；同一網址在 Wayback Machine 2024-11-06 的快照 <http://web.archive.org/web/20241106005738/https://hamel.dev/blog/posts/llm-judge/>（HTTP 200）標題為「Creating a LLM-as-a-Judge That Drives Business Results」，確認是同一篇改了題名
- **讀哪裡**：「Step 2: Create a Dataset」（Dimensions for Structuring Your Dataset：features、scenarios、personas）、「Step 3: Direct The Domain Expert to Make Pass/Fail Judgments with Critiques」、「Step 5: Build Your LLM as A Judge, Iteratively」、FAQ 的「How do you validate an LLM judge against human labels?」
- **學到什麼**：先由領域專家做通過／不通過判斷並寫理由，再讓 AI 評審去對齊；Step 2 的三個維度對應 Ch 30 測試集的分層、Step 3 對應 Ch 29 判準、Step 5 與 FAQ 對應 Ch 31 校準
- **前提知識**：讀過 8a 節的前兩條

### Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences

- **作者／來源**：Shreya Shankar、J.D. Zamfirescu-Pereira、Björn Hartmann、Aditya G. Parameswaran、Ian Arawjo，UIST 2024｜**年份**：2024（arXiv v1 2024-04-18）｜**類型**：論文
- **網址**：<https://arxiv.org/abs/2404.12272>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「[2404.12272] Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences」；Crossref 書目（DOI 10.1145/3654777.3676450，UIST ’24 第 1–14 頁）相符；ACM 頁對 curl 回 403
- **讀哪裡**：第 1 節 Introduction 提出的 criteria drift、第 7.3 節 Alignment is Iterative, Criteria- and Implementation-specific、第 8.1 節 Implications of Criteria Drift for LLM Evaluation Assistants
- **學到什麼**：人要先看過輸出才知道判準是什麼，判準會在標註過程中改變；所以 Ch 29 的判準要允許修訂並記錄版本，Ch 31 校準要用標過的資料反覆對；Ch 28
- **前提知識**：讀過上一條

### Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena

- **作者／來源**：Lianmin Zheng 等（UC Berkeley 等），NeurIPS 2023 Datasets and Benchmarks Track｜**年份**：2023（arXiv v4 2023-12-24）｜**類型**：論文
- **網址**：<https://arxiv.org/abs/2306.05685>；NeurIPS 論文集頁 <https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html>｜**查證**：2026-12-02，兩頁皆 `curl -sL` HTTP 200，`<title>` 含題名
- **讀哪裡**：第 3.3 節 Limitations of LLM-as-a-Judge（Position bias、Verbosity bias、Self-enhancement bias、Limited capability in grading math and reasoning questions）、第 3.4 節 Addressing limitations、第 4.2 節 High agreement between GPT-4 and humans
- **學到什麼**：AI 評審的四種已知偏誤與對策（例如交換順序重評）；Ch 31 校準時要檢查的偏誤清單、Ch 32 兩版本兩兩比較時的位置偏誤
- **前提知識**：無

### Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge)

- **作者／來源**：Eugene Yan，個人部落格｜**年份**：2024（2024-08-18）｜**類型**：部落格（文獻整理）
- **網址**：<https://eugeneyan.com/writing/llm-evaluators>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge) · eugeneyan」
- **讀哪裡**：「Key considerations before adopting an LLM-evaluator」、「Aligning LLM-evaluators to our criteria」、「Critiques against and support for LLM-evaluators」
- **學到什麼**：用哪些指標衡量 AI 評審和人的一致程度、什麼情況下不該用 AI 評審；Ch 31、Ch 29
- **前提知識**：知道 precision、recall、Cohen’s kappa 更好讀

## 8c LLM 產品評測：數字的誤差與整體框架

### Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations

- **作者／來源**：Evan Miller（Anthropic），arXiv:2411.00640｜**年份**：2024（v1 2024-11-01）｜**類型**：論文（預印本）
- **網址**：<https://arxiv.org/abs/2411.00640>；Anthropic 的白話版 <https://www.anthropic.com/research/statistical-approach-to-model-evals>（2024-11-19）｜**查證**：2026-12-02，兩頁皆 `curl -sL` HTTP 200，`<title>` 依序為「[2411.00640] Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations」「A statistical approach to model evaluations \ Anthropic」
- **讀哪裡**：第 2 節 Analysis framework（2.1 Independent questions、2.2 Clustered questions）、第 3.1 節 Resampling、第 4.2 節 Paired analysis、第 5 節 Power analysis；白話版的五條建議
- **學到什麼**：通過率要附標準誤；同一題重跑多次可以降低變異（本課不調 temperature，正好用重跑）；兩版本比較要用配對差、事先估好題數夠不夠；Ch 30 題數、Ch 32 逐題比較、Ch 33 門檻
- **前提知識**：標準誤與信賴區間（第 9 節）

### AI Engineering: Building Applications with Foundation Models

- **作者／來源**：Chip Huyen，O'Reilly｜**年份**：2025｜**類型**：書
- **網址**：<https://github.com/chiphuyen/aie-book>（作者為這本書開的資源庫）；目錄 <https://raw.githubusercontent.com/chiphuyen/aie-book/main/ToC.md>｜**查證**：2026-12-02，資源庫 HTTP 200，`<title>`「GitHub - chiphuyen/aie-book: …」；ToC.md HTTP 200；O'Reilly 商品頁的 GET 回 403（Access Denied），沒有用它查證
- **讀哪裡**：第 1 章的 Planning AI Applications（Use Case Evaluation，第 28–29 頁）、第 3 章的 AI as a Judge（第 136 頁起）與 Ranking Models with Comparative Evaluation（第 148 頁）、第 4 章的 Cost and Latency（第 177 頁）與 Design Your Evaluation Pipeline（第 200 頁起，三步）、第 10 章的 User Feedback（第 474 頁）
- **學到什麼**：一本書串起評測方法；第 1 章對應 Ch 7、Ch 11，第 3 章對應 Ch 31、Ch 32，第 4 章對應 Ch 9 成本與 Ch 29–30，第 10 章對應 Ch 24、Ch 33。資源庫說明本書有繁體中文版
- **前提知識**：知道 LLM 的基本用法；書裡程式碼很少

## 9a 統計基礎：比例的區間估計

### Interval Estimation for a Binomial Proportion

- **作者／來源**：Lawrence D. Brown、T. Tony Cai、Anirban DasGupta，Statistical Science 16(2): 101–133｜**年份**：2001｜**類型**：論文（附討論）
- **網址**：<https://doi.org/10.1214/ss/1009213286>（轉址到 projecteuclid.org）｜**查證**：2026-12-02，Project Euclid 對 `curl -sL` 回 HTTP 200 但內容是 Incapsula 挑戰頁、沒有標題；改以 Crossref REST API <https://api.crossref.org/works/10.1214/ss/1009213286>（HTTP 200）核對題名、作者、年份、卷期頁，並讀到 Crossref 收錄的摘要。沒讀到出版社頁與全文。Wilson 區間的原始論文 Wilson（1927）JASA 22(158): 209–212 同樣只以 Crossref 核對（JSTOR 與 Taylor & Francis 對 curl 擋掉）
- **讀哪裡**：摘要：教科書常用的 Wald 區間覆蓋率表現混亂，而且比一般認為的更持久；作者比較多種替代區間後，建議 n 小時用 Wilson 區間或等尾 Jeffreys 區間，n 大時用 Agresti–Coull 區間。全文節名以原文為準；statsmodels 的 `proportion_confint` 文件把這篇列為參考文獻（見下一條）
- **學到什麼**：50 題測試集、20 筆成本樣本這種小樣本，通過率的區間要用 Wilson；Ch 9 成功率、Ch 30、Ch 31、Ch 33 上線門檻
- **前提知識**：二項分布、信賴區間的定義

### statsmodels.stats.proportion.proportion_confint

- **作者／來源**：statsmodels 官方文件｜**年份**：持續更新（stable 版）｜**類型**：官方文件（程式庫）
- **網址**：<https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.proportion_confint.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「statsmodels.stats.proportion.proportion_confint — statsmodels …」
- **讀哪裡**：參數 `method`（預設 `"normal"`，可選 `"wilson"` 等）與 Notes 段；References 列出 Brown、Cai、DasGupta（2001）
- **學到什麼**：預設方法不是 Wilson，要自己指定 `method="wilson"`；可以拿來交叉檢查本課腳本自己寫的 Wilson 公式；Ch 9、Ch 30、Ch 33
- **前提知識**：Python 基礎

## 9b 統計基礎：bootstrap

### Introduction to Modern Statistics（2e），Chapter 12: Confidence intervals with bootstrapping

- **作者／來源**：Mine Çetinkaya-Rundel、Johanna Hardin，OpenIntro｜**年份**：2024（第 2 版；網站版本日期 2026-03-31）｜**類型**：書（免費線上教科書，CC BY-SA 3.0）
- **網址**：<https://openintro-ims.netlify.app/foundations-bootstrapping.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Introduction to Modern Statistics (2e) - 12 Confidence intervals with bootstrapping」
- **讀哪裡**：12.1 Medical consultant case study、12.3 Confidence intervals（12.3.2 Bootstrap confidence interval）、12.4 Chapter review
- **學到什麼**：用重抽樣估計區間的直覺，不用公式；Ch 32 兩版本差異的區間、Ch 38 產品數據的區間
- **前提知識**：平均數、比例

### An Introduction to the Bootstrap

- **作者／來源**：Bradley Efron、Robert J. Tibshirani，Chapman & Hall（現由 Routledge／CRC 發行）｜**年份**：1993（Open Library 記為 1993；Routledge 頁標示 Copyright 1994）｜**類型**：書（456 頁）
- **網址**：<https://www.routledge.com/An-Introduction-to-the-Bootstrap/Efron-Tibshirani/p/book/9780412042317>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「An Introduction to the Bootstrap - 1st Edition - …」，頁面列出完整目錄
- **讀哪裡**：The Bootstrap Estimate of Standard Error、Confidence Intervals Based on Bootstrap Percentiles、Better Bootstrap Confidence Intervals、Hypothesis Testing with the Bootstrap 四章（章名取自 Routledge 頁的目錄）
- **學到什麼**：bootstrap 發明者寫的教科書，percentile 區間與 BCa 等改良區間的來源；Ch 32、Ch 38 想深入時讀
- **前提知識**：讀過上一條

### scipy.stats.bootstrap

- **作者／來源**：SciPy 官方文件｜**年份**：持續更新（查證時為 v1.18.0）｜**類型**：官方文件（程式庫）
- **網址**：<https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「bootstrap — SciPy v1.18.0 Manual」
- **讀哪裡**：函式簽名（`n_resamples=9999`、`paired=False`、`method='BCa'`）、說明 percentile、basic、BCa 三種方法差異的段落、`paired` 參數的說明
- **學到什麼**：同一批題目上的兩版本比較要設 `paired=True`；Ch 32、Ch 38
- **前提知識**：Python、NumPy 基礎

## 9c 統計基礎：同一批題目上的兩版本比較

### Note on the sampling error of the difference between correlated proportions or percentages

- **作者／來源**：Quinn McNemar，Psychometrika 12(2): 153–157｜**年份**：1947｜**類型**：論文（McNemar 檢定原始論文）
- **網址**：<https://link.springer.com/article/10.1007/BF02295996>｜**查證**：2026-12-02，`curl -sL`（curl 預設 UA；瀏覽器 UA 拿到挑戰頁）HTTP 200，`<title>`「Note on the sampling error of the difference between correlated proportions or percentages | Psychometrika」；NCBI E-utilities 的 PubMed 書目（PMID 20254758）相符；全文需訂閱
- **讀哪裡**：摘要：提出兩個公式判斷相關比例之差是否顯著，並指出其中一個的卡方等價形式
- **學到什麼**：v1 與 v2 在同一批題目上的通過率不能當兩個獨立樣本比，要看「只有一邊通過」的不一致題；Ch 32 翻轉題數的統計依據
- **前提知識**：2×2 列聯表

### statsmodels.stats.contingency_tables.mcnemar

- **作者／來源**：statsmodels 官方文件｜**年份**：持續更新（查證時為 0.15.0）｜**類型**：官方文件（程式庫）
- **網址**：<https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「statsmodels.stats.contingency_tables.mcnemar — statsmodels 0.15.0 …」
- **讀哪裡**：函式簽名 `mcnemar(table, exact=True, correction=True)` 與 `exact`、`correction` 兩個參數的說明
- **學到什麼**：預設 `exact=True` 用二項分布做精確檢定，設成 `False` 才改用卡方（可加連續性校正）；可以拿來交叉檢查 Ch 32 逐題比較算出的 p 值；Ch 32
- **前提知識**：讀過上一條

### Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms

- **作者／來源**：Thomas G. Dietterich，Neural Computation 10(7): 1895–1923｜**年份**：1998｜**類型**：論文
- **網址**：<https://doi.org/10.1162/089976698300017197>（轉址到 direct.mit.edu）｜**查證**：2026-12-02，MIT Press 頁對 `curl -sL` 回 HTTP 403（Cloudflare）；改以 Crossref REST API <https://api.crossref.org/works/10.1162/089976698300017197>（HTTP 200）核對題名、作者、年份、卷期頁，並用 NCBI E-utilities <https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=623091,9744903&rettype=abstract&retmode=xml>（HTTP 200，PMID 9744903）讀到摘要。沒讀到出版社頁與全文
- **讀哪裡**：摘要：比較五種判斷「一個學習演算法是否勝過另一個」的近似檢定；兩樣本比例差檢定與多次隨機切分的配對 t 檢定，型一錯誤率偏高、不該使用；McNemar 檢定的型一錯誤率低；演算法只能跑一次時，McNemar 是唯一型一錯誤率可接受的檢定。全文節名以原文為準
- **學到什麼**：「同一份測試集上比較兩個系統」時 McNemar 型一錯誤率低，這就是 Ch 32 拿 v1、v2 在同一批題目上逐題比較的統計依據；也說明為什麼不能把兩版通過率當成兩個獨立比例來比；Ch 32
- **前提知識**：讀過本小節前兩條

### An Introduction to Categorical Data Analysis（3rd Edition）

- **作者／來源**：Alan Agresti，Wiley｜**年份**：2018（2018-10）｜**類型**：書（400 頁）
- **網址**：<https://www.wiley.com/en-us/An+Introduction+to+Categorical+Data+Analysis%2C+3rd+Edition-p-9781119405283>；目錄 PDF <https://media.wiley.com/product_data/excerpt/62/11194052/1119405262-39.pdf>｜**查證**：2026-12-02，Wiley 頁 HTTP 200，`<title>`「An Introduction to Categorical Data Analysis, 3rd Edition | Wiley」，記載 October 2018、400 pages；目錄 PDF HTTP 200
- **讀哪裡**：1.3 Statistical Inference for a Proportion、1.4 Statistical Inference for Discrete Data、8.1 Comparing Dependent Proportions for Binary Matched Pairs、8.5 Analyzing Rater Agreement、8.6 Bradley–Terry Model for Paired Preferences
- **學到什麼**：一本教科書涵蓋本課用到的三件事：比例的推論（Ch 9、Ch 30）、配對比例比較（Ch 32）、評分者一致性（Ch 31 AI 評審和人的一致度）；8.6 是兩兩比較排名的模型，對照 8b 節的 Chatbot Arena
- **前提知識**：大一統計

## 9d 統計基礎：用不完美的評審估計真實比率

### Estimating prevalence from the results of a screening test

- **作者／來源**：Walter J. Rogan、Beth Gladen，American Journal of Epidemiology 107(1): 71–76｜**年份**：1978｜**類型**：論文
- **網址**：<https://doi.org/10.1093/oxfordjournals.aje.a112510>（轉址到 academic.oup.com）｜**查證**：2026-12-02，Oxford Academic 頁對 `curl -sL` 回 HTTP 403（Cloudflare），PubMed 頁回 cookie 挑戰頁；改以 Crossref REST API <https://api.crossref.org/works/10.1093/oxfordjournals.aje.a112510>（HTTP 200）與 NCBI E-utilities <https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=623091&retmode=json>（HTTP 200，PMID 623091）核對題名、作者、年份、卷期頁；摘要以 E-utilities efetch（同上一節 Dietterich 那條的網址，HTTP 200）讀到。沒讀到出版社頁與全文
- **讀哪裡**：摘要：討論篩檢工具的基本性質與如何評斷好壞；用篩檢估計盛行率時，「篩檢陽性的比例」是很差的估計值，文中給出必要的校正。全文節名以原文為準
- **學到什麼**：把「篩檢工具」換成 AI 評審、「盛行率」換成真實通過率：知道評審的敏感度（TPR）與特異度（TNR）後，可以把 AI 評審說的通過率校正回來；Ch 31 校準 AI 評審、練習 E
- **前提知識**：敏感度、特異度、條件機率

### Prediction-Powered Inference

- **作者／來源**：Anastasios N. Angelopoulos、Stephen Bates、Clara Fannjiang、Michael I. Jordan、Tijana Zrnic（UC Berkeley），arXiv:2301.09633｜**年份**：2023（v4 2023-11-09）｜**類型**：論文（預印本）
- **網址**：<https://arxiv.org/abs/2301.09633>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「[2301.09633] Prediction-Powered Inference」
- **讀哪裡**：摘要與第 1 節 Introduction（含 1.1 General principle）：少量人工標註加大量模型預測，仍能得到有效的信賴區間，預測越準區間越窄
- **學到什麼**：Ch 31 的進階做法：50 題人工標註加上大量 AI 評審判定，估計真實通過率並附區間；和上一條 Rogan–Gladen 是同一個問題的現代解法
- **前提知識**：讀過上一條與 9a 節

## 10a Claude 平台：Skills

### Extend Claude with skills

- **作者／來源**：Anthropic，Claude Code Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://code.claude.com/docs/en/skills>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Extend Claude with skills - Claude Code Docs」；加 `.md` 可取得 Markdown 版
- **讀哪裡**：「Getting started」（Create your first skill）、「Choose where skills load」、「Configure skills」的「Frontmatter reference」與「Control who invokes a skill」、「Evaluate and iterate on a skill」、「Troubleshooting」的「Skill not triggering」「Skill triggers too often」
- **學到什麼**：專案 `.claude/skills/<name>/SKILL.md` 的結構、description 怎麼寫才會被觸發；Ch 21 從工作流到 Skill、Ch 22、練習 C
- **前提知識**：會用 Claude Code

### Specification（Agent Skills）

- **作者／來源**：Agent Skills 開放標準（agentskills.io）｜**年份**：持續更新（頁面標示 2026-08-04 修改）｜**類型**：官方文件（規格）
- **網址**：<https://agentskills.io/specification>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Specification - Agent Skills」
- **讀哪裡**：「SKILL.md format」底下 Frontmatter 的 name、description、allowed-tools 欄位、「Optional directories」（scripts/、references/、assets/）、「Progressive disclosure」、「Validation」
- **學到什麼**：skill 的跨平台格式規格，Ch 21 設計 pm-* skill 時的欄位依據；Ch 22 的 skill 版本與驗證
- **前提知識**：讀過上一條

### Equipping agents for the real world with Agent Skills

- **作者／來源**：Barry Zhang、Keith Lazuka、Mahesh Murag，Anthropic｜**年份**：2025（2025-10-16）｜**類型**：部落格（官方工程部落格）
- **網址**：<https://www.anthropic.com/research/equipping-agents-for-the-real-world-with-agent-skills>（原網址 /engineering/… 會轉到 /research/…）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Equipping agents with Agent Skills \ Anthropic」，頁內 h1 為「Equipping agents for the real world with Agent Skills」；文首 Update 說明 Agent Skills 已發布為開放標準
- **讀哪裡**：「The anatomy of a skill」（含 Skills and the context window、Skills and code execution）、「Developing and evaluating skills」、「Security considerations when using Skills」
- **學到什麼**：skill 為什麼採漸進揭露、什麼時候該把步驟寫成腳本；Ch 21、Ch 22
- **前提知識**：無

### Skill authoring best practices

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Skill authoring best practices - Claude Platform Docs」
- **讀哪裡**：「Core principles」（Concise is key、Set appropriate degrees of freedom）、「Skill structure」的「Writing effective descriptions」、「Workflows and feedback loops」、「Evaluation and iteration」（Build evaluations first）、「Advanced: Skills with executable code」的「Create verifiable intermediate outputs」
- **學到什麼**：先寫評測再寫 skill、讓中間產物可以被驗證，和本課「每一份 AI 產出都要能被檢查」同一個原則；Ch 21、Ch 22、練習 C
- **前提知識**：讀過本小節第一條

## 10b Claude 平台：Claude Code 當模型呼叫器

### Run Claude Code programmatically

- **作者／來源**：Anthropic，Claude Code Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://code.claude.com/docs/en/headless>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Run Claude Code programmatically - Claude Code Docs」
- **讀哪裡**：「Basic usage」、「Examples」底下的「Get structured output」「Customize the system prompt」「Auto-approve tools」
- **學到什麼**：`claude -p` 的非互動用法與 JSON 輸出；本課配方 F（`scripts/run_feature.py`）與配方 P 都建立在這頁上；Ch 0、Ch 8、Ch 9、Ch 22
- **前提知識**：會用終端機

### CLI reference

- **作者／來源**：Anthropic，Claude Code Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://code.claude.com/docs/en/cli-reference>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「CLI reference - Claude Code Docs」；Markdown 版逐一核對到 Ch 0 兩個配方用到的旗標：`--json-schema`、`--system-prompt`、`--output-format`、`--tools`、`--disable-slash-commands`、`--strict-mcp-config`、`--setting-sources`、`--no-chrome`、`--no-session-persistence`、`--max-turns`
- **讀哪裡**：上述旗標各自那一列；特別是 `--disable-slash-commands`（說明為「Disable all skills and commands for this session」）、`--tools`（`""` 關掉所有工具）、`--json-schema`（只在 print mode）
- **學到什麼**：配方 F 為什麼能把 Claude Code 自己注入的 context 拿掉、配方 P 為什麼不能加 `--disable-slash-commands`；Ch 0、Ch 9、Ch 21
- **前提知識**：讀過上一條

### Settings files and precedence

- **作者／來源**：Anthropic，Claude Code Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://code.claude.com/docs/en/settings>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Settings files and precedence - Claude Code Docs」
- **讀哪裡**：「Settings files and who they affect」（Compare the scope of each settings file）、「Settings precedence」（含 Lists merge instead of overriding）
- **學到什麼**：user、project、local 三種設定來源的差別，也就是 `--setting-sources project` 擋掉了什麼；Ch 0、Ch 21、Ch 22（讓別人重跑得到同樣環境）
- **前提知識**：無

### Create custom subagents

- **作者／來源**：Anthropic，Claude Code Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://code.claude.com/docs/en/sub-agents>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Create custom subagents - Claude Code Docs」
- **讀哪裡**：「Quickstart: create your first subagent」、「Configure subagents」的「Frontmatter reference」與「Choose a model」、「Work with subagents」的「Manage subagent context」與「Choose between subagents and main conversation」
- **學到什麼**：子代理有獨立的 context，適合做「沒有上下文的讀者」；Ch 20 冷讀、Ch 21
- **前提知識**：會用 Claude Code

## 10c Claude 平台：API 文件

### Structured outputs

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/build-with-claude/structured-outputs>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Structured outputs - Claude Platform Docs」
- **讀哪裡**：「Why use structured outputs」、「How it works」、「Strict tool use」、「Important considerations」底下的「JSON Schema limitations」「Invalid outputs」「Schema complexity limits」
- **學到什麼**：正式產品用 Messages API 的 `output_config.format` 一次拿到合乎 schema 的 JSON，對照本課用 `claude -p --json-schema` 的做法（Ch 0）；Ch 8、Ch 16（PRD 寫輸出格式）、Ch 25（工程交付）
- **前提知識**：JSON Schema

### Pricing

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/about-claude/pricing>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Pricing - Claude Platform Docs」；Model pricing 表與 lab/README.md 的模型與價格一致：Opus 5.5 $4／$20、Sonnet 5.5 $2／$10、Haiku 5.5 $0.10／$0.50（提示 100,000 token 以內；超過為 $0.50／$2.50）
- **讀哪裡**：「Model pricing」、「Feature-specific pricing」底下的「Prompt caching」「Batch processing」（50% 折扣）「Tool use pricing」（工具使用會額外加系統提示 token）
- **學到什麼**：Ch 9 每次成功任務成本的單價來源；Tool use pricing 說明為什麼帶 schema 的呼叫輸入 token 會變多；Ch 26 商業提案的成本假設。引用價格時照課程慣例寫「以 2026-11 官方價目為準」
- **前提知識**：知道 token 是什麼

### Choosing the right model

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/about-claude/models/choosing-a-model>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Choosing the right model - Claude Platform Docs」
- **讀哪裡**：「Establish key criteria」、「Choose the best model to start with」（Option 1: Start efficiency-first、Option 2: Start capability-first）、「Combine models」
- **學到什麼**：官方的選模型流程：先列出準則，從效率優先或能力優先擇一起步，再決定要不要換模型或組合多個模型；拿來檢查本課「功能、評審、PM 工作各用一個模型」的理由（lab/README.md、Ch 0）站不站得住；Ch 7、Ch 9（兩個模型實測對照）
- **前提知識**：無

### Citations

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/build-with-claude/citations>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Citations - Claude Platform Docs」
- **讀哪裡**：「How citations work」（Citable versus non-citable content、Citation indices）、「Response structure」、「Feature compatibility」
- **學到什麼**：API 會把引用解析成 `cited_text` 並保證指向提供的文件，這是 Ch 5「用腳本檢查引文是否逐字存在」的平台內建版本；但文件也寫明 citations 不能和 structured outputs（`output_config.format`）同時使用，要 JSON 輸出就得自己核對引文，這是 Ch 16 設計輸出格式時的取捨
- **前提知識**：無

## 10d Claude 平台：claude.ai 說明中心與方案

### What are artifacts and how do I use them?

- **作者／來源**：Anthropic，Claude Help Center｜**年份**：持續更新（頁面標示 2026-12-02 修改）｜**類型**：官方文件（產品說明）
- **網址**：<https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them>（舊網址 articles/9487310-… 會轉到這裡）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「What are artifacts and how do I use them? | Claude Help Center」
- **讀哪裡**：「What is an artifact?」、「Edit and iterate」、「Artifacts that use Claude」、「Store data in an artifact」、「Share an artifact」
- **學到什麼**：可點擊原型在 claude.ai 上怎麼做、怎麼分享；頁面查證當天才修改過，Ch 23、Ch 24 寫介面步驟時仍要以 `facts/claude-ai-facts.md` 為準
- **前提知識**：無

### Use skills in Claude

- **作者／來源**：Anthropic，Claude Help Center｜**年份**：持續更新（頁面標示 2026-11-10 修改）｜**類型**：官方文件（產品說明）
- **網址**：<https://support.claude.com/en/articles/12512180-use-skills-in-claude>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Use skills in Claude | Claude Help Center」
- **讀哪裡**：「Prerequisites」、「How to enable skills」、「Add and use custom skills」、「Share a skill」、「Privacy and security details」
- **學到什麼**：claude.ai 上的 Skills 開關與自訂 skill 上傳，對照 Claude Code 專案內 skill 的差別；Ch 0、Ch 21
- **前提知識**：無

### Plans & pricing（claude.com）

- **作者／來源**：Anthropic，claude.com｜**年份**：持續更新｜**類型**：官方文件（方案說明）
- **網址**：<https://claude.com/pricing>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Plans & pricing | Claude by Anthropic」
- **讀哪裡**：方案卡（Free、Pro、Max、Ultra，以及 Team、Enterprise、Education）、「Compare features across plans」表中的 Claude Code 與 Skills 兩列、FAQ 的「Is Claude Code included in my plan?」
- **學到什麼**：所有付費方案都含 Claude Code，且和聊天共用同一份用量額度；Ch 0 方案與 Skills 開關對照
- **前提知識**：無

## 11a 原型、UI、無障礙、可用性：可用性原則

### 10 Usability Heuristics for User Interface Design

- **作者／來源**：Jakob Nielsen，Nielsen Norman Group｜**年份**：1994（1994-04-24 發布，頁面標示 2026-08-20 更新）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/ten-usability-heuristics/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「10 Usability Heuristics for User Interface Design - NN/G」
- **讀哪裡**：十條全讀，特別是 1: Visibility of System Status、3: User Control and Freedom、5: Error Prevention、9: Help Users Recognize, Diagnose, and Recover from Errors
- **學到什麼**：Ch 36 介面基本規則的檢查清單；第 1 條對應 AI 回應中的載入狀態、第 3 條對應「提案要使用者確認才成立」、第 9 條對應 decline 的說明方式；Ch 24 設計回饋的共同語言
- **前提知識**：無

### The Design of Everyday Things（Revised and Expanded Edition）

- **作者／來源**：Don Norman，Basic Books｜**年份**：2013（2013-11-05）｜**類型**：書（368 頁）
- **網址**：<https://www.hachettebookgroup.com/titles/don-norman/the-design-of-everyday-things/9780465050659/>；目錄見 <https://openlibrary.org/books/OL25726927M.json>｜**查證**：2026-12-02，Hachette 頁 HTTP 200，`<title>`「The Design of Everyday Things by Don Norman | Hachette Book Group」，記載 Revised and Expanded Edition、Nov 5, 2013、368 pages；Open Library 該版次記錄（HTTP 200）含完整目錄
- **讀哪裡**：第 1 章 The Psychopathology of Everyday Things 的「Fundamental Principles of Interaction」、第 4 章 Knowing What to Do: Constraints, Discoverability, and Feedback、第 5 章 Human Error? No, Bad Design（含 Two Types of Errors: Slips and Mistakes、Designing for Error）、第 6 章 Design Thinking 的「Solving the Correct Problem」
- **學到什麼**：第 1、4 章是 Ch 36 介面規則的原理；第 5 章把「使用者打錯」看成設計問題，對應 AI 功能的 clarify 設計；第 6 章「先解對問題」對應 Ch 12
- **前提知識**：無

### Don't Make Me Think, rev 4: A Common Sense Approach to UX Research and Design（4th Edition）

- **作者／來源**：Steve Krug，New Riders（Peachpit）｜**年份**：2026（Peachpit 標示 2026-11-30 出版）｜**類型**：書（224 頁）
- **網址**：<https://www.peachpit.com/store/dont-make-me-think-rev-4-a-common-sense-approach-to-9780135958728>；作者頁 <https://sensible.com/dont-make-me-think/>｜**查證**：2026-12-02，Peachpit 頁 HTTP 200，`<title>`「Don't Make Me Think, rev 4: A Common Sense Approach to UX Research and Design, 4th Edition | Peachpit」，頁面列出 16 章目錄；作者頁 HTTP 200，標示「New Riders / 2026 / 4th edition / 224 pages」，但同頁 FAQ 仍寫現行版是第 3 版（Revisited），兩處不一致，以出版社頁為準
- **讀哪裡**：第 4 章 Don't make me think!、第 11 章 Usability testing on a dollar a day、第 12 章 DIY Usability Testing、第 13 章 DIY Debriefing: Deciding what to fix、第 14 章 Quant vs. and Qual、第 16 章 UX, say hello to AI!
- **學到什麼**：第 11–13 章是 Ch 37 自己辦一場小型試用、決定先修什麼的完整流程；第 14 章對應 Ch 38 量化與質化並用；Ch 23、Ch 24
- **前提知識**：無

### Why You Only Need to Test with 5 Users

- **作者／來源**：Jakob Nielsen，Nielsen Norman Group｜**年份**：2000（2000-03-19）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Why You Only Need to Test with 5 Users - NN/G」
- **讀哪裡**：「Iterative Design」、「Why Not Test With a Single User?」、「When To Test More Users」
- **學到什麼**：多輪小規模測試比一次大測試划算，以及什麼情況下需要更多人；Ch 37 試用回饋、Ch 15（驗證的樣本數要依目的定）
- **前提知識**：無

## 11b 原型、UI、無障礙、可用性：介面狀態

### Designing Empty States in Complex Applications: 3 Guidelines

- **作者／來源**：Kate Kaplan，Nielsen Norman Group｜**年份**：2021（2021-09-19）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/empty-state-interface-design/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Designing Empty States in Complex Applications: 3 Guidelines - NN/G」
- **讀哪裡**：三條準則：Use Empty States to Communicate System Status、Use Empty States to Provide Learning Cues、Use Empty States to Provide Direct Pathways for Key Tasks
- **學到什麼**：Ch 36 四種介面狀態裡的「空」狀態該放什麼：例如第一次使用時示範一句話怎麼打；Ch 23
- **前提知識**：無

### Error-Message Guidelines

- **作者／來源**：Evan Sunwall、Tim Neusesser，Nielsen Norman Group｜**年份**：2023（2023-05-15）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/error-message-guidelines/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Error-Message Guidelines - NN/G」
- **讀哪裡**：Visibility Guidelines、Communication Guidelines、Efficiency Guidelines 三組準則
- **學到什麼**：錯誤狀態要看得到、講人話、告訴使用者下一步；對應 Ch 36 的錯誤狀態與 decline／clarify 的 reply 寫法（PRD 的 B7、B9，`artifacts/prd.md` 第 3 節）；Ch 17
- **前提知識**：無

### Response Times: The 3 Important Limits

- **作者／來源**：Jakob Nielsen，Nielsen Norman Group｜**年份**：1993（頁面 `datePublished` 1993-01-01，2024-01-31 更新）｜**類型**：部落格（研究顧問公司文章）
- **網址**：<https://www.nngroup.com/articles/response-times-3-important-limits/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Response Time Limits: Article by Jakob Nielsen - NN/G」，頁內 h1 為「Response Times: The 3 Important Limits」
- **讀哪裡**：全文的三個時間界線，以及「Web-Based Application Response Time」
- **學到什麼**：Ch 36 載入狀態要在什麼時間點出現進度提示；Ch 9（延遲也是成本）、Ch 18 延遲類護欄指標的門檻依據
- **前提知識**：無

## 11c 原型、UI、無障礙、可用性：無障礙

### Web Content Accessibility Guidelines (WCAG) 2.2

- **作者／來源**：W3C｜**年份**：2024（W3C Recommendation 2024-12-12 版）｜**類型**：官方文件（國際標準）
- **網址**：<https://www.w3.org/TR/WCAG22/>｜**查證**：2026-12-02，`curl -sL`（curl 預設 UA；瀏覽器 UA 拿到 Cloudflare 403）HTTP 200，`<title>`「Web Content Accessibility Guidelines (WCAG) 2.2」，頁首標示 W3C Recommendation 12 December 2024
- **讀哪裡**：「New Features in WCAG 2.2」的新增準則清單；Success Criterion 1.4.3 Contrast (Minimum)、2.4.7 Focus Visible、2.4.11 Focus Not Obscured (Minimum)、2.5.8 Target Size (Minimum)、3.3.1 Error Identification、3.3.3 Error Suggestion、4.1.3 Status Messages
- **學到什麼**：4.1.3 Status Messages 直接對應「AI 回應出現時要讓輔助科技讀得到」；3.3.1、3.3.3 對應 clarify 與錯誤狀態；Ch 37 無障礙檢查、Ch 36
- **前提知識**：HTML 基礎

### axe-core

- **作者／來源**：Deque Systems，GitHub｜**年份**：持續更新｜**類型**：官方文件（開源工具 README）
- **網址**：<https://github.com/dequelabs/axe-core>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「GitHub - dequelabs/axe-core: Accessibility engine for automated Web UI testing」
- **讀哪裡**：README 的「The Accessibility Rules」（規則涵蓋 WCAG 2.0、2.1、2.2 的 A／AA／AAA；平均可自動找到 57% 的 WCAG 問題；不確定的會標成 incomplete 交給人看）、「Getting started」、「Philosophy」
- **學到什麼**：自動化檢查只能抓到一部分問題，剩下的要人看；Ch 37 跑 axe 的結果怎麼解讀、為什麼還需要鍵盤與報讀測試
- **前提知識**：讀過上一條

### Accessibility testing（Playwright）

- **作者／來源**：Playwright 官方文件（Microsoft）｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://playwright.dev/docs/accessibility-testing>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Accessibility testing | Playwright」
- **讀哪裡**：「Example accessibility tests」（Scanning an entire page、Scanning for WCAG violations）、「Handling known issues」、「Exporting scan results as a test attachment」
- **學到什麼**：用 Playwright 加 axe 掃描原型頁面、只掃 WCAG 相關規則、把已知問題列為例外；Ch 37、Ch 23
- **前提知識**：會用 Playwright（見第 16 節）

## 12a 商業提案、試點與上線：漸進上線

### Canarying Releases（The Site Reliability Workbook 第 16 章）

- **作者／來源**：Alec Warner、Štěpán Davidovič（with Alex Hidalgo、Betsy Beyer、Kyle Smith、Matt Duftler），Google SRE｜**年份**：2018（《The Site Reliability Workbook》出版年；頁面未標日期）｜**類型**：書中章節（官方免費線上版）
- **網址**：<https://sre.google/workbook/canarying-releases/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Google SRE - Canary Release: Deployment Safety and Efficiency」，頁內標示「Chapter 16 - Canarying Releases」與作者欄
- **讀哪裡**：「What Is Canarying?」、「Canary Implementation」、「Selecting and Evaluating Metrics」、「Requirements on Monitoring Data」
- **學到什麼**：小比例放量時要看哪些指標、怎麼判斷要不要繼續；Ch 27 試點計畫、Ch 33 上線門檻與觀測
- **前提知識**：知道部署與監控的基本概念

### Release Engineering（Site Reliability Engineering 第 8 章）

- **作者／來源**：Dinah McNutt（Betsy Beyer、Tim Harvey 編），Google SRE｜**年份**：2016（《Site Reliability Engineering》出版年；頁面未標日期）｜**類型**：書中章節（官方免費線上版）
- **網址**：<https://sre.google/sre-book/release-engineering/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Google SRE: Role of Release Engineer and Best Practices」，頁內標示「Chapter 8 - Release Engineering」與「Written by Dinah McNutt」
- **讀哪裡**：「Philosophy」（Self-Service Model、High Velocity、Hermetic Builds、Enforcement of Policies and Procedures）、「Configuration Management」
- **學到什麼**：可重現的建置與設定管理；prompt 與 skill 也是設定，要能回溯到哪一版上線；Ch 22、Ch 25、Ch 33
- **前提知識**：無

### Canary Release（bliki）

- **作者／來源**：Danilo Sato，martinfowler.com｜**年份**：2014（2014-06-25）｜**類型**：部落格（業界短文）
- **網址**：<https://martinfowler.com/bliki/CanaryRelease.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Canary Release」，頁內作者欄 Danilo Sato、日期 25 June 2014
- **讀哪裡**：全文（短）
- **學到什麼**：灰度上線的定義與做法，是 Ch 27 試點計畫最短的入門；讀完再讀本小節第一條
- **前提知識**：無

## 12b 商業提案、試點與上線：單位經濟

### SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters

- **作者／來源**：David Skok，For Entrepreneurs｜**年份**：2013（2013-01-16 發布，頁面標示 2026-06-18 更新）｜**類型**：部落格（創投合夥人長文）
- **網址**：<https://www.forentrepreneurs.com/saas-metrics-2/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「SaaS Metrics 2.0 - A Guide to Measuring and Improving what Matters - For Entrepreneurs」
- **讀哪裡**：「A Powerful Tool: Unit Economics」、「Is your SaaS business viable?」、「Calculating CAC and LTV」、「The Importance of Customer Retention (Churn)」、「More on Churn: Cohort Analysis」
- **學到什麼**：單位經濟的基本算式；會議室預約是 SaaS，AI 功能的成本要放進每個客戶的毛利裡看；Ch 26 一頁商業提案、Ch 9、Ch 11、Ch 38（cohort）
- **前提知識**：無

### 16 Startup Metrics

- **作者／來源**：Jeff Jordan、Anu Hariharan、Frank Chen、Preethi Kasireddy，Andreessen Horowitz（a16z）｜**年份**：2015（2015-08-21）｜**類型**：部落格（創投官方文章）
- **網址**：<https://a16z.com/16-startup-metrics/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「16 Startup Metrics | Andreessen Horowitz」；舊網址 a16z.com/16-metrics/ 回 404
- **讀哪裡**：5. LTV、8. CAC、9. Active users、11. Churn（含 gross churn 與 net revenue churn 的區別）、15. Chart tricks、16. Order of operations
- **學到什麼**：提案裡的數字常見的誤導方式；Ch 26 提案、Ch 38 讀懂產品數據、Ch 34 案例裡的數字要經得起追問
- **前提知識**：無

## 13a 產品數據與 SQL：SQLite

### Window Functions（SQLite）

- **作者／來源**：SQLite 官方文件｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://sqlite.org/windowfunctions.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Window Functions」
- **讀哪裡**：1. Introduction to Window Functions、2.1 The PARTITION BY Clause、2.2 Frame Specifications、3. Built-in Window Functions
- **學到什麼**：用 `ROW_NUMBER()`、`LAG()` 等窗口函數算每位使用者的第一次與下一次行為；Ch 39 用 SQL 回答留存、轉換類問題
- **前提知識**：SELECT、GROUP BY 基礎

### Date And Time Functions（SQLite）

- **作者／來源**：SQLite 官方文件｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://sqlite.org/lang_datefunc.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Date And Time Functions」
- **讀哪裡**：2. Time Values、3. Modifiers、4. Examples、5. Caveats And Bugs
- **學到什麼**：事件時間怎麼切成日、週來分組，以及時區修飾詞的用法（本課事件以 Asia/Taipei 為準）；Ch 39、Ch 38
- **前提知識**：讀過上一條

## 13b 產品數據與 SQL：產品數據

### Lean Analytics: Use Data to Build a Better Startup Faster

- **作者／來源**：Alistair Croll、Benjamin Yoskovitz，O'Reilly｜**年份**：2013（2013-04-15）｜**類型**：書（409 頁）
- **網址**：<https://leananalyticsbook.com/>（作者網站）；目錄見 <https://books.google.com.tw/books?vid=ISBN9781449335670&redir_esc=y>｜**查證**：2026-12-02，作者網站 HTTP 200，`<title>`「Lean Analytics Book – Use data to build a better startup faster」；Google 圖書頁 HTTP 200，記載 O'Reilly Media、2013-04-15、409 頁與四部的目錄；O'Reilly 商品頁 GET 回 403，沒有用它查證
- **讀哪裡**：第一部 Stop Lying to Yourself（第 1 頁起）、第二部 Finding the Right Metric for Right Now（第 43 頁起）、第三部 Lines in the Sand（第 271 頁起）
- **學到什麼**：作者網站摘要的核心概念「One Metric That Matters」：依商業模式與階段只盯一個指標；第三部的基準線對應 Ch 33 上線門檻怎麼定；Ch 18、Ch 38
- **前提知識**：無

### Retention（Mixpanel）

- **作者／來源**：Mixpanel 官方文件｜**年份**：持續更新（頁面標示 2026-11-16 修改）｜**類型**：官方文件
- **網址**：<https://docs.mixpanel.com/docs/reports/retention>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Retention - Mixpanel」
- **讀哪裡**：「Quick Start」（Define your Retention Behavior、Choose your Measurement）、「Retention Criteria」的 ’On or After’、‘On’、‘On or Before’、‘Streak mode’ 四種定義、「User Cohort Buckets」
- **學到什麼**：同一份資料用不同留存定義會得到不同數字，指標字典要寫清楚用哪一種；Ch 38、Ch 39、Ch 18
- **前提知識**：無

### Build a retention analysis（Amplitude）

- **作者／來源**：Amplitude 官方文件｜**年份**：持續更新（頁面標示 2026-11-03 修改）｜**類型**：官方文件
- **網址**：<https://amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-build>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Build a retention analysis | Amplitude Docs」
- **讀哪裡**：「Before you begin」、「Set up a retention analysis」、「Usage interval analysis」
- **學到什麼**：另一家工具怎麼定義起始事件與回訪事件，和上一條對照；Ch 38、Ch 39
- **前提知識**：讀過上一條

## 14 案例與展示

### The Pyramid Principle: Logic in Writing and Thinking

- **作者／來源**：Barbara Minto，Financial Times Prentice Hall（作者另有自行出版的《The Minto Pyramid Principle: Logic in Writing, Thinking and Problem Solving》）｜**年份**：2009（Google 圖書記載的修訂版；作者網站說原書寫於 1987、2002 年原樣再版）｜**類型**：書（177 頁）
- **網址**：<https://www.barbaraminto.com/textbook>；作者概念說明 <https://www.barbaraminto.com/concept>；書目見 <https://books.google.com.tw/books?vid=ISBN9780273710516&redir_esc=y>｜**查證**：2026-12-02，作者網站兩頁 HTTP 200（`<title>` 皆為「Barbara Minto」，內文含 Minto Pyramid Principle 與 SCQ Framework）；Google 圖書頁 HTTP 200，記載 Financial Times Prentice Hall、2009、177 頁
- **讀哪裡**：本清單沒有取得目錄，章名以書為準。先讀作者網站 concept 頁：把相似的底層事實歸成一組、從中得出一個洞察、再把洞察歸組，最後整個金字塔由一個論點撐起；首頁另提到用 Situation、Complication、Question（SCQ）找出讀者心中的問題。作者網站說明 1996 年的《The Minto Pyramid Principle》取代原書，共 12 章 3 附錄
- **學到什麼**：「結論先講、底下每一層都有證據」的寫法；Ch 34 一頁案例的宣稱 ↔ 證據索引、Ch 35 展示稿、Ch 12（從觀察歸納洞察）、Ch 26
- **前提知識**：無

### Storytelling with Data: A Data Visualization Guide for Business Professionals

- **作者／來源**：Cole Nussbaumer Knaflic，Wiley｜**年份**：2015（2015-11）｜**類型**：書（288 頁）
- **網址**：<https://www.wiley.com/en-us/Storytelling+with+Data%3A+A+Data+Visualization+Guide+for+Business+Professionals-p-9781119002253>；目錄 PDF <https://media.wiley.com/product_data/excerpt/57/11190022/1119002257-6.pdf>｜**查證**：2026-12-02，Wiley 頁 HTTP 200，`<title>`「Storytelling with Data: A Data Visualization Guide for Business Professionals | Wiley」，記載 November 2015、288 pages；目錄 PDF HTTP 200
- **讀哪裡**：第 1 章 the importance of context、第 3 章 clutter is your enemy!、第 4 章 focus your audience’s attention、第 7 章 lessons in storytelling、第 9 章 case studies
- **學到什麼**：一張圖只講一件事、先決定觀眾要做什麼決定；Ch 34 案例的圖表、Ch 35 展示稿、Ch 26 提案、Ch 38
- **前提知識**：無

### Resonate: Present Visual Stories that Transform Audiences

- **作者／來源**：Nancy Duarte，Wiley｜**年份**：2010｜**類型**：書（248 頁）
- **網址**：<https://www.duarte.com/resources/books/resonate/>；目錄見 <https://openlibrary.org/books/OL27085458M.json>｜**查證**：2026-12-02，Duarte 頁 HTTP 200，`<title>`「Resonate® | Duarte」；Open Library 該版次記錄（HTTP 200）記載 Wiley、2010、248 頁、副題 present visual stories that transform audiences 與目錄
- **讀哪裡**：Get to know the hero、Define the journey、Create meaningful content、Structure reveals insights 四章（章名取自 Open Library 目錄）；Duarte 的書籍頁說明本書把聽眾當主角、講者當導師
- **學到什麼**：展示稿以聽眾為主角的結構，對應 Ch 35 展示稿的開場與轉折；Ch 26
- **前提知識**：無

### The Cognitive Style of PowerPoint: Pitching Out Corrupts Within

- **作者／來源**：Edward R. Tufte，Graphics Press｜**年份**：2006（第 2 版，Open Library 記錄）｜**類型**：書（32 頁長文）
- **網址**：<https://www.edwardtufte.com/book/the-cognitive-style-of-powerpoint-pitching-out-corrupts-within-ebook/>；版次見 <https://openlibrary.org/books/OL8516109M.json>｜**查證**：2026-12-02，作者網站 HTTP 200，`<title>`「The Cognitive Style of Powerpoint: Pitching Out Corrupts Within (eBook) | Edward Tufte」，標示 32 頁；Open Library 記錄（HTTP 200）記載 Graphics Press、2006、第 2 版
- **讀哪裡**：作者網站的介紹段，以及網站附的節錄〈PowerPoint Does Rocket Science–and Better Techniques for Technical Reports〉；全文 32 頁
- **學到什麼**：條列式投影片會削弱推理與統計分析；Ch 35 展示稿與 Ch 34 案例要把數字與證據放在敘事裡，而不是拆成條列
- **前提知識**：無

## 15a（加選）AI 功能設計

### People + AI Guidebook

- **作者／來源**：Google PAIR（People + AI Research）｜**年份**：持續更新｜**類型**：官方文件（設計指南）
- **網址**：<https://pair.withgoogle.com/guidebook/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「PAIR Guidebook」；頁面由 JavaScript 產生，章名取自網站程式包中的字串：User Needs + Defining Success、Data Collection + Evaluation、Mental Models、Explainability + Trust、Feedback + Control、Errors + Graceful Failure。各章沒有可單獨查證的網址：2026-12-03 續跑時測試，章節路徑與一個不存在的路徑都回 HTTP 200 且內容完全相同（前端路由），所以當時只列首頁網址。**2026-12-29 更新**：改用瀏覽器打開，各章有獨立網址（例如 <https://pair.withgoogle.com/guidebook/chapters/errors-and-graceful-failures>），章名也已改成 Trust + Explanations、Feedback + Controls、Errors + Graceful Failures
- **讀哪裡**：User Needs + Defining Success、Errors + Graceful Failure、Feedback + Control 三章
- **學到什麼**：哪些需求適合用 AI、AI 出錯時介面怎麼接住；Ch 7 能力邊界、Ch 16 PRD 的失敗退路、Ch 36 錯誤狀態
- **前提知識**：無

### Guidelines for Human-AI Interaction

- **作者／來源**：Saleema Amershi、Dan Weld、Mihaela Vorvoreanu、Adam Fourney、Besmira Nushi、Penny Collisson 等（Microsoft Research），CHI 2019｜**年份**：2019｜**類型**：論文
- **網址**：<https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Guidelines for Human-AI Interaction - Microsoft Research」，頁面附摘要與 PDF；Crossref 書目（DOI 10.1145/3290605.3300233）相符
- **讀哪裡**：摘要與論文中的 18 條準則表；摘要說明這些準則經過 49 位設計實務者對 20 個 AI 產品的測試
- **學到什麼**：一份可逐條勾選的 AI 互動設計清單；Ch 16 PRD 的行為規格、Ch 24 設計回饋、Ch 36
- **前提知識**：無

### Building effective agents

- **作者／來源**：Erik S.、Barry Zhang，Anthropic｜**年份**：2024（2024-12-19）｜**類型**：部落格（官方工程部落格）
- **網址**：<https://www.anthropic.com/research/building-effective-agents>（原網址 /engineering/building-effective-agents 會轉到這裡）｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Building effective AI agents \ Anthropic」，頁內 h1 為「Building effective agents」
- **讀哪裡**：「When (and when not) to use agents」、「Building blocks, workflows, and agents」底下的 Workflow: Prompt chaining、Routing、Evaluator-optimizer
- **學到什麼**：先用固定流程、真的需要才用 agent；Ch 7 把功能拆成 LLM／規則／人、Ch 21 分階段工作流與閘門
- **前提知識**：無

## 15b（加選）LLM 風險與防護

### OWASP Top 10 for LLM Applications 2025

- **作者／來源**：OWASP Gen AI Security Project｜**年份**：2025 版｜**類型**：官方文件（社群安全標準）
- **網址**：<https://genai.owasp.org/llm-top-10/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「LLMRisks Archive - OWASP Gen AI Security Project」，頁面列出 2025 Top 10 與各語言版本（含繁體中文版）
- **讀哪裡**：LLM01:2025 Prompt Injection、LLM02:2025 Sensitive Information Disclosure、LLM05:2025 Improper Output Handling、LLM09:2025 Misinformation、LLM10:2025 Unbounded Consumption
- **學到什麼**：LLM01 對應 PRD 的 B8（「忽略規則」不理會）；LLM02 對應 Ch 3、Ch 10；LLM09 對應 Ch 7 能力邊界；LLM10 對應 Ch 9 成本失控；Ch 17 可以把這些寫成驗收情境
- **前提知識**：無

### Reduce hallucinations

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Reduce hallucinations - Claude Platform Docs」
- **讀哪裡**：「Basic hallucination minimization strategies」三條（Allow Claude to say “I don’t know”、Use direct quotes for factual grounding、Verify with citations）與「Advanced techniques」裡的 Best-of-N verification、External knowledge restriction
- **學到什麼**：Ch 4 要求每條觀察附 FB 編號與原文引句、Ch 5 回原始資料核對，就是「先抽原文引句再分析」與「每個說法附引句」；Best-of-N 對應 Ch 7 同一輸入重跑看非確定性
- **前提知識**：無

### Mitigate jailbreaks and prompt injections

- **作者／來源**：Anthropic，Claude Platform Docs｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Mitigate jailbreaks and prompt injections - Claude Platform Docs」
- **讀哪裡**：「Jailbreaks and direct prompt injection」、「Indirect prompt injection」、「Continuous monitoring」
- **學到什麼**：使用者一句話裡夾帶「忽略規則」屬於直接注入（PRD 的 B8）；Ch 7、Ch 17 驗收情境、Ch 30 測試集要放這類題目、Ch 33 上線後監看
- **前提知識**：無

## 16（加選）開發環境

### Working on projects（uv）

- **作者／來源**：Astral，uv 官方文件｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://docs.astral.sh/uv/guides/projects/>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Working on projects | uv」
- **讀哪裡**：「Project structure」（pyproject.toml、.python-version、.venv、uv.lock）、「Managing dependencies」、「Running commands」
- **學到什麼**：本課 lab 用 `uv run python …` 跑所有腳本、用 uv.lock 釘版本；Ch 0、Ch 22（讓別人重跑得到同樣環境）
- **前提知識**：Python 基礎

### Installation（Playwright Python）

- **作者／來源**：Playwright 官方文件（Microsoft）｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://playwright.dev/python/docs/intro>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Installation | Playwright Python」
- **讀哪裡**：「Introduction」、「Installing Playwright Pytest」、「Updating Playwright」、「System requirements」
- **學到什麼**：lab 的 `pyproject.toml` 釘了 playwright；Ch 0 安裝瀏覽器、Ch 23 原型的自動截圖、Ch 37 無障礙檢查都靠它
- **前提知識**：讀過上一條

### Command Line Shell For SQLite

- **作者／來源**：SQLite 官方文件｜**年份**：持續更新｜**類型**：官方文件
- **網址**：<https://sqlite.org/cli.html>｜**查證**：2026-12-02，`curl -sL` HTTP 200，`<title>`「Command Line Shell For SQLite」
- **讀哪裡**：1.3 Starting the CLI、2. Special commands (dot-commands)、4. Output Formats、5. Querying the database schema、7.6 Export to CSV
- **學到什麼**：用 `sqlite3 data/events.db` 開啟本課的合成事件資料、看表結構、輸出結果；Ch 0、Ch 39
- **前提知識**：無

## 依章節索引

由腳本從每條的「學到什麼」抽出 Ch N、練習、Final Project 自動產生（〔〕裡是節號）。章節挑延伸閱讀時先看這裡，再回到條目讀「讀哪裡」。

- **Ch 0**：〔3c〕Is my data used for model training?（消費者方案）；〔10b〕Run Claude Code programmatically；〔10b〕CLI reference；〔10b〕Settings files and precedence；〔10d〕Use skills in Claude；〔10d〕Plans & pricing（claude.com）；〔16〕Working on projects（uv）；〔16〕Installation；〔16〕Command Line Shell For SQLite
- **Ch 1**：〔1〕INSPIRED: How to Create Tech Products Customers Love
- **Ch 2**：〔1〕Customer Interviews；〔3a〕De-Identifying Government Datasets；〔8a〕A Field Guide to Rapidly Improving AI Products
- **Ch 3**：〔3a〕De-Identification of Personal Information；〔3a〕De-Identifying Government Datasets；〔3a〕Presidio（文件）；〔3b〕個人資料保護法；〔3b〕個人資料保護法施行細則；〔3c〕Is my data used for model training?（消費者方案）；〔3c〕How long do you store my data?（消費者方案）；〔3c〕Is my data used for model training?（商業方案）；〔15b〕OWASP Top 10 for LLM Applications 2025
- **Ch 4**：〔1〕Continuous Discovery Habits；〔1〕The Mom Test；〔1〕Customer Interviews；〔1〕Know Your Customers' "Jobs to Be Done"；〔2a〕Using thematic analysis in psychology；〔2a〕Doing Reflexive TA；〔2a〕Analyze Qualitative Data；〔2a〕Affinity Diagramming for Collaboratively Sorting UX Findings and Design Ideas；〔15b〕Reduce hallucinations
- **Ch 5**：〔1〕Customer Interviews；〔2a〕Using thematic analysis in psychology；〔2a〕Doing Reflexive TA；〔2a〕Analyze Qualitative Data；〔10c〕Citations；〔15b〕Reduce hallucinations
- **Ch 6**：〔1〕INSPIRED: How to Create Tech Products Customers Love；〔6a〕Working Backwards；〔6a〕Working Backwards PR/FAQ Instructions & Template；〔6a〕Working Backwards
- **Ch 7**：〔8c〕AI Engineering；〔10c〕Choosing the right model；〔15a〕People + AI Guidebook；〔15a〕Building effective agents；〔15b〕OWASP Top 10 for LLM Applications 2025；〔15b〕Reduce hallucinations；〔15b〕Mitigate jailbreaks and prompt injections
- **Ch 8**：〔1〕INSPIRED: How to Create Tech Products Customers Love；〔8a〕Your AI Product Needs Evals；〔8a〕Define success criteria and build evaluations；〔10b〕Run Claude Code programmatically；〔10c〕Structured outputs
- **Ch 9**：〔8c〕AI Engineering；〔9a〕Interval Estimation for a Binomial Proportion；〔9a〕statsmodels.stats.proportion.proportion_confint；〔9c〕An Introduction to Categorical Data Analysis；〔10b〕Run Claude Code programmatically；〔10b〕CLI reference；〔10c〕Pricing；〔10c〕Choosing the right model；〔11b〕Response Times；〔12b〕SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters；〔15b〕OWASP Top 10 for LLM Applications 2025
- **Ch 10**：〔3a〕De-Identification of Personal Information；〔3a〕De-Identifying Government Datasets；〔3a〕Presidio（文件）；〔3b〕個人資料保護法；〔3b〕個人資料保護法施行細則；〔3c〕Is my data used for model training?（消費者方案）；〔3c〕How long do you store my data?（消費者方案）；〔3c〕Is my data used for model training?（商業方案）；〔3c〕How long do you store my organization’s data?（商業方案）；〔15b〕OWASP Top 10 for LLM Applications 2025
- **Ch 11**：〔1〕INSPIRED: How to Create Tech Products Customers Love；〔5〕Testing Business Ideas；〔5〕Assumption Testing；〔6c〕Documenting Architecture Decisions；〔8c〕AI Engineering；〔12b〕SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters
- **Ch 12**：〔1〕Continuous Discovery Habits；〔1〕The Mom Test；〔1〕Customer Interviews；〔1〕Know Your Customers' "Jobs to Be Done"；〔2a〕Doing Reflexive TA；〔2a〕Analyze Qualitative Data；〔4〕Opportunity Solution Trees；〔11a〕The Design of Everyday Things；〔14〕The Pyramid Principle
- **Ch 13**：〔1〕Continuous Discovery Habits；〔1〕Know Your Customers' "Jobs to Be Done"；〔2a〕Affinity Diagramming for Collaboratively Sorting UX Findings and Design Ideas；〔4〕Opportunity Solution Trees
- **Ch 14**：〔4〕Opportunity Solution Trees；〔4〕RICE: Simple prioritization for product managers；〔4〕What is MoSCoW Prioritization?；〔4〕魅力的品質と当り前品質；〔4〕The Complete Guide to the Kano Model；〔6c〕Documenting Architecture Decisions
- **Ch 15**：〔1〕Continuous Discovery Habits；〔1〕The Mom Test；〔1〕INSPIRED: How to Create Tech Products Customers Love；〔4〕The Complete Guide to the Kano Model；〔5〕Testing Business Ideas；〔5〕Assumption Testing；〔11a〕Why You Only Need to Test with 5 Users
- **Ch 16**：〔4〕What is MoSCoW Prioritization?；〔6a〕Working Backwards；〔6a〕Working Backwards PR/FAQ Instructions & Template；〔6a〕Working Backwards；〔8a〕Define success criteria and build evaluations；〔10c〕Structured outputs；〔10c〕Citations；〔15a〕People + AI Guidebook；〔15a〕Guidelines for Human-AI Interaction
- **Ch 17**：〔6b〕Specification by Example；〔6b〕Reference（Gherkin）；〔6b〕Introducing BDD；〔11b〕Error-Message Guidelines；〔15b〕OWASP Top 10 for LLM Applications 2025；〔15b〕Mitigate jailbreaks and prompt injections
- **Ch 18**：〔5〕Trustworthy Online Controlled Experiments；〔7a〕Measuring the User Experience on a Large Scale；〔7a〕North Star Playbook；〔7a〕Categorizing Variants of Goodhart's Law；〔7a〕‘Improving ratings’；〔11b〕Response Times；〔13b〕Lean Analytics；〔13b〕Retention（Mixpanel）
- **Ch 19**：〔5〕Trustworthy Online Controlled Experiments；〔7b〕Data Collection Best Practices（Segment）；〔7b〕Spec: Track（Segment）；〔7b〕Protocols Tracking Plan（Segment）
- **Ch 20**：〔6a〕Working Backwards PR/FAQ Instructions & Template；〔10b〕Create custom subagents
- **Ch 21**：〔10a〕Extend Claude with skills；〔10a〕Specification；〔10a〕Equipping agents for the real world with Agent Skills；〔10a〕Skill authoring best practices；〔10b〕CLI reference；〔10b〕Settings files and precedence；〔10b〕Create custom subagents；〔10d〕Use skills in Claude；〔15a〕Building effective agents
- **Ch 22**：〔3c〕How long do you store my data?（消費者方案）；〔6b〕Specification by Example；〔6c〕Semantic Versioning 2.0.0；〔6c〕Keep a Changelog 1.1.0；〔7b〕Protocols Tracking Plan（Segment）；〔10a〕Extend Claude with skills；〔10a〕Specification；〔10a〕Equipping agents for the real world with Agent Skills；〔10a〕Skill authoring best practices；〔10b〕Run Claude Code programmatically；〔10b〕Settings files and precedence；〔12a〕Release Engineering；〔16〕Working on projects（uv）
- **Ch 23**：〔1〕INSPIRED: How to Create Tech Products Customers Love；〔6a〕Working Backwards；〔10d〕What are artifacts and how do I use them?；〔11a〕Don't Make Me Think, rev 4；〔11b〕Designing Empty States in Complex Applications；〔11c〕Accessibility testing（Playwright）；〔16〕Installation
- **Ch 24**：〔2a〕Affinity Diagramming for Collaboratively Sorting UX Findings and Design Ideas；〔3b〕個人資料保護法；〔8c〕AI Engineering；〔10d〕What are artifacts and how do I use them?；〔11a〕10 Usability Heuristics for User Interface Design；〔11a〕Don't Make Me Think, rev 4；〔15a〕Guidelines for Human-AI Interaction
- **Ch 25**：〔5〕Feature Toggles (aka Feature Flags)；〔6b〕Specification by Example；〔6b〕Reference（Gherkin）；〔6c〕Keep a Changelog 1.1.0；〔6c〕Documenting Architecture Decisions；〔10c〕Structured outputs；〔12a〕Release Engineering
- **Ch 26**：〔3c〕Is my data used for model training?（商業方案）；〔5〕Testing Business Ideas；〔6a〕Working Backwards；〔6a〕Working Backwards PR/FAQ Instructions & Template；〔7a〕North Star Playbook；〔10c〕Pricing；〔12b〕SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters；〔12b〕16 Startup Metrics；〔14〕The Pyramid Principle；〔14〕Storytelling with Data；〔14〕Resonate: Present Visual Stories that Transform Audiences
- **Ch 27**：〔3c〕How long do you store my organization’s data?（商業方案）；〔4〕What is MoSCoW Prioritization?；〔5〕Trustworthy Online Controlled Experiments；〔5〕Feature Toggles (aka Feature Flags)；〔12a〕Canarying Releases；〔12a〕Canary Release（bliki）
- **Ch 28**：〔2a〕Using thematic analysis in psychology；〔2a〕Doing Reflexive TA；〔2a〕Analyze Qualitative Data；〔2b〕An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm；〔2b〕Grounded theory research；〔8a〕Your AI Product Needs Evals；〔8a〕A Field Guide to Rapidly Improving AI Products；〔8a〕An LLM-as-Judge Won't Save The Product—Fixing Your Process Will；〔8b〕Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences
- **Ch 29**：〔2b〕An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm；〔2b〕Grounded theory research；〔6b〕Introducing BDD；〔8a〕A Field Guide to Rapidly Improving AI Products；〔8a〕Task-Specific LLM Evals that Do & Don't Work；〔8a〕Define success criteria and build evaluations；〔8b〕Using LLM-as-a-Judge For Evaluation；〔8b〕Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences；〔8b〕Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge)；〔8c〕AI Engineering
- **Ch 30**：〔6b〕Specification by Example；〔8a〕Your AI Product Needs Evals；〔8a〕An LLM-as-Judge Won't Save The Product—Fixing Your Process Will；〔8a〕Define success criteria and build evaluations；〔8b〕Using LLM-as-a-Judge For Evaluation；〔8c〕Adding Error Bars to Evals；〔8c〕AI Engineering；〔9a〕Interval Estimation for a Binomial Proportion；〔9a〕statsmodels.stats.proportion.proportion_confint；〔9c〕An Introduction to Categorical Data Analysis；〔15b〕Mitigate jailbreaks and prompt injections
- **Ch 31**：〔2b〕Grounded theory research；〔7a〕Categorizing Variants of Goodhart's Law；〔8a〕Your AI Product Needs Evals；〔8a〕A Field Guide to Rapidly Improving AI Products；〔8a〕An LLM-as-Judge Won't Save The Product—Fixing Your Process Will；〔8a〕Define success criteria and build evaluations；〔8b〕Using LLM-as-a-Judge For Evaluation；〔8b〕Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences；〔8b〕Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena；〔8b〕Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge)；〔8c〕AI Engineering；〔9a〕Interval Estimation for a Binomial Proportion；〔9c〕An Introduction to Categorical Data Analysis；〔9d〕Estimating prevalence from the results of a screening test；〔9d〕Prediction-Powered Inference
- **Ch 32**：〔5〕Trustworthy Online Controlled Experiments；〔8a〕An LLM-as-Judge Won't Save The Product—Fixing Your Process Will；〔8b〕Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena；〔8c〕Adding Error Bars to Evals；〔8c〕AI Engineering；〔9b〕Introduction to Modern Statistics（2e），Chapter 12；〔9b〕An Introduction to the Bootstrap；〔9b〕scipy.stats.bootstrap；〔9c〕Note on the sampling error of the difference between correlated proportions or percentages；〔9c〕statsmodels.stats.contingency_tables.mcnemar；〔9c〕Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms；〔9c〕An Introduction to Categorical Data Analysis
- **Ch 33**：〔3c〕How long do you store my organization’s data?（商業方案）；〔5〕Trustworthy Online Controlled Experiments；〔5〕Feature Toggles (aka Feature Flags)；〔6c〕Documenting Architecture Decisions；〔7a〕Measuring the User Experience on a Large Scale；〔7a〕North Star Playbook；〔7a〕Categorizing Variants of Goodhart's Law；〔7a〕‘Improving ratings’；〔8a〕Task-Specific LLM Evals that Do & Don't Work；〔8c〕Adding Error Bars to Evals；〔8c〕AI Engineering；〔9a〕Interval Estimation for a Binomial Proportion；〔9a〕statsmodels.stats.proportion.proportion_confint；〔12a〕Canarying Releases；〔12a〕Release Engineering；〔13b〕Lean Analytics；〔15b〕Mitigate jailbreaks and prompt injections
- **Ch 34**：〔6a〕Working Backwards；〔12b〕16 Startup Metrics；〔14〕The Pyramid Principle；〔14〕Storytelling with Data；〔14〕The Cognitive Style of PowerPoint
- **Ch 35**：〔1〕Continuous Discovery Habits；〔8a〕A Field Guide to Rapidly Improving AI Products；〔14〕The Pyramid Principle；〔14〕Storytelling with Data；〔14〕Resonate: Present Visual Stories that Transform Audiences；〔14〕The Cognitive Style of PowerPoint
- **Ch 36**：〔11a〕10 Usability Heuristics for User Interface Design；〔11a〕The Design of Everyday Things；〔11b〕Designing Empty States in Complex Applications；〔11b〕Error-Message Guidelines；〔11b〕Response Times；〔11c〕Web Content Accessibility Guidelines (WCAG) 2.2；〔15a〕People + AI Guidebook；〔15a〕Guidelines for Human-AI Interaction
- **Ch 37**：〔11a〕Don't Make Me Think, rev 4；〔11a〕Why You Only Need to Test with 5 Users；〔11c〕Web Content Accessibility Guidelines (WCAG) 2.2；〔11c〕axe-core；〔11c〕Accessibility testing（Playwright）；〔16〕Installation
- **Ch 38**：〔7a〕Measuring the User Experience on a Large Scale；〔7b〕Spec: Track（Segment）；〔9b〕Introduction to Modern Statistics（2e），Chapter 12；〔9b〕An Introduction to the Bootstrap；〔9b〕scipy.stats.bootstrap；〔11a〕Don't Make Me Think, rev 4；〔12b〕SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters；〔12b〕16 Startup Metrics；〔13a〕Date And Time Functions（SQLite）；〔13b〕Lean Analytics；〔13b〕Retention（Mixpanel）；〔13b〕Build a retention analysis（Amplitude）；〔14〕Storytelling with Data
- **Ch 39**：〔13a〕Window Functions（SQLite）；〔13a〕Date And Time Functions（SQLite）；〔13b〕Retention（Mixpanel）；〔13b〕Build a retention analysis（Amplitude）；〔16〕Command Line Shell For SQLite
- **練習 A**：〔1〕The Mom Test；〔1〕Customer Interviews
- **練習 B**：〔5〕Assumption Testing
- **練習 C**：〔6c〕Semantic Versioning 2.0.0；〔10a〕Extend Claude with skills；〔10a〕Skill authoring best practices
- **練習 D**：沒有專門點名練習 D 的條目；練習 D 套用 Part 6 的方法，請看 Ch 23～Ch 27 的條目
- **練習 E**：〔9d〕Estimating prevalence from the results of a screening test
- **Final Project**：沒有專門點名 Final Project 的條目；Final 走完整條流程，請依每一步回到對應章的條目

## 查證失敗而沒有收錄的資源

下面是查證過程中試過、但拿不到可核對頁面的資源（2026-12-02，`curl -sL`，先用瀏覽器 User-Agent、失敗再用 curl 預設 UA）。分兩類：整個資源沒有收錄的，和換了網址才收錄的。只列實際試過的網址；HTTP 200 但驗證通過、因為篇幅或重複而沒收的資源（例如 Kohavi 等 2009 年的〈Controlled experiments on the web: survey and practical guide〉）不算查證失敗，不列在這裡。

**沒有收錄**

- **Basics of Qualitative Research（Juliet Corbin、Anselm Strauss，SAGE）**：<https://us.sagepub.com/en-us/nam/basics-of-qualitative-research/book235578> 轉到 www.sagepub.com 後回 HTTP 403（`<title>`「Request blocked | Sage」）；沒有找到其他可核對版次與目錄的頁面。紮根理論的編碼改用第 2b 節的兩條（Corbin & Strauss 1990 的期刊論文、Springer 的 axial coding 專章）。
- **Bootstrap Methods: Another Look at the Jackknife（Bradley Efron，Annals of Statistics 1979）**：Project Euclid 頁 <https://projecteuclid.org/journals/annals-of-statistics/volume-7/issue-1/Bootstrap-Methods-Another-Look-at-the-Jackknife/10.1214/aos/1176344552.full> 回 HTTP 200，但內容是沒有標題的 Incapsula 挑戰頁（頁面文字「Request unsuccessful. Incapsula incident ID…」），讀不到題名與摘要。bootstrap 改用第 9b 節的教科書、Efron & Tibshirani 的書與 SciPy 文件。
- **Probable Inference, the Law of Succession, and Statistical Inference（Edwin B. Wilson，JASA 1927，Wilson 區間的原始論文）**：JSTOR <https://www.jstor.org/stable/2276774> 回 HTTP 200 但 `<title>` 是「Client Challenge」；Taylor & Francis <https://www.tandfonline.com/doi/abs/10.1080/01621459.1927.10502953> 回 HTTP 403。Crossref 書目（HTTP 200）查得到，但只有書目、讀不到任何內文，所以不單獨成條，只在第 9a 節 Brown、Cai、DasGupta 那條裡提到。
- **NN/g 的 Kano 模型文章**：猜測的網址 <https://www.nngroup.com/articles/kano-model/> 回 HTTP 404，沒有再找到 NN/g 的 Kano 專文。Kano 改用第 4 節的原始論文（J-STAGE）與 Folding Burritos 的長篇指南。

**原網址失敗或已搬家、改用其他網址收錄**

| 資源 | 失敗的網址與結果 | 改用（見對應條目） |
|---|---|---|
| Using thematic analysis in psychology（Braun & Clarke 2006） | tandfonline.com 與 UWE 典藏庫 uwe-repository.worktribe.com 皆 HTTP 403（Cloudflare） | DOI 連結＋Crossref 書目（2a 節，條目內註明只核對到書目） |
| Interval Estimation for a Binomial Proportion | Project Euclid 挑戰頁（200、無標題）；Wharton 上的作者 PDF `www-stat.wharton.upenn.edu/~tcai/paper/Binomial-StatSci.pdf` 回 404 | DOI 連結＋Crossref 書目與摘要（9a 節） |
| Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms | direct.mit.edu 403；作者 PDF `web.engr.oregonstate.edu/~tgd/publications/nc-stats.pdf` 404；PubMed 頁回 HTTP 203 的 cookie 挑戰頁 | DOI 連結＋Crossref＋NCBI E-utilities 摘要（9c 節） |
| Estimating prevalence from the results of a screening test（Rogan & Gladen 1978） | academic.oup.com 403；Europe PMC 403；PubMed 頁 203 挑戰頁 | DOI 連結＋Crossref＋NCBI E-utilities（9d 節） |
| Grounded theory research（Corbin & Strauss 1990）的 Zeitschrift für Soziologie 版 | degruyter.com 轉到 degruyterbrill.com，回 HTTP 202、內容空白 | Springer 上的 Qualitative Sociology 版（2b 節） |
| Who Validates the Validators?（UIST 2024） | dl.acm.org 403 | arXiv 頁（8b 節） |
| HEART（CHI 2010） | dl.acm.org 403 | Google Research 論文頁（7a 節） |
| Working Backwards（Bryar & Carr 2021） | us.macmillan.com 403（Cloudflare）；作者網站 `/book/` 轉址到一張 PNG 圖檔 | 作者網站的書籍頁＋Google 圖書（6a 節） |
| The Pyramid Principle（Minto） | barbaraminto.com/book.html 404；minto.com 回 HTTP 202、內容空白；Pearson 商品頁 200 但沒有標題 | 作者網站 textbook、concept 兩頁＋Google 圖書（14 節） |
| AI Engineering（Huyen 2025） | O'Reilly 商品頁 GET 403（Access Denied） | 作者的 GitHub 資源庫與 ToC.md（8c 節） |
| Lean Analytics（Croll & Yoskovitz 2013） | O'Reilly 商品頁 GET 403（Access Denied） | 作者網站＋Google 圖書（13b 節） |
| What is MoSCoW Prioritization?（DSDM） | 試過三個舊路徑：拼錯的 `dsdm-project-framework/moscow-prioririsation.html` 與 `resource/moscow-prioritisation.html` 回 404；拼對的 `dsdm-project-framework/moscow-prioritisation.html` 回 200 並轉址到現行頁 | agilebusiness.org/resource/what-is-moscow-prioritization/（4 節） |
| 16 Startup Metrics（a16z） | a16z.com/16-metrics/ 404 | a16z.com/16-startup-metrics/（12b 節） |
| Presidio 文件 | microsoft.github.io/presidio 顯示「This page has moved」；github.com/microsoft/presidio 轉到 data-privacy-stack/presidio | presidio.dataprivacystack.org（3a 節） |
| Continuous Discovery Habits | producttalk.org/books/ 404 | 作者出書公告頁＋Google 圖書（1 節） |
| People + AI Guidebook 各章 | 章節路徑與不存在的路徑都回同一份 HTTP 200 頁面（2026-12-03 測試），無法證明子頁存在 | 只列首頁（15a 節） |

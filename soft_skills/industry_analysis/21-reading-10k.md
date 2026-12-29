# Ch 21 — 讀年報／10-K 的方法

> 10-K 是上市公司**最完整、最可信**的資訊來源。但動輒上百頁的文件，新手讀到頭昏眼花、抓不到重點。這一章教你**哪幾段必看、哪幾段跳過、怎麼高效率地從一份 10-K 抽出你做投資判斷需要的東西**。

## 為什麼 10-K 是聖經

**10-K 有三個特質**，是其他資訊來源沒有的：

1. **公司自己揭露**：不是分析師猜的、不是媒體寫的
2. **法律責任**：CEO 與 CFO 要簽署認證，財報要經會計師查核；誤導陳述可能導致訴訟、罰款，蓄意造假甚至會坐牢
3. **全面性**：財務、業務、風險、競爭、未來計畫都涵蓋

**你從 10-K 讀到的資訊品質**，通常勝過轉述它的文章。但它仍然是公司寫的，用詞會往好的方向偏，要跟數字對照著讀。

## 10-K 的結構

每一份美股公司的 10-K 都按 SEC 規定的標準結構：

```
Part I
  Item 1: Business — 業務描述
  Item 1A: Risk Factors — 風險因素
  Item 1B: Unresolved Staff Comments
  Item 1C: Cybersecurity — 網路安全風險管理與治理（2023 年底起新增）
  Item 2: Properties — 重要資產
  Item 3: Legal Proceedings — 訴訟
  Item 4: Mine Safety Disclosures

Part II
  Item 5: Market for Registrant's Common Equity
  Item 6: [Reserved]
  Item 7: MD&A — Management's Discussion and Analysis
  Item 7A: Quantitative and Qualitative Disclosures About Market Risk
  Item 8: Financial Statements and Supplementary Data
  Item 9: Changes in and Disagreements with Accountants
  Item 9A: Controls and Procedures
  Item 9B: Other Information
  Item 9C: Disclosure Regarding Foreign Jurisdictions that Prevent Inspections

Part III
  Item 10: Directors, Executive Officers and Corporate Governance
  Item 11: Executive Compensation
  Item 12: Security Ownership
  Item 13: Certain Relationships and Related Transactions
  Item 14: Principal Accountant Fees and Services

Part IV
  Item 15: Exhibits, Financial Statement Schedules
  Item 16: Form 10-K Summary（自願填寫）
```

兩個容易卡住的地方：

- **Item 6 是空的**。這裡以前放五年財務摘要，SEC 在 2021 年取消這項要求，所以長期趨勢要自己從多年的 10-K 拼起來。
- **Part III 常常只有一句話**，請你去看 Proxy Statement。只要公司在會計年度結束後 120 天內送出 Proxy，就可以用引用的方式帶過 Item 10–14。

**看起來嚇人**，但做投資分析時，先看幾個重點段就夠用。

## 閱讀優先順序

我建議這個優先順序：

### 第一輪：30 分鐘快速掃描

1. **Item 1: Business** — 看公司做什麼
2. **Item 7: MD&A** — 讀重點摘要部分
3. **Item 8: Financial Statements** — 看三大表的第一頁

### 第二輪：1–2 小時深入

4. **Item 1A: Risk Factors** — 看公司自認的風險
5. **Item 7: MD&A 完整版** — 理解數字背後的故事
6. **Item 8 的 Notes** — 附註（隱藏金塊）

### 第三輪（只對核心持股）：4+ 小時

7. Properties、Legal、Corporate Governance、Compensation 等

你不用每一頁都看完。**80/20 法則**：你 20% 的時間讀的東西，貢獻 80% 的洞察。

## Item 1: Business — 必讀

這是 10-K 的「**公司導覽**」。你可以在這一部分得到：

### 必須找到的資訊

1. **公司做什麼（能用一句話概括）**：
   - Apple（FY2023 10-K）：設計、製造並行銷智慧手機、個人電腦、平板、穿戴裝置與配件，並銷售各種相關服務
   - 台積電（在美國交的年報是 **20-F**，不是 10-K）：提供半導體晶圓製造服務

2. **主要業務區塊**（Segments）：
   - Amazon：North America、International、AWS
   - Apple：美洲、歐洲、大中華、日本、其他亞太。Apple 的正式部門是**地區**，iPhone、Mac、Services 是產品類別，不是部門
   - 部門的分法反映管理層怎麼管公司，也決定你查得到哪些獲利數字

3. **主要產品與服務**：
   - 詳細列舉公司的產品線

4. **客戶**：
   - 有主要客戶集中度嗎？
   - 例：台積電 2025 年最大客戶佔營收 19%（2023 年是 25%）。年報不點名，外界普遍認為 2023 年的最大客戶是 Apple

5. **供應商**：
   - 依賴哪些供應商？

6. **競爭**：
   - 主要競爭對手
   - 公司的競爭優勢描述

7. **智慧財產 / 專利**：
   - 依賴哪些專利？
   - 專利到期時間

8. **員工人數**：
   - 反映公司規模與組織

### 閱讀技巧

- **先看目錄**：大多數 10-K 有很清晰的 section heading
- **找 "segment"、"geographic"**：業務與地理拆分
- **找 "competition" 段**：公司自認的競爭狀況

### 這一段的價值

Item 1 讓你**快速建立對公司的全景認識**。讀完應該能用三句話講清楚這家公司在做什麼、賺誰的錢、主要靠什麼活。

### 實例：Apple FY2023 10-K 的 Item 1

（會計年度到 2023 年 9 月 30 日為止）

Apple 的 Item 1 只有大約 4 頁，會告訴你：

- 五大產品與服務類別各包含什麼
- 五個地區部門怎麼劃分
- 銷售通路：直接銷售佔 37%，透過電信商、經銷商等間接銷售佔 63%
- 競爭方式：各產品線面對的競爭壓力，但不逐一點名對手
- 智慧財產、供應鏈、員工人數（約 16.1 萬名全職等效員工）

**營收數字不在 Item 1**，要翻到 Item 7（MD&A）和 Item 8 的附註：

- 總營收 3,833 億美元
- 產品類別：iPhone 2,006 億、Services 852 億、Wearables + Home + Accessories 398 億、Mac 294 億、iPad 283 億
- 地區：美洲 42%、歐洲 25%、大中華 19%、日本 6%、其他亞太 8%

Item 1 加上 MD&A 的這兩張表，不到 10 頁，就能建立對 Apple 的基本輪廓。

## Item 1A: Risk Factors — 很重要但要會讀

### 它是什麼

公司自己列出**重大風險**。長度差很多，常見 10–20 頁以上；Apple FY2023 約 11 頁。超過 15 頁時，SEC 要求公司在前面附上兩頁以內的摘要，可以先讀那份摘要。

### 為什麼重要

1. **法律要求揭露重大風險**：漏掉可能引來訴訟或 SEC 追問
2. **公司有動機多寫**：寫得越完整，出事時的法律風險越低。也因為這樣，「有寫」不代表「很可能發生」
3. **幫你發現沒想到的風險**

### 怎麼讀（不必全讀）

**先注意變化**：

- 看**今年 vs 去年**的風險因素，哪些是新增的？哪些措辭變嚴厲了？
- 新增的風險往往是最有意義的

**典型新增風險**：
- 新冠出現 → 2020 各公司加入 "pandemic risks"
- 地緣政治變化 → 2022–2024 加入 China risks、supply chain risks
- AI 時代 → 2023–2024 很多公司加入 AI-related risks

### 警訊詞彙

一些語氣特別強烈的詞要注意：

- **"Material adverse effect"**（重大不利影響）
- **"Could significantly impact"**：可能嚴重影響
- **"We may not be able to"**（我們可能無法）

這些詞幾乎每份 10-K 都有，單獨出現不算警訊。真正要注意的是**變化**：從「可能發生」（could）改成「已經發生」（has / have experienced），或同一個風險突然多寫了具體的客戶、地區、金額。

### 不該看的

- 所有公司都有的**套版風險**：利率、匯率、法規、自然災害 — 這些大多是法律建議的模板，意義不大。SEC 要求把這類通用風險放在最後的「General Risk Factors」標題下，看到這個標題就可以加快速度
- 過於模糊的風險（「競爭可能加劇」）— 這等於沒說

### 實例：重要的新增風險

**假設**你看某家科技公司 2023 年新增這條：

> "We depend on TSMC for the manufacture of our most advanced chips. Any disruption at TSMC or in Taiwan could materially impair our ability to deliver products."

這是**非常有意義**的新揭露。它告訴你：

- 這家公司有台積電依賴
- 有地緣政治敏感性
- 公司自己認為這是重要風險

這類揭露比新聞標題更有份量，因為公司自己承認了。

## Item 7: MD&A — 本命王牌

**MD&A**（Management's Discussion and Analysis of Financial Condition and Results of Operations）是 10-K 的**最有價值的敘事部分**。

### 它包含什麼

- **過去一年業績的解釋**：為什麼營收/利潤變多或變少
- **業務趨勢**：公司自己怎麼看各項業務的狀況
- **未來展望（有限）**：法律限制不能承諾，但會給方向性描述
- **關鍵營運指標（KPIs）**：公司自己強調的非財務指標

### 怎麼讀

**1. 先看 overview 或 executive summary**（通常在 MD&A 開頭）

這兩三頁會把整年最重要的事壓縮掉。**一個好的 executive summary 就是給投資人的「摘要」**。

**2. 業務區塊分析**

拆看每個業務區塊：
- 營收變化的原因
- 毛利率變化的原因
- 關鍵 KPI 的變化

**3. 現金流討論**

公司會解釋營業現金流的變化、投資活動、融資活動。

**4. 流動性（Liquidity）**

公司手上現金多少、債務多少、到期時間、信貸額度。

### 一個有用的讀法：比較 YoY 與 QoQ

這兩個比較出現在不同的文件：

- **YoY**（Year-over-Year）：跟去年同期比。10-K 的 MD&A 是**全年對全年**，10-Q 通常是本季對去年同季
- **QoQ**（Quarter-over-Quarter）：跟上一季比。10-K 裡通常看不到，要看 10-Q 或法說會。SEC 從 2021 年起允許 10-Q 改用上一季來比較，所以先看清楚公司比的是哪一季

**留意哪些指標在加速、哪些在減速**。加速/減速是趨勢的早期訊號。

### 實例：Costco FY2023 10-K 的 MD&A

Costco 的 MD&A 很適合練習，它會告訴你（會計年度到 2023 年 9 月 3 日為止）：

- **Membership fee revenue**：會員費 45.8 億美元，年增 8%（這是 Costco 核心指標之一）
- **Comparable sales growth**：同店銷售成長 3%，前一年是 14%（零售業核心指標）
- **Membership renewal rate**：續會率，美加 92.7%、全球 90.4%（客戶忠誠度）

另外在 Item 1 可以找到 **Executive Member**（高級會員）的比重：佔付費會員 45.4%，卻貢獻全球銷售額約 73%。

**把這幾個數字放在一起**，你就看得出 Costco 靠續會率和高級會員撐起整個模式。

## Item 8: Financial Statements — 看數字

### 讀的順序

1. **損益表** — 營收、毛利、利潤的趨勢。一份 10-K 通常只有 3 年損益表和 2 年資產負債表（小型公司可以只放 2 年），想看 5 年以上要再找前幾年的 10-K
2. **資產負債表** — 資產結構、債務水準、股東權益
3. **現金流量表** — 營業、投資、融資現金流
4. **附註（Notes）** — **隱藏金塊在這裡**

### 附註（Notes）

附註是 10-K 最被忽略但最有深度的部分。長度從二十幾頁到上百頁都有。

**重要附註**：

1. **Significant Accounting Policies**：公司用什麼會計方法
2. **Revenue Recognition**：如何認列營收（特別是 SaaS 公司複雜）
3. **Segment Reporting**：業務分部詳細財務
4. **Stock-based Compensation**：股票選擇權給多少
5. **Income Taxes**：稅負狀況
6. **Leases**：租賃負債
7. **Commitments and Contingencies**：未來承諾、訴訟風險
8. **Subsequent Events**：年後發生的大事

**對分析師最有用的附註**：

- **Segment Reporting**：讓你看到各部門的營收與獲利差異（Apple 的產品與服務毛利率則寫在 MD&A：FY2023 產品 36.5%、服務 70.8%）
- **Revenue Recognition**：判斷營收的品質（真實收到錢？還是只是帳面）
- **Stock-based Compensation**：對現金流的隱藏影響（美股科技公司常見）

### 注意：Stock-based Compensation（SBC）

這是**很多科技公司財報的隱藏費用**。

**案例**：某 SaaS 公司：
- GAAP 淨利：-$200M（虧錢）
- Adjusted（non-GAAP）淨利：+$500M（賺錢）
- 差別：$700M 的 SBC

很多公司會用 non-GAAP 指標（排除 SBC）來美化財報。**但 SBC 是真實成本** — 它稀釋了股東的持股比例。

**判斷**：看公司的 **Free Cash Flow 減去 SBC**。SBC 不花現金，所以自由現金流會看起來比較好。如果 SBC 佔營收 20–30%，它的 non-GAAP 獲利和自由現金流都要打很大的折扣（GAAP 淨利已經扣掉 SBC）。

## Item 11: Executive Compensation — 偵察管理層

### 為什麼看薪酬

**薪酬結構告訴你管理層的激勵方向**。（10-K 的 Item 11 通常只寫「參見 Proxy Statement」，實際內容要到下一節講的 DEF 14A 去找。）

- 薪酬大部分是基本薪 → 管理層追求穩定
- 薪酬大部分靠股票 → 管理層追求股價
- 股票獎勵的績效條件是什麼？（EPS？營收？ROIC？）

**最好的薪酬設計**：

- 基本薪合理（不過度）
- 股票獎勵與**長期績效**綁定（例如 3–5 年的 TSR vs peers、或 ROIC 目標）
- 高層持股比例顯著（skin in the game）

**最糟的薪酬設計**：

- 基本薪極高
- 股票獎勵只看短期 EPS 成長（公司買回庫藏股就能墊高 EPS，不需要真的多賺錢）
- 管理層自己不持股

### 看薪酬比例

比較：

- CEO 薪酬 vs 公司淨利
- CEO 薪酬 vs 中位員工薪酬（Dodd-Frank 規定必須揭露 pay ratio）

**怎麼判斷高低**：沒有公認的門檻，要跟同業比。參考值：S&P 500 公司 2025 年的薪酬比中位數是 198 倍（AFL-CIO 統計）。零售、餐飲業兼職員工多，比例天生偏高，跨產業比較會誤導。比例遠高於同業、公司業績又差，才是該追問的訊號。

**規則可能改變**：SEC 在 2026 年 11 月提案大改薪酬揭露，包括縮減要揭露的高階主管人數、改變薪酬比的算法。截至 2026 年 12 月還是提案，2027 年的 Proxy Statement 仍照現行規定。

## Proxy Statement（DEF 14A）

不是 10-K 的一部分，但也很重要。**Proxy Statement**（委託書）是給股東開會用的文件，包含：

- 詳細薪酬資訊
- 董事會成員背景
- 股東提案
- 公司治理政策

**搭配 10-K 讀**，對管理層與治理的理解會完整。

## 10-K 閱讀的四個技巧

### 技巧一：用 Ctrl-F

10-K 是搜尋友善的文件（PDF 或 HTML）。直接搜關鍵字：

- "backlog"（訂單積壓）
- "churn rate"（流失率）
- "customer concentration"
- "inflation"
- "pricing"
- "margin"
- 你關心的任何主題

### 技巧二：多年比較

**同一家公司連續讀 3 年的 10-K**，比單獨讀一年多 10 倍的洞察。

- 業務描述變了？
- 風險因素有新增或移除？
- KPI 定義有調整？
- 管理層的語氣變了？

這些比較會告訴你公司的**軌跡**。

### 技巧三：和法說會對照

10-K 是書面的正式文件。**法說會逐字稿**（下一章談）是公司的口語版本。

兩者通常一致，但偶爾會有微妙差異 — 法說會上 CEO 會說一些 10-K 寫不下的話（樂觀的展望、八卦式的評論）。**兩者相互參照**，對公司的理解最深。

### 技巧四：先看、後聽

讀一家公司時：

1. **先讀 10-K**：建立事實基礎
2. **然後聽法說會**：看管理層怎麼講、投資人怎麼質疑
3. **最後看外部分析**：分析師報告、媒體、評論

這個順序讓你**先建立自己的理解**，再用外部分析驗證 — 不是被外部分析洗腦。

## 10-K 的時間性

**時機**：

- **10-K 的期限依公司規模而定**，從會計年度結束日起算：大型公司（large accelerated filer）60 天、中型（accelerated filer）75 天、其他 90 天
- 會計年度到 12 月底的公司，大型的在 3 月初以前、最小的在 3 月底左右交齊
- **不是每家公司都用曆年**：Apple 的年度在 9 月底結束，10-K 約在 11 月初；Costco 的年度在 8 月底或 9 月初結束，10-K 約在 10 月
- **季報**（10-Q）只有 Q1、Q2、Q3，期限是季末後 40 或 45 天；Q4 併在 10-K 裡
- **外國公司**（例如台積電）交 20-F，期限是年度結束後 4 個月

**規則可能改變**：SEC 在 2026 年 5 月提案，讓公司自願選擇用半年報（Form 10-S）取代三份 10-Q；同月另一份提案要調整公司規模分級。截至 2026 年 12 月，查到的資料都還停在提案階段。

**投資時該用最新的**。但對於**結構性分析**，去年的 10-K 依然很有價值。

## 台股年報的差異

台股的年報與美股的 10-K 涵蓋的內容類似，但有些差別：

- **年報和財務報告是兩份文件**：財務報告先出，實收資本額 100 億元以上與金融業公司的 2025 年度財報期限是 2026 年 3 月 16 日，其他公司是 3 月 31 日；年報則在股東常會前上傳，現行規定上市櫃公司是 14 天前。兩份都在公開資訊觀測站
- **客戶集中度有固定格式**：佔進貨或銷貨 10% 以上的供應商和客戶要列出金額與比例，但契約不准揭露時可以用代號，所以常看到「甲客戶」「A 公司」
- **解釋通常較少**：對競爭和業績變化的文字說明，往往比美股的 MD&A 短（這是一般印象，各公司差異很大）

**建議**：如果你分析台灣公司，**同時看國外類似公司的文件**能填補很多空缺。例如分析台積電，可以對照 Intel 的 10-K。三星電子沒有在美國申報 10-K，要看它自己的事業報告書（韓國 DART 系統或公司 IR 網站的英文版）。台積電自己的 20-F 也比一般台股年報詳細。

## 數字來源

2026-12-29 查證：

- **SEC 文件**：Form 10-K 官方表格（項目編號、申報期限、120 天規定）、Apple FY2023 10-K、Costco FY2023 10-K、SEC 半年報提案頁面（S7-2026-15）
- **台灣法規**：公開發行公司年報應行記載事項準則（2025-12-19 修正版）
- **看到的是摘要或轉述，還沒逐字核對原文**：Regulation S-K 第 105、303 項的細節；2026 年 5 月的公司分級提案與 11 月的薪酬揭露提案（律師事務所說明）；10-Q 的 40／45 天期限；財報要附幾年；Item 1C 的生效日；AFL-CIO 薪酬比；台股 2025 年度財報期限
- **依一般規定寫的，這次沒有找到原文核對**：20-F 的 4 個月期限（只看到申報日曆上的 4 月 30 日）、三星的申報方式

## 自我檢核

- [ ] 我知道 10-K 的標準結構（Part I–IV，各個 Item）。
- [ ] 我知道閱讀優先順序：Item 1 → Item 7 → Item 8 → Item 1A → Notes。
- [ ] 我知道 10-K 的申報期限，也知道外國公司交的是 20-F。
- [ ] 我會用 MD&A 理解財報數字背後的故事。
- [ ] 我會留意 Risk Factors 中的新增項目（通常最有意義）。
- [ ] 我知道 Stock-based Compensation 是真實成本，要納入分析。
- [ ] 我會從 Executive Compensation 看管理層的激勵方向。
- [ ] 我會連續讀同一家公司 3 年的 10-K 看趨勢。

下一章講法說會 — 當 CEO 公開面對分析師的壓力時，你能學到什麼。

→ [Ch 22 法說會與逐字稿：聽 CEO 怎麼閃問題](./22-earnings-calls.md)

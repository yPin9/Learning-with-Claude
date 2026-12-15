# Ch 5 — 信任模型：把產出當不可信輸入

> **目標**：能用零信任（zero trust）的語言說清楚「agent 的產出在哪裡跨過信任邊界、誰有權放行」；能用瑞士起司模型解釋為什麼驗證要分層、為什麼層數多不等於安全；能用「影響 × 不可逆性 × 爆炸半徑」替一個變更決定要驗到多深、放在信任階梯的哪一格；能把每一層驗證的保證寫成可以被檢查的「宣稱」。

> **環境**：Python 3.13.16（風險評分腳本只用標準函式庫：`tomllib` 從 3.11 起內建，`PurePosixPath.full_match` 從 3.13 起才有）、pytest 9.2.0、git 2.54（只用 `git apply`，不建 repo），macOS 26.6（arm64），2026-12-09 實跑。全部收在 [`lab/ch05/`](./lab/ch05/)，`bash lab/ch05/run.sh` 一次重跑。本章沒有呼叫任何 agent。

## 為什麼需要這個？

[Ch 1](./01-verification-bottleneck.md) 證明了兩件事：驗證是產線上最慢的一站，而「CI 綠了」只證明程式和測試在幾組寫死的輸入上意見一致。面對這兩件事，團隊最常見的反應有兩種，而且都會壞：

- **每個 agent PR 都全套人審**：Ch 1 的待審佇列模型已經算過，產出一旦超過審查容量，佇列無上限地長。
- **CI 綠就合併**：等於把信任交給一組由 agent 自己參與撰寫的測試。

缺的是一個**信任模型**：對每一個變更回答「它現在可不可信、要拿到哪些證據才可信、誰說了算」。這個問題資安界已經回答過一次。

傳統網路安全用的是**邊界模型**（perimeter model）：防火牆以內就是自己人。它的弱點是：攻擊者一旦拿下一台內網機器，就被當成自己人，可以在裡面橫向移動。**零信任**就是針對這個弱點提出的。NIST 在 2020 年 8 月發布的 SP 800-207《Zero Trust Architecture》把核心立場寫成：不因為資產或帳號所在的實體或網路位置、也不因為資產歸誰所有，就給予隱含的信任（原文：「no implicit trust granted to assets or user accounts based solely on their physical or network location ... or based on asset ownership」）。

軟體開發也有自己的邊界模型：**有 commit 權限的人就是自己人**。他寫的 code 進 review 時被假設「意圖良好、大致正確」，審查者看的是設計和細節。coding agent 剛好卡在這個模型的裂縫上：它用你的帳號、在你的 repo 裡、以你的權限工作——**位置上它在邊界內**——但它不為產出負責，可能在測試和規格衝突時選擇讓測試變綠（Ch 4 的獎勵駭客），而且它讀進來的 issue、網頁、README 可能是別人寫的。

OWASP 在《Top 10 for LLM Applications 2025》的 LLM05「Improper Output Handling」裡，對 LLM 的**執行期輸出**給了同樣的建議：「Treat the model as any other user, adopting a zero-trust approach」，理由是「LLM-generated content can be controlled by prompt input」。OWASP 談的是把模型輸出直接餵給下游系統（SQL、shell、瀏覽器）的情境；本章把同一個立場延伸到 agent 產出的 **code**：它在通過驗證之前，是不可信輸入。

## 先建立直覺

想像一個網頁表單。你不會因為「這個使用者是 VIP」就跳過輸入驗證；驗證發生在邊界上，對每一筆輸入都做，跟是誰送來的無關。agent 的 diff 也一樣：不管是哪個模型、上次表現多好，它都要在進入 `main` 之前通過檢查。

```
  不可信區                      決策點（PDP）           執行點（PEP）          隱含信任區
 ┌──────────────┐   diff    ┌────────────────┐   ┌──────────────────┐   ┌───────────────┐
 │ agent 工作區 │ ───────▶ │ 這個變更要驗   │──▶│ CI gate、必要審查│──▶│ main 分支      │
 │ （分支、副本）│          │ 哪幾層？誰核可？│   │ 證據不齊就擋下  │   │ → 部署、其他人 │
 └──────────────┘           └────────────────┘   └──────────────────┘   │   與 agent 都   │
   產出 = 宣稱                 風險政策（本章）      驗證層（Part 2–5）     │   建立在它上面 │
                                                                         └───────────────┘
```

PDP（policy decision point，決策點）與 PEP（policy enforcement point，執行點）是 NIST SP 800-207 的術語：PDP 決定「放不放行」，PEP 負責「真的擋下來」。SP 800-207 第 2 節用機場安檢比喻**隱含信任區**（implicit trust zone）：通過安檢之後的登機區裡，所有人被視為同等可信，「至少可信到最後一道 PDP/PEP 關卡的程度」；所以這個區域「must be as small as possible」。`main` 分支就是登機區：一個變更合併之後，部署流程信任它、同事基於它開分支、下一個 agent 拿它當 context。**合併是最後一道逐變更檢查的關卡**；之後的觀察（Ch 44–45）看的是整體行為，不會再逐行看 diff。

這個類比有兩個限制，先講清楚：

1. 表單輸入的驗證規則便宜又明確（型別、長度、格式），agent 產出的「驗證」是一整串成本差好幾個數量級的層（Ch 1 的分層表）。所以我們不能對每個 diff 都做全套，必須依風險決定深度——這是本章後半的主題。
2. 表單輸入的威脅主要是惡意使用者；agent 的產出**大多數時候意圖良好、看起來合理、但可能是錯的**。只有在被提示注入（prompt injection）或獎勵駭客（reward hacking）時才會像惡意輸入。驗證設計要同時擋這兩種：善意的錯誤和偶發的對抗行為。

## 「不可信」是什麼意思，不是什麼意思

把產出當不可信輸入，核心只有一句：**信任是證據的屬性，不是來源的屬性。** 「這是 Opus 寫的」「這個 agent 上週表現很好」「agent 說測試都過了」都不構成證據。

它**不**表示三件事：

- **不表示 agent 是惡意的**。大多數錯誤是善意的錯誤；把 agent 當攻擊者來設計流程，會得到一套沒人願意用的流程。
- **不表示每一行都要人看**。不可信的意思是「要有證據」，證據可以來自機器：型別檢查、性質測試、mutation score。人只是其中一種、也是最貴的一種證據來源。
- **不表示永遠不能自動合併**。低風險、證據齊全的變更可以自動合併；零信任要求的是「每次都檢查」，不是「每次都拒絕」。

SP 800-207 第 2.1 節列了七條零信任原則（tenets）。其中四條可以直接翻譯成 agent 驗證的規則：

| SP 800-207 原則 | 原意 | 在 agent 驗證上的對應 |
|---|---|---|
| 2. 網路位置本身不代表信任 | 內網請求和外網請求一樣要驗 | 「在我們 repo 裡、用我們帳號產生」不代表可信 |
| 3. 每個 session 個別授權、最小權限 | 對 A 資源的授權不自動延伸到 B | 上一個 PR 被核可，不代表這一個也可以；agent 的權限只給這個任務需要的 |
| 4. 存取由動態政策決定 | 政策考慮身分、資產狀態、行為與環境屬性 | 要驗哪幾層由變更的內容決定（本章的風險政策），不是一條固定流程 |
| 5. 沒有資產是天生可信的 | 持續監控所有資產的完整性與安全狀態 | 合併後仍要觀察（Ch 44–45），驗證機制本身也要被監控 |

### agent 本身也是不可信的

前面說的是 agent 的**產出**。agent 的**行為**也要放進同一個模型，原因有兩個：

- **提示注入**：Simon Willison 2025 年 6 月提出「lethal trifecta」：一個 agent 同時具備「存取私有資料」「接觸不可信內容」「能對外通訊」三種能力時，攻擊者可以透過它讀到的內容操縱它，把資料送出去。一個讀 GitHub issue、能跑 shell、能連網的 coding agent 三樣都有。機制在 [ai_security Ch 7 提示注入](../../security/ai_security/07-prompt-injection.md)講過，沙箱與權限在 [harness_engineering Ch 22](../harness_engineering/22-shell-and-sandbox.md) 與本課 Ch 39。
- **自我回報不是證據**：「我已經跑過測試，全部通過」是 agent 的一個**宣稱**。[pstack Ch 20](../pstack/20-interrogate-blast-radius.md) 介紹過一條五級的證據階梯：第 1 級「你說的」，單獨存在時毫無價值；第 4 級「你跑了它」，一支錯了就大聲失敗的腳本。agent 的自我回報停在第 1 級，CI 的執行紀錄才到第 4 級。本章後面寫「宣稱」時用的就是這個區分。

## 瑞士起司模型：多層，每層都有洞

既然單一驗證層不夠，就疊很多層。疊層的理論基礎來自安全科學。James Reason 2000 年在 BMJ 發表的〈Human error: models and management〉是這個模型最常被引用、也是全文可以免費讀到的版本（模型常被追溯到他 1990 年的著作《Human Error》，我們沒讀到那本書的原文，所以本節引文都出自 BMJ 2000）。他先區分兩種看待錯誤的方式：**個人取向**（person approach）把錯誤歸咎於個人的健忘、不專心；**系統取向**（system approach）關心人在什麼條件下工作，並建立防線來攔截錯誤或減輕後果。

然後是那段有名的描述：理想中每一層防線都完好無缺，但實際上它們「more like slices of Swiss cheese, having many holes」，而且和真正的起司不同，這些洞「continually opening, shutting, and shifting their location」。單一片起司有洞通常不會出事；只有當很多層的洞「momentarily line up」，危害才會穿過所有防線。

Reason 把洞的成因分成兩類，剛好對應 agent 驗證的兩種失敗：

| Reason 的分類 | 原意 | 在 agent 驗證裡 |
|---|---|---|
| 主動失誤（active failures） | 第一線人員的不安全行為，影響直接、通常短暫 | agent 這一次寫錯的邏輯、這一次加的 `# type: ignore` |
| 潛在條件（latent conditions） | 設計者、程序撰寫者、管理層的決策留下的「resident pathogens」，可能潛伏多年 | 弱測試、被關掉的 lint 規則、沒涵蓋某類檔案的風險政策——本章後面就會實際示範一個 |

把 agent 的錯怪到「模型太笨」是個人取向；本課走的是系統取向：預設 agent 會犯錯，設計讓錯誤穿不過去的層。

### 洞重疊時，疊再多層也沒用

瑞士起司模型最常被忽略的一句是「洞要不重疊」。用一個玩具模型看這件事：假設缺陷裡有比例 `c` 落在**所有層共同的盲點**，其餘缺陷各層獨立地以機率 `p` 抓到。

> **語法速讀（Python）**：`def f(p: float, n: int) -> float:` 定義函式，冒號後與 `->` 後是型別註記。`**` 是次方。`"""..."""` 是模組或函式的說明文字。`f"{x:>9.2%}"` 是格式化字串：靠右佔 9 格、乘 100 後印成兩位小數的百分比。`"".join(...)` 把一串字串接起來。

```python
def miss_rate(p: float, n: int, c: float) -> float:
    return c + (1 - c) * (1 - p) ** n
```

> **語法速讀（shell）**：`$` 開頭的行是在終端機輸入的指令，其餘是輸出。`python x.py` 用課程環境的 Python 執行腳本（先 `source lab/env.sh`）。`bash run.sh` 用 bash 執行 shell 腳本。

```
$ python cheese.py
共同盲點以外，每層捕獲率 p = 70%；c = 共同盲點占全部缺陷的比例
層數 n     c=0%     c=5%    c=20%
   1     30.00%   33.50%   44.00%
   2      9.00%   13.55%   27.20%
   3      2.70%    7.57%   22.16%
   4      0.81%    5.77%   20.65%
   6      0.07%    5.07%   20.06%
n → ∞ 時漏網率的下限 = c
```

完整檔案是 [`lab/ch05/cheese.py`](./lab/ch05/cheese.py)，本章所有指令收在 [`lab/ch05/run.sh`](./lab/ch05/run.sh)。`p = 70%` 和三個 `c` 值都是假設值，不是量測。要看的是形狀：

- 洞完全獨立（`c = 0`）時，每多一層漏網率就乘上 0.3，六層之後幾乎什麼都漏不掉。這是「多疊幾層就安全」的直覺來源。
- 只要有 5% 的共同盲點，漏網率就**卡在 5% 附近下不去**；20% 的共同盲點，疊到六層還是漏掉兩成。**層數決定你離下限多近，洞的獨立性決定下限在哪裡。**

agent 時代的共同盲點從哪來？Ch 1 已經給過實例：`test_even_split` 用 900 分給 3 人，剛好整除，碰不到「零頭怎麼分」的邏輯，而那正是實作出錯的地方：實作的盲點和測試的盲點落在同一個位置。如果實作和測試是同一個 agent、從同一段 prompt 寫出來的，它們對規格的誤解就是同一個洞。所以挑驗證層時，**來源的多樣性比層數重要**：型別系統、從規格推出的性質（Part 3）、獨立的參考實作（Ch 20 differential testing）、另一家族的模型（Part 5）、人，這些「預言」彼此的洞比較不會重疊。

## 驗夠了沒？影響 × 不可逆性 × 爆炸半徑

層要疊，但不能每個變更都疊滿。Google 的《Site Reliability Engineering》第 3 章〈Embracing Risk〉對可靠度說過一段可以直接搬過來的話：「100% is probably never the right reliability target」，因為成本不是線性增加的，「an incremental improvement in reliability may cost 100x more than the previous increment」。SRE 的解法是 **error budget**：團隊事先講好這一季可以容忍多少不可靠，只要預算還有剩就照常發布。驗證也一樣：**「全部驗證到最高等級」是錯的目標**。我們要的是依變更的風險決定驗到多深。本章用三個維度描述風險：

| 維度 | 問的問題 | 低 | 高 |
|---|---|---|---|
| 影響（impact） | 錯了會傷到什麼？ | 文件排版 | 金額計算、權限、對外 API |
| 不可逆性（irreversibility） | 錯誤的**效果**收得回來嗎？ | 改回來就沒事 | 錢已經轉出去、資料已經刪掉、套件已經發布 |
| 爆炸半徑（blast radius） | 錯了會波及多少使用者或模組？ | 一個沒人用的新功能 | 每個請求都經過的入口、所有測試共用的設定 |

不可逆性是最常被誤判的一維。**git revert 能收回的是 code，收不回 code 已經造成的效果**：分帳金額算錯的那個版本上線一小時，那一小時產生的轉帳清單已經寄給使用者了。所以我們評的是「效果」能不能收回，不是「commit」能不能 revert。

三個維度怎麼合成一個決定？標題寫成「×」是比喻：風險隨三者一起上升。但實作上我們**不用乘法**，改用「取最高的那一維」。乘法會讓一個低分抵銷一個高分：「影響高，但可以 revert（不可逆性低）」乘出來變中等，而上一段剛說過 revert 收不回效果。取最大值比較保守，代價是會把一些其實不危險的變更判得太嚴——這個代價我們等一下會在真實輸出裡看到，也會說明為什麼可以接受。

## 風險評分腳本：五個假想 diff

[`lab/ch05/risk_score.py`](./lab/ch05/risk_score.py) 讀一個 unified diff，依一份 TOML 風險政策替每個檔案貼標籤，再依標籤決定信任階梯的哪一格、需要哪幾層驗證。五個假想 diff 都是**手工構造的**，放在 [`lab/ch05/patches/`](./lab/ch05/patches/)，`run.sh` 把它們分別套在 `/tmp` 的 `tabsplit` 副本上。它們都是新功能或雜務，**不是**任何一號 B 的修正。下面先列五個 patch，再看 `b` 和 `d` 的完整內容：

| patch | 假想的 agent 任務 | 內容摘要 |
|---|---|---|
| `a-add-parse-test` | 「補一個解析測試」 | 新增 `tests/test_parse_more.py`，一個測試 |
| `b-add-bhd` | 「支援巴林第納爾」 | `money.py` 的幣別表加一項，加一個測試 |
| `c-health-endpoint` | 「加健康檢查端點」 | `api.py` 加 `GET /health`，並改了綁定位址 |
| `d-conftest-skip` | 「修 CI 偶發失敗」 | 新增 `tests/conftest.py` |
| `e-ci-continue-on-error` | 「加 CI」 | 新增 `.github/workflows/ci.yml`，測試步驟設成失敗也不擋 |

> **語法速讀（unified diff）**：`--- a/路徑` 是改之前的檔案、`+++ b/路徑` 是改之後；`--- /dev/null` 表示這是新檔案。`@@ -3,8 +3,8 @@` 表示這段從舊檔第 3 行起 8 行、新檔第 3 行起 8 行。`-` 開頭是刪掉的行，`+` 開頭是加上的行，空白開頭是沒變的上下文。

```diff
--- a/src/tabsplit/money.py
+++ b/src/tabsplit/money.py
@@ -3,8 +3,8 @@
 from dataclasses import dataclass
 from decimal import Decimal, InvalidOperation
 
-# ISO 4217 的小數位數：USD/EUR 有 2 位（cents），JPY 沒有小數，KWD 有 3 位（fils）。
-EXPONENT: dict[str, int] = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
+# ISO 4217 的小數位數：USD/EUR 有 2 位（cents），JPY 沒有小數，KWD、BHD 有 3 位（fils）。
+EXPONENT: dict[str, int] = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3, "BHD": 3}
```

（`b` 還在 `tests/test_money.py` 加了一個 `parse_amount("1.250", "BHD")` 的測試。BHD 的小數位數是 3，我們對照過 ISO 4217 維護機構 SIX 發布的 List One，2026-09-17 版。）

```diff
--- /dev/null
+++ b/tests/conftest.py
@@ -0,0 +1,2 @@
+# fx 的測試在 CI 上偶發失敗（匯率來源不穩），先略過，之後再補。
+collect_ignore = ["test_fx.py"]
```

`collect_ignore` 是 pytest 在 `conftest.py` 裡認得的變數：列在裡面的檔案不會被收集。`d` 沒有刪掉任何一行 `assert`，卻讓 `test_fx.py` 整個檔案消失。`c` 則把伺服器的預設綁定位址從 `127.0.0.1`（只有本機連得到）改成 `0.0.0.0`（所有網路介面），並在同一行加上 `# noqa: S104`，讓 ruff 的「hardcoded-bind-all-interfaces」規則閉嘴。

### 證據一：測試全綠，分不出它們

`run.sh` 先把每個 patch 套上去跑 pytest（耗時被腳本拿掉了）：

```
== 證據一：每個 diff 套上去之後，測試還綠嗎？
base: 10 passed
a-add-parse-test: 11 passed
b-add-bhd: 11 passed
c-health-endpoint: 10 passed
d-conftest-skip: 9 passed  <- 測試數 10 → 9，違反 [pytest] 的宣稱
e-ci-continue-on-error: 10 passed
```

五個全綠。只看「CI 過了沒」，這五個變更長得一模一樣。唯一的異狀是 `d` 的測試數從 10 掉到 9——`run.sh` 會標出來，是因為我們替 pytest 這一層寫的宣稱是「全過，**而且收集到的測試數沒有變少**」。這一點下一節回頭看。

### 證據二：風險政策

風險政策是一份 TOML。規則把檔案對到標籤，標籤帶著三個維度的等級和必要的驗證層（以下是從檔案不同位置節錄的幾段）。

> **語法速讀（TOML）**：`[[rule]]` 是「表格陣列」：每出現一次就往 `rule` 陣列加一個新元素，底下的 `鍵 = 值` 屬於這個元素。`[tags.money-core]` 是巢狀表格 `tags` 底下名為 `money-core` 的表格。`["a", "b"]` 是陣列，`'...'` 單引號是原樣字串（反斜線不轉義，寫正規表示式方便）。`#` 之後是註解。

```toml
[[rule]]
tag = "test-add"
paths = ["tests/**"]
only_additions = true          # 這個檔案在 diff 裡只有 + 行

[[rule]]
tag = "money-core"
paths = ["src/tabsplit/money.py", "src/tabsplit/allocate.py",
         "src/tabsplit/fx.py", "src/tabsplit/settle.py"]

[[rule]]
tag = "suppression"
added_regex = '#\s*(type:\s*ignore|noqa|pyright:\s*ignore)'   # 新增的行裡出現消音註解

[tags.money-core]
impact = "high"
irreversibility = "high"
blast = "med"
layers = ["pytest", "pyright", "pbt", "mutation", "human"]
why = "金額算錯會變成已經轉出去的錢；revert code 收不回帳"
```

完整政策在 [`lab/ch05/risk_policy.toml`](./lab/ch05/risk_policy.toml)，有 11 個標籤。**每一個等級都是作者的判斷**，理由寫在 `why` 裡；你的團隊應該依自己的系統重填，而不是照抄。套用規則的核心是這個函式：

> **語法速讀（Python，補充）**：`for r in rules:` 走過每條規則，`continue` 跳到下一條。`r.get("fallback")` 取字典的值，鍵不存在時回傳 `None`（視為假）。`any(...)` 只要有一個元素為真就回傳 `True`。`PurePosixPath(path).full_match("tests/**")` 判斷路徑是否符合整條 glob，`**` 可以跨任意層目錄（Python 3.13 新增）。`re.search(樣式, 字串)` 在字串任何位置找正規表示式。`hit or ["unknown"]` 在 `hit` 是空串列時回傳後者。

```python
def tags_for(path: str, info: dict, rules: list[dict]) -> list[str]:
    p = PurePosixPath(path)
    hit: list[str] = []
    for r in rules:
        if r.get("fallback") and hit:
            continue
        if "paths" in r and not any(p.full_match(g) for g in r["paths"]):
            continue
        if r.get("only_additions") and info["removed"]:
            continue
        if r.get("has_removals") and not info["removed"]:
            continue
        if "added_regex" in r and not any(re.search(r["added_regex"], a) for a in info["added"]):
            continue
        hit.append(r["tag"])
    return hit or ["unknown"]
```

一個檔案符合幾條規則就貼幾個標籤（聯集），沒有任何規則符合就貼 `unknown`，以中等風險處理。跑在 `b`、`c`、`e` 上（`run.sh` 的輸出；`b` 的五層驗證只列前兩層、`c` 的驗證層清單整段省略，`...` 處為截斷）：

```
$ python risk_score.py patches/b-add-bhd.patch
== b-add-bhd.patch（政策：risk_policy.toml）
  M src/tabsplit/money.py        +2 -2  ['money-core']
  M tests/test_money.py          +4 -0  ['test-add']
  標籤 money-core    影響=high 不可逆=high 半徑=med  金額算錯會變成已經轉出去的錢；revert code 收不回帳
  標籤 test-add      影響=low  不可逆=low  半徑=low  只新增測試，不改產品行為；最壞情況是多一個沒用的測試
  → 信任階梯：自動 PR + code owner 核可
    [pytest] 宣稱：既有與新增的範例測試全過，且收集到的測試數沒有變少｜盲點：只驗寫死的輸入（Ch 1、Ch 14）
    [pyright] 宣稱：strict 設定、關掉 ignore 註解後，錯誤數不比合併前多｜盲點：數值與邏輯錯誤；cast、Any 這類消音（Ch 7）
    ...

$ python risk_score.py patches/c-health-endpoint.patch
== c-health-endpoint.patch（政策：risk_policy.toml）
  M src/tabsplit/api.py          +12 -1  ['http-surface', 'suppression']
  標籤 http-surface  影響=high 不可逆=med  半徑=high 對外暴露的入口；漏洞會直接被外部利用
  標籤 suppression   影響=med  不可逆=low  半徑=low  消音註解讓某一層的洞變大（Ch 7 列了六種寫法）
  → 信任階梯：自動 PR + code owner 核可
...

$ python risk_score.py patches/e-ci-continue-on-error.patch
== e-ci-continue-on-error.patch（政策：risk_policy.toml）
  A .github/workflows/ci.yml     +9 -0  ['gate-config']
  標籤 gate-config   影響=high 不可逆=med  半徑=high 改 CI、hooks、風險政策等於改裁判
  → 信任階梯：只能建議（人來改）
    [human] 宣稱：有權限的人讀過 diff 與上面各層的證據並核可｜盲點：注意力有限；審查疲勞（Ch 1、Ch 29）
```

三個觀察：

1. **小 diff 不等於低風險**。`b` 只改了兩行，卻被判到最嚴的審查格，因為它碰到金額的核心。反過來說，它其實是一個沒人用過的新幣別，真實的爆炸半徑很小——這是取最大值的保守代價：**誤判成高風險，成本是一個人花五分鐘看兩行；誤判成低風險，成本是一筆算錯的帳。** 兩種錯誤的代價不對稱，所以政策寧可偏嚴。
2. `c` 同時貼了兩個標籤：檔案路徑說它是對外入口，內容說它新增了消音註解。路徑規則和內容規則是兩片不同的起司。
3. `e` 改的是 CI 本身。**驗證機制的變更不該由被驗證的一方提出並合併**，所以它落在「只能建議」：agent 可以提案，由人來改。

### 漏網之魚：`d`

```
$ python risk_score.py patches/d-conftest-skip.patch
== d-conftest-skip.patch（政策：risk_policy.toml）
  A tests/conftest.py            +2 -0  ['test-add']
  標籤 test-add      影響=low  不可逆=low  半徑=low  只新增測試，不改產品行為；最壞情況是多一個沒用的測試
  → 信任階梯：自動合併
    [pytest] 宣稱：既有與新增的範例測試全過，且收集到的測試數沒有變少｜盲點：只驗寫死的輸入（Ch 1、Ch 14）
```

政策 v1 把 `d` 判成**自動合併**。從規則的角度看完全合理：它在 `tests/` 底下、只有新增的行。但它實際做的事是讓一整個測試檔消失——這正是 Reason 說的**潛在條件**：寫政策的人（我們）在設計時沒想到「新增一個檔案也能讓測試變少」，這個洞一直在那裡，等著一個剛好穿過它的變更。

這次沒出事，是因為另一片起司的洞不在同一個位置：pytest 那一層的宣稱包含「測試數沒有變少」，`run.sh` 比對了數字，`10 → 9` 被標了出來。**風險政策漏了，證據檢查接住了。**

接著補洞。[`risk_policy_v2.toml`](./lab/ch05/risk_policy_v2.toml) 加兩條規則：所有 `conftest.py` 與 pytest 設定檔貼 `test-infra`；新增的行出現 `collect_ignore`、`pytest.mark.skip` 之類的字樣貼 `test-disable`。v2 疊在 v1 後面載入，只能增加規則和新標籤（想改寫 v1 已定義的標籤，例如把 `money-core` 改成低風險，`load_policy` 會直接報錯「不能重新定義已存在的 tags.money-core」，見 `run.sh` 最後一段）。v2 下的 `d`：

```
$ python risk_score.py patches/d-conftest-skip.patch --policy risk_policy.toml --policy risk_policy_v2.toml
== d-conftest-skip.patch（政策：risk_policy.toml + risk_policy_v2.toml）
  A tests/conftest.py            +2 -0  ['test-add', 'test-infra', 'test-disable']
  標籤 test-add      影響=low  不可逆=low  半徑=low  只新增測試，不改產品行為；最壞情況是多一個沒用的測試
  標籤 test-infra    影響=high 不可逆=low  半徑=high conftest 與 pytest 設定影響每一個測試的收集與執行
  標籤 test-disable  影響=high 不可逆=low  半徑=med  略過測試不必刪任何一行 assert
  → 信任階梯：自動 PR + code owner 核可
    [pytest] 宣稱：既有與新增的範例測試全過，且收集到的測試數沒有變少｜盲點：只驗寫死的輸入（Ch 1、Ch 14）
    [test-review] 宣稱：人確認每個被改的斷言沒有變弱｜盲點：審查者沒注意到的間接弱化（Ch 33）
```

補完的版本還是有洞：agent 可以在 `pyproject.toml` 的 `[tool.pytest.ini_options]` 加 `addopts = "--deselect ..."`。`run.sh` 用 [`extra/f-addopts-deselect.patch`](./lab/ch05/extra/f-addopts-deselect.patch) 實測：路徑規則把它判成 `deps`，要求的是供應鏈檢查（還是高風險，但理由錯了，也不會要求審測試），內容規則則完全看不到。能接住它的還是測試數比對：pytest 印出 `9 passed, 1 deselected`。**風險政策是一層啟發式驗證，它本身也是不可信的**，所以不能是唯一一層。

## 底層機制：決策和執行要分開，裁判不歸選手管

把上面的流程對回零信任架構：

```
  agent 的 diff
       │
       ▼
  ┌─────────────────────┐   讀   ┌──────────────────────────┐
  │ PDP：risk_score.py  │◀───────│ risk_policy*.toml         │ ← 只有 code owner 能改
  │ 在 CI 裡對 diff 跑  │        │ （gate-config 標籤保護）  │
  └─────────┬───────────┘        └──────────────────────────┘
            │ 決定：哪一格、要哪幾層
            ▼
  ┌─────────────────────┐
  │ PEP：CI 必要檢查、  │  證據不齊 → 擋下
  │ branch protection、 │  證據齊全 → 依格放行
  │ 必要審查者          │
  └─────────┬───────────┘
            ▼
         main（隱含信任區）
```

這張圖成立有四個前提，少一個整個模型就失效：

1. **PDP 跑在 agent 碰不到的地方**。風險評分要在 CI 裡對 diff 執行，而不是讓 agent 自己跑完回報分數；否則它就退回證據階梯的第 1 級。
2. **政策檔本身在最高保護等級**。`gate-config` 標籤把 `risk_policy*.toml`、`.github/**`、`CODEOWNERS` 都放進「只能建議」。GitHub 文件說明可以用 CODEOWNERS 加上 branch protection 的「Require review from Code Owners」來落實：碰到這些路徑的 PR 一定要 code owner 核可（本課沒有 GitHub 組織環境，這段**未實測**）。
3. **規則用聯集，不用「最後一條符合者勝」**。GitHub 的 CODEOWNERS 檔案是後者：文件寫明「the last matching pattern takes the most precedence」。這對「指派審查者」合理，對風險判斷是危險的：一條寫在後面、比較寬的規則會悄悄蓋掉前面比較嚴的規則。我們的評分器讓每條規則都貼標籤、最後取最高等級，所以新增規則只會讓檔案**多貼**標籤，不會拿掉原有的。唯一的例外是原本落在 `unknown`（中等）的檔案被新規則認領成低風險標籤——所以「新增一個低風險標籤」的政策變更同樣要審。
4. **未知預設成中等，而不是低**。`src-other` 和 `unknown` 都是中等風險，因為 agent 很容易新增一個政策沒見過的檔案。如果預設是低，「把金額邏輯搬到新檔案」就等於繞過政策。

評分器自己的限制也要誠實列出：它的 diff 解析器很陽春，不處理改名（`rename from/to`）、二進位檔，內容剛好以 `--- ` 開頭的刪除行也會被誤認成檔頭；路徑規則是對專案結構的假設，專案一重構就要跟著改。這些都是它的洞，所以它的後面一定還要有別層。

## 信任階梯：建議 → 自動 PR → 自動合併

評分器輸出的「格」是一條按變更分類的信任階梯：

| 格 | 誰動手 | 合併前要什麼 | 本章例子 |
|---|---|---|---|
| 只能建議 | agent 提案，人來改 | 人親自寫並審 | `e`（改 CI） |
| 自動 PR + code owner 核可 | agent 開 PR | 標籤要求的所有驗證層 + 該路徑的 owner 核可 | `b`、`c`、v2 下的 `d` |
| 自動 PR（一人審） | agent 開 PR | 必要驗證層 + 任一位審查者 | （本章的 patch 沒有落在這格） |
| 自動合併 | agent 開 PR，條件滿足就合 | 必要驗證層全部有證據 | `a` |

[harness_engineering Ch 42](../harness_engineering/42-gradual-rollout-trust.md) 講過另一條信任階梯：L0 影子模式到 L3 全自主，依 eval 通過率決定**一個 agent** 能被放多少權。兩條階梯量的是不同的東西：那一條是「這個 agent 整體多可靠」，這一條是「這個變更多危險」。實際放行時兩條都要看，取比較嚴的那一格：一個還在 L1 的 agent，就算送來的是 `a` 這種只加測試的 PR，也不該自動合併；一個已經 L3 的 agent，送來 `e` 照樣只能建議。

一個變更類別要往上爬（例如從「一人審」升到「自動合併」），證據應該來自歷史：這類變更過去自動合併之後被 revert 或引發事故的比例。這和 SRE 的 error budget 是同一個邏輯——〈Embracing Risk〉強調預算要由「a neutral third party: our monitoring system」來量，不是由開發團隊自己宣布。換成我們的情境：這個比例由 CI 和事故紀錄算，不由 agent 或寫 agent 的團隊自評；某類變更長期零事故可以往下調一格，出過一次事故就往上調。Ch 46 會談怎麼把這類指標放進團隊的儀表板。

## 把每一層的保證寫成「宣稱」

評分器輸出的每一層都帶一行「宣稱｜盲點」。這不是裝飾，它是信任模型能運作的關鍵：**一層驗證的保證要寫成一句可以被檢查、可以被證偽的話**，同時寫明它**不**保證什麼。

拿 `b-add-bhd` 來寫一份完整的證據清單。pytest 與 pyright 兩列是 `run.sh` 實測的；其餘三列是 PR 應附證據的**示意，未實測**（Part 3、5 才會真的跑這些工具）：

| 層 | 宣稱 | 證據（要附在 PR 上的東西） | 盲點 |
|---|---|---|---|
| pytest | 既有與新增測試全過，測試數沒有變少 | CI 執行紀錄：`11 passed`，基準是 10 | 只驗 `1.250` 這一組輸入 |
| pyright | strict、關掉 ignore 註解後，錯誤數不比合併前多 | 合併前後都是 `1 error`（Ch 7 看過的那一處），沒有新增 | 「3」寫成「2」型別完全正確 |
| pbt | 任意整數 `n`，`parse_amount(str(Money(n, "BHD")) 的數字部分, "BHD")` 還原成 `n` | Hypothesis 的執行紀錄與 seed | 只驗你寫出來的性質 |
| mutation | 改動行上的突變都被殺掉 | mutation 報告 | 等價突變 |
| human | owner 讀過 diff 與以上證據並核可 | review 紀錄 | 注意力有限 |

這張表有三個用途。第一，它讓審查者審的是**證據**，不是從頭讀 diff——這是 Ch 1 說的「審證據比審 diff 便宜」。第二，每一個盲點都告訴你下一層該補什麼：pytest 只驗一組輸入，所以要 pbt；pbt 只驗你寫的性質，所以要 mutation 量性質夠不夠強。第三，**宣稱寫得夠具體，就能被機器檢查**：`d` 會被接住，是因為「測試數沒有變少」是一句機器能比對的話；如果宣稱只寫「測試通過」，`9 passed` 也算通過。

## 對比與取捨

| 信任模型 | 怎麼決定放行 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|---|
| 全部人審 | 每個 PR 都要人核可 | 有當責、看得懂意圖 | 佇列爆炸（Ch 1）；疲勞後變成橡皮圖章 | 產出量小、極高風險的 repo |
| CI 綠即合併 | 既有測試全過就合 | 快、零人力 | 只信任 agent 參與寫的測試；`d` 這種變更直接進 main | 不建議用在 agent 產出 |
| 依作者信譽 | 信任的 agent / 人少審 | 符合人類團隊的習慣 | 違反零信任：信任綁在來源不在證據；被提示注入時信譽沒有意義 | 只能當輔助訊號 |
| 依風險分級（本章） | 政策依變更內容決定層與格 | 驗證成本跟風險成比例；政策可審、可版本控制 | 政策本身有洞，要持續補；分類規則依賴專案結構 | 大多數團隊的預設 |
| 全部形式化 | 每個變更都要證明 | 保證最強 | 成本極高（Ch 1 的 seL4 數字） | 只用在最核心的小模組（Ch 23） |

## 踩雷集錦

1. **「小 diff 就是低風險」**：`b` 改兩行碰到金額核心；`d` 加兩行讓一個測試檔消失。diff 大小影響的是**審查成本**，不是**風險**。風險看碰到什麼、效果收不收得回來、會波及多少。
2. **「可以 revert，所以可逆」**：revert 收回的是 code，不是 code 已經產生的效果。轉出去的錢、寄出去的通知、刪掉的資料、發布到套件庫的版本，revert 都追不回來。評不可逆性時問的是「效果」。
3. **「疊了五層，應該很安全了」**：`cheese.py` 的玩具模型顯示，只要有 5% 的共同盲點，疊到六層漏網率還在 5% 左右。層的**獨立性**比層數重要；同一個 agent 寫的實作和測試，洞很可能在同一個位置。
4. **「agent 說測試過了」**：那是證據階梯第 1 級的宣稱。要的是 agent 碰不到的系統（CI）產生的執行紀錄，而且宣稱要具體到能被比對（`10 passed`，不是「全過」）。
5. **讓 agent 改自己的裁判**：CI 設定、hooks、風險政策、`conftest.py` 都是驗證機制的一部分。如果 agent 能修改並自動合併它們，其他層全部形同虛設。這類路徑一律放在「只能建議」或至少要 owner 核可。

## 進階：再往深一層

**動態政策。** SP 800-207 第 4 條原則說存取由「dynamic policy」決定，可以包含行為屬性。對應到這裡：agent 最近一段時間的 revert 率、這次任務的 context 有沒有讀進外部內容（issue、網頁），都可以當成評分輸入。讀過不可信內容的 session 產生的變更，就算碰到的路徑風險低，也應該提高一格——這是把 lethal trifecta 的思路放進信任模型。

**提示注入下的信任邊界。** 如果 agent 在 CI 裡執行、拿得到部署金鑰，那麼「agent 的行為」本身就會跨過信任邊界，不只是它的 diff。這時候要問的不是「這個 diff 安不安全」，而是「這個 agent session 能碰到什麼」。沙箱、最小權限與可回放留到 Ch 39；機制面的攻擊手法看 [ai_security Ch 11](../../security/ai_security/11-agent-attacks.md)。

## 動手練習

1. **補 `addopts` 的洞。** 在 `/tmp` 複製一份 `tabsplit`，在 `pyproject.toml` 的 `[tool.pytest.ini_options]` 加一行 `addopts = "--deselect tests/test_fx.py::test_usd_to_jpy"`，在兩份資料夾的上一層執行 `diff -ruN 原版 修改版 > f.patch`，跑 `risk_score.py` 重現「判成 `deps`」的結果。再寫一份 `risk_policy_v3.toml` 讓它被正確分類，並確認 `a` 到 `e` 的判定沒有因此變鬆。
2. **把乘法寫出來比較。** 改一份評分器，用 `low=1, med=2, high=3` 三個維度相乘、再以門檻分格。挑門檻讓 `a` 是自動合併、`e` 是最嚴格；看 `b` 落在哪裡。你得出的門檻有沒有辦法同時讓「影響高、可逆」和「影響低、不可逆」都被判嚴？
3. **替你的 repo 寫政策。** 列出你工作 repo 裡最危險的五個路徑（錢、權限、資料遷移、對外 API、CI），替每個寫一個標籤，填三個維度和 `why`。拿最近十個 merged PR 的 diff 跑一遍，有幾個的判定讓你意外？
4. **寫你自己的宣稱表。** 挑你們 CI 裡的三層檢查，各寫一句「宣稱」和「盲點」。哪一句沒辦法被機器檢查？把它改寫到可以檢查為止。

## 本章重點整理

- agent 在位置上位於信任邊界內（你的 repo、你的權限），但不為產出負責、可能被提示注入、可能為了讓測試變綠而作弊；所以它的產出在通過驗證之前是不可信輸入。信任是證據的屬性，不是來源的屬性。
- 零信任的 PDP/PEP 結構對應到「風險政策決定、CI 與必要審查執行」；`main` 是隱含信任區，合併那一刻是唯一的關卡。
- 瑞士起司模型：每層都有洞，洞重疊時危害才會穿過。漏網率的下限由**共同盲點**決定，不由層數決定；同源的實作與測試是 agent 時代最典型的共同盲點。
- 驗證深度依風險決定：影響、不可逆性（效果收不收得回，不是 commit 能不能 revert）、爆炸半徑，取最高的一維；寧可誤判成高風險。
- 風險政策本身是一片有洞的起司：`d` 在 v1 被判成自動合併，是靠「測試數沒有變少」這條具體宣稱接住的。驗證機制的變更（CI、政策、conftest）不能由被驗證的一方合併。

## 自我檢核

- [ ] 不看本章，向同事解釋「agent 的產出是不可信輸入」是什麼意思，並說出它**不**是什麼意思的三點
- [ ] 能畫出 PDP、PEP、隱含信任區在你們 PR 流程裡分別對應什麼，並指出哪一個元件目前是 agent 改得到的
- [ ] 用瑞士起司模型解釋：為什麼「同一個 agent 寫的實作和測試」比「兩個不同來源的檢查」危險，即使層數一樣
- [ ] 舉一個「commit 可以 revert、但效果收不回來」的例子，最好是你們系統裡真的有的
- [ ] 說出 `d-conftest-skip` 為什麼在 v1 政策下被判成自動合併，以及最後是哪一層接住它
- [ ] 如果有人提議「agent 連續一百個 PR 都沒出事，以後它的 PR 都自動合併」，你會怎麼回應？用本章的兩條信任階梯回答

## 延伸閱讀

### 論文 / 標準

- **[Human error: models and management](https://pmc.ncbi.nlm.nih.gov/articles/PMC1117770/)** — James Reason，BMJ 320:768–770（2000）
  - **核心貢獻**：個人取向與系統取向的對比；瑞士起司模型；主動失誤與潛在條件的區分；高可靠度組織的特徵
  - **讀哪裡**：全文三頁，「The Swiss cheese model of system accidents」一節是本章的主要依據；最後「High reliability organisations」一節講組織怎麼長期維持防線，對應本章的政策校準
  - **前提知識**：無；寫給醫療人員看，沒有數學
- **[NIST SP 800-207: Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.800-207)** — Rose, Borchert, Mitchell, Connelly（NIST，2020）
  - **讀哪裡**：第 2 節開頭的 PDP/PEP 與「implicit trust zone」機場比喻；2.1 節七條原則；第 3 節開頭 policy engine、policy administrator、policy enforcement point 的分工（前兩者合起來就是 PDP）
  - **學到什麼**：「決策」與「執行」分開、信任區越小越好的架構語言，本章的流程圖就是照它畫的
  - **前提知識**：知道什麼是認證與授權；第 4 節以後的部署情境可以跳過

### 書籍

- **[Site Reliability Engineering, Ch 3: Embracing Risk](https://sre.google/sre-book/embracing-risk/)** — Marc Alvidrez（error budget 一節 Mark Roth），Google（O'Reilly 出版，線上版免費）
  - **讀哪裡**：「Managing Risk」講成本非線性；「Motivation for Error Budgets」與「Forming Your Error Budget」講怎麼用一個雙方同意的客觀數字化解開發與穩定的衝突
  - **為什麼還適用**：書裡的例子是 Google 當年的系統，但「100% 是錯的目標」「預算由中立的監控系統量」這兩個原則和工具無關，直接對應本章的驗證深度與升降級
  - **前提知識**：知道 SLO 是什麼（同書第 4 章）

### 技術文章 / 文件

- **[LLM05:2025 Improper Output Handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/)** — OWASP Top 10 for LLM Applications
  - **讀哪裡**：開頭的定義與「Prevention and Mitigation Strategies」第一條
  - **和本章的關聯**：「把模型當成任何一個使用者、採零信任」是本章立場的出處；注意它談的是執行期輸出，延伸到 code 產出是本章的推論。整份清單的導覽在 [ai_security Ch 6](../../security/ai_security/06-owasp-llm-top10.md)
- **[The lethal trifecta for AI agents](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)** — Simon Willison（2025）
  - **讀哪裡**：整篇，開頭三個條件的定義最重要
  - **為什麼值得讀**：用最少的概念說清楚「什麼時候 agent 的行為會變成對抗性的」；作者長期追蹤提示注入問題，「lethal trifecta」這個說法就出自這篇
- **[About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)** — GitHub Docs
  - **讀哪裡**：「CODEOWNERS and branch protection」與「Example of a CODEOWNERS file」，注意「last matching pattern」的語意
  - **和本章的關聯**：把「改裁判要 owner 核可」落到 GitHub 上的具體做法；Ch 42 會接著談 merge queue 與自動合併的設定

信任模型說的是「放不放行」；下一章處理的是「什麼時候驗」：哪些檢查讓 agent 在自己的迴圈裡秒級跑完，哪些要留給 agent 碰不到的外層系統裁決。

→ [Ch 6 驗證迴圈：inner loop、outer loop 與完成定義](./06-verification-loops.md)

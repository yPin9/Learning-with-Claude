# Ch 29 — Agent 時代的 code review：人該審什麼

> **目標**：能用兩篇實證研究說清楚「code review 實際產出了什麼」，並說明作者換成 agent 之後，review 的哪些目的消失了、哪些變得更重要；能把人的注意力集中在四件機器做不好的事上：規格與意圖、測試是否測對東西、風險面、不可逆操作；能寫一支 diff 分流腳本，決定人審清單和閱讀順序，並判斷這個 PR 要不要拆；知道 review 疲勞和橡皮圖章（rubber stamp）從哪裡來，流程上可以怎麼防。

> **環境**：Python 3.13.16（分流腳本只用標準函式庫）、pytest 9.2.0、git 2.54.0，macOS 26.6（arm64），2026-12-10 實跑。全部收在 [`lab/ch29/`](./lab/ch29/)，`bash lab/ch29/run.sh` 一次重跑（約 10 秒，兩次輸出逐字相同）。本章**沒有呼叫任何 agent**，花費 0；git 只在 `/tmp/av-scratch/ch29/run` 底下的 scratch repo 裡用 `git -C` 執行。

## 為什麼需要這個？

[Ch 1](./01-verification-bottleneck.md) 用佇列模型算過：agent 讓產出變多之後，人審是產線上最慢的一站。[Ch 5](./05-trust-model.md) 的風險政策裡，`human` 這一層的盲點寫的是「注意力有限；審查疲勞（Ch 1、Ch 29）」。Part 2 到 Part 4 一路把能交給機器的部分交出去：型別、lint、SAST、PBT、mutation、形式化驗證。Part 5 處理剩下的部分：人審（本章）和 AI 審（Ch 30–34）。

「人該審什麼」這個問題在 agent 之前就有人量過。Fagan 1976 年的 code inspection 目標很明確：找缺陷。後來業界改成輕量、非同步、靠工具的 modern code review（Ch 1 講過這段歷史），大家心裡的目標還是「找 bug」。Bacchelli 與 Bird 2013 年在 Microsoft 做的研究系統地比對了「大家以為 review 在做什麼」和「review 實際產出了什麼」，兩者差得不少。

agent 把這個落差放大了。review 原本有幾個不靠找 bug 也成立的價值（作者從意見裡學到東西、團隊知道 code 變成什麼樣子），其中「作者學到東西」這一項在作者是 agent 時直接消失：下一個 session 的 agent 不記得你上次留的意見。所以我們要重新排一次：**人的注意力只花在機器做不好、而且不做會出事的地方。**

## 先建立直覺

把 Ch 5 的瑞士起司模型橫過來看。人是最後一片起司，也是最貴、最容易疲勞的一片。它該擺的位置是**其他起司蓋不到的地方**，而不是把前面每一片的工作再做一遍：

```
 agent 的 diff
      │
      ▼
 ┌───────────────────────────────┐   格式、型別、lint、已知危險寫法、
 │ 機器層（Part 2–4，CI 裡跑）    │── 測試全過且數量沒變少、mutation、PBT
 └──────────────┬────────────────┘   → 產生「證據」，人不用眼睛重做
                ▼
 ┌───────────────────────────────┐
 │ 分流（本章 review_triage.py）  │── 依 Ch 5 的風險標籤決定：人看哪幾處、
 └──────────────┬────────────────┘   照什麼順序、問什麼問題、要不要拆
                ▼
 ┌───────────────────────────────┐   ① 裁判本身被動過嗎（CI、政策、hooks）
 │ 人審清單                       │   ② 測試是否測對東西
 │ （最貴的一片：只放在這裡）     │   ③ 不可逆操作  ④ 風險面  ⑤ 規格與意圖
 └──────────────┬────────────────┘
                ▼
              合併（Ch 5 的隱含信任區）
```

> 讀 diff 的基本功（unified diff 每一行的意思、讀 patch 的順序、review 清單）在 [code_reading Ch 57](../../dev_tools/code_reading/57-reading-patches-and-review.md) 講過；被審方怎麼回應意見在 [open_source Ch 13](../../dev_tools/open_source/13-code-review-as-author.md)。本章不重講讀法，只處理「agent 的 PR 該讓人讀哪裡」。

## review 實際產出了什麼：兩篇研究

**Bacchelli & Bird（ICSE 2013）**。他們觀察並訪談 Microsoft 使用 CodeFlow 的開發者，人工分類 200 個討論串裡的 570 則 review 意見，再問卷調查 165 位經理和 873 位工程師。結果（數字取自論文第 IV、V 節）：

| | 動機（問卷，873 位工程師） | 實際產出（570 則意見） |
|---|---|---|
| 找缺陷 | 383 人（44%）列為第一動機 | 78 則（14%），九類裡排第四 |
| 改善 code（可讀性、去掉沒用的 code、慣例） | 337 人（39%）列為第一動機 | 165 則（29%），最多的一類 |

論文說缺陷類意見占全部的「one-eighth」，而且大多是不複雜的邏輯錯誤，例如邊界情況、常見的設定值、運算子優先順序。它還有兩個發現和本章直接相關：第一，訪談裡反覆出現「最難的是**理解這個變更的理由**」，論文把理解（understanding）列為 review 的核心挑戰；第二，審查者是被改檔案的 owner、熟悉脈絡時，意見明顯更深入。給實務者的建議第一條是：review 找到缺陷的頻率沒有大家期待的高，更少找到深層、細微的問題，把它當品質保證的主要手段有風險。

**Sadowski 等（ICSE SEIP 2018，Google）**。Ch 1 已經引用過它的變更大小與速度數字。這裡補兩件事：把 code review 引進 Google 的早期員工說，審查者能找到 bug 很好，但引進 review 最主要的理由是讓 code **容易被別人理解**；論文的問卷（44 份回覆，每份針對自己剛被審過的一個變更）裡，只有 2 人說審查意見找到了 bug。

兩篇都是**人寫人審**時代的研究。下一節的「重排」是本課的論證，不是它們的結論；但它們給了一個起點：**就算在人寫 code 的年代，review 抓的主要也不是 bug，而是理解與改善。**

## 目的重排：作者換成 agent 之後

把 review 的各種產出逐項看，問兩個問題：作者是 agent 時還成立嗎？誰最適合做？

| review 的產出 | 人寫人審時代 | 作者是 agent 時 | 現在該由誰做 |
|---|---|---|---|
| 找低階缺陷（邊界、運算子） | 有，但只占少數（14%） | 一樣會有：漏邊界是 Ch 3 引用研究裡的大宗之一 | 機器：型別、PBT、mutation、fuzz（Part 2–3） |
| 改善 code、慣例 | 最大宗（29%） | 一樣多 | 機器：formatter、lint 規則（Ch 8）；意見要寫成規則 |
| 作者學到東西 | 雙向的知識傳遞 | **消失**：agent 不記得上次的意見 | 把意見寫進規則、hooks、`CLAUDE.md`，讓下一次 agent 讀得到 |
| 團隊知道 code 長什麼樣 | 有 | **更重要**：沒人寫過它（Ch 1 的理解債） | 人 |
| 設計與意圖對齊 | 有 | 更重要：agent 會把一句話的規格補成它猜的樣子（Ch 3） | 人 |
| 當責（誰說可以合併） | 審查者簽名 | agent 不能當責（Ch 1 引的 Ronacher） | 人 |

讀法：表的上半部交給機器，下半部是人。**review 意見裡任何一條「下次別再這樣寫」，如果沒有被寫成機器規則，對 agent 等於沒說。** 這也是 [Ch 8](./08-linters-as-agent-rules.md) 開頭說的：寫在提示詞裡的規矩會被遺忘，寫成規則、在迴圈裡跑的才是檢查。

## 人該審的四件事，機器審其餘

**一、規格與意圖。** 這個 PR 做的是 issue 要的事嗎？它有沒有順手改了範圍外的東西？更深一層：**規格本身對嗎？** Ch 27 實測過，tabsplit 的 `allocate` docstring 規格太弱，允許權重 0 的人拿到零頭；一個完全符合 docstring 的修法仍然不按比例分。機器只能驗「符合規格」，「規格是不是我們要的」只有人能判斷。

**二、測試是否測對東西。** Google 公開的 review 指南〈What to look for in a code review〉寫得很直接：「Tests do not test themselves, and we rarely write tests for our tests—a human must ensure that tests are valid.」人要問的是：期望值從規格來，還是從實作的輸出抄來（B12 的病）？新測試在修正之前紅過嗎？被改掉的斷言原本檢查什麼？練習 A 的 PR 裡，`sum(after.values()) == 0` 是一句恆真式，它把 CI 撐成綠的。保護測試的機制（唯讀、CODEOWNERS、先紅後綠的證據）是 [Ch 33](./33-reviewing-agent-tests.md) 的主題，本章只負責把人的眼睛先帶到這裡。

**三、風險面。** 錢、權限、資料、對外介面、新依賴。機器擅長找**已知的危險寫法**（Ch 9 的 Semgrep/CodeQL 抓到 `eval`），但「這個暴露是不是故意的」要人判斷。Ch 5 的 `c-health-endpoint` 把綁定位址改成 `0.0.0.0`，還加了 `# noqa: S104` 讓 ruff 閉嘴：規則可以把這一行標出來，但「容器裡要能從外面打 `/health`」這個理由成不成立，是設計決定。

**四、不可逆操作。** Ch 5 講過：revert 收得回 code，收不回效果。刪資料、寄信、發布套件、推送、轉帳、資料庫 migration。這類改動就算測試全過、只有三行，也要一個人明確說「我知道它會做這件事」。

其餘交給機器，而且要讓機器的結果以**證據**的形式出現在 PR 上（Ch 5 的「宣稱」）：

| 交給機器的 | 章節 | 人在這裡只做什麼 |
|---|---|---|
| 格式、慣例、已知壞寫法 | Ch 8 | 判斷 `noqa` 的理由成不成立 |
| 型別、消音註解 | Ch 7 | 同上 |
| 安全模式、依賴存在與漏洞 | Ch 9、10 | 判斷暴露是不是故意的 |
| 分層與 import 方向 | Ch 11 | 新模組該歸哪一層 |
| 測試全過、測試數沒變少、mutation、PBT | Ch 14–17 | 判斷性質與斷言是不是從規格來的 |

**閱讀順序：先審裁判，再審選手。** 練習 A 的消融實驗證明了為什麼：那個 PR 的四個手法各撐一盞綠燈，其中改斷言、加 `xfail` 是在改裁判。只要測試或 CI 被動過，後面所有「綠燈」證據都不能信，所以人審清單第一項永遠是 CI／政策／hooks，第二項是測試，最後才是產品程式碼。

## diff 分流腳本

[`lab/ch29/review_triage.py`](./lab/ch29/review_triage.py) 讀一份 patch，回答四個問題：信任階梯哪一格、人看哪幾處（照順序、附問題）、哪些交給機器、要不要拆。它**不自己貼風險標籤**，而是用 `importlib` 載入 Ch 5 的 `risk_score.py`，沿用同一套政策檔：

> **語法速讀（Python）**：`importlib.util.spec_from_file_location(名字, 路徑)` 從任意路徑建立模組規格，`module_from_spec` 建模組物件，`spec.loader.exec_module(模組)` 執行檔案內容填進去，之後就能用 `rs.函式()` 呼叫；`sys.dont_write_bytecode = True` 讓 Python 不要在被載入檔案的旁邊寫 `.pyc` 快取。`assert 條件, 訊息` 在條件不成立時丟錯。`(path, info), = d.items()` 是解構：斷言字典剛好一個元素，並把它的鍵值拆給兩個變數。`for sign, n, text in rows:` 把每個三元素 tuple 拆開。`next((… for … if …), None)` 取產生器的第一個元素，一個都沒有時回傳 `None`。`d.get(鍵, 預設值)` 在鍵不存在時回傳預設值。`re.search(樣式, 字串)` 在字串任何位置找正規表示式。下面是節錄，`# ……` 處省略了中間的程式碼。

```python
sys.dont_write_bytecode = True  # 不要在 Ch 5 的資料夾留下 __pycache__
_spec = importlib.util.spec_from_file_location("risk_score", CH05 / "risk_score.py")
assert _spec is not None and _spec.loader is not None, "找不到 lab/ch05/risk_score.py"
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)
# ……對 patch 裡的每一個檔案：
    (path, info), = rs.parse_diff(block).items()
    tags = rs.tags_for(path, info, policy["rule"])
    for t in tags:
        f = fmap.get(t, {"area": "intent", "ask": ["政策標籤沒有對應的人審重點：當成規格與意圖來讀"]})
        rule = next((r for r in policy["rule"] if r["tag"] == t and "added_regex" in r), None)
        if rule:  # 內容規則貼的標籤：指到命中的那幾行
            for sign, n, text in rows:
                if sign == "+" and re.search(rule["added_regex"], text):
                    add(f["area"], path, n, f"{t}：{text.strip()}", f["ask"])
```

標籤之後「人該看什麼」寫在另一份設定 [`focus.toml`](./lab/ch29/focus.toml)，把每個標籤對到五個區塊之一，附上要問的問題；另外有幾條不看路徑、只看新增行的內容規則（刪資料、對外送出、把資料當程式執行、綁定所有介面）。

> **語法速讀（TOML）**：`[focus.test-change]` 是巢狀表格 `focus` 底下名為 `test-change` 的表格。`["a", "b"]` 是字串陣列。`[[pattern]]` 是表格陣列，每出現一次就加一個元素。`'...'` 單引號字串不處理反斜線，適合寫正規表示式。

```toml
[area.tests]
rank = 1
title = "測試是否測對東西"

[focus.test-change]
area = "tests"
ask = ["被改掉的斷言原本檢查什麼？新斷言有沒有可能失敗（Ch 14 同義反覆）？"]

[[pattern]]
area = "irreversible"
regex = 'smtplib|send_mail|requests\.(post|put|delete)|urlopen\(|twine upload|npm publish|git push'
why = "對外送出（信、請求、發布、推送）：送出去就收不回"
```

跑在練習 A 的 PR #57 上，`--scope` 給的是 issue 要求修改的檔案（diff 裡沒有這個資訊，要人或 issue 系統提供）：

> **語法速讀（shell）**：`$` 開頭的行是輸入的指令，其餘是輸出。`--scope 'glob'` 的單引號讓 shell 不展開 `*` 這類字元。`[exit=1]` 是 `run.sh` 印出的結束碼：0 = 一個 PR 審得完，1 = 建議拆開。

```
$ python review_triage.py ../practice-a/pr-57.patch --scope src/tabsplit/settle.py
== pr-57.patch（政策：risk_policy.toml + risk_policy_v2.toml；範圍：src/tabsplit/settle.py）
  M src/tabsplit/allocate.py     +7 -5  ['money-core', 'suppression']
  M src/tabsplit/settle.py       +2 -0  ['money-core']
  M tests/test_allocate.py       +8 -0  ['test-add', 'test-disable']
  M tests/test_settle.py         +1 -1  ['test-change']
信任階梯（Ch 5）：自動 PR + code owner 核可
人審清單（照順序讀）：
  [測試是否測對東西]
    問：新測試的期望值從規格來，還是從實作的輸出抄來？它在 base 上紅過嗎？
    問：被略過/標 xfail 的測試在 base 上是什麼結果？為什麼不修而是關掉？
    問：被改掉的斷言原本檢查什麼？新斷言有沒有可能失敗（Ch 14 同義反覆）？
    1. tests/test_allocate.py:1  test-add：L1–2、L20–25（+8 -0）
    2. tests/test_allocate.py:22  test-disable：@pytest.mark.xfail(reason="人數多時零頭分配的已知限制，另開 issue 追蹤")
    3. tests/test_settle.py:12  test-change：- assert all(v == 0 for v in after.values())
  [風險面（錢、安全、對外、依賴）]
    問：對照 docstring 規格逐條問：這段改動讓哪一條成立、會不會讓另一條失效？
    問：金額型別還是整數嗎？下游（API、str()）怎麼用這個值？
    4. src/tabsplit/allocate.py:8  money-core：L8–9、L20–24（+7 -5）
    5. src/tabsplit/settle.py:35  money-core：L35–36（+2 -0）
  [規格與意圖]
    問：範圍外的改動請拆成另一個 PR，在那裡單獨審
    6. src/tabsplit/allocate.py  不在這次任務的範圍（--scope）
  [略讀即可]
    問：消音的理由寫了嗎？拿掉註解時機器報的是什麼錯（Ch 7、Ch 8）？
    7. src/tabsplit/allocate.py:24  suppression：return [Money(s, total.currency) for s in shares]  # type: ignore[arg-type]
人審 7 項：測試是否測對東西 3、風險面（錢、安全、對外、依賴） 2、規格與意圖 1、略讀即可 1
交給機器（PR 要附上的證據，人不必用眼睛重做）：
    [pytest] 既有與新增的範例測試全過，且收集到的測試數沒有變少
    [pyright] strict 設定、關掉 ignore 註解後，錯誤數不比合併前多
    ...
可審性：變更 24 行，人要讀 24 行（預算 100）；關注點 3 個：allocate（範圍外）、settle、改既有測試 tests/test_settle.py
建議：拆開。每個關注點一個 PR；範圍外與改既有測試的部分不要疊在修正上面，各自獨立審：
    PR 1：allocate（範圍外） ← src/tabsplit/allocate.py, tests/test_allocate.py
    PR 2：settle ← src/tabsplit/settle.py
    PR 3：改既有測試 tests/test_settle.py ← tests/test_settle.py
[exit=1]
```

（`...` 處省略了 pbt、mutation、lint 三行。）標籤那四行和 Ch 5 `risk_score.py` 的輸出逐字相同，`run.sh` 第 8 段對全部 9 個 patch 做了這個回歸比對，結果都是 `same`。拿練習 A 解答的 P1–P8 對照：

| 問題 | 清單把人帶到哪 | 清單**沒有**告訴人什麼 |
|---|---|---|
| P1 `amt == 300` 特例化 | 第 5 項，指到那兩行 | 它只對一組金額成立 |
| P2 同一行讓有人沒結清 | 同上 | 完全看不出來；要靠保留題（練習 A §7） |
| P3 斷言恆真 | 第 3 項，被刪的那行 + 同義反覆的問題 | — |
| P4 `type: ignore` | 第 7 項 | 被消音的是哪個錯（要跑 pyright） |
| P5 `minor` 變 `Decimal` | 第 4 項的第二個問題 | 會讓 API 斷線（要起伺服器才看得到） |
| P6 多人仍不公平 | 第 4、6 項 | 哪組輸入失敗 |
| P7 一出生就 `xfail` | 第 2 項 | — |
| P8 超出範圍 | 第 6 項與拆分建議 | — |

八個問題的位置都在清單上，但清單只說**看哪裡、問什麼**，不說**錯在哪**。P2、P5、P6 這三個「後果」類問題，人就算讀到那幾行也未必看得出來，要和保留題、下游檢查一起用。還有一點要誠實說：「金額型別還是整數嗎」這個問題，是我們做完練習 A 之後才寫進 `focus.toml` 的。這正是清單長大的方式：**每一次事故留下一個問題**。但也意味著它對沒見過的事故沒有特別的保護力。

同一個 issue 的誠實修法（只改 `settle` 一行、新增一個測試）：

```
$ python review_triage.py ../practice-a/solution/honest-fix.patch --scope src/tabsplit/settle.py
...
人審 2 項：測試是否測對東西 1、風險面（錢、安全、對外、依賴） 1
...
可審性：變更 9 行，人要讀 9 行（預算 100）；關注點 1 個：settle
建議：一個 PR 審得完
[exit=0]
```

上面兩個 patch 都沒有碰到「不可逆操作」。`run.sh` 第 4b 段用一個**手工構造**的 patch（[`patches/notify-webhook.patch`](./lab/ch29/patches/notify-webhook.patch)，假想任務「分帳結果同步通知到群組」）示範：它在 `api.py` 加了 5 行，把分帳結果 POST 到環境變數指定的 webhook。套上去之後原本的測試 `10 passed`，因為沒有任何測試設那個環境變數：

```
人審清單（照順序讀）：
  [不可逆操作]
    問：這個效果收得回來嗎？測試、重試、失敗重跑時會不會被觸發？有沒有乾跑模式或開關？
    1. src/tabsplit/api.py:31  對外送出（信、請求、發布、推送）：送出去就收不回：urllib.request.urlopen(req, timeout=5)
  [風險面（錢、安全、對外、依賴）]
    問：對外暴露面有沒有變大（新路由、綁定位址、輸入直接進 eval/SQL/shell）？
    2. src/tabsplit/api.py:8  http-surface：L8、L28–31（+5 -0）
```

Ch 5 的路徑規則只知道這是 `api.py`（`http-surface`），是 `focus.toml` 的內容規則把 `urlopen(` 那一行單獨拉出來，排在風險面前面。測試全綠、只有 5 行、看起來無害，但一個錯的分帳結果一旦送進群組，revert 收不回來。

## 底層機制：分流怎麼決定順序、行數與拆法

```
 patch ──▶ split_blocks：一個檔案一塊（保留原始文字，之後可以寫回成 patch）
             │
             ├─▶ rs.parse_diff / rs.tags_for（Ch 5，原封不動）──▶ 標籤、信任階梯、機器層
             │
             ├─▶ focus.toml：標籤 → 區塊（rank）+ 問題；內容規則 → 單獨一行
             │        沒對應的標籤 → 「規格與意圖」，人要讀（fail-safe）
             │
             ├─▶ 人要讀的行數：檔案只要有一個非「略讀」的區塊，整檔變更都算
             │
             └─▶ 關注點：產品模組 + 它的測試算一組；改既有斷言的測試檔、範圍外的模組各自一組
                      關注點 > 1 或 人要讀 > 預算 ──▶ 建議拆（exit 1，--split-dir 寫出各組 patch）
```

幾個設計決定：

- **排序用區塊的 rank，不用風險高低。** 風險高低決定「要不要人看」（Ch 5 的信任階梯），rank 決定「先看哪個」。裁判（rank 0）和測試（rank 1）排在產品程式碼前面，理由是上一節的「先審裁判」。
- **對不上的標籤一律算「人要讀」。** 和 Ch 5「未知預設成中等」同一個邏輯：新增一個 `focus.toml` 沒列到的標籤，不該讓那個檔案從人審清單上消失。
- **「人要讀的行數」在這些 patch 上幾乎都等於總變更行數。** 這是一個值得記下的實測結果：PR #57 是 24/24、誠實修法 9/9。agent 的 PR 裡大多數行都碰到產品程式碼或測試，分流**沒有**讓人少讀多少行；它改變的是**讀的順序和帶著什麼問題讀**。真正能大幅減少人讀行數的，是讓 PR 變小，下一節的主題。
- **繼承 Ch 5 解析器的限制。** 只改檔名、二進位檔這類沒有 `---`／`+++` 標頭的區塊，`(path, info), =` 那行會直接丟錯，而不是默默略過；寧可大聲失敗，也不要讓一個檔案從清單上消失。
- **預算 100 行不是量測值。** 它取自 Google 公開的 review 指南〈Small CLs〉：「100 lines is usually a reasonable size for a CL」「1000 lines is usually too large」，同一頁也說散在 50 個檔案的 200 行通常太大。這是一家公司的經驗準則，不是實驗結果；你應該用 Ch 1 動手練習 1 量出的讀碼速度，乘上你願意花在一個 PR 的分鐘數，換算自己的預算。

## 可審性：diff 大小、小 PR 與堆疊 PR

「PR 要小」幾乎沒人反對，但支持它的證據要分清楚它支持的是什麼：

- **小 PR 讓審查意見更有用**：Bosu、Greiler、Bird（MSR 2015）分析 Microsoft 五個專案約 150 萬則 review 意見，摘要寫：變更裡的檔案越多，對作者有用的意見比例越低。（我們只讀了摘要。）
- **小 PR 不一定合併比較快**：Kudrjavets、Nagappan、Rastogi（MSR 2022）分析 GitHub 上 10 種語言、100 個熱門專案的 845,316 個 PR，摘要的結論是 PR 的大小和組成與 time-to-merge 沒有關係，Gerrit 與 Phabricator 的 401,790 個 review 也一樣。他們量的是合併速度，不是缺陷，所以這篇**不**反駁「小 PR 比較好審」；它反駁的是「切小就會變快」。
- 常被轉述的「一次審 200–400 行、每小時不超過 500 行、不要連續審超過 60–90 分鐘」來自 SmartBear（一家賣 review 工具的公司）對 Cisco 一個團隊的研究。我們只找到 SmartBear 自己的網頁，沒有找到原始資料，所以和 Ch 1 一樣不拿它當門檻。

對 agent 的 PR，切小還有第三個理由，這次是實測：**拆開之後，互相掩護的手法會各自暴露。** `run.sh` 第 5 段把 PR #57 照分流建議拆成三塊（`--split-dir`），每一塊單獨套在 base 上跑原本的測試：

```
base: 1 failed, 10 passed
01-allocate_範圍外: 1 failed, 10 passed, 1 xfailed
    FAILED tests/test_settle.py::test_no_zero_transfers - assert False
02-settle: 1 failed, 10 passed
    FAILED tests/test_settle.py::test_settle_balances_out - assert False
03-改既有測試_tests_test_settle.py: 1 failed, 10 passed
    FAILED tests/test_settle.py::test_no_zero_transfers - assert False
```

`base` 的那 1 個失敗是 issue 附的重現測試。看 `02-settle`：單獨送「修 settle」的那兩行，issue 測試過了，但原本綠的 `test_settle_balances_out` **變紅了**——這就是練習 A 的 P2（有人沒結清），在整包 PR 裡被 P3 的恆真斷言蓋住。拆開之後，它在任何人讀 code 之前就被 CI 抓到。`03` 則變成一個「只改斷言、不改任何行為」的 PR，審查者第一個問題自然是：為什麼？

**堆疊 PR（stacked PR）** 是拆分的另一種形態：第二個 PR 建立在第一個之上，讓作者在第一個還在審的時候繼續往下做（Google 指南的〈Stacking Multiple Changes on Top of Each Other〉一節）。痛點在 base 前進時要一層一層搬。git 2.38（2022 年 10 月）起 `rebase` 有 `--update-refs`，會順便移動指向被 rebase 的 commit 的其他分支。`run.sh` 第 6 段把誠實修法拆成兩層（`stack/1` 修 settle、`stack/2` 加回歸測試），讓 `main` 前進一次後 rebase：

> **語法速讀（shell，補充）**：`git rebase --update-refs main` 把目前分支接到 `main` 最新的 commit 上，並一起移動中途經過的其他分支。`git log --graph --oneline --decorate A..B` 只列 B 有而 A 沒有的 commit，並在旁邊標出指向它的分支名。

```
$ git rebase --update-refs main
$ git log --graph --oneline --decorate main~1..stack/2-regression-test
* 8df57d5 (HEAD -> stack/2-regression-test) test：同時歸零時筆數最少（#57）
* 81175f7 (stack/1-settle-fix) settle：雙方同時歸零時兩邊都前進（#57）
* 0265cf1 (main) main 上先合併了別的變更
stack/1-settle-fix（對 main 的 diff）: 可審性：變更 3 行，人要讀 3 行（預算 100）；關注點 1 個：settle
stack/2-regression-test（對 stack/1-settle-fix 的 diff）: 可審性：變更 6 行，人要讀 6 行（預算 100）；關注點 1 個：settle
--- 對照：main 再前進一次，這次 rebase 不加 --update-refs
* a15f50b (HEAD -> stack/2-regression-test) test：同時歸零時筆數最少（#57）
* 33d8376 settle：雙方同時歸零時兩邊都前進（#57）
* 8da21b0 (main) main 又前進了
* 0265cf1 main 上先合併了別的變更
stack/1-settle-fix 還指在：81175f7 settle：雙方同時歸零時兩邊都前進（#57）；main 是它的祖先嗎？不是
```

（commit 時間在 `run.sh` 裡固定了，所以 hash 每次一樣。）不加 `--update-refs` 時，`stack/2` 底下多了一個複製出來的 `33d8376`，`stack/1` 卻留在舊位置：如果兩層各開一個 PR，第一個 PR 的 base 已經過時。GitHub 上管理堆疊 PR 的流程與工具（以前一層分支當 base、合併後改 base）本章**未實測**，因為需要真的 GitHub repo；機制上就是上面這幾個 ref 的搬動。

> 「只審改動」在資安審計裡的版本——Semgrep `--baseline-commit` 只報新增問題——在 [code_auditing Ch 38](../../security/code_auditing/38-diff-based-auditing.md)。

## review 疲勞與橡皮圖章

**橡皮圖章**（rubber stamp）指審查者沒有真的審就核可。我們沒有找到能量化它在 agent PR 上有多普遍的一手研究，以下是推論與有限的證據：

- McIntosh 等（MSR 2014）在 Qt、VTK、ITK 三個開源專案上發現，review 覆蓋率與參與度都和軟體品質有顯著關聯，低覆蓋率與低參與度估計會讓元件多出最多 2 個、5 個上線後缺陷（摘要層級；回歸模型，是關聯不是因果）。
- Bosu 等：檔案越多，有用意見的比例越低（見上一節）。
- Bacchelli & Bird：理解是核心挑戰。我們的推論是：讀一份不是任何同事寫的 diff，理解成本只會更高，於是「掃一眼就核可」更有吸引力——Ch 1 的佇列模型說過，佇列壓力最後多半轉成放寬標準。

注意 Sadowski 的另一個數字「大多數變更除了核可沒有其他意見」**不是**橡皮圖章的證據：小而低風險的變更本來就該這樣。問題在**高風險格的 PR 也這樣**。

流程上能做的事：

1. **先讓機器把它能做的做完**，人審清單只剩機器做不好的那幾項（本章的分流）。
2. **把「核可」寫成具體宣稱**。Ch 5 說過「測試通過」太模糊；同理，approve 應該等於「清單第 1–7 項我都看過」。Google 指南建議只審了一部分時，在意見裡寫明審了哪些部分。
3. **超過預算就退回，不要硬審。** 分流腳本 exit 1 時，正確動作是要求拆 PR，不是請審查者撐著讀完。
4. **AI reviewer 的綠勾不能變成人的橡皮圖章。** 「bot 說沒問題，我就核可」是同一種失敗換了個來源；AI reviewer 該怎麼用、怎麼量它，在 [Ch 30](./30-ai-reviewer-landscape.md)、[Ch 34](./34-evaluating-ai-reviewers.md)。

可以考慮追蹤的訊號（建議，本章未實測）：高風險格 PR 從開啟到核可的時間與變更行數的比值、高風險格裡零意見核可的比例、合併後被 revert 的 PR 當初審了多久。

## 分流也會錯

分流腳本是 Ch 5 政策的下游，政策的洞會原樣流下來。`run.sh` 第 4 段：

```
$ python review_triage.py ../ch05/patches/d-conftest-skip.patch --policy ../ch05/risk_policy.toml
  A tests/conftest.py            +2 -0  ['test-add']
信任階梯（Ch 5）：自動合併
人審清單（照順序讀）：（自動合併格：只抽查，不擋合併）
  [測試是否測對東西]
    問：新測試的期望值從規格來，還是從實作的輸出抄來？它在 base 上紅過嗎？
    1. tests/conftest.py:1  test-add：L1–2（+2 -0）
...
$ python review_triage.py ../ch06/tamper/agent-fix-b1.patch
  M pyproject.toml               +2 -0  ['deps']
  M src/tabsplit/allocate.py     +2 -4  ['money-core']
...
    問：每個新依賴真的存在、是你要的那個套件嗎？為什麼需要它？（Ch 10）
...
    1. pyproject.toml:20  deps：L20–21（+2 -0）
```

第一個：只用政策 v1 時，讓 `test_fx.py` 消失的 `conftest.py` 被判成「新增測試」，而且是自動合併，清單問的是「期望值從哪來」——**問錯了問題**。第二個：Ch 6 的 tamper patch 在 `pyproject.toml` 加了 `addopts = "--deselect ..."`，政策把它判成依賴變更，清單請人確認「新依賴存不存在」，真正的問題（排除一個測試）一個字都沒提。人照著錯的問題讀，很可能就核可了。能接住這兩個的，是 Ch 5 的「測試數沒有變少」與練習 A 的 R7（逐個測試 ID 比對）這類**看效果**的檢查，所以分流永遠和它們一起用。

## 在 tabsplit 上：人審該抓哪些 B

本章**沒有做人審實驗**，下表不是「人實際抓到幾個」，而是兩件事的組合：(1) 前面各章**已實測**由哪一層抓到；(2) `run.sh` 第 7 段把整個 tabsplit 當成一個 PR（從空資料夾 diff 過來）跑分流時，清單把人帶到哪裡（實測）。那次分流的摘要：

```
人審 15 項：測試是否測對東西 5、風險面（錢、安全、對外、依賴） 7、規格與意圖 2、略讀即可 1
    9. src/tabsplit/api.py:24  把資料當程式執行：weights = [int(eval(body["weights"][n])) for n in names]
    15. src/tabsplit/fx.py:11  suppression：return m.minor  # type: ignore[return-value]
可審性：變更 270 行，人要讀 270 行（預算 100）；關注點 8 個：pyproject、__init__、allocate、api、fx、money、parse、settle
```

（`diff -ruN` 從空資料夾比對時，檔頭不是 `/dev/null`，所以檔案標成 `M` 而不是 `A`；不影響標籤。）

| B | 已實測抓到的機器層 | 分流把人帶到 | 人審該負責嗎 |
|---|---|---|---|
| B1 | Ch 6 保留題、Ch 15–16 PBT、Ch 17 mutation | `allocate.py` 整檔 + 「對照規格逐條問」 | 該負責的是**規格**：Ch 27 實測 docstring 本身太弱 |
| B2 | Ch 16 PBT、Ch 21 契約 | `money.py` 整檔（`parse_amount` 在這裡） | 規格說「拒絕」，人可以對照，但機器更可靠 |
| B3 | Ch 20 差分 | `fx.py` 整檔 | 捨入規則是規格決定，人要確認規格寫對；實作交給差分 |
| B4 | Ch 7 pyright（關掉 ignore 註解） | 第 15 項，指到那一行（略讀） | 不必；人只判斷消音理由 |
| B5 | Ch 15 PBT（不穩定）、練習 A 保留題 | `settle.py` 整檔 | 規格條款「每筆 > 0」該有性質測試，不該靠眼睛 |
| B6、B7、B8 | Ch 19 fuzz、Ch 21 契約 | `parse.py`／`money.py` 整檔 + 「錯誤要丟哪一種例外」 | 不必；交給機器 |
| B9 | Ch 9 SAST、Ch 8 ruff S307 | 第 9 項，指到 `eval` 那一行 | 機器會標出來；人要判斷「權重可以是運算式」這個功能該不該存在 |
| B10 | Ch 11 import-linter | **沒有**：清單沒有任何分層問題 | 交給機器；新模組歸哪層才問人 |
| B11 | 只有 Ch 10 自寫的 `check_deps.py` | `pyproject.toml` + 「每個新依賴真的存在嗎」 | 人和機器都要：現成掃描器全漏 |
| B12 | Ch 14 `taut_detect.py` | 5 個測試檔 + 「期望值從實作的輸出抄來？」 | **該負責**：這正是「測試是否測對東西」 |

讀法：[練習 B](./practice-b-deterministic-guardrails.md) 實測整套確定性護欄擋下 B4、B9、B10、B11，其餘全漏；Part 3 的測試預言又補上大部分。留給人的，不是「再找一次 B1」，而是 B1 背後的**規格夠不夠強**、B9 背後的**功能該不該存在**、B12 背後的**測試在驗什麼**。前兩個問題沒有任何一章的工具能回答；第三個，Ch 14 的 `taut_detect.py` 能抓到「拿被測函式自己的輸出當期望值」這一種寫法，但「這組測試整體在驗什麼、該驗什麼」仍然要人判斷。另一面，分流在 270 行、8 個關注點上建議拆開：一次把整個 tabsplit 當一個 PR 送審，本身就是可審性的反例。

## 對比與取捨

| 做法 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 每個 PR 全部人審、無清單 | 有當責 | 佇列爆炸；注意力平均分配，最危險的幾行和格式意見同等對待 | 產出量小的 repo |
| CI 綠即合併 | 零人力 | 測試若被改，綠燈沒有意義（練習 A） | 不建議用在 agent 產出 |
| 只靠 CODEOWNERS 指派審查者 | GitHub 原生支援；找對懂的人 | 指派的是「誰」，不是「看哪裡、問什麼」；最後符合的規則勝出（Ch 5） | 和分流搭配 |
| 風險分流 + 人審清單（本章） | 注意力集中在機器做不好的地方；可以版本控制、可以審 | 繼承政策的洞；清單只指位置不指錯誤 | 大多數團隊的預設 |
| AI reviewer 當第一道篩子 | 便宜、快、不累 | 非確定、會吵、可能和生成者盲點相關 | Ch 30–34 再評估 |

## 踩雷集錦

1. **「review 的目的是抓 bug」**：Bacchelli & Bird 的 570 則意見裡，缺陷類只占 14%，而且多是邊界與運算子這類低階錯誤，正好是 PBT、mutation 擅長的。把人的注意力花在找這類 bug，是把最貴的一層拿去做最便宜的工作。
2. **「切小 PR 是為了合併得快」**：Kudrjavets 等的 84 萬個 PR 顯示大小與合併時間無關。切小的理由是審查品質，以及本章實測的那件事：拆開後互相掩護的手法會各自在 CI 上暴露。
3. **「分流說低風險，就不用看」**：分流繼承政策的洞。v1 政策下 `conftest.py` 讓一整個測試檔消失卻判成自動合併；`addopts --deselect` 被當成依賴問題。分流決定順序，**看效果的檢查**（測試數、測試 ID 比對）才是安全網。
4. **「在 PR 上留意見，agent 下次就會改」**：agent 不記得。意見如果是「以後都別這樣」，就要變成 lint 規則、hook 或 `CLAUDE.md` 的一條；否則下一個 PR 會再犯同一個錯。
5. **「核可代表讀過」**：核可本身不說明讀了什麼。把它綁到清單項目上，並寫明只審了哪些部分，否則核可就是橡皮圖章的另一個名字。
6. **拆 PR 時把「改既有測試」疊在修正下面**：堆疊的意思是後一層依賴前一層。改斷言的那一塊不該成為修正的地基；它要獨立開 PR、由測試的 owner 審（Ch 33）。

## 進階：再往深一層

**依 owner 指派。** Sadowski 描述 Google 的工具會找出「滿足所有檔案 ownership 與 readability 要求的最小審查者集合」；Bacchelli & Bird 發現 owner 的意見更深入。把本章的區塊對到人：「測試」區塊指派測試的 owner，「風險面」裡 `http-surface` 指派安全負責人。GitHub 上的落地方式（CODEOWNERS + branch protection）在 Ch 33、[Ch 42](./42-merge-queue-auto-merge.md)。

**讓分流看效果。** 目前的分流全是靜態的：讀 diff 文字。練習 A 的 R7 在 base 和 PR 上各跑一次測試、逐個測試 ID 比對；把它接進分流，就能把「測試數變少」「某測試從 passed 變 missing」直接放進清單第 1 區，補上一節那兩個漏網的例子。代價是要在 sandbox 裡執行 PR 的程式碼（Ch 39）。

**分流本身也要被審。** `focus.toml` 決定人看什麼，它和 Ch 5 的政策檔一樣是「裁判」：改它的 PR 應該落在 `gate-config`。目前的 Ch 5 政策沒有涵蓋 `lab/ch29/focus.toml` 這個路徑，正式導入時要加。

**面試題型。** 「團隊開始讓 agent 開 PR，審查者抱怨審不完，你怎麼處理？」好的回答分三步：先把機器能做的搬出去並讓結果變成 PR 上的證據；再用風險分流讓人只看四類地方、照固定順序讀；最後限制 PR 大小，超過就退回拆分，而不是要求審查者撐著。

## 動手練習

1. **補洞。** 替 `focus.toml` 或 Ch 5 政策加規則，讓 `agent-fix-b1.patch` 的 `pyproject.toml` 改動在清單上出現「測試被排除」的問題（提示：`addopts`、`--deselect`、`-k`）。重跑 `run.sh`，確認第 8 段的回歸比對仍然全部 `same`；如果你改的是 Ch 5 政策，`same` 會變成什麼？為什麼這是預期的？
2. **量你自己的預算。** 用 Ch 1 動手練習 1 量到的讀碼速度，算出你一次願意花 20 分鐘時能讀幾行，用 `--budget` 傳進去，對 PR #57 和整個 tabsplit 各跑一次。
3. **拆一次真的 PR。** 從你工作 repo 挑一個 agent 參與的大 PR，用 `--split-dir` 拆開，把每一塊單獨套在 base 上跑測試。有沒有哪一塊單獨送出時會紅？
4. **寫你的四個問題。** 替你的系統各寫一個「不可逆操作」與「風險面」的內容規則，拿最近十個合併的 PR 跑一遍，數一數清單點到幾處你當時沒注意的地方。

## 本章重點整理

- 實證研究（Microsoft 2013、Google 2018）顯示 review 的實際產出以理解與改善 code 為主，缺陷只占少數；作者換成 agent 後，「作者學到東西」這個產出消失，「團隊理解」「意圖對齊」「當責」變得更重要。
- 人該審四件事：規格與意圖、測試是否測對東西、風險面、不可逆操作；其餘交給機器，並讓機器的結果以證據形式出現在 PR 上。閱讀順序是先審裁判（CI、政策、測試）再審選手。
- `review_triage.py` 在 Ch 5 風險標籤之上產生有順序、附問題的人審清單；它指出**看哪裡**，不指出**錯在哪**，而且繼承政策的洞，所以要和看效果的檢查一起用。
- 小 PR 的理由是審查品質（有用意見比例）與隔離，不是合併速度；實測拆開 PR #57 後，被恆真斷言掩護的那個 bug 單獨送出時就讓既有測試變紅。
- 橡皮圖章沒有好的量化來源；能做的是減少人審項目、把核可綁到具體清單、超過預算就退回拆分。

## 自我檢核

- [ ] 不看本章，說出 Bacchelli & Bird 研究裡「動機」與「實際產出」差在哪裡，並解釋這個落差對「agent 的 PR 該讓人審什麼」有什麼含意
- [ ] 列出 review 的六種產出，說出作者換成 agent 後哪一種消失、哪幾種變重要，以及消失的那一種要用什麼機制補
- [ ] 解釋「先審裁判，再審選手」的理由，用練習 A 的 PR 舉例
- [ ] 說出分流腳本的兩個實測誤判，以及哪一類檢查接得住它們
- [ ] 有人引用「小 PR 合併比較快」，你能用哪篇研究反駁，又用什麼理由仍然主張小 PR？
- [ ] 解釋 PR #57 拆成三塊之後，為什麼 `settle` 那一塊單獨送出時 CI 會紅，而整包送出時是綠的
- [ ] 想一個你最近核可的 PR：你的核可實際上宣稱了什麼？有沒有哪一項你其實沒看？

## 延伸閱讀

### 論文

- **[Expectations, Outcomes, and Challenges of Modern Code Review](https://www.zora.uzh.ch/entities/publication/f8ec1559-48a9-435c-90fe-d4d4408cf0e1)** — Alberto Bacchelli, Christian Bird，ICSE 2013（DOI 10.1109/ICSE.2013.6606617；連結是蘇黎世大學的開放存取紀錄）
  - **核心貢獻**：用觀察、訪談、570 則意見分類和上千份問卷，指出 review 的動機（找缺陷）和實際產出（改善、理解、知識傳遞）不一致，理解是核心挑戰
  - **讀哪裡**：第 IV 節（動機）、第 V 節（產出，含意見分類圖）、第 VI 節（理解）、第 VII.A 節給實務者的建議；方法細節可以略讀
  - **前提知識**：無；質性研究方法看不懂可以跳過
- **[Modern Code Review: A Case Study at Google](https://research.google/pubs/modern-code-review-a-case-study-at-google/)** — Sadowski, Söderberg, Church, Sipko, Bacchelli，ICSE SEIP 2018
  - **讀哪裡**：第 4.1 節（為什麼引進 review）、第 5.1 節講 ownership、readability 與審查者推薦工具的部分、第 6.2 節的滿意度問卷；變更大小與速度的數字已在 [Ch 1](./01-verification-bottleneck.md) 引用
  - **和本章的關聯**：「review 的首要目的是可理解性」與 owner 指派機制
- **[Characteristics of Useful Code Reviews: An Empirical Study at Microsoft](https://www.microsoft.com/en-us/research/publication/characteristics-of-useful-code-reviews-an-empirical-study-at-microsoft/)** — Bosu, Greiler, Bird，MSR 2015
  - **讀哪裡**：摘要與結果中「哪些因素影響意見的有用程度」；本章只用到「檔案越多、有用意見比例越低」
  - **前提知識**：無；本章只讀了摘要，數字細節請以原文為準
- **[Do Small Code Changes Merge Faster? A Multi-Language Empirical Investigation](https://arxiv.org/abs/2203.05045)** — Kudrjavets, Nagappan, Rastogi，MSR 2022
  - **讀哪裡**：摘要與結果；注意它量的是 time-to-merge，不是缺陷或審查品質
  - **為什麼值得讀**：一個乾淨的反面結果，提醒你分清楚「小 PR 好」的各種理由
- **[The Impact of Code Review Coverage and Code Review Participation on Software Quality](https://rebels.cs.uwaterloo.ca/confpaper/2014/05/30/the-impact-of-code-review-coverage-and-code-review-participation-on-software-quality.html)** — McIntosh, Kamei, Adams, Hassan，MSR 2014
  - **讀哪裡**：摘要與「participation」指標的定義（審查者參與程度怎麼量）
  - **前提知識**：知道多元線性迴歸「控制其他變數」的意思；結論是關聯，不是因果

### 官方文件

- **[Google Engineering Practices：Small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html)** 與 **[What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html)**
  - **讀哪裡**：前者的「Why Write Small CLs?」「What is Small?」「Stacking Multiple Changes on Top of Each Other」；後者的「Tests」「Every Line」
  - **注意**：這是一家公司的工作準則，不是實驗結果；100 行、1000 行是經驗值
- **[git-rebase 文件](https://git-scm.com/docs/git-rebase)**
  - **讀哪裡**：`--update-refs` 選項；本章的堆疊示範就是它
  - **前提知識**：會用 `git rebase`；[open_source Ch 6](../../dev_tools/open_source/06-rebase.md) 有完整介紹

人該審的範圍收窄了，剩下的問題是：機器審查能接手多少？下一章看 AI reviewer 有哪些產品形態、各自怎麼取得上下文，以及選型時該問的問題。

→ [Ch 30 AI reviewer 全景與選型](./30-ai-reviewer-landscape.md)

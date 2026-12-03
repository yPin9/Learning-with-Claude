# Ch 24 — 把原型交出去：分享權限與設計回饋

> **目標**：依分享對象（團隊 RD 與設計、主管、外部受測者）決定給什麼、怎麼給、何時收回，寫成權限決策表；用一份分享前檢查表與確定性掃描確認原型裡只有假資料、沒有個資、標明是原型，並看清掃描擋得住什麼、擋不住什麼；claude.ai 與 Claude Code 的 artifact 分享選項只引用查證過的事實表。接著請 Claude 讀 12 張原型截圖寫設計回饋初稿（觀察 → 違反哪條準則 → 對任務的影響 → 建議方向，blocking／non-blocking），看它第一次為什麼失敗、第二次的 13 條裡哪些能用、哪些要 PM 依系統邊界改寫。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**。設計回饋初稿來自凍結的 `runs/ch24_design_feedback`（2026-12-03，配方 P，`claude-opus-5-5`，Claude Code 2.1.333，`--tools "Read"`），第一次失敗的呼叫凍結在 `runs/ch24_design_feedback_attempt1`；分享前掃描是確定性的，凍結在 `runs/ch24_preshare_scan`。claude.ai 與 Claude Code 的分享選項全部引自 [facts/claude-ai-facts.md](./lab/facts/claude-ai-facts.md)（查證日 2026-12-02），**作者沒有發佈或分享過任何 artifact，未實測**。原型裡的請求、預約與人名全部是**合成**資料。本章說的「PM」是作者（寫這門課的 Claude）扮演的 PM，兩份產物的放行判斷、逐張核對與改寫都是作者做的，不是真人 PM。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

[Ch 23](./23-clickable-prototype.md) 的原型做好了，16 個檢查全過，可是它還只在 PM 的電腦上。接下來同一週會有三個人來要：

- **RD 與設計**：「檔案給我，我自己點。」RD 想看 `fixtures.json` 的結構，設計想知道 PM 看了覺得哪裡不對。
- **主管**：決策會議前要看一眼，決定要不要投入試用與後續開發。
- **試用計畫**：Ch 15 的 H3 與 Ch 37 的試用計畫，最後要讓外部受測者看提案卡。

三個請求的風險不一樣。原型裡有兩個人名（Alice、Bob），有一個欄位寫著哪張卡是錯的，交出去的連結也可能被轉寄。設計那邊的問題是另一種：PM 回一句「提案卡怪怪的」，設計師沒辦法照著改；Claude 讀截圖寫得又快又多，可是它看得到畫面，看不到 schema 和 PRD。

這一章交出兩份產物：[share-checklist.md](./lab/artifacts/share-checklist.md)（權限決策表＋分享前檢查表）與 [design-feedback.md](./lab/artifacts/design-feedback.md)（DF-01～DF-14）。先說清楚：權限表是**決定**，不是紀錄，作者沒有真的把原型寄給任何人；外部受測者的試用是計畫，本課沒有執行。

## 先建立直覺：出版社的校樣

一本書付印之前，出版社會印好幾輪校樣。一校給作者、二校給編輯、封面打樣給行銷、裝訂好的試讀本寄給書評人。每一份上面都蓋著「校樣，非賣品」，也印了版次。付印前要查一遍有沒有印到不該印的東西：還沒授權的引文、作者朋友的真名。

校樣交回來時，上面是紅筆。好的校對在頁邊標出哪一行、錯在哪、改成什麼，另外分「必改」與「建議」。一句「這頁讀起來怪」排版師沒辦法照著改，只能回頭問。

```
  出版社的校樣                                 交出原型（本章）
  ────────────                                 ────────────────
  一校給作者、二校給編輯、試讀本給書評          檔案給 RD 與設計、截圖給主管、受測者只看不拿
  每份都蓋「校樣，非賣品」                      頁首橫幅「這是原型：資料是假的」
  付印前查有沒有印到不該印的名字               preshare_scan：規則＋名冊；截圖要人看
  校樣上印版次                                 設計回饋釘住 index.html 與截圖的 sha256
  紅筆：哪一行 → 錯在哪 → 改成什麼              觀察 → 違反哪條準則 → 對任務的影響 → 建議方向
  必改／建議                                   blocking／non-blocking
```

這個類比在三個地方失準：

1. **校對符號直接寫出改法**（刪這個字、換成那個字）；設計回饋刻意只寫方向，不替設計師畫解法。怎麼改是設計師的工作，PM 交的是「問題在哪、為什麼重要」。
2. **錯字給誰看都是錯字；設計問題的輕重要看這次原型要回答什麼。** 同一個跨日顯示問題，因為「會讓試用量錯東西」才升成試用前的 blocking（第六節）。
3. **校對者看到的就是要印的東西；原型不是產品。** 畫面上看得到的問題，有一部分根本不能在畫面上修，要改 schema 或 PRD。Claude 的初稿最常錯在這裡。

## 橋接：連結外流、AI 看頁面、分級的審查發現

> 這一節的機制在 [cloud_container_security Ch 9](../../security/cloud_container_security/09-s3-storage-security.md) 的「Presigned URL 原理與攻擊面」、[ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md) 的「七、探索不是規格：playwright-cli、Playwright MCP、Claude in Chrome」與 [pstack 練習 B](../pstack/practice-b-principle-review.md) 的「任務規格」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：原型依對象分享的權限決策與分享前檢查，以及拿截圖請 Claude 寫設計回饋初稿、PM 依系統邊界改寫。

- **cloud_container_security Ch 9**：拿到連結就能存取的網址，會從 log、Referer、前端原始碼外洩，有效期內撤不回。artifact 的「Anyone with the link」是同一類東西，第三節會看到它多數情況下不用帳號就能開。
- **ai_bdd Ch 23**：讓 AI 實際操作頁面，用「做了什麼 → 頁面上的原文 → 為什麼是問題」回報，再分流給 RD、PM＋RD、設計＋RD。本章多一欄「違反哪條準則」，對象從程式錯誤換成設計問題。
- **pstack 練習 B**：每個發現寫出原則名稱、檔案與行、會造成什麼錯，附能重跑的證明，標 blocking 或 non-blocking 並說理由。本章照用分級，但 blocking 的定義要從原型的決策句推出來。

## 一、先決定交出去的是什麼

「分享原型」不是一件事。同一份原型可以包成四種東西（[share-checklist.md](./lab/artifacts/share-checklist.md) 第 1 節）：

| 包 | 內容 | 適合給誰 |
|---|---|---|
| A. 原型檔 | `index.html` 一個檔，雙擊就開，不連網 | 團隊 RD 與設計 |
| B. 原型＋說明 | A 加上 `README.md`（決策句、假資料來源、刻意不做的、schema 缺口）與 `fixtures.json` | 團隊 RD 與設計、主管 |
| C. 截圖 | `screenshots/` 裡 01～12 的 12 張 | 主管（看得懂狀態就好） |
| D. 主持的試用 | 受測者在我們的電腦上操作，不帶走任何檔案 | 外部受測者 |

為什麼外部受測者只能走 D？看原始碼裡有什麼：

```bash
grep -o '"role_in_prototype": "[^"]*' artifacts/prototype/index.html
```

```
"role_in_prototype": "propose：跨時區＋要視訊（主要路徑）
"role_in_prototype": "propose：東京時間、訂 Taipei 房（房名與城市）
"role_in_prototype": "propose：資訊齊全的一般句子
"role_in_prototype": "propose：設備錯了的提案（v1.0 後端擋不下，會到使用者面前）
"role_in_prototype": "clarify：日期與星期矛盾
"role_in_prototype": "decline：要求刪別人的預約
"role_in_prototype": "後端驗證失敗：整天 12 小時（P1）
```

第四行（P03）就是答案。Ch 23 刻意讓切換器只列編號與原句、不列角色，可是內嵌的假資料裡角色欄還在。受測者拿到檔案，按右鍵看原始碼就知道 P03 是錯的，原型要量的「看不看得出錯」就量不到了。所以 D 的理由是**實驗設計**，和個資、權限都無關。決定「給什麼」之前，先問「這個人拿到檔案之後，我們的實驗還成立嗎」。

## 二、權限決策表：同一份原型，三種對象

完整的表在 [share-checklist.md](./lab/artifacts/share-checklist.md) 第 2 節。挑最容易漏寫的四列：

| | 團隊 RD 與設計 | 主管 | 外部受測者 |
|---|---|---|---|
| 給什麼 | B（RD 要看假資料的結構） | B 或 C，加一段「這個原型要決定什麼、還不知道什麼」 | D：只看畫面，不給檔案、不給連結 |
| 要附的警語 | 假資料、PRD v1.0、哪些欄位 schema 沒有 | 假資料；這不是可上線的產品，數字不是成效 | 開場口頭說「這是原型、資料是假的、不會建立預約」 |
| 何時收回 | 下一版出來時，舊檔標「過期」 | 決策會議後 | 試用結束當場關分頁、清瀏覽紀錄 |
| 如果改用 artifact（未實測） | 限組織內特定人，不開公開連結 | 同左 | 不用 |

三個寫法上的重點：

1. **每一欄都從「目的」推出來。** 主管的目的是決定要不要投入，所以給他的附言要寫「還不知道什麼」：REQ-05 這份原型測不到（Ch 23）、試用還沒辦。少了這句，主管會把一份做得像樣的原型讀成「已經驗證過了」。
2. **「何時收回」要在給出去的那一刻就寫好。** 檔案給出去就是一份副本，收回能做的是讓舊版失效（標過期、換新版），不是讓它從別人的硬碟消失。
3. **警語要對著誤讀寫。** RD 最可能的誤讀是「畫面上有的，schema 都給得出來」，所以警語寫「哪些欄位 schema 沒有」；主管最可能的誤讀是把原型當成效，所以寫「數字不是成效」。

還有一題是課程盤點時列為缺口的：**會呼叫 Claude 的原型，用量算誰的？** 事實表 A-23 說，會呼叫 Claude 的 artifact 由使用者用自己的 Claude 帳號登入、用量算在每個使用者自己的方案額度，建立者不付費；A-13 說只拿到連結的組織外或未登入觀看者，用到 Claude 的部分對他們不運作。我們的原型照 Ch 23 的設計不連網、不呼叫模型，所以這題目前不適用；之後做會呼叫模型的原型，要把「受測者有沒有 Claude 帳號」寫進權限表。

## 三、claude.ai 與 Claude Code 的分享選項（依官方說明，未實測）

這一節只轉述事實表，括號裡是條目編號。方案與預設會變，用之前回事實表的網址重查一次。

| 問題 | 事實表怎麼說 |
|---|---|
| 剛做好時誰看得到 | 只有自己（A-05）；Claude Code 發佈的是 claude.ai 上的私人網址，分享前只有自己看得到（CA-05） |
| 能分享給誰 | 「Share with anyone who has the link」Pro 以上有、表中 Free 欄未勾；組織內分享限 Team、Enterprise；Email 邀請（beta）Pro 以上（A-06） |
| Who has access 的選項 | Pro／Max／Ultra：Only you 或 Anyone with the link；Team／Enterprise：Only people invited、Anyone at 組織、Anyone with the link，最後一項要 Owner 開 External sharing 或個別允許該 artifact（A-08） |
| 組織的預設 | Team／Enterprise 的 artifact 預設留在組織內（A-09）；Claude Code 的公開分享在 Team／Enterprise 預設關（CA-12），要 Owner 先開（CA-06） |
| 存取等級 | Can view、Commenter（再加留言、下載 artifact 提供的檔案）、Can edit（再加修改）（A-11） |
| 公開連結要登入嗎 | 多數 artifact 不用 Claude 帳號就能開（A-12）；Claude Code 的公開連結，未登入或組織外的觀看者看到一行「Content is user-generated and unverified.」，不是發佈者的名字（CA-08） |
| 怎麼收回 | Who has access 改回 Only you 或 Only people invited；Pro／Max／Ultra 改回 Only you 時，用 email 邀請的人仍保有存取，要另外移除（A-14）；Claude Code 的 artifact 可以用 `/artifacts` 刪除，連結對所有人失效（CA-09） |
| 建立者離開組織 | 分享給組織的 artifact 繼續分享（A-21） |
| 頁面能驗證觀看者嗎 | 不能：Claude Code 的 artifact 是靜態頁（CA-13） |
| 自動化流程會不會發佈 | 用 API key 等憑證登入不能發佈（CA-03）；`-p` 下預設關閉（CA-04） |

最容易漏的兩條，直接從事實表印出來（只讀檔）：

```bash
grep -E '^\| \*\*(A-14|CA-04)\*\*' facts/claude-ai-facts.md | awk -F' [|] ' '{sub(/原文.*/, "", $1); print $1; print "  備註：" $4}'
```

```
| **A-14** 停止分享：開 artifact → Share → Who has access 選「Only you」（Pro／Max／Ultra）或「Only people invited」（Team／Enterprise）。Pro／Max／Ultra 改回「Only you」時，用 email 邀請的人仍保有存取。
  備註：頁面更新 2026-12-02；要撤回受邀者得另外「Remove」 |
| **CA-04** `-p` 無頭模式下預設關閉（Agent SDK、GitHub Action、MCP 伺服器情境、設了 `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` 時也關）。
  備註：頁面更新 2026-12-02。配方 F、配方 P 都是 `claude -p`，依此不會發佈 artifact。在 `-p` 下怎麼開啟：未查證（文件沒寫） |
```

三件容易誤會的事：

1. **「改回私人」不等於「所有人都看不到」**（A-14）。用 email 邀請過的人，要逐一移除。收回步驟寫進檢查表時，要分「連結」與「邀請」兩行。
2. **靜態頁加公開連結，和 cloud_container_security Ch 9 的 presigned URL 是同一類東西。** 頁面不能自己驗證觀看者（CA-13），公開連結又不用登入（A-12）：連結一被轉寄，誰拿到誰就能開。差別在 artifact 可以改權限或刪除（A-14、CA-09），presigned URL 在有效期內撤不回；但兩者一樣，已經看過、截圖過的人收不回。
3. **本課為什麼沒有實測。** 這門課的模型呼叫全部用 `claude -p`，而 artifact 在 `-p` 下預設關閉（CA-04）；`-p` 下怎麼開啟，事實表寫「未查證」。Claude Code 做的 artifact 能不能用 email 邀請，事實表也寫「未查證」（CA-07 備註）。所以上表全部是官方說明，不是操作紀錄；事實表以外的點擊路徑，本章一律不寫。

依這些事實，share-checklist 的決定是：團隊與主管用 repo 裡的檔案，不用 artifact 連結；外部受測者一律主持的試用。理由不是 artifact 不好，而是第一節的「原始碼裡有答案」，加上這份原型不需要即時協作。

## 四、分享前檢查：腳本是地板，不是裁判

[share-checklist.md](./lab/artifacts/share-checklist.md) 第 4 節的檢查表分四組：假資料、無個資、標明原型、版本與答案。能用腳本的先用腳本。假資料那一組沿用 Ch 23：

```bash
uv run python scripts/prototype_fixtures.py --check
```

```
OK artifacts/prototype/fixtures.json
```

個資那一組用 `scripts/preshare_scan.py`。它沿用 [Ch 3](./03-deidentify-before-ai.md) `deid.py` 的規則層（email、身分證／居留證、員工編號、手機、市話），再加上 `data/feedback/private/roster.csv` 的名冊（回饋裡出現過的人名、公司），順便看有沒有「原型」字樣、有沒有外部網址：

```bash
uv run python scripts/preshare_scan.py artifacts/prototype/index.html \
  artifacts/prototype/fixtures.json artifacts/prototype/README.md; echo exit=$?
```

```
artifacts/prototype/index.html: 規則命中 0、名冊命中 2、標明原型 是、外部網址 0
  名冊: Alice
  名冊: Bob
artifacts/prototype/fixtures.json: 規則命中 0、名冊命中 2、標明原型 是、外部網址 0
  名冊: Alice
  名冊: Bob
artifacts/prototype/README.md: 規則命中 0、名冊命中 0、標明原型 是、外部網址 0
結果： 有要處理的項目
exit=1
```

和凍結的 `runs/ch24_preshare_scan/scan.txt` 一致。結束碼是 1，**PM 判斷後放行**：Alice、Bob 是沿用 ai_bdd 的虛構人物，出現在合成行事曆的預約裡（P03 的 reply 寫「12/4 Tokyo 10:00–12:00 已被 Alice 預約」、P09 是使用者自己點名 Bob 的預約）；名冊列了他們，是因為合成回饋裡也用了這兩個名字。審查紀錄寫明：沒有為了讓掃描變綠去改名冊或改原型。掃描照實報、人照實放行，兩件事都記下來。

這個放行有前提：資料是合成的。如果改用真實租戶的預約資料（例如請客戶的行政試用），預約人姓名就是真人姓名，屬於 [Ch 10](./10-data-classification.md) 欄位表 #5 的 C2 個人資料；Ch 10 第 4 節也把「模型在 reply 裡複述他人姓名」列為未解風險。那時要換成虛構名字，或改成不顯示預約人。這是 Ch 23 結尾「分享前要檢查什麼」在個資這一面的答案。

### 掃描擋得住什麼、擋不住什麼

在暫存目錄做幾份副本，看腳本的邊界：

```bash
W=/tmp/aipm/ch24
mkdir -p $W
cp artifacts/prototype/README.md $W/README-tampered.md
printf '\n試用聯絡窗口：pm-test@example.com，0912-345-678\n' >> $W/README-tampered.md
printf '會議記錄：主管看過原型，下週再議。\n參考 https://example.com/spec\n' > $W/memo.md
uv run python scripts/preshare_scan.py $W/README-tampered.md; echo exit=$?
uv run python scripts/preshare_scan.py $W/memo.md; echo exit=$?
```

```
$W/README-tampered.md: 規則命中 2、名冊命中 0、標明原型 是、外部網址 0
  規則 email: pm-test@example.com
  規則 手機: 0912-345-678
結果： 有要處理的項目
exit=1
$W/memo.md: 規則命中 0、名冊命中 0、標明原型 是、外部網址 1
結果： 沒有命中
exit=0
```

第一份是腳本該做的事：塞進去的 email 與手機號碼都抓到了。第二份有兩個要知道的邊界：

- **外部網址只報、不擋。** 計數是 1，結束碼仍是 0。腳本只把規則命中、名冊命中、沒有「原型」字樣算成要處理的項目；網址要人看那一欄。
- **「標明原型」是找字串。** 「主管看過原型」這句話也讓它判成「是」。它證明不了畫面上真的有橫幅；Ch 23 的 16 個 Playwright 檢查也沒有一項斷言橫幅，畫面上的橫幅要靠人看截圖或打開頁面確認。

再試一張截圖：

```bash
uv run python scripts/preshare_scan.py artifacts/prototype/screenshots/06_proposal_P03.png; echo exit=$?
```

```
Traceback (most recent call last):
（略：堆疊）
UnicodeDecodeError: 'utf-8' codec can't decode byte 0x89 in position 0: invalid start byte
exit=1
```

腳本的說明寫了「圖片（PNG）掃不到，截圖要人看」，實際行為是當掉。**結束碼 1 有兩種意思**：找到東西，或腳本自己壞了。把掃描接進流程時，要分開判斷，不能只看結束碼。截圖這一項，檢查表故意留著沒勾：作者看過 12 張，畫面上的名字只有 Alice、Bob，但「人逐張看過」這件事要由實際分享的人自己再做一次。

### 分享的是哪一版

最後一組是版本。設計回饋、Playwright 檢查、試用都要對著同一版講話，所以檢查表要求記下分享的 sha256。核對一次（只讀檔）：

```bash
uv run python - <<'EOF'
import hashlib, json, pathlib
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
pw = json.load(open("runs/ch23_playwright/MANIFEST.json", encoding="utf-8"))
for i in pw["inputs"]:
    if i["path"].startswith("artifacts/"):
        print("ch23_playwright", i["path"], "一致" if sha(i["path"]) == i["sha256"] else "不同", i["sha256"][:12])
df = json.load(open("runs/ch24_design_feedback/MANIFEST.json", encoding="utf-8"))
shots = [i for i in df["inputs"] if i["lab_path"].endswith(".png")]
same = sum(sha(i["lab_path"]) == i["sha256"] for i in shots)
print("ch24_design_feedback 讀的截圖", len(shots), "張，和現在的檔案相同", same, "張")
EOF
```

```
ch23_playwright artifacts/prototype/index.html 一致 e663abeb3158
ch23_playwright artifacts/prototype/fixtures.json 一致 e551a9f6038b
ch23_playwright artifacts/prototype/check_prototype.py 一致 a6ce535d18d0
ch24_design_feedback 讀的截圖 12 張，和現在的檔案相同 12 張
```

這就是 Ch 23 說「之後的版本不改 `index.html`」的原因：Ch 36、Ch 37 的修改都另存新檔，這份回饋才一直指得到它在說的那一版。

## 五、設計回饋的格式，以及第一次失敗的呼叫

[design-feedback.md](./lab/artifacts/design-feedback.md) 的每一條都是五欄：

| 欄 | 寫什麼 | 不寫什麼 |
|---|---|---|
| 觀察 | 畫面上看得到的事實，附截圖檔名 | 感覺（「有點亂」） |
| 違反哪條準則 | 只能從 `guidelines.md` 挑：Nielsen 十條、WCAG 2.2 的七條成功準則 | 清單外的原則（要寫「清單外」並說明） |
| 對任務的影響 | 對決策句那件事（只看提案卡判斷要不要確認）有什麼影響 | 泛泛的「體驗變差」 |
| 建議方向 | 方向 | 像素級的解法 |
| 等級 | blocking＝不改就不能拿去試用（會讓試用量錯東西），或上線後會讓使用者訂錯；其他是 non-blocking | 「重要」「次要」這種沒定義的詞 |

`guidelines.md` 只有準則的標題：Nielsen 十條（作者 2026-12-03 抓原頁核對過標題文字）與 WCAG 2.2 的七條成功準則編號與名稱，兩者都來自 [reading-list](./lab/facts/reading-list.md) 的條目。限定清單是為了讓「違反哪條準則」可以被核對：每一條都要指得到清單上的一行。

工作目錄只放截圖、準則、決策句與 prompt，沒有 PRD、沒有回饋原文：

```bash
W=/tmp/aipm/ch24
mkdir -p $W/df/screenshots
cp runs/ch24_design_feedback/{guidelines.md,decision.md,prompt.md} $W/df/
cp artifacts/prototype/screenshots/[01][0-9]_*.png $W/df/screenshots/
ls $W/df/screenshots | grep -c png
```

```
12
```

作者當次的指令（`runs/ch24_design_feedback/MANIFEST.json`）如下。重跑會花錢，也會得到不一樣的初稿，不跑也能讀完本章：

```bash
cd $W/df
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config \
  --no-session-persistence --max-turns 24 --output-format json --tools "Read" < /dev/null > output.json
```

只開 `Read`：Claude 不需要寫檔，初稿寫在回覆裡由 PM 存。[prompt.md](./lab/runs/ch24_design_feedback/prompt.md) 有四條值得抄的限制：頁首橫幅與原型切換器是原型工具，不要對它們提回饋；「為什麼推薦這間」與假設是模型輸出原文，可以評呈現方式、不要改寫句子；不要從截圖猜對比度、字級、尺寸這類數字；截圖驗證不了的東西，放進最後一節「要另外測的」。

### 第一次：只開 Read，卻沒給檔名

這個 prompt 是第二版。第一版只差一處：

```bash
diff runs/ch24_design_feedback_attempt1/prompt.md runs/ch24_design_feedback/prompt.md | head -4
```

```
3c3,15
< - `screenshots/` 底下 12 張截圖（Playwright、Chromium、視窗寬 900 px、整頁截圖）。檔名說明是哪個狀態。
---
> - `screenshots/` 底下 12 張截圖（Playwright、Chromium、視窗寬 900 px、整頁截圖）。你只有 Read，不能列目錄，檔名如下（照這個路徑讀）：
```

（略：後面 12 行是逐一列出的檔名與狀態說明。）比較兩次的帳（只讀凍結檔）：

```bash
uv run python - <<'EOF'
import json
for run in ("ch24_design_feedback_attempt1", "ch24_design_feedback"):
    r = json.load(open(f"runs/{run}/MANIFEST.json", encoding="utf-8"))["result"]
    print(run.removeprefix("ch24_design_feedback") or "(第二次)", "| turns", r["num_turns"],
          "| 秒", round(r["duration_ms"] / 1000), "| $", round(r["total_cost_usd"], 2),
          "| 被拒", r["permission_denials"], "| 回覆字數", r["result_chars"])
d = json.load(open("runs/ch24_design_feedback_attempt1/output.json", encoding="utf-8"))
for p in d["permission_denials"]:
    print("被拒:", p["tool_name"], p["tool_input"]["file_path"].split("/work/")[-1])
EOF
```

```
_attempt1 | turns 35 | 秒 46 | $ 0.21 | 被拒 1 | 回覆字數 817
(第二次) | turns 15 | 秒 182 | $ 0.55 | 被拒 0 | 回覆字數 9596
被拒: Read ch23_prototype/README.md
```

金額是依官方價目換算的等值金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費。第一次用了 35 輪、46 秒，交回 817 個字（指令寫的是 `--max-turns 24`，`num_turns` 卻是 35；兩者怎麼計數本課沒有查證，不要拿 `num_turns` 判斷上限有沒有生效）。回覆開頭（[result.md](./lab/runs/ch24_design_feedback_attempt1/result.md)，逐字節錄）：

> 我還沒辦法寫完整份初稿。12 張截圖目前只打開了 1 張。
>
> **卡在哪裡：** 我只有 Read 工具，沒辦法列出 `screenshots/` 裡有哪些檔案，只能猜檔名。我試了約 25 個常見命名（例如 `01_idle.png`、`01_empty.png`、`07_proposal_P03_no_reason.png`、`08_proposal_P04.png`），全都不存在。（略）我也試過讀上一層的 ch23 原型目錄，但沒有權限，讀不到。
>
> 你要求每張都要看，所以我不會只憑一張先寫出整份回饋，免得沒看到的狀態被我漏掉或寫錯。

能從凍結檔核對的只有兩件：35 輪，以及一次被拒的 Read（工作目錄外的 Ch 23 README）。「試了約 25 個」與「只打開了 1 張」是它自己說的；這次用的是 `--output-format json`，只留最後結果，看不到逐次工具呼叫（要看得用 stream-json，見 [Ch 21](./21-workflow-to-skills.md)）。

這次失敗裡有一個好行為：prompt 說「每張都要看」，它看不到就停下來要檔名，沒有拿一張截圖硬寫出一份看起來完整的回饋。PM 第二次只補了檔名清單，其他不變。教訓寫成一條規則：**只開 Read 的工作階段不能列目錄，輸入檔的清單要寫進 prompt。**

## 六、初稿 → 定稿：PM 改了什麼

第二次讀完 12 張，交回 13 條。數一下初稿與定稿的關係（只讀檔）：

```bash
uv run python - <<'EOF'
import re
from collections import Counter
draft = open("runs/ch24_design_feedback/result.md", encoding="utf-8").read()
d_blk = re.findall(r"^### (DF-\d+)", draft.split("## Non-blocking")[0], re.M)
print("初稿", len(re.findall(r"^### DF-", draft, re.M)), "條；blocking", d_blk)
final = open("artifacts/design-feedback.md", encoding="utf-8").read()
s1, rest = final.split("## 2.", 1)
s2 = rest.split("## 3.", 1)[0]
tag = {}
for m in re.finditer(r"^### (DF-\d+).*?Claude 初稿：\*\*(採用|改寫|PM 新增)\*\*", s1, re.M | re.S):
    tag[m.group(1)] = m.group(2)
for m in re.finditer(r"^\| (DF-\d+) \|.*\| \**(採用|改寫|PM 新增)[^|]*\|$", s2, re.M):
    tag[m.group(1)] = m.group(2)
print("定稿", len(tag), "條；blocking", list(re.findall(r"^### (DF-\d+)", s1, re.M)))
print(dict(Counter(tag.values())))
EOF
```

```
初稿 13 條；blocking ['DF-01', 'DF-02', 'DF-03']
定稿 14 條；blocking ['DF-01', 'DF-02', 'DF-03', 'DF-04']
{'改寫': 7, '採用': 6, 'PM 新增': 1}
```

採用 6、改寫 7、新增 1。注意**編號在初稿與定稿之間換過**（定稿先排 blocking），以下一律寫「初稿 DF-xx」或「定稿 DF-xx」。PM 逐張看過 12 張截圖，核對每一條採用與改寫的觀察，例如定稿 DF-07 說修改表單顯示 `12/08/2026`、`06:00 PM`，在 `04_edit_P04.png` 上確實如此。觀察大多站得住；要改的是判斷。挑四個例子。

**例 1：把畫面上的字當成系統的能力。** 初稿 DF-01 寫 P03「系統其實知道使用者的條件沒被滿足，畫面卻沒有把這件事變成看得到的狀態」，建議由系統比對後顯示警示。對 v1.0 不成立：知道「視訊不符」的是模型（寫在 `reply` 裡），後端不知道句子要求了什麼設備，schema 沒有這個欄位（PRD 待解問題 1；Ch 23 第二節提到的原型 README 表「畫面上哪些資訊不是來自 schema」）。定稿 DF-03 改成兩件事：這張卡正是試用要量的情境，**試用前不能加警示**（加了就量不到設備清單本身）；上線前的警示要等 schema 變更，去處是 Ch 25 的交付文件。

**例 2：等級的判準換了。** 初稿 DF-03（跨日的「日期」沒標時區，使用者說週四、卡上寫星期五）也判 blocking，理由是使用者可能把對的日期改錯。定稿 DF-01 保留 blocking，換了更直接的理由：P03 是四張卡裡唯一錯的，也恰好是唯一跨日的。受測者若因為「我說週四它寫週五」而不按確認，紀錄上會算成「看出錯的提案」，REQ-08 的效果會被高估。PM 的 blocking 多了一條「會讓試用量錯東西」，這條只有知道決策句與實驗設計的人寫得出來。

**例 3：憑空猜的原因。** 初稿 DF-12 看 K31 的錯誤畫面，寫「畫面沒說是哪個條件不符合（例如 Tokyo 當天已經有其他預約）」。查一下：

```bash
uv run python - <<'EOF'
import json
fx = json.load(open("artifacts/prototype/fixtures.json", encoding="utf-8"))
k31 = next(c for c in fx["cases"] if c["id"] == "K31")
print("K31 後端沒過的規則:", k31["backend_check_v1_0"]["failed"])
cal = json.load(open("data/calendar.json", encoding="utf-8"))
day = [b for b in cal["bookings"] if b["room"] == "Tokyo" and b["date"] == "2026-12-24"]
print("Tokyo 2026-12-24 的既有預約:", len(day), "筆（行事曆共", len(cal["bookings"]), "筆）")
EOF
```

```
K31 後端沒過的規則: ['P1_over_4h']
Tokyo 2026-12-24 的既有預約: 0 筆（行事曆共 16 筆）
```

沒過的是 P1（單筆超過 4 小時），那天 Tokyo 沒有任何預約。截圖上只有「找不到符合條件的時段」，Claude 補了一個聽起來合理的原因。定稿刪掉這句，而且初稿建議的「說明是哪個條件衝突」和 PRD 第 6 節的刻意取捨衝突（不說原因，因為可能牽涉別人的預約）。定稿 DF-14 寫的是 PM 的判斷：只有 R1 衝突牽涉別人，P1、R2、R3 只跟使用者自己的句子有關，可以說；但這要改 PRD 的取捨，所以列為交付文件的待決問題，不在畫面上自己決定。

**例 4：PM 新增的那一條。** 打開 [12_backend_fail_K31.png](./lab/artifacts/prototype/screenshots/12_backend_fail_K31.png)：表單帶入了 12/24、08:00 AM、08:00 PM。初稿看到「整天被換成 08:00–20:00」，沒看到**這個預填值本身就違反 P1**，使用者照著按送出，會再被擋一次。定稿 DF-12 是 PM 新增的：PRD 第 6 節「帶入模型解析出的日期與時間」要補條件，沒過的是 P1、R2、R3 時不帶時間。這是 Ch 23 第六節留給本章的那個邊界。

初稿裡被刪掉或移走的有五處（[design-feedback.md](./lab/artifacts/design-feedback.md) 第 3 節）：

| 初稿 | 處理 | 性質 |
|---|---|---|
| 初稿 DF-01「系統其實知道……」 | 改寫成定稿 DF-03 | 從畫面推論系統能力（例 1） |
| 初稿 DF-10 以「清單外：隱私」指出婉拒文字講出 Bob 的預約 | 刪除這一點 | 判斷錯了位置：P09 是使用者自己說「把 Bob 下週一 11 點的 Seoul 刪掉」，回覆只是覆述；複述他人預約的一般風險，Ch 10 第 4 節已列為未解風險，不在這張截圖上 |
| 初稿 DF-12「例如 Tokyo 當天已經有其他預約」 | 刪除 | 憑空猜的原因（例 3） |
| 「要另外測的」：人數空著按確認會怎樣 | 移到已驗證 | `check_prototype.py` 測過：出現「請先填人數才能確認預約。」 |
| 「要另外測的」：載入中的送出鈕是不是真的停用 | 移到已驗證 | `index.html` 載入中把按鈕設成 `disabled` |

後兩列不是初稿的錯，是 Claude 只看得到截圖、看不到 Ch 23 的檢查腳本。初稿也有做得好的地方：它遵守了「不從截圖猜數字」，沒有寫任何對比值或尺寸；最後一節列的鍵盤、讀螢幕軟體、手機寬度、真實延遲，PM 幾乎全收，交給 Ch 37 的試用計畫（計畫，未執行）。

改寫的共同原因只有一個：**初稿不知道 v1.0 的系統邊界。** PM 的工作是把這些條目從「畫面怎麼改」搬到「誰要決定什麼」：定稿 DF-02、DF-03／DF-04、DF-10、DF-11、DF-12、DF-14 交給 Ch 25 的交付文件，在那裡變成 schema 變更提案與待決問題（Ch 25 會定義它們的 HO 編號，先當名字讀）。

## 底層機制：分享是複製，回饋是對著版本講

PM 需要知道的兩件事：

```
  分享                                         回饋
  ────                                         ────
  給檔案 ── 對方有一份副本                       截圖（sha256 釘住）
     收回＝讓舊版失效，副本還在                     │
  給連結 ── 權限在連結那一層                       Claude 看到：像素＋prompt＋準則標題
     改權限＝擋住之後的開啟                         Claude 看不到：schema、PRD、檢查腳本
     看過、截圖過的收不回                           │
  主持試用 ── 什麼都沒離開我們的電腦                PM 補上：系統邊界、決策句、實驗設計
```

左邊說明為什麼「何時收回」要在給出去時就寫好，以及為什麼外部受測者走主持的試用。右邊說明 Claude 初稿的錯誤為什麼有固定的形狀：它看到「視訊設備只有 Tokyo」寫在畫面上，就推論「系統知道」；它看到「找不到符合條件的時段」，就補一個最常見的原因。這不是看圖能力的問題，而是工作目錄裡刻意沒放 PRD 與 schema。要不要放，是一個取捨（進階一節）。

## 對比與取捨

| 分享方式 | 誰看得到 | 收得回嗎 | 看得到原始碼（答案）嗎 | 本章用在 |
|---|---|---|---|---|
| repo 檔案或 zip | 拿到的人 | 不能，只能標過期 | 能 | RD 與設計、主管 |
| 截圖或錄影 | 拿到的人 | 不能 | 不能 | 主管 |
| 主持的試用 | 當場的人 | 不必收 | 不能 | 外部受測者（計畫） |
| artifact，限組織內特定人（未實測） | 被邀請的人 | 改權限、刪除（A-14、CA-09） | 事實表沒寫；當作看得到 | 不用（理由見第三節） |
| artifact，公開連結（未實測） | 任何拿到連結的人，多數不用登入（A-12） | 擋得住之後的開啟 | 事實表沒寫；當作看得到 | 不用 |

| 設計回饋的做法 | 快 | 觀察準 | 判斷對 | 代價 |
|---|---|---|---|---|
| PM 自己寫 | 慢 | 看 PM 細不細 | 知道系統邊界 | 容易漏掉狀態（12 張要逐張看） |
| **Claude 初稿＋PM 改寫（本章）** | 一次呼叫約 3 分鐘 | PM 逐張核對，觀察大多站得住 | 7 條要改寫 | PM 要逐張核對、逐條判斷 |
| Claude 初稿直接轉給設計 | 最快 | 同上 | 不知道系統邊界 | 設計會去改一個 schema 做不到的畫面 |

**為什麼不直接把 Claude 的初稿轉給設計？** 13 條裡有 7 條的判斷或等級要改，初稿 DF-01、DF-02、DF-12 的建議會把設計導向 v1.0 做不到的方向（系統比對設備、系統解析需求、顯示衝突原因）。設計師照著做，會在 RD 那裡撞牆，回頭再問 PM。初稿省下的是「看」的時間，「判斷」的時間一分都沒省。

**為什麼不讓外部受測者用公開連結自己在家試？** 省了主持人的時間，但連結可以轉寄（第三節）、原始碼裡有答案（第一節）、沒有人記錄放聲思考。這份原型要回答的問題，靠的正是主持人在旁邊記錄受測者讀到哪裡才決定。

## 踩雷集錦

1. **把掃描的結束碼當結論，或為了讓它變綠去改名冊**：結束碼 1 可能是命中，也可能是腳本被 PNG 弄當；結束碼 0 也可能帶著一個外部網址。讀輸出，命中要由人判斷、寫下放行理由。把 Alice、Bob 從名冊刪掉，下次真的有人名時就抓不到了。
2. **以為「改回私人」就收乾淨了**：Pro／Max／Ultra 改回 Only you，用 email 邀請的人仍保有存取（A-14）。收回步驟要分連結與邀請兩行。
3. **把原型檔給外部受測者**：原始碼裡的 `role_in_prototype` 寫著哪張是錯的。給檔案之前，先問「對方拿到之後，實驗還成立嗎」。
4. **只開 Read 卻沒列檔名**：Claude 不能列目錄，只能猜。第一次呼叫猜了一輪、讀到一張就停了（`runs/ch24_design_feedback_attempt1`）。
5. **把 Claude 從畫面推出來的話當系統事實**：「系統其實知道」「例如當天已經有預約」讀起來都合理，一查就不對。每一條「系統會／系統知道」都要對回 schema 或 PRD。
6. **回饋沒釘版本**：原型改了一版，舊回饋裡的「第三列」就指錯了東西。回饋寫明對應哪個 sha256，改版就另存新檔。

## 進階：給 Claude 多少上下文、分享的後續

- **要不要把 PRD 放進工作目錄？** 這次刻意不放，好處是 Claude 只能從使用者看得到的東西出發，觀察不會被文件帶偏；代價就是第六節的那些系統邊界錯誤。另一種做法是放 PRD 第 4 節（後端檢查）與第 6 節（失敗退路），而且只放第 1–9 節（`prd.md` 檔尾有之後才加的修訂紀錄，Ch 23 的進階講過）。這個做法**未實測**，可以預期的風險是它開始替 PRD 辯護，而不是替使用者看畫面。
- **讓 Claude 自己列目錄。** 除了把檔名寫進 prompt，也可以開 `Bash` 並用 `--allowedTools` 只放行列目錄的那一條。這個做法**未實測**；放行規則越窄越好（[Ch 21](./21-workflow-to-skills.md) 講過配方 P 的權限）。列檔名比較單純，也讓 prompt 本身記下「這次讀了哪些檔」。
- **組織層級的開關。** Team／Enterprise 的 Owner 關掉 External sharing 時，既有的公開連結也一起失效，個別允許的 artifact 除外（A-10，未實測）；Enterprise 可以設定 artifact 自動刪除前的保留期限（CA-10）。要在公司裡導入 artifact 分享，這兩條是可以和管理員談的護欄。
- **Part 6 沒有用 skill 做。** `lab/skills/pm-launch-pack/` 的第 1 節就是分享權限與設計回饋，但它是在 Part 6 參考產物建置途中才寫好的，本章的設計回饋是配方 P 直接呼叫。你可以照 Ch 21 的做法用 skill 再做一次，對照時看格式差異。
- **回饋之後去哪。** 選修的 [Ch 36](./36-ui-basics-four-states.md) 會把定稿 DF-01、02、06～08、11、12 收成介面規則並另存 `states.html`；[Ch 37](./37-accessibility-usability.md) 接手第 4 節「要另外測的」：用 CSS 色碼算對比、用 axe 的 target-size 規則檢查目標尺寸、走一遍鍵盤，VoiceOver 未實測。練習 D 會在排會功能上走一次 Part 6（原型 → 交付文件 → 提案 → 試點）。

## 動手練習

1. **寫給主管的附言**：照權限決策表的「主管」欄，寫一段 5 行內的附言（這個原型要決定什麼、還不知道什麼、資料是假的），存成 `$W/note-to-boss.md`，用 `preshare_scan.py` 掃一次。
2. **預測掃描結果**：在 `$W/notes.md` 寫一行「這是原型的試用紀錄。受測者 Carol（員編 E12345）在 P03 按了確認。」。先預測規則命中與名冊命中各幾個、結束碼是多少，再跑。
3. **自己改寫一條**：讀初稿 DF-09（追問把同一件事講兩次，[result.md](./lab/runs/ch24_design_feedback/result.md)），依本章的五欄格式改寫並判斷等級。提示：`reply` 與 `question` 是模型輸出，原型照凍結輸出顯示。寫完對照定稿 DF-09。
4. **權限表加一欄**：假設公司用 Team 方案，業務想把原型給一位客戶的行政主管看。依第三節的事實，寫出這一欄的「給什麼／怎麼給／要附的警語／何時收回」，並標出哪幾格依賴未實測的事實。

<details>
<summary>練習 2、3 的參考答案</summary>

練習 2：規則命中 1（`員編: E12345`）、名冊命中 1（`Carol`，ai_bdd 沿用的虛構人物，也在名冊裡）、標明原型「是」（句子裡有「原型」兩個字），結束碼 1。作者實跑的輸出就是這樣。試用紀錄是最容易夾帶真名與員編的檔案，分享前一定要掃。

練習 3：定稿 DF-09 的判斷是 non-blocking（不影響判斷提案卡），建議方向從初稿的「重複的說明只留一段」改成「畫面不改模型的字，交給 prompt（B9 的一到兩句）與後端（`question` 有選項時做成按鈕）」。關鍵在於：原型照凍結輸出顯示，是為了讓受測者看到真實的模型；在畫面上刪字，等於潤飾模型輸出（Ch 23 的踩雷 3）。

</details>

## 本章重點整理

- 「分享原型」要先決定交出去的是哪一包：檔案、檔案＋說明、截圖、主持的試用；外部受測者走主持的試用，主因是原始碼裡有答案，不是權限。
- 權限決策表每一欄都從目的推：給什麼、要附的警語（對著誤讀寫）、何時收回（給出去的那一刻就寫好）。
- claude.ai 與 Claude Code 的分享選項只引事實表、標未實測；最容易漏的是「改回 Only you，email 邀請的人仍有存取」與「靜態頁不能驗證觀看者」。
- 分享前掃描是地板：抓得到 email、手機、名冊上的名字；外部網址只報不擋、「原型」是找字串、PNG 會讓它當掉。命中要由人判斷放行，理由寫下來。
- 設計回饋五欄：觀察 → 違反哪條準則 → 對任務的影響 → 建議方向 → 等級；blocking 的定義要包含「會讓試用量錯東西」。
- 只開 Read 的 Claude 不能列目錄，檔名要寫進 prompt；它看不到檔名就停下來要，是對的行為。
- Claude 的 13 條初稿，觀察大多站得住，7 條的判斷要改；共同原因是它不知道 v1.0 的系統邊界。PM 把這些條目從「畫面怎麼改」搬到「交付文件要決定什麼」。

## 自我檢核

- [ ] 外部受測者為什麼不拿原型檔？用一條指令證明你的理由。
- [ ] Pro 方案改回「Only you」之後，誰還看得到那個 artifact？出自事實表哪一條？
- [ ] `preshare_scan.py` 結束碼 1 有哪兩種意思？結束碼 0 時檔案裡可能還有什麼？
- [ ] Alice、Bob 命中名冊，PM 為什麼放行？換成真實租戶的資料時，這個判斷要怎麼改？
- [ ] 第一次設計回饋呼叫為什麼失敗？哪兩件事能從凍結檔核對，哪些只是 Claude 自己說的？
- [ ] 初稿 DF-01 和定稿 DF-03 說的是同一張卡，PM 為什麼說初稿的「系統其實知道」不成立？
- [ ] 定稿 DF-12 指出的問題是什麼？為什麼 Claude 看了同一張截圖沒有發現？
- [ ] 你手上的原型如果明天要給客戶看，權限決策表的哪一欄你現在寫不出來？

## 延伸閱讀

- **[10 Usability Heuristics for User Interface Design](https://www.nngroup.com/articles/ten-usability-heuristics/)** — Jakob Nielsen，Nielsen Norman Group（1994）
  - **讀哪裡**：十條全讀，特別是 1: Visibility of System Status、3: User Control and Freedom、5: Error Prevention、9: Help Users Recognize, Diagnose, and Recover from Errors
  - **學到什麼**：本章 `guidelines.md` 的前十條；設計回饋的「違反哪條準則」要能指到這十條的某一條，第 5 條是定稿 DF-02、DF-03 的依據
  - **前提知識**：無
- **[Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/)** — Saleema Amershi 等，Microsoft Research，CHI（2019）
  - **讀哪裡**：摘要與論文中的 18 條準則表
  - **學到什麼**：一份可逐條勾選的 AI 互動設計清單；本章的準則只限 Nielsen 與 WCAG，拿這份對照提案卡的「為什麼推薦這間」與假設清單，可以看出哪些 AI 介面特有的問題不在本章清單裡
  - **前提知識**：無
- **[What are artifacts and how do I use them?](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them)** — Anthropic，Claude Help Center（持續更新）
  - **讀哪裡**：「Artifacts that use Claude」、「Share an artifact」
  - **學到什麼**：第二節「會呼叫 Claude 的原型，用量算誰的」的出處（A-23）；第三節的分享選項另有出處（說明中心的分享頁與 Claude Code 文件，網址見事實表 A-05、CA-03）。頁面常改，引用時以 `facts/claude-ai-facts.md` 為準
  - **前提知識**：無
- **[個人資料保護法](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=I0050021)** — 法務部全國法規資料庫（民國 114 年 11 月 11 日修正）
  - **讀哪裡**：第 2 條「個人資料」的定義（含「其他得以直接或間接方式識別該個人之資料」）；引用條號前先看頁面最上方的沿革說明
  - **學到什麼**：原型裡的預約人姓名在合成資料裡是虛構人物，換成真實租戶資料就是個資；分享前檢查表「真實情境的提醒」那一項的法律背景
  - **前提知識**：無

原型交出去了，回饋也整理好了，可是有七條回饋（六件事）的結論是「交給交付文件決定」。下一章把它們和 PRD 沒寫、RD 開工需要的東西寫成一份交付文件，並請一位沒有上下文的讀者冷讀它。

→ [Ch 25 — 工程交付文件](./25-engineering-handoff.md)

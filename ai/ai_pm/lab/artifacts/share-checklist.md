# 分享原型：權限決策表與分享前檢查表（Ch 24）

> 狀態：PM 定案（2026-12-03，Part 6）。對象是 Ch 23 的可點擊原型（[prototype/README.md](prototype/README.md)）。
> 這份沒有 Claude 草稿，也沒有新的模型呼叫：PM 依原型的內容、`facts/claude-ai-facts.md`（查證日 2026-12-02）與確定性掃描 `scripts/preshare_scan.py`（輸出凍結在 `runs/ch24_preshare_scan/scan.txt`）寫成。
> **作者沒有在 claude.ai 或 Claude Code 發佈、分享過任何 artifact。** 下面凡是 claude.ai／Claude Code 的分享選項，都只引用事實表的條目（寫編號），依官方說明，**未實測**，不寫點擊路徑。`claude -p` 下 artifact 預設關閉（事實表 CA-04），這門課的模型呼叫全部用 `-p`，所以作者也沒有辦法順手試。
> 寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。

## 1. 先決定要分享的是什麼

| 東西 | 內容 | 適合給誰 |
|---|---|---|
| A. 原型檔 | `artifacts/prototype/index.html` 一個檔，雙擊就能開，不連網 | 團隊 RD 與設計 |
| B. 原型＋說明 | A 加上 `prototype/README.md`（決策問題、假資料來源、刻意不做的、schema 缺口）與 `fixtures.json` | 團隊 RD 與設計、主管 |
| C. 截圖 | `prototype/screenshots/` 的 12 張 | 主管（看得懂狀態就好，不必操作） |
| D. 主持的試用 | 受測者在我們的電腦上操作，不帶走任何檔案 | 外部受測者 |

原型的原始碼裡有 `role_in_prototype`（哪張卡是錯的）。給受測者檔案，等於把答案一起給出去：這是外部受測者只走 D 的主要理由，和權限無關。

## 2. 權限決策表

| | 團隊 RD 與設計 | 主管 | 外部受測者 |
|---|---|---|---|
| 目的 | 看懂要做什麼、找出做不到的地方（例如 schema 缺的兩個欄位） | 決定要不要投入試用與後續開發 | 回答原型的決策問題：看提案卡能不能判斷要不要確認 |
| 給什麼 | B（含 `fixtures.json`，RD 要看假資料的結構） | B 或 C；加一段「這個原型要決定什麼、還不知道什麼」 | D：只看畫面，不給檔案、不給連結 |
| 怎麼給 | repo 內的檔案或 zip；團隊頻道貼路徑 | 同左；會議上直接開 | 主持人的電腦，`delay` 設成 3700 或 5900（README「狀態與變體」） |
| 能不能改 | 可以改自己的副本；定稿版只由 PM 改（審查紀錄記在 README） | 只看 | 只操作，不能改 |
| 留言 | 在 PR 或 Ch 24 的設計回饋表（[design-feedback.md](design-feedback.md)） | 會議紀錄 | 主持人記錄放聲思考，不請受測者自己寫 |
| 要附的警語 | 假資料、v1.0、哪些欄位 schema 沒有 | 假資料；這不是可上線的產品，數字不是成效 | 開場口頭說明「這是原型、資料是假的、不會建立預約」；畫面上的橫幅也寫了 |
| 何時收回 | 下一版原型出來時，舊檔標「過期」 | 決策會議後 | 試用結束當場關閉分頁、清除瀏覽紀錄 |
| 如果改用 claude.ai 或 Claude Code 的 artifact 分享（未實測） | 限組織內的特定人；不開公開連結 | 限組織內的特定人 | **不用**：見第 3 節 |

## 3. 如果要用 claude.ai 或 Claude Code 的 artifact 分享（依官方說明，未實測）

這一節只轉述事實表，作者沒有操作過。方案與預設會變，用之前重查一次。

**預設與可見範圍**

- 新做的 artifact 一開始只有自己看得到（A-05）；Claude Code 發佈的 artifact 也是私人網址，分享前只有自己看得到（CA-05）。
- Team／Enterprise 的 artifact 預設留在組織內，能不能分享到組織外由 Owner 決定（A-09）；Claude Code 的公開分享在 Team／Enterprise 預設關閉（CA-12），要 Owner 先開（CA-06）。
- Pro／Max／Ultra 沒有管理員管理（CA-07），「組織外」指你以外的所有人（A-13）。

**分享選項**

- 新版 artifact 的分享選項依方案不同：「Share with anyone who has the link」Pro 以上有、表中 Free 欄未勾；組織內分享限 Team、Enterprise；Email 邀請（beta）Pro 以上（A-06）。
- 「Who has access」的選項：Pro／Max／Ultra 是 Only you 或 Anyone with the link；Team／Enterprise 是 Only people invited、Anyone at 組織、Anyone with the link（最後一項要 Owner 開 External sharing）（A-08）。
- 存取等級三種：Can view、Commenter、Can edit（A-11）。
- 用「Anyone with the link」分享時，多數 artifact 不用 Claude 帳號就能開（A-12）；拿連結的組織外觀看者看不到、也不能加留言（A-13）。Claude Code 的公開連結觀看者看到的是一行「Content is user-generated and unverified.」標示，不是發佈者的名字（CA-08）。
- Email 邀請組織外的人每個 artifact 最多 50 位，待接受的邀請 30 天後失效（A-15）。

**收回**

- 停止分享：在 Who has access 改回 Only you 或 Only people invited；Pro／Max／Ultra 改回 Only you 時，用 email 邀請的人仍保有存取（A-14）。這一點很容易漏：「改回私人」不等於「所有人都看不到」。
- 手機 App 不能改分享設定（A-16）。
- Claude Code 的 artifact 可以用 `/artifacts` 刪除，刪了連結對所有人失效（CA-09）。
- 建立者離開組織後，分享給組織的 artifact 繼續分享（A-21）。

**對這份原型的含意**

- Claude Code 的 artifact 是靜態頁、不能自己驗證觀看者（CA-13）。原型本來就是靜態頁，技術上放得上去；但「不能驗證觀看者」加上「公開連結不用登入」（A-12），表示連結一外流就收不回已經看過的人。
- 用 API key 登入的工作階段不能發佈（CA-03），`-p` 下預設關閉（CA-04）：自動化流程裡不會意外發佈，要發佈只能人在互動工作階段做。
- 決定：團隊與主管用 repo 裡的檔案，不用 artifact 連結；外部受測者一律主持的試用。理由是第 1 節的「原始碼裡有答案」，以及這份原型不需要即時協作。要改用 artifact，先確認方案（A-06）與 Owner 的設定（A-09、CA-12），並只開給組織內的特定人。

## 4. 分享前檢查表

每次分享前逐項打勾；任何一項沒過就不分享。

### 假資料

- [x] 模型輸出全部來自凍結的功能呼叫（`runs/poc_v0`、`runs/costhard_v0_haiku` 的 K31），沒有任何真實使用者的句子：`uv run python scripts/prototype_fixtures.py --check` → `OK`
- [x] 房間、規則、「現在」來自 `data/calendar.json`（合成的示範租戶）
- [x] 原型不呼叫模型、不連網：`check_prototype.py` 的「沒有對外請求」通過（`runs/ch23_playwright/output.txt`）

### 無個資

- [x] 規則層（email、身分證／居留證、員工編號、手機、市話）：`uv run python scripts/preshare_scan.py artifacts/prototype/index.html artifacts/prototype/fixtures.json artifacts/prototype/README.md` → 三個檔都是規則命中 0（`runs/ch24_preshare_scan/scan.txt`）
- [x] 名冊層：`index.html` 與 `fixtures.json` 各命中 2 個名字（Alice、Bob），掃描結束碼 1。**人判斷後放行**：兩人是沿用 ai_bdd 的虛構人物，出現在合成行事曆的預約裡（P03 的「已被 Alice 預約」、P09 的「目前由 Bob 預約」），不是回饋裡的真人。名冊把他們列進去，是因為回饋資料裡也用了這兩個虛構名字。掃描照實報、人照實放行，兩件事都記下來。
- [ ] 截圖：PNG 掃描掃不到，**人逐張看過**才能勾。作者看過 12 張，畫面上的名字只有 Alice、Bob（同上）
- [x] 真實情境的提醒：這份原型如果改用真實租戶的預約資料（例如請客戶的行政試用），預約人姓名就是真人姓名，屬於 C2 個人資料（[data-classification.md](data-classification.md) 欄位 #5）。那時要換成虛構名字，或改成不顯示預約人

### 標明原型

- [x] 畫面最上方一直有橫幅「這是原型：資料是假的，不會建立真的預約。」（人看截圖確認；`check_prototype.py` 的 16 項檢查沒有斷言橫幅）
- [x] 成功畫面寫「這是原型，實際上沒有建立任何預約」
- [x] 原型切換器用不同的樣式框起來，標「不是產品的一部分」
- [x] 給受測者時，開場口頭再說一次（橫幅可能被忽略）

### 版本與答案

- [x] 分享的是哪一版：`runs/ch23_playwright/MANIFEST.json` 記了 `index.html` 的 sha256
- [x] 外部受測者不拿到檔案（原始碼裡有 `role_in_prototype`）
- [ ] 試用用的 `delay`、變體參數寫進試用腳本（Ch 37）

勾選是作者 2026-12-03 對定稿版做的；兩個沒勾的，一個要人看截圖（作者看過，但檢查表要由分享的人自己再勾），一個屬於 Ch 37。

## 審查紀錄

- 沒有 Claude 草稿。PM 依事實表與確定性掃描寫成。
- 掃描結束碼 1 沒有被「修」掉：Alice、Bob 命中名冊是真的，判斷「可以放行」是人做的，理由寫在檢查表裡。沒有為了讓掃描變綠去改名冊或改原型。
- 事實表沒有的東西（例如 artifact 的版本紀錄、分享後能不能看到誰開過）不寫，也不猜。

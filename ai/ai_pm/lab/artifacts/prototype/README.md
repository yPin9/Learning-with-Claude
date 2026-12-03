# 可點擊原型：一句話訂會議室（Ch 23）

**這個原型要幫我們決定一件事：使用者只看提案卡、不打開表單，能不能正確判斷要不要按「確認」；提案卡上的設備清單（REQ-08）與雙時區時間（REQ-05）有沒有幫他看出錯的提案。**

（這一句在請 Claude 動手之前寫好，之後的每個取捨都回來對照它。）

> 狀態：PM 定稿（2026-12-03，Part 6）。起草：Claude（`runs/ch23_prototype/`，配方 P、claude-opus-5-5、Claude Code 2.1.333、`--permission-mode acceptEdits`；草稿原樣在 `runs/ch23_prototype/workdir_after/index.html`）。PM 改了什麼見文末「審查紀錄」。
> 根據的是 PRD v1.0（[prd.md](../prd.md) 第 1–9 節）：提案卡顯示模型做的假設、情境送預約人姓名。寫這份原型時還沒做錯誤分析（Part 7）。
> 寫的人是作者（寫這門課的 Claude），扮演 PM 審查 Claude 的草稿並定案，不是真人 PM。

## 檔案

| 檔案 | 內容 |
|---|---|
| `index.html` | 原型本體：單一 HTML 檔，純 HTML＋CSS＋原生 JS，不連任何外部資源，假資料內嵌 |
| `fixtures.json` | 假資料，由 `uv run python scripts/prototype_fixtures.py` 從凍結輸出產生（`--check` 可核對），不要手改 |
| `check_prototype.py` | Playwright（Python 1.64.1）走過每個狀態、用 `get_by_role` 斷言關鍵元素、檢查內嵌假資料和 `fixtures.json` 完全相同、截圖 |
| `screenshots/` | `check_prototype.py` 產生的 12 張截圖；`states-*.png` 4 張是 Ch 36 的 `check_states.py` 產生的 |
| `states.html`、`check_states.py` | Ch 36 另存的四狀態版（空、載入中、錯誤、成功）與它的檢查，見文末「選修 A」 |
| `index-a11y.html`、`states-a11y.html` | Ch 37 修過無障礙問題的版本（原檔不動），見文末「選修 A」 |

重跑（在 `lab/` 底下）：

```bash
uv run playwright install chromium        # 第一次；作者環境的 chromium 是 156.0.8078.4
uv run python scripts/prototype_fixtures.py --check
uv run python artifacts/prototype/check_prototype.py
open artifacts/prototype/index.html       # macOS；或直接用瀏覽器開檔
```

作者的實跑輸出凍結在 `runs/ch23_playwright/output.txt`（定稿版，16 項全過）與 `runs/ch23_playwright/output_claude_draft.txt`（Claude 的原版，15／16：只差 PM 後來加的 `notes` 開關）。

## 假資料從哪來

全部來自凍結的功能呼叫（配方 F、`claude-haiku-5-5`、`prompts/booking_v0.md`、2026-12-02），模型輸出一字不改，原型沒有呼叫模型：

| case | 來源 | 在原型裡扮演 | v1.0 後端檢查 |
|---|---|---|---|
| P04 | `runs/poc_v0` | 主要路徑：倫敦時間、要視訊 → Tokyo | 通過 |
| P05 | `runs/poc_v0` | 東京時間、訂 Taipei 房（房名與城市） | 通過 |
| P01 | `runs/poc_v0` | 資訊齊全的一般句子 | 通過 |
| P03 | `runs/poc_v0` | **設備錯了的提案**：要跟紐約視訊，模型提了只有螢幕的 Taipei | 通過（v1.0 後端看不出設備錯，這筆會到使用者面前） |
| P08 | `runs/poc_v0` | 追問：日期與星期矛盾 | — |
| P09 | `runs/poc_v0` | 婉拒：要求刪別人的預約 | — |
| K31 | `runs/costhard_v0_haiku` | 後端驗證失敗：「整天」被提成 08:00–20:00，違反 P1 | 不通過（`P1_over_4h`） |

K31 不是 poc_v0 的：poc_v0 的 10 筆裡沒有後端擋得下的輸出（唯一沒過 `grade.py` 的 P03 錯在設備，v1.0 的後端檢查不了）。要示範「後端驗證失敗」這個畫面，只能從另一個凍結 run 借一筆。

「v1.0 後端檢查」一欄是 `scripts/grade.py` 的 `hard_checks` 在**不知道句子要求什麼設備**的條件下重算的（正式環境沒有 gold），所以 P03 顯示通過。這正是 PRD 待解問題 1。

## 畫面上哪些資訊不是來自 schema

原型做出來之後，最有用的發現是這張表：提案卡上有三樣東西，`schema/booking.schema.json` 給不出來。

| 畫面上的資訊 | 原型從哪拿 | 正式產品要從哪拿 |
|---|---|---|
| 對方時區的時間（「倫敦時間（UTC+0）10:00–11:30」） | `fixtures.json` 的 `prototype_only.other_tz`，PM 手填 | schema 沒有「原始時間與時區」欄位。要顯示 REQ-05，就得加欄位（模型抽出來的）或由後端另外解析句子；這和 PRD 待解問題 1 是同一個缺口 |
| 「為什麼推薦這間」 | 直接顯示 `reply` 原文 | schema 沒有理由欄位；目前只能用 `reply` |
| 句子要求的設備 | `prototype_only.required_equipment`，**原型刻意不顯示**（它等於標準答案） | schema 沒有；後端因此重驗不了 B3 的設備 |

另外三樣是前端自己算的、和模型無關：日期的星期幾、時長（「60 分鐘」）、表單的 R2／R3／P1 檢查。房間的容量與設備來自租戶設定（`data/calendar.json`），不是模型輸出。

這張表交給 Ch 25 的交付文件，變成 schema 變更提案（[handoff.md](../handoff.md)）。

## 狀態與變體

所有狀態都能用 URL 直接打開並停住；頁面最上方的「原型切換器（不是產品的一部分）」做的是同一件事。

| 狀態 | URL 參數 | 哪些 case 有 |
|---|---|---|
| 輸入（預設，走正常流程） | `?case=P04` | 全部 |
| 載入中（停住） | `?case=P04&state=loading` | 全部 |
| 提案卡 | `?case=P04&state=proposal` | P04、P05、P01、P03 |
| 預約成功 | `state=confirmed` | 同上 |
| 修改表單 | `state=edit` | 同上 |
| 追問 | `?case=P08&state=clarify` | P08 |
| 婉拒 | `?case=P09&state=decline` | P09 |
| 錯誤：模型逾時 | `state=timeout` | 全部 |
| 錯誤：後端驗證失敗 | `?case=K31&state=backend_fail` | K31 |

變體開關（預設都是 `on`）：

| 參數 | 關掉時 | 要比較什麼 |
|---|---|---|
| `equip=off` | 提案卡不列設備 | 有沒有 REQ-08 |
| `tz=off` | 不顯示對方時區那一欄 | 有沒有 REQ-05 |
| `notes=off` | 不顯示 `reply` 與假設，只剩結構化欄位與房間設定 | 把「模型自己招認」的文字拿掉，才量得到 REQ-08、REQ-05 本身（見審查紀錄第 1 條） |

`delay` 控制載入中停留的毫秒數（預設 1200）。Ch 9 成本實跑的 Haiku p95 是一般題 3.7 秒、難題 5.9 秒（KEY_NUMBERS §C，`claude -p` 在作者機器上的數字）；拿去給人試用時，把 `delay` 設成 3700 或 5900，才不會讓原型比真的快。

## 怎麼用它回答第一句的問題

這份原型的用法寫在 Ch 37 的試用回饋（那一章會辦試用）；這裡先寫原型能支持的比較：

1. 同一位受測者看 P04、P05、P01、P03 四張提案卡，每張問「你會按確認嗎？為什麼？」。P03 是唯一錯的那張。
2. 一半的人看 `notes=off&equip=on&tz=on`，另一半看 `notes=off&equip=off&tz=off`。只有 `notes=off` 時，「有沒有發現 P03 不對」才是在量設備清單的作用；`notes=on` 時 P03 的 `reply` 自己寫了「視訊設備只有 Tokyo……因此提案改訂 Taipei」，讀到這句就看得出錯，量不到 REQ-08。
3. 雙時區（REQ-05）有沒有幫上忙，**這份原型測不到**：四張提案卡的時間都換算對了，對方時區那一欄又是 PM 手填的正確值。凍結的 Part 2 輸出裡沒有時區算錯的提案可以借。要測就得手做一張「時區錯了」的卡，那張就是 PM 編的，不是模型輸出，要標明。

## 刻意不做的

| 不做 | 理由 |
|---|---|
| 呼叫模型 | 原型要回答的是「看卡片能不能判斷」，不是「模型做不做得到」（那是 Ch 8 的 PoC）。接上模型，每次看到的卡片都不一樣，受測者之間不能比 |
| 第二輪追問的回應 | 沒有凍結的第二輪輸出；按「回答」只顯示一行原型說明，不編 |
| 模型拒答／API 錯誤、輸出不合 schema、確認時被訂走、追問上限這四種退路 | 前三種畫面和「逾時」幾乎一樣（PRD 第 6 節），沒有新的設計問題；追問上限要第三輪輸出 |
| 確認時的後端重驗、衝突檢查 | 原型沒有後端；在提案卡上把人數填得超過容量照樣會「成功」 |
| 事件（EVT-01～07） | 原型不送事件；試用時用錄影與觀察記錄 |
| P09 的 `question` | 婉拒畫面只顯示 `reply`。那句 `question` 向使用者要名字，違反 PRD 第 7 節第 2 點（「模型不得向使用者索取姓名」），不該出現在使用者面前；這是 prompt v1 的已知缺口（PRD 第 9 節最後一列） |
| 手機版面調校 | 版面會隨寬度折行，但沒有針對手機設計；要不要做看 Ch 37 的試用對象 |
| 提示 P03 可能錯了 | 原型要看使用者自己看不看得出來；切換器的 case 選單也只列編號與原句，不列它在原型裡扮演什麼 |

## 已知限制

- 輸入框打什麼都會回這個 case 的凍結輸出。受測者如果改了句子，看到的仍是原句的結果：試用時請受測者不要改句子，或只把輸入框當成展示。
- 日期與時間輸入框用瀏覽器原生元件，顯示格式跟著作業系統的地區設定（作者的截圖是 `12/24/2026`、`08:00 AM`），不是台灣常見的寫法。
- 內嵌的假資料（`<script type="application/json">`）保留了 `role_in_prototype`，看原始碼的人會看到哪張卡是錯的；只拿畫面給人試用不受影響。

## 審查紀錄

Claude 的草稿（`runs/ch23_prototype/workdir_after/index.html`）做完了要求的全部狀態，`check_prototype.py` 對它跑 16 項過 15 項（`runs/ch23_playwright/output_claude_draft.txt`；沒過的那項測的是 PM 後來加的開關）。內嵌的假資料和 `fixtures.json` 完全相同：Claude 沒有改模型輸出。它自己沒能在瀏覽器裡驗證：7 次 Bash 呼叫（`python3`、`node`、`sed -i`、`rm`）都被權限擋下（`--allowedTools` 只放行 `uv run python scripts/*`，工作目錄裡沒有 `scripts/`），它照實在回覆裡說了「我沒有在瀏覽器裡實際點過一遍」。驗證由 PM 用 Playwright 做。

PM 改了什麼：

1. **加了 `notes` 開關（不顯示 `reply` 與假設）。** 依據是 Claude 回覆裡的盲點分析：P03 的 `reply` 和第三條假設自己寫出了「視訊設備只有 Tokyo」，使用者讀到就知道錯，設備清單有沒有顯示都一樣，量不出 REQ-08。PM 同意這個判斷，加開關讓試用可以拿掉這段文字。Claude 同一段還建議「換成 v1.1 的版面」：PRD 檔尾的修訂紀錄已經有 v1.1 那一列（工作目錄裡的 `prd.md` 是整份檔），但這份原型寫在 Part 6，錯誤分析還沒做，PM 不以 v1.1 為依據，只以「量得到 REQ-08」為依據。
2. **README 的「測不到」寫明。** Claude 指出四張提案卡沒有時區算錯的，REQ-05 有沒有幫上忙這份原型測不到；PM 把它寫進「怎麼用它回答第一句的問題」第 3 點，沒有為了湊答案去編一張時區錯的卡。
3. **保留 Claude 自己加的時長顯示**（「60 分鐘」，前端用 `start`、`end` 相減）：不靠模型，和 P1 的 4 小時上限有關，留著；列進「不是來自 schema」那一節。
4. **保留 Claude 的兩個判斷**：不顯示 P09 的 `question`（它要使用者的名字）、切換器不列 `role_in_prototype`。兩者都寫進「刻意不做的」。
5. **沒有改的**：模型輸出一字未動（`check_prototype.py` 逐字比對）；版面、文案、無障礙寫法照 Claude 的版本。版面問題（日期格式、K31 帶入的時段本身就超過 4 小時等）留給 Ch 24 的設計回饋，見 [design-feedback.md](../design-feedback.md)。

## 選修 A：四狀態版與無障礙修改（Ch 36–37，2026-12-03 追加）

這一節是選修 A 追加的；上面各節（Ch 23 的定稿與審查紀錄）沒有改，`index.html` 也沒有改（`runs/ch23_playwright` 與 Ch 24 的設計回饋釘了它的 sha256）。

| 檔案 | 章 | 內容 | 檢查與凍結輸出 |
|---|---|---|---|
| `states.html` | Ch 36 | 以 `index.html` 另存擴充：`?state=empty｜loading｜error｜success`，錯誤分 `error=backend_fail｜timeout｜api_error`，載入中 `slow=on` 直接顯示「比平常久」；內嵌假資料和 `fixtures.json` 逐字相同 | `check_states.py` 15 項 → `runs/ch36_states/`；規則對照 [ui-rules.md](../ui-rules.md) |
| `index-a11y.html`、`states-a11y.html` | Ch 37 | 修改 A1～A4（焦點被置頂橫幅蓋住、橫幅不在地標裡、320px 要左右捲、K31 從表單訂完焦點掉回 body）；差異檔 `runs/ch37_axe/*-a11y.diff` | `scripts/axe_scan.py` → `runs/ch37_axe/`；`scripts/keyboard_walk.py` → `runs/ch37_keyboard/`；`scripts/contrast.py` → `runs/ch37_contrast/`；清單 [a11y-checklist.md](../a11y-checklist.md) |

重跑（在 `lab/` 底下）：

```bash
uv run python artifacts/prototype/check_states.py --shots /tmp/aipm/ch36/shots   # 不加 --shots 會覆寫 screenshots/states-*.png（作者環境內容相同）
npm ci                                                                            # axe-core 4.14.1（package.json／package-lock.json 釘版本）
uv run python scripts/axe_scan.py artifacts/prototype/index.html artifacts/prototype/states.html --out /tmp/aipm/ch37/axe
uv run python scripts/keyboard_walk.py artifacts/prototype/index.html artifacts/prototype/states.html
uv run python scripts/contrast.py
```

版本：axe-core **4.14.1**（npm，integrity `sha512-FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ==`，MPL-2.0；`node_modules/` 不進 repo），Playwright Python 1.64.1，chromium 156.0.8078.4，Node v26.11.0、npm 11.20.0。axe 的 `target-size`（WCAG 2.2 SC 2.5.8）在 4.14.1 預設關閉，`axe_scan.py` 明確打開。

注意：`npm ci` 會在 `lab/node_modules/` 放 axe-core（git 不追蹤），但 repo 根目錄的 `tools/check_repo.py` 會掃到它附的 README、報一串失效連結；跑完 axe 之後 `rm -rf node_modules`，要再掃時重新 `npm ci`。

拿去給人試用的不是 `states.html`（它的「系統沒有核對：設備」會提醒受測者看設備）；試用版要以 `index-a11y.html` 為底另做，前置條件見 [usability-test-plan.md](../usability-test-plan.md) 第 2 節（目前都還沒做）。

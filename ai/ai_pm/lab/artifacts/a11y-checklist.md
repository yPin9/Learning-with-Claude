# 無障礙檢查清單：一句話訂會議室的原型（Ch 37）

> 狀態：PM 定稿（2026-12-03，選修 A）。對象：Ch 23 的 [prototype/index.html](prototype/index.html) 與 Ch 36 的 [prototype/states.html](prototype/states.html)；找到的問題修在另存的 [prototype/index-a11y.html](prototype/index-a11y.html)、[prototype/states-a11y.html](prototype/states-a11y.html)，原檔不動（Ch 23、Ch 36 的凍結檢查釘了它們的 sha256），所以修前修後可以並排。
> 標準：WCAG 2.2 AA。清單用到的條號、標題、等級都對照 W3C 原文核對過（`runs/ch37_axe/wcag22_sc_check.txt`，2026-12-03 用 curl 抓 <https://www.w3.org/TR/WCAG22/>）；4.1.1 Parsing 在 WCAG 2.2 已標為「Obsolete and removed」，不列。
> 沒有模型呼叫、沒有 Claude 草稿。所有結果來自三支確定性腳本的凍結輸出：`scripts/axe_scan.py`（Playwright＋axe-core 4.14.1）→ `runs/ch37_axe/`，`scripts/keyboard_walk.py` → `runs/ch37_keyboard/`，`scripts/contrast.py` → `runs/ch37_contrast/`。寫的人是作者（寫這門課的 Claude）扮演 PM，不是真人 PM，也不是無障礙專家。
> **螢幕閱讀器（VoiceOver）未實測。** 鍵盤是 headless Chromium 的模擬，不是真人用鍵盤操作。

## 重跑

在 `lab/` 底下：

```bash
npm ci                                       # 第一次：裝 package.json 釘的 axe-core 4.14.1
uv run playwright install chromium           # 第一次；作者環境 chromium 156.0.8078.4
uv run python scripts/axe_scan.py artifacts/prototype/index.html artifacts/prototype/states.html --out /tmp/aipm/ch37/axe
uv run python scripts/keyboard_walk.py artifacts/prototype/index.html artifacts/prototype/states.html
uv run python scripts/contrast.py
```

修改後的版本把檔名換成 `index-a11y.html`、`states-a11y.html` 再跑一次。完整指令在各 run 目錄的 `command.sh`。

注意：`npm ci` 會在 `lab/node_modules/` 放 axe-core（git 不追蹤），但 repo 根目錄的 `tools/check_repo.py` 會掃到它附的 README、報一串失效連結；跑完 axe 之後 `rm -rf node_modules`，要再掃時重新 `npm ci`。

## 結果總表

| # | WCAG 2.2 條號（等級） | 檢什麼 | 怎麼測 | 修改前 | 修改後 |
|---|---|---|---|---|---|
| A11Y-01 | 1.4.3 Contrast (Minimum)（AA） | 文字對比 ≥ 4.5（大字 3） | `contrast.py` 算 CSS 色組；axe `color-contrast` 算畫面上的文字 | 通過：14 組文字最低 7.16（主要按鈕白字、次要按鈕藍字）；axe 24 畫面通過、1 畫面「要人看」（見下） | 同左（修改沒動顏色） |
| A11Y-02 | 1.4.11 Non-text Contrast（AA） | 欄位邊框、按鈕邊界、焦點外框 ≥ 3 | `contrast.py` | 通過：6 組最低 4.38（焦點外框畫在切換器黃底上） | 同左 |
| A11Y-03 | 1.4.10 Reflow（AA） | 320 CSS px 寬不用左右捲 | `axe_scan.py` 用 320px 視窗量 `scrollWidth` | **不通過**：25 個畫面全部要左右捲（727px） | 通過：0 個 |
| A11Y-04 | 2.1.1 Keyboard（A） | 只用鍵盤完成整件事 | `keyboard_walk.py` 四條流程 | index 的 K31 流程訂不成（見 A11Y-06）；其他三條完成 | 四條都走到「預約已建立」 |
| A11Y-05 | 2.1.2 No Keyboard Trap（A） | 焦點能離開每個元件 | 每個代表畫面 Tab、Shift+Tab 各走一圈 | 通過：16 圈全部走完 | 同左 |
| A11Y-06 | 2.4.3 Focus Order（A） | 焦點順序合理、畫面換了焦點有去處 | 同上，看順序與每次換畫面後焦點在哪 | **不通過一處**：index 的 K31 退回表單、送出後只剩原型說明，焦點掉回 body | 通過 |
| A11Y-07 | 2.4.7 Focus Visible（AA） | 鍵盤焦點看得到 | 每一步記 `:focus-visible` 與外框；截圖人看 | 通過：3px `#b35900` 外框；日期、時間欄的圖示用瀏覽器自己的框 | 同左 |
| A11Y-08 | 2.4.11 Focus Not Obscured (Minimum)（AA，2.2 新增） | 焦點元素不被作者做的東西整個蓋住 | 每一步量焦點元素和置頂橫幅的重疊 | **不通過**：整個被蓋住 8 次（index 6、states 2），部分 1 次 | 通過：0 次 |
| A11Y-09 | 2.5.8 Target Size (Minimum)（AA，2.2 新增） | 點擊目標 ≥ 24×24 CSS px 或間距夠 | axe `target-size`（4.14.1 預設關閉，腳本手動打開） | 通過：25 個畫面都通過（axe 計 250 個節點，是各畫面加總，同一個按鈕在不同畫面重複計） | 同左 |
| A11Y-10 | 3.3.1 Error Identification（A）、3.3.3 Error Suggestion（AA） | 錯誤用文字指出哪裡錯、知道怎麼改就告訴使用者 | 人看錯誤訊息；`check_prototype.py`、`check_states.py` 斷言文字 | 表單錯誤通過；後端驗證失敗只說「找不到符合條件的時段」，見下 | 同左（刻意不改，HO-Q15） |
| A11Y-11 | 1.3.1 Info and Relationships（A）、4.1.2 Name, Role, Value（A）、3.1.1 Language of Page（A） | 標題、標籤、清單、地標、語言寫在標記裡 | axe（`label`、`select-name`、`button-name`、`heading-order`、`definition-list`、`list`、`html-lang-valid`…）；best-practice 的 `region` | WCAG 規則全過；`region` 25 個畫面各 1 處（置頂橫幅不在地標裡） | 全過，`region` 0 |
| A11Y-12 | 4.1.3 Status Messages（AA） | 載入、錯誤、成功的訊息不用移焦點也能被輔助科技讀到 | 結構：看 `role="status"`／`role="alert"`；實際唸不唸：VoiceOver | 結構有；**唸不唸未實測** | 同左 |
| — | （報讀軟體整體） | 用 VoiceOver 走完一次 | 未做 | **未實測** | **未實測** |

修改前合計：axe 在 25 個畫面各報 1 條 best-practice 違規、WCAG A／AA 規則 0 條（`runs/ch37_axe/output_before.txt`）；但 Reflow、Focus Not Obscured、Focus Order 三條不通過是 axe 沒抓到、靠量尺寸與鍵盤走查找到的。axe-core 的 README 寫它平均只能自動找到約 57% 的問題，這次就是一個例子。

## 逐條說明

### A11Y-01、02 對比

- `contrast.py` 用 WCAG 2.2 的相對亮度公式算 23 組（判定 20 組，`runs/ch37_contrast/output_before.txt`），比值只捨不入。另外掃兩個檔案裡出現的每個 `#色碼`，都在某一組或排除清單裡（排除的是錯誤框與成功框的裝飾邊框，附理由）。
- 停用的按鈕（灰底白字 5.32）依 1.4.3 屬於非作用中的元件，豁免，照列。
- 例句按鈕（states.html）的淺灰底對白底 1.09、邊框 1.67：按鈕裡有文字，邊框不是辨識它的必要資訊，1.4.11 不要求；但「看起來像不像可以點」是試用要觀察的事（[usability-test-plan.md](usability-test-plan.md)）。
- 算不到的：原生日期、時間欄裡的「--:-- --」與月曆圖示由瀏覽器畫，CSS 沒有色碼；axe 的 `color-contrast` 也不檢查原生元件內部。標成「人看」，作者只看過截圖，沒有量。
- axe 的那一筆「要人看」：index `proposal_P03_confirm_error`（P03 不填人數按確認），焦點移到人數欄、頁面往下捲，置頂橫幅蓋住了上方切換器的一個標籤，axe 算不出它的背景色。人看：被蓋住的是捲出畫面的內容，不是焦點元素，不算對比問題；修改後同一筆仍在（`output_after.txt`），結論一樣。

### A11Y-03 Reflow（修改 A3）

- 320px 寬時，每個畫面的頁寬都是 727px。`runs/ch37_axe/reflow_culprit.txt` 列出右緣超出 320 的元素：全部在原型切換器裡（列出整句原句的 case 下拉選單 727px；states 的錯誤種類下拉選單 404px），產品介面沒有。修改只動切換器（給下拉選單 `max-width: 100%`），修改後 0 個畫面要左右捲。
- 切換器不是產品的一部分，但它在頁面上，拿這個頁面給人試用時一樣會左右捲，所以照樣算、照樣修。

### A11Y-04～06 鍵盤（修改 A4）

`runs/ch37_keyboard/output_before.txt`，視窗 900×600：

- **順序**：兩個檔案都是先經過原型切換器（index 5 個、states 4 個下拉選單），才到產品的輸入框。正式產品沒有切換器；試用時要先告訴受測者這一段可以跳過。
- **換畫面後的焦點**：按 Enter 送出後，焦點移到結果的標題（「預約提案：請確認」「找不到符合條件的時段」）；再按一次 Tab 就到「確認預約」或表單第一欄。index 的 P04 流程共按 9 次鍵、states 的 P04 流程（從空狀態點例句開始）12 次。
- **不通過的一處**：index 的 K31（後端驗證失敗）退回表單，填好送出後，畫面只剩一段原型說明「K31 沒通過後端檢查……所以沒有『confirmed』這個畫面」，焦點掉回 body。原因是原型的「這個 case 能看哪些狀態」表把後端驗證失敗的 case 排除在成功畫面之外，沒想到使用者會從退回的表單訂成。這不只是鍵盤問題，用滑鼠一樣看不到成功畫面；是鍵盤走查走到才發現。修改 A4 讓「已經從表單送出」的情況可以顯示成功畫面；states.html 本來就沒有這個問題。
- **原生欄位**：日期欄裡 Tab 會走 4 站（月、日、年、月曆圖示），時間欄也是 4 站（時、分、上下午、時鐘圖示）；作者環境下方向鍵 ↓ 沒有改變收合的房間下拉選單的值，打字「Tok」才選到 Tokyo（腳本照實記錄）。這些是瀏覽器的行為，原型改不了；寫進試用計畫，讓受測者用自己習慣的方式選。
- **Escape**：在輸入框與表單欄位上按 Escape，畫面與焦點都沒變。頁面沒有對話框或彈出層，2.1.2 不要求 Escape 有作用；記錄下來是為了之後加對話框時有對照。

### A11Y-07 Focus Visible

所有可聚焦的元件都是 3px `#b35900` 外框、外移 2px。腳本記到「Tab 到了但 `:focus-visible` 不成立」每個檔案 6 次，全部是日期欄、時間欄的最後一站（月曆、時鐘圖示）；日期欄的月曆圖示，Chromium 自己畫了藍框，看得到（`runs/ch37_keyboard/date_stop4.png`）；時鐘圖示是同一種元件，沒有另外截圖。用程式移焦點的標題（`tabindex="-1"`）沒有外框，它們不是可操作的元件，不在 2.4.7 範圍內。

### A11Y-08 Focus Not Obscured（修改 A1）

- 原型最上面的「這是原型」橫幅是 `position: sticky`。從頁尾按 Shift+Tab 往回走時，瀏覽器把焦點元素捲到視窗頂端，正好在橫幅底下：index 有 6 次整個被蓋住（切換器的下拉選單）、1 次部分被蓋住（P03 提案卡的人數欄），states 2 次整個被蓋住。整個被蓋住是 2.4.11（AA）不通過；部分被蓋住只違反 AAA 的 2.4.12。
- 這個問題用 900×1100 的截圖視窗看不出來（頁面幾乎不用捲），把視窗調矮到 600 才出現。
- 修改 A1：`html { scroll-padding-top: 5rem; }`，捲動時在上方留出橫幅的高度（窄螢幕橫幅會折成兩行，所以留 5rem）。修改後 0 次。

### A11Y-09 Target Size

axe-core 4.14.1 的 `target-size` 規則預設是關的（規則定義裡是 `enabled:!1`，`runs/ch37_axe/axe_target_size_default.txt`）；不打開的話，結果的 passes、violations、incomplete、inapplicable 四欄都不會出現這條規則，「0 違規」就和 2.5.8 無關。`axe_scan.py` 明確打開它（`output_before.txt` 第二行印出選項），25 個畫面都通過（axe 計 250 個節點，是各畫面加總）。教訓：「0 違規」要先確認那條規則有跑。

### A11Y-10 錯誤訊息

- 表單錯誤：用文字寫出哪裡錯（「單筆預約最長 4 小時。」「結束時間要晚於開始時間。」），`role="alert"`；P03 不填人數按確認時，訊息出現且焦點移到人數欄。通過。
- 後端驗證失敗（K31）：只說「找不到符合條件的時段」，不說是哪一條。3.3.3 的例外是「會危害內容的安全或目的」：R1 衝突牽涉別人的預約，不說有理由；但 K31 沒過的是 P1（超過 4 小時），只和使用者自己的句子有關，系統知道怎麼改卻沒說。PM 的判斷：照 3.3.3 這裡應該說，但這是 PRD 第 6 節的刻意取捨，HO-Q15 還沒定案，畫面不自己改；states.html 在每張表單上方放了固定的規則說明（3.3.2 Labels or Instructions），算是緩解，不是解決。

### A11Y-11 結構（修改 A2）

- axe 的 WCAG 規則全部通過，包括欄位都有標籤、按鈕有名稱、標題層級、dl 結構、語言 `zh-Hant-TW`。
- best-practice 的 `region`：置頂橫幅是 `<p>`，不在任何地標裡，報讀軟體用地標跳轉時跳不到它。它不是 WCAG 準則（不影響 AA 判定），但修起來很便宜：修改 A2 把它改成 `<aside aria-label="原型提示">`。

### A11Y-12 Status Messages（未實測）

- 結構上：載入中、成功畫面是 `role="status"`，錯誤是 `role="alert"`，不需要移焦點。
- 風險：兩個原型每次換畫面都是整塊重畫，`role="status"` 的區塊和它的文字是**同時**插進頁面的。有些報讀軟體只唸「已經在頁面上的 live region 內容變化」，同時插入的可能不唸。states.html 的「比平常久」是寫進已經存在的 status 區塊，這種比較穩。
- 沒有用 VoiceOver 實測，所以兩種寫法哪個在 VoiceOver 上會唸、哪個不會，**這份清單不下結論**，也沒有為它改程式（沒有證據就改，改完也驗證不了）。要做就是：macOS 打開 VoiceOver、用 Safari 打開兩個檔案，走一次 P04 與 K31，記錄每個狀態變化有沒有被唸出來、雙時區兩欄唸出來分不分得清（Ch 24 設計回饋第 4 節列的那一項）。

## 修了什麼（修前修後並排）

| 修改 | 對應 | index-a11y.html | states-a11y.html | 差異檔 |
|---|---|---|---|---|
| A1 `scroll-padding-top: 5rem` | A11Y-08 | 有 | 有 | `runs/ch37_axe/index-a11y.diff`、`states-a11y.diff` |
| A2 橫幅改成 `<aside aria-label="原型提示">` | A11Y-11 | 有 | 有 | 同上 |
| A3 切換器下拉選單 `max-width: 100%` | A11Y-03 | 有 | 有 | 同上 |
| A4 從表單送出的預約可以顯示成功畫面 | A11Y-06 | 有 | 不需要 | `index-a11y.diff` |

修改後的檔案跑原本的功能檢查仍全過：`check_prototype.py` 16／16（`runs/ch37_axe/check_prototype_index-a11y.txt`）、`check_states.py` 15／15（`check_states_states-a11y.txt`），內嵌假資料和 `fixtures.json` 仍逐字相同；截圖寫到暫存，沒有覆寫 Ch 23、Ch 36 的截圖。修改後重掃：axe 0 違規、320px 0 個畫面左右捲、焦點被蓋住 0 次、四條鍵盤流程全部完成（`output_after.txt`）。

## 沒有做的

- **VoiceOver（螢幕閱讀器）**：未實測，見 A11Y-12。
- **放大到 200% 文字、文字間距（1.4.4、1.4.12）**：沒有量。320px 的重排（A11Y-03）涵蓋了一部分放大時的情況，但不等於這兩條。
- **真人鍵盤使用者**：腳本的 Tab 順序是 headless Chromium 的；真實瀏覽器的 Tab 還會經過網址列等瀏覽器介面，其他瀏覽器（Safari、Firefox）的 Tab 行為沒有測。
- **手機上的觸控與報讀（TalkBack、iOS VoiceOver）**：沒有做。
- **index.html 本身**：沒有改。要拿去試用的版本見 [usability-test-plan.md](usability-test-plan.md) 的前置條件。

## 審查紀錄

1. 沒有 Claude 草稿：選修 A 規定不呼叫模型。清單的條目由作者扮演 PM 從 Ch 24 設計回饋第 4 節「截圖看不出來、要另外測的」展開，加上 1.4.10、2.1.2、2.4.3、1.3.1／4.1.2；每條的條號、標題、等級都對過 W3C 原文。
2. 掃描的畫面清單列了每個檔案 12～13 個畫面，含先點按鈕才會出現的表單與錯誤訊息；只開預設網址的話，每個檔案只會掃到輸入畫面。
3. `target-size` 明確打開，理由在 A11Y-09：axe 4.14.1 預設關閉它，沒打開的「0 違規」不能拿來宣稱 2.5.8 通過。
4. 鍵盤走查允許同一個日期、時間欄位連停 4 次，不算焦點陷阱：這兩種原生欄位裡 Tab 會走過內部分段，最後停在圖示（`runs/ch37_keyboard/date_picker_focus.txt` 與 `date_stop4.png`）。門檻寫在 `keyboard_walk.py` 的說明裡。
5. 修改沒有直接動 index.html 與 states.html：前者被 `runs/ch23_playwright` 與 Ch 24 的設計回饋引用，後者被 `runs/ch36_states` 引用，改了會讓那幾章的驗證對不上。代價是試用要用哪一份檔案多了一個選擇，寫在試用計畫裡。
6. axe 只報了一條 best-practice，但人工量測找到三條 AA／A 不通過（1.4.10、2.4.11、2.4.3）。PM 的結論：axe 跑完是起點，不是結論；這門課的原型如果只看 axe 的報告，會帶著三個問題去試用。

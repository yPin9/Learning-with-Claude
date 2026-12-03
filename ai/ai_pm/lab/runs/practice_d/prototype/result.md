我用 pm-prototype skill 做好了 `index.html`，是單一檔案。我沒辦法執行任何東西，所以沒開過瀏覽器，也沒做 Playwright 或 axe 檢查。目前的檢查只有讀程式碼和逐欄核對內嵌的假資料，要等你跑過才算驗證。

開始前寫的一句話目的是：這個原型要幫我們決定，主辦人只看後端畫的候選卡（各地當地時間、會議室或純線上、為什麼列這個時段），能不能直接點一個；以及看到婉拒裡的放寬建議時，會接著做下一步，還是離開。

一、狀態和打開的方式

所有狀態都可以用 `?case=<id>&state=<狀態>&local=on|off&why=on|off&reply=on|off&delay=1200` 直接打開並停住。沒給 `state` 就從輸入畫面開始，走正常流程。

- `state=empty`：輸入框是空的。下面「可以這樣講」列了 SA07、SA25、SA16 三個案例的原句，各有一個「填入這句」按鈕。空白送出時會在輸入框下方顯示錯誤，說明要先輸入一句話。
- `state=input`（預設）：輸入框有可見標籤「用一句話排會」，預先填好目前案例的 `text`，還有「送出」按鈕。
- `state=loading`：用 URL 打開會一直停在載入中，畫面帶 `role="status"`。從輸入畫面按送出時，停 `delay` 毫秒（預設 1200）後依 `action` 切到下一個畫面。
- `state=result`：候選時段畫面，例如 `?case=SA07&state=result`。
- `state=chosen`：選了第一張卡之後的成功畫面，帶 `role="status"`。
- `state=clarify`：追問，例如 `?case=SA14&state=clarify`。
- `state=decline`：婉拒，例如 `?case=SA16&state=decline` 或 `?case=SA18&state=decline`。
- `state=error`：呼叫失敗，任何案例都能打開，帶 `role="alert"`。
- `state=form`：OPT-B 表單。用 URL 打開時會帶入該案例的條件。suggest 案例的說明文字和「修改條件」打開時一樣，其他案例和「改用表單」一樣。空白表單要從錯誤畫面按「改用表單」進去。

有一個你沒指定、我自己訂的規則：`result`、`clarify`、`decline` 都會依案例的 `action` 對到正確的畫面，`chosen` 用在非 suggest 案例時也一樣。例如 `case=SA14&state=result` 會顯示追問，網址和切換器也會跟著改成 `clarify`。這樣是為了避免硬把沒有卡片的案例畫成候選畫面。

切換器是 `<aside>`，名字是「原型切換器（不是產品的一部分）」，用虛線框和灰底，和產品介面分開。裡面有 5 個原生 `<select>`，各有 `<label>`。案例選單只列 id 和原句。切換器改了會用 `history.replaceState` 更新網址並重畫，不會搶走焦點。在產品裡按按鈕換畫面時，焦點會移到新畫面的標題（`h2`，tabindex=-1），網址和切換器也會跟著更新。

二、每一樣資訊的來源

頁首橫幅放在 `<header>`，不是 sticky 也不是 fixed：
- 租戶名稱來自 `tenant`。
- 「現在」來自 `now` 和 `now_weekday`。
- 「這是原型，資料是虛構的，不會送出邀請」是固定文案。
- 「使用者是 Alice 王雅琪（台北辦公室）」也是固定文案，照你的說明寫的。

「你說：「…」」：使用者在輸入框送出的文字。沒有走輸入流程時（例如用 URL 直接打開）用 `cases[].text`。

「系統理解的條件」：
- 與會者：`model_output.attendees`，經 `backend.attendee_names` 換成姓名。
- 時長：`query.duration_min`。`default_duration` 為 true 時，加上固定文案「句子沒講時長，用預設值」。
- 日期範圍：`query.date_from`～`date_to`，只顯示月/日。沒有星期，因為規定不能自己算。
- 時段：`query.not_before`～`not_after`，null 的那一端不顯示，兩端都 null 就整列不顯示。
- 台北現場人數：`query.onsite`，null 時整列不顯示（SA14）。
- 需要的設備：`query.needs` 經 `equipment_names` 換成中文，空的顯示「不需要」。
- 工作時間外的例外：`query.hours_override`，只有不是空的才顯示，用姓名加當地起訖。
- 「修改條件」按鈕和說明「改了條件會由規則式查詢重算，沒有 AI 說明」是固定文案（PRD REQ-09.2）。

「排會助理的說明」：`model_output.reply` 原文，用 textContent 放進去，只出現一次。

候選卡：全部取自 `backend.cards[i]`。
- 標題：`date`（月/日）、`weekday`、`start`–`end`，例如「12/14（一）16:00–17:00」。
- 「台北時間，N 分鐘」：`duration_min`。
- 每位與會者一行：`local_times[]` 的 `name`、`office`、`local_start`–`local_end`。
- 當地日期和台北不同時，加上 `local_date` 和 `local_weekday`，並標「當地日期和台北不同」。這份資料裡沒有這種情況，但有寫處理。
- `in_work_hours` 為 true 時標「工作時間內」，false 時標「工作時間外」，再接「句子裡明說當地 `override.start`–`override.end` 可以」。標籤除了顏色也有文字。
- 地點：`room.name`、`capacity`、`equipment`。有房間而且 `online` 為 true 時加「另附線上會議連結」。`room` 為 null 時顯示「純線上（開線上會議連結）」。
- 「為什麼列這個時段」：`reasons`。
- 卡片最上方的「候選 1／3」是我自己加的，數字從陣列位置算。每張卡是 `<article>`，用 `aria-labelledby` 指向卡片標題。「選這個時段」按鈕用 `aria-describedby` 連到同一個標題。

成功畫面：時間、地點、與會者都來自被選那張卡。「邀請已送出」、「已訂會議室／純線上」、「這是原型，實際不會送出；正式產品點選時後端會再重查（PRD 第 4 節）」都是固定文案。

追問：`model_output.reply`、`model_output.question` 原文。回答框的標籤「你的回答」和按「回答」後那一行原型說明都是固定文案。

婉拒：`model_output.reply` 原文，加上和候選畫面同一個「系統理解的條件」區塊，再加「改用表單」按鈕。

錯誤畫面：全部是固定文案，照 PRD 第 6 節第一列寫。

OPT-B 表單：帶入的值來自 `query` 和 `attendees`（與會者換成姓名）。設備的勾選框列出 `equipment_names` 的三種。SA08 這類有 `hours_override` 的案例，會多一行固定文案說明「表單沒有欄位可以帶入（PRD Q20 待解）」。

完全沒有顯示的：`assumptions`、`role_in_prototype`、`model_output.candidates`、模型自己的 `online`、`duration_ms`、`recheck_reasons`。

三、刻意沒做的（頁尾也列了）

- 不呼叫模型，只用凍結輸出。
- 後端重驗沒過、改顯示 OPT-B 清單的退路：這批 40 筆輸出沒有一筆被擋，所以沒有為它編一筆輸出。
- 點選時重查沒過的畫面（「這個時段剛剛不能用了」），以及「沒有可行區段而且呼叫失敗」的固定文案：沒有對應的假資料。
- 追問的第二輪。
- OPT-B 的計算。
- 卡片上的資料更新時間（REQ-01）：fixtures 沒有這個欄位，所以沒放。
- `assumptions`。
- 登入、真實行事曆、多筆預約、正式樣式系統。
- `reply=off` 只作用在候選畫面。追問和婉拒畫面的 reply 是那個畫面唯一的說明，所以照常顯示，切換器上也寫了這一點。

四、建議你用 Playwright 檢查的項目

1. 解析 `#fixtures` 的 JSON，和 `inputs/fixtures.json` 做深度比對，必須完全相同。這是我最擔心的一項，因為我是手動改寫排版後重抄的。
2. 原始碼裡沒有 `http://`、`https://`、`new Date`、`Date.now`。網路請求只有那一個 HTML 檔。
3. 每個 case 的 reply 和 question 文字和 fixtures 逐字相同。
4. 主要路徑：打開 `?case=SA07` → 按「送出」 → 看到 `role=status`「正在找時段」 → 約 1.2 秒後出現 3 個 article，標題分別是 12/14（一）、12/16（三）、12/17（四）的 16:00–17:00 → 點第二張卡的「選這個時段」 → 成功畫面是 12/16，有 `role=status`，焦點在標題上。
5. 每種狀態各截一張圖，每個 case 的 result、clarify、decline 也要截。重點看：卡片沒有 assumptions；SA08 三張卡上 Alice 都標「工作時間外」，並寫明是句子裡明說的；SA25、SA22、SA06 顯示 Tokyo 房、容量 12、視訊設備和白板。
6. `local=off`、`why=off`、`reply=off` 各自讓對應的內容消失，其他內容不受影響。
7. `state=loading` 等 3 秒以上仍然停在載入中。
8. `state=error`：有 `role=alert`，沒有任何 article。按「改用表單」後表單的每個欄位都是空的。
9. 從 SA16 婉拒按「改用表單」或「修改條件」：時長 30、日期 12/08～12/09、現場 1 人。按「找時段」出現原型說明。SA14 按「回答」只出現原型說明，沒有編出第二輪的回應。
10. 寬度 320px 時，每個狀態都檢查 `document.documentElement.scrollWidth <= 320`。
11. 只用鍵盤（Tab、Enter）從輸入走到成功畫面。用 axe-core 掃每一種狀態，看對比和標籤。螢幕閱讀器沒有實測，要標「未實測」。
12. 用 `get_by_role("button", name="選這個時段")` 會找到多個按鈕，用 `.nth(i)` 選。

五、我認為回答 README 問題時最大的盲點

1. 卡片不會出錯：凍結的 40 筆沒有一筆被擋，挑進原型的案例裡所有人也都在工作時間內，或是明說的例外。這樣看不出主辦人「不回去私訊、直接點」，是因為卡片的資訊足夠，還是因為每張卡本來就沒有需要再確認的地方。而且卡片上沒有資料更新時間，主辦人無從判斷「有空」有多新，可是 PRD 7.2 說同步延遲正是讓人回去確認的原因。
2. 婉拒之後接不上：SA16、SA18 的放寬建議都是「某人在工作時間外配合」。可是 OPT-B 表單沒有工作時間例外的欄位（PRD Q20 待解），追問／重新輸入在原型裡也沒有第二輪。所以主辦人照建議做下一步時，原型只會停在一行說明，量不到他們是「接著做」還是「離開」。這一半的問題，原型目前回答不了。如果要量，至少要決定一種接法：表單加例外欄位，或改一句話後重送。

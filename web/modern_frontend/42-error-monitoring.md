# Ch 42 — 錯誤監測：從壓縮過的堆疊找回原始碼

> **目標**：能列出瀏覽器裡哪些錯誤收得到、哪些要自己補；能把一筆 `index-B5Ys1Y3u.js:10:48873` 還原成某個檔案的某一行；能讓同一個錯誤跨版本仍算同一件事，同時不把使用者的資料一起收進來。

> **環境**：`lab/ch42/`、React 19.3.1（正式版）、Vite 8.4.6、Node 26.11.0 內建的 `module.SourceMap`、Chromium 161。沒有安裝任何監測服務。重跑本章輸出：`bash ch42/run.sh`，約 42 秒。

## 為什麼需要這個？

怡君週三早上傳訊息：「排程板整頁白的。」你打開，一切正常。你問用什麼瀏覽器、按了什麼、有沒有錯誤訊息，怡君說沒有，重新整理也一樣，現在改用電話訂了。

真相是資料庫裡 12 月 3 日有一筆預約的時間是 `null`（[Ch 10](./10-runtime-validation.md) 的 FE-05、FE-06）。你看的是今天，怡君看的是明天。那個例外其實有完整的說明，寫在怡君電腦的主控台裡，沒有人會去看。

後端出錯會寫進自己的日誌，前端的程式跑在別人的電腦上。不主動送回來，你就只知道「有人說壞了」，而且只來自願意說的那幾個人。這一章做出排程板的回報機制，從丟出例外到指出原始碼的行號，全程自己寫，看清楚監測服務替你做了哪些事。

## 先建立直覺

想像修車廠。

車子出問題，儀表板亮燈，電腦存下一串故障碼 `P0301`。這串碼對車主沒有意義，技師拿維修手冊一查，才知道是「第一缸點火失敗」。手冊要對到年份，2024 年款的碼拿 2026 年版的手冊查，會查到別的零件。原廠收到三千筆 `P0301`，不會開三千張單，會併成一件，再看影響多少台車、是不是新款才有。

```
 使用者的瀏覽器              你的伺服器
 ┌──────────────┐  故障碼   ┌──────────────────────────────┐
 │ 丟出例外      │ ───────▶ │ 查手冊（同版本的 source map） │
 │ 記下、清洗、湊批│          │ 併案（指紋）                  │
 └──────────────┘          │ 數影響幾次造訪 → 開票         │
                           └──────────────────────────────┘
```

失準的地方：車子可以開回廠裡重現，使用者的分頁關掉就沒了。當下沒有記的東西，之後問不到。

## 一、哪些錯誤收得到

瀏覽器提供兩個全域事件：`error` 收沒有人接住的例外，`unhandledrejection` 收沒有人接的 Promise 失敗。`ch42/sources.ts` 用十一種方式弄壞同一頁，左欄只聽這兩個事件，右欄是本章的回報器：

```text
出錯的方式｜只聽 window｜本章的回報器
渲染時丟出｜error：Uncaught Error: 渲染時壞掉（有錯誤物件）｜react-uncaught：渲染時壞掉
渲染時丟出而且有錯誤邊界｜收不到｜react-caught：渲染時壞掉
事件處理函式｜error：Uncaught Error: 事件裡壞掉（有錯誤物件）｜error：事件裡壞掉
計時器｜error：Uncaught Error: 計時器裡壞掉（有錯誤物件）｜error：計時器裡壞掉
忘記接的 Promise｜unhandledrejection：沒有人接｜promise：沒有人接
丟出字串｜error：Uncaught 阿哲績效改善面談（有錯誤物件）｜error：丟出的不是 Error，是 string
後端回 404｜收不到｜收不到
圖片載入失敗｜收不到｜resource：載入失敗 /nothing.png
try／catch 之後只印出來｜收不到｜收不到
別的網域的腳本｜error：Script error.（沒有錯誤物件）｜error：Script error.
```

三列要補上，兩列補不了。

**被錯誤邊界接住的**。[Ch 29](./29-error-boundaries.md) 說過，加了邊界之後畫面變好，`window` 上的錯誤卻變少。`createRoot` 的第二個參數可以接三個回呼：沒接住的 `onUncaughtError`、接住的 `onCaughtError`、React 自己救回來的 `onRecoverableError`（例如水合對不起來）。給了自己的函式，React 就不再印到主控台，所以裡面要補一行 `console.error`。

**資源載入失敗**。圖片、腳本、樣式表失敗時，`error` 事件發生在那個標籤上，不會往上冒，要在捕獲階段聽：`addEventListener("error", 函式, true)`。

**自己接住的**。`try／catch` 之後只印到主控台，等於只有使用者的電腦知道。要留意的失敗得主動呼叫 `report("handled", e)`。上一章 service worker 註冊被擋下卻沒有人發現，就是缺了這一行，`ch42/sw` 補上了。

**後端回 404 或 500** 不算例外，`fetch` 照樣成功（[Ch 10](./10-runtime-validation.md)）。這類失敗由後端記錄比較準，前端只回報後端看不到的：斷線、逾時、回來的內容讀不懂。

### 「Script error.」

最後一列的訊息少得可疑。腳本來自別的網域時，瀏覽器會故意藏起內容，免得你用錯誤訊息偷看別的網站。解法要兩邊配合：

```text
都沒設｜error：Script error.（沒有錯誤物件）
只有標籤加 crossorigin｜腳本根本沒有執行
只有對方送標頭｜error：Script error.（沒有錯誤物件）
兩邊都設｜error：Uncaught Error: 客服視窗壞掉（有錯誤物件）
```

第二行很危險。標籤加了 `crossorigin`，對方沒有送 `Access-Control-Allow-Origin`，腳本就**不執行**。如果自己的 JavaScript 放在 CDN 的另一個網域，先確認標頭，再加屬性。

## 二、回報器

`ch42/app/src/monitor.ts` 約 70 行，沒有 React。核心是一個有上限的表：

```ts
function add(event: Event): void {
  const key = JSON.stringify([event.kind, event.name, event.message, event.frames[0]]), same = known.get(key);
  if (same) same.count++;
  else if (known.size < LIMIT) known.set(key, event);
  else dropped++;
  waiting ??= setTimeout(flush, WAIT);
}
```

> **語法速讀**：`a ??= b` 是「`a` 還是 `null` 或 `undefined` 時才指定成 `b`」。這裡用來確保同時只有一個計時器。

同一種錯誤只存一份，再發生就加次數。一次造訪最多 20 種，超過的只記 `dropped`。動畫或輪詢裡的錯誤一秒可以發生幾十次，沒有這層，一個使用者就能把你的端點灌爆：

```text
通過  同一個錯發生一千次：1 個請求，合計記了 1000 次
通過  出錯後馬上離開，六條連線也都被佔住：5 次收到 5 次
送 70 kB：sendBeacon 回傳 false；fetch 加 keepalive 失敗，Failed to fetch；一般 fetch 回應 202
```

第二行是送出的時機。錯誤發生後，使用者常常馬上關掉分頁，所以 `visibilitychange` 變成 `hidden` 時要立刻送。不要用 `unload`，它會讓頁面不能放進上一頁的快取，手機上也常常不觸發。

離開的瞬間要用 `navigator.sendBeacon()`，它把資料交給瀏覽器就回來，頁面關掉也會送完；`fetch` 加 `keepalive: true` 有相同的保證，還能改標頭。一般的 `fetch` 沒有保證。寫作時在本機用三種離開方式各試 20 次，一般 `fetch` 只掉了一次，所以**本機測試是綠的，不能證明它可靠**。

第三行是代價：前兩者最多 64 kB，超過就直接失敗。所以每個錯誤只留 15 格堆疊，一批最多 20 種。

### 三個容易寫錯的細節

**要第一個匯入**。`main.tsx` 的第一行是 `import { rootOptions } from "./monitor.ts"`。模組照匯入順序執行，排在後面的話，前面的模組一載入就壞，沒有人在聽。如果連打包後的 `.js` 都沒有載到，回報器自己也不存在，那要靠 Ch 29 放在 `index.html` 的最後防線。

**回報失敗不能再產生錯誤**。`sendBeacon` 回傳 `false` 就算了。如果用 `fetch` 又忘了接失敗，端點掛掉時，每次回報都會製造一筆新的錯誤。

**不要替別人造堆疊**。第一版的程式遇到「Script error.」時寫了 `new Error(e.message)`，結果堆疊指向 `monitor.ts` 自己，分類時全部變成「自己的錯」。現在沒有錯誤物件就老實留空。

## 三、還原位置：source map

瀏覽器送來的長這樣。這是真的排程板、真的壞資料、正式版打包：

```text
瀏覽器送來的（版本 2026-12-02.1，頁面 /，react-uncaught，1 次）
TypeError: Cannot read properties of null (reading 'split')
  fe  /assets/index-B5Ys1Y3u.js:10:48873
  ve  /assets/index-B5Ys1Y3u.js:10:49656
  _p  /assets/index-B5Ys1Y3u.js:9:48161
  l_  /assets/index-B5Ys1Y3u.js:9:70821
  t1  /assets/index-B5Ys1Y3u.js:9:81714
  ……共 10 格
還原之後
  shared/domain.ts:23  const [h = NaN, m = NaN] = t.split(":").map(Number);
  app/src/Row.tsx:19  const from = (toMinutes(booking.start) - OPEN) / SLOT + 2;
  （另外 8 格在 react-dom）
元件從裡到外：Row.tsx:17 ← Row.tsx:7 ← Board.tsx:7 ← BoardContext.tsx:24
```

從一串沒有意義的字母，變成「`Row.tsx` 第 19 行拿 `booking.start` 去算分鐘，而它是 `null`」。怡君那通電話不用打了。最後一行來自回呼的 `componentStack`，用同一份 source map 還原，告訴你壞在哪一棵元件底下。

做這件事要三樣東西：打包時設 `sourcemap: "hidden"`；部署前把 `.map` 移走（`ch42/receive.ts` 的 `takeMaps()`，檢查過使用者去要會得到 404）；收到報告後用 Node 內建的 `SourceMap` 查。

```ts
const at = map.findEntry(f.line - 1, f.col - 1); // 堆疊從 1 數，source map 從 0 數
```

差一沒有錯誤訊息，只會查到隔壁的字，有時剛好在同一行，有時跑到別的函式。

### 底層機制：mappings 怎麼讀

[Ch 34](./34-bundlers.md) 留了一個問題：那一長串字母怎麼解？拿 `ch42/page/src/open.ts` 三個小函式打包，開頭六段：

```text
mappings 開頭：AACA,SAAgBA,EAAYC,EAAsB,CAChD,OAAOA,EAAO,MAAM,GA…
字母｜解出的數字｜輸出第幾欄｜原始碼的位置
AACA｜0, 0, 1, 0｜0：function ｜第 2 行第 1 欄：export functio
SAAgBA｜9, 0, 0, 16, 0｜9：e(｜第 2 行第 17 欄：openBooking(st
EAAYC｜2, 0, 0, 12, 1｜11：e)｜第 2 行第 29 欄：start: string 
EAAsB｜2, 0, 0, 22｜13：{｜第 2 行第 51 欄：{
CAChD｜1, 0, 1, -48｜14：return ｜第 3 行第 3 欄：return start!.
OAAOA｜7, 0, 0, 7, 0｜21：e.｜第 3 行第 10 欄：start!.split("
```

分號代表輸出換行，逗號分段。每段的數字依序是：輸出往右幾欄、換到第幾個來源檔、原始碼往下幾行、往右幾欄，第五個是原本的名字。全部都是**和上一段的差**，所以數字很小，也可以是負的（換到下一行時欄位往回 48）。

字母是 **VLQ**（variable-length quantity，可變長度的數字）。一個字母代表 6 個位元：最高位說「後面還有」，剩下 5 位是數值，整個數的最低位是正負號。所以 `S` 是 18，二進位去掉符號位是 9；`gB` 兩個字母拼成 16。`ch42/vlq.ts` 用 30 行解開全部，和 Node 內建的結果比對，34 段全部相同。

知道格式之後，兩件事就說得通了。source map 記的是**位置**，不記「這是哪個函式」，所以還原結果靠檔案與那一行的內容辨認。而且中間任何一段錯了，後面全部跟著錯，外掛漏給一份 map 就會讓整個檔案對歪。

### 手冊要對到年份

檔名含內容雜湊，所以拿 `/assets/index-B5Ys1Y3u.js` 當鍵，不同版本不會打架。代價是**舊版的 map 不能刪**：使用者的分頁可能開了三天，service worker 也會讓舊版活得更久（[Ch 40](./40-offline-pwa.md)）。保留到最後一個舊分頁合理會消失的時間，例如 90 天。

版本標記寫在 HTML 的 `<meta name="build">`，用 Ch 34 的 `stampHtml()`。不要寫進程式，否則每次部署檔名都會變，快取全部失效。

## 四、分組：什麼叫「同一個錯」

三個真正的問題，兩個版本，八筆回報：

```text
版本｜訊息｜壓縮後的位置｜還原後的位置
1.0｜Cannot read properties of null (reading 'split')｜index-UPONFnQe.js:10:49267｜app/src/open.ts:3
1.0｜Cannot read properties of null (reading 'split')｜index-UPONFnQe.js:10:47856｜app/src/open.ts:6
1.0｜找不到預約 <數字>｜index-UPONFnQe.js:10:49360｜app/src/open.ts:9
1.0｜找不到預約 <數字>｜index-UPONFnQe.js:10:49360｜app/src/open.ts:9
1.1｜Cannot read properties of null (reading 'split')｜index-BsDJl7OE.js:10:49357｜app/src/open.ts:9
1.1｜Cannot read properties of null (reading 'split')｜index-BsDJl7OE.js:10:47885｜app/src/open.ts:12
1.1｜找不到預約 <數字>｜index-BsDJl7OE.js:10:49452｜app/src/open.ts:15
1.1｜找不到預約 <數字>｜index-BsDJl7OE.js:10:49452｜app/src/open.ts:15
```

1.1 版只在檔案前面加了一個功能，錯誤都沒修。用不同的依據分組：

```text
用什麼分組｜分成幾組（實際是 3 個問題）｜把不同問題混在一起
訊息｜2｜會
壓縮後的堆疊｜6｜不會
還原後第一格的檔案與行號｜5｜會
還原後的檔案與那一行的內容｜3｜不會
```

- **只看訊息**：兩個不同函式的 `null` 混成一組，修好一個以為全好了。
- **壓縮後的堆疊**：每次部署都變成全新的錯誤。「上一版就有」和「這一版才壞」分不出來，而這正是部署後最想知道的。
- **行號**：第三列最狡猾。1.0 的第 9 行是 `findBooking`，1.1 的第 9 行是 `openBooking`，兩個無關的錯被併在一起。
- **那一行的內容**：行號會移動，程式碼的文字不會。只取自己程式的前三格，略過 React 內部，否則升級 React 又會全部重來。

這就是 `fingerprint()` 的規則。Sentry 的文件描述的預設做法也相近：只用屬於應用程式的堆疊格，比對檔名與「整理過的那一行原始碼」，並提醒沒有 source map 的壓縮程式會毀掉分組。

它不完美。那一行被改寫，或搬到別的檔案，就會變成新的一組。這是合理的取捨：程式碼真的動過，重新看一次不算浪費。

## 五、清洗：不要把使用者也收進來

RUM 要收什麼、允許清單怎麼訂，[ux_leadership Ch 33](../../product/ux_leadership/33-flags-experimentation-monitoring.md) 已經談過，那一章的主張是錯誤只記檔名與行號，因為訊息裡可能夾著輸入內容。這裡收得多一點：訊息對診斷很有用，所以清洗後保留。這是取捨，做不到清洗就退回只收位置。

```text
情況｜送出的訊息
把不是 JSON 的內容拿去解析｜Unexpected token …
訊息裡有信箱｜寄信給 <信箱> 失敗
訊息裡有網址｜GET https://app.example/ 失敗
訊息裡有編號與日期｜預約 <數字> 在 <數字> 衝突
使用者的資料放在引號裡｜找不到會議 "…"
讀不到屬性（要留著）｜Cannot read properties of null (reading 'split')
React 的錯誤代碼（要留著）｜Minified React error #418
直接把主旨接在後面｜訂房失敗：阿哲績效改善面談
```

第一列最容易忽略：`JSON.parse` 失敗時，V8 會把解析的內容**引進錯誤訊息**。你一個字都沒寫，會議主旨就在裡面了。第二個暗門是 `error.stack`，它的第一行就是訊息，只清 `message` 而整段送出 `stack`，等於沒清。回報器只留下解析過的堆疊格。

最後一列**清不掉**。沒有規則能分辨「阿哲績效改善面談」是資料還是說明。唯一可靠的辦法在丟出的那一端：自己的錯誤用固定訊息，細節改成列舉值。練習 1 會把它做成檢查。

其他沒有收的：使用者代號、完整網址、輸入值、螢幕錄影。`visit` 是每次開頁產生的隨機值，只活在記憶體裡，足夠回答「影響幾次造訪」，認不出是誰。

## 六、噪音

收到的錯誤有一部分和你無關。`triage()` 看堆疊來自哪裡（擴充功能的例子是模擬的堆疊）：

```text
實際的來源｜正在線上的是 1.0｜已經部署 1.1
自己的程式｜自己的｜自己的，舊版
瀏覽器擴充功能｜別人的程式｜別人的程式
別的網域的腳本，沒開 CORS｜看不出來源｜看不出來源
自己的程式丟出字串｜看不出來源｜看不出來源
```

「看不出來源」要另外放一堆，**不能丟**。第四列是自己的程式丟了一個字串，沒有堆疊，和第三列長得一樣。看到這堆變多，先查是不是有人寫了 `throw "…"`。

「自己的，舊版」通常不用修，但要看數量。部署三天後舊版的錯誤仍然很多，代表使用者拿不到新版。

過濾規則放在伺服器端，瀏覽器只管上限。寫在前端的規則錯了，資料從一開始就沒有進來；寫在伺服器端，至少還數得出「今天濾掉幾筆」。CSP 違規報告（[Ch 41](./41-frontend-security.md)）會送到同一個端點，格式不同，要分開處理。

### 取樣

量大時可以只收一部分。先算會漏掉什麼：

```text
遇到問題的造訪數｜只收 1% 時一次都看不到的機率｜只收 10%
5｜95.1%｜59.0%
20｜81.8%｜12.2%
100｜36.6%｜0.0%
500｜0.7%｜0.0%
```

一百三十人的公司，一個影響 20 次造訪的錯誤，只收 1% 有八成機率完全看不見。排程板全收。流量大的網站要取樣時，以**造訪**為單位決定收或不收，並把比例寫進報告，之後才能換算回實際數量。

## 接到誰手上

收集之後，要決定誰在什麼時候看。通知怎麼設、什麼值得叫醒人，屬於 [sre Ch 13](../../systems/sre/13-alert-fatigue.md)；多窗口的門檻在 [Ch 12](../../systems/sre/12-burn-rate-alerts.md)。前端錯誤給它們兩個能用的訊號：

- **新的指紋**：部署後一小時內出現、而且版本是新版的，貼到團隊頻道，由當次部署的人看。
- **受影響的造訪比例**：不要用次數。一個使用者的動畫壞掉可以貢獻一千次。

多數前端錯誤該進「上班再看」。會需要叫醒人的情況，例如整頁打不開，用外部定期打開頁面的檢查比較可靠，因為頁面真的打不開時，回報器也沒有機會執行。

## 對比與取捨

| 做法 | 得到 | 付出 | 適合 |
|---|---|---|---|
| 什麼都不裝 | 零成本 | 只知道有人抱怨的 | 個人專案 |
| 本章的自製版 | 約 1.0 kB（gzip）、資料全在自己手上 | 沒有介面、搜尋、通知；要自己維護 | 小團隊、內部系統、資料不能外送 |
| 監測服務（Sentry 等，未實測） | 分組、趨勢、指派、版本比較都現成 | 月費、套件大小、資料送到第三方 | 對外產品、多個前端 |
| 再加上畫面重播 | 看得到使用者當時做了什麼 | 隱私風險最高、體積最大 | 先通過法務，預設全部遮住 |

買服務時，本章的東西仍然要自己做：接上 React 的三個回呼、上傳並移走 source map、標版本、設清洗規則。這些沒設，付了錢也只會看到一串 `fe`、`ve`、`_p`。

## PO 與 CTO 怎麼用這一章

**PO**：改版驗收加一條「上線後一週，這個功能的新錯誤有幾種、影響幾次造訪」。開會時少問「有沒有 bug」，改問「我們怎麼會知道有 bug」。使用者來報問題時，如果團隊說「我們早上就看到了」，這筆投資就回本了。

**CTO**：三個檢查，各自都能當場看到答案。
- 隨機挑一筆上週的前端錯誤，能不能在一分鐘內說出檔案與行號？
- 列出回報的欄位，請法務看過。特別問訊息與網址兩欄。
- 錯誤總數突然下降時，誰會起疑？零錯誤可能代表修好了，也可能代表回報壞了。每次部署主動丟一筆測試錯誤，確認整條路是通的。

## 踩雷集錦

1. **加了錯誤邊界，監測圖變漂亮**：錯誤沒有變少，只是不再送到 `window`。邊界和 `onCaughtError` 要一起上。
2. **`try` 包太大，錯怪網路**：`fetch` 和 `res.json()` 放在同一個 `try`，後端回 502 的 HTML 時，會被記成「使用者斷線」。分開處理，或在接住時保留 `cause`。
3. **回報時傳 `String(error)`**：堆疊沒了，只剩訊息，後面三節全部做不了。
4. **source map 每次部署就覆蓋**：剛上線時最多人還在舊版，偏偏那時查不到。以檔名的雜湊當鍵，舊的留著。
5. **CI 重新打包一次來產生 map**：兩次打包的環境有一點差異，欄位就對不上。map 和要部署的檔案必須來自**同一次**建置。
6. **看次數排優先順序**：迴圈裡的小錯會蓋過讓 50 個人不能送出的大錯。用造訪數排。
7. **把所有 `Script error.` 濾掉**：如果自己的程式放在 CDN 的另一個網域又沒開 CORS，你濾掉的是自己的全部錯誤。

## 進階：再往深一層

### 錯誤旁邊的線索

堆疊說明在哪裡壞，有時不夠說明為什麼。常見的補充是「麵包屑」（breadcrumbs）：出錯前最後十幾個動作，例如換頁、按了哪個按鈕、哪個請求回了什麼狀態碼。只記按鈕的固定名稱與路徑樣式（`/api/bookings/:id`），不記內容。它比畫面重播便宜得多，隱私風險也小。

和後端對起來要靠追蹤編號：前端發請求時帶一個 `traceparent` 標頭，錯誤報告附上同一個編號，就能在後端日誌找到對應的那一次，見 [sre Ch 10](../../systems/sre/10-logs-and-traces.md)。

### 其他瀏覽器的堆疊

`error.stack` 沒有統一的標準格式。Chrome 寫 `at 函式 (網址:行:欄)`，Firefox 與 Safari 寫 `函式@網址:行:欄`。`parse()` 兩種都處理，但只在 Chromium 上實測過。沒有對到格式時得到空的堆疊，會落進「看不出來源」，不會悄悄消失。

### 查函式的名字

還原後只有位置，沒有「在哪個函式裡」。監測服務多半靠解析原始碼找出包住那個位置的函式。直接把函式範圍記進 source map 的提案叫 Scopes，2026 年 12 月 29 日查到的階段是 Stage 3，還不在正式標準裡，本課沒有使用。同一份清單上還有 Stage 2 的 Debug ID：替程式檔和它的 map 蓋同一個編號，配對就不必靠檔名。

## 動手練習

1. **擋住會夾帶資料的錯誤訊息**。寫一個函式，掃過原始碼，找出把變數拼進 `new Error(…)` 的地方，並設計一個能帶原因、又不會帶到使用者資料的錯誤類別。

   <details>
   <summary>參考解答</summary>

   `ch42/exercise.ts` 的 `risky()` 用正規表示式找 `new XxxError(` 後面接樣板字串的 `${` 或字串相加，輸入三行，抓到兩行：

   ```text
   1: throw new Error(`訂房失敗：${title}`);
   3: throw new TypeError("讀不到 " + name);
   ```

   錯誤類別 `BookingError` 的 `reason` 型別是 `"conflict" | "offline" | "server"`，列舉值放不進會議主旨。原始的錯誤放在 `cause`，本機除錯時看得到，回報器不送。正規表示式會漏掉先組好字串再傳進去的寫法，它是提醒，不是保證。

   </details>

2. **一小時的回報，哪些要給人看**。輸入是一批 `{ fingerprint, visit }`、已知指紋的集合與門檻。甲是已知的錯，同一次造訪發生 300 次；乙是已知的，12 次造訪各一次；丙從來沒見過，一次。門檻是 10 次造訪。

   <details>
   <summary>參考解答</summary>

   ```text
   乙：12 次造訪，影響變大
   丙：1 次造訪，新出現
   ```

   甲的次數最多，影響卻只有一次造訪，不列出來。`worth()` 用 `Map.groupBy` 分組，再用 `Set` 數造訪。真實系統還要處理「已知但標成修好了、又出現」，那比新錯誤更值得看，代表修法沒有用。

   </details>

3. **證明回報是通的**。替排程板加一個只在網址帶 `?ping-monitor` 時丟出的錯誤，部署後由腳本打開它，並確認伺服器收到、版本正確、能還原到那一行。想一下：這筆錯誤要怎麼不汙染統計？

   <details>
   <summary>參考解答</summary>

   在 `main.tsx` 匯入回報器之後加（lab 沒有附這段） `if (new URLSearchParams(location.search).has("ping-monitor")) setTimeout(() => { throw new MonitorPing("ok"); });`，錯誤名稱固定，統計時依名稱排除。腳本照 `ch42/pipeline.ts` 的寫法：開頁、等 `reports`、`locate()`、比對檔名。三個條件缺一不可：只檢查「有收到」會漏掉 source map 沒上傳的情況，那是最常見的故障。任何人都能打開這個網址，所以它除了送一筆報告之外不能有別的作用。

   </details>

## 本章重點整理

- `window` 只收得到沒人接住的。錯誤邊界接住的、資源失敗、自己 `catch` 的都要另外接。
- 送出要有上限、去重、離開時用 `sendBeacon`；它最多 64 kB。
- `.map` 由同一次打包產生，部署前移走，舊版保留。堆疊從 1 數，source map 從 0 數。
- 指紋用「檔案加那一行的內容」，跨版本仍是同一件事。訊息、壓縮位置、行號都不可靠。
- 個資會從 `JSON.parse` 的訊息和 `stack` 的第一行漏進來；自己拼進訊息的清不掉，只能不要拼。
- 用受影響的造訪數排順序，不用次數。

## 自我檢核

- [ ] 能說出錯誤邊界為什麼會讓監測數字變少
- [ ] 能手算 `S` 和 `gB` 各代表什麼數字
- [ ] 能解釋為什麼用行號分組既會拆散、又會混淆
- [ ] 能指出自己專案的錯誤訊息裡，哪一句可能帶著使用者的資料
- [ ] 知道監測數字歸零時，第一件要查的事

## 延伸閱讀

- **[createRoot：Error logging in production](https://react.dev/reference/react-dom/client/createRoot#error-logging-in-production)** — React 官方文件
  - **讀哪裡**：這一節與上面三個 `on…Error` 選項的說明
  - **學到什麼**：三個回呼的官方範例，以及 `componentStack` 的內容
  - **前提知識**：讀過 Ch 29
- **[Navigator: sendBeacon()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)** — MDN
  - **讀哪裡**：Description，特別是為什麼用 `visibilitychange` 而不用 `unload`
  - **學到什麼**：離開頁面時各種舊做法的問題，與大小限制
  - **前提知識**：無
- **[ECMA-426: Source map format specification](https://tc39.es/ecma426/)** — Ecma TC39
  - **讀哪裡**：第 6 節 base64 VLQ，與 mappings 的文法；其餘是給工具作者的
  - **學到什麼**：每一段一、四、五個數字各代表什麼，正式的定義
  - **前提知識**：讀完本章「mappings 怎麼讀」
- **[Issue Grouping](https://docs.sentry.io/concepts/data-management/event-grouping/)** — Sentry 文件
  - **讀哪裡**：Grouping by Stack Trace 與 Fingerprint Rules
  - **學到什麼**：成熟的產品怎麼處理分組，和本章的 30 行差在哪裡
  - **前提知識**：讀完本章的分組一節。它描述的是自家產品
- **[Chrome 的 Stack trace API](https://v8.dev/docs/stack-trace-api)** — V8 文件
  - **讀哪裡**：開頭到 Customizing stack traces 之前
  - **學到什麼**：堆疊的每一格怎麼來、預設只留 10 格、怎麼調整
  - **前提知識**：無

把錯誤指到檔案之後，下一個問題是「這個檔案是哪一組的」。程式和團隊一起變大時，邊界要畫在哪裡，是下一章的事。

→ [Ch 43 — Monorepo 與微前端的取捨](./43-monorepo-microfrontends.md)

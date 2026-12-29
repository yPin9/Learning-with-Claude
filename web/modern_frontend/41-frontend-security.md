# Ch 41 — 前端安全：CSP、Trusted Types 與供應鏈

> **目標**：能指出 React 幫你擋了什麼、哪幾種寫法要自己負責；能替一個真的 React app 裝上嚴格的 CSP 並讓它照常運作；能說出 npm 的四個設定各擋哪一種供應鏈攻擊。

> **環境**：`lab/ch41/`、React 19.3.1（正式版）、Vite 8.4.6、npm 11.20.0、Chromium 161。所有「攻擊」都是無害的記號，只打在本機自己的頁面；npm 實驗用本機的假套件庫，不連網。重跑本章輸出：`bash ch41/run.sh`，約 45 秒。

## 為什麼需要這個？

乙組想讓會議主旨支援粗體，把 `{title}` 改成 `dangerouslySetInnerHTML`，畫面很漂亮，上線了。兩週後，有人把主旨取成一段 HTML，裡面帶著一個載入失敗的圖片和 `onerror`。從那一刻起，打開排程板看到那筆預約的每一個人，瀏覽器都在替陌生人執行程式，而且用的是自己的登入身分。

這叫 **XSS**（cross-site scripting，跨站腳本）：別人給的**資料**，在你的頁面裡被當成**程式**執行。各種攻擊手法在 [owasp Ch 9](../../security/owasp/09-a05-xss.md) 與 [web_exploitation Ch 8](../../security/web_exploitation/08-advanced-client-side-xss.md)，這一章站在防守的一邊，問三件事：

1. 寫程式時，哪些地方資料會變成程式？
2. 漏掉一處時，有沒有第二道防線？
3. 程式本來就是別人寫的呢？排程板的 lab 裝了 216 個套件，自己寫的只佔送出去的 2%。

## 先建立直覺

把頁面想成演唱會的後台。

- **跳脫**（escape）是門口的規矩：觀眾遞進來的東西一律當成紙條，不管上面寫什麼，都不會照著做。React 預設就這樣處理。
- **CSP**（Content Security Policy，內容安全政策）是工作人員手環。沒有當天手環的人，就算混進後台也不能動設備。
- **Trusted Types** 是器材間的管制。有手環的人要拿會出事的器材，也得先經過指定的檢查點。
- **供應鏈**的問題是外包廠商。對方有手環、有合約，但這個人今天早上被掉包了。

```
 外來的字串 ─▶ 跳脫 ─▶ CSP ─▶ Trusted Types ─▶ 真的執行
               第一道   第二道   第二道（管自己的程式）
 套件更新 ──────────────────────────────────▶ 真的執行
               以上三道都擋不到，要在安裝時處理
```

類比失準的地方：後台的保全會看你在做什麼。CSP 只看手環，拿著合法手環的程式做壞事，它完全不管。

## 核心：React 擋了哪些，沒擋哪些

`ch41/doors.ts` 把同一類惡意字串用十種寫法放進畫面，看它有沒有被執行。沒有設任何 CSP：

```text
寫法｜外來的字串被執行了嗎
<p>{值}</p>｜沒有
<p title={值}>｜沒有
<a href={值}>｜沒有
dangerouslySetInnerHTML｜執行了
ref.current.innerHTML = 值｜執行了
location.href = 值｜執行了
<iframe srcDoc={值}>｜執行了
script.src = 值｜執行了
伺服器輸出 <script>JSON.stringify(值)</script>｜執行了
同上，把 < 換成 \u003c｜沒有
React 把 javascript: 連結改成：javascript:throw new Error('React has blocked a javascript: URL as a security precaution.')
```

前三列是 React 的功勞。大括號裡的字串放進 DOM 時走的是文字節點與屬性，瀏覽器不會拿去解析成標籤。`href` 是 React 19 才加上的：`javascript:` 開頭的網址會被換成一段丟錯誤的程式，React 18 以前只在開發版警告。

後面是要自己負責的，分成四個逃生口：

| 逃生口 | 為什麼 React 管不到 | 安全的做法 |
|---|---|---|
| 直接塞 HTML：`dangerouslySetInnerHTML`、ref、`srcDoc` | 你明白告訴它「這是 HTML」 | 改用元素組出來；真的要 HTML 就先清理 |
| 網址變成動作：`location.href`、`window.open` | 沒有經過 React | 只放行 `http:` 與 `https:`，見練習 2 |
| 伺服器輸出 HTML 時夾帶資料 | JSON 裡的 `</script>` 會提早結束標籤 | 把 `<` 換成 `\u003c`，框架通常有現成函式 |
| 載入別人的程式：`script.src`、外掛設定 | 載入之後就是你的程式 | 網址寫死，不要來自資料 |

審查時的搜尋清單就是這張表：`dangerouslySetInnerHTML`、`innerHTML`、`srcDoc`、`location`、`createElement("script")`、`new Function`、`<script>`。找到之後只問一句：**這個值最早是誰寫的**？如果答案是使用者、別的系統或網址參數，就要看它中途經過什麼處理。

乙組的粗體需求不需要 HTML。約定 `*文字*` 表示粗體，切成片段，用 `<b>` 元素組出來，資料從頭到尾都是文字。

## 第二道防線：CSP

人會漏。CSP 是伺服器送給瀏覽器的一份名單，寫在回應標頭裡，說明這一頁允許執行哪些腳本。不在名單上的，寫進頁面了也不執行。語法入門見 [owasp Ch 3](../../security/owasp/03-browser-security-model.md)，這裡看不同寫法擋得住多少。同樣六個洞，只換政策：

```text
寫法｜沒有 CSP｜'self' 'unsafe-inline'｜'self'｜nonce＋strict-dynamic｜再加 Trusted Types
innerHTML（React）｜執行了｜執行了｜擋下｜擋下｜擋下
innerHTML（ref）｜執行了｜執行了｜擋下｜擋下｜擋下
location.href｜執行了｜執行了｜擋下｜擋下｜擋下
srcDoc 載入上傳檔｜執行了｜執行了｜執行了｜擋下｜擋下
script.src 上傳檔｜執行了｜執行了｜執行了｜執行了｜擋下
new Function｜執行了｜擋下｜擋下｜擋下｜擋下
```

從左到右每一欄都多擋一點，原因各不相同：

- **`'unsafe-inline'`** 允許寫在 HTML 裡的腳本，而 XSS 塞進來的正是這種。寫了它，CSP 對 XSS 幾乎沒有作用。很多網站的 CSP 停在這裡，掃描工具也顯示「有設定」。
- **`'self'`** 只看來源。使用者上傳的附件如果放在同一個網域，`/uploads/notes.js` 也是「自己的」。
- **nonce 加 `'strict-dynamic'`** 不看來源，看手環。**Nonce** 是每次回應都重新產生的隨機值，同時寫在標頭和 `<script nonce="…">`。塞進來的標籤猜不到今天的值。`'strict-dynamic'` 的意思是「有手環的人帶進來的也算」，所以程式切割出來的檔案不用逐一列名單。
- 第五列說明它的極限：**自己的程式**拿著外來網址去建立 `<script>`，等於有手環的人把陌生人帶進來。這要靠 Trusted Types。

`object-src 'none'` 與 `base-uri 'none'` 也要一起寫，前者關掉外掛內容，後者防止有人插入 `<base>` 把你的相對網址改指到別處。

### Trusted Types：管制自己的程式

`innerHTML`、`eval`、`script.src` 這類「收到字串就可能變成程式」的入口叫 sink。加上 `require-trusted-types-for 'script'` 之後，這些入口**不再收字串**，只收由指定政策產生的特殊物件。它在 2026 年 2 月起各大瀏覽器都支援，舊瀏覽器會忽略，不會壞。

React 19.3 起配合這件事。之前的版本會先把值轉成字串再交給 DOM，你給它受信任的物件也沒有用。`ch41/html.ts` 在強制模式下試三種給法：

```text
原本的畫面：<p>公告</p>
__html 給字串：（整棵樹被移除）
__html 給 TrustedHTML：<p>&lt;b&gt;停水公告&lt;/b&gt;</p>
setHTML()：<b>停水公告</b><a>詳情</a>
```

第二行要特別留意。擋下來的方式是**丟出例外**，發生在 React 提交的途中，沒有錯誤邊界接住，整頁就空白（[Ch 29](./29-error-boundaries.md)）。安全功能把漏洞變成了當機。這是正確的取捨，但代表你不能某天下午直接打開它。

第四行是瀏覽器內建的清理：`setHTML()` 收下原始 HTML，自己拿掉 `onerror`、`javascript:` 和 `<script>`。目前還沒有 Safari，現階段多數專案用 DOMPurify 這類套件（未安裝、未實測），再把結果包進政策。不要自己用正規表示式過濾 HTML，繞過的方法比你想得到的多。

## 替排程板裝上去

工具端要配合兩件事。Vite 設定 `html: { cspNonce: "__NONCE__" }`，打包時每個 `<script>`、樣式與預載標籤都會帶上這個記號，伺服器輸出時換成當次的隨機值。另外，Vite 會把小圖片直接寫成 `data:` 網址，限制了 `img-src` 就要放行 `data:`；`script-src` 則絕對不要放行它。

`ch41/board.ts` 走三步：

```text
-- 第一步：原本的程式，直接執行政策
通過  主要流程照常：會議室使用率 Taipei 13% Tokyo 8% Seoul 8%
通過  收到違規報告：require-trusted-types-for，樣本 "Function|(){})"
-- 第二步：關掉 zod 的試探
通過  主要流程照常
通過  沒有違規
通過  有漏洞時擋得住：丟出 TypeError
通過  也收得到報告：Element innerHTML|<img src=x one…
```

第一步幾乎沒事，只有一筆違規：樣本寫著 `Function`。追下去是 zod，載入時用 `new Function("")` 試探「這裡能不能動態產生程式碼」，能的話用比較快的做法，不能就退回普通版本。它會自己接住例外，所以功能沒壞，但報告照樣送出。

這是嚴格 CSP 上線時的典型經驗：違規有一大半來自相依套件。放著不管，每個使用者每次開頁都送一筆，真的攻擊會淹沒在裡面。zod 提供關閉的開關，加一行就好：

```ts
z.config({ jitless: true });
```

### 先只報告，再執行

同一份政策換一個標頭名稱 `Content-Security-Policy-Report-Only`，瀏覽器就只送報告，不阻擋：

```text
-- 只報告的模式：同一份政策，換一個標頭名稱
通過  沒有擋，但有報告：執行了；require-trusted-types-for（report）、script-src-attr（report）、script-src-attr（report）
```

上線順序：先開報告模式一兩週，把自己的違規修到零，再換成執行。兩個標頭可以同時送，用嚴格的那份只報告、寬鬆的那份執行，之後每次收緊都走一樣的路。

報告的接收端用 `report-uri` 指定。它已經標示為棄用，接班的 `report-to` 到 2026 年 3 月才在各家瀏覽器到齊，過渡期兩個都寫，支援新的瀏覽器會自動忽略舊的。報告一定會有雜訊，瀏覽器擴充功能塞進頁面的腳本也會算進來，怎麼分類與限量留給 [Ch 42](./42-error-monitoring.md)。

## 底層機制：靜態檔案沒有人產生 nonce

[Ch 45](./45-choosing-a-framework.md) 決定排程板輸出靜態檔案，放在 CDN。這樣就沒有伺服器替每次回應換隨機值。有人的做法是打包時產生一個 nonce 寫死，這等於把手環的顏色印在海報上：攻擊者打開網頁原始碼就看到了，塞進來的標籤照抄即可。

[Ch 40](./40-offline-pwa.md) 的 service worker 有同樣的問題。HTML 和標頭一起被快取，nonce 就固定了。

靜態檔案要改用**雜湊**：名單上寫的是檔案內容的指紋。

```
 nonce    標頭：今天的手環是藍色   <script nonce="藍色">    每次回應都要換，需要伺服器
 雜湊     標頭：這個人的指紋是 …    <script integrity="…">   內容不變就不用換，適合靜態
```

外部檔案靠 `integrity` 屬性對上名單，瀏覽器下載後再核對內容。`ch41/static.ts` 是一個約 40 行的 Vite 外掛，打包後替每個檔案算出 SHA-256，寫進標籤並產生整份政策，部署時交給 CDN 當標頭。

這裡和 nonce 有一個重要的不同。用 nonce 時，入口檔載入的檔案靠 `'strict-dynamic'` 自動放行；**用雜湊時，`import()` 載入的檔案不會**。[Ch 35](./35-code-splitting.md) 把報表切成另一個檔案，正好可以試：

```text
-- 靜態檔案：用雜湊，報表切成另一個檔案（疊上 ch35/app）
通過  名單只有入口檔：按報表看到「報表沒有載入成功，請再按一次。還是不行的話，排程」，違規 1 筆
通過  每個檔案都列，加上 import map：按報表看到「會議室使用率 Taipei 13% Tokyo 」，違規 0 筆
```

原因是 nonce 會跟著模組傳給它匯入的檔案，`integrity` 不會（HTML 規範這樣定）。所以每個檔案都要列進名單，再用 import map 的 `integrity` 欄位告訴瀏覽器，哪個網址對哪個指紋：

```html
<script type="importmap">{"integrity":{"/assets/report-….js":"sha256-…"}}</script>
```

這段 import map 自己也是行內腳本，它的雜湊同樣要列。瀏覽器要夠新，MDN 的相容性資料寫 Chrome 127、Safari 18、Firefox 138；更舊的瀏覽器打不開切出去的部分，其他功能照常。這種錯很難發現：首頁完全正常，要按到那個按鈕才壞。加上政策之後，把每個會另外載入檔案的功能都按一遍。

接著疊上離線功能：

```text
-- 靜態檔案：用雜湊，連同 Ch 40 的 service worker
通過  直接疊上 ch40/app：主要流程照常，service worker 0 個，違規 1 筆
通過  註冊網址改由政策產生：主要流程照常，service worker 1 個，違規 0 筆
通過  伺服器上的檔案被改過就不執行：頁面空白
```

第一行很值得記。上一章寫好的離線功能，加了 Trusted Types 之後**安靜地失效**了：`navigator.serviceWorker.register()` 也是 sink，而註冊失敗被當成「沒裝成也照常能用」。主要流程的測試全部是綠的，只有違規報告說得出來。

第二行的修法是全站唯一的一個政策，放在 `ch41/worker/src/trusted.ts`：

```ts
const policy = globalThis.trustedTypes?.createPolicy("board", {
  createScriptURL(url) {
    if (url !== "/sw.js") throw new TypeError(`不允許載入 ${url}`);
    return url;
  },
});
```

標頭再加上 `trusted-types board`，別的名字就建立不了。Trusted Types 真正的收穫在這裡：審查 XSS 時，原本要看全部的 `innerHTML`，現在看這一個檔案。如果政策寫成 `createHTML: (s) => s` 原樣放行，它就只是把警報器的電線剪斷。

第三行是雜湊的額外好處。CDN 上的檔案被人改過，指紋對不上就不執行。代價也寫在輸出裡：頁面空白。所以 HTML 和政策要一起部署，順序錯了，使用者會看到自己造成的空白頁。

## 登入憑證放哪裡

常見的爭論是「localStorage 不安全，要放 cookie」。`ch41/token.ts` 假設頁面**已經**被注入程式，比較兩種做法各失去什麼：

```text
憑證放在｜注入的程式讀得到｜帶到別台電腦用｜在受害者的頁面裡冒用
localStorage｜是｜可以｜可以
HttpOnly cookie｜否｜不行（拿不到值）｜可以
```

最後一欄兩者一樣。注入的程式就住在使用者的頁面裡，不需要知道憑證是什麼，直接呼叫 `fetch("/api/me")`，瀏覽器會替它附上 cookie。**HttpOnly 不能防 XSS**。

差別在事後。localStorage 裡的憑證會被帶走，攻擊者關機睡覺，明天換一台電腦繼續用，直到它過期。HttpOnly cookie 帶不走，使用者關掉分頁，攻擊就中斷。IETF 在 2026 年 8 月發布的 RFC 10017（瀏覽器應用使用 OAuth 的最佳實務）也這樣區分：前者可以升級成在別處冒用帳號，後者只能在受害者的瀏覽器裡代發請求。

所以建議是：

- 有自己後端的網站，用 cookie，設 `HttpOnly; Secure; SameSite=Lax`。cookie 會自動附帶，因此要另外防跨站請求偽造（CSRF），`SameSite` 是其中一層，見 [web_exploitation Ch 36](../../security/web_exploitation/36-modern-defenses-bypass.md)。
- 高風險操作要求重新驗證，例如改密碼、匯款。它是唯一能在「頁面裡冒用」那一欄起作用的東西。
- 不要把力氣全花在搬憑證。同樣的時間拿來上嚴格 CSP，擋的是前面那一步。

## 供應鏈：別人寫的程式

前面三道防線都假設你自己的打包結果可信。如果某個套件的新版本被植入惡意程式，它會被你親手打包進去，帶著合法的雜湊。

這件事近兩年變得頻繁。美國 CISA 在 2025 年 9 月針對 npm 上會自我繁殖的蠕蟲 Shai-Hulud 發出警示，當時已有超過 500 個套件受害。Unit 42 記錄了 2026 年 5 月的一次：六分鐘內，42 個 `@tanstack/*` 套件被發布了 84 個惡意版本，由官方自己的建置流程發出，**帶著有效的來源證明**（本課用的 React Query 就在這個命名空間）。

`ch41/npm.ts` 架一個本機的假套件庫。套件 `clock` 有兩版：1.0.0 發布了 30 天；1.0.1 昨天才發布，被植入安裝時會自動執行的腳本：

```text
設定｜裝到的版本｜套件裡的程式在安裝時執行了嗎
預設｜1.0.1｜執行了
只有 ignore-scripts=true｜1.0.1｜沒有
　　之後在程式裡匯入它｜1.0.1｜執行了
　　對它跑 npm audit：found 0 vulnerabilities
只有 min-release-age=3｜1.0.0｜沒有
同上，但指名要 1.0.1｜沒有裝｜沒有｜ETARGET
有鎖定檔（1.0.0），npm ci｜1.0.0｜沒有
有鎖定檔，但 1.0.0 的檔案被換過｜沒有裝｜沒有｜EINTEGRITY
```

| 設定 | 擋什麼 | 擋不住什麼 |
|---|---|---|
| `ignore-scripts=true` | 安裝當下執行的腳本，這時電腦上有你的金鑰與 CI 的權杖 | 之後匯入就執行；也會讓需要編譯的套件不能用 |
| `min-release-age=3` | 剛發布、還沒有人發現的惡意版本 | 潛伏超過三天的；緊急修補也會被延後 |
| `package-lock.json` 配 `npm ci` | 沒有經過你同意的升級、同一版號被換內容 | 你自己跑更新的那一天 |
| `npm audit` | 已經公開登記的漏洞 | 還沒有人知道的 |

四個互相補位，沒有一個能單獨使用。`npm audit` 對剛發布的惡意版本說「0 個漏洞」，沒有說謊，它查的是一份已知問題的名單。

本課的 `.npmrc` 設了前兩項，寫作時也真的擋下過兩個發布未滿三天的版本。217 筆鎖定項目裡只有 `fsevents` 帶安裝腳本，不執行也能用。你的專案如果有少數套件非跑不可，npm 11 可以用 `npm approve-scripts <套件>` 逐一核准並釘住版本；目前預設只警告、不阻擋，`strict-allow-scripts=true` 才會擋。

`min-release-age` 的代價是急件：漏洞公布當天發布的修補版也會被擋三天。遇到這種情況，用 `min-release-age-exclude` 點名放行一個套件，不要整個關掉。反過來，修補版常常早於公告，例如 React 2026 年 11 月公布的伺服器元件漏洞，修補版近四週前就在更新紀錄裡，只寫著「改善傳輸協定」。平常就跟著更新的專案，公告那天沒有事要做。

套件名稱被幻覺出來、SBOM、簽章與來源證明，見 [agentic_verification Ch 10](../../ai/agentic_verification/10-supply-chain.md)。

### 直接從別人的網域載入的腳本

統計、客服視窗、廣告常要你貼一行 `<script src="https://…">`。這比套件更直接：沒有鎖定檔、沒有打包，對方改了檔案，下一個使用者就拿到新的。

```text
載入方式｜廠商的檔案沒變｜被換掉之後
直接放 <script>｜有執行，沒讀到表單｜有執行，讀到「阿哲績效改善面談」
加上 integrity｜有執行，沒讀到表單｜沒有執行，沒讀到表單
放進 sandbox 的 iframe｜有執行，沒讀到表單｜有執行，沒讀到表單
```

2024 年的 polyfill.io 就是第一列：網域和專案換了主人，新主人開始在腳本裡加料，Sansec 估計受影響的網站超過十萬個。

`integrity`（SRI，subresource integrity）讓瀏覽器核對指紋，適合**固定版本**的檔案，更好的做法是乾脆下載回來自己放。廠商會自動更新的腳本用不了它，每次更新都會被擋掉。這種放進不同來源的 iframe，它有自己的空間，讀不到你的表單。

## 不小心公開的東西

```text
打包結果裡找得到 VITE_REPORT_KEY 的值：是；REPORT_KEY 的值：否
sourcemap: false｜檔尾註明位置：沒有｜直接要 .js.map：404
sourcemap: true｜檔尾註明位置：有｜直接要 .js.map：200，拿到含註解的原始碼
sourcemap: "hidden"｜檔尾註明位置：沒有｜直接要 .js.map：200，拿到含註解的原始碼
```

**環境變數**：以 `VITE_` 開頭的會直接寫進打包結果，任何人都看得到。這個前綴的意思是「我同意公開」。前端沒有地方可以放秘密，需要金鑰的呼叫要由後端代勞。

**Source map** 是把壓縮後的程式對回原始碼的檔案，追查錯誤時需要。`"hidden"` 只是拿掉指路的那行註解，檔案還在，檔名加 `.map` 就猜得到。正確的做法是產生之後上傳到錯誤監測系統，部署前從輸出目錄移走，[Ch 42](./42-error-monitoring.md) 會做完整流程。

程式碼外洩本身不該是災難。如果看到原始碼就能攻破，問題出在後端少了檢查（[Ch 33](./33-server-functions-security.md)）。但註解、內部網址與還沒公布的功能名稱，沒有必要奉送。

## 對比與取捨

| 做法 | 成本 | 擋住 | 建議 |
|---|---|---|---|
| 逃生口搜尋清單＋lint | 每次審查幾分鐘 | 大部分 XSS 的源頭 | 所有專案 |
| 嚴格 CSP（nonce 或雜湊） | 幾天，加上持續看報告 | 漏掉的注入 | 有登入的網站 |
| Trusted Types | 要清掉或包住每個 sink，含套件裡的 | 自己程式造成的 DOM XSS | 先只報告；程式大、人多時收穫最大 |
| `.npmrc` 兩行＋`npm ci` | 一小時 | 多數已知手法的安裝期攻擊 | 所有專案，今天就做 |
| 第三方腳本改用 iframe 或自己放 | 每個廠商談一次 | 廠商被入侵 | 有表單或個資的頁面 |

## PO 與 CTO 怎麼用這一章

**PO**：「主旨支援粗體」「公告可以貼 HTML」「首頁加一段廠商給的程式碼」，這三種需求都在開逃生口。提出時請先回答：誰能輸入？一定要 HTML 嗎，還是固定幾種樣式就夠？廠商的腳本放在有表單的頁面嗎？行銷工具能自己加腳本的權限（標籤管理工具）等於發布正式程式的權限，名單要一樣短。

**CTO**：問團隊四個有數字的問題。
- 我們的 CSP 裡有沒有 `'unsafe-inline'`？有的話，它在擋什麼？
- 上週的違規報告有幾筆、前三名是什麼？答不出來，代表沒有人在看。
- 一個套件昨天發布的新版，最快多久會進到我們的正式環境？CI 用的是 `npm ci` 嗎？
- 登入頁與付款頁上，有幾個來自別人網域的腳本？誰核准的？

## 踩雷集錦

1. **「用了 React 就沒有 XSS」**：它保護的是大括號。同一個專案裡的 ref、`location`、伺服器輸出的 JSON 都在保護範圍外。
2. **在前端把 HTML 清理一次就存進資料庫**：清理規則會更新，存進去的不會，而且別的用戶端不一定經過你的前端。存原文，在**輸出的地方**處理。
3. **nonce 寫死、或被快取**：檢查方法是重新整理兩次，看標頭的值有沒有變。
4. **把 CSP 寫在 `<meta>` 就當作一樣**：`<meta>` 不支援只報告模式，也不能設定 `frame-ancestors`。能設標頭就用標頭。
5. **開發環境沒有 CSP**：第一次撞到是在上線後。Vite 的開發伺服器也認得 `cspNonce`，至少在測試環境用和正式環境相同的政策跑端對端測試，並把違規數為零當成一條斷言。
6. **`npm install` 用在 CI**：它可能更新鎖定檔。CI 用 `npm ci`，清單和鎖定檔對不上就失敗。
7. **開發伺服器對外開放**：它會把你的原始碼直接送出去，偶爾還有更嚴重的漏洞。展示用打包後的版本，見 [Ch 0](./00-environment-setup.md)。

## 進階：再往深一層

### CSP 也能限制資料送去哪裡

`connect-src 'self'` 規定頁面只能向自己的後端發請求，`form-action 'self'` 限制表單送去哪裡。攻擊者注入成功後，要把資料送走會多一層阻礙。它不是完整的防線，頁面導向別的網址時仍可以把資料夾在網址裡，但設定成本低，也順便讓你盤點這一頁到底在跟誰說話。

`style-src` 也能收緊。React 在瀏覽器裡設定 `style` 屬性是透過 DOM 的介面，不受影響，本章靜態版的政策就帶著 `style-src 'self'`，預約格子的位置照樣正確。伺服器輸出的 HTML 帶著 `style="…"` 則會被它擋住（依規格，未實測）。採用在執行時插入 `<style>` 的 CSS 方案時，要先確認它支援 nonce（[Ch 19](./19-css-strategies.md)）。

### 名單變長是警訊

舊式的 CSP 是網域清單：`script-src 'self' https://cdn.example https://…`。清單上任何一個網域只要託管了可以被利用的檔案，整份政策就失效，而大型 CDN 上幾乎什麼都有。`'strict-dynamic'` 存在的理由就是取代它：瀏覽器看到它，會忽略同一條裡的網域清單與 `'self'`。看到別人的政策有二十個網域，可以直接問為什麼不改用 nonce 或雜湊。

### 來源證明證明了什麼

npm 的來源證明（provenance）說明「這個檔案由某個 repo 的某條建置流程產生」。前面提到的 2026 年 5 月事件裡，證明完全有效，因為惡意程式就是混進官方流程之後才發布的。它能排除「有人偷了權杖從自己電腦發布」，不能說明內容安全。

## 動手練習

1. **不用 HTML 標出搜尋字**。使用者搜尋 `tokyo` 時，要在主旨裡把符合的字標成 `<mark>`。網路上的範例多半是 `title.replace(query, "<mark>…")` 再塞進 `dangerouslySetInnerHTML`。寫一個不產生 HTML 字串的版本。

   <details>
   <summary>參考解答</summary>

   把字串切成片段，每段記住是不是符合，再用元素組起來：

   ```tsx
   {pieces(title, query).map((p, i) => (p.hit ? <mark key={i}>{p.text}</mark> : p.text))}
   ```

   `pieces()` 在 `ch41/exercise.ts`，`pieces("Tokyo 週會 tokyo", "TOKYO")` 會得到 `[Tokyo] 週會 [tokyo]`（方括號代表符合的片段）。這裡用索引當 key 沒有問題，因為片段沒有自己的狀態。

   </details>

2. **檢查外來的會議連結**。使用者可以在預約裡貼一個視訊會議網址。寫 `webUrl(value)`：可以做成連結就回傳網址，否則回傳 `null`。先列出你要測的壞輸入。

   <details>
   <summary>參考解答</summary>

   ```ts
   export function webUrl(value: string): string | null {
     const url = URL.parse(value);
     return url && (url.protocol === "https:" || url.protocol === "http:") ? url.href : null;
   }
   ```

   讓瀏覽器自己的解析器決定協定，再**比對允許的清單**。用 `startsWith("javascript:")` 擋會漏掉 `" JaVaScRiPt:"` 和中間夾換行的 `"java\nscript:"`，瀏覽器解析時會忽略那些字元。`ch41/exercise.ts` 跑了七種輸入，只有完整的 `https` 網址通過。React 雖然會擋 `href` 裡的 `javascript:`，這個檢查仍然要做，因為同一個值以後可能被放進 `window.open()`。

   </details>

3. **讀一份真的 CSP**。執行 `curl -sI https://github.com | grep -i content-security-policy`，或在 Network 面板看任一個你常用的網站。找出 `script-src`，用本章的五欄判斷它落在哪一欄。

   <details>
   <summary>參考解答</summary>

   判斷順序：沒有這個標頭是第一欄；`script-src`（沒有就看 `default-src`）含 `'unsafe-inline'`，而且同一條沒有 nonce 或雜湊，是第二欄；只有來源清單是第三欄；有 nonce 或雜湊加 `'strict-dynamic'` 是第四欄；再有 `require-trusted-types-for` 是第五欄。注意同時寫了 nonce 和 `'unsafe-inline'` 時，新瀏覽器會忽略後者，那是給舊瀏覽器的退路。只有來源清單的網站，接著看那個網域會不會存放使用者上傳的檔案。

   </details>

4. **算一次升級的反應時間**。假設今天公布一個你們正在用的套件的嚴重漏洞，修補版也是今天發布。在 `min-release-age=3` 的專案裡，寫出你要執行的步驟。

   <details>
   <summary>參考解答</summary>

   直接 `npm install 套件@修補版` 會得到 `ETARGET`，就像實驗的第六列。`npm audit fix` 也不會裝，npm 會保留有漏洞的版本、警告並回傳失敗。步驟是：確認公告來自官方；在 `.npmrc` 加一行 `min-release-age-exclude[]=套件名`；安裝並檢查鎖定檔的差異只動到它；測試、上線；三天後把那一行拿掉。事先寫好這五步，比當天才發現設定擋住自己好得多。

   </details>

## 本章重點整理

- React 保護大括號裡的字串。直接塞 HTML、網址變動作、伺服器夾帶資料、載入別人的程式，四個逃生口自己負責。
- 有 `'unsafe-inline'` 的 CSP 幾乎不防 XSS。有伺服器用 nonce 加 `'strict-dynamic'`；靜態檔案用雜湊，而且每個檔案都要列，`import()` 載入的才不會被擋。
- Trusted Types 管自己的程式，擋下時會丟例外，要先走只報告模式。
- HttpOnly cookie 不能阻止 XSS，它限制的是攻擊能持續多久、能不能換地方用。
- 供應鏈靠四個設定互補：不跑安裝腳本、等幾天、鎖定、稽核。各自擋不同的時間點。
- 前端送出去的一切都是公開的，包括 `VITE_` 變數與沒有移走的 source map。

## 自我檢核

- [ ] 能列出四個逃生口，並在自己的專案裡搜尋出來
- [ ] 能解釋為什麼 `script-src 'self'` 擋不住上傳到同一網域的腳本
- [ ] 能說明靜態網站為什麼不能用 nonce，以及改用什麼
- [ ] 能向同事說清楚 HttpOnly cookie 防了什麼、沒防什麼
- [ ] 知道 `npm audit` 說 0 個漏洞時，不能推論什麼

## 延伸閱讀

- **[Mitigate cross-site scripting (XSS) with a strict Content Security Policy](https://web.dev/articles/strict-csp)** — web.dev
  - **讀哪裡**：Step 1 到 Step 5，特別是 nonce 與雜湊怎麼選
  - **學到什麼**：從只報告到執行的完整上線步驟，以及舊瀏覽器的退路
  - **前提知識**：讀完本章的 CSP 一節
- **[OAuth 2.0 for Browser-Based Applications（RFC 10017）](https://www.rfc-editor.org/rfc/rfc10017.html)** — IETF（2026）
  - **讀哪裡**：第 5 節的攻擊情境，與 6.1 節的 Backend for Frontend；其餘是協定細節
  - **學到什麼**：「憑證放哪裡」在標準裡怎麼分級，各架構還剩下哪些風險
  - **前提知識**：讀完本章的憑證一節；知道 OAuth 是什麼
- **[npm config](https://docs.npmjs.com/cli/v11/using-npm/config)** — npm 文件
  - **讀哪裡**：搜尋 `ignore-scripts`、`min-release-age`、`allow-scripts` 三段
  - **學到什麼**：每個設定的例外情況，例如急件怎麼放行
  - **前提知識**：用過 `npm install`
- **[The npm Threat Landscape](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/)** — Unit 42（持續更新）
  - **讀哪裡**：2026 年 5 月 TanStack 事件，與結尾的防護建議
  - **學到什麼**：真實事件的時間軸，從入侵建置流程到擴散花了多久
  - **前提知識**：讀完本章的供應鏈一節。這是資安廠商的文章，會推薦自家產品
- **[dangerouslySetInnerHTML](https://react.dev/reference/react-dom/components/common#dangerously-setting-the-inner-html)** — React 官方文件
  - **讀哪裡**：整節，含 Trusted Types 的段落
  - **學到什麼**：官方對這個屬性的警告，以及建議把 `{ __html }` 物件在產生 HTML 的地方就建立
  - **前提知識**：無

防線擋下了什麼、程式在別人的電腦上壞在哪裡，都要靠回報才知道。下一章做接收的那一端：把一筆壓縮過、看不懂的錯誤，變回某個檔案的某一行。

→ [Ch 42 — 錯誤監測：從壓縮過的堆疊找回原始碼](./42-error-monitoring.md)

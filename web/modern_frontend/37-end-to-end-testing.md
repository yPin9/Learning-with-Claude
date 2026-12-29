# Ch 37 — 端對端測試

> **目標**：替一個產品挑出值得用真瀏覽器守的幾條旅程，並把一個時好時壞的測試找出根因、修到連跑 20 次都通過。

> **環境**：`lab/ch37/`、Playwright 1.66.1 的執行器（`@playwright/test`）、Chromium 161 headless、macOS。只裝了 Chromium，Firefox 與 WebKit 未實測。時間與「原本」的通過次數每次不同，「修好」的 20/20 可以重現。

## 為什麼需要這個？

排程板的端對端測試有一條每週紅兩三次，按「重新執行」就會變綠。大家學會了直接按。

某個星期四它又紅了，照例按了一次，綠了，上線。星期五怡君走進會議室，發現裡面有人。前一天查的時候，標題寫 12/4，清單卻是 12/3 的（FE-01）。那條測試**每一次都說對了**，是大家已經不信它。

端對端測試的麻煩就在這裡。它最接近使用者，也最容易受時間、網路、共用資料影響。一條不穩定的測試不只是沒有用，還會教會整個團隊忽略紅燈。

定位器、自動等待和 trace 的操作在 [ai_bdd Ch 23](../../ai/ai_bdd/23-frontend-e2e-playwright.md) 教過，這裡不重複。這一章處理操作之後的問題：該測哪幾條、資料怎麼隔開、為什麼會不穩、重試到底解決了什麼。

## 先建立直覺

你站上體重計，60.2 公斤。下來再站一次，61.0。你沒有在十秒內胖 0.8 公斤，問題出在量法：

- 指針還在晃就看了。（沒有等對東西）
- 低頭看的時候，數字已經顯示完跳掉了。（太晚開始看）
- 旁邊有人把腳踩了上來。（和別人共用）
- 昨天早上量，今天晚飯後量。（沒有控制時間）
- 或者體重計沒問題，你口袋裡真的有東西在動。（產品的錯）

```
         量到的數字在跳
               │
    ┌──────────┴──────────┐
  量法有問題            被量的東西真的在變
 （前四種：修測試）     （第五種：修產品）
               │
   「多量幾次，挑一個喜歡的」 ← 這就是重試：兩邊的問題都被蓋住
```

類比失準的地方：體重差 0.8 公斤可以取平均。測試只有過與不過，沒有平均可取。

## 選哪幾條旅程

真瀏覽器的測試最貴，所以先問「下面幾層證明不了什麼」。[Ch 36](./36-testing-pyramid.md) 已經用便宜的測試守住了十個問題，留給這一層的是：

1. **壞了會讓生意停擺的路徑**。排程板是「訂一間會議室」。結帳、登入、註冊屬於這一類。
2. **只有真的瀏覽器才有的行為**。重新整理、上一頁、兩個分頁、版面遮擋、真的即時連線。
3. **各部分第一次真的接在一起的地方**。打包後的檔案、真的路由、真的後端。

不放進來的：每一種驗證錯誤、每一個欄位的邊界、每一種排列組合。它們在元件或單元層便宜一百倍。

排程板最後只有一條旅程，它一次走過上面三項：

```ts
test("訂房旅程：訂、重新整理、另一個分頁看得到、取消", async ({ page, context }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "後一天" }).click();
  await page.getByRole("button", { name: "seoul 10:00" }).click();
  await page.getByLabel("主旨").fill("新人訓練");
  await page.getByRole("button", { name: "送出" }).click();
  await expect(page.getByText("訂好了")).toBeVisible();

  const mine = page.getByRole("listitem").filter({ hasText: "10:00–11:00 新人訓練" });
  await page.reload();
  await expect(mine).toBeVisible(); // 日期留在 12/3，資料真的存進後端

  const other = await context.newPage();
  await other.goto("/?date=2026-12-03");
  const block = other.locator("[data-room=seoul]").getByText("新人訓練");
  await expect(block).toBeVisible();

  await mine.getByRole("button", { name: "取消" }).click();
  await expect(mine).toBeHidden();
  await expect(block).toBeHidden(); // 沒有人按重新整理
});
```

> **語法速讀**：`({ page, context })` 是執行器準備好交給測試的東西，叫 fixture。每個測試拿到全新的一份，用完自動收掉。

`page.reload()` 那一行守的是 FE-07，上一章在 jsdom 只能模擬。最後一行同時證明了三件事：後端有推播、即時連線有收到、另一個分頁有重畫。

旅程長有代價：**它停在第一個錯**。把同一條測試拿去跑 v1，三秒後失敗在 `seoul 10:00` 找不到按鈕，因為 v1 的格子是 `<div>`（FE-11）。後面的重新整理問題一個字都沒提。所以旅程負責「整條路是通的」，不負責列出所有錯誤。

## 每個測試一台後端

上面的測試從來不用擔心「Seoul 10:00 被別人訂走」。原因在 `fixtures.ts`：

```ts
export const test = base.extend<Fixtures>({
  backend: [{}, { option: true }], // 測試用 test.use({ backend: … }) 指定延遲、種子、故障
  now: ["2026-12-02T14:05:00+08:00", { option: true }],
  server: async ({ backend }, provide) => {
    const server = await start({ ...backend, publicDir: process.env.APP_DIR! }); // global-setup 一定設好了
    await provide(server);
    await server.close();
  },
  baseURL: async ({ server }, provide) => provide(server.url),
  page: async ({ page, now }, provide) => {
    if (now) await page.clock.setFixedTime(now);
    await provide(page);
  },
});
```

> **語法速讀**：`provide(值)` 之前是準備，之後是收尾。測試在 `provide` 那一行執行。`option: true` 表示這個值可以由個別測試覆寫。

我們的假後端啟動只要幾毫秒，一個測試一台最省事。真的後端多半開不了這麼多份，常見的退路依序是：

1. **每個測試建立自己的一塊**：自己的公司、自己的會議室，名稱帶上唯一的編號。測試只看自己那一塊。
2. **每個 worker 一個帳號或資料庫**：同一個 worker 裡依序執行，不會互撞，但測試之間要自己還原。
3. **真的無法隔開的，排隊**：Playwright 1.63 起可以替測試加上 `lock`，同名的不會同時跑。

「測試最後把資料刪掉」不在清單上。下面會看到它為什麼不夠。

## 三個寫壞的測試，各跑 20 次

`ch37/flaky/three.spec.ts` 有三個常見的壞寫法和各自的修正。假後端每一次給不同的延遲，模擬真的網路。

```bash
node ch37/flaky.ts     # 約一分鐘，看機器多忙
```

```text
通過  沒有等對東西：原本 14/20，修好 20/20
      Error: expect(received).toBe(expected) // Object.is equality
通過  太晚開始聽：原本 2/20，修好 20/20
      TimeoutError: page.waitForResponse: Timeout 500ms exceeded while waiting for event "response"
通過  共用一份資料：原本 16/20，修好 20/20
      Error: expect(locator).toBeVisible() failed
通過  產品的錯：連按兩次後一天，看到的是 12/4：v1 15/20，修正版 20/20
通過  v1 開了重試 2 次，整批算通過：一次過 15、重試才過 5、失敗 0，結束代碼 0
```

### 一、沒有等對東西

```ts
await page.waitForTimeout(150);                                    // 壞：猜一個時間
expect(await page.getByRole("listitem").count()).toBe(1);          // 壞：只看一眼

await expect(page.getByRole("listitem")).toHaveCount(1);           // 好：一直看到成立為止
```

兩個錯疊在一起。150 毫秒是猜的，後端慢一點就不夠。`await …count()` 又先把數字拿出來，後面的 `toBe` 比的是一個死的值，不會再看第二次。規則是：**`await` 放在 `expect` 外面，定位器放在裡面**。

把 150 改成 2000 會變穩，代價是每次都多等兩秒，而且某天後端花 2.1 秒時它又會紅。

### 二、太晚開始聽

```ts
await page.getByRole("button", { name: "後一天" }).click();
await page.waitForResponse(/date=2026-12-03/);                     // 壞：回應可能已經到了
```

`click()` 回來的時候，請求早就送出，快的回應甚至已經收完。這時才開始等，等的是**下一個**回應，它永遠不會來。後端愈快、機器愈忙，失敗愈多。我在同一台電腦上跑過好幾輪，這一項從 2/20 到 16/20 都出現過，差別只在當時還有多少別的程式在跑。所以它會在你最不想看到的時候變紅。

真的需要等回應時，先開始聽再點：

```ts
const answered = page.waitForResponse(/date=2026-12-03/);          // 注意沒有 await
await page.getByRole("button", { name: "後一天" }).click();
await answered;
```

不過多數時候連這個都不用。使用者不在乎回應，在乎畫面，修好的版本直接等清單變成兩筆。`waitForEvent("popup")`、`waitForEvent("download")` 也是同一個規則。

### 三、共用一份資料

「原本」的版本全部連到同一台後端，每個測試訂 Seoul 10:00、確認、再取消。它有把資料收乾淨，仍然會失敗：四個測試同時跑，其中一個訂了還沒取消，另一個就來訂同一格，得到 409。

收尾只能保證**結束之後**是乾淨的，保證不了**執行期間**沒有別人。而且測試中途失敗時，收尾那幾行根本不會執行，下一個測試就踩到前一個留下的東西。隔離要在開始之前做好。

把 worker 設成 1 也會變綠，只是用速度換的，而且順序一變又可能壞。`--shuffle`（1.64 起）會打亂順序，可以定期跑一次，把藏著的順序依賴抖出來。

### 四、沒有控制時間與環境

清單上「再 55 分鐘開始」的倒數，結果取決於幾點跑測試。這種測試不會隨機紅，它會在每天下午四點半之後準時紅，或在月底紅。

```ts
test.use({ now: null }); // 這一條要自己推動時鐘
test("開會前一小時開始倒數", async ({ page }) => {
  await page.clock.install({ time: "2026-12-02T15:25:00+08:00" });
  await page.goto("/");
  const item = page.getByRole("listitem").filter({ hasText: "供應商來訪" });
  await expect(item).toBeVisible();
  await expect(item).not.toContainText("分鐘開始");
  await page.clock.fastForward("10:00"); // 十分鐘，實際上一瞬間
  await expect(item).toContainText("再 55 分鐘開始");
});
```

這條測試約 0.3 秒跑完。[文件](https://playwright.dev/docs/clock)建議優先用 `setFixedTime`：只固定 `Date`，計時器照常走。需要快轉計時器才用 `install`，而且它必須排在其他時鐘操作之前。

它們只管瀏覽器裡的時鐘，後端的「現在」要另外固定。同一類的還有時區、語言、視窗大小與動畫，`playwright.config.ts` 裡都寫死，不要沿用執行那台機器的設定。

### 五、產品真的有競態

最後一種，測試一個字都不用改。它連按兩次「後一天」，等所有請求都結束，再看清單是不是 12/4 的。v1 只過 15 次，因為 12/3 的回應比較慢時，會把 12/4 的畫面蓋掉。換成修正版就是 20/20。

這一種和前四種的外觀一模一樣：時好時壞，重跑就過。**分辨的方法是問：使用者用同樣的速度操作，會不會看到一樣的錯？** 會，就是產品的錯。

有一個細節花了我一點時間。如果只寫 `await expect(清單).toHaveText([/設計評審/])`，這條測試在 v1 上可能會通過：12/4 的資料先到、畫面正確，斷言立刻滿意地結束，下一刻才被蓋掉。自動重試的斷言問的是「**曾經**成立嗎」。要問「**最後**停在哪裡」，得先等到事情都結束。

## 重試的代價

Playwright 把結果分成三種：一次就過、失敗後重試才過（flaky）、全部失敗。`retries: 2` 讓第二種算通過，結束代碼是 0。

上面最後一行就是這件事：在這個實驗的網路條件下，v1 每四次有一次讓人看到錯誤日期的清單，加上重試之後，CI 是綠的。**測試可以重試，怡君不會**。

重試不是完全沒有道理。假設有 200 條測試，每條有 1% 的機率因為環境抖動而失敗，全部一次過的機率只有 0.99²⁰⁰，大約 13%。Google 在 [2016 年的文章](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)裡說，約 1.5% 的測試執行結果是不穩定的，將近 16% 的測試有某種程度的不穩定，而從過變成不過的紀錄裡，約 84% 牽涉到不穩定的測試。規模一大，紅燈的意義就會被稀釋。

### 只重試環境的錯

1.66 起，`retries` 可以是一串規則，用錯誤訊息決定重試幾次（[版本說明](https://playwright.dev/docs/release-notes)，2026-12-29 查）：

```ts
retries: [
  { count: 0 },                                                        // 一般的失敗：不重試
  { count: 2, condition: /net::ERR_CONNECTION|Target crashed/ },       // 連不上、瀏覽器當掉：最多兩次
],
```

符合的規則裡取最大的 `count`，而且看的是**最近一次**失敗的訊息。準備兩個測試，一個第一次連不上後端，一個第一次的畫面內容不對，用兩種設定各跑一次：

```bash
node ch37/extra.ts
```

```text
一律重試 2 次：結束代碼 0
  環境的錯：第一次連不上　→ 重試才過（跑了 2 次）
  產品的錯：第一次的畫面不對　→ 重試才過（跑了 2 次）
只有連線錯誤才重試：結束代碼 1
  環境的錯：第一次連不上　→ 重試才過（跑了 2 次）
  產品的錯：第一次的畫面不對　→ 失敗（跑了 1 次）
```

第二種設定讓環境的問題自己過去，內容不對則立刻變紅。條件要寫得窄。`/Timeout/` 看起來像環境問題，但「按鈕永遠沒出現」也是逾時。

搭配兩個做法：

- **重試才過的要有人看**。把清單列出來、有人負責、有期限。更嚴格的是 `failOnFlakyTests: true`，只要有一個 flaky，整批就算失敗。
- **修不完的先隔離，不要刪**。用 `test.fixme("原因與單號")` 移出必過的清單。沒有單號的隔離等於刪除。

CI 上怎麼分層、哪些擋合併，見 [agentic_verification Ch 41](../../ai/agentic_verification/41-ci-layered-gates.md)。

## 故障注入：正常的時候測不到的事

`tests/faults.spec.ts` 有三條，每條弄壞一個地方。網路層的故障用 `page.route` 攔請求，後端的用 fixture 上的 `server`：

```ts
await page.route("**/api/bookings", async (r) => { await r.fetch(); await r.abort(); }, { times: 1 });
```

這一行很短，模擬的情況卻很難手動做出來：`r.fetch()` 讓請求真的到後端，預約真的成立；`r.abort()` 讓瀏覽器以為連線斷了。這是電梯裡按下送出會發生的事。

| 故障 | 期待的行為 | 結果 |
|---|---|---|
| 閘道回 503 的 HTML | 說連不上、主旨還在、再按一次成功 | 符合 |
| 訂好了，回應遺失 | 清單出現那一筆；再按一次仍然只有一筆 | 符合，但訊息有問題 |
| 即時連線斷掉 | 自己接回來，之後的變動看得到 | 符合 |

第二條找到一個真的缺口。怡君再按一次，後端用時段衝突擋下來，沒有訂成兩筆；但畫面說「10:00–11:00 已經有人訂了」。那個人就是怡君自己。[Ch 21](./21-forms.md) 的表單帶了冪等鍵，同一個故障重放一次，第二次送出得到「訂好了」，後端仍然只有一筆（實測）。這裡的修正版沒有疊上那一版，測試照它現在的行為寫，換版本時這條會變紅，提醒你把期待改成新的說法。

## 底層機制：一次執行發生了什麼

```
主程序  讀設定 → global-setup（打包一次）→ 分派測試 → 收結果
   │
   ├─ worker 0（獨立的 Node 程序）── 瀏覽器 ─┬ 測試 1：context＋後端 → 收掉
   │                                          └ 測試 2：context＋後端 → 收掉
   ├─ worker 1 ── 瀏覽器 ── 測試 3：失敗 ✘ → 整個 worker 丟掉
   └─ worker 2（取代 worker 1）── 新的瀏覽器 ── 測試 3 重試、測試 4 …
```

- **worker 是獨立的程序**，彼此碰不到對方的變數。`globalSetup` 寫進 `process.env` 的值，worker 啟動時會拿到。
- **瀏覽器每個 worker 開一次，context 每個測試開一次**。context 像一個全新的無痕視窗，cookie 與 localStorage 都隔開。資料庫不在它的管轄範圍。
- **失敗會換掉整個 worker**，避免壞掉的狀態傳給下一個。失敗多的時候整批會明顯變慢。
- **`--repeat-each=20` 是抓不穩定的標準工具**，每一次重複用的都是新的 worker（實測）。這樣很乾淨，但要付 20 次啟動瀏覽器的時間，所以本章的 lab 改用迴圈產生 20 個測試。

Playwright 的點擊是真的輸入事件：先確認元素看得見、停止移動、沒被蓋住，再由瀏覽器送出滑鼠按下與放開。[Ch 3](./03-event-loop.md) 看過，`element.click()` 會讓微任務等所有監聽器跑完才清，真的點擊則不會。上一章被板子蓋住的按鈕，也是因為這道檢查才被發現。

### 平行與分片

一台機器不夠時，用 `--shard=1/2` 把測試分給兩台。怎麼切由 `fullyParallel` 決定。五個測試分在三個檔案裡，實際切出來是：

```text
分成 2 片：以測試為單位 3、2 個；以檔案為單位 4、1 個
```

預設以檔案為單位，同一個檔案的測試依序在同一個 worker 跑。打開 `fullyParallel` 才會拆到單一測試，前提是每個測試都能獨立執行，也就是前面的隔離要先做好。各片的報告用 `blob` 格式輸出，再以 `merge-reports` 合併（[文件](https://playwright.dev/docs/test-sharding)，未實測）。

### 登入狀態重用

每個測試都走一遍登入畫面，既慢又把所有測試綁在登入頁的穩定度上。做法是登入一次，把 cookie 與 localStorage 存起來，交給之後的 context：

```ts
const state = await first.storageState(); // 給 { path } 就會寫成檔案
const context = await browser.newContext({ storageState: state });
```

排程板沒有登入，`extra/login.spec.ts` 用攔截器加了一個最小的來驗證：全新的 context 顯示「沒有登入」，帶上狀態的顯示 `yijun`，登入只發生一次，`HttpOnly` 的 cookie 也有帶到。

兩個提醒來自[官方文件](https://playwright.dev/docs/auth)：存下來的檔案可以拿來冒充那個帳號，不要放進版本控制；測試會改到後端資料時，每個 worker 用自己的帳號。登入流程本身另外留一條測試。

## 對比與取捨

截圖比對和無障礙快照都在回答「畫面有沒有變」，看的東西卻完全不同。同一個畫面做兩種改動：

```text
沒有改：截圖 綠、無障礙快照 綠
CSS 讓板子蓋住清單：截圖 紅、無障礙快照 綠
按鈕的名稱被改成「刪除附件」：截圖 綠、無障礙快照 紅
```

第二種改動是有人複製按鈕時忘了改 `aria-label`。看得見的人毫無感覺，志明的報讀軟體會唸出「刪除附件」。

| | 截圖 `toHaveScreenshot` | 無障礙快照 `toMatchAriaSnapshot` | 一般斷言 |
|---|---|---|---|
| 看的是 | 像素 | 角色、名稱、結構 | 你指定的一件事 |
| 抓得到 | 版面、顏色、遮擋 | 名稱消失、標題層級、控制項不見 | 你想得到的錯 |
| 抓不到 | 名稱、鍵盤操作 | 任何看起來的樣子 | 你沒想到的 |
| 誤報來源 | 字型、作業系統、顯示卡、動畫 | 文案改動 | 很少 |
| 紅了之後 | 人看圖判斷 | 讀得懂的文字差異 | 直接知道 |
| 適合 | 設計系統的元件、少數關鍵頁 | 頁面骨架、表單 | 大多數情況 |

截圖的基準檔名帶著平台，本機建立的是 `board-darwin.png`。在 Mac 建的基準拿到 Linux 的 CI 上用不了，[文件](https://playwright.dev/docs/test-snapshots)說明不同系統的渲染與字型本來就不一樣。要認真做，就固定在同一個容器映像檔裡產生與比對。

無障礙快照預設是部分比對，沒寫到的節點不會讓它失敗，所以只寫你在乎的那幾行，比整頁貼上去耐用。它也不能取代 [axe 與手動檢查](./22-accessible-widgets.md)：名稱在，不代表名稱是對的。

## 踩雷集錦

1. **用 `force: true` 讓點擊通過**：它跳過「有沒有被蓋住」的檢查，等於關掉這一層最有價值的功能。點不到時先看是誰擋住了，使用者多半也點不到。
2. **用 `networkidle` 判斷載入完成**：排程板有一條一直開著的即時連線，背景輪詢與分析工具也會讓網路靜不下來，官方也不建議用在測試裡。等畫面上的具體東西。
3. **`page.route` 註冊得太晚**：要在觸發請求之前註冊，和「太晚開始聽」是同一個錯。攔不到時不會有任何警告，測試走的是正常流程，還會通過。故障注入的測試一定要斷言「故障的畫面真的出現過」。
4. **測試之間有先後**：第二個測試用第一個建立的資料。單獨跑會失敗，重試也會失敗，因為重試只重跑那一個。真的不可分割的步驟，寫成同一個測試裡的多個 `test.step`。
5. **打到真的第三方**：金流、寄信、地圖。它們會慢、會限流、會改版，而且你修不了。攔下來回固定的內容，另外安排一條低頻率的檢查確認對方的介面沒有變。

## 進階：再往深一層

### 不穩定的原因，研究怎麼說

[Romano 等人 2021 年的研究](https://arxiv.org/abs/2103.02669)分析了 62 個開源專案裡 235 個不穩定的介面測試。最大的一類是「沒有等對非同步的事」，占 45.1%；只看網頁專案則是 52.0%。所以遇到不穩定的網頁測試，從等待方式查起，猜中的機率最高。這些樣本來自有被修好並留下紀錄的案例，沒人處理的不在裡面。

### 讓它在你的電腦上重現

「CI 才會紅」的測試，多半是 CI 比較慢。與其反覆推送，不如在本機把條件變差：

1. `--repeat-each=20 --workers=8`，用重複與搶資源製造壓力。
2. 給後端加延遲。本章的 `backend: { latency: … }` 可以指定**哪個請求慢**，比整體變慢有用，競態看的是相對順序。
3. 設定 `trace: "retain-on-failure"`，從 CI 下載 trace，看失敗那一刻的畫面與請求。

能穩定重現之後，修法通常很明顯。**不能重現就不要宣稱修好**：把原本 14/20 的條件留著，修完在同樣的條件下跑到 20/20，才算證據。

20 次也有極限。一條真實失敗率 5% 的測試，連過 20 次的機率還有 0.95²⁰，大約 36%。要排除 1% 的問題，得跑到三百次左右。更可靠的是第二個方法：找到根因，讓它每次都失敗，再修。

## 動手練習

1. **再注入一種故障**。讓 `POST /api/bookings` 回傳狀態 500、內容是 JSON `{ "code": "E-5000" }`。先猜畫面會說什麼，再寫測試看看。產品該怎麼改？

   <details>
   <summary>參考解答</summary>

   ```ts
   await page.route("**/api/bookings", (r) => r.fulfill({ status: 500, json: { code: "E-5000" } }), { times: 1 });
   ```

   畫面說「請檢查內容。」（實測）。內容沒有錯，是伺服器壞了，怡君會白白重看三次表單。原因在 `BookingForm` 的 `explain()`：認不得的代碼一律當成輸入錯誤。修法是用狀態碼先分兩類，5xx 說「伺服器暫時有問題，內容都還在，請稍後再試」。503 的 HTML 沒有這個問題，是因為 JSON 解析失敗，走了另一條路。[Ch 21](./21-forms.md) 的版本會說「系統沒有接受這筆預約，內容都還在」並附上代碼（實測）。

   </details>

2. **找出根因**。下面這條測試在 CI 上十次有兩次紅。不執行，先說出它屬於五種裡的哪幾種，再改寫。

   ```ts
   test("取消預約", async ({ page }) => {
     await page.goto(process.env.STAGING_URL + "/");
     const before = await page.getByRole("listitem").count();
     await page.getByRole("button", { name: "取消" }).first().click();
     await page.waitForTimeout(500);
     expect(await page.getByRole("listitem").count()).toBe(before - 1);
   });
   ```

   <details>
   <summary>參考解答</summary>

   - 沒有等對東西：`before` 在資料載入前就可能是 0；500 毫秒是猜的；最後只看一眼。
   - 共用資料：staging 的資料別人也在動，`first()` 可能取消掉別的測試的預約。
   - 時間：staging 的「今天」每天不同，今天沒有預約就點不到按鈕。

   改寫：用自己的後端與固定日期；先等到 `供應商來訪` 出現；點**那一筆**的取消；斷言那一筆消失，不算總數。

   ```ts
   await page.goto("/");
   const item = page.getByRole("listitem").filter({ hasText: "供應商來訪" });
   await item.getByRole("button", { name: "取消" }).click();
   await expect(item).toHaveCount(0);
   ```

   `click()` 會等按鈕出現，等於順便確認了「它原本在」。

   </details>

3. **替你的產品選旅程**。列出最多五條，每條寫下：壞了誰會先發現、下面哪一層已經蓋住一部分、需要什麼資料。列完刪掉兩條，說明為什麼可以刪。

   <details>
   <summary>參考解答</summary>

   以排程板為例，一開始的五條：訂一間、取消一筆、搜尋會議室、匯出報表、改日期後分享網址。

   刪掉「搜尋會議室」：純粹是篩選，元件測試就能證明。「改日期後分享網址」併進訂房旅程的重新整理那一步。「匯出報表」留著，因為檔案下載與延後載入的程式碼只有真的瀏覽器驗得到，但可以改成每天跑一次。

   判斷標準是「刪掉之後，哪一種壞法會沒有人發現」。說不出來，就可以刪。

   </details>

## 本章重點整理

- 端對端只留三種：壞了生意會停的、只有真瀏覽器才有的、各部分第一次接起來的。
- 隔離要在開始之前做好。收尾保證不了執行期間沒有別人，失敗時也不一定會執行。
- 不穩定有五種根因：等錯東西、太晚開始聽、共用資料、沒控制時間與環境、產品真的有競態。前四種修測試，第五種修產品。
- 重試會把第五種一起蓋掉。只重試環境的錯，並讓「重試才過」的清單有人負責。
- 修好的證據是：在原本會失敗的條件下，重複跑到全部通過。

## 自我檢核

- [ ] 能說出 `expect(await x.count()).toBe(1)` 和 `await expect(x).toHaveCount(1)` 差在哪裡
- [ ] 看到一條不穩定的測試，能用一個問題分辨是測試的錯還是產品的錯
- [ ] 能解釋為什麼測試結束時刪資料仍然會互撞
- [ ] 能寫出「後端成功、回應遺失」的故障，並說出該檢查什麼
- [ ] 有人提議 `retries: 3` 時，能提出更窄的設定並說明理由

## 延伸閱讀

- **[Retries](https://playwright.dev/docs/test-retries)** — Playwright 官方文件
  - **讀哪裡**：「Failures」的 worker 圖解與「Conditional retries」
  - **學到什麼**：失敗後 worker 怎麼換掉，以及重試規則如何取捨
  - **前提知識**：讀完本章
- **[Best Practices](https://playwright.dev/docs/best-practices)** — Playwright 官方文件
  - **讀哪裡**：「Testing philosophy」整段
  - **學到什麼**：隔離、只測自己控制得了的東西，官方怎麼說
  - **前提知識**：寫過一條 Playwright 測試
- **[Flaky Tests at Google and How We Mitigate Them](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)** — Google Testing Blog（2016）
  - **讀哪裡**：整篇，很短
  - **學到什麼**：大規模時不穩定的比例，以及重跑、隔離各自的副作用
  - **前提知識**：沒有
- **[An Empirical Analysis of UI-based Flaky Tests](https://arxiv.org/abs/2103.02669)** — Romano 等人（ICSE 2021）
  - **讀哪裡**：表 I 的發現摘要，再挑一節看實際的程式碼
  - **學到什麼**：真實專案的根因分布與修法
  - **前提知識**：能讀 JavaScript 測試

功能對了，測試也穩了，下一個問題是快不快。那需要另一種量法：找出時間花在哪裡，而不是猜。

→ [Ch 38 — 效能剖析與大量資料](./38-performance-profiling.md)

# Ch 33 — Server Functions 與安全邊界

> **目標**：能把每個 Server Function 當成公開端點來審查，補上輸入、身分、權限三道檢查，並用一支掃描器證明機密資料沒有流到瀏覽器。

> **環境**：`lab/ch33/`、React 19.3.1、@vitejs/plugin-rsc 0.5.41、Chromium 161。所有攻擊只打本機自己開的示範網站，資料都是虛構的。Next.js 沒有安裝，提到時依官方文件與公告，未實測。漏洞資料查證日 2026-12-29。

## 為什麼需要這個？

同事用 Server Functions 重寫了「我的預約」，送來審查。取消按鈕只出現在自己的預約旁邊：

```tsx
{b.owner === me?.id && (
  <form action={cancelBooking}>
    <input type="hidden" name="id" value={b.id} /><button>取消</button>
  </form>
)}
```

```ts
"use server";
// 只有自己的預約旁邊才會出現「取消」，所以這裡沒有再檢查。
export async function cancelBooking(form: FormData): Promise<void> {
  remove(Number(form.get("id")));
}
```

點過一輪，每個人都只能取消自己的，看起來沒問題。

以前寫 `DELETE /api/bookings/6`，網址就擺在眼前，寫的人自然會想到「別人也能呼叫」。現在它長得像本地函式，連匯入的寫法都一樣，那個提醒消失了。端點還在，只是換了一個名字。

這一章做兩個方向的檢查：**流進來的**（誰在呼叫、帶了什麼）和**流出去的**（哪些資料跟著畫面送到瀏覽器）。最後看第三件事：這套機制本身出過的漏洞，以及它對團隊的要求。

## 先建立直覺

公司倉庫用領料單領東西。每個部門拿到的單子已經印好品項，業務部的單子上只有型錄和名片，沒有筆電。

倉管如果想「業務部的單子沒有筆電這一欄，所以業務部不會來領筆電」，就把工作交給了印刷廠。任何人都能拿一張白紙，照格式寫上「筆電一台」遞進來。

```
 畫面上的按鈕     ＝ 印好品項的領料單     → 方便填，不是管制
 HTTP 請求        ＝ 遞到窗口的那張紙     → 誰都寫得出來
 三道檢查         ＝ 倉管自己做的事       → 看識別證、看品項寫得對不對、查這個人能不能領
```

失準的地方是速度。遞紙要走路排隊，請求一秒可以送幾千個，所以昂貴的操作還要另外限制次數。

## 核心：不打開畫面，直接呼叫

按下按鈕時，瀏覽器送出的是一個普通的 POST。要知道「該呼叫誰」，只要看公開的 HTML：

```html
<input type="hidden" name="$ACTION_ID_cf8f34462b13#cancelBooking"/>
<input type="hidden" name="id" value="6"/>
```

這串代號是框架產生的，用來在伺服器找到函式。它會送給每個訪客，所以**代號不是祕密**，不能當成授權。

有了代號，十幾行程式就能重現這個請求（`lab/ch33/attack.ts`），完全不必經過畫面：

```ts
body.set(`$ACTION_ID_${id}#${action}`, "");
await fetch(site.url + "/", { method: "POST", body, headers: cookie("azhe") });
```

同一組請求打三個版本：

```
｜沒有檢查｜只查登入｜三道門
沒登入，取消怡君的 6 號｜200，預約不見了｜401，預約還在｜401，預約還在
阿哲登入，取消怡君的 6 號｜200，預約不見了｜200，預約不見了｜403，預約還在
怡君取消自己的 6 號｜200，預約不見了｜200，預約不見了｜200，預約不見了
沒登入，呼叫沒人用的 clearRoom｜200，預約不見了｜500，預約還在｜500，預約還在
怡君把主旨改成一個物件｜200，之後打開頁面 500、清單壞了｜200，之後打開頁面 500、清單壞了｜400，之後打開頁面 200
```

逐列看：

- **第二列**是最常見的漏洞。「有登入」和「有權限」是兩個問題，只查登入擋不住已登入的阿哲。這類問題叫 IDOR（改個編號就碰到別人的東西），在 [owasp Ch 4](../../security/owasp/04-a01-broken-access-control.md) 有完整介紹。
- **第三列**確認修正沒有把正常功能也擋掉。只測攻擊失敗不夠，全部回 403 的程式也會通過那種測試。
- **第四列**的 `clearRoom` 沒有任何畫面使用，照樣能呼叫。後兩個版本的 500 是因為函式已經刪掉，找不到對應的代號。
- **第五列**的型別寫著 `title: string`，送來的卻是物件。它被存進去，之後 React 無法顯示一個物件，**所有人**打開頁面都是 500。一個請求就弄壞整頁。

### 三道門寫在哪裡

```ts
"use server";

/** 三道門：誰（401）、東西存不存在（404）、是不是你的（403，規則 R4）。 */
function mine(id: unknown): Booking | Refused {
  const me = currentUser();
  if (!me) return refuse(401, "E-4010");
  const row = typeof id === "number" && Number.isSafeInteger(id) ? find(id) : undefined;
  if (!row) return refuse(404, "E-4040");
  return row.owner === me.id ? row : refuse(403, "E-4030");
}

// 參數寫 unknown：型別標註只約束自己的程式，擋不住網路。
export async function renameBooking(id: unknown, title: unknown) {
  const row = mine(id);
  if ("ok" in row) return row;
  if (typeof title !== "string" || !title.trim() || title.length > 100) return refuse(400, "E-4012");
  rename(row.id, title.trim());
  return { ok: true as const };
}
```

四個細節值得注意：

1. **身分從 cookie 查，不從參數收**。如果函式收 `userId`，呼叫的人想填誰就填誰。
2. **參數的型別是 `unknown`**。TypeScript 的型別在打包時就消失了，寫 `string` 等於對自己說謊。改成 `unknown` 之後，沒檢查就使用會編譯失敗，由編譯器提醒你。欄位多的時候用 zod（[Ch 21](./21-forms.md)）。
3. **`mine` 沒有匯出**。`"use server"` 檔案的每個匯出都是端點，輔助函式不小心加上 `export` 就公開了。
4. **回傳值也是公開資料**。只回 `{ ok: true }`，不要順手把整列資料庫資料傳回去。

> **語法速讀**：`"ok" in row` 檢查物件有沒有 `ok` 這個屬性。`Booking` 沒有、`Refused` 有，所以 TypeScript 在這行之後就知道 `row` 是哪一種。

### 為什麼框架不幫你擋

框架知道有人呼叫了 `cancelBooking`，不知道「預約只能由本人取消」。那是業務規則。它能做的是減少暴露：Next.js 文件說，沒被用到的 action 會從用戶端程式移除，代號會加密並定期更換。同一份文件接著提醒，仍要把每個 action 當成可以直接 POST 到達，在裡面驗證身分與權限。

代號難猜也靠不住。2026-07-22 的 [CVE-2026-64643](https://github.com/advisories/GHSA-955p-x3mx-jcvp) 就是 Server Action 的代號能從公開的靜態檔得知。函式裡有檢查的網站，多一個人知道代號不會有事。

另一個常見的誤會是把檢查放在頁面或共用的攔截層：「進這一頁要登入，所以頁面上的 action 也要登入。」表單送到哪個網址由呼叫的人決定，頁面的檢查不保證跑在 action 前面。攔截層可以當額外的一層，最後一道要在函式裡。

## 流出去的：props 就是公開資料

同一頁還有一行招呼：

```tsx
<Hello user={me} />   // Hello 是 Client Component，只顯示 user.name
```

畫面只出現「你好，怡君」。[Ch 32](./32-server-components.md) 說過，傳給 Client Component 的 props 會整份寫進 Flight。打開 `/_.rsc` 看：

```
["$","$L1",null,{"user":{"id":"yijun","name":"怡君","email":"yijun@example.com",
  "passwordHash":"CANARY-HASH-1","hrNote":"CANARY-HR-1 試用期延長"}}]
```

密碼雜湊和人資備註都送到瀏覽器了。畫面測試抓不到，因為畫面完全正確。TypeScript 也不會說話，因為 `User` 本來就有這些欄位。

### 把檢查做成程式

靠人眼看 Flight 撐不過三次改版。`lab/ch33/scan.ts` 在假資料的機密欄位裡放**金絲雀值**（canary，這裡是 `CANARY-` 開頭的字串），再以每種身分抓每一頁，搜尋有沒有它：

```
[整個 user 傳下去] 3 種身分 × 2 種格式，外洩 4 項：CANARY-HASH-1、CANARY-HR-1、CANARY-HASH-2、CANARY-HR-2
  Hello 收到 user.id、user.name、user.email、user.passwordHash、user.hrNote
  Rename 收到 id、title
[只傳名字] 3 種身分 × 2 種格式，外洩 0 項
  Hello 收到 name
  Rename 收到 id、title
```

修法是只傳需要的：`<Hello name={me.name} />`。

這支掃描器有三個設計，自己寫的時候要保留：

- **找值，不找欄位名**。有人把 `hrNote` 改名成 `memo` 傳下去，找欄位名會漏掉，找值不會（練習 2）。
- **抓不到東西時要失敗**。頁面回 500、登入失效、Flight 格式改了，都會讓「外洩 0 項」變成假的。所以沒有解析到任何元件就丟錯誤。
- **固定跑一次有漏洞的版本**，確認它真的會變紅。

欄位清單那幾行負責另一半：`email` 沒有放金絲雀，掃描器不會報警，但審查的人看到 `Hello 收到 user.email` 會問「它需要這個嗎？」

> 掃描器依賴 Flight 的內部格式，React 沒有承諾它穩定。搜尋金絲雀那半只看文字，換格式也能用；欄位清單那半升級後可能要改。

### 從源頭少拿一點

更穩的做法是讓整包資料根本到不了元件。Next.js 的資安指南稱為 **Data Access Layer**：所有讀資料的函式集中在幾個標了 `server-only` 的檔案，在裡面檢查權限，只回傳畫面需要的欄位（這種精簡過的物件叫 DTO）。頁面拿到的物件本來就沒有 `passwordHash`，想傳錯也沒得傳。

React 另有一組 **taint** API，可以把某個物件或字串標記成「不准傳給 Client Component」。查證時它仍只存在於實驗版，19.3.1 穩定版沒有匯出（實際列過）。官方文件也提醒不要只靠它：把被標記的字串接上別的字，就成了一個沒有標記的新字串。

## 閉包與 bind：要送出去再送回來的資料

Server Function 可以寫在元件裡，直接用外面的變數：

```tsx
const quote = "CANARY-CLOSURE 底價 1200";
async function accept() {
  "use server";
  globalThis.__got = `閉包：${quote}`;
}
```

渲染完，這次請求就結束了。使用者五分鐘後才按按鈕，`quote` 從哪裡來？伺服器沒有留著，它跟著畫面**送到瀏覽器**，按下時再送回來。另一種寫法 `act.bind(null, { bookingId: 6 })` 也一樣。兩者的差別在有沒有加密：

```
閉包捕捉｜HTML 裡看不到原文｜一串 90 字的密文
  原樣送回 → 閉包：CANARY-CLOSURE 底價 1200
  改過再送 → 沒有執行
用 bind 綁定｜HTML 裡看得到原文｜[{"bookingId":6,"note":"CANARY-BIND"}]
  原樣送回 → bind：6
  改過再送 → bind：1
```

- **閉包變數**由外掛加密，看不到，改一個字就解不開。
- **`bind` 的參數**是明文，把 6 改成 1，函式就收到 1。把它當成隱藏欄位：可以放，要重新檢查。

加密也不等於授權。密文可以**原樣重送**，也可以被別人撿去送。昨天報價 1200 的密文，今天漲價後照樣有效。所以閉包裡適合放「使用者當時看到的版本」這類快照，收到後要和現在的資料比對，機密不要放。

Next.js 文件說它也會加密閉包變數，每次建置換一把金鑰，並且不建議只靠加密防止外洩。同一個 app 跑在多台自行管理的機器上時，要用 `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` 指定同一把，不然甲機器產生的密文，乙機器解不開。`bind` 的參數在 Next.js 是否加密，Data Security 與 Server Actions 兩頁指南都沒有寫，請當成明文。

## 別的網站替你按按鈕

三道門確認「請求帶著怡君的身分」，沒有確認「怡君想這麼做」。

表單在沒有 JavaScript 時也要能用，所以 Server Function 接受普通的表單 POST。瀏覽器允許任何網站對別的網站送出表單，並且可能附上 cookie。別人做一個「領取優惠」按鈕，背後的表單指向預約系統，就是**跨站請求偽造**（CSRF）。

`lab/ch33/csrf.ts` 用真的瀏覽器測三種設定，伺服器都是三道門齊全的版本：

```
｜完全無關的網站｜同公司的另一個網站｜自己的頁面按取消
cookie 沒寫 SameSite｜200，預約被取消｜200，預約被取消｜正常
SameSite=Lax｜401，預約還在｜200，預約被取消｜正常
SameSite=Lax＋來源檢查｜403，預約還在｜403，預約還在｜正常
```

第一列可能出乎意料，因為常聽到「現在的瀏覽器預設就是 Lax」。MDN 寫明，預設套用的是較寬鬆的版本：cookie 設定後兩分鐘內，跨站的 POST 仍會帶上。剛登入的人正好在這個範圍。**自己把 `SameSite=Lax` 寫出來**，就沒有這個例外。

第二列右邊是 `SameSite` 的極限。它管的是「站」（site），同一個註冊網域下的子網域算同一站。行銷活動頁、舊的論壇、客服系統，任何一個被攻破，都能對預約系統送出帶身分的請求。實驗用同一個 IP 的不同連接埠模擬，道理相同。

第三列加的是來源檢查，比對瀏覽器附上的 `Origin` 和自己的網域：

```ts
/** 沒有 Origin 也拒絕：瀏覽器送 POST 一定會帶，缺了就不是我們的頁面送的。 */
function sameOrigin(origin: string | undefined, host: string | undefined): boolean {
  return origin !== undefined && URL.canParse(origin) && new URL(origin).host === host;
}
```

它**不能取代權限檢查**。`Origin` 可信，是因為網頁裡的程式改不了它；自己寫程式送請求的人想填什麼都行。它保護的是「用瀏覽器的受害者」，擋不了攻擊者本人。

採用框架時要查它做到哪裡。本章的外掛是底層零件，迷你框架沒有檢查來源，要自己補。Next.js 會比對 `Origin` 與 `X-Forwarded-Host`（沒有才用 `Host`），文件同時寫明**沒有 `Origin` 的請求會略過比對**。網站在反向代理後面，要確認外面的人不能自己塞 `X-Forwarded-Host` 進來。

## 快取把甲的資料給了乙

[Ch 26](./26-server-state-cache.md) 的快取在每個人自己的瀏覽器裡，最糟是看到舊資料。搬到伺服器後，同一份快取服務所有人，鍵漏掉一個東西就會串戶。`lab/ch33/cache.ts` 用 `JSON.stringify(參數)` 當鍵：

```
函式裡自己讀登入者｜怡君看到「供應商來訪」｜阿哲看到「供應商來訪」｜外洩
登入者當參數｜怡君看到「供應商來訪」｜阿哲看到「一對一」｜正確
放在 Map 裡當參數｜怡君看到「供應商來訪」｜阿哲看到「供應商來訪」｜外洩
兩個不同的 Map 算出來的鍵：[{}] 與 [{}]
```

第一種漏洞是函式用到登入者，卻沒寫在參數裡，鍵看不到它。第三種更隱蔽：參數有傳，但轉成鍵的時候差別不見了。

這兩種形狀在正式框架都發生過。Next.js 在 2026-11 公布的兩個 `use cache` 漏洞，都修在 16.4.5：

- [CVE-2026-119349](https://github.com/advisories/GHSA-rhh4-g77r-r9qj)：參數是二進位資料時，不同內容得到相同的鍵，不同使用者可能拿到彼此的結果。形狀和第三種相同。
- [CVE-2026-119351](https://github.com/advisories/GHSA-vc7v-qv4w-wrv8)：巢狀的快取函式用到網址參數，鍵卻漏了它。形狀和第一種相同，而且是前一次修補沒有涵蓋到的變體。

所以跨請求共用的快取，預設只放**每個人看到都一樣**的資料，例如會議室清單。和人有關的，讓使用者代號明白出現在參數裡，或乾脆不快取。測試一定要用**兩個使用者依序**讀同一個東西，單人測試永遠是綠的。

React 自己的 `cache()` 只在同一次請求內有效，不會跨使用者，用來避免同一頁重複查資料庫。名字相近，範圍完全不同。

## 機制本身的漏洞：一年的時間線

前面都是自己程式的問題。Flight 還有另一面：伺服器要把瀏覽器送來的內容**還原成物件**，這個動作叫反序列化，歷來是重大漏洞的來源（[owasp Ch 13](../../security/owasp/13-a08-integrity-failures.md)）。以下只整理公告，不談利用方式。

| 公布日 | 編號 | 影響 | 修在 |
|---|---|---|---|
| 2025-12-03 | CVE-2025-55182 | 不必登入就能執行任意程式碼，CVSS 10.0 | 19.0.1／19.1.2／19.2.1 |
| 2025-12-11 | CVE-2025-55183、55184 | 函式原始碼外洩、癱瘓服務 | 19.0.2／19.1.3／19.2.2 |
| 2025-12-12 | CVE-2025-67779 | 癱瘓服務，上一個修補不完整 | 19.0.3／19.1.4／19.2.3 |
| 2026-01-29 | CVE-2026-23864 | 癱瘓服務 | 19.0.4／19.1.5／19.2.4 |
| 2026-04-10 | CVE-2026-23869 | 癱瘓服務 | 19.0.5／19.1.6／19.2.5 |
| 2026-05-11 | CVE-2026-23870 | 癱瘓服務 | 19.0.6／19.1.7／19.2.6 |
| 2026-07-24 | CVE-2026-44907 | 癱瘓服務 | 19.0.8／19.1.9／19.2.8 |
| 2026-11-10 | CVE-2026-126187 | 不必登入就能執行任意程式碼，限極少見的情況，CVSS 4.0 為 9.5 | 19.0.9／19.1.10／19.2.9／19.3.1 |

三個教訓：

**函式裡的檢查擋不住這一類**。還原參數發生在你的函式執行**之前**。React 的公告還指出，就算一個 Server Function 都沒寫，只要 app 支援 RSC 就可能受影響。沒有用到伺服器的 React app 則不受影響，排程板 v1 屬於這種。

**一次重大漏洞之後會有一串**。研究者會盯著同一塊程式找變體，頭十天就公布了三次修補。計畫要寫成「接下來幾週保留人力」，不能只排一次升級。

**更新紀錄不一定會說是安全修補**。最後一筆的修補版 2026-10-14 就上了 npm，更新紀錄寫的是「Improve transport protocol」，漏洞 27 天後才公布。先修補、後說明是業界慣例，讓大家有時間升級。對只看標題決定要不要升的團隊，那 27 天等於沒有收到通知。小版本要固定跟上，不要等公告。

### 你裝的是哪一份

看到公告，第一反應是查版本。這裡有個陷阱：

```
npm ls 列出的 react-server-dom 套件：0 個
實際在磁碟上：react-server-dom-webpack 19.3.1，位置 node_modules/@vitejs/plugin-rsc/dist/vendor/react-server-dom
```

出問題的程式被**複製進**外掛裡，相依清單看不到它。只升 `react` 和 `react-dom` 不會換掉這一份，得升外掛。框架也可能這樣做，所以要看框架自己的公告，不能只看 React 的版本號。

## 對比與取捨

每一層擋的東西不同，沒有哪一層能代替其他層：

| 措施 | 擋得住 | 擋不住 |
|---|---|---|
| 不顯示按鈕 | 誤按 | 任何直接送請求的人 |
| 函式裡的三道檢查 | 越權、壞資料 | 別的網站冒用本人的身分、框架漏洞 |
| `SameSite=Lax`＋來源檢查 | 別的網站冒用 | 攻擊者用自己的帳號直接呼叫 |
| 只傳需要的欄位＋掃描器 | props 外洩 | 函式回傳值外洩（要另外測） |
| 限制次數 | 大量嘗試、燒錢的操作 | 一次就成功的越權 |
| 快速升級 | 已修補的框架漏洞 | 還沒被發現的 |

**Server Functions 還是自己寫 API？** 安全要求完全相同，差在誰會呼叫。只有自己的網頁用，Server Functions 少寫一層轉接，參數型別也接得起來。手機 app、合作廠商也要用，就需要穩定的網址、版本與文件，自己寫 API。Server Function 的代號會隨建置改變，不適合給外部依賴。

## PO 與 CTO 怎麼用這一章

**採用 RSC 的條件是升級能力，不是效能數字。** 決定之前先回答：重大漏洞公布當天，誰收得到通知？從收到到正式環境換版，上次實際花了多久？假日誰能做？答案若是「要排進下個迭代」，先用不需要伺服器端 React 的架構，或選由平台代管更新的方案。升級流程怎麼練，見 [Ch 44](./44-upgrades-migrations.md)。

**把權限規則寫進驗收條件**。「使用者可以取消預約」這句話漏了一半，要補上「**不是本人的取消會被拒絕，預約不變**」。寫了，工程師會做、測試會測；沒寫，通常要等到出事才發現沒人想到。

**審查會上可以問的四句話**：

1. 這次新增了哪些 Server Functions？每一個由誰呼叫，拒絕誰？
2. 有沒有測試是以「另一個使用者」的身分去做？
3. 傳給瀏覽器的欄位清單有沒有變長？
4. 有沒有新的跨使用者快取？鍵裡有什麼？

這四題不需要讀程式就能問，答不出來就是還沒完成。

## 踩雷集錦

1. **以為沒有畫面使用就沒人能呼叫**：`"use server"` 檔案的每個匯出都可能是端點。維護用的函式移到別的檔案，用指令執行。
2. **把 `"use server"` 當成「只在伺服器執行」的標記**：意思幾乎相反，它是「讓瀏覽器可以呼叫」。要防止程式進瀏覽器，用 `import "server-only"`。在讀資料的檔案頂端加上 `"use server"`，等於把整份查詢函式公開。
3. **從參數收 `userId`、`role`、`price`**：呼叫的人說了算。身分從 cookie 查，價格從資料庫查。
4. **只查登入不查擁有者**：上面實驗的第二欄。測試要準備兩個帳號。
5. **相信參數的 TypeScript 型別**：執行時沒有型別。寫成 `unknown` 再檢查。
6. **用開發版檢查外洩**：開發版的 Flight 會多送除錯資訊，會誤報，也不代表使用者收到的內容。
7. **升了 `react` 就以為修好了**：傳輸協定可能藏在框架或外掛裡。

## 進階：再往深一層

### 檢查和動作之間的空隙

`mine(id)` 先查擁有者，`remove(id)` 再刪除。示範的資料在記憶體裡，兩步之間不會插進別人。換成資料庫，中間隔著一次 `await`，預約可能剛好轉給了別人。把條件寫進同一句：`delete from bookings where id = ? and owner = ?`，再看影響了幾列。檢查和動作就成了同一件事，也不怕有人改程式時刪掉前面那行。

### 403 還是 404

對不屬於你的東西回 403，等於承認它存在。排程板上所有預約本來就公開，回 403 沒有洩漏，訊息也清楚。若是病歷或薪資單，兩種情況都該回 404，不然從編號就能探出有多少筆。先決定「存在」本身是不是機密，再選狀態碼。

### 審查別人的程式看哪裡

1. 搜尋 `"use server"`，列出所有匯出與元件內的宣告。這就是端點清單。
2. 每個函式的前幾行有沒有查身分？查的是**這筆資料**的權限，還是只查了登入？
3. 參數有沒有直接進資料庫、檔案路徑或網址？
4. 看 `return`。有沒有把整列資料傳回去？
5. 找 `bind(`，把綁定的值當成使用者輸入重看一次。
6. 搜尋快取的函式，問它有沒有用到登入者、cookie、語系，而參數裡沒有。
7. 找傳給 Client Component 的整包物件（`user={user}`、`{...row}`）。

## 動手練習

1. **先預測**：在 `fixed/actions.ts` 的 `renameBooking` 把 `title: unknown` 改回 `title: string`，並刪掉 `typeof title !== "string" ||`。型別檢查會過嗎？再送一次物件，狀態碼是多少，頁面會壞嗎？

   <details>
   <summary>參考解答</summary>

   型別檢查會過，因為你告訴編譯器它一定是字串。實測回 500，頁面沒壞：物件沒有 `trim`，程式在寫入之前就丟例外了。

   這是運氣，不是防護。若檢查寫成 `title.length > 100`，物件的 `length` 是 `undefined`，比較結果是 `false`，就會一路存進去。而且 500 會觸發監控警報，把「有人送壞資料」誤報成「系統壞了」。

   </details>

2. **騙過掃描器**：在 `fixed` 版本把人資備註改名成 `memo` 傳給 `Hello`。掃描器抓得到嗎？接著想一種它抓不到的外洩方式。

   <details>
   <summary>參考解答</summary>

   抓得到，實測輸出「外洩 2 項：CANARY-HR-1、CANARY-HR-2」，因為它找的是值。

   抓不到的例子：傳 `hasHrNote={me.hrNote !== ""}`（洩漏了有沒有備註）、傳編碼或切過的值、只有管理員頁面才出現的資料（沒有掃那個身分）、Server Function 的回傳值（掃描器只抓頁面）。前兩種要靠欄位清單讓人判斷，後兩種要把掃描範圍加大。

   </details>

3. **審查**：這個優惠碼功能有哪些問題？至少找四個。

   ```tsx
   export default async function Checkout() {
     const user = await getUser();
     const cart = await getCart(user.id);
     async function pay(total: number, form: FormData) {
       "use server";
       const ok = await db.coupon(form.get("code"));
       await charge(user.id, ok ? total * 0.8 : total);
       return await db.order(user.id);
     }
     return <PayForm user={user} action={pay.bind(null, cart.total)} />;
   }
   ```

   <details>
   <summary>參考解答</summary>

   - `total` 由 `bind` 帶出去再帶回來，是明文，改成 1 就付 1 元。金額要在函式裡重新計算。
   - `user` 來自閉包，是**打開頁面時**的身分。登出、換帳號或被停權後再送，仍用舊身分。要在函式裡重新查。
   - `code` 沒有檢查型別與長度，也沒有限制次數，可以一直猜優惠碼。
   - 整個 `user` 傳給 `PayForm`。
   - 把整筆訂單傳回瀏覽器，可能帶著內部欄位。
   - 連按兩次可能扣款兩次，要有防重複的識別碼（[Ch 21](./21-forms.md)）。

   </details>

## 本章重點整理

- Server Function 是公開的 HTTP 端點。畫面、代號、TypeScript 型別都不是管制。
- 每個函式裡都要有三道檢查：輸入對不對、你是誰、這筆資料你能不能動。
- 傳給 Client Component 的 props、`bind` 的參數、函式的回傳值，全部當成公開資料。
- 身分正確不代表是本人的意思，所以還要明寫 `SameSite` 並檢查來源。
- 共用快取的鍵漏掉使用者，就會把甲的資料給乙。測試要用兩個人。
- 框架漏洞發生在你的程式之前，能快速升級是採用 RSC 的前提。

## 自我檢核

- [ ] 能用 `fetch` 對自己的本機程式呼叫一個 Server Function，並說出代號從哪裡來
- [ ] 能解釋「只查登入」為什麼擋不住實驗第二列
- [ ] 能說出閉包變數與 `bind` 參數的差別，以及為什麼加密過仍要檢查
- [ ] 能說明 `SameSite=Lax` 和來源檢查各擋住哪一種網站
- [ ] 接到 RSC 漏洞公告時，知道除了 `react` 還要查哪些套件
- [ ] 能替一個快取函式寫出會抓到串戶的測試

## 延伸閱讀

- **['use server'](https://react.dev/reference/rsc/use-server)** — React 官方文件
  - **讀哪裡**：「Security considerations」與「Serializable arguments and return values」
  - **學到什麼**：官方對「參數完全由用戶端控制」的說法，以及哪些值能當參數
  - **前提知識**：讀完本章
- **[Data Security](https://nextjs.org/docs/app/guides/data-security)** — Next.js 官方文件（2026-11-11 更新）
  - **讀哪裡**：「Data Access Layer」和最後的「Auditing」清單
  - **學到什麼**：正式專案怎麼分層，以及可以直接拿來用的審查清單
  - **前提知識**：[Ch 32](./32-server-components.md)
- **[Critical Security Vulnerability in React Server Components](https://react.dev/blog/2025/12/03/critical-security-vulnerability-in-react-server-components)** — React 官方公告
  - **讀哪裡**：全文，留意受影響的框架名單與時間表
  - **學到什麼**：一份重大漏洞公告長什麼樣子，團隊要從裡面找哪些資訊
  - **前提知識**：無
- **[Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)** — OWASP Cheat Sheet
  - **讀哪裡**：Fetch Metadata headers 與 custom request headers 兩節
  - **學到什麼**：除了比對 `Origin` 之外的做法，以及各自的限制
  - **前提知識**：[owasp Ch 3](../../security/owasp/03-browser-security-model.md) 的同源政策

到這裡，外掛已經替我們做了不少事：把程式分成兩邊、換掉函式、產生代號、加密變數。接下來把打包工具拆開，看它怎麼辦到。

→ [Ch 34 — 打包原理與建置工具](./34-bundlers.md)

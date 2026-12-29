# Ch 5 — 模組：ESM、即時綁定、循環與 CommonJS 相容

> **目標**：看到 `import` 能說出它會載入哪個檔案、什麼時候執行、拿到的是值還是連線，並能診斷三種常見故障：循環匯入、default 匯入拿錯東西、同一個套件裝了兩份。

> **環境**：`lab/`、Node 26.11、Chromium 161、Vite 8.4.6。

## 為什麼需要這個？

早期的網頁靠 `<script>` 標籤一個一個排，所有檔案共用同一個全域空間。`utils.js` 定義了 `format`，`chart.js` 也定義了 `format`，後載入的蓋掉先載入的。誰依賴誰，只寫在標籤的先後順序裡，移動一行就可能全壞。

Node 帶來第一個普及的解法 **CommonJS**：每個檔案有自己的空間，用 `require()` 拿、用 `module.exports` 給。它假設檔案在硬碟上，讀取可以同步完成。瀏覽器的檔案在網路另一端，這個假設不成立。

2015 年，JavaScript 語言本身加入了模組，通稱 **ESM**（ECMAScript modules），也就是現在的 `import`／`export`。它從一開始就要同時滿足瀏覽器與伺服器，規則因此和 CommonJS 不同。

兩套系統至今並存。你自己的程式是 ESM，`node_modules` 裡兩種都有，包括 React：

```text
react
    import  → react/index.js
    require → react/index.js
```

這個 `index.js` 裡寫的是 `module.exports = require(…)`，標準的 CommonJS。前端專案裡大部分「奇怪的匯入錯誤」，都發生在兩套系統的接縫上。

## 先建立直覺

ESM 載入一群檔案，像替一間房子裝水電，分成三個階段：

1. **畫圖**：從入口檔開始，找出所有 `import`，把需要的檔案全部下載、解析。這時一行程式都沒執行。
2. **拉線**：把每個 `import` 接到對方的 `export`。接不上就立刻停工。
3. **通電**：從最底層的檔案開始，逐一執行。

```
main.js ──▶ board.js ──▶ domain.js
  畫圖：由上往下找            通電：由下往上執行
  ─────────────────▶        ◀─────────────────
```

CommonJS 則是邊走邊接：執行到 `require()` 那一行，才去找檔案、執行它、把結果拿回來。拿到的像一顆充好電的電池，之後和電廠無關；ESM 的 `import` 是一條電線，另一頭的狀態變了，這一頭就跟著變。

類比失準的地方：真的電線接好就能用。ESM 的線接好之後，對方如果還沒「通電」，去碰它會直接丟錯，這就是循環匯入的故事。

## 核心：四個性質，逐一驗證

以下輸出都來自 `node ch05/node.ts`。

### 一、匯入先於一切執行

```js
console.log("main 第一行");
import { a } from "./order-a.mjs";
console.log("main 第三行，a 是", a);
```

```text
執行順序：a 執行 → main 第一行 → main 第三行，a 是 1
```

`import` 寫在第二行，被匯入的檔案卻最先執行。`import` 不是一個動作，它是檔案開頭的宣告，寫在哪裡都一樣。想「先設定環境變數，再匯入某個套件」，寫在同一個檔案裡是做不到的，設定要放進另一個檔案，並且先匯入它。

### 二、結構是靜態的

`import` 的路徑必須是固定字串，只能放在最外層。限制換來的是：不用執行程式，工具就能畫出整張依賴圖。名稱打錯，在拉線階段就會被發現：

```text
名稱打錯：SyntaxError: The requested module './binding/count.mjs' does not provide an export named 'ad'
```

這個錯誤發生在任何程式執行之前。CommonJS 遇到同樣的錯，會給你 `undefined`，等到真正使用時才爆。

打包工具能刪掉沒用到的匯出（tree shaking），靠的也是這個性質，[Ch 34](./34-bundlers.md) 會用到。

### 三、匯入的是連線，不是值

兩個檔案都有一個 `count` 和一個會讓它加一的 `add`：

```text
ESM：加之前 0 → 加之後 1
CommonJS：加之前 0 → 加之後 0
```

ESM 的匯入叫**即時綁定**（live binding）：讀 `count` 就是去讀對方檔案裡的那個變數。CommonJS 的 `module.exports = { count, add }` 在那一刻把數字複製進物件，之後變數怎麼變，物件都不知道。

線只能讀：

```text
從外面改匯入的值：TypeError: Assignment to constant variable.
```

要改，就請對方匯出一個函式。這讓「誰會改這個狀態」查得到：只有宣告它的那個檔案。

### 四、同一個網址只執行一次

瀏覽器和 Node 都會記住載入過的模組。第二次匯入，拿到的是同一份：

```text
domain.js 被兩個檔案匯入，執行了 1 次
```

所以模組最外層的變數是**整個程式共用的一份**。放常數或快取很方便；放「目前使用者」就要小心，在伺服器端渲染時，同一個程序服務很多人，會把甲的資料給乙看。[Ch 31](./31-ssr-hydration-streaming.md) 會再提。

判斷「同一個」看的是完整的網址或路徑。`./domain.js` 和 `./domain.js?v=2` 會被當成兩個模組，各執行一次。

## 循環匯入：什麼時候會壞

會議室要列出預約，預約要顯示會議室名稱，兩個檔案於是互相匯入：

```js
// room.js
import { describeBooking } from "./booking.js";
export const OPEN = "08:00";
export function describeRoom(name) { return `${name}（${OPEN} 起）`; }
```

很多人以為這樣一定會壞。跑兩個版本，差別只有一行：

```js
// booking.js：函式裡才用到對方
export const describeBooking = (title, room) => `${title}＠${describeRoom(room)}`;

// booking-eager.js：多了這一行，載入時就要用
export const EARLIEST = `最早 ${OPEN}`;
```

```text
循環，用到時才讀：週會＠Taipei（08:00 起）
循環，載入時就讀：ReferenceError: Cannot access 'OPEN' before initialization
同樣兩個檔，先匯入另一個：週會＠Taipei（08:00 起），最早 08:00
```

照三個階段走一遍就清楚了：

```
入口 room-eager.js ─▶ 需要 booking-eager.js ─▶ 需要 room-eager.js（已經在處理，跳過）
通電順序：先 booking-eager.js ─▶ 讀 OPEN：線接好了，但 room-eager.js 還沒執行到那一行 ✗
```

`const` 和 `let` 在宣告那一行執行之前不能讀，這段期間叫**暫時性死區**（temporal dead zone，TDZ）。第一個版本沒事，因為 `describeRoom` 被呼叫時，所有檔案早就執行完了。

第三行最麻煩：**同樣兩個檔案，從另一邊進來就沒事**。所以這種錯會這樣出現：昨天還好好的，今天有人在別的檔案調整了匯入順序，一個無關的頁面壞了。

`function` 宣告不受影響，因為它在執行前就已經準備好。這也是循環常常潛伏很久的原因：大部分匯出是函式，直到某天有人加了一個 `const`。

### 怎麼處理

- **把共用的部分抽出來**。`OPEN` 和時間函式放進第三個檔案，兩邊都匯入它。排程板的 `shared/domain.ts` 就是這個角色。
- **只為了型別而循環的不用管**。`import type` 轉換時整行消失，執行期沒有那條線。
- **不要從 `index.ts` 匯入自己的同伴**。用一個檔案把整個資料夾重新匯出，外面用很方便；資料夾裡的檔案也從它匯入，就人人互相依賴。內部直接匯入目標檔案。

## 不打包，瀏覽器自己跑

`ch05/web/` 有一個頁面和三個模組，沒有經過任何工具。每個檔案故意延遲 200 毫秒，看請求分成幾波：

```bash
node ch05/web.ts
```

```text
直接載入：3 波（main.js → board.js → domain.js）
加上 modulepreload：1 波（main.js＋board.js＋domain.js）
畫面：Taipei 第 3 格、Tokyo 第 15 格
```

瀏覽器要下載並解析 `main.js`，才知道需要 `board.js`；下載了 `board.js`，才知道需要 `domain.js`。依賴鏈有幾層，就要來回幾趟。[Ch 2](./02-browser-rendering.md) 的預載掃描器也幫不上忙，因為網址寫在 JavaScript 裡。

`<link rel="modulepreload">` 在 HTML 裡先列出所有檔案，三個一起下載。問題是這份清單要有人維護，手寫一定會過期，所以通常由打包工具產生。這就是「瀏覽器已經支援模組了，為什麼還要打包」的主要答案：不是不能跑，是層數和檔案數會變成等待時間。

### 名字要怎麼變成網址

```js
import { toMinutes } from "domain"; // 沒有 ./
```

不是 `/`、`./`、`../` 或完整網址開頭的，叫**裸名稱**（bare specifier）。瀏覽器不知道去哪裡找，除非頁面有一份 **import map**：

```html
<script type="importmap">
  { "imports": { "domain": "/domain.js?wait=200" } }
</script>
```

拿掉它就會看到：

```text
拿掉 import map：Failed to resolve module specifier "domain". Relative references must start with either "/", "./", or "../".
```

瀏覽器不會自己去翻 `node_modules`，那是 Node 的慣例。Vite 在開發時把 `from "react"` 改寫成一串路徑，做的就是同一件事；它也順便把 CommonJS 套件轉成 ESM，否則瀏覽器看不懂 `module.exports`。

import map 適合沒有建置步驟的小專案，或多個獨立部署的前端共用同一份套件，後者見 [Ch 43](./43-monorepo-microfrontends.md)。

### 需要時才載入

`import()` 看起來像函式，回傳 Promise，可以放在任何地方：

```js
button.addEventListener("click", async () => {
  const { report } = await import("./report.js"); // 按了才下載
});
```

```text
report.js：按之前沒有下載，按之後有；今天可用 12 小時
```

這是程式切割的基礎。排程板的「使用率報表」（FE-10）人人都下載、很少人按，[Ch 35](./35-code-splitting.md) 就用這一行解決。

## 底層機制：套件名稱怎麼變成檔案

`import … from "@tanstack/react-query"` 由套件的 `package.json` 決定給你哪個檔案。打開 `node_modules/@tanstack/react-query/package.json`，重要的是這段：

```json
{
  "type": "module",
  "exports": {
    ".": {
      "import": { "types": "./build/modern/index.d.ts", "default": "./build/modern/index.js" },
      "require": { "types": "./build/modern/index.d.cts", "default": "./build/modern/index.cjs" }
    },
    "./package.json": "./package.json"
  }
}
```

（節錄，省略一個套件自己開發用的條件。）

- **`type`** 決定 `.js` 檔算哪一種：`module` 是 ESM，沒寫或 `commonjs` 是 CommonJS。副檔名 `.mjs`、`.cjs` 不受它影響。
- **`exports`** 是對外的門牌。左邊是使用者寫的路徑，右邊是實際檔案。
- 裡面的 `import`、`require`、`types` 是**條件**（condition）：誰來要、為了什麼來要，拿到的檔案可以不同。由上往下比對，**第一個符合的就用**，所以 `types` 要放前面、`default` 放最後。

條件不只這幾個，工具可以自訂。React 用它區分執行環境：

```text
    加上 react-server 條件 → react/react.react-server.js
```

同一行 `import … from "react"`，在 Server Components 的環境拿到的是另一個檔案，裡面沒有 `useState`。這是 [Ch 32](./32-server-components.md) 的基礎。

`exports` 也是一道牆。沒有列出的檔案，外面拿不到，即使它確實存在：

```text
zod/index.js：ERR_PACKAGE_PATH_NOT_EXPORTED
```

套件作者因此能改動內部檔案而不算破壞相容。你升級套件之後看到這個錯誤，通常是自己的程式抄了捷徑，伸手進去拿內部檔案。

## 失敗案例一：default 匯入拿到一個物件

很多套件原本用 ESM 撰寫，發布前由工具轉成 CommonJS，並留一個記號 `__esModule`，表示「我原本是 ESM，真正的 default 在 `exports.default`」。這個記號只是工具之間的約定，語言規格裡沒有。

`ch05/interop.ts` 造了一個這樣的套件 `old-date`，再用同一行 `import today from "old-date"` 去拿：

```text
Node，匯入端是 ES 模組：物件，鍵是 default
Vite，匯入端有標 "type": "module"：物件，鍵是 default
Vite，匯入端沒有標：函式
```

Node 不理會那個記號：CommonJS 模組的 default 一律是整個 `module.exports`。打包工具傳統上會看記號，幫你拆開。同一行程式於是有兩種結果，症狀是 `today is not a function`，而 `console.log(today)` 印出 `{ default: [Function] }`。

Vite 8 把規則統一了：**匯入的那個檔案如果明確是 ESM**（副檔名 `.mjs`，或所屬的 `package.json` 標了 `"type": "module"`），就照 Node 的規則；沒有標明的，才照記號拆開。過去開發與打包兩個階段的判斷不一致，會出現「開發時正常、打包後壞掉」。

從 Vite 7 升上來，某個舊套件突然壞了，先懷疑這裡。遷移指南提供暫時恢復舊行為的選項 `legacy.inconsistentCjsInterop`，但它是過渡用的。長久的做法是換成有提供 ESM 的版本，或在呼叫的地方明確處理兩種形狀。

自己發布套件時，記一件事就能避開大半：**只用具名匯出，不用 default**。具名的沒有這種歧義。

## 失敗案例二：同一個套件，兩份

提供兩種格式的套件，可能在同一個程式裡被載入兩次：你的程式用 `import`，某個舊的相依套件用 `require`。

```text
兩份 QueryClient 是同一個類別嗎：false；instanceof：false
兩邊的 react 是同一份嗎：true
```

兩個檔案、兩個模組、兩個長得一樣但不相等的類別。只提供純函式的套件，頂多多占一點大小。**帶有共用狀態或身分的套件就會壞**：context、註冊表、單例、`instanceof` 都對不上。

react 沒有這個問題，因為它只提供一種格式，兩邊拿到同一個檔案。它會因為另一個原因變成兩份：`node_modules` 裡裝了兩個版本。hook 依賴模組裡的一個共用變數，元件用 A 份、渲染器用 B 份，就會出現「Invalid hook call」，錯誤訊息提到的三種可能，其中一種就是它。

診斷的順序：

1. `npm ls react`，看有沒有兩個版本，是誰帶進來的。
2. 版本相同卻仍有兩份，看它的 `exports` 是否同時有 `import` 和 `require`，再找誰用了 `require`。
3. 修法依序是：升級帶進舊版的那個套件、用 `overrides` 指定版本、最後才用 Vite 的 `resolve.dedupe` 強迫合併。

## 對比與取捨

| | CommonJS | ESM |
|---|---|---|
| 何時決定依賴 | 執行到 `require()` 時 | 執行之前 |
| 拿到什麼 | `module.exports` 物件，值在匯出時已複製 | 即時綁定，唯讀 |
| 載入 | 同步 | 非同步，允許最外層 `await` |
| 名稱打錯 | `undefined`，用到才爆 | 執行前就報錯 |
| 循環 | 拿到只填了一半的物件 | 拿到線，太早讀就丟錯 |
| 刪除沒用到的程式 | 困難 | 可行 |
| 瀏覽器直接執行 | 不行 | 可以 |

新程式一律用 ESM。Node 從 22.12 起，`require()` 也能載入 ESM（前提是沒有最外層的 `await`），套件作者同時發布兩種格式的理由愈來愈少。

## 踩雷集錦

1. **以為 `import` 會照行序執行**：在兩個 `import` 之間放設定程式沒有用，所有匯入都先跑完。
2. **看到循環就全部重構**：先看有沒有在載入時讀對方的值。只在函式裡用到的循環能正常運作，排進技術債就好；載入時就讀的要立刻修。
3. **把 `import * as X` 當成修 default 的萬用解**：它拿到的是命名空間物件，在某些工具下剛好多一層 `.default`，換個工具又少一層。先印出來看形狀，再決定。
4. **從套件內部路徑匯入**：`import x from "lib/dist/internal/x.js"`，有 `exports` 的套件會直接拒絕，沒有的則在下次升級時壞掉。
5. **直接用 `file://` 打開含有模組的 HTML**：模組要遵守跨來源規則，從檔案系統打開會被擋，畫面一片空白。要有一個伺服器，例如 `node server/api.ts --public ch05/web`。
6. **型別忘了加 `type`**：`import { Booking } from "./domain.ts"` 只拿型別，執行期卻可能留下一條真的匯入，甚至形成循環。本課的設定會直接報錯，理由在 [Ch 11](./11-tsconfig.md)。

## 進階：再往深一層

### 最外層的 `await`

ESM 可以在函式外面寫 `await`，本課的實驗腳本到處都是。它的影響範圍比看起來大：匯入它的檔案，都要等它完成才能執行。在 `config.js` 的最外層抓一次設定，整個程式的啟動就卡在那個請求上，請求失敗則整張圖都載不起來。

腳本和測試可以放心用。產品程式裡，把它換成一個回傳 Promise 的函式，讓呼叫的人決定要不要等。

### 為什麼 CommonJS 循環不會報錯，卻更難查

CommonJS 遇到循環時，會把對方「目前為止填好的 `exports`」交給你，可能是空物件。沒有錯誤，只有一個 `undefined` 在某處等著。ESM 的 TDZ 錯誤看起來比較兇，其實指得更準：變數名稱與檔案都告訴你了。

讀到 ESM 的 `Cannot access 'X' before initialization`，先去找匯出 X 的檔案，再沿著它的匯入走，看看能不能繞回來。

### 打包之後，模組還在嗎

打包工具通常會把多個模組接成一個檔案，模組之間的界線消失，變數改名以免衝突，執行順序則照著原本的規則排好。即時綁定變成直接讀同一個變數。TDZ 錯誤也因此可能只在打包後出現，或只在開發時出現，取決於切成幾個檔案、從哪裡進入。[Ch 34](./34-bundlers.md) 會打開產物來看。

## 動手練習

1. **修好循環**。修改 `ch05/cycle/` 的兩個 `-eager` 檔，讓從哪一邊匯入都能執行，而且兩個檔案不再互相匯入。

   <details>
   <summary>參考解答</summary>

   新增 `hours.js`，只放 `export const OPEN = "08:00";`，兩邊都從它匯入。這還不夠：`room-eager.js` 仍然匯入 `describeBooking`，`booking-eager.js` 仍然匯入 `describeRoom`，循環還在，只是不再於載入時讀取。要完全拆開，把 `sample()` 搬到第三個檔案，由它同時匯入兩邊。通則是讓依賴只往一個方向走：底層資料 ← 單一概念 ← 組合。

   </details>

2. **讓工具找循環**。執行 `npx oxlint -D import/no-cycle ch05/cycle`，再對 `app/src` 執行一次。前者會列出幾個檔案？為什麼連「不會壞」的那一組也被列出來？

   <details>
   <summary>參考解答</summary>

   四個檔案全部列出，`app/src` 則沒有任何一條 `no-cycle`（會看到其他規則的訊息，那是排程板的已知問題）。這條規則只看依賴圖，不分析何時讀取。它偏嚴格是合理的：現在不會壞的循環，別人加一行就會壞。

   </details>

3. **讀一份 `exports`**。打開 `node_modules/react-router/package.json`，找出開發時和上線時各拿到哪個檔案，由誰決定。

   <details>
   <summary>參考解答</summary>

   最外層先是 `types`，接著是 `react-server` 和 `module-sync` 等條件，裡面再分 `development` 與 `default`。開發伺服器帶著 `development` 條件，拿到 `dist/development/index.js`；沒有帶的拿到 `dist/production/index.js`。決定的是**來要檔案的工具**，套件只是列出選項。用 `node --conditions=development` 可以自己試。

   </details>

## 本章重點整理

- ESM 先畫出整張圖、接好線，再由底層往上執行；一個模組只執行一次。
- 匯入是唯讀的即時連線；CommonJS 拿到的是匯出當時的值。
- 循環本身不會壞，在載入時讀取還沒執行的 `const` 才會壞，而且和從哪裡進入有關。
- 瀏覽器能直接跑模組，但依賴有幾層就要來回幾趟。
- `exports` 依條件決定你拿到哪個檔案；default 匯入的歧義與雙份套件都是從這裡長出來的。

## 自我檢核

- [ ] 能說明 `import` 寫在第二行，為什麼仍然最先執行
- [ ] 看到 `Cannot access 'X' before initialization`，知道先畫哪幾個檔案的依賴
- [ ] 能解釋 import map 解決什麼、`modulepreload` 解決什麼
- [ ] 拿到一份 `package.json`，能說出 `import` 與 `require` 各會得到哪個檔案
- [ ] 遇到「Invalid hook call」時，知道怎麼確認是不是有兩份 React

## 延伸閱讀

- **[ES modules: A cartoon deep-dive](https://hacks.mozilla.org/2018/03/es-modules-a-cartoon-deep-dive/)** — Lin Clark（Mozilla Hacks，2018）
  - **讀哪裡**：「How ES modules work」一節，談建構、實例化、求值三個階段；結尾的支援現況已過時
  - **學到什麼**：本章三個階段的完整圖解，包括即時綁定在記憶體裡的樣子
  - **前提知識**：讀完本章
- **[JavaScript modules](https://v8.dev/features/modules)** — V8 團隊
  - **讀哪裡**：「Browser-specific differences between modules and classic scripts」與「Performance recommendations」
  - **學到什麼**：為什麼做瀏覽器引擎的人也建議繼續打包
  - **前提知識**：讀完本章與 Ch 2
- **[Node.js 文件：Packages](https://nodejs.org/api/packages.html)**
  - **讀哪裡**：「Conditional exports」與「Community Conditions Definitions」
  - **學到什麼**：條件的比對順序與每個內建條件的正式定義
  - **前提知識**：看過至少一份真實的 `exports`
- **[Bundling CJS](https://rolldown.rs/in-depth/bundling-cjs)** — Rolldown 文件
  - **讀哪裡**：「Ambiguous default import from CJS modules」，含對套件作者的建議
  - **學到什麼**：Vite 8 判斷 default 的完整規則與理由
  - **前提知識**：讀完本章的失敗案例一

平台與語言的部分到這裡告一段落。接下來的練習把它們全部用上：不用任何框架，只靠 DOM、事件、模組和 `fetch`，把排程板的唯讀版做出來。做完你會很清楚 React 到底替你省了什麼。

→ [練習 A — 不用框架的排程板](./practice-a-vanilla-board.md)

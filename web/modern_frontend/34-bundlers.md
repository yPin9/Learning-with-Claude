# Ch 34 — 打包原理與建置工具

> **目標**：說得出打包工具從入口檔到輸出檔做了哪幾步、開發與上線為什麼用兩種策略，並能判斷「開發時好好的，打包後壞掉」「存檔後 state 不見」「錯誤指到奇怪的行號」各出在哪一步。

> **環境**：`lab/`、Vite 8.4.6（內含 Rolldown 1.6.0）、React 19.3.1、Node 26.11、Chromium 161。webpack、Turbopack、Rspack 沒有安裝，提到時依官方文件（查證日 2026-12-29），未實測。重跑本章輸出：`bash ch34/run.sh`，約 17 秒。

## 為什麼需要這個？

[Ch 5](./05-modules.md) 讓瀏覽器直接跑三個 ES 模組，不經過任何工具，畫面正常。那為什麼還要一個工具把它們包起來？

因為三個檔案的頁面不是真正的產品。排程板自己寫的程式有二十個檔案左右，加上 React 和 zod，一共 51 個模組。直接送出去會遇到三件事：

1. **等待變成一層一層的**。瀏覽器下載完一個檔案，才知道它還需要哪些檔案。
2. **要下載的東西變多**。沒用到的函式也跟著送，每個檔案又各自壓縮，省不到重複的部分。
3. **有些檔案瀏覽器根本看不懂**。TypeScript、JSX，還有只提供 CommonJS 的套件，React 就是其中之一。

第三點一定要有工具處理，既然如此，前兩點順便一起做。這個工具叫**打包工具**（bundler）。

多數人只在它出錯時才認識它，而它的錯誤訊息常常指向一個你沒寫過的檔案。這一章自己寫一個約 200 行的，寫完之後，那些訊息就讀得懂了。

## 先建立直覺

六個人各有一間小辦公室，現在要搬進同一層樓。

- **隔間**：每個人一格，門口留分機號碼。要找誰就打分機。大家的東西互不干擾，但每次聯絡都多一道手續，隔板也佔地方。
- **打通**：拆掉隔板，大家坐在同一個空間，直接講話。問題是有兩個人都叫「小陳」，其中一個得改稱呼，而且**所有提到這個人的地方都要跟著改**。

```
 原本                    隔間（包函式）             打通（攤平）
┌────┐ ┌────┐          ┌──────────────┐        ┌──────────────┐
│小陳│ │小陳│   ──▶     │[小陳]│[小陳]│  或     │ 小陳1  小陳2  │
└────┘ └────┘          │ 分機1  分機2  │        │   直接講話    │
各自一個檔案             └──────────────┘        └──────────────┘
```

早期的打包工具用隔間，現在的盡量打通。搬家時還有兩件事可以順便做：沒有人會找的人不必搬過來，以及留一張座位表，記下每個人原本在哪一間。前者叫 tree shaking，後者叫 source map。

類比失準的地方：人搬了家還是同一個人。程式搬過去會被改名、拆開，甚至直接併進呼叫它的那一行。所以座位表是必需品，少了它，出事時你認不出誰是誰。

## 核心：自己寫一個

`ch34/page/` 是一個六個檔案的小頁面，列出三間會議室今天幾點有空：

```
main.ts ──▶ board.ts ──▶ dom.ts
   │            ├──────▶ picked.ts   （會變動的計數）
   │            ├──────▶ hours.ts    （時間格式，也有一個叫 label 的函式）
   └──▶ rooms.ts ◀──────┘
            └──────────▶ hours.ts
```

### 第一步：把圖走完

打包的第一步是從入口檔開始，找出所有依賴。`ch34/mini/graph.ts` 的骨幹：

```ts
export function graph(root: string, entry: string): Module[] {
  const order: Module[] = [], seen = new Set<string>();
  const visit = (id: string): void => {
    if (seen.has(id)) return;
    seen.add(id);
    // …檢查檔案存在
    const m = read(id, fs.readFileSync(file, "utf8"));
    m.deps.forEach(visit); // 先把依賴全部處理完
    order.push(m);         // 才輪到自己
  };
  visit(entry);
  return order;
}
```

先走依賴、最後才放自己，得到的順序剛好就是 ES 模組規定的執行順序：底層先，入口最後。這叫後序走訪。`seen` 同時處理了兩件事：同一個模組只收一次，循環匯入不會走不完。

`read()` 做的是「讀懂一個檔案」。它不能用正規表示式找 `import`，因為註解和字串裡也可能出現這個字。所以先解析成**語法樹**（把程式碼拆成有結構的節點，例如「這是一個函式呼叫，被呼叫的是這個名字」），再記下兩件事：

- 匯入了誰的哪個名字、匯出了什麼。
- 每一個不是區域變數的名字，**出現在第幾個字元**。

第二件是之後能改寫的關鍵。解析器借用 Vite 附的 `parseSync`，這是 Rust 寫的 Oxc，自己寫一個要幾千行。

### 第二步之一：每個模組包一層函式

`wrap()` 的輸出（節錄，為了好讀略去空白行）：

```js
const modules = {
"picked.ts"(exports) {
  Object.defineProperty(exports, "count", { get: () => count });
  Object.defineProperty(exports, "pick", { get: () => pick });
let count = 0;
function pick() { count += 1; }
},
"board.ts"(exports) {
  Object.defineProperty(exports, "render", { get: () => render });
  const $2 = load("picked.ts");
  // …
function render() {
  document.querySelector("#count").textContent = `想訂 ${$2.count} 間`;
  (0, $0.items)("#list", $3.ROOMS.map(label), () => { (0, $2.pick)(); render(); });
}
},
};
```

加上一個七行的 `load(id)`：第一次要某個模組時執行它，之後都給同一份。

有兩處寫法看起來很怪，都有理由：

**`count` 變成 `$2.count`，而且用 getter 匯出**。Ch 5 說 ESM 的匯入是即時綁定，對方改了，這邊讀到的就是新值。如果寫成 `const { count } = load("picked.ts")`，拿到的是當下的 0，點幾次畫面都是「想訂 0 間」。每次用到都回去問，才守得住語意。

**`(0, $2.pick)()`**。直接寫 `$2.pick()` 會讓函式裡的 `this` 變成 `$2`，原本的 `pick()` 沒有這個效果。`(0, x)` 先取出函式再呼叫，`this` 就回到 `undefined`。你在正式網站的堆疊裡看到這種寫法，它是打包工具為了不改變行為留下的。

### 第二步之二：攤平到同一層

`hoist()` 不包函式，把六個檔案的內容接在一起。省掉隔板與分機，跨模組的呼叫變成普通的呼叫。這叫 **scope hoisting**，webpack 的文件稱為 module concatenation。

直接接會怎樣？試一次：

```text
拿掉 import、export 直接接起來：SyntaxError: Identifier 'label' has already been declared
```

`hours.ts` 和 `board.ts` 都有一個 `label`，在各自的檔案裡互不相干，放到同一層就撞了。所以要改名，並且沿著第一步記下的位置，把每個用到的地方一起換掉：

```js
function label$1(minutes) { /* hours.ts 的 */ }
function label$2(room) { return `${room.name}：${label$1(room.free)} 起有空`; }
```

原始檔裡寫的是 `clock(room.free)`，因為匯入時改了名：`import { label as clock }`。攤平之後別名沒有意義，直接用最後的名字。

改名還有一個不容易想到的陷阱。`ch34/trap/` 只有兩個檔案，參數剛好也叫 `label`：

```ts
import { label as clock } from "./clock.ts";
export const show = (label: string): string => `${label}：${clock(9)} 起有空`;
```

```text
改名時沒看函式裡的名字：TypeError: label is not a function
const show = (label        )         => `${label}：${label(9)} 起有空`;
避開之後：Taipei：09:00 起有空
const show = (label        )         => `${label}：${label$1(9)} 起有空`;
```

（中間的空白是剝掉型別留下的。）

整個輸出只有一個 `label`，看起來沒有衝突，但 `clock` 換回 `label` 之後，被函式自己的參數遮住了。所以挑新名字時，要避開**所有檔案的所有函式裡**宣告過的名字，以及 `document` 這類全域名稱。

這就是為什麼 scope hoisting 需要完整的語意分析，也是它只適用於 ESM 的原因：匯入匯出是靜態的，才能在打包時確定每個名字是誰。

### 結果：五種送法比一比

同一個頁面，每個程式檔固定延遲 100 毫秒：

```text
不打包：6 個檔、3 波，1998 bytes，gzip 1451
包函式：1 個檔、1 波，2803 bytes，gzip 1165
攤平：1 個檔、1 波，1682 bytes，gzip 871
Rolldown，不壓縮：1 個檔、1 波，1207 bytes，gzip 672
Rolldown，壓縮：1 個檔、1 波，804 bytes，gzip 534
```

「波」是前一批下載完才知道要下載的那一批。逐行看：

- **3 波變 1 波**，兩種打包法都有。這通常是影響最大的一項，網路來回一次可能就是一、兩百毫秒。
- **包函式的原始大小反而變大**，那是隔板的成本。可是 gzip 之後仍比不打包小，因為六個檔案一起壓縮，重複的字只算一次。
- **攤平比包函式小**，理由前面說過。
- **Rolldown 又更小**。它少送了一個函式：

```text
沒有人用的 weekday()：攤平版還在，Rolldown 版不見了
```

`hours.ts` 匯出的 `weekday()` 沒有人匯入。迷你版看不出能不能刪，全部照搬。Rolldown 確認刪掉不會改變行為，才拿掉。「怎麼確認」有很多條件，[Ch 35](./35-code-splitting.md) 專門處理。

最後一行是**壓縮**（minify）：去掉空白與註解、把名字縮成一個字母、把只用一次的函式直接併進呼叫的地方。

大小只是附帶的，更重要的是這一項：

```text
通過  五種送法的行為相同：沒有「Osaka」這間，最早的空檔是 08:00
```

腳本在每一版上點兩間會議室、再按一次會出錯的按鈕，比較畫面和錯誤訊息。打包工具的第一條規矩是不改變行為，小才排第二。

### 循環匯入不會因為打包而消失

拿 Ch 5 會壞的那組循環給迷你版：

```text
  從 room-eager.js 進來：ReferenceError: Cannot access 'OPEN' before initialization
  從 booking-eager.js 進來：週會＠Taipei（08:00 起），最早 08:00
```

和瀏覽器直接跑的結果相同，包函式的版本也一樣。打包只是把執行順序固定在一個檔案裡，順序錯了照樣錯。

## source map：留一張座位表

使用者在正式版按了「查 Osaka」，錯誤發生在哪裡？

```text
  不打包：rooms.ts 第 13 行
  包函式：bundle.js 第 54 行第 20 欄 → rooms.ts 第 13 行
  攤平：bundle.js 第 38 行第 20 欄 → rooms.ts 第 13 行
  Rolldown，不壓縮：index-….js 第 34 行第 19 欄 → rooms.ts 第 13 行
  Rolldown，壓縮：index-….js 第 1 行第 659 欄 → rooms.ts 第 13 行
```

箭頭左邊是瀏覽器回報的位置，右邊是查 source map 得到的。最後一列最能說明它的用處：壓縮之後整個程式只有一行，沒有對照表，「第 1 行第 659 欄」等於什麼都沒說。

source map 是一個 JSON 檔，`sources` 列出原始檔，`mappings` 是一長串字元，記著「輸出的這個位置，來自第幾個檔案的第幾行第幾欄」。為了省空間，每一筆只存和上一筆的差，再編成字母。迷你版的 `join()` 只記到行，二十行就寫完；Rolldown 記到每個名字，所以壓縮成一行也對得回來。怎麼解碼、怎麼用它還原使用者的錯誤，在 [Ch 42](./42-error-monitoring.md)。

有兩點要先知道。它**不影響執行**，瀏覽器通常在打開開發者工具時才下載。它也**包含完整的原始碼**，放到公開網址上，等於公開程式碼，該不該放見 [Ch 41](./41-frontend-security.md)。

## 底層機制：開發和上線是兩種策略

打包把等待的時間從使用者身上搬到建置階段。可是開發時，使用者就是你自己，而且你每分鐘都在改檔案。每次存檔都重新打包整個專案，專案愈大就等愈久。

Vite 的答案是：**開發時不打包自己的程式**。

```
開發：先開伺服器，瀏覽器要什麼才轉換什麼
  瀏覽器 ── GET /src/Board.tsx ──▶ Vite ─ 轉換這一個檔 ─▶ 回傳
         ── GET react ───────────▶ 已經預先打包好的一個檔

上線：先把全部處理完，才有東西可以送
  入口 ─▶ 走完整張圖 ─▶ 攤平、刪除、壓縮 ─▶ assets/index-雜湊.js
```

```text
排程板，開發時：30 個請求（開發工具 3、自己的檔案 20、預先打包的套件 7）
排程板，打包後：1 個 .js，由 51 個模組攤平而成，其中 10 個仍包在函式裡
```

這兩行可以讀出好幾件事。

**自己的檔案一個一個送，套件則預先打包**。Vite 第一次啟動時，把 `node_modules` 裡用到的套件各打包成少數幾個檔案，存在 `node_modules/.vite`。理由有兩個：zod 有幾十個內部檔案，逐一送會多出幾十個請求；React 只有 CommonJS，瀏覽器看不懂，要先轉成 ESM。套件不常變，做一次就能用很久。

**等有人要才轉換**。用一個只記錄的外掛觀察：

```text
開發伺服器啟動後，轉換過 0 個檔
瀏覽器要了 board.ts：transform board.ts（client）
伺服器端也要同一個檔：transform board.ts（client）、transform board.ts（ssr）
```

啟動時間因此和專案大小無關。代價是第一次打開某個頁面時，要等它的檔案逐一轉換；檔案上千個時，請求數本身就會變慢。Vite 團隊正在試驗連開發時也打包的模式（Full Bundle Mode），寫作時仍是實驗功能。

第三行的 `ssr` 是**環境**（environment）。同一個檔案要給瀏覽器用，也可能給伺服器用，兩邊能用的功能和解析條件不同，所以各有一張模組圖、各轉換一次。[Ch 31](./31-ssr-hydration-streaming.md) 與 [Ch 32](./32-server-components.md) 就靠這個。這套 Environment API 的文件仍標示為候選版（release candidate），主要給框架作者用；你寫外掛時會用到的，是 `this.environment.name`。

**10 個模組攤不平**。它們是 React 相關的五個進入點（含排程用的 scheduler），各有一個轉手檔和一個內容檔，都是 CommonJS。`module.exports` 可以在執行到一半時才決定匯出什麼，打包工具沒辦法事先確定，只好保留隔間。所以「套件有沒有提供 ESM」直接影響你能省多少。

### Vite 8 換掉了什麼

Vite 7 以前，開發用 esbuild 轉換、上線用 Rollup 打包，是兩套程式。大部分時候結果一致，不一致時就是最難查的那種錯：開發時正常，上線才壞。Vite 8 把兩邊都換成 **Rolldown**（以 Rust 寫成，沿用 Rollup 的外掛介面），解析、轉換與壓縮用 **Oxc**，CSS 用 Lightning CSS。

兩邊用同一套工具，落差變小，但沒有消失。開發時不壓縮、不攤平、不刪程式，React 也是開發版。上線前還是要拿打包後的結果測一輪，本課的 lab 幾乎都這樣做。

## 熱更新：為什麼 state 還在

[Ch 0](./00-environment-setup.md) 看過改一個元件、存檔，搜尋框裡的字沒有消失。這是兩層機制合作的結果。

**第一層是 Vite 的熱更新（HMR）**，它只懂模組。檔案變了，Vite 沿著依賴圖**往上**找，看誰願意接受這次更新：

```
main.tsx            沒有人接 → 整頁重新載入
   ▲
App.tsx             ✓ 接受（React 外掛幫它加的）
   ▲        ▲
Search.tsx  hours.ts   hours.ts 自己沒說要接受，往上問 App.tsx
   ✓
```

願意接受的檔案叫**邊界**。瀏覽器重新載入邊界（以及改動的檔案），其餘原封不動。

**第二層是 React 的 Fast Refresh**，它懂元件。外掛在每個元件檔案後面加上登記用的程式。直接看 Vite 送給瀏覽器的 `Search.tsx`（節錄）：

```js
var _s = $RefreshSig$();
export function Search() {
  _s();
  const [text, setText] = useState("");
  // …
}
_s(Search, "+zH42OsD845+Komn7BY7yZxfezs="); // 這個元件用了哪些 hook 的簽章
$RefreshReg$(_c, "Search");                 // 登記：這個檔案的 Search
```

新版的 `Search` 是另一個函式。照 [Ch 13](./13-mini-react-reconciliation.md) 的規則，元件不同就該拆掉重建，state 會消失。有了登記，React 知道兩個函式是「同一個元件的新舊版」，於是沿用原本的 state，換上新的函式再渲染。

簽章用來判斷能不能沿用。[Ch 14](./14-mini-react-hooks.md) 說 hook 是照順序存放的，順序變了，舊的 state 就對不上新的 hook。

`ch34/dev.ts` 先在搜尋框打 `Tai`、備註打「投影」，再改七種檔案：

```text
改元件的文字（Search.tsx）
  重新要了 Search.tsx；搜尋「Tai」、備註「投影」；effect 重跑了
元件多用一個 hook（Search.tsx）
  重新要了 Search.tsx；搜尋「」、備註「投影」；effect 重跑了
改被匯入的常數（hours.ts）
  重新要了 App.tsx、hours.ts；搜尋「Tai」、備註「投影」
元件和函式混放（Note.tsx）
  重新要了 Note.tsx、App.tsx；搜尋「Tai」、備註「投影」
  [vite] invalidate /src/Note.tsx: Could not Fast Refresh ("limit" export is incompatible)
最上層的元件檔多匯出一個常數（App.tsx）
  整頁重新載入，state 全部歸零
  [vite] invalidate /src/App.tsx: Could not Fast Refresh (export "TITLE" added)
沒有 React 的模組（ticker.ts）
  重新要了 ticker.ts；搜尋「Tai」、備註「投影」；計時接著走：「已經開 2 秒」
入口檔（main.tsx）
  整頁重新載入，state 全部歸零
```

第二項只有 `Search` 歸零，隔壁的備註還在。第四、五項是同一個原因的兩種後果：檔案除了元件還匯出別的東西，而那個東西和上一版不同，用到它的人也要更新，於是退回上一層。上一層有人接，只是多載入一個檔案；一路退到入口檔都沒有人接，就整頁重新載入。

「不同」是用 `!==` 比的（看外掛的原始碼可以確認）。匯出沒改過的字串或數字不要緊；函式、物件、陣列在檔案重新執行時都是新的一份，每次存檔都算不同。

所以「元件檔案只匯出元件」這條慣例，換來的是開發時的手感。排程板的 `Row.tsx` 同時匯出陣列 `SLOTS`，就屬於第四項。這不影響正式版，不必為此翻修舊程式，知道 state 為什麼不見就好。

`ticker.ts` 示範沒有框架幫忙時要做的事：

```ts
let seconds: number = import.meta.hot?.data.seconds ?? 0;
const timer = setInterval(() => { /* … */ }, 1000);

if (import.meta.hot) {
  import.meta.hot.accept();                       // 我自己接
  import.meta.hot.dispose((data) => {             // 舊版離開前
    data.seconds = seconds;                       // 把值交給新版
    clearInterval(timer);                         // 收掉副作用
  });
}
```

忘記 `clearInterval`，每存一次檔就多一個計時器。這和 effect 的清理是同一件事。打包時 `import.meta.hot` 會變成 `undefined`，整段被刪掉。

## 外掛：三個鉤子

Vite 的大部分功能都是外掛做的，包括支援 React。每個模組會經過三個鉤子：

```text
打包時，board.ts 經過的鉤子：
  resolveId ./board.ts
  load board.ts
  transform board.ts（client）
  generateBundle 1 個檔
```

| 鉤子 | 問題 | 可以做什麼 |
|---|---|---|
| `resolveId` | 這個名字指到哪裡？ | 別名、虛擬模組 |
| `load` | 它的內容是什麼？ | 現場產生程式碼 |
| `transform` | 要改寫嗎？ | 編譯 JSX、拿掉除錯碼 |

前兩個是「第一個給出答案的外掛算數」，`transform` 則是每個外掛依序處理。

### 把建置版本塞進程式

使用者回報問題時，你想知道對方載入的是哪一版。用前兩個鉤子做一個**虛擬模組**，也就是硬碟上不存在、由外掛現場產生的模組：

```ts
export function buildInfo(version: string): Plugin {
  const id = "virtual:build", inside = `\0${id}`; // \0 開頭是慣例，告訴其他外掛「這不是硬碟上的檔案」
  return {
    name: "build-info",
    resolveId: { filter: { id: /^virtual:build$/ }, handler: () => inside },
    load: { filter: { id: /^\0virtual:build$/ }, handler: () => `export const version = ${JSON.stringify(version)};` },
  };
}
```

程式裡就能寫 `import { version } from "virtual:build"`。`filter` 讓 Rolldown 在 Rust 那邊先篩選，符合的才叫 JavaScript，少了很多來回。

它能用，但有一個代價，要打包兩次才看得出來：

```text
版本寫進程式：v1 assets/index-BaLz8Nza.js，v2 assets/index-6VGBzhXo.js
版本寫進 HTML：v1 assets/index-B_FttTMG.js，v2 assets/index-B_FttTMG.js
```

檔名裡的雜湊由內容算出。版本號寫進程式，等於每次部署都換檔名，就算其他程式一個字都沒改，使用者也要重新下載整包。改成寫進 HTML 的 `<meta name="build">`，程式要用時再去讀，程式檔就不受影響。HTML 本來就每次重新抓，放在那裡沒有損失。把建置時間寫進程式是同一種錯，而且更常見。

### 改寫之後，座位表也要更新

`transform` 改了內容，行號就可能移動。在 `rooms.ts` 前面多塞一行註解，回傳時什麼都沒附：

```text
外掛動了 rooms.ts，錯誤翻回第幾行？不動 13、多塞一行又沒附對照 5、塞在同一行 13
打包時的警告：[SOURCEMAP_BROKEN] Sourcemap is likely to be incorrect
```

程式照常運作，錯誤卻被翻到第 5 行，一個不相干的地方。**錯的對照比沒有對照更糟**，它會讓人去查錯的檔案。

外掛要嘛附上對照（常用 `magic-string` 這個套件產生），要嘛保證位置沒動，回傳 `map: null`。本章的 `dropProbe()` 選第二種，把量測用的 `probe("Board");` 換成等長的空白。

## 對比與取捨

| | Vite 8（Rolldown） | webpack 5 | Rspack | Turbopack |
|---|---|---|---|---|
| 開發時 | 自己的檔案不打包，逐檔轉換 | 先打包再送 | 先打包再送，可開延遲編譯 | 打包，但只打包被要到的 |
| 外掛 | Rollup 介面 | 自己的介面，歷史最久 | 相容大多數 webpack 外掛與 loader | 不支援 webpack 外掛，支援部分 loader |
| 能不能單獨用 | 可以 | 可以 | 可以，常透過 Rsbuild | 隨 Next.js 提供，是它的預設 |
| 適合 | 新的 SPA、各種框架 | 已經在用、設定很多的專案 | 想留住 webpack 設定又嫌慢 | 用 Next.js 的專案 |

只有第一欄是本課跑過的，其餘依各自的官方文件。各家網站都有「快幾倍」的數字，條件由自己訂，本課不引用。要比就拿自己的專案，量兩件事：改一個常用檔案到畫面更新要多久，以及 CI 上完整建置要多久。

選擇時，看外掛通常比看速度有用。換打包工具最花時間的，是那些只有舊工具才有的外掛，還有公司裡某個人五年前寫的 loader。先列出 `vite.config` 或 `webpack.config` 裡的每一個外掛，逐一問「換過去之後誰負責這件事」，答不出來的就是遷移的成本。

「不打包」也是一個選項。小頁面、內部工具，用原生模組加上 import map 就能跑。界線在第三波請求和第一個 CommonJS 套件出現的時候。

## 踩雷集錦

1. **「有 HTTP/2 就不用打包了」**：HTTP/2 讓多個請求同時走一條連線，解決不了「下載完才知道還要什麼」。瀏覽器和伺服器通常也有同時上百個串流的限制，每個請求還有固定的處理成本。
2. **只在開發伺服器上測試**：沒有壓縮、沒有攤平、React 是開發版、檔案逐一載入。依賴函式名稱的程式（例如 `Component.name === "Board"`）開發時正常，壓縮後名字變成一個字母就壞了。
3. **把建置時間或亂數寫進程式**：每次部署都讓全部快取失效。版本放進 HTML，或獨立的小檔案。
4. **看到 `SOURCEMAP_BROKEN` 警告就關掉它**：它說的是「之後的錯誤回報會指錯地方」。找出是哪個外掛，更新或換掉。
5. **存檔後 state 不見，以為是程式的錯**：先看主控台有沒有 `Could not Fast Refresh`。反過來也要小心，熱更新保住的 state 可能是舊程式算出來的，遇到說不通的現象先重新整理。
6. **以為 effect 的空依賴代表只跑一次**：Fast Refresh 每次更新都會重跑那個元件的 effect，不管依賴有沒有變。實驗裡只改了文字，「開始訂閱」就又印了一次。清理寫得不完整，開發時會先看到重複的訂閱。

## 進階：再往深一層

### 為什麼不自動把所有東西都攤平

除了 CommonJS，還有幾種情況要保留邊界。webpack 的文件列了一張清單：用到 `eval()`、被多個輸出檔共用、由 `import()` 載入的，都要另起一組。

最後一種和切割有關。模組分到兩個檔案之後，執行順序由「哪個檔案先載入」決定，和原本的規則可能不同。平常感覺不到，除非某個模組依賴「別人已經先執行過」，例如補上瀏覽器缺少功能的程式。Rolldown 有 `strictExecutionOrder` 選項可以強制照原順序，文件註明代價是模組要重新包上函式、輸出變大。看到「切割之後才壞」，先懷疑有沒有這種隱藏的先後關係。

### 審查一份建置設定

拿到別人的 `vite.config.ts`，依序看：

1. **外掛清單**：哪些有 `transform`？它們都會碰到原始碼，等於和你的程式有同樣的權限，供應鏈的問題見 [Ch 41](./41-frontend-security.md)。
2. **`define` 和環境變數**：這些值會直接寫進送給瀏覽器的檔案。Vite 只放行 `VITE_` 開頭的，正是為了避免金鑰外流；有人改了這個前綴，要問為什麼。
3. **`build.sourcemap`**：`true` 會產生檔案並在程式末端留下連結；`"hidden"` 產生檔案但不留連結，適合只上傳給錯誤監測服務。
4. **只在一邊生效的設定**：`apply: "build"`、`if (command === "serve")` 這類條件，每一個都是開發與上線之間的落差。
5. **沒有人說得出用途的設定**：先刪掉再打包一次，比較輸出有沒有變。

### 迷你版沒做的事

讀完可以對照真的工具多做了什麼：`node_modules` 的套件解析、default 與 `*` 匯入、`import()` 與切割、刪除沒用到的程式、CSS 與圖片、`var` 的提升規則、增量建置。遇到不支援的語法，迷你版會直接丟錯，不會安靜地產生錯的輸出。這是寫這類工具的基本禮貌。

## 動手練習

1. **弄壞即時綁定**。在 `ch34/mini/emit.ts` 的 `wrap()` 裡，把 `get: () => ${n}` 改成 `value: ${n}`，執行 `node ch34/compare.ts`。先預測會看到什麼。接著把那一行移到模組內容之後，再跑一次。

   <details>
   <summary>參考解答</summary>

   第一次整個頁面起不來：匯出的那一行在 `let count = 0` 之前執行，讀到的是暫時性死區。getter 沒事，是因為它等到有人要才讀。

   移到後面之後頁面能開，但「五種送法的行為相同」變成失敗：點了兩間，畫面仍是「想訂 0 間」，因為匯出的是當時的值。這就是早期把 ESM 轉成 CommonJS 時常見的錯。做完記得還原。

   </details>

2. **為什麼不敢刪**。迷你版的攤平輸出裡，`weekday()` 沒有人用。如果要加上刪除功能，規則「沒有人引用的頂層宣告就刪掉」安全嗎？想想 `const two = …` 和 `const started = register("board")` 的差別。

   <details>
   <summary>參考解答</summary>

   不安全。函式宣告和箭頭函式，刪掉不會少做任何事；`register("board")` 在載入時就執行了，就算 `started` 沒有人用，刪掉它就少了一次登記。工具要能判斷右邊的運算式有沒有副作用，判斷不了就得保留。這正是下一章「什麼會擋住 tree shaking」的起點。

   </details>

3. **讓 `Note.tsx` 更新得乾淨**。把 `limit` 搬到自己的檔案，再跑 `node ch34/dev.ts`，看「元件和函式混放」那一項變成什麼。

   <details>
   <summary>參考解答</summary>

   新增 `ch34/hot/src/limit.ts`，`App.tsx` 改從那裡匯入。輸出變成只「重新要了 Note.tsx」，`invalidate` 那行消失。同樣的整理用在 `App.tsx` 才會有感：它的上一層是入口檔，退回去就是整頁重新載入。

   </details>

## 本章重點整理

- 打包分兩步：從入口走完依賴圖，再把模組寫進少數幾個檔案。順序和行為都要和原本相同。
- 包函式保留每個模組的邊界；攤平省掉邊界，代價是要重新命名，而且只對 ESM 有效。
- 打包省下的主要是一層一層的等待，其次才是大小。
- Vite 開發時逐檔轉換、上線時打包。Vite 8 兩邊用同一套工具，落差變小但還在。
- 熱更新沿依賴圖往上找願意接受的邊界；Fast Refresh 用登記和 hook 簽章決定 state 能不能留。
- 檔名由內容決定，放進程式裡的每個會變的值，都會讓快取失效。

## 自我檢核

- [ ] 能說明為什麼 `count` 打包後變成 `$2.count`，而不是一個區域變數
- [ ] 看到 `label$1`、`(0, x.y)()` 這種輸出，說得出它們的來由
- [ ] 能解釋 React 為什麼攤不平，你自己的程式卻可以
- [ ] 存檔後 state 消失時，知道去哪裡看原因，並說得出兩種可能
- [ ] 能指出 `resolveId`、`load`、`transform` 各在回答什麼問題
- [ ] 知道外掛改了程式碼卻沒處理 source map 會有什麼後果

## 延伸閱讀

- **[Why do we still need bundlers?](https://rolldown.rs/in-depth/why-bundlers)** — Rolldown 文件
  - **讀哪裡**：整篇，約五分鐘；「Trade-offs in caching strategy」是下一章的預告
  - **學到什麼**：本章三個理由的完整論證，包括 HTTP/2 為什麼不夠。作者就是做打包工具的人，立場要考慮進去
  - **前提知識**：讀完本章
- **[Plugin API](https://vite.dev/guide/api-plugin)** — Vite 文件
  - **讀哪裡**：「Simple Examples」與「Rolldown Hooks」；其餘等真的要寫外掛時再查
  - **學到什麼**：開發伺服器會呼叫哪些鉤子、哪些不會，這是「只在打包時生效」的外掛常見的原因
  - **前提知識**：讀完本章的外掛一節
- **[HMR API](https://vite.dev/guide/api-hmr)** — Vite 文件
  - **讀哪裡**：從 `hot.accept(cb)` 到 `hot.data`
  - **學到什麼**：邊界的正式定義，以及 `dispose` 和 `prune` 的差別
  - **前提知識**：看過 `ticker.ts`
- **[Fast Refresh](https://nextjs.org/docs/architecture/fast-refresh)** — Next.js 文件
  - **讀哪裡**：「Limitations」與「Fast Refresh and Hooks」
  - **學到什麼**：state 會被重設的其他情況，例如 class 元件和匿名的 default 匯出。內容針對 Next.js，但機制同屬 React
  - **前提知識**：Ch 14
- **[ModuleConcatenationPlugin](https://webpack.js.org/plugins/module-concatenation-plugin/)** — webpack 文件
  - **讀哪裡**：「Optimization Bailouts」的表格與後面的虛擬碼
  - **學到什麼**：真的工具怎麼決定哪些模組能攤平、哪些要另起一組
  - **前提知識**：讀完本章的攤平一節

一個檔案裝下所有程式，請求只剩一波，可是每個人都得下載整包，包括一年用不到幾次的報表。下一章量出是誰佔了位置，再決定哪些可以晚一點送。

→ [Ch 35 — 套件大小與程式切割](./35-code-splitting.md)

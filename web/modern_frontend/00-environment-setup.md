# Ch 0 — 環境搭建：Node、Vite、TypeScript 與排程板 lab

> **目標**：裝好全課共用的實驗環境，並說得出 Node、Vite、TypeScript 編譯器各自對你的程式做了什麼、沒做什麼。

> **環境**：macOS（Apple silicon）、Node 26.11、npm 11.20、TypeScript 7.1.2、Vite 8.4.6、React 19.3.1、Playwright 1.66.1（Chromium 161）。其他系統應該也能跑，未實測。

## 為什麼需要這個？

寫後端時，存檔到執行之間通常只有一個工具。Python 有直譯器，Go 有編譯器，出錯時你知道該看誰的訊息。

前端多了好幾層。瀏覽器看不懂 TypeScript，也看不懂 JSX（在 JavaScript 裡寫標籤的語法），所以你寫的檔案一定要先被某個工具改寫。那個工具往往不檢查型別；檢查型別的是另一個工具，它又往往不負責產出檔案。於是會發生這種事：畫面跑得好好的，CI 卻說有型別錯誤；或者更糟，沒有人跑過型別檢查，錯誤一路上到正式環境。

這一章先把環境裝起來，再用一個十行的檔案，讓三個工具各看一遍，把分工弄清楚。之後每一章遇到錯誤，你都能先回答「這句話是誰說的」。

## 先建立直覺

把一份程式想成要出版的書稿：

- **Node 與瀏覽器是讀者**。照著字面讀，讀到哪做到哪。
- **Vite 是排版人員**。把稿子轉成讀者看得懂的版面，順手把很多份小稿裝訂成冊。
- **TypeScript 編譯器（`tsc`）是校對**。從頭到尾對照每一處前後說法是否一致，發現矛盾就列出來。

```
              ┌── tsc ──────▶ 錯誤清單（不產生檔案）
你寫的 .tsx ──┤
              └── Vite ─────▶ 瀏覽器看得懂的 .js ──▶ 瀏覽器執行
```

這張圖的重點是**兩條路互不相通**。校對還沒看完，排版照樣可以送印。

類比失準的地方：真正的出版流程裡，校對沒過就不會印。前端的工具不會自動替你擋，擋不擋要看你有沒有把 `tsc` 放進流程。

## 安裝

先確認 Node 版本。本課的腳本是 `.ts` 檔，直接用 Node 執行，要 26 以上：

```bash
node --version
```

版本不夠的話，到 [nodejs.org](https://nodejs.org/) 下載，或用你習慣的版本管理工具切換。接著：

```bash
cd web/modern_frontend/lab
npm ci                            # 約 200 MB，放在 lab/node_modules
npx playwright install chromium   # 本課專用的瀏覽器，不影響你平常用的 Chrome
bash ch00/run.sh                  # 環境檢查，幾秒鐘
```

### 為什麼是 `npm ci`，不是 `npm install`

`package.json` 寫的是你**想要**哪些套件，`package-lock.json` 記的是上次**實際裝了**哪些，包括套件的套件，以及每一份的雜湊值。

`npm install` 會參考兩者，必要時改寫鎖定檔。`npm ci` 只照鎖定檔安裝，先刪掉舊的 `node_modules`；兩個檔案對不上就報錯停下來。你要的是和教材相同的環境，所以用後者。CI 伺服器也是同樣的理由。

### `.npmrc` 裡的兩道防線

`lab/.npmrc` 有兩行值得注意：

```ini
ignore-scripts=true
min-release-age=3
```

第一行：npm 套件可以附一段「安裝時執行」的腳本，等於你裝套件時就替陌生人執行程式。這是供應鏈攻擊常見的入口之一。本課的套件不靠安裝腳本就能用，所以整個關掉。

第二行：發布未滿三天的版本不裝。有些惡意版本發布後不久就被發現並下架，晚三天裝，能避開這一類。寫這一章時真的擋到過，oxlint 1.100.0 前一天才發布：

```console
$ npm install --dry-run oxlint@1.100.0
npm error code ETARGET
npm error notarget No matching version found for oxlint@1.100.0 with a date before 2026/12/26 下午2:46:16.
```

訊息說「找不到這個版本」，其實是被日期條件過濾掉了。本課因此鎖在 1.99.0。這兩道防線各擋得住什麼、擋不住什麼，[Ch 41](./41-frontend-security.md) 再談。

## 環境檢查做了什麼

`bash ch00/run.sh` 的前半段：

```text
通過  Node 版本：v26.11.0
通過  套件與鎖定檔一致：直接相依 25 個，連同間接相依共 216 筆
通過  排程板通過型別檢查
通過  弄壞一處，型別檢查會抓到：app/src/BookingForm.tsx(19,12): error TS2345: Argument of type 'number' is not assignable to parameter of type 'SetStateAction<string>'.
通過  瀏覽器打得開排程板：Chromium 161，看得到「專案週報」
5/5 通過
```

第四項刻意把一個檔案改壞，確認型別檢查**會**失敗。只看第三項的話，你分不出「程式沒有錯」和「檢查根本沒有執行到這些檔案」。設定檔的路徑寫錯一個字，後者就會發生，而且同樣顯示通過。

全課的檢查腳本都照這個原則寫：弄壞一處要會變紅，什麼都沒量到也算失敗。

第二行的 25 對 216 也值得記住。你開口要了 25 個套件，拿到的是兩百多筆。其中有些是給別的作業系統用的，不會真的裝到你的電腦，但它們都在你的信任範圍裡。

## 打開排程板

```bash
node tools/dev.ts
```

終端機會印出網址，預設是 `http://127.0.0.1:5173/`。打開它，你會看到全課的主角：

```
┌ 排程板   [前一天] 12月2日週三 [後一天]   找會議室 [____]  [使用率報表] ┐
├──────────────────────────────────────────────┬─────────────────────┤
│            08   09   10  …            19     │ 訂會議室             │
│ Taipei 6人 ░░░░░░░░░░░░░░░░░░░░░██████░░     │ 會議室、主旨、時間    │
│ Tokyo 12人 ░░░░░░░░░░░░░░░░░░████░░░░░░░     │ [送出]               │
│ Seoul 4人  ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░     ├─────────────────────┤
│                                              │ 這天由我訂的          │
└──────────────────────────────────────────────┴─────────────────────┘
```

（示意圖，格子位置以實際畫面為準。）

這是虛構公司「北辰設計」的會議室預約工具，使用者是怡君，整天替主管和同事訂會議室。後端是 `lab/server/` 裡的假後端，資料放在記憶體，重開就還原。案例的「今天」固定是 2026-12-02，所以你哪一天讀這門課，畫面都一樣。

先玩五分鐘：換日期、搜尋會議室、訂一筆、取消。它能用，但藏著 13 個問題。看到奇怪的地方先記下來，後面的章節會一條一條處理。

## 核心實驗：三個工具看同一個錯

`lab/ch00/wrong.ts` 有一個型別錯誤：

```ts
// 故意寫錯：capacity 是數字，這裡給了字串。
import type { Room } from "../shared/domain.ts";

const room: Room = { id: "osaka", name: "Osaka", capacity: "8", equipment: [] };
const withSpare = (n: number): number => n + 2;
console.log(`${room.name} 加兩張椅子可以坐`, withSpare(room.capacity), "人");
```

> **語法速讀**：`const room: Room` 的冒號後面是型別標註，意思是「這個變數的形狀要符合 `Room`」。`(n: number): number => n + 2` 是箭頭函式，收一個數字、回傳一個數字。`import type` 表示這行只拿型別，執行時不需要那個檔案。

先猜猜看：用 Node 執行它、用 Vite 轉換它、用 `tsc` 檢查它，哪幾個會報錯？

### Node：照跑，算出 82 人

```text
[Node] 結束碼 0
Osaka 加兩張椅子可以坐 82 人
```

Node 沒有抱怨，結束碼是 0，答案是錯的。`capacity` 是字串 `"8"`，JavaScript 的 `+` 遇到字串就改做串接，`"8" + 2` 得到 `"82"`。

Node 從 22.18 與 23.6 起可以直接執行 `.ts`，做法叫**型別剝除**（type stripping）：把型別標註換成空白，剩下的當 JavaScript 執行。它不看型別寫得對不對，官方文件明說不做型別檢查。

### Vite：轉換成功，標註不見了

```text
[Vite] 轉換成功，型別標註全部拿掉了
const room = {
const withSpare = (n) => n + 2;
```

Vite 8 用 Oxc（以 Rust 寫成的工具組）轉換 TypeScript，也是拿掉型別就結束。輸出裡完全看不出 `n` 應該是數字。

官方文件解釋過理由：轉換可以一次處理一個檔案，檢查型別則要知道整個專案的檔案怎麼互相引用。把後者塞進前者，每次存檔就得等整個專案檢查完。

### tsc：唯一說話的那個

```text
[tsc] 結束碼 2
ch00/wrong.ts(4,50): error TS2322: Type 'string' is not assignable to type 'number'.
```

第 4 行第 50 個字元，字串不能指派給數字。這是三個工具裡唯一抓到錯的。

本課的 `tsconfig` 設了 `noEmit`，所以 `tsc` 只檢查、不輸出檔案。現代前端專案大多這樣分工。

### 還有一個例外：剝不掉的語法

型別標註拿掉就沒事，但 TypeScript 有少數語法會產生真正的程式碼，`enum` 是代表：

```text
[Node 遇到 enum] 結束碼 1
SyntaxError [ERR_UNSUPPORTED_TYPESCRIPT_SYNTAX]: TypeScript enum is not supported in strip-only mode
```

`enum Role { Admin }` 執行時要變成一個物件，拿掉標註不夠，得改寫程式，所以 Node 拒絕。本課的 `tsconfig` 開了 `erasableSyntaxOnly`，不准用這類語法，程式碼因此能在 Node 和 Vite 之間通用。替代寫法在 [Ch 6](./06-structural-typing.md)。

## 底層機制：存檔之後發生什麼事

開發時與上線時，Vite 走兩條不同的路。

```
開發（node tools/dev.ts）                 上線（打包）
瀏覽器 ── 要 main.tsx ──▶ Vite 轉換後回傳    所有 .tsx 與套件
       ── 要 App.tsx  ──▶ Vite 轉換後回傳          │ 轉換、合併、壓縮
       ── 要 Board.tsx ─▶ …                       ▼
       （每個檔案一個請求）                   一個 .js ＋ 一個 .css
```

開發時，瀏覽器用原生的 ES 模組（`import` 語法）一個一個來要檔案，Vite 收到請求才轉換那一個。打開排程板約有三十幾個請求。啟動快，因為沒有先把整個專案處理一遍。

上線時不能這樣。三十幾個請求放到真實網路上會一個等一個，所以要合併壓縮成少數幾個檔案。Vite 8 用 Rolldown 做這件事，原理在 [Ch 34](./34-bundlers.md)。

### 改檔時，畫面怎麼保住狀態

用開發伺服器時，改一個元件、存檔，畫面立刻換，而你打到一半的字還在。實際量過：在「找會議室」輸入 `Tai`、換到後一天，然後把 `Header.tsx` 的「找會議室」改成「搜尋會議室」。存檔後瀏覽器只多發了一個請求，要的就是 `Header.tsx`；標籤變了，`Tai` 和日期都沒有被重設。

這叫**熱更新**（hot module replacement，HMR）。Vite 通知瀏覽器哪個模組變了，瀏覽器重新載入那一個，再由 React 的 Fast Refresh 把舊元件換成新元件，狀態留在原處。

副作用是：你在開發時看到的畫面，可能帶著改檔之前的狀態。遇到說不通的現象，先重新整理一次再判斷。

## 失敗案例：日期差一天

`run.sh` 最後重現了排程板的一個問題：

```text
FE-12 重現  人在洛杉磯，日期少一天
      資料是 2026-12-02，畫面寫「12月1日週二」
1/1 條重現
```

原因在 `app/src/format.ts`：

```ts
export function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("zh-TW", { month: "long", day: "numeric", weekday: "short" });
}
```

`new Date("2026-12-02")` 被解讀成 **UTC** 的午夜，`toLocaleDateString` 卻用使用者電腦的時區顯示。台北比 UTC 快八小時，同一天，看起來沒事；洛杉磯慢八小時，還在前一天下午。

三個工具都不會抗議：型別正確、轉換成功、執行沒有錯誤。在台北開發、在台北測試，也永遠看不到。腳本能重現它，是因為測試時把瀏覽器的時區設成洛杉磯。

所以工具分工的完整版本是這樣：型別檢查抓「說法互相矛盾」，抓不到「說法一致但意思錯了」。後者要靠測試，以及知道該測什麼的人。

## 對比與取捨

三個工具各自負責什麼：

| | Node 26 | Vite 8 | tsc 7 |
|---|---|---|---|
| 對型別標註 | 剝掉 | 剝掉 | 檢查 |
| 型別錯了 | 照跑 | 照轉換 | 報錯，結束碼非 0 |
| `.tsx`（JSX） | 不支援 | 支援 | 支援 |
| `enum` 這類語法 | 拒絕 | 會轉換 | 支援；開了 `erasableSyntaxOnly` 就報錯 |
| 一次看幾個檔 | 一個 | 一個 | 整個專案 |
| 本課用在哪 | 後端與腳本 | 前端開發與打包 | `node tools/typecheck.ts` |

型別檢查該放在流程的哪裡：

| 位置 | 好處 | 代價 | 適用 |
|---|---|---|---|
| 編輯器即時顯示 | 打字時就看到 | 通常只列出打開的檔案，擋不住別人 | 人人都該開 |
| 開發伺服器同時跑 | 不會漏看 | 每次存檔多一份工作 | 小專案 |
| 提交前 | 壞的不進版本庫 | 可以被跳過 | 檢查夠快時 |
| CI 必過 | 真正擋得住 | 晚幾分鐘才知道 | 一定要有 |

本課的 lab 檢查一次不到一秒，放哪裡都不痛。大專案過去常因為檢查太慢而延後到 CI。TypeScript 7 用 Go 改寫，官方說完整建置約快 8 到 12 倍，這個取捨值得重新算一次。

## 踩雷集錦

1. **「畫面跑得起來，型別就沒問題」**：開發伺服器從頭到尾沒有檢查型別。編輯器的紅線是編輯器另外跑的檢查，關掉編輯器就沒有了。
2. **以為打包成功代表檢查過**：`vite build` 遇到型別錯誤照樣產出檔案。常見的寫法是 `tsc --noEmit && vite build`，前半段失敗就不打包。少了前半段，沒有人會提醒你。
3. **匯入 `.ts` 檔時不寫副檔名**：Node 要求寫完整檔名 `./domain.ts`，Vite 則會幫你猜。為了讓同一份程式兩邊都能用，本課一律寫副檔名，並開啟 `allowImportingTsExtensions`。
4. **用 `npm install` 修好「我這台可以跑」**：它可能順手改了鎖定檔，你的環境從此和別人不同。先用 `npm ci`；真的要升級，就讓鎖定檔的變動出現在 code review 裡。
5. **把開發伺服器開給整個網路**：加上 `--host` 會讓同網段的人連得進來。2026 年 12 月才公布 Vite 的一個開發伺服器對外開放時可被遠端執行程式碼的漏洞（CVE-2026-140097，新版已修）。本課的 `dev.ts` 只聽 `127.0.0.1`。

## 進階：再往深一層

### 為什麼型別不留到執行期

Java 和 C# 執行時還查得到型別，TypeScript 刻意不留。它的設計目標之一，是不在產出的程式碼裡加東西，也不改變 JavaScript 的執行行為。好處是可以逐檔導入，也能被任何工具「拿掉」；代價是執行期沒有任何保護。

後端傳來的 JSON 不符合你宣告的型別時，不會有錯誤，壞資料會一路流到某個元件才爆開。排程板的 FE-05 就是這種問題，[Ch 10](./10-runtime-validation.md) 會在邊界上補一道執行期檢查。

### 兩個 TypeScript 並存的過渡期

TypeScript 7.0 剛推出時沒有提供程式化 API，7.1 才補上一套新的，和舊的不相容。以舊 API 寫成的工具還在搬家。寫作時 typescript-eslint 的相容範圍仍然是 `typescript <6.1.0`，所以本課的 lint 改用 oxlint。

你接手的專案如果同時裝了兩個版本的 TypeScript，多半是這個原因，不一定是裝錯。升級前先列出「誰在使用 TypeScript 的 API」，比看版本號有用。

### 看看開發伺服器回傳什麼

`node tools/dev.ts` 開著時，直接用瀏覽器打開 `http://127.0.0.1:5173/src/useDate.ts`。網址結尾是 `.ts`，內容卻已經是 JavaScript，`from "react"` 也被改寫成一長串路徑，因為瀏覽器不知道 `react` 這個名字要去哪裡找。[Ch 5](./05-modules.md) 會處理這個問題。

## 動手練習

1. **修好 FE-12**。不要改 `app/`，用疊加目錄：

   ```bash
   mkdir -p my-fix/src
   cp app/src/format.ts my-fix/src/format.ts
   # 編輯 my-fix/src/format.ts
   node tools/repro.ts FE-12 --overlay my-fix
   ```

   修好會看到「FE-12 沒有重現」。`my-` 開頭的目錄已經列在 `.gitignore`。

   <details>
   <summary>參考解答</summary>

   在選項裡加上 `timeZone: "UTC"`：解讀時用 UTC，顯示時也用 UTC，兩邊一致，日期就不會移動。

   ```ts
   return new Date(date).toLocaleDateString("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
   ```

   這個修法適用於「沒有時間的日期」，例如生日和會議日期。會議的開始時刻是另一回事，要考慮使用者在哪個時區，見 [Ch 24](./24-internationalization.md)。

   </details>

2. **看熱更新保住狀態**。複製一份 app 來改：`cp -R app my-app`，再執行 `node tools/dev.ts --root my-app`。在搜尋框打幾個字，然後修改 `my-app/src/Header.tsx` 裡的文字並存檔。Network 面板多了幾個請求？搜尋框的字還在嗎？

3. **讓檢查失效**。把 `ch00/wrong.ts` 的 `"8"` 改成 `"8" as any`，再跑 `node ch00/three-tools.ts`。`tsc` 還會說話嗎？「82 人」還在嗎？做完記得改回來。

   <details>
   <summary>參考解答</summary>

   `tsc` 沉默了，錯誤的答案還在。`any` 等於告訴校對「這一段不用看」。在 code review 看到 `any`，要問的是「這裡的保證改由誰負責」。

   </details>

## 本章重點整理

- Node 剝掉型別、Vite 轉換並打包、`tsc` 檢查；只有最後一個會因為型別錯誤而失敗。
- 打包成功不代表型別正確，要自己把 `tsc` 放進 CI。
- 開發時一個檔案一個請求，上線時合併成少數檔案，兩邊的行為不完全相同。
- 型別檢查抓得到矛盾，抓不到「一致但意思錯了」的邏輯，例如時區。
- 檢查要有牙齒：確認它在該失敗時真的會失敗。

## 自我檢核

- [ ] `bash ch00/run.sh` 五項全部通過
- [ ] 能解釋為什麼有型別錯誤的檔案，Node 和 Vite 都不報錯
- [ ] 說得出 `npm ci` 和 `npm install` 的差別，以及 CI 為什麼用前者
- [ ] 能說明 `"8" + 2` 為什麼變成「82 人」，以及哪個工具會先發現
- [ ] 知道 `enum` 為什麼不能靠剝掉型別來執行

## 延伸閱讀

- **[Node.js 文件：Modules: TypeScript](https://nodejs.org/api/typescript.html)**
  - **讀哪裡**：「Type stripping」一節，尤其是不支援哪些語法的清單
  - **學到什麼**：Node 剝除型別的確切界線，以及官方建議的 `tsconfig` 設定
  - **前提知識**：讀完本章
- **[Vite 文件：Features](https://vite.dev/guide/features)**
  - **讀哪裡**：「TypeScript」下的「Transpile Only」，以及「Hot Module Replacement」
  - **學到什麼**：為什麼 Vite 刻意不檢查型別，官方建議把檢查放在哪裡
  - **前提知識**：讀完本章
- **[Vite 文件：Why Vite](https://vite.dev/guide/why)**
  - **讀哪裡**：整篇，約十分鐘
  - **學到什麼**：開發時不打包這個決定從哪裡來，後來又為什麼換成 Rust 工具
  - **前提知識**：知道 `import` 語法
- **[npm 文件：npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci)**
  - **讀哪裡**：「Description」列出的幾點差異
  - **學到什麼**：它在什麼情況下會拒絕安裝
  - **前提知識**：用過任何套件管理工具

環境能動了。下一章不急著學語法，先把「按一下按鈕」這件小事從頭到尾錄下來，看看它經過哪些層，每一層又對應到後面的哪幾章。

→ [Ch 1 — 全貌：按一下「後一天」，中間發生了什麼](./01-one-click-overview.md)

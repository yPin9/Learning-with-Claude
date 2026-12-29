# Ch 11 — tsconfig 與型別檢查的位置

> **目標**：接手一個專案時，能從 `tsconfig.json` 判斷型別檢查「查了哪些檔案、查得多嚴、按照誰的規則找模組」，並把檢查放進流程裡不會被繞過的地方。

> **環境**：`lab/`、TypeScript 7.1.2、Node 26.11、Vite 8.4.6。重跑全部輸出：`bash ch11/run.sh`，三十秒左右，大多花在最後的計時實驗。秒數每台電腦不同。

## 為什麼需要這個？

`lab/ch11/missed/` 是一個小專案，`scripts/broken.ts` 裡有一行把字串指派給數字。跑型別檢查：

```text
include 漏了 scripts：結束碼 0，0 個錯誤
  實際檢查了 1 個檔案
兩個目錄都列進來：結束碼 2，1 個錯誤
  scripts/broken.ts(1,14): error TS2322: Type 'string' is not assignable to type 'number'.
  實際檢查了 2 個檔案
```

程式相同，錯誤相同，差別是設定檔的一個字串。第一種情況下，CI 會亮綠燈，而且會一直亮著。

很多人的 `tsconfig.json` 是從範本複製來的，之後只在「某個東西編不過」時加幾行。它決定了前面五章學的東西有沒有在運作，值得完整讀過一次。[Ch 0](./00-environment-setup.md) 已經說明 Node、Vite、`tsc` 的分工，也比較過檢查放在編輯器、提交前、CI 的優缺點，這一章不重複，直接看設定怎麼讓檢查失效。

## 先建立直覺

型別檢查像一份健康檢查報告。報告寫「全部正常」，你要先看三件事：

- **受檢者名單**：這次抽了誰的血？（`include`、`files`、`references`）
- **檢查項目**：勾了基本套餐還是全套？（`strict` 與其他嚴格度選項）
- **參考值版本**：用哪一套標準判讀？（`target`、`lib`、`types`、`moduleResolution`，描述程式實際在哪裡執行）

```
             tsconfig.json
  ┌────────────┬───────────────┬────────────────┐
  │ 查哪些檔案   │ 查得多嚴        │ 在什麼環境執行    │
  │ include    │ strict…       │ lib、types、    │
  │ references │               │ module…        │
  └─────┬──────┴───────┬───────┴───────┬────────┘
        ▼              ▼               ▼
      漏了＝沒人知道   太鬆＝查不出來    寫錯＝查的是另一個世界
```

類比失準的地方：健檢報告會列出沒做的項目，`tsc` 不會。它找不到錯誤時一個字都不印，不管原因是哪一種。

## 查了誰：三種綠燈，三種原因

`ch11/coverage.ts` 把幾種設定排在一起：

```text
include 拼成 script：結束碼 0，0 個錯誤
  實際檢查了 1 個檔案
include 全部拼錯：結束碼 2，1 個錯誤
  error TS18003: No inputs were found in config file 'missed/tsconfig.empty.json'. Specified 'include' paths were '["scr"]' and 'exclude' paths were '[]'.
```

一個檔案都找不到時 `tsc` 會抗議，只漏掉一部分就不會。`["src", "script"]` 少打一個 s，前半有東西，後半就默默跳過。

用 `--listFilesOnly` 可以印出名單。本課的 lab：

```text
讀進 439 個檔案，其中自己寫的 31 個
```

其餘四百多個是套件附的型別檔。這個 31 就是健檢名單的人數，專案長大時它應該跟著變多。

### 只查改過的檔案，行不通

提交前的檢查常設成「只處理這次改到的檔案」，格式化和 lint 都可以這樣做。型別檢查照做會得到：

```text
指定單一檔案：結束碼 1，1 個錯誤
  error TS5112: tsconfig.json is present but will not be loaded if files are specified on commandline. Use '--ignoreConfig' to skip this error.
```

直接把檔名交給 `tsc`，它就不讀設定檔。6.0 以前這件事不會提醒你，於是檢查用的是預設值，和 CI 的結果不一樣。加上 `--ignoreConfig` 可以消掉錯誤，但那只是讓舊的陷阱回來。

更根本的原因是型別錯誤不一定出現在改過的檔案。你在 `domain.ts` 刪掉一個欄位，壞掉的是沒有動過的 `Row.tsx`。所以提交前要查就查整個專案；TypeScript 7 之後，中小型專案多半負擔得起。

## 查得多嚴：一行一行加上去

`ch11/strict/loose.ts` 藏了六個問題。同一個檔案，設定逐步加嚴：

```text
6.0 以前的預設：0 個錯誤
7.1 的預設：3 個錯誤
  strict/loose.ts(2,8): error TS2882: Cannot find module or type declarations for side-effect import of './stlye.css'.
  strict/loose.ts(4,21): error TS7006: Parameter 'message' implicitly has an 'any' type.
  strict/loose.ts(8,10): error TS18047: 'b.bookedFor' is possibly 'null'.
＋noUncheckedIndexedAccess：4 個錯誤
  strict/loose.ts(11,10): error TS2532: Object is possibly 'undefined'.
＋exactOptionalPropertyTypes：5 個錯誤
  strict/loose.ts(13,14): error TS2375: Type '{ bookedFor: undefined; }' is not assignable to type '{ bookedFor?: string; }' with 'exactOptionalPropertyTypes: true'. Consider adding 'undefined' to the types of the target's properties.
＋noImplicitReturns：6 個錯誤
  strict/loose.ts(14,52): error TS7030: Not all code paths return a value.
```

`strict` 不是一個檢查，是一組檢查的總開關，目前有八個成員，最重要的是 `strictNullChecks`（`null` 和 `undefined` 不能當成別的型別用）和 `noImplicitAny`（推不出型別時不准默默變成 `any`）。官方文件也說明，未來的版本可能往這個開關裡加東西，所以升級後冒出新錯誤是設計好的行為。

名字裡有「strict」不代表最嚴。`list[0]` 可能是 `undefined` 這件事，要另外開 `noUncheckedIndexedAccess`，它不在 `strict` 裡，因為會讓很多既有程式報錯。本課的設定開了它。

看別人的專案時，**沒寫 `strict` 這一行，意思要看 TypeScript 的版本**。6.0 起預設是開，5.9 以前是關。

### 6.0 改了哪些預設

| 選項 | 5.9 以前 | 6.0 起 | 升級時的症狀 |
|---|---|---|---|
| `strict` | 關 | 開 | 一次多出大量 TS7006、TS18047 |
| `types` | 自動載入所有 `@types/*` | `[]` | 找不到 `process`、`describe`（TS2591 等） |
| `rootDir` | 從檔案位置推測 | 設定檔所在的目錄 | 輸出跑到 `dist/src/` |
| `module` | 看 `target` 決定 | `esnext` | CommonJS 專案的輸出改變 |
| `target` | 很舊的 ES5 | 最近一個穩定版 | 舊環境不認得輸出的語法 |
| `noUncheckedSideEffectImports` | 關 | 開 | 打錯的 `import "./x.css"` 被抓到（TS2882） |

`types` 這一項最容易讓人困惑：什麼都沒改，升級之後突然不認得 `process`。解法是明白列出來，`"types": ["node"]`。官方說很多專案光是把 `types` 設對，建置時間就少了 20% 到 50%，因為不用再讀進一大堆沒用到的型別檔。

## 底層機制：為什麼有些選項是替「別人」設的

看這兩個選項的名字，不容易猜到用途：`isolatedModules`、`verbatimModuleSyntax`。它們不是為了 `tsc` 自己，是為了 Vite 和 Node。

關鍵在**一次看幾個檔案**。`tsc` 讀完整個專案，知道 `Room` 是型別。Vite 用的 Oxc 和 Node 一次轉換一個檔案，看到下面這行時，手上沒有 `room.ts`：

```ts
import { Room } from "./room.ts";
```

`Room` 是型別還是值？型別要刪掉，值要留下，光看這一個檔案分不出來。

```
 tsc            看得到 room.ts ──▶ Room 是型別 ──▶ 刪掉這行
 Oxc、Node      只看到這一行   ──▶ ？          ──▶ 只能猜，或照字面做
```

`ch11/imports.ts` 用三種寫法各試一次：

```text
import { Room } from "./room.ts";
  tsc，verbatimModuleSyntax 關  （整行消失）
  tsc，verbatimModuleSyntax 開  import { Room } from "./room.js";
    plain.ts(1,10): error TS1484: 'Room' is a type and must be imported using a type-only import when 'verbatimModuleSyntax' is enabled.
  Vite（照字面保留）            import { Room } from "./room.ts";
  Node 執行                     SyntaxError: The requested module './room.ts' does not provide an export named 'Room'
```

選項關掉時，`tsc` 很貼心地刪掉整行，也沒有任何提醒。同一個檔案交給 Node 就壞了：執行時根本沒有叫 `Room` 的東西。打開之後，`tsc` 不再幫你猜，直接要求寫清楚。

> **語法速讀**：`import type { Room }` 表示整行只拿型別，一定會被刪掉。`import { type Room, label }` 是混合寫法，只刪掉標了 `type` 的那個。

混合寫法有個細節：

```text
import { type Room } from "./room.ts";
  tsc，verbatimModuleSyntax 關  （整行消失）
  tsc，verbatimModuleSyntax 開  import {} from "./room.js";
  Vite（照字面保留）            import "./room.ts";
  Node 執行                     （room.ts 被執行了），Tokyo
import type { Room } from "./room.ts";
  tsc，verbatimModuleSyntax 關  （整行消失）
  tsc，verbatimModuleSyntax 開  （整行消失）
  Vite（照字面保留）            （整行消失）
  Node 執行                     Tokyo
```

名字刪光了，**匯入這個動作還在**，`room.ts` 會被下載並執行。那個檔案如果很大，或載入時會做事（註冊、連線），你就為了一個型別付出代價。全部都是型別時，用 `import type`。

Vite 會讀 `tsconfig.json` 裡的這個選項，決定要照字面保留還是刪掉沒用到的匯入，所以它同時影響檢查和打包。

轉手匯出更麻煩，因為連「有沒有被用到」都無從判斷：

```text
export { Room, label } from "./room.ts";
  tsc，兩個選項都關    沒有錯誤，輸出 export { label } from "./room.js";
  tsc，isolatedModules  index.ts(1,10): error TS1205: Re-exporting a type when 'isolatedModules' is enabled requires using 'export type'.
  Vite 打包             [MISSING_EXPORT] "Room" is not exported by "ch11/imports/room.ts".
```

三個選項的關係整理如下：

| 選項 | 它保證 | 為了誰 |
|---|---|---|
| `isolatedModules` | 每個檔案可以單獨轉換 | Oxc、Babel 這類單檔轉換器 |
| `verbatimModuleSyntax` | 寫 `type` 的刪，沒寫的留，不猜 | 同上，並包含匯入的副作用 |
| `erasableSyntaxOnly` | 沒有 `enum` 這類要產生程式碼的語法 | 只會剝掉型別的 Node（[Ch 0](./00-environment-setup.md)） |

用打包工具的專案，前兩個至少開一個，官方的選項指南也這樣寫。本課開第二個，因為它連匯入的副作用都講清楚。

## 在哪裡執行：`moduleResolution`、`lib`、`types`

這一組選項不改變程式，它們**描述事實**：誰會去找檔案、執行時有哪些全域變數。描述錯了，檢查照跑，查的是另一個世界。

### 誰來找 `"./room"`

`ch11/resolve/main.ts` 寫的是 `import { label } from "./room"`，沒有副檔名：

```text
node（舊專案常見）：結束碼 2，1 個錯誤
  error TS5108: Option 'moduleResolution=node10' has been removed. Please remove it from your configuration.
nodenext：結束碼 2，1 個錯誤
  main.ts(1,23): error TS2835: Relative import paths need explicit file extensions in ECMAScript imports when '--moduleResolution' is 'node16' or 'nodenext'. Did you mean './room.js'?
bundler：結束碼 0，0 個錯誤
同一個檔案交給 Node：結束碼 1，ERR_MODULE_NOT_FOUND
```

- `node` 這個舊值名字最像正確答案，卻是模擬多年前 Node 10 的行為，6.0 棄用、7.0 移除。從舊文章複製設定最常撞到它。
- `bundler` 的意思是「有打包工具會幫我補副檔名」。給 Vite 用是對的；拿來檢查直接給 Node 執行的程式，就會像最後一行那樣，檢查通過、執行失敗。
- `nodenext` 照現在 Node 的規則檢查，適合後端程式和要發布的套件。

這門課的 lab 前後端共用一份設定，選了 `bundler`，所以改用另一個辦法守住 Node：一律寫完整副檔名。這條規矩沒有工具強制，是這個選擇的代價。

### 前端程式裡不該有 `process`

只有一份設定還有另一個問題。`ch11/split/` 的前端程式用了 `process.env`，後端程式用了 `document`，兩個都會在執行時爆炸：

```text
全部放同一個專案：結束碼 0，0 個錯誤
拆成三個專案（tsc -b）：結束碼 2，2 個錯誤
  app/main.ts(2,24): error TS2591: Cannot find name 'process'. Do you need to install type definitions for node? Try `npm i --save-dev @types/node` and then add 'node' to the types field in your tsconfig.
  server/main.ts(2,49): error TS2584: Cannot find name 'document'. Do you need to change your target library? Try changing the 'lib' compiler option to include 'dom'.
```

放在一起時，設定檔同時宣告了 `dom` 和 `node`，等於宣稱有一個環境兩者都有。拆開之後，每一份只宣告自己真正擁有的全域變數。

注意第一個錯誤的建議：「安裝 `@types/node` 並加進 `types`」。照做的話錯誤會消失，瀏覽器裡還是沒有 `process`。錯誤訊息只知道你缺什麼名字，不知道你在哪裡執行。

## 專案參考：拆開之後怎麼一起檢查

上面的拆法叫**專案參考**（project references）。總設定檔不查任何檔案，只列出成員：

```json
{ "files": [], "references": [{ "path": "./app" }, { "path": "./server" }] }
```

`app` 和 `server` 再各自參考 `shared`。被參考的專案要開 `composite`，並輸出型別檔（`.d.ts`）；依賴它的專案讀那份輸出，不必重讀原始碼。所以有這種行為：

```text
修好兩處，重新檢查的專案：app、server
什麼都沒改，重新檢查的專案：沒有
改 shared 的函式內容，重新檢查的專案：shared
改 shared 的函式簽名，重新檢查的專案：shared、app、server
```

第三行是它省時間的地方。函式內容改了，簽名沒變，輸出的 `.d.ts` 一模一樣，依賴它的人就不用重查。

代價是多幾份設定檔，加上一個很容易踩的陷阱：

```text
總設定檔，用 tsc：結束碼 0，0 個錯誤
```

這是同一個專案，兩處錯誤都還在。少了 `-b`，`tsc` 只看總設定檔自己的檔案清單，那份清單是空的，於是什麼都沒查就回報成功。`files: []` 是明白寫出來的空清單，所以連 TS18003 都不會出現。

這不是罕見的配置。Vite 官方的 React＋TypeScript 範本就是這個結構，它的建置指令寫的是 `tsc -b && vite build`。有人把它改成看起來更保險的 `tsc --noEmit && vite build`，型別檢查就從此消失了。

> **審查時看哪裡**：打開 `package.json` 和 CI 設定，找到執行 `tsc` 的那一行；再打開它讀的 `tsconfig.json`，看有沒有 `"files": []`。有，指令就必須是 `tsc -b`。最後故意弄壞一個檔案，確認流程會變紅。

## 檢查要多久

官方說 7.0 的完整建置比 6.0 快 8 到 12 倍。本課沒有裝 6.0，無法重現倍數，能量的是 7.1 自己在不同設定下的差別：

```text
平常的設定，4 個 checker        檢查 0.05 秒，全程 0.16 秒，記憶體 96 MB
平常的設定，1 個 checker        檢查 0.09 秒，全程 0.20 秒，記憶體 92 MB
增量，檔案都沒變                檢查 0.00 秒，全程 0.15 秒，記憶體 87 MB
連套件的 .d.ts 也查，4 個       檢查 1.81 秒，全程 1.92 秒，記憶體 335 MB
連套件的 .d.ts 也查，1 個       檢查 2.48 秒，全程 2.66 秒，記憶體 294 MB
連套件也查時多出 10 個錯誤，來自：babel-plugin-react-compiler
```

四件事值得看：

1. **小專案調 `--checkers` 沒有意義**。全程只差幾十毫秒。工作量夠大時（最後兩列），四個才明顯比一個快，而且遠不到四倍，因為各個 checker 會重複算一些共用的型別。
2. **增量檢查把「檢查」降到零，全程沒有**。它還是得讀檔案、確認沒有變動。專案愈大，省下的比例愈高。
3. **`skipLibCheck` 差十倍以上**。關掉它，`tsc` 會連套件附的型別檔一起查。
4. 而且查出來的 10 個錯誤都在別人的套件裡，你改不了。所以多數專案都打開 `skipLibCheck`，本課也是。

第四點有個常被忽略的代價，下一節會看到。

## `.d.ts` 與舊的 JavaScript

`.d.ts` 是只有型別、沒有程式的檔案，替一份 JavaScript 描述它的形狀。套件的型別有三種來源：套件自己附的、社群另外維護的 `@types/套件名`、你自己寫的。

第三種要小心。`ch11/js/` 有一個舊函式 `duration`，回傳 `"60 分鐘"` 這樣的字串。五種接法：

```text
直接匯入：結束碼 2，1 個錯誤
  main.ts(1,26): error TS7016: Could not find a declaration file for module './duration.js'. 'js/untyped/duration.js' implicitly has an 'any' type.
旁邊放一份手寫的 .d.ts：結束碼 0，0 個錯誤
  執行印出：60 分鐘10
同一份 .d.ts 把型別名稱拼錯：結束碼 0，0 個錯誤
  關掉 skipLibCheck 再查：結束碼 2，1 個錯誤
  duration.d.ts(1,55): error TS2304: Cannot find name 'Minuets'.
allowJs，讓 tsc 讀 .js 推論：結束碼 2，1 個錯誤
  main.ts(2,7): error TS2322: Type 'string' is not assignable to type 'number'.
```

第二種，手寫的 `.d.ts` 宣稱回傳 `number`。`tsc` 完全相信，不會拿旁邊的 `.js` 核對，執行結果是 `60 分鐘10`。**`.d.ts` 是整個檔案的 `as`**，和 [Ch 10](./10-runtime-validation.md) 談的是同一種風險。

第三種，回傳型別拼成不存在的 `Minuets`，照樣零個錯誤。`skipLibCheck` 跳過的是**所有** `.d.ts`，不只套件的，也包含你自己寫的。不認得的名字當成 `any`，往下擴散。所以自己專案裡的型別請寫在 `.ts` 檔，`.d.ts` 留給真的沒有原始碼可讀的情況。

第四種最省事也最誠實：打開 `allowJs`，讓 `tsc` 直接讀 JavaScript 推論，它一眼看出回傳的是字串。

### 把 JavaScript 專案慢慢搬過來

不必一次改完，照這個順序，每一步都能合併上線：

| 步驟 | 設定 | 得到什麼 |
|---|---|---|
| 1 | `allowJs` | 新檔案寫 `.ts`，舊檔案照舊，匯入時有推論出來的型別 |
| 2 | 挑重要的 `.js`，第一行加 `// @ts-check`，用 JSDoc 註解寫型別 | 不改副檔名就開始檢查 |
| 3 | 從**沒有依賴別人的**檔案開始改成 `.ts` | 上層的檔案一改過來就有可靠的型別可用 |
| 4 | 全部改完，關掉 `allowJs` | 不會再有新的 `.js` 混進來 |

第二步的效果：

```text
單檔加 // @ts-check 與 JSDoc：結束碼 2，1 個錯誤
  duration.js(11,19): error TS2345: Argument of type 'number' is not assignable to parameter of type 'string'.
```

一次打開 `checkJs` 也可以，等於替每個檔案加上那行註解，舊專案通常會冒出幾百個錯誤，容易讓人放棄。

嚴格度也要決定順序。先用寬鬆設定全部改成 `.ts`、之後再開 `strict`，看起來進度快，但等於把每個檔案改兩遍。比較好的做法是新檔案一開始就用嚴格設定，用專案參考把還沒整理的部分隔開。

## 對比與取捨

| 設定方式 | 好處 | 代價 | 適合 |
|---|---|---|---|
| 一份 `tsconfig.json` 管全部 | 容易理解，`tsc` 一個指令 | 前後端的全域變數混在一起 | 教學、小工具，本課的 lab |
| 每個執行環境一份＋總設定檔 | 擋得住用錯環境的 API，可增量 | 要記得用 `-b`，設定檔變多 | 多數產品 |
| 每個套件一份（monorepo） | 改一個套件只重查相關的 | 依賴關係要維護，見 [Ch 43](./43-monorepo-microfrontends.md) | 多團隊、多套件 |

嚴格度的建議：新專案用預設的 `strict` 加 `noUncheckedIndexedAccess`、`verbatimModuleSyntax`、`noImplicitReturns`。`exactOptionalPropertyTypes` 可能和某些套件的型別衝突，先試跑再決定。

## 踩雷集錦

1. **「CI 綠燈，所以型別沒問題」**：先確認它查了幾個檔案。用 `--listFilesOnly` 數一次，再故意弄壞一個檔案看會不會變紅。
2. **在有 `references` 的專案用 `tsc --noEmit`**：總設定檔的 `files` 是空的，什麼都沒查。用 `tsc -b`。
3. **照錯誤訊息的建議安裝 `@types/node`**：在前端專案裡，看到 `process` 找不到，要改的通常是那行程式（改用 `import.meta.env`），不是設定。
4. **把自己的型別寫在 `.d.ts`**：`skipLibCheck` 會讓裡面的錯誤全部隱形。
5. **只在編輯器裡看錯誤**：編輯器從打開的檔案往上找最近的 `tsconfig.json`，CI 用指令指定的那一份。兩者不同時，會出現「我這邊沒有紅線」的爭論。先比對是不是同一份設定。

## 進階：再往深一層

### TypeScript 7 與周邊工具，現在走到哪

7.0 用 Go 重寫，拿掉了舊的程式化 API；7.1 在 2026-12-17 推出全新的一套。以前「在 TypeScript 裡面」執行的工具都要搬家，寫作時（2026-12-29）的狀況：

| 工具 | 狀況 | 過渡做法 |
|---|---|---|
| Vite、Oxc、Vitest | 不受影響，它們不用 `tsc` 轉換 | 無 |
| typescript-eslint 8.79 | 相容範圍是 `<6.1.0` | 用 `npm` 別名讓 6.0 和 7 並存，或像本課改用 oxlint |
| Vue、Svelte、Astro 的單檔元件 | 7.1 新增 content mappers 這個擴充點，部分套件還是預覽版 | 沒跟上之前，留在 6.0 |

content mapper 會在型別檢查時執行套件的程式碼，所以命令列要明白加上 `--runExternalCode`。這是個好的預設：檢查型別這種聽起來無害的動作，不該默默執行別人的程式。

升級的穩健順序是先到 6.0，把棄用警告清完，再上 7。官方也是這樣建議，因為 6.0 的警告在 7.0 全部變成錯誤，而 6.0 還允許你用 `ignoreDeprecations` 分批處理。

### 編譯器會不會因為平行而算出不同結果

`--checkers` 把檔案分給幾個 worker，每個各自推論。官方說同樣的輸入和同樣的 worker 數，分法固定，結果也固定；**改變數量**則在少數情況會讓依賴順序的結果浮現。如果有人回報「本機過、CI 不過」，而且版本和設定都相同，檢查兩邊的 `--checkers` 是不是一樣。

## 動手練習

1. **弄壞再修好**。在 `ch11/missed/tsconfig.json` 的 `include` 加上 `"scripts"`，跑 `npx tsc -p ch11/missed`，確認看得到錯誤。然後想一想：怎麼讓「有人新增了一個目錄卻忘記列進 `include`」自動被發現？做完把檔案改回來。

   <details>
   <summary>參考解答</summary>

   兩個方向。一是反過來寫：`include` 用整個專案（`["."]`），再用 `exclude` 列出不要的，新目錄預設就會被查到。二是在 CI 比對兩份清單：`git ls-files "*.ts" "*.tsx"` 和 `tsc --listFilesOnly` 裡屬於自己的部分，有差就失敗。第一種簡單，優先用。

   </details>

2. **預測哪一行會留下**。設定開了 `verbatimModuleSyntax`，下面三行經過 Vite 之後各剩什麼？

   ```ts
   import { type Booking, toMinutes } from "./domain.ts";
   import { type Room } from "./domain.ts";
   import type { LiveEvent } from "./domain.ts";
   ```

   <details>
   <summary>參考解答</summary>

   第一行剩 `import { toMinutes } from "./domain.ts"`。第二行剩 `import "./domain.ts"`，模組仍會執行。第三行整行消失。`domain.ts` 反正會因為第一行被載入，這裡沒有差別；如果第二行指向的是一個很大的模組，就有。

   </details>

3. **替你的專案做健檢**。回答四個問題：`tsc` 在哪裡執行、指令是什麼？它查了幾個自己寫的檔案？`strict` 之外還開了什麼？前端程式打 `process.` 會不會報錯？

## 本章重點整理

- 「0 個錯誤」有三種可能：真的沒有、沒查到那個檔案、查得不夠嚴。`tsc` 不會告訴你是哪一種。
- 6.0 起 `strict` 預設開、`types` 預設空；讀設定檔前先看 TypeScript 版本。
- `isolatedModules`、`verbatimModuleSyntax`、`erasableSyntaxOnly` 是為了一次只看一個檔案的工具。
- `lib`、`types`、`moduleResolution` 描述執行環境；前後端環境不同，就該有不同的設定。
- 有 `references` 就用 `tsc -b`；自己的型別不要放在 `.d.ts`。

## 自我檢核

- [ ] 能說出為什麼不能只對改過的檔案做型別檢查
- [ ] 看到 `import { type A }` 和 `import type { A }`，能說出打包後的差別
- [ ] 能解釋 `bundler` 和 `nodenext` 各自描述哪一種執行方式
- [ ] 能替一個前後端同倉庫的專案畫出設定檔的參考關係
- [ ] 能在五分鐘內確認一個陌生專案的 CI 真的有做型別檢查

## 延伸閱讀

- **[TSConfig Reference](https://www.typescriptlang.org/tsconfig/)** — TypeScript 官方
  - **讀哪裡**：當字典查；先讀 `verbatimModuleSyntax`、`isolatedModules`、`types` 三條
  - **學到什麼**：每個選項的預設值、從哪一版開始、和誰互相影響
  - **前提知識**：讀完本章
- **[Choosing Compiler Options](https://www.typescriptlang.org/docs/handbook/modules/guides/choosing-compiler-options.html)** — TypeScript Handbook
  - **讀哪裡**：「I'm using a bundler」與「I'm writing a library」
  - **學到什麼**：不同執行方式的建議設定，以及為什麼套件作者不該用 `bundler`
  - **前提知識**：本章的 `moduleResolution` 一節
- **[Announcing TypeScript 6.0](https://devblogs.microsoft.com/typescript/announcing-typescript-6-0/)** — TypeScript 團隊（2026-03-23）
  - **讀哪裡**：從「Breaking Changes and Deprecations」開始；前面的新功能可以跳過
  - **學到什麼**：每一個預設改變的理由，以及升級時會看到的錯誤訊息
  - **前提知識**：無
- **[Migrating from JavaScript](https://www.typescriptlang.org/docs/handbook/migrating-from-javascript.html)** — TypeScript Handbook
  - **讀哪裡**：「Moving to TypeScript Files」與「Getting Stricter Checks」；工具設定的部分偏舊，跳過
  - **學到什麼**：改副檔名之後常見的錯誤，以及怎麼分批處理
  - **前提知識**：維護過 JavaScript 專案更有感

型別這一部分的零件到齊了：形狀、狀態、關係、計算、門口的檢查，以及讓它們真的有在執行的設定。練習 B 把六章的東西組成一個可以帶去下一個專案的 API 用戶端。

→ [練習 B — 型別安全的 API 用戶端](./practice-b-typed-api-client.md)

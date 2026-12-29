# Ch 4 — 現代 JavaScript：閉包、參考、不可變更新與非同步

> **目標**：能預測「函式記住了哪一個值」、「這次修改別人看不看得到」和「錯誤會跑到哪裡」，並用不可變更新寫出 React 認得出來的變化。

> **環境**：`lab/`、Node 26.11、Chromium 161、TypeScript 7.1.2。

## 為什麼需要這個？

會寫別的語言的人，讀 JavaScript 通常一天就上手。麻煩在後面：程式看起來對，跑起來怪，而且沒有錯誤訊息。React 專案裡最常見的三種怪事：

- 改了陣列，`console.log` 也印得出新資料，畫面卻不動。
- 按鈕送出的是上一個日期。
- 存檔失敗了，畫面寫著「已儲存」。

三件事都不是 React 的問題，是 JavaScript 的三個基本性質：**物件傳的是參考**、**函式會記住外面的變數**、**Promise 的錯誤不會自己找到你**。這一章只講會在後面反覆用到的部分，語法細節遇到再查。

## 先建立直覺

把物件想成雲端文件，變數裡存的是**連結**：

```
const list = 〔連結〕───▶ ┌───────────────┐
const same = list ─────▶ │ 專案週報、面談  │   兩個連結，同一份文件
                         └───────────────┘
const copy = [...list] ─▶ 另一份文件，內容一樣
```

- 把連結給同事，同事改了內容，你打開也會看到。
- 你問系統「這份文件換了嗎」，系統只比**連結是不是同一條**，不會打開來逐字比對。
- 想讓系統知道有新版本，要另存一份新文件，給出新的連結。

React 判斷狀態變了沒有，用的就是第二條。

類比失準的地方：雲端文件會留版本紀錄。JavaScript 的物件被改掉就沒了，舊內容要保留，得在改之前自己另存。

## 值與參考

`ch04/values.ts` 的前半：

```text
"Tokyo" === "Tokyo"  →  true
a === b（內容相同的兩個物件）  →  false
a === c（c = a）  →  true
NaN === NaN  →  false
Object.is(NaN, NaN)  →  true
```

字串、數字、布林、`null`、`undefined` 是**原始值**，比的是內容。物件、陣列、函式比的是參考：兩個 `{ id: 5 }` 長得一樣，仍然不相等。

`===` 對物件為什麼不比內容？因為比內容要走遍整棵結構，物件愈大愈慢，還可能繞圈。比參考是一個動作就結束，無論物件多大。這個特性等一下會變成優點。

`Object.is` 和 `===` 幾乎相同，差在 `NaN`（和正負零）。React 用的是 `Object.is`。一律避免 `==`：它會先轉型再比，規則多到沒有人記得全。

### 沒有值的時候

```text
latency || 100  →  100
latency ?? 100  →  0
title ?? "（無主旨）"  →  ""
owner?.name  →  undefined
```

這裡的 `latency` 是 0、`title` 是空字串、`owner` 是 `null`。

- `||` 看的是「像不像假的」，0、空字串、`false` 都會被換掉。設定值允許 0 時，用它就是 bug。
- `??` 只在 `null` 或 `undefined` 時才換。預設值一般用這個。
- `?.` 遇到 `null` 或 `undefined` 就停下來給 `undefined`，不會丟例外。

`?.` 用太多會掩蓋問題。審查時看到 `booking?.room?.name?.trim()`，要問：這三個真的都可能不存在嗎？如果預約一定有會議室，第一個 `undefined` 出現時就該大聲失敗，不該讓畫面安靜地留一塊空白。

## 閉包：函式記住的是變數

函式可以使用外層的變數，而且外層結束之後還能繼續用。函式連同它抓住的變數，叫**閉包**（closure）。經典題：

```ts
for (var i = 0; i < 3; i++) setTimeout(() => withVar.push(i));
for (let j = 0; j < 3; j++) setTimeout(() => withLet.push(j));
```

```text
var：3 3 3
let：0 1 2
```

回呼執行時，迴圈早就跑完了。`var` 宣告的 `i` 整個函式只有一個，三個回呼抓的是同一個變數，它現在是 3。`let` 在迴圈裡每一輪都建立新的變數，三個回呼各抓各的。

所以要記的是：**閉包抓的是變數本身，不是當下的值**。變數後來變了，它看得到；變數是新的一個，它看到的就是舊的那個。

### 同一個性質，React 版本

元件函式每次渲染都重新執行一次，每次都有一組新的變數。用普通函式模擬：

```ts
function board(date: string) {
  return { title: `標題 ${date}`, onClick: () => `送出的日期 ${date}` };
}
const first = board("2026-12-02");
const second = board("2026-12-03");
```

```text
畫面換成「標題 2026-12-03」，但留著第一次的按鈕：送出的日期 2026-12-02
```

第一次的 `onClick` 抓住第一次的 `date`，之後永遠是 12 月 2 日。這叫**過期閉包**（stale closure）。平常不會發生，因為每次渲染都會換上新的函式。只有當某個東西把舊函式留下來時才會出事：計時器、事件訂閱、寫錯依賴清單的 effect。[Ch 17](./17-effects.md) 會在真的 React 裡遇到。

看到「值是舊的」，先問：**這個函式是哪一次建立的？誰把它留到現在？**

## 就地修改，與不可變更新

`ch04/store.ts` 寫了一個 15 行的 store，規則和 React 的 state 相同：新舊值用 `Object.is` 比，一樣就不通知。

```ts
set(next: T) {
  if (Object.is(value, next)) return; // 同一個參考，視為沒變
  value = next;
  for (const f of listeners) f();
}
```

> **語法速讀**：`T` 是泛型參數，代表「呼叫的人決定的某個型別」，[Ch 8](./08-generics.md) 會細講。

兩種更新方式：

```ts
list.push(newRow); store.set(list);                                         // 就地修改
store.set(list.map((b) => (b.id === 6 ? { ...b, start: "17:00" } : b)));    // 不可變更新
```

```text
就地 push：資料有 4 筆，通知 0 次
map＋展開：通知 1 次，三筆依序是 沿用、新的、沿用，舊資料仍是 16:30
```

第一行就是「資料有了，畫面不動」的完整重現。資料確實有 4 筆，但連結是同一條，store 認為沒變。

第二行有三件事值得看：通知了；只有改到的那筆是新物件，其他兩筆沿用；舊資料完整保留，要做「復原」或「失敗時退回」都很方便。

### 結構共享

不可變更新常被誤會成「每次都複製全部」。實際上只複製從根到被改的那個節點，其餘共用：

```
舊的 [ ● ─────── ● ─────── ● ]
       │         │         │
       ▼         ▼         ▼
    專案週報   來訪16:30    面談
       ▲                   ▲
       │      來訪17:00     │
       │         ▲         │
新的 [ ● ─────── ● ─────── ● ]      只有陣列本身和一筆是新的
```

這就是「比參考」變成優點的地方。畫面有一千列，改了一列，只要比一千次連結就知道哪一列該重畫，不用打開任何物件。[Ch 18](./18-context-external-store.md) 的效能改善全部建立在這件事上。

那用深複製來保平安行不行？

```text
structuredClone：三筆依序是 新的、新的、新的
```

不行。每一筆都換了新連結，等於告訴系統「全部都變了」，比參考的好處歸零。

### 展開只複製一層

```ts
const copy = { ...room, name: "Tokyo（整修中）" };
copy.equipment.push("投影機");
```

```text
改了複本的設備，原本的變成：Tokyo 視訊設備、白板、投影機
```

`...` 複製的是第一層，`equipment` 這條連結被原樣抄過去，兩邊指著同一個陣列。正確寫法是連那一層也換新：`{ ...room, equipment: [...room.equipment, "投影機"] }`。

結構愈深，這種寫法愈長。遇到要展開四層才能改一個欄位時，先考慮把資料攤平，再考慮 Immer 這類工具。

常用的對照：

| 要做的事 | 會改到原本的 | 不可變的寫法 |
|---|---|---|
| 加一筆 | `push`、`unshift` | `[...list, x]` |
| 刪一筆 | `splice` | `list.filter((b) => b.id !== id)` |
| 改一筆 | `list[i] = x`、`list[i].a = 1` | `list.map(…)`、`list.with(i, x)` |
| 排序、反轉 | `sort`、`reverse` | `toSorted`、`toReversed` |
| 改物件欄位 | `o.a = 1`、`delete o.a` | `{ ...o, a: 1 }`、`const { a, ...rest } = o` |

`sort` 特別容易漏掉，因為它會回傳陣列，看起來像是新的，其實是原本那個。

## 真的需要整份複製時

表單的草稿要和原始資料完全脫鉤時，深複製是對的工具。老方法是 JSON 來回一趟，現在有 `structuredClone`：

```text
JSON 來回：at 變成 string，note 不見了，tags 是 {}
structuredClone：at 是 Date，note 還在，tags 有 1 個
```

JSON 版悄悄改了三個欄位：日期變字串、值是 `undefined` 的欄位消失、`Set` 變成空物件。`structuredClone` 都處理了。它遇到函式會直接丟例外，[Ch 3](./03-event-loop.md) 的 Worker 實驗看過那個訊息，用的是同一套演算法。

## `this` 與原型，各三句話

**`this`**：它由**呼叫的方式**決定，和函式寫在哪裡無關。`g.hello()` 的 `this` 是 `g`；把 `g.hello` 拿出來單獨呼叫，`this` 就沒了。箭頭函式沒有自己的 `this`，用外層的。

```text
g.hello()：我是 怡君；拿出來再呼叫：我是 undefined；包一層箭頭函式：我是 怡君
```

這就是 `onClick={api.save}` 有時會壞、`onClick={() => api.save()}` 沒事的原因。本課的程式幾乎不用 `this`，現代 React 也是。

**原型鏈**：每個物件背後連著另一個物件，找不到屬性時就往那裡找。`[].map` 找得到，是因為 `Array.prototype` 上有它；`class` 是這套機制比較好讀的寫法。所有物件最後通常連到同一個 `Object.prototype`，所以把不可信的鍵寫進物件可能污染全部，見 [web_exploitation Ch 16](../../security/web_exploitation/16-prototype-pollution.md)。

引擎怎麼讓這種動態查找變快，在 [advanced_optimization Ch 29](../../compilers/advanced_optimization/29-hidden-class-inline-cache.md)，寫前端不必知道也能做好。

## 非同步：async 是 Promise 的語法

Promise 是一個「以後會有結果」的物件，最後不是成功就是失敗，定了就不再變。`async` 函式一定回傳 Promise；`await` 是「等它有結果再往下」，失敗時在這一行丟出例外。

抓三間會議室，每個請求 200 毫秒：

```ts
for (const r of ROOMS) n += (await get(r)).length;            // 循序
const all = await Promise.all(ROOMS.map((r) => get(r)));      // 平行
ROOMS.forEach(async (r) => { n += (await get(r)).length; });  // ？
```

```text
迴圈裡 await：約 600 ms，6 筆
Promise.all：約 200 ms，6 筆
forEach 裡 await：約 0 ms，0 筆
```

第一種一個等一個，會議室愈多愈慢。第二種同時送出，時間等於最慢的那個。

第三種最危險：它「最快」，而且沒有錯誤，只是答案是 0。`forEach` 不理會回呼回傳的 Promise，立刻結束，後面的程式拿著還沒加完的 `n` 就走了。

**Promise 在建立時就開始執行**，不是在 `await` 時。所以平行的關鍵是先把它們都建立出來，再一起等。循序也有正確的用途：後一個請求需要前一個的結果，或對方限制同時連線數。

### 其中一個失敗

```text
all 有一個失敗：約 200 ms，全部拿不到：broken 這間讀不到
allSettled：約 200 ms，3 筆、失敗
```

`Promise.all` 只要一個失敗就整個失敗，成功的也拿不到。`Promise.allSettled` 等全部有結果，逐一告訴你成敗。

選哪一個是產品問題。結帳需要價格和庫存，缺一不可，用 `all`。排程板有六十間會議室，一間讀不到時，使用者比較想看到另外五十九間。

## 失敗案例：忘記 await

```ts
async function submit() {
  try { save(); console.log("畫面顯示：已儲存"); }      // 少了 await
  catch (e) { console.log("畫面顯示：" + e.message); }
}
```

`save()` 一定會失敗。有 `await` 和沒有 `await`，在 Node 與瀏覽器各跑一次：

```text
Node，有 await：畫面顯示：儲存失敗 → 之後，程式還活著（結束碼 0）
Node，忘記 await：畫面顯示：已儲存（結束碼 1）
瀏覽器，有 await：畫面顯示：儲存失敗 → 之後，程式還活著
瀏覽器，忘記 await：畫面顯示：已儲存 → unhandledrejection 事件：儲存失敗 → 之後，程式還活著
```

少了 `await`，`try` 只看到「順利拿到一個 Promise」，就往下印「已儲存」。等 Promise 真的失敗，`try` 區塊早就結束，`catch` 接不到。

接下來兩邊的差別很大。Node 預設會讓整個程序結束，你一定會發現。瀏覽器只在主控台留一行，然後**照常運作**。使用者看到「已儲存」，資料沒有存。

瀏覽器會為沒人接的失敗發出 `unhandledrejection` 事件，這是最後一道網，[Ch 42](./42-error-monitoring.md) 會用它蒐集錯誤。前面還有一道：lint 工具可以抓沒有處理的 Promise，但規則需要型別資訊，要確認你的設定有開。

## 取消：AbortController

使用者換了日期，前一個請求就沒用了。Promise 本身不能取消，要另外傳一個訊號進去：

```ts
const c = new AbortController();
fetch(url, { signal: c.signal });
c.abort();                                            // 不要了
fetch(url, { signal: AbortSignal.timeout(500) });     // 或者：500 毫秒後自動放棄
```

```text
500 ms 就放棄：約 500 ms，TimeoutError
手動取消：約 100 ms，AbortError
```

取消會讓 `await` 那一行丟例外，名稱不同，處理也該不同：逾時要告訴使用者「連線太慢，再試一次」；自己取消的就安靜略過，不要跳出錯誤訊息。

要記住 `abort()` 停的是**瀏覽器的等待**。請求可能已經到了後端，後端會照做。取消讀取沒有後果；取消「送出預約」之後，你不知道它到底成立了沒有，得去查。完整的競態處理在 [Ch 25](./25-async-race-conditions.md)。

## 對比與取捨

| 選擇 | 用這個 | 換那個的時機 |
|---|---|---|
| 更新狀態 | 展開、`map`、`filter` | 巢狀超過三層：先攤平資料，或用 Immer |
| 區域變數的計算 | 就地修改完全沒問題 | 資料會交給別人、或之後要和舊值比較 |
| 複製 | 展開（一層） | 需要完全脫鉤的草稿：`structuredClone` |
| 多個請求 | `Promise.all` | 允許部分失敗：`allSettled`；有先後依賴：循序 |
| 預設值 | `??` | 空字串也算沒填時，明確寫出條件 |

第二列常被忽略。不可變是**共享資料**的規矩，不是道德。在函式裡新建一個陣列、用 `push` 填滿、再回傳，誰都沒受影響，也比每次展開快。

## 踩雷集錦

1. **`const` 保證不變**：`const` 只保證這個變數不會改指別的東西，`const list = []` 之後照樣能 `list.push(1)`。
2. **在 render 裡 `bookings.sort(…)`**：就地改了 state，畫面可能剛好是對的，別處同時用這份資料的元件就亂了。用 `toSorted`。
3. **`if (list.length)` 判斷「有沒有載入」**：空陣列可能是「還沒回來」，也可能是「真的沒有預約」。兩種情況要分開存，[Ch 7](./07-narrowing.md) 會處理。
4. **`catch` 之後什麼都不做**：比忘記 `await` 更徹底，連主控台都沒有紀錄。接住錯誤就要做一件事：告訴使用者、記錄、或再丟出去。
5. **循序 `await` 三個互不相干的請求**：不會壞，只會慢，所以沒有人發現。在 Network 面板看到階梯狀的請求時，回頭檢查是否真的有依賴。
6. **一個 `AbortController` 重複使用**：`abort()` 之後它永遠是取消狀態，下一個請求一送出就失敗。每次操作建立新的。

## 進階：再往深一層

### `using`：忘不掉的清理

訂閱、計時器、連線，用完都要收拾，中途丟例外時最容易漏。過去靠 `try…finally`，現在有語法：

```ts
function work(fail: boolean): string {
  using a = subscribe("Taipei");
  using b = subscribe("Tokyo");
  if (fail) throw new Error("中途出錯");
  return `${a.room}＋${b.room} 完成`;
}
```

正常結束與中途出錯各跑一次：

```text
訂閱 Taipei → 訂閱 Tokyo → 取消 Tokyo → 取消 Taipei → Taipei＋Tokyo 完成 → 訂閱 Taipei → 訂閱 Tokyo → 取消 Tokyo → 取消 Taipei → 中途出錯
```

離開區塊時，依宣告的相反順序呼叫每個物件的 `[Symbol.dispose]()`，兩種情況都會收拾。需要等待的清理用 `await using`。

這個語法在 2026 年 12 月才進到所有主流瀏覽器。要支援舊版時，Vite 會依目標版本把它改寫成 `try…finally`。

它**不能**用來清理 React 的 effect。`using` 綁在函式的執行期間，effect 的訂閱要活得比函式久，直到元件離開畫面。兩者的精神相同：建立的地方就寫好怎麼收拾。

### 為什麼 `await` 之後要重新檢查

`await` 前後是兩個不同的時刻，中間可能發生任何事。下面這段看起來沒錯：

```ts
if (!store.get().some((b) => b.id === id)) return;   // 確認還在
await confirmWithUser();                              // 使用者想了十秒
cancel(id);                                           // 這時它可能已經被別人取消了
```

單執行緒保證的是兩個 `await` **之間**不會被打斷，跨過 `await` 就沒有了。檢查要放在使用的前一刻，而最終的判斷要由後端做。

### 每次渲染都有自己的一切

把閉包和不可變合起來看，就能理解 React 的設計：每次渲染是一張快照，有自己的 state、自己的事件處理函式，彼此不干擾。舊快照不會被後來的修改弄髒，所以渲染可以中斷、丟掉、重來。如果 state 可以就地修改，這些都做不到。[Ch 15](./15-render-and-commit.md) 會從這裡接下去。

## 動手練習

1. **修好這個 store**。在 `ch04/store.ts` 的第一段，只改更新資料的那兩行，不改 store，讓它通知 1 次。

   <details>
   <summary>參考解答</summary>

   把 `list.push(…); store.set(list);` 改成 `store.set([...store.get(), row(8, "午茶", "17:30")]);`。如果你改的是 store 裡的 `Object.is` 判斷（例如一律通知），次數也會變成 1，但每次 `set` 都會讓所有訂閱者重跑，即使什麼都沒變。

   </details>

2. **找出兩個錯**。這段程式要改一間會議室的設備，並在失敗時退回：

   ```ts
   const before = rooms;
   rooms.find((r) => r.id === id)!.equipment.push(item);
   setRooms(rooms);
   try { save(rooms); } catch { setRooms(before); }
   ```

   <details>
   <summary>參考解答</summary>

   第一，就地修改：`setRooms(rooms)` 參考沒變，畫面不動；`before` 和 `rooms` 是同一個陣列，根本沒有「之前」可以退回。第二，`save` 沒有 `await`，失敗時 `catch` 接不到。兩個錯互相掩護：補上 `await` 之後，退回的仍然是改過的資料。

   ```ts
   const before = rooms;
   const after = rooms.map((r) => (r.id === id ? { ...r, equipment: [...r.equipment, item] } : r));
   setRooms(after);
   try { await save(after); } catch { setRooms(before); }
   ```

   </details>

3. **預測**。把 `closure.ts` 的 `let j` 迴圈改成先在外面宣告 `let j;`，再寫 `for (j = 0; …)`。輸出會是什麼？

   <details>
   <summary>參考解答</summary>

   `3 3 3`。每輪一個新變數，靠的是 `let` 寫在 `for` 的括號裡。宣告移到外面，就又只剩一個變數。關鍵是「有幾個變數」，和關鍵字本身無關。

   </details>

## 本章重點整理

- 物件比的是參考。就地修改不換連結，靠比參考偵測變化的系統就看不到。
- 不可變更新只換新改到的路徑，其餘共用；深複製會讓一切看起來都變了。
- 閉包抓的是變數。值是舊的，就去找是哪一次建立的函式被留了下來。
- 沒有 `await` 的 Promise，`try…catch` 接不到；瀏覽器會繼續運作，使用者會看到假的成功。
- 取消只停止等待，不會撤回後端已經做的事。

## 自我檢核

- [ ] 能解釋為什麼 `push` 之後畫面不更新，以及為什麼 `structuredClone` 不是好的修法
- [ ] 能畫出改一筆資料後，新舊陣列共用了哪些部分
- [ ] 能說出 `var` 印出 `3 3 3` 的理由，而不提到「`var` 不好」
- [ ] 能分辨 `||` 和 `??`，並舉出用錯會壞掉的例子
- [ ] 看到一段 async 程式，能指出每個失敗會被誰接住

## 延伸閱讀

- **[Updating Objects in State](https://react.dev/learn/updating-objects-in-state)** — React 官方文件
  - **讀哪裡**：「Treat state as read-only」與「Updating a nested object」；結尾的挑戰題值得做
  - **學到什麼**：不可變更新在 React 裡的日常寫法，以及何時該用 Immer
  - **前提知識**：讀完本章；看不懂 hook 也能讀
- **[Closures](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Closures)** — MDN
  - **讀哪裡**：「Creating closures in loops: A common mistake」以及前面的詞法作用域
  - **學到什麼**：迴圈問題在 `let` 出現之前的各種解法，讀舊程式碼時用得到
  - **前提知識**：讀完本章的閉包一節
- **[Using promises](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises)** — MDN
  - **讀哪裡**：「Error handling」到「Composition」
  - **學到什麼**：錯誤沿著鏈怎麼傳，以及 `then` 與 `await` 寫法的對應
  - **前提知識**：看過 `async`／`await`
- **[A Complete Guide to useEffect](https://overreacted.io/a-complete-guide-to-useeffect/)** — Dan Abramov（2019）
  - **讀哪裡**：現在先讀到「Each Render Has Its Own Event Handlers」，其餘留到 Ch 17
  - **學到什麼**：閉包如何成為 React 心智模型的基礎
  - **前提知識**：讀完本章；文中 API 仍適用，但抓資料的建議以現在的官方文件為準

單一檔案裡的規則到這裡夠用了。真實的專案有幾百個檔案互相引用，誰先執行、拿到的是值還是連結，又是另一套規則。

→ [Ch 5 — 模組：ESM、即時綁定、循環與 CommonJS 相容](./05-modules.md)

# Ch 13 — 迷你 React（二）：調和與 key

> **目標**：能預測一次更新會沿用、搬動還是重建哪些 DOM，並在審查清單與條件畫面時，指出哪裡會丟掉使用者輸入的內容。

> **環境**：`lab/ch13/`、React 與 react-dom 19.3.1（正式版）、Chromium 161。本章的結論都是次數，可以重現。

## 為什麼需要這個？

怡君在「這天由我訂的」清單裡，替「週會」寫了備註「帶投影片」。接著週會取消了，按下取消。執行排程板 v1：

```bash
node tools/repro.ts FE-03
```

```text
FE-03 重現  取消第一筆，備註跑到別筆
      剩下「14:00–16:00 客戶簡報」，備註「帶投影片」
```

週會消失了，備註卻留下來，貼到了客戶簡報上。後端資料完全正確，React 也沒有報錯。真正出錯的，是有人回答錯了一個問題：**畫面上的這個輸入框，和新描述裡的哪一個是同一個？**

上一章的迷你版從不沿用，所以沒有這個 bug，代價是連搜尋框都會失焦。這一章讓它學會沿用。只要一沿用，就要有一套認人的規則，而規則有可能認錯。替新舊兩份描述配對、算出要改哪些地方，這個過程叫**調和**（reconciliation）。

## 先建立直覺

想像老師每節課點名，要更新教室裡的座位：

- **照座位認人**：第一排第一位是誰？看看名牌，不對就換一張。抽屜裡的東西不會動，因為老師根本不知道抽屜裡有什麼。
- **照學號認人**：學號 1 還在嗎？在，就請這位同學連同書包一起移到新位置。

```
原本            第一位轉學之後，照座位認          照學號認
┌────┬────┐     ┌────┐                        ┌────┐
│週會 │客戶 │     │客戶 │ ← 名牌換了              │客戶 │ ← 人搬過來
│抽屜A│抽屜B│     │抽屜A│ ← 抽屜是別人的          │抽屜B│ ← 抽屜跟著人
└────┴────┘     └────┘                        └────┘
```

抽屜就是 DOM 上那些不在描述裡的東西：打過的字、焦點、捲動位置。下一章還會加上元件的狀態。**key 就是學號。**

類比失準的地方：學號全校唯一，key 只要在同一個父節點底下不重複就好。另外老師看得出兩個人長得不同，React 看不出來，它只看你給的編號。

## 核心：兩個假設

比較兩棵任意的樹、找出最少的修改步驟，是一個有名的問題。[舊版 React 文件](https://legacy.reactjs.org/docs/reconciliation.html)寫過它的考量：通用演算法的複雜度是 O(n³)，一千個元素要做大約十億次比較。

React 改用兩個假設，把工作量降到走一遍，也就是 O(n)：

1. **型別不同，就當作完全不同的東西**。`<div>` 換成 `<section>`，不去檢查底下像不像，整棵丟掉重建。
2. **同一層的孩子，用 key 認；沒有 key 就用位置認**。只在兄弟之間找，不會跑到別的父節點底下找。

假設就是「多半成立」的意思。把一塊內容從側欄搬到主畫面，理論上可以沿用，React 會重建，它選擇放棄這種少見的情況。

### 五種寫法，各留下什麼

`ch13/src/identity.tsx` 有五格，每格一個輸入框。先打字，按「切換」讓它重新渲染，看字還在不在。迷你版和真的 React 結果相同：

```bash
node ch13/identity.ts
```

```text
留著  同位置、同型別、不同 props
不見  同上，但各給一個 key
不見  外層標籤換掉
留著  前面多一個 {on && …}
不見  元件定義在渲染裡
```

**第一格**最常讓人意外：

```tsx
on ? <Field label="Taipei 的備註" /> : <Field label="Tokyo 的備註" />
```

原始碼裡明明是兩個 `<Field>`，寫在兩個分支。但渲染器看不到你的原始碼，它收到的是元素。兩次都是「第 0 個位置，型別 `Field`」，於是認定是同一個，把標籤從 Taipei 改成 Tokyo，框裡打過的字原封不動。怡君替 Taipei 寫的備註，現在出現在 Tokyo 底下。

**第二格**加上不同的 `key`，就是告訴它「這是兩個人」。這是 key 在清單以外的用途：**刻意要求重新開始**。

**第三格**是假設一的代價：`<div>` 換成 `<section>`，裡面的 `Field` 完全一樣也救不回來。

**第四格**值得看仔細：

```tsx
<div>{on && <b>忙碌中</b>}<Field label="備註" /></div>
```

`on` 從 `true` 變成 `false`，前面少了一個元素，`Field` 怎麼沒有往前遞補、認錯人？因為 `children` 是 `[false, <Field />]`，`false` 不會畫出來，但**佔了一格**。`Field` 始終是第 1 格。所以條件寫在 JSX 裡很安全，不需要因為擔心位置而用 `display: none` 藏起來。

**第五格**在下面的踩雷細說。

## 底層機制：調和怎麼寫

上一章畫完就忘。這次每畫一個東西，都留一筆紀錄：

```ts
type Instance = {
  type; key; props;
  index: number;            // 在兄弟之間的位置，空的 {false} 也佔一格
  dom: HTMLElement | Text | null;
  kids: Instance[];
  old: Instance | null;     // 沿用自哪一個舊節點；null 代表新建
  move: boolean;            // 提交時要插入或搬動
  gone: Instance[];         // 提交時要移除的舊子節點
};
```

（節錄，完整版在 `ch13/mini/react.ts`，126 行。）

元素每次渲染都是新的；紀錄則是「上次畫了什麼、對應哪個 DOM」，留給下一次比對。

### 第一段：配對，只動筆

```ts
function reconcile(parent: Instance, olds: Instance[], children: Child): void {
  const rest = new Map(olds.map((o) => [o.key ?? o.index, o]));
  let last = 0;
  (Array.isArray(children) ? children : [children]).forEach((child: Child, index: number) => {
    const element = normalize(child);
    if (!element) return;
    const slot = element.key ?? index, found = rest.get(slot);
    const old = found?.type === element.type ? found : null;
    if (old) rest.delete(slot);
    const kid = build(element, index, old);
    if (old && old.index >= last) last = old.index; else kid.move = true;
    parent.kids.push(kid);
  });
  parent.gone = [...rest.values()];
}
```

> **語法速讀**：`a ?? b` 是「a 是 null 或 undefined 時用 b」。`found?.type` 在 `found` 不存在時得到 `undefined`，不會丟例外。

`o.key ?? o.index` 這一小段就是整章的主角：**有 key 用 key 找，沒有就用位置找**。接著依序處理每個新的孩子：

```
舊：甲0 乙1 丙2 丁3 戊4         新：戊 甲 乙 丙 丁
                                         last
戊：找到，舊位置 4 ≥ 0，不用搬    ───▶     4
甲：找到，舊位置 0 < 4，要搬      ───▶     4
乙、丙、丁：同樣要搬              ───▶     4
```

`last` 記錄「不用搬的節點裡，舊位置最靠右的那個」。新的孩子原本就在它右邊，代表相對順序沒變，留在原地；在左邊，就標記要搬。最後地圖裡剩下沒人認領的，就是要移除的。

真 React 的 `reconcileChildrenArray` 做同一件事，判斷搬不搬的函式叫 `placeChild`，變數叫 `lastPlacedIndex`。它多了一段加速：先從頭一對一往下走，key 都對得上就不用建立 Map。大部分的更新順序沒變，走完就結束了。

### 第二段：提交，才動手

配對期間完全沒有碰 DOM，要做的事都記在 `move` 和 `gone` 上。第二段才照著做：

```ts
function commit(inst: Instance, parent: Node, before: Node | null, moving: boolean): Node | null {
  const move = moving || inst.move, { type, props, old } = inst;
  inst.gone.forEach(remove);
  // 元件與 Fragment：沒有自己的 DOM，子節點直接放進 parent
  // 文字：內容不同才改
  // 標籤：沿用或新建 DOM，處理子節點，只設定有變的屬性
  if (move) parent.insertBefore(inst.dom, before);
  return inst.dom;
}
```

「放在哪裡」要靠定位點。DOM 的 `insertBefore(節點, 參考)` 是插在參考節點的前面，所以迷你版**從右往左**處理兄弟：處理到某一個時，它右邊的都已經就位，可以放心拿來當參考。真 React 由左往右走，改用 `getHostSibling` 往右找第一個不搬動的節點，結果相同。

把渲染和提交分成兩段，眼前看不出好處，邊比邊改似乎也行。好處在下一章：第一段沒有動到畫面，所以可以做到一半停下來，甚至整份丟掉。

### 怎麼相信它是對的

這種程式很容易在某個排列組合下出錯。好在正確答案容易取得：不管上一次長怎樣，更新後的 HTML 都該等於「照新的描述直接寫出來」。`ch13/fuzz.ts` 隨機產生三千棵樹，連續更新，每次都比：

```text
通過  連續更新 3000 棵隨機的樹，HTML 都正確：其中 2888 次畫面有變
通過  弄壞：型別不同也沿用：第 6 棵就被抓到
通過  弄壞：忘記移除舊節點：第 2 棵就被抓到
通過  弄壞：從不搬動：第 13 棵就被抓到
通過  弄壞：由左往右插入：第 1 棵就被抓到
通過  弄壞：搬元件時沒有帶著子孫：第 13 棵就被抓到
```

後五行把實作故意改壞，確認測試真的抓得到。寫這份測試時就踩過一次：最早的「標準答案」是用迷你版自己從頭畫一次，結果「由左往右插入」照樣通過，因為兩邊反得一模一樣。**標準答案不能和受測的程式同一個來源**，所以現在是另外寫的十行函式。

## 清單：有沒有 key 差多少

`ch13/ops.ts` 包住瀏覽器會改 DOM 的幾個方法，數「已經在頁面上的節點」被動了幾次。五列清單，六種動作，迷你版與真 React 都數：

```text
五列清單            有 key（資料的 id）     沒有 key
插到最前面          插入 1                  插入 1、改字 5
加到最後面          插入 1                  插入 1
刪掉第一列          移除 1                  改字 4、移除 1
最後一列移到最前    搬動 4                  改字 5
第一列移到最後      搬動 1                  改字 5
沒有改變            0                       0
通過  迷你版和真的 React 次數相同：18 種情況
通過  用索引當 key，等於沒有給 key
```

看「插到最前面」。有 key 時，五列都認得出來，只插入一個新的。沒有 key 時照位置認：第 0 格從「甲」變成「新」，改字；第 1 格從「乙」變成「甲」，改字……每一列都動到，最後多出來的一格才是插入。

看「刪掉第一列」。沒有 key 時，被移除的 DOM 是**最後一個**，前面四個改字。FE-03 就是這一行。

### FE-03 的完整原因

v1 的 `MyList.tsx` 寫的是：

```tsx
{mine.map((b, i) => (
  <li key={i} data-id={b.id}>
```

有寫 key，工具也不會警告，但 `i` 是位置。「用索引當 key，等於沒有給 key」，這一行是實測。`ch13/src/notes.tsx` 用三種 key 重做同一件事：

```text
key=index  取消週會 → 客戶簡報［帶投影片］
key=id     取消週會 → 客戶簡報［］
key=random 只是重畫 → 週會［］、客戶簡報［］
```

- `key=index`：取消週會後，新清單只剩一筆，位置 0。渲染器認定「位置 0 還在」，把文字改成客戶簡報，移除位置 1。使用者打的字在輸入框的 property 裡，不在描述裡，沒有人知道要動它。
- `key=id`：編號 1 不見了，移除那一列，備註跟著消失。編號 2 沒動。
- `key=random`：每次都是新的人，只要重新渲染，全部重建，剛打的字就沒了。

「用索引當 key 只是效能問題」是常見的誤解。上表的效能差別是幾次改字，使用者感覺不到；備註貼到別人的會議上，感覺得到。

修正只有一個字：`key={b.id}`。放進排程板並重新驗證，留到 [Ch 15](./15-render-and-commit.md)。

### 什麼時候可以用索引

三個條件**全部**成立時沒有問題：清單不會重新排序，不會從中間插入或刪除，每一列沒有自己的狀態或輸入框。排程板的時間刻度就是這樣。只要有一個將來可能不成立，現在就用資料的 id。

資料沒有 id 時，在**資料產生的時候**給一個，例如新增一列時呼叫 `crypto.randomUUID()` 並存進資料。不要在渲染時產生，那就是上面的 `key=random`。

## 對比與取捨

| 認人的方式 | 插到前面 | 使用者輸入的內容 | 適合 |
|---|---|---|---|
| 不給 key（用位置） | 每列都改 | 留在位置上，會貼錯人 | 固定不變的清單；JSX 裡手寫的兄弟元素 |
| `key={index}` | 每列都改 | 同上，而且不再有警告 | 幾乎沒有理由刻意這樣寫 |
| `key={資料的 id}` | 插入 1 次 | 跟著資料走 | 所有會變動的清單 |
| `key={Math.random()}` | 全部重建 | 每次都清空 | 沒有 |
| 用 `key` 刻意換掉 | 重建那一塊 | 清空，而且這正是目的 | 換一筆資料編輯、重設表單 |

## 踩雷集錦

1. **把元件定義在另一個元件裡面**。實驗的第五格：

   ```tsx
   function Board() {
     const Row = () => <input />;   // 每次渲染都是一個新函式
     return <Row />;
   }
   ```

   `Row` 每次都是不同的函式，型別不同，假設一成立，整棵重建。症狀是「打一個字就失焦」。把 `Row` 搬到檔案最外層，需要的資料用 props 傳。
2. **為了消除警告而寫 `key={i}`**。React 開發版會提醒「Each child in a list should have a unique "key" prop」。填上索引，警告不見了，問題還在，而且從此沒有人提醒你。審查時看到 `map((x, i) =>` 裡有 `key={i}`，問一句：這個清單能刪嗎？能排序嗎？
3. **key 放錯層**。`rooms.map((r) => <Row room={r} />)`，而 `key` 寫在 `Row` 內部的最外層 `<div>` 上，沒有作用。key 是給**清單所在的那一層**認人用的，要寫在 `map` 直接回傳的元素上。需要一次回傳兩個元素時，用 `<Fragment key={…}>`，短寫法 `<>` 不能帶 key。
4. **用會變的內容組 key**：`` key={`${b.start}-${b.title}`} ``。使用者一改主旨，key 就變了，那一列被重建，正在編輯的輸入框失去焦點。兩筆會議同時間同主旨時還會重複，React 的警告寫得很直接：重複的 key 可能讓孩子被重複畫出或漏掉，這種行為不受支援。
5. **以為 key 可以跨父節點**：把一張卡片從「待辦」欄拖到「完成」欄，兩邊 key 相同也沒用，配對只在兄弟之間進行，卡片會重建。拖拉中的狀態要放在兩欄共同的上層，這是 [Ch 16](./16-where-state-lives.md) 的主題。

## 進階：再往深一層

### React 不追求最少的搬動

回頭看「最後一列移到最前」：搬動 4 次。把戊搬到最前面，明明 1 次就夠。真的 React 也是 4 次。

原因就在 `last` 的規則。第一個處理的戊，舊位置是 4，它被當成「不用搬」的基準，後面每一個的舊位置都比 4 小，全部要搬。反方向的「第一列移到最後」就只要 1 次。

最少搬動有標準解：找出相對順序沒變的最長一組（最長遞增子序列），只搬剩下的。Vue 3 就採用這個做法（原始碼裡的 `getSequence`）。React 選了較簡單的演算法，在常見的情況（加在尾端、刪除、插入、往後搬）已經是最少，只有「往前搬」比較虧。每次更新都要付的計算成本，和偶爾多搬幾個 DOM，它選擇省前者。

這也說明了 key 保證的是什麼。key 保證「同一個 id 會是同一個 DOM」，不保證「DOM 不會被移動」。

### 搬動 DOM 會丟掉焦點

`insertBefore` 對已經在頁面上的節點，等於先拿掉再放回去。輸入框在那一瞬間離開了頁面，焦點就沒了：

```text
迷你版  反轉後的焦點 週會：沒有焦點，客戶簡報：沒有焦點
真的 React  反轉後的焦點 週會：週會，客戶簡報：客戶簡報
```

真的 React 沒有丟，因為它在提交前記下焦點在哪個元素、反白的範圍，提交後發現焦點跑了，就呼叫 `focus()` 放回去。在 `react-dom-client.development.js` 搜尋 `priorFocusedElem` 可以看到整段。

它能補救的只有焦點、選取範圍，和輸入框外層的捲動位置。`<iframe>` 被搬動會重新載入，救不回來。瀏覽器後來加了 `moveBefore()` 方法，可以搬動而不中斷狀態；react-dom 19.3.1 的程式碼裡還找不到它。

### 重設，而不是同步

編輯表單常見這種寫法：換了一筆預約，就用 effect 把每個欄位的狀態重新設一次。漏掉一欄，就會把上一筆的內容存進這一筆。

更可靠的是讓 React 認定「換人了」：

```tsx
<EditForm key={booking.id} booking={booking} />
```

`booking.id` 一變，整個表單重建，所有欄位從初始值開始，不可能漏。代價是 DOM 重建一次，對一個表單來說感覺不到。審查時看到一長串「props 變了就把 state 設回去」的 effect，先想能不能換成一個 key。

## 動手練習

1. **預測搬動次數**。四列「甲乙丙丁」反轉成「丁丙乙甲」，有 key，會搬動幾次？最少需要幾次？

   <details>
   <summary>參考解答</summary>

   3 次，而且這就是最少。丁的舊位置是 3，成為基準；丙、乙、甲都比它小，全部要搬。反轉之後，任兩個的相對順序都變了，只能留住一個。這是 React 的演算法和最佳解相同的例子。

   </details>

2. **做到最少搬動**。修改 `reconcile`，讓「最後一列移到最前」只搬 1 次。改完跑 `node ch13/fuzz.ts`，三千棵樹要仍然全對。（最後「從不搬動」那一項會找不到要弄壞的程式而停下來，因為你把那行換掉了。）

   <details>
   <summary>參考解答</summary>

   先照原本的方式配對，但只把新建的標成要搬。迴圈結束後，沿用的節點按新順序排，取出各自的舊位置，找最長遞增子序列，不在裡面的才搬：

   ```ts
   // 迴圈裡：kid.move = !old;
   const reused = parent.kids.filter((k) => k.old), stay = longestRising(reused.map((k) => k.old!.index));
   reused.forEach((k, i) => { k.move = !stay.has(i); });

   /** 回傳最長遞增子序列用到的位置。O(n²)，正式的做法是 O(n log n)。 */
   function longestRising(xs: number[]): Set<number> {
     const length = xs.map(() => 1), from = xs.map(() => -1);
     xs.forEach((x, i) => xs.slice(0, i).forEach((y, j) => {
       if (y < x && length[j]! + 1 > length[i]!) { length[i] = length[j]! + 1; from[i] = j; }
     }));
     const stay = new Set<number>();
     for (let i = length.indexOf(Math.max(0, ...length)); i >= 0; i = from[i]!) stay.add(i);
     return stay;
   }
   ```

   「戊甲乙丙丁」的舊位置是 4、0、1、2、3，最長遞增的一組是 0、1、2、3，只剩戊要搬。提交那一段一行都不用改，因為它只看 `move`。

   </details>

3. **審查這段程式**。會議室詳細頁：`{tab === "info" ? <Panel data={info} /> : <Panel data={rules} />}`。`Panel` 裡有可以捲動的長內容。使用者在「資訊」捲到底，切到「規則」，會看到什麼？你會怎麼建議？

   <details>
   <summary>參考解答</summary>

   兩個分支在同一個位置、同一個型別，DOM 會沿用，捲動位置也留著，所以「規則」一打開就停在中間或底部。加上 `key={tab}` 就會各自從頭開始。

   反過來，如果設計上希望「切回來時還停在剛才的地方」，單純的 key 不夠，因為切走就重建了。這時要把捲動位置存起來，或把兩個都留在畫面上、只藏起其中一個。先問清楚要哪一種，再選寫法。

   </details>

## 本章重點整理

- 調和用兩個假設換取速度：型別不同就重建；同一層用 key 認人，沒有 key 用位置認。
- 沿用的是 DOM 與它身上的一切，包括描述裡沒寫的輸入內容。認錯人，內容就貼錯人。
- `{條件 && …}` 的空位會佔一格，後面的兄弟不會認錯。
- 索引當 key 等於沒有 key，還會讓警告消失。key 要來自資料。
- 換 key 是正當的工具，用來要求「重新開始」。

## 自我檢核

- [ ] 能解釋 FE-03 裡，備註為什麼會留下、被移除的 DOM 其實是哪一個
- [ ] 看到 `a ? <X p={1} /> : <X p={2} />`，能說出輸入框裡的字會不會留著
- [ ] 能不執行就算出一次重新排序會搬動幾次
- [ ] 能說明為什麼配對與修改 DOM 要分成兩段
- [ ] 審查清單時，能用三個條件判斷索引當 key 可不可以接受

## 延伸閱讀

- **[Preserving and Resetting State](https://react.dev/learn/preserving-and-resetting-state)** — React 官方文件
  - **讀哪裡**：整篇，特別是「Same component at the same position preserves state」與結尾的五個挑戰
  - **學到什麼**：同一套規則套用在元件狀態上的樣子，正好接下一章
  - **前提知識**：讀完本章
- **[Rendering Lists](https://react.dev/learn/rendering-lists)** — React 官方文件
  - **讀哪裡**：「Keeping list items in order with key」到「Why does React need keys?」
  - **學到什麼**：key 從哪裡來、規則是什麼，以及一次回傳多個元素時怎麼給
  - **前提知識**：會用 `map`
- **[Reconciliation](https://legacy.reactjs.org/docs/reconciliation.html)** — 舊版 React 文件
  - **讀哪裡**：「Motivation」與「Recursing On Children」
  - **學到什麼**：O(n³) 的由來與兩個假設的原文。這份文件不再更新，範例用的是 class 元件
  - **前提知識**：讀完本章

清單和輸入框都穩住了，但狀態還放在模組變數裡，每次更新都要自己呼叫 `draw()`。下一章把狀態還給元件，順便讓渲染能做到一半先停下來。

→ [Ch 14 — 迷你 React（三）：hooks 與可中斷的渲染](./14-mini-react-hooks.md)

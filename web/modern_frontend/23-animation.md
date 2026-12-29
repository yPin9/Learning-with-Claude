# Ch 23 — 動畫：不拖慢主執行緒的動態

> **目標**：判斷一個動畫值不值得做；做的時候選得出主執行緒卡住也不會停的寫法，處理得了離場、中斷與減少動態，並能指出一個換頁動畫正在替錯的資料背書。

> **環境**：`lab/ch23/`、React 19.3.1 正式版、Chromium 161。卡住主執行緒的實驗用瀏覽器實際輸出的畫面判斷，結果可以重現。

## 為什麼需要這個？

怡君按「後一天」，板子上的色塊一瞬間全部換掉。沒有任何過程，前一刻是週三，下一刻是週四。如果剛好眨了眼，只會覺得「好像有什麼變了」。兩天的預約長得很像的時候，甚至看不出有沒有按到。

設計師建議加上滑動：新的一天從右邊進來，往回翻就從左邊進來。阿哲照做，花了半小時，看起來很順。接著收到三個回報：

- 「滑進來的是昨天的會議，過一下才變成今天的。」
- 「按快一點，第二下沒反應。」
- 志明的同事說：「這個畫面看久了頭暈。」

動畫常被當成最後的裝飾，實際上它牽涉繪製流程、事件、資料到達的時間和使用者的身體狀況。這一章把三個回報逐一重現、修好。

## 先建立直覺

百貨公司裡，把一台推車送到二樓有兩種方法。

**電扶梯**：把推車放上去，它自己會走。店員可以回頭結帳、接電話，推車照樣上樓。

**店員推著走**：每一步都要人出力。店員一被叫去處理客訴，推車就停在半路。

```
 店員（主執行緒）     結帳 ─ 客訴 600 毫秒 ─────────────── 回來
 推著走的推車         ▓▓▓▓│停住                       │▓▓▓▓
 電扶梯上的推車       ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
                     （合成執行緒負責，路線事先講好）
```

[Ch 2](./02-browser-rendering.md) 說過，瀏覽器有另一條合成執行緒，負責把畫好的圖層搬動、縮放、調整透明度。它就是電扶梯，條件是**路線要事先講好**，而且只會這幾種動作。

類比失準的地方：電扶梯上的推車真的在二樓了。用 `transform` 移動的元素，版面上仍然在原來的位置，只是看起來在別處。後面的 FLIP 就是利用這一點。

## 核心：卡住六百毫秒，誰還在動

五個方塊用不同寫法往右移，途中讓主執行緒做 600 毫秒的計算。頁面卡住時問它自己是問不出答案的，所以腳本錄下瀏覽器**實際輸出的每一格畫面**，再找方塊的位置：

```bash
node ch23/jam.ts
```

```text
停住      CSS 動畫改 left
停住      JavaScript 每格改 transform
照常移動  CSS 動畫改 transform
照常移動  element.animate() 改 transform
停住      CSS 動畫同時改 transform 與 width
```

三個結論：

1. **用什麼屬性**比「用 CSS 還是 JavaScript」重要。`left` 要重算版面，那是主執行緒的工作，寫在 CSS 裡一樣會停。
2. **路線要一次交代完**。`element.animate()` 是 JavaScript，但它把起點、終點、時間一次給瀏覽器，之後就不管了，所以照常移動。每格用 `requestAnimationFrame` 改一次的寫法，等於店員推著走。
3. **混進一個就全部拉回來**。最後一列的 `transform` 本來沒問題，同一組動畫多改了一個 `width`，差距只有 1 px，整組就停了。

實務上記一條：動畫只碰 `transform` 和 `opacity`，兩者以外的先懷疑。想改寬高，多半可以用 `transform: scale()` 或裁切代替，或者接受它發生在主執行緒，但縮短時間、縮小範圍。

顏色這類不影響版面的屬性不在這張表裡。按鈕的 `:hover` 換底色，範圍小、時間短，用一般的 `transition` 就好，不必繞路。

## 四種工具，各管一段

| 工具 | 適合 | 不適合 |
|---|---|---|
| CSS `transition` | 兩個狀態之間來回：開關、`:hover` | 三個以上的階段 |
| CSS `@keyframes` | 固定的劇本：載入中的脈動、一次性的提示 | 會被中途打斷的 |
| `element.animate()` | 起點要當場量出來的：FLIP | 靜態就寫得出來的 |
| View Transition | 整塊內容換掉、元素出現與消失 | 需要跟著手指即時移動的 |

> **語法速讀**：`transition: transform 200ms` 的意思是「`transform` 之後若改變，花 200 毫秒走過去」。`@keyframes` 定義一段有名字的劇本，用 `animation` 播放。

### 中途反悔

選 `transition` 還是 `@keyframes`，最實際的分別在被打斷時。面板打開到三成，使用者改變主意按了關閉：

```bash
node ch23/list.ts
```

```text
打開到一半就關閉：transition 從目前位置往回走，keyframes 先跳到終點再往回走
```

`transition` 沒有固定起點，永遠從「現在在哪裡」走向新的目標。`@keyframes` 的劇本寫死了從哪裡開始，換一段就從那段的開頭播。凡是使用者可以反覆切換的東西，用 `transition`。

這也是動畫程式裡最常漏測的一格。展示時都是打開、等它播完、再關上；真實的手不會等。

## 進場、離場、換位置

`list.ts` 用同一張清單試三個動作。每一格是「有沒有動畫」：

```text
只有 @starting-style：新增 有、取消客戶簡報 沒有、依時間排 有
再加 useFlip：新增 有、取消客戶簡報 有、依時間排 有
再加 <ViewTransition>：新增 有、取消客戶簡報 有、依時間排 有
```

### 進場：`@starting-style`

元素第一次出現時沒有「之前的樣子」，`transition` 無從走起。`@starting-style` 補上那個起點：

```css
li { transition: opacity 400ms; }
@starting-style { li { opacity: 0; } }     /* 寫在原本的規則後面，否則會被蓋掉 */
```

純 CSS，React 不用知道。離場就沒辦法了：資料一刪，React 立刻把 `<li>` 從 DOM 拿走，沒有東西可以播放。

第三個動作的「有」是個意外。重新排序時，明明沒有新增任何東西：

```text
只有 @starting-style，依時間排時重新淡入的是：16:30 供應商來訪
```

[Ch 13](./13-mini-react-reconciliation.md) 看過，React 換順序是把某幾個節點拿出來、插到新位置。對瀏覽器來說，重新插入等於第一次出現，於是「供應商來訪」憑空淡入一次。只有被搬動的那個會閃，其他不會，看起來像隨機的毛病。會重新排序的清單，不要單獨使用 `@starting-style`。

### 換位置：FLIP

清單排序後，每一列該平滑地滑到新位置。直接對 `top` 做動畫會每格重算版面。FLIP 是四個步驟的縮寫：

```
First   記下舊位置               16:30 在第 1 列
Last    讓版面直接到位            16:30 已經在第 3 列
Invert  用 transform 推回舊位置   看起來還在第 1 列
Play    放手，讓 transform 回到 0 滑到第 3 列
```

```tsx
export function useFlip(list: RefObject<HTMLElement | null>): void {
  const before = useRef(new Map<Element, number>());
  useLayoutEffect(() => {
    const now = new Map([...(list.current?.children ?? [])].map((el) => [el, (el as HTMLElement).offsetTop] as const));
    for (const [el, top] of now) {
      const old = before.current.get(el);
      if (old === undefined || old === top || calm()) continue;
      el.animate({ transform: [`translateY(${old - top}px)`, "none"] }, { duration: 400, easing: "ease-out" });
    }
    before.current = now;
  });
}
```

```text
FLIP：提交後，版面已經在第 3 列，看起來只移動了 0 px；結束時移動了 80 px
```

版面只算一次，中間的過程全部交給 `transform`。兩個細節決定成敗：一定要用 `useLayoutEffect`，否則使用者可能先看到一格新位置（[Ch 15](./15-render-and-commit.md)）；先把位置全部讀完再開始寫，否則就是 Ch 2 的版面抖動。

它有兩個限制：播到一半又排序一次會跳，因為 `offsetTop` 讀的是版面位置，不是當下看到的位置；離場仍然沒有。這時該換工具。

### 三種都要：`<ViewTransition>`

瀏覽器的 View Transition 換了一種思路。先替舊畫面拍照，更新 DOM，再替新畫面拍照，然後在**兩張圖**之間播放動畫。舊元素已經從 DOM 消失也沒關係，它的照片還在。

React 19.3 起，`<ViewTransition>` 把它包成元件：

```tsx
{items.map((x) => (
  <ViewTransition key={x.id}><li>{x.start} {x.title}</li></ViewTransition>
))}
```

哪些更新會觸發？只有**透過 Transition 發生的**（`startTransition`、Suspense、`useDeferredValue`）。一般的 `setState` 不會。這是刻意的：打字要立刻反應，不該等動畫。

舊版瀏覽器沒有這個功能時，更新照常，只是沒有動畫。它適合當成加分，不能拿來傳達唯一的資訊。

## 套到排程板：第一個回報，滑進來的是昨天

直覺的做法是在按鈕上標記方向，讓板子跟著滑：

```tsx
const go = (n: number) => startTransition(() => {
  addTransitionType(n > 0 ? "later" : "earlier");      // 替這次更新貼標籤，選動畫用
  setDate(addDays(date, n));
});
```

後端設 300 毫秒延遲，在動畫開始的那一格讀出標題和格子：

```bash
node ch23/board.ts
```

```text
跟著按鈕動：動畫 1 次（fade-out、from-right）
  動畫開始時，標題「12月3日週四」，格子「供應商來訪（淑芬）、專案週報」
```

標題是週四，隆重滑進來的卻是**週三的會議**。這就是 FE-13，原本只是「格子還沒更新」，加上動畫後變成「系統明確告訴你：新的一天到了，內容在這裡」。動畫是一種宣告，宣告的內容錯了，比沒有動畫更糟。

它還讓等待變長。把動畫放慢到 1.2 秒看得更清楚：

```text
跟著按鈕動，把動畫放慢到 1.2 秒：新一天的請求等動畫播完才送出
跟著資料動，把動畫放慢到 1.2 秒：新一天的請求立刻送出
```

React 會等 View Transition 播完才執行這次更新的 effect，而抓資料的請求正寫在 effect 裡。動畫有多長，資料就晚多久。

修法是把觸發點從「按了」移到「到了」。`ch23/app` 的 `useBookings.ts` 在資料回來時才貼標籤：

```tsx
getBookings(date).then((rows) => {
  startTransition(() => {
    if (date !== shown.current) addTransitionType(date > shown.current ? "later" : "earlier");
    shown.current = date;          // 只決定動畫方向，不影響內容
    setBookings(rows);
  });
});
```

`App.tsx` 再宣告哪種標籤配哪種動畫，其餘一律不動：

```tsx
const SLIDE = { later: "slide-later", earlier: "slide-earlier", default: "none" };

<ViewTransition default="none" update={SLIDE}><Board /></ViewTransition>
```

```text
跟著資料動：動畫 1 次（fade-out、from-right）
  動畫開始時，標題「12月3日週四」，格子「週會、客戶簡報（Kevin）」
別人訂了一筆，疊上 ch17/app：板子沒有滑動
```

現在滑動代表的意思是「這塊內容換成另一天的了」，剛好就是使用者需要知道的事。第二行確認反面：同事訂了一筆，是同一天的小變動，整塊板子不該滑。`default: "none"` 很重要，少了它，每一次資料更新都會套用瀏覽器預設的淡入淡出。

FE-13 並沒有因此修好：等待期間，標題和格子依然對不上。[Ch 28](./28-suspense-concurrency.md) 會處理它：看過的日子，日期和資料在同一次提交裡一起換；沒看過的日子，先把格子換成「正在讀」的佔位，不再拿昨天的格子配今天的標題。

### 動畫讓舊的錯誤現形

寫這個檢查時，第一次跑是失敗的：別人訂了一筆，板子竟然滑了。

```text
別人訂了一筆，v1 的訂閱沒有清理：板子自己滑了起來
```

原因是 FE-09。v1 換日期不會關掉舊的訂閱，別人一改，前一天的 `reload` 也跟著執行，把畫面換回週三，再被週四蓋掉。這件事一直都在發生，只是快到沒人發現。加了動畫，它就變成肉眼可見的左右晃動。疊上 [Ch 17](./17-effects.md) 的修正就消失。

看到動畫亂跳，先別調動畫的參數，先問「為什麼這裡會有一次更新」。

## 第二個回報：第二下沒反應

View Transition 播放時，瀏覽器在整個視窗最上層蓋著照片。預設整頁都被拍進去，所以動畫期間點什麼都點在照片上：

```text
動畫中再按一次「後一天」，瀏覽器預設：停在 12月3日週四
動畫中再按一次「後一天」，motion.css 的兩行：停在 12月4日週五
```

修正在 CSS：

```css
:root { view-transition-name: none; }          /* 不要替整頁拍照，只拍有標記的板子 */
::view-transition { pointer-events: none; }    /* 讓點擊穿過最上層 */
```

兩行缺一不可，實際試過各留一行都沒有用。加上之後，標題列、表單、清單在動畫中都能操作。**正在動的板子本身仍然點不到**，因為它被照片代替了，所以時間要短。這裡用 200 毫秒，是課程選的值，不是規範。

「200 毫秒誰會剛好點到？」連續翻日期的人每次都會。漏掉一次點擊，使用者不會覺得是動畫的問題，只會覺得這個系統不靈敏。

## 第三個回報：頭暈

有前庭方面困擾的人，看到大面積的移動或縮放會不舒服，嚴重的會噁心。作業系統都有「減少動態」的設定，網頁用 `prefers-reduced-motion` 讀到。

寫法有兩個方向。一種是先寫好動畫，再在 `reduce` 時關掉；另一種是**預設沒有動畫，確認使用者沒有要求減少才加上**。本課用第二種，因為忘記寫的時候，結果是少一個動畫，而不是讓人不舒服：

```css
::view-transition-group(*), ::view-transition-old(*), ::view-transition-new(*) { animation: none; }

@media (prefers-reduced-motion: no-preference) {
  ::view-transition-new(.slide-later) { animation: from-right 200ms ease-out both; }
  /* … */
}
```

第一行不能省。React 文件寫明不會替你關掉動畫，而只移除自訂樣式的話，瀏覽器會退回預設的淡入淡出。

```text
系統設定「減少動態」：換日期後，動畫 0 次，格子「週會、客戶簡報（Kevin）」
減少動態，只有 @starting-style：新增 沒有、取消客戶簡報 沒有、依時間排 沒有
減少動態，再加 useFlip：新增 沒有、取消客戶簡報 沒有、依時間排 沒有
減少動態，再加 <ViewTransition>：新增 沒有、取消客戶簡報 沒有、依時間排 沒有
```

第三行要特別留意。`element.animate()` 不受 CSS 媒體查詢管，`useFlip` 裡那個 `calm()` 用 `matchMedia` 自己問，少了它，CSS 寫得再周到也關不掉。審查時搜尋 `.animate(`，每一處都要看得到這個檢查。

「減少」不等於「全部拿掉」。MDN 的例子是把縮放換成溶解。板子換日期可以改成短暫的淡入，仍然傳達「內容換了」，又沒有移動。本課選擇全部關掉，因為標題文字已經說明了日期。WCAG 把這一項（2.3.3）列在最嚴格的 AAA 級，成本卻只有幾行 CSS，沒有理由不做。

## 底層機制：合成執行緒怎麼接手

`transform` 動畫開始時發生的事：

```
主執行緒    算出起點、終點、時間 ─▶ 把元素畫成獨立圖層 ─▶ 交出去
                                                      │
合成執行緒                                             └▶ 每格：算位置、疊圖層、輸出
                                                         （60 Hz 的螢幕每 16.7 毫秒一次）
主執行緒    ◀──────────────────────── 播完了，通知一聲
```

交出去的是一張已經畫好的圖。所以內容不能變：動畫途中改了文字，要回到主執行緒重新繪製。寬高也不行，因為改寬度會讓文字重新換行，圖就不能用了。前面混入 `width` 那一列整組停住，原因在這裡：`transform` 和 `width` 要在同一個時間點對齊，合成執行緒既然做不了其中一個，就整組退回。

獨立圖層要佔記憶體。60 列各自一個圖層，手機上就有感。動畫開始時瀏覽器會自己建立，結束後自己收掉，多半不必寫 `will-change`；真的看到起步頓一下，再對那一個元素加，用完拿掉。

也要提醒：合成執行緒上的動畫順，不代表頁面沒卡。轉圈圈的圖示照樣在轉，按鈕卻沒反應，使用者反而更困惑。順的動畫會掩蓋長任務，診斷要看 [Ch 3](./03-event-loop.md) 的方法，不能看圖示有沒有在轉。

## 對比與取捨

該不該做，先問它回答了哪個問題：

| 動畫回答的問題 | 例子 | 值得嗎 |
|---|---|---|
| 這東西從哪裡來、去了哪裡 | 翻到後一天、詳情從格子展開 | 值得，短一點 |
| 我的動作有沒有被收到 | 按下去的瞬間變色 | 值得，要立刻 |
| 哪裡變了 | 別人剛改的那筆亮一下 | 值得，但每天發生幾十次就會煩 |
| 還在等嗎 | 載入中的脈動 | 等得久才出現 |
| 看起來比較高級 | 整頁元素依序飛入 | 使用者每次都要等它演完 |

判斷頻率：第一次看很棒的動畫，一天看兩百次就是兩百次等待。排程板是整天開著的工具，所以全部壓在 200 毫秒以內，而且打字、選格子、別人的變動都沒有動畫。

| 做法 | 程式量 | 離場 | 中斷 | 播放時能不能操作 |
|---|---|---|---|---|
| CSS `transition`＋`@starting-style` | 幾行 CSS | 沒有 | 順 | 能 |
| 自寫 FLIP | 約 20 行 | 沒有 | 會跳 | 能 |
| `<ViewTransition>` | 元件加 CSS | 有 | 排隊，播完目前這段再接 | 動的那塊不能 |
| 動畫函式庫（未裝，未實測） | 一個相依套件 | 有 | 通常處理得好 | 能 |

需要跟手的拖曳、彈簧效果、複雜的編排時，函式庫才划算。

## 踩雷集錦

1. **動畫跟著點擊，不跟著資料**：畫面賣力演出的是舊內容。先問「動畫開始的那一刻，內容是對的嗎」。
2. **用 `setTimeout(…, 300)` 等動畫結束**：CSS 改成 200 就不同步，使用者開了減少動態就白等。要等，就聽 `animationend`、`transitionend`，或等 `element.animate()` 的 `finished`；而且動畫根本沒開始時，前兩種事件不會來。
3. **測試因為動畫而不穩定**：元素還在移動，點擊會落空。讓測試環境開啟減少動態（Playwright 的 `reducedMotion: "reduce"`），順便檢查了沒有動畫的路徑。
4. **對話框的離場動畫沒有出現**：[Ch 20](./20-component-design.md) 的 `Dialog` 一關就從 DOM 移除，CSS 沒有機會播。要離場，就用 `<ViewTransition>` 包起來，或讓它留在 DOM 裡。
5. **`<ViewTransition>` 外面先包了一層 `<div>`**：進場與離場只在它是最外層時有效。把 `<div>` 移到裡面。
6. **用無限循環的動畫吸引注意**：自動播放、超過五秒的移動，WCAG 2.2.2（A 級）要求能暫停。它也會讓螢幕不停重畫，耗電。

## 進階：再往深一層

### 播到一半又來了更新

React 的 `<ViewTransition>` 不會在中途換掉。文件的說明是：A 到 B 還在播，這時又更新到 C、再到 D，等 A 到 B 播完，下一段直接從 B 走到 D。中間的 C 沒有自己的動畫。好處是不會閃，代價是連續操作時，畫面會落後一段動畫的時間。時間越短，落後越少，這是另一個要短的理由。

### 共用元素

給兩個不同位置的 `<ViewTransition>` 同一個 `name`，一個消失、一個出現，瀏覽器就讓前者變形成後者。例如點一格預約，那個色塊放大成詳情。名稱在同一時間必須唯一，兩個一樣會出錯，所以用 `` `booking-${id}` `` 這種帶編號的名字。只在真的要連結兩個元素時才給名稱。

### 跨頁也能做

多頁網站不需要 JavaScript 也能有換頁動畫：兩個頁面都寫 `@view-transition { navigation: auto; }`。它在 2026-12 才進入所有主要瀏覽器。以前「要有換頁動畫，所以做成 SPA」這個理由，現在更站不住了（本課未實測）。

## 動手練習

1. **先猜再跑**。在 `jam.ts` 加一個方塊，動畫同時改 `transform` 和 `opacity`。它會停嗎？再把 `opacity` 換成 `background-color`。

   <details>
   <summary>參考解答</summary>

   加 `opacity` 照常移動，兩個都是合成執行緒做得到的。換成 `background-color` 就停住了，雖然顏色不影響版面，在 Chromium 161 上它仍然要主執行緒重新繪製。別的瀏覽器、以後的版本可能不同，所以值得帶走的是這支腳本，不是這張表。

   </details>

2. **弄壞它**。拿掉 `ch23/app/src/App.tsx` 裡 `SLIDE` 的 `default: "none"` 和元件上的 `default="none"`，跑 `node ch23/board.ts`。哪一項檢查變紅？

   <details>
   <summary>參考解答</summary>

   一項都沒有變紅，連「別人的變動不觸發換頁動畫」也是綠的。原因在 `motion.css`：它的第一條規則把所有 View Transition 的動畫都設成 `none`，只有兩個有名字的類別例外，所以畫面上看不到動畫。兩層保險都要拿掉，才會看到預設的淡入淡出。

   但瀏覽器仍然會拍照、仍然有一瞬間不能點。`default="none"` 讓 React 根本不啟動這次動畫，CSS 只是讓它看不見，兩者不等價。

   </details>

3. **設計判斷**。產品想在「別人剛訂走一格」時提示怡君。提出一個動畫，並說明：觸發點、持續時間、減少動態時怎麼辦、每小時發生三十次時怎麼辦。

   <details>
   <summary>參考解答</summary>

   一種做法：新出現的那一塊，底色從亮色淡回正常，約一秒，只改 `opacity`（用疊在上面的偽元素）。觸發點是即時事件帶來的新預約，不是整批重抓，否則換日期時每一塊都會亮。減少動態時可以保留，因為沒有移動；也可以改成靜態的外框，幾秒後消失。

   一小時三十次就不該每筆都亮。只提示和怡君目前選的時段有關的變動，其餘安靜更新。這題沒有標準答案，但沒回答頻率的提案就不完整。

   </details>

## 本章重點整理

- 只改 `transform`、`opacity`，並一次交代完整條路線，主執行緒卡住也不會停；混進一個別的屬性就全部退回。
- 會被反覆切換的用 `transition`，它從目前位置接著走；`@keyframes` 會跳回劇本開頭。
- 動畫是宣告。讓它跟著資料發生，不要跟著點擊。
- View Transition 播放時預設整頁點不到，兩行 CSS 可以放開其餘的部分。
- 預設沒有動畫，確認使用者沒要求減少動態才加；`element.animate()` 要自己檢查。

## 自我檢核

- [ ] 看到一段動畫程式，能說出主執行緒卡住時它會不會停
- [ ] 能解釋 FLIP 為什麼只重算一次版面
- [ ] 能指出「按下就滑動」在資料還沒到時的兩個後果
- [ ] 能說明為什麼只用 CSS 媒體查詢關不掉 `element.animate()`
- [ ] 能否決一個動畫提案，並用頻率或它回答的問題當理由

## 延伸閱讀

- **[`<ViewTransition>`](https://react.dev/reference/react/ViewTransition)** — React 官方文件
  - **讀哪裡**：「Caveats」、「How does `<ViewTransition>` work?」，再看共用元素的例子
  - **學到什麼**：React 在背後替你安排的順序，以及哪些更新會觸發
  - **前提知識**：[Ch 14](./14-mini-react-hooks.md) 的 Transition 概念
- **[How to create high-performance CSS animations](https://web.dev/articles/animations-guide)** — web.dev
  - **讀哪裡**：全篇不長，留意用開發者工具確認有沒有觸發版面的步驟
  - **學到什麼**：替現有動畫做檢查的流程
  - **前提知識**：[Ch 2](./02-browser-rendering.md)
- **[@starting-style](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@starting-style)** — MDN
  - **讀哪裡**：「Description」與 popover 的例子
  - **學到什麼**：留在 DOM 裡的元素怎麼用 `allow-discrete` 做離場，本章沒有展開
  - **前提知識**：會寫 `transition`
- **[Understanding SC 2.3.3: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)** — W3C
  - **讀哪裡**：「Intent」與「Benefits」
  - **學到什麼**：哪些動態會造成不適，什麼算「必要的動畫」
  - **前提知識**：無

到目前為止，排程板只在一個地方、用一種語言、給同一個時區的人看。怡君的同事下週要從洛杉磯連線，打開畫面，日期少了一天。

→ [Ch 24 — 國際化：語言、時區與日期](./24-internationalization.md)

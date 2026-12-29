# 練習 F — 渲染策略與大小預算

> **目標**：把 Ch 31–35 學到的東西拼起來。替三種頁面各選一種渲染方式並寫下理由，再實作其中一頁：伺服器產生 HTML、瀏覽器拿到最少的 JavaScript。完成後，你說得出每一種選擇付了多少、在什麼情況下該改變主意。

> **環境**：`lab/practice-f/`、React 19.3.1、Vite 8.4.6、Node 26、Chromium 161、axe-core 4.14.1。大小都是 gzip 等級 6、1 kB = 1000 bytes，量的是這個練習自己的頁面，不是排程板。**沒有用 Next.js 這類正式框架、Chromium 以外的瀏覽器或真的報讀軟體測過。** 文件查證日是 2026-12-29。

## 背景與動機

北辰設計的會議室開始租給樓上的公司用。產品決定加一頁公開的「會議室介紹」：有哪幾間、坐得下幾個人、怎麼到、今天哪些時段有人。櫃台把連結貼在回信裡，對方點進來看，不用登入。

阿哲的第一個想法是在排程板加一條路由。元件現成，半天就好。連結寄給淑芬試看，回來三個問題：

- 手機上先白了一陣子才出現字。訪客一輩子可能只看這頁一次，卻要先下載整個排程板的程式。
- 淑芬在瀏覽器按「檢視原始碼」，看到「客戶簡報」和 Kevin 的名字。畫面只寫「15:00–16:00 有人使用」，其他欄位跟著資料一起送出去了。
- 總機在公告欄填了一段帶角括號的字，整頁的篩選從此按不動。

這三件事分別屬於渲染策略、公開資料和注入。它們在同一頁上同時發生，所以放在同一個練習。

### 和前面的決定是什麼關係

課程已經替案例做過選擇：排程板維持純瀏覽器、不用 Server Components（[Ch 31](./31-ssr-hydration-streaming.md)、[Ch 32](./32-server-components.md)），公開介紹頁用現有後端的樣板（[Ch 45](./45-choosing-a-framework.md)）。**那是課程的選擇，不是這一題的標準答案。** 你可以選別的，檢查器不看你選了哪一種。這裡的起點用 React 產生 HTML，是為了練習伺服器渲染與水合；你要把 React 拿掉也行。

## 先建立直覺

買一張桌子，有三種寄法。

```
  純瀏覽器         寄零件＋工具箱            到家自己組，組好之前沒有桌子
  伺服器＋水合     寄組好的桌子＋工具箱      馬上能放東西；工具箱到了才能調高度
                   ＋同一套零件的清單
  伺服器＋小程式   寄組好的桌子＋一支扳手    馬上能放東西；扳手只會轉那一顆螺絲
```

工具箱就是 React。它的重量是固定的，組一整張桌子和轉一顆螺絲，寄的是同一箱。整天都在改裝桌子的人，工具箱很值得；只想放杯咖啡的人，門口多了一箱用不到的東西。

水合那一列還有一個容易漏看的成本：桌子已經組好了，仍然要附上零件清單，因為 React 要拿清單逐一對照。頁面的內容因此送了兩次，一次是 HTML，一次是資料。

類比失準的地方：桌子寄一次用十年，網頁是每位訪客、每次改版都寄一次。瀏覽器的快取讓常來的人省下重寄，對第一次來的人沒有幫助。所以「這頁的人是不是常客」會直接改變答案。

## 任務規格

### 第一部分：替三種頁做決定

先看事實，再選做法。數字與情境都是虛構的。

| | 排程板 | 會議室介紹 | 每週報表 |
|---|---|---|---|
| 誰、怎麼進來 | 怡君等代訂的人，登入 | 訪客，從回信或搜尋結果 | 淑芬，登入，每週一 |
| 一次用多久 | 整天開著，操作上百次 | 一兩分鐘，多半只來一次 | 五分鐘，常常列印 |
| 資料多久變一次 | 隨時，要看到別人的變動 | 說明幾個月一次，今天的占用隨時 | 一週過完就不變 |
| 不換頁的互動 | 日期、搜尋、選取、預約，互相牽動 | 用人數篩選，一個 | 切換週次 |
| 資料能不能公開 | 不能 | 部分欄位可以 | 不能 |
| 現況 | 靜態檔案 | 還沒有 | 排程板裡的按鈕，程式 22.2 kB（[Ch 35](./35-code-splitting.md)） |

寫成 `DECISION.md`，內文大約 200 字（檢查器收 150 到 350 字，一個英文單字算一個字）。格式固定，機器才讀得懂：

```markdown
- 預算：<數字> kB            ← 介紹頁的 JavaScript 上限，由你訂

## 排程板
選了什麼、根據哪一條事實。

推翻條件：看到什麼就改變主意。

## 會議室介紹
…
## 每週報表
…
```

### 第二部分：實作介紹頁

```bash
cd web/modern_frontend/lab
cp -R practice-f/starter practice-f/my-site
node practice-f/play.ts practice-f/my-site      # http://127.0.0.1:8736/rooms
node practice-f/check.ts practice-f/my-site     # 做完一步就跑一次
```

你的目錄要有 `site.ts`，匯出 `open({ load, mode })`，回傳 `{ handler, publicDir }`。型別在 `practice-f/contract.ts`。檢查器扮演資料庫：`load()` 回傳完整的會議室與預約，包含主旨和人名。其餘檔案怎麼放都可以。`kit.ts` 給了兩個現成的函式，`bundle()` 打包瀏覽器端，`loadModule()` 讓 Node 能載入 `.tsx`，不想用就不用。

**頁面內容**（`GET /rooms`）：

| 要有什麼 | 檢查器怎麼找 |
|---|---|
| 一個 `<h1>`、`<title>`、中文的 `lang` | 標籤 |
| 今天的日期 | 文字「12月2日」，後面接什麼都可以 |
| 每間一塊：名稱、人數、設備、怎麼到、公告、今天的占用時段 | `data-room="taipei"` 這樣的屬性 |
| 人數篩選，沒有 JavaScript 也能送出 | 表單裡的 `<input name="people">` 與送出按鈕 |
| 符合幾間；一間都沒有時說明 | `<output>` 或 `role="status"` |
| 地圖連結，只接受 `https:` 開頭的網址 | 那一塊裡的 `<a>` |

**行為**：

1. **無 JavaScript 可讀、可用**。內容都在 HTML 裡，篩選靠表單送出 `?people=8`。
2. **網址是外部輸入**。`abc`、`-3`、空白都當成沒有篩選，不能出錯。
3. **有 JavaScript 時更順**。打字就篩選，不重新載入；網址跟著變，重新整理結果相同。
4. **程式晚到也不吃字**。JavaScript 到達之前打的字，到達之後要生效；標題與輸入框必須是伺服器給的那幾個元素，不能整頁換新的。
5. **水合零警告**。`mode` 是 `"development"` 時要交出開發版。瀏覽器會在台北，也會在洛杉磯的窄螢幕上；伺服器在檀香山。沒有水合就自然沒有警告。
6. **同一份資料產生同一份 HTML**，一個位元組都不差（CSP 的 nonce 除外）。這樣才能快取。
7. **每個請求都呼叫 `load()`**，不要自己存起來。同時來的請求不能互相影響。
8. **`load()` 丟例外時**回 5xx 與一頁看得懂的中文，不能露出例外的內容，下一個請求要能恢復。

**安全**：

- 主旨、預約人、代訂對象不能出現在任何送到瀏覽器的東西裡，HTML、程式、資料都算。
- 名稱、設備、公告、怎麼到，填什麼就原樣顯示什麼。網址帶進來的東西也一樣。

**大小**：打開頁面、什麼都不按，下載的 JavaScript 總量要同時符合三件事：

- 不超過你自己訂的預算。
- 不超過 75 kB，也就是排程板首頁的上限。公開頁沒有理由比它重。
- 預算不能比實際大太多，最多是實際的 1.2 倍再加 1 kB。[Ch 35](./35-code-splitting.md) 說過理由，太鬆的上限等於沒有。

寫在 HTML 裡的 `<script>` 也算，包括放在裡面的 JSON。

### 不可以

加裝套件；用 `any` 或 `@ts-ignore` 讓型別閉嘴；修改 `practice-f/` 底下給好的檔案。

## 期望輸出範例

起點只有標題和日期，三項通過（節錄）：

```text
失敗  關掉 JavaScript 也讀得到全部內容：[data-room] 看得到的要有 taipei、tokyo、seoul，實際 沒有
失敗  關掉 JavaScript 也能用表單篩選：找不到 <input name="people">
通過  主旨與人名沒有送到瀏覽器：看了 1 個回應
3/17 通過
```

那三項綠燈不要高興得太早。什麼都沒做的頁面，當然不會洩漏東西。等你開始放資料，它們才開始有意義。

全部完成時最後一行是 `17/17 通過`，倒數第二行會說出你付了多少。

## 如果你卡住了

1. **不知道先決定還是先實作**：先寫決策的草稿，預算空著。做完介紹頁再回頭改，你會有一個真的數字可以寫。
2. **樣式沒有套用**：`main.tsx` 匯入的 CSS 會被打包成另一個檔案，網址在 `bundle()` 回傳的 `css` 裡，要由你寫進 `<head>`。
3. **水合之後整頁換掉了**：瀏覽器那邊的 `hydrateRoot(document, …)` 拿到的資料，必須和伺服器用的一模一樣，包括 CSS 的網址。資料要跟著 HTML 送過去。
4. **日期在洛杉磯少一天**：`new Date("2026-12-02")` 是 UTC 的午夜。讀和寫用同一個時區（[Ch 24](./24-internationalization.md)）。
5. **先打的 8 沒有生效**：程式到達時，輸入框裡已經有字，但沒有事件會通知你。誰知道那個字？
6. **篩選一直說沒有變**：先在瀏覽器的主控台看有沒有例外。放在 HTML 裡的 JSON 讀不出來時，後面全部不會執行。
7. **預算超過，但自己的程式很短**：看是誰佔的。如果答案是 React，改短自己的元件沒有用。

## 實作步驟建議

### Step 1：決定什麼可以公開

先寫一個純函式，收 `load()` 的結果，回傳這頁要用的欄位。**一欄一欄列出來**，不要用 `{ ...room }`：資料庫下個月多一欄「押金帳號」時，展開的寫法會自動把它公開。

占用時段本身也是資訊。「Tokyo 每週三下午都有人」對競爭對手可能有意義。這一題規定要顯示，真的專案要去問決定的人。

### Step 2：只用伺服器，做到關掉 JavaScript 也能用

先不要碰 `main.tsx`。把內容、表單、`?people=` 都做好。這時大部分項目應該是綠的，而瀏覽器還沒有收到你的任何一行程式。

在這裡停一下，看看頁面。剩下的工作是「不用重新載入」這一件事，它值多少 kB？

### Step 3：讓篩選不必重新載入

兩條路：

- **水合**：瀏覽器載入同一份元件，篩選是 state。以後互動變多，寫法不變。
- **不水合**：用幾行程式操作伺服器已經給的 HTML。[React 文件](https://react.dev/reference/react-dom/server/renderToStaticMarkup)寫明 `renderToStaticMarkup` 的輸出不能水合，適合完全不互動的頁面。這裡的互動由另外幾行程式負責，不歸 React 管。

有第三條路：篩選時向伺服器要新的 HTML，換掉清單。規則只寫在一個地方，代價是每次都要等網路。

### Step 4：處理早到的人

[Ch 31](./31-ssr-hydration-streaming.md) 量過，水合之前打的字會留在輸入框裡，state 卻不知道。檢查器會把你的 JavaScript 攔住，先打 8，再放行。

### Step 5：餵壞資料

自己先試：把公告改成 `</script><script>alert(1)</script>`，再改成 `<!--<script>`。第二個沒有要執行任何東西，卻可能更難查。[HTML 規格](https://html.spec.whatwg.org/multipage/scripting.html#restrictions-for-contents-of-script-elements)說明了原因：因為歷史因素，`<script>` 裡一旦出現 `<!--` 和 `<script`，後面第一個 `</script>` 就不會結束這個區塊。你的資料會把後半頁一起吞掉。

### Step 6：量，然後回頭改決策

跑檢查器，把數字填進預算。如果你選了水合，這時手上有一個具體的問題可以問：多出來的那些 kB，換到了什麼？答不出來就改實作，答得出來就寫進 `DECISION.md`。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（示範，兩種取向都通過，不是唯一的寫法）</summary>

完整檔案：`lab/practice-f/hydrate/` 是整頁水合，`lab/practice-f/enhance/` 是不水合。兩份的決策紀錄也刻意選得不同。

**共用：公開的欄位與外部輸入**（`hydrate/public.ts`）

```ts
export function toPublic({ now, rooms, bookings }: Input): Listing {
  const today = now.slice(0, 10);
  return {
    today,
    rooms: rooms.map((r) => ({
      id: r.id, name: r.name, capacity: r.capacity, equipment: r.equipment, directions: r.directions, note: r.note,
      mapUrl: URL.parse(r.mapUrl)?.protocol === "https:" ? r.mapUrl : null, // javascript: 開頭的網址點了會執行
      busy: bookings.filter((b) => b.room === r.id && b.date === today).map((b) => `${b.start}–${b.end}`).sort(),
    })),
  };
}

/** 網址和輸入框都是外部輸入：只認 1 到 999，其他一律當成沒有篩選。 */
export function parsePeople(text: string | null): number | null {
  const n = /^\d{1,3}$/.test(text?.trim() ?? "") ? Number(text) : 0;
  return n > 0 ? n : null;
}
```

**取向一，整頁水合**。伺服器端（`hydrate/site.ts`）：

```ts
try {
  // 這個請求需要的東西全部放在區域變數，不放模組層級
  const data: PageData = { ...toPublic(await load()), people: parsePeople(url.searchParams.get("people")), css: client.css };
  await new Promise<void>((done, failed) => {
    const { pipe } = renderToPipeableStream(page(data), {
      bootstrapModules: [client.js],
      onShellReady() { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); pipe(res); done(); },
      onShellError: failed,
    });
  });
} catch {
  res.writeHead(500, { "content-type": "text/html; charset=utf-8" }); // 原因該送到記錄系統，不該給訪客看
  res.end(SORRY);
}
```

元件（`hydrate/src/Page.tsx`，節錄）：

```tsx
<Finder rooms={data.rooms} people={data.people} />
…
<script id="page-data" type="application/json" dangerouslySetInnerHTML={{ __html: safeJson(data) }} />
```

```tsx
function Finder({ rooms, people }: { rooms: PublicRoom[]; people: number | null }) {
  const [want, setWant] = useState(people);
  const box = useRef<HTMLInputElement>(null);
  const shown = rooms.filter((r) => fits(r.capacity, want));

  function search(text: string) {
    const next = parsePeople(text);
    setWant(next);
    remember(next); // history.replaceState，把篩選寫回網址
  }
  useEffect(() => {
    const early = box.current?.value ?? ""; // 程式到達之前就打好的字，只有 DOM 知道
    if (parsePeople(early) !== people) search(early);
  }, [people]);

  return (
    <>
      <form method="get" action="/rooms">
        <label htmlFor="people">幾個人要用</label>
        <input ref={box} id="people" name="people" inputMode="numeric" autoComplete="off" defaultValue={people ?? ""} onChange={(e) => search(e.target.value)} />
        <button>篩選</button>
      </form>
      <output>{countText(shown.length)}</output>
      {shown.map((r) => <Card key={r.id} room={r} />)}
    </>
  );
}
```

`safeJson` 與 `formatDate` 直接用 `ch31/src/data.ts` 的。

**取向二，不水合**。HTML 由 `renderToStaticMarkup` 產生，每一間都在裡面，不符合的加上 `hidden`。瀏覽器拿到的程式就這些（`enhance/src/filter.ts`）：

```ts
const box = document.querySelector<HTMLInputElement>("#people"), status = document.querySelector("output");
const cards = [...document.querySelectorAll<HTMLElement>("[data-room]")];

function apply(input: HTMLInputElement): void {
  const people = parsePeople(input.value);
  for (const c of cards) c.hidden = !fits(Number(c.dataset.capacity), people);
  if (status) status.textContent = countText(cards.filter((c) => !c.hidden).length);
  remember(people);
}
if (box) {
  box.addEventListener("input", () => apply(box));
  if (box.value !== box.defaultValue) apply(box); // 程式到達之前就打好的字
}
```

**兩份決策紀錄**（節錄，全文在各自的 `DECISION.md`）：

| | `hydrate/` | `enhance/` |
|---|---|---|
| 排程板 | 純瀏覽器。第一眼慢一秒，一天只發生一次 | 伺服器先產生再水合。假設大家集中在早上九點打開；介紹頁也已經要值班一台 Node |
| 會議室介紹 | 水合，上限 72 kB。假設下一季要加預約申請表，想和排程板共用元件 | 小程式，上限 1 kB。互動只有一個，沒有程式時由表單接手 |
| 　推翻條件 | 三個月後申請表還沒做 | 要手動同步三處以上的畫面 |
| 每週報表 | 每週一產生一次靜態 HTML | 放進排程板當一個路由，程式切開 |

兩份對排程板的答案相反，都站得住，因為引用的事實不同。`enhance/` 那份還寫了要量什麼：上線後和純瀏覽器差不到 0.3 秒，就退回去。

**解答說明**

**輸入框不受控。** 用 `value={…}` 的寫法，程式晚到時 state 是空的，畫面上卻有字，兩邊從第一秒就不一致。`defaultValue` 承認「這個框一開始歸瀏覽器管」，掛載後再讀一次。這是 effect 的正當用途，外部系統就是使用者已經改過的 DOM。

**`toPublic` 在伺服器執行，不在元件裡。** 如果把整筆預約傳進元件，再由元件決定不顯示主旨，畫面一樣正確，資料卻已經隨著水合用的 JSON 送出去了。淑芬看到的就是這個。

**地圖網址不靠 React 擋。** React 19 看到 `javascript:` 開頭的 `href` 會換成一段丟出錯誤的程式，不會執行原本的內容，但訪客得到的是一個按了沒反應的連結。先檢查，不合格就不放連結，換成別的樣板時規則也還在。

**`catch` 裡什麼都沒記錄**，因為這是練習。真的上線一定要把例外送到記錄系統（[Ch 42](./42-error-monitoring.md)），否則你只知道有一頁壞了。

</details>

## 三種寫法各付了多少

同一頁、同樣通過 17 項，`run.sh` 量到的大小：

| 寫法 | JavaScript | 其中寫在 HTML 裡的 | HTML 全文 |
|---|---|---|---|
| 整頁水合 | 69.0 kB | 0.4 | 1.1 kB |
| React 當樣板＋小程式 | 0.5 kB | 0 | 0.9 kB |
| 字串樣板＋向伺服器要 HTML | 0.4 kB | 0.4 | 1.3 kB（含樣式） |

起點是這個練習的三間會議室、每個檔案各自以 gzip 等級 6 計算；假後端沒有真的壓縮傳輸。真的網站若用 Brotli 或別的等級，數字會變。

三個讀法：

**差距幾乎全是 React。** 你可能會想「那我只水合篩選那一塊就好」。我另外量過這種寫法：68.6 kB，少了 0.4。工具箱的重量和要修的東西多大無關。把水合範圍縮小，省的是執行時對照的工作，不是下載。

**介紹頁的水合版和整個排程板差不多重。** 排程板把報表切出去之後，首頁是 71.0 kB（v1 加上 Ch 35 的修改）。同樣付 70 kB 左右，排程板換到一整天的操作，介紹頁換到一個可以用表單代替的篩選。

**Server Components 在這裡也省不到。** Ch 32 的小板子用 RSC 是 76.8 kB，因為瀏覽器仍然要有 React 和讀取 Flight 的程式。它省的是「你的元件與套件」，而這一頁幾乎沒有這種東西。我沒有替介紹頁做 RSC 版，這是從 Ch 32 的數字推論的。

[web.dev 的渲染策略總覽](https://web.dev/articles/rendering-on-the-web)開頭就建議先考慮伺服器渲染或靜態渲染，而不是整頁重新水合。這張表說明了原因，也說明了例外：如果介紹頁下一季真的會長出一張複雜的申請表，現在就付這 69 kB 可以是合理的投資。差別在於你有沒有寫下「沒長出來就拿掉」。

## 決策紀錄怎麼自己評

檢查器只看格式，看不出理由好不好。寫完用這四題問自己：

1. **刪掉方案的名字，理由還成立嗎？** 「因為 SSR 比較快」換成哪一頁都能用，等於沒有理由。「訪客多半只來一次」只適用於介紹頁。
2. **引用的事實查得到嗎？** 上面的表格就是出處。用到表格外的假設，要寫明是假設。
3. **推翻條件看得見嗎？** 「需求改變時」誰都無法判斷。「連續兩週有人回報手機打不開」可以。
4. **寫出代價了嗎？** 每種選擇都有一欄是輸的。沒寫出來，代表還沒找到，不代表沒有。

再請一位同事只讀這一頁，然後說出你在什麼情況下會改變主意。對方說得出來才算寫完。

## 測試用例

| 操作 | 預期 | 說明 |
|---|---|---|
| 關掉 JavaScript 打開 `/rooms` | 三間都在，寫著 12月2日 | 伺服器的時區是檀香山 |
| 關掉 JavaScript，填 8、按篩選 | 網址變成 `/rooms?people=8`，剩 Tokyo | |
| `?people=99` | 沒有任何一間，有一句說明 | |
| `?people=abc`、`?people=-3` | 三間都在，HTTP 200 | `Number("abc")` 是 `NaN`，比大小永遠是 `false` |
| 打 8，再重新整理 | 仍是 Tokyo，輸入框是 8 | |
| 攔住程式，打 8，放行 | Tokyo；標題與輸入框是原來的元素 | |
| 公告是 `</script><script>…` | 原樣顯示，沒有執行 | |
| 公告是 `<!--<script>請走側門` | 原樣顯示，篩選照常能用 | |
| 怎麼到是 `押金 $'500，$& 找總機` | 原樣顯示 | 見下方說明 |
| 地圖是 `JavaScript:…` 或「還沒填」 | 那一間沒有連結 | |
| 八個請求同時來，`load()` 有快有慢 | 各自拿到自己的篩選結果 | 模組變數會串戶 |
| `load()` 丟出例外 | 5xx 與中文說明；下一個請求正常 | |

`$'` 那一列容易讓人意外。`樣板.replace("<!--rooms-->", html)` 看起來只是換字，但第二個參數是字串時，[`$'` 和 `$&` 有特殊意義](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/replace)：前者會插入「標記後面的全部內容」。於是一句押金說明，讓半個頁面出現兩次。改成傳函式 `() => html` 就沒有這個問題。

### 檢查器自己可靠嗎

```bash
node practice-f/teeth.ts            # 27 種壞法＋三份合理的寫法
node practice-f/teeth.ts --leaks    # 另外跑四種「壞了卻全綠」的
```

**該紅的有沒有紅。** 27 種壞法各自指定要由哪一項發現：

```text
同上，而且 site.ts 不理會 mode
  水合零警告｜mode 是 development，瀏覽器卻拿到正式版的 React，不一致時不會有警告
createRoot 直接蓋過伺服器的 HTML
  程式晚到｜標題或輸入框被換成新的元素，伺服器的 HTML 等於白做
目前的篩選放在模組變數
  同時來的請求不會混在一起｜「/rooms?people=8」同時送出時，拿到的和單獨送出時不同
27 種壞法都抓得到
```

第一種值得多說一句。屬性不一致時，正式版的 React 不回報也不修（Ch 31），所以檢查器一定要用開發版看。但如果 `site.ts` 忽略 `mode`、永遠交出正式版，「沒有警告」就變成假的綠燈。檢查器因此會先確認拿到的 React 真的有能力發出警告。

**不該紅的有沒有紅。** 三份取向不同的寫法要全綠：不水合的 `enhance/`；完全不用 React、停止打字 0.4 秒後向伺服器要 HTML 的 `plain/`；以及水合版加上嚴格 CSP、Suspense 邊界與 Transition 的變體。

寫檢查器時，兩個方向各出過一次錯：

- **漏抓**。我把 `</script><script>…` 和 `<!--<script>` 放在同一頁測，結果直接用 `JSON.stringify` 的版本全綠。兩段字剛好互相抵銷：前面的 `<!--<script>` 讓解析器進入特殊狀態，後面的 `</script>` 就關不掉區塊，攻擊沒有發生，資料也剛好完整。分開測，兩個洞都抓得到。攻擊字串堆在一起，不會比較嚴格。
- **誤擋**。第一版每隔零點幾秒重打一次 8，直到清單改變。遇到「停止打字 0.4 秒才篩選」的寫法，它一直打斷人家，永遠等不到。改成等待時間逐次加倍後才公平。

**已知的漏洞。** 這四種我故意弄壞過，17 項仍然全綠：

| 壞法 | 為什麼看不到 | 怎麼補 |
|---|---|---|
| 屬性不一致，再加上 `suppressHydrationWarning` | 警告被關掉，正式版又不修 | 搜尋這個字，每一處都要有理由 |
| 只有 `localStorage` 存過深色設定的人才不一致 | 檢查器的瀏覽器沒有這筆資料 | 把你用到的每個瀏覽器狀態列出來，各跑一次 |
| 打開兩秒後才下載大套件 | 只量到網路安靜下來為止 | 改看 Ch 35 `budget.ts` 的 `everything()`，算全部的檔案 |
| 把人名編碼成 base64 再送出 | 只比對原文 | 審查 `toPublic` 這種函式，比掃描輸出可靠 |

**會被誤擋的合理寫法。** 檢查器為了單純，拒絕了幾種真實世界的好做法。你如果選了它們，紅燈不代表你錯：

- 伺服器自己把 `load()` 的結果存一分鐘。介紹頁很適合這樣做，但檢查器每一項都會換資料。
- HTML 裡印出「頁面產生時間」。它讓兩次輸出不同，被當成不穩定。
- 日期寫成「12/2」，或按下按鈕才篩選而不是打字就篩選。

**完全沒有測的事**：

| 沒測 | 為什麼重要 |
|---|---|
| 決策的內容、它和實作是否一致 | 紀錄寫「不水合」、程式卻水合了，檢查器不會發現 |
| Safari、Firefox、真的手機 | 執行 69 kB 的程式，平價手機要的時間不同 |
| 真的報讀軟體、深色與窄螢幕的 axe | 只在台北的桌機尺寸跑過 axe |
| CSS、圖片、字型的大小 | 這頁還沒有照片。放上去之後，它們多半比程式重 |
| 快取標頭與 CDN | 沒有檢查 `Cache-Control`；舊 HTML 指到已刪除的檔案這種事也看不到 |
| 正式框架 | Next.js 等會替你做掉一部分，也會帶來自己的限制 |

這裡沒有任何一項用時間判斷快慢。大小和次數在忙碌的機器上也一樣；等待畫面改變時，檢查器會反覆看好幾秒才放棄，機器慢只會讓它跑久一點。

## 延伸挑戰（加分）

- **補一個漏洞**：替檢查器加一項「把 `localStorage` 的 `theme` 設成 `dark` 再檢查水合」。先確認兩份解答通過，再把 `teeth.ts` 裡對應的那個壞法從漏洞清單移到要抓到的清單。兩邊都做到才算數。
- **加上快取**：回應加 `Cache-Control: public, s-maxage=60`。寫下三件事：占用時段最多會錯多久、部署新版時舊 HTML 指到的 JavaScript 還在不在、`?people=` 會讓快取裡有幾份。
- **做報表頁**：照你的決策實作 `/report`。要能列印、換週次、網址可以分享，而且不能讓介紹頁多下載任何東西。
- **用 RSC 重做**：用 [Ch 32](./32-server-components.md) 的 `buildRsc()` 做同一頁，只把篩選標成 Client Component，看看大小是不是和我的推論一樣。

## 自我檢核

- [ ] `node practice-f/check.ts practice-f/my-site` 顯示 17/17 通過
- [ ] 能替三種頁各說出一個決定、它根據的事實，以及什麼會推翻它
- [ ] 能解釋為什麼「只水合一小塊」幾乎沒有減少下載量
- [ ] 能說出屬性不一致為什麼要用開發版檢查，以及開發版也看不到的一種情況
- [ ] 看到 `JSON.stringify` 或字串 `replace` 出現在 HTML 樣板旁邊，知道各要問什麼
- [ ] 有人說「畫面上沒有顯示，所以沒有外洩」，知道要去哪裡看
- [ ] 能說出自己的實作和兩份參考解答的差異，並解釋各自的取捨

這個練習的 17 項檢查，有的看原始 HTML，有的要開瀏覽器，有的要開兩種瀏覽器。每一項都有更便宜或更貴的做法。下一章把這件事講清楚：一個錯誤，該放在哪一層去抓。

→ [Ch 36 — 測試金字塔：單元、元件與整合](./36-testing-pyramid.md)

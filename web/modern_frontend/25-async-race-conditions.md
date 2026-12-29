# Ch 25 — 非同步與競態：後到的不一定是新的

> **目標**：看到一段抓資料的程式，能列出回應可能的到達順序，指出哪幾種會讓畫面出錯；能用取消、忽略或序號修好，也能處理讀和寫、寫和寫交錯的情況。

> **環境**：`lab/ch25/`、React 19.3.1（正式版）、Chromium 161、Node 26.11。到達順序由假後端控制，結果可以重現；標「約」的秒數每次不同。

## 為什麼需要這個？

星期五早上，怡君走進會議室，發現裡面有人。前一天查的時候，畫面標題寫 12 月 4 日，格子裡卻是 12 月 3 日的會議。這是 FE-01：

```bash
node tools/repro.ts FE-01
```

```text
FE-01 重現  連按兩次「後一天」，慢的舊回應蓋掉新的
      畫面日期 2026-12-04，格子裡是 週會、客戶簡報（Kevin）
1/1 條重現
```

這種錯最麻煩的地方是不容易遇到。[Ch 37](./37-end-to-end-testing.md) 用實驗的網路條件跑同一條測試，v1 每四次錯一次，其他三次都正常。開發的人按兩下，沒看到，單子就以「無法重現」結案。

出事的程式只有兩行：

```ts
const reload = useCallback(() => {
  getBookings(date).then(setBookings);
}, [date]);
useEffect(reload, [reload]);
```

每換一天就發一個請求，**誰的回應到了就用誰的**。它暗中假設回應會照送出的順序回來，但沒有人保證過這件事。12 月 3 日的查詢碰上慢的那台機器，或封包在路上重送一次，順序就反過來了。

兩件事同時進行，結果取決於誰先完成，這叫**競態**（race condition）。

## 先建立直覺

朋友在環島，每到一站寄一張明信片給你。你把**剛收到的那張**貼在冰箱上，想知道人在哪裡就看冰箱。

```
 寄出    花蓮 ────────────────▶ 週五到   ← 最後貼上去的
              台東 ─────▶ 週三到
                   高雄 ───▶ 週四到
 冰箱    週三「台東」→ 週四「高雄」→ 週五「花蓮」     人其實在高雄
```

週五那張沒有寫錯，它只是舊的。冰箱出錯，是因為你用**收到的時間**決定新舊，沒有看郵戳。

三種改法：

- **忽略**：知道人到了高雄，之後再收到花蓮的，看一眼就丟。
- **取消**：打電話請郵局把花蓮那張攔下來，不必送了。
- **看郵戳**：每張編號，只貼號碼最大的。

類比失準的地方：明信片是朋友主動寄的，你不知道總共幾張。網頁裡每個回應都是你自己問來的，所以你一定知道最後問的是哪一天。答案一直在手上，只是 v1 沒有拿來比對。

## 核心：把 6 種順序全部排一遍

打開頁面抓 12/2，按兩次「後一天」抓 12/3 與 12/4。三個請求有 3! ＝ 6 種到達順序。與其按很多次碰運氣，不如讓假後端先扣住三個請求，再照指定的順序一個一個放行：

```bash
node ch25/orders.ts
```

```text
-- 標題停在 12/4，最後格子裡是哪一天
到達順序｜不處理｜忽略｜取消｜序號｜只往前
12/2 → 12/3 → 12/4｜12/4｜12/4｜12/4｜12/4｜12/4
12/2 → 12/4 → 12/3｜12/3｜12/4｜12/4｜12/4｜12/4
12/3 → 12/2 → 12/4｜12/4｜12/4｜12/4｜12/4｜12/4
12/3 → 12/4 → 12/2｜12/2｜12/4｜12/4｜12/4｜12/4
12/4 → 12/2 → 12/3｜12/3｜12/4｜12/4｜12/4｜12/4
12/4 → 12/3 → 12/2｜12/2｜12/4｜12/4｜12/4｜12/4
最後是錯的｜4/6｜0/6｜0/6｜0/6｜0/6
曾經出現別天的內容｜6/6｜0/6｜0/6｜0/6｜4/6
```

先看「不處理」那一欄。只有 12/4 最後到的那兩種是對的，其餘四種都錯。平常之所以大多正常，是因為先送的通常先到，六種順序的機率並不相等。

最後一列更值得注意。就算最後是對的，過程中也**每一種**都出現過「標題 12/4、格子別天」的畫面。如果那一刻剛好截圖、剛好轉頭看，一樣會走錯會議室。

### 三種修法

**忽略過期的**。每一輪 effect 有自己的旗標，清理時立起來。這是 [React 官方文件](https://react.dev/reference/react/useEffect#fetching-data-with-effects)示範的寫法：

```ts
useEffect(() => {
  let stale = false;
  load(date).then((rows) => { if (!stale) setShown({ rows, loading: false, error: "" }); });
  return () => { stale = true; };
}, [date]);
```

`stale` 是區域變數，每一輪各有一個。12/3 那一輪的清理只會改 12/3 的那個（[Ch 4](./04-modern-javascript.md) 的閉包，這次幫上忙）。

**取消**。旗標換成 `AbortController`，除了不採用，還叫瀏覽器不要再等：

```ts
useEffect(() => {
  const controller = new AbortController(), { signal } = controller;
  load(date, signal).then((rows) => { if (!signal.aborted) setShown({ rows, loading: false, error: "" }); });
  return () => controller.abort();
}, [date]);
```

**只認最後一個序號**。送出時領號，回來時比對：

```ts
const mine = ++last.current;
load(date).then((rows) => { if (mine === last.current) setShown({ rows, loading: false, error: "" }); });
```

它不靠 effect 的清理，所以能用在事件處理函式裡，例如按「重新整理」。

表格最右邊的「只往前」是序號的變形：比畫面上新的就採用，不必是最後一個。它最後一定對，但中間會露出別天的內容（4/6）。這對換日期是缺點，對「一邊打字一邊出現建議」卻是優點：連續打字時，只認最後一個會讓建議清單一直不更新。

### 忽略和取消，結果相同，代價不同

前面的表格看不出兩者的差別。把回應調成 800 毫秒，連按 8 次：

```text
-- 每個回應 800 毫秒，連按 8 次，按完之後多久收到最後一天
忽略：約 1.4 秒，後端處理了 9 個請求
取消：約 0.8 秒，後端處理了 9 個請求
```

[Ch 17](./17-effects.md) 看過瀏覽器用 HTTP/1.1 時，對同一個網站最多 6 條連線。忽略不會把連線讓出來，最後一天的請求要排在已經沒人要的請求後面。取消會立刻放掉連線。所以抓資料時預設用取消，手邊的函式不支援 `signal` 才用忽略。

第二件事也在這兩行裡：取消之後，後端照樣處理了 9 個請求。

## 底層機制：`abort()` 到底停了什麼

```
 你的程式            瀏覽器                 網路               後端
 abort() ──▶ signal.aborted = true
             Promise 立刻以 reason 拒絕
             不再讀這個回應 ─────────▶ 關掉連線或串流 ──▶ 「對方掛斷了」
                                                          └─ 要不要停，看後端怎麼寫
```

`abort()` 做的是舉旗子和掛電話。後面有三段是它管不到的。

### 後端不會自動停

`ch25/signals.ts` 有一個要跑 300 毫秒的端點，取消四次：

```text
-- 後端的 /slow：4 次對方先掛斷，仍然做完 4 次查詢
```

後端收得到斷線的通知，但沒有人去聽。聽了才能提早停：

```ts
const stop = new AbortController();
res.on("close", () => stop.abort());
for (…) { if (stop.signal.aborted) break; … }
```

```text
10 段工作，做到一半就停
```

讀取沒做完就停，沒有損失。寫入就要小心：做到一半停下來，可能只寫了一半，除非包在交易裡。前端這邊的結論只有一個：**取消一個寫入，不代表它沒發生**。怡君按下送出後立刻離開，預約可能已經成立，要靠冪等鍵或重抓來確認（[Ch 21](./21-forms.md)、[ux_leadership Ch 31](../../product/ux_leadership/31-latency-offline-slo.md)）。

### 你自己的後續程式不會停

```ts
const rooms = await (await fetch("/api/rooms", { signal })).json();
await somethingElse();        // 回來之後還有別的等待
updateScreen(rooms);          // 就算已經取消，還是會執行
```

```text
-- 取消只管 fetch，不管你後面的程式
取消了：true，還是執行了：更新畫面
```

`signal` 傳給了 `fetch`，沒有傳給 `somethingElse`。取消發生在第二段等待時，沒有任何東西會丟例外。所以就算用了取消，更新畫面之前仍要檢查一次 `signal.aborted`。「取消」負責省資源，「檢查」負責正確。

### 取消會變成一種錯誤

被取消的 `fetch` 會以錯誤收場，和真正的失敗走同一條路。先看各種不成功長什麼樣子：

```bash
node ch25/signals.ts
```

```text
情況｜拿到的錯誤｜signal.aborted
換日期，自己取消｜AbortError｜true
取消時附了理由｜不是 Error，是字串「換日期了」｜true
標頭到了，內容讀到一半才取消｜AbortError｜true
太久，逾時｜TimeoutError｜true
any：先逾時｜TimeoutError｜false
閘道回了 HTML｜SyntaxError｜—
斷線｜TypeError｜—
```

很多教學判斷 `if (e.name === "AbortError") return;`。第二列說明它為什麼脆弱：`abort(理由)` 會把理由原封不動丟出來，那裡是一個字串，連 `name` 都沒有。**要問的是「是不是我自己不要了」，所以看自己的 `signal.aborted`，不要猜錯誤的名稱**。

第三列提醒另一個細節：`fetch` 在標頭到達時就算成功，`res.json()` 仍可能因為取消而失敗。兩步都要在同一個處理範圍裡。

## 逾時：給等待一個上限

`fetch` 沒有內建的逾時設定。後端卡住，畫面就一直停在讀取中。`AbortSignal.timeout(毫秒)` 會在時間到時自動取消，`AbortSignal.any([…])` 把好幾個訊號合成一個，任何一個響了就算：

```ts
getBookings(date, AbortSignal.any([mine.signal, AbortSignal.timeout(PATIENCE)]))
```

上面「any：先逾時」那一列，最後一欄問的是**自己的**那個 `signal`，答案是 `false`。這正是分開兩者的方法：自己的旗子舉起來，安靜離開；沒舉起來卻失敗了，就是真的失敗，要告訴使用者。

`timeout` 和 `any` 分別從 2024 年 4 月與 3 月起在主要瀏覽器都能用，MDN 標為 Widely available（2026-12-29 查）。

上限設多久？本課設 10 秒，是替案例選的數字，沒有數據支持。真正的系統應該看後端延遲的分布，設在絕大多數正常請求之上。設太短，慢但會成功的請求也被你丟掉。

## 完整的 `useBookings`

三件事放在一起，就是 `ch25/app/src/useBookings.ts`：

```ts
type Loaded = { date: string; rows: Booking[]; failed: boolean };

export function useBookings(date: string): { bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void } {
  const [loaded, setLoaded] = useState<Loaded>({ date: "", rows: [], failed: false });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    const mine = new AbortController(); // 每一輪自己一個，用過就作廢
    getBookings(date, AbortSignal.any([mine.signal, AbortSignal.timeout(PATIENCE)])).then(
      (rows) => { if (!mine.signal.aborted) setLoaded({ date, rows, failed: false }); },
      (e: unknown) => {
        if (mine.signal.aborted) return; // 是我們不要了，不算失敗。看 signal，不看錯誤的名稱
        console.warn(`讀取 ${date} 的預約失敗`, e);
        setLoaded((old) => ({ date, rows: old.date === date ? old.rows : [], failed: true })); // 同一天的舊資料可以留，別天的不行
      },
    );
    return () => mine.abort();
  }, [date, turn]);
  const reload = useCallback(() => setTurn((n) => n + 1), []); // 永遠同一個函式，抓的永遠是目前的日期
  return { bookings: loaded.rows, loading: loaded.date !== date, failed: loaded.date === date && loaded.failed, reload };
}
```

四個決定：

- **`reload` 不自己抓資料**，只把 `turn` 加一。抓資料的路只剩一條，重抓也會取消上一次。
- **資料和日期一起存**。`loading` 是算出來的：手上的資料不是這一天的，就是還在讀。沒有第二個布林值要維護。
- **`reload` 永遠是同一個函式**。v1 的 `reload` 抓著某一天，被舊連線留住後會抓錯天（Ch 17）；現在它不帶日期。
- **失敗時，同一天的舊資料留著，別天的清掉**。舊一點的今天仍然有用，配上別天的標題就是錯的。

```bash
node tools/repro.ts FE-01 --overlay ch25/app --expect-fixed
```

```text
FE-01 沒有重現  連按兩次「後一天」，慢的舊回應蓋掉新的
      畫面日期 2026-12-04，格子裡是 設計評審（淑芬）、一對一
0/1 條重現
```

連同 Ch 15、16、17、18、21、22 的修改疊在一起重跑，13 條剩 6 條，這次只多解掉 FE-01。

還沒做的要說清楚。等待期間，標題是新的一天，格子仍是舊的，那是 FE-13。`loading` 與 `failed` 已經算好了，但還沒有人拿去顯示，所以抓不到資料時，格子會是空的，看起來像整天都沒人訂。[Ch 28](./28-suspense-concurrency.md) 會把它們接到畫面上。

## 讀和寫交錯：取消過的預約又回來了

競態不只發生在讀和讀之間。阿哲訂了一間，怡君的畫面自動重抓；這次的回應在回程的路上慢了 0.6 秒，怡君在這段時間取消了「供應商來訪」：

```bash
node ch25/writes.ts
```

```text
v1
  取消後 0.2 秒：專案週報、面試
  再過 0.6 秒：供應商來訪、專案週報、面試
ch25/app
  取消後 0.2 秒：專案週報、面試
  再過 0.6 秒：專案週報、面試
```

v1 裡，已經取消的預約又冒出來。慢的那個回應沒有錯，它忠實描述了**取消之前**的後端：

```
 重抓①   ──▶ 後端讀資料（還有這一筆）─────────── 回程很慢 ─────────▶ 又出現
 取消            ──▶ 後端刪掉 ──▶
 重抓②                          ──▶ 後端讀資料（沒了）──▶ 消失
```

`ch25/app` 沒事，因為取消完成後會 `reload`，順手作廢了重抓①。規則是：**寫入之前送出的讀取，寫入之後就不能再用**。[Ch 26](./26-server-state-cache.md) 做樂觀更新時，這條規則會變成必要的第一步。

### 一直取消，就一直沒有結果

取消也有反效果。每 0.1 秒就有人改一筆預約，連續 1.5 秒，而每次重抓要 0.3 秒：

```text
v1：變動期間就看到新的一筆，停下來之後 看到了
ch25/app：變動期間一直是舊的，停下來之後 看到了
```

每次重抓都還沒回來，就被下一次作廢了。這種「永遠輪不到」叫飢餓（[Ch 14](./14-mini-react-hooks.md) 在渲染的優先順序裡提過）。會議室預約沒有這麼頻繁，匯入一批資料或股價看板就會遇到。解法是把密集的通知合併成一次，留到 [Ch 30](./30-realtime-updates.md)。

## 寫和寫交錯：後寫的蓋掉先寫的

「客戶簡報」原本是 14:00–16:00。兩個分頁都打開了它，甲改成 15:00 開始，乙改成 17:00 結束。排程板還沒有修改的畫面，這裡直接對 API 做：

```text
-- 兩個分頁都讀到 14:00–16:00「客戶簡報」。甲改成 15:00 開始，乙改成 17:00 結束
送整筆：甲 200、乙 200，最後 14:00–17:00「客戶簡報」
只送改的欄位：甲 200、乙 200，最後 15:00–17:00「客戶簡報」
只送改的欄位＋If-Match：甲 200、乙 412，最後 15:00–16:00「客戶簡報」
  乙收到 {"code":"E-4120",…，附上目前的內容 15:00–16:00「客戶簡報」
```

**送整筆**：乙手上的開始時間還是 14:00，連同自己的修改一起送出，甲的修改就消失了。甲收到的是 200，不會知道。這叫遺失更新（lost update）。

**只送改的欄位**：看起來比較聰明，兩個人的修改都留下來了。結果是 15:00–17:00，**甲要的是 15 到 16，乙要的是 14 到 17，沒有人要這個時段**。開始和結束分開存，意思卻是連在一起的。

**`If-Match`**：每筆預約有一個 `version`，修改時附上「我看到的是第幾版」。後端發現已經不是那一版，就回 412 與 `E-4120`，什麼都不改，並附上目前的內容。這叫樂觀鎖，HTTP 標準就是為了[避免遺失更新](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match)而定義這個標頭。（標準的值是加引號的 ETag，例如 `"3"`；本課的假後端簡化成直接放數字。）

取捨是有人要處理 412。前端拿到 `current` 之後，不能只說「失敗，請重試」，那等於要乙重打一遍。下一節做一個最小的判斷。

### 同一個人也會和自己競賽

自動儲存的表單，很快改兩次結束時間，第一個請求比較慢：

```text
-- 同一個人很快改兩次結束時間：先 17:00，再 18:00；第一個請求比較慢
改了就送：最後 14:00–17:00「客戶簡報」
排隊，前一個回來才送下一個：最後 14:00–18:00「客戶簡報」
```

這裡不能用「取消前一個」：前一個可能已經寫進去，也可能還在路上，取消並不會把它召回來。寫入要**排隊**，前一個有結果才送下一個。React 的 `useActionState` 會替你排（Ch 21）。帶著 `If-Match` 時更要排隊，因為第二次修改需要第一次回應裡的新版號，否則你會被自己擋下來。

所以讀和寫的處理方向相反：**讀取，新的作廢舊的；寫入，新的等舊的**。

## 對比與取捨

| 做法 | 擋得住 | 擋不住、代價 | 用在 |
|---|---|---|---|
| 忽略過期 | 舊回應、舊錯誤蓋掉新的 | 連線與流量照付 | 函式不支援 `signal` |
| 取消 | 同上，並放掉連線 | 後端可能照做；太頻繁會一直沒結果 | 抓資料的預設 |
| 只認最後一號 | 同上 | 連線照付；號碼要存在 ref 或模組裡 | 寫在事件裡的讀取 |
| 只往前走 | 最後一定是新的 | 中間會看到較舊的 | 搜尋建議 |
| 防抖 | 減少請求數 | **不處理競態** | 打字搜尋，配上面任一種 |
| 送出期間鎖住按鈕 | 自己的第二次送出 | 換日期時會讓人覺得卡住 | 寫入，不適合讀取 |
| 排隊 | 自己的寫入順序 | 前一個卡住，後面都等 | 自動儲存 |
| `If-Match` | 別人和自己的寫入互蓋 | 要設計衝突的畫面 | 多人會改同一筆 |

防抖（debounce）是「停手一段時間才送」。它最常被誤認為解法，量一次就清楚：

```text
-- 防抖 200 毫秒，12/3 的回應要 700 毫秒，其餘 50 毫秒
連續按：送出 1 個請求，最後是 12/4
每 0.3 秒按一次：送出 3 個請求，最後是 12/3
```

連續快按時只送一個，競態剛好消失。按慢一點，每次都超過 200 毫秒，三個請求照送，照樣錯。它降低了發生的機率，於是更難重現。

## 踩雷集錦

1. **用 `finally` 關掉讀取中**：`load(…).then(setRows).finally(() => setLoading(false))` 配上取消，前一個被取消時 `finally` 立刻執行，把**新的那一個**的讀取中關掉。實測畫面依序是「讀取中／空 → 讀完了／空 → 讀完了／12/3」，中間那格會讓人以為整天都空著。狀態要能從資料算出來，不要另外開關。
2. **舊的失敗蓋掉新的成功**：只在成功那條路檢查旗標，失敗那條忘了。12/3 失敗又最後才到時，v1 式的寫法最後顯示「失敗：HTTP 500」，而 12/4 的資料明明已經拿到。兩條路都要檢查。
3. **把 `AbortController` 放在元件外面共用**：取消過一次就永遠是取消狀態。每一輪建立新的。
4. **沒有 `catch` 的取消**：`fetch(url, { signal })` 被取消後沒有人接，每換一次日期，錯誤監測就多一筆 `AbortError`，真正的錯誤被淹沒。
5. **以為 `async`／`await` 會照順序**：`await` 只保證**同一次呼叫裡**的順序。按兩次按鈕是兩次呼叫，彼此沒有先後。
6. **用「回應裡的日期」對照「畫面上的日期」來過濾**：換到 12/4 再換回 12/3，兩個 12/3 的回應都會通過，舊的可能蓋掉新的。同一個鍵的先後，要靠序號或取消。

## 進階：再往深一層

### 收到 E-4120 之後：三方比較

要判斷兩個人的修改能不能合併，需要三份資料：我開始改時看到的（base）、我想要的（mine）、後端現在的（theirs）。只有兩份，分不出「別人改的」和「我沒動的」。

```ts
/** 一起才有意義的欄位綁成一組。只改開始時間，也算動了整個時段。 */
const GROUPS = { 主旨: ["title"], 時段: ["room", "date", "start", "end"] } as const;

for (const [name, keys] of Object.entries(GROUPS)) {
  const same = (a: Fields, b: Fields) => keys.every((k) => a[k] === b[k]);
  if (same(mine, base)) continue; // 我沒動，用後端的
  if (!same(theirs, base) && !same(theirs, mine)) { clash.push(name); continue; } // 兩邊都動了，而且不一樣
  for (const k of keys) merged[k] = mine[k];
}
```

```bash
node ch25/exercise.ts
```

```text
我改主旨，別人改時段：自動合併成 15:00–16:00「第二輪簡報」
我改結束，別人改開始：要問使用者（時段）
兩邊改成一樣：自動合併成 14:00–17:00「客戶簡報」
```

關鍵在分組。把 `start` 和 `end` 當成兩個獨立的欄位，就會重演前面那個沒人要的 15:00–17:00。哪些欄位綁在一起是業務知識，程式碼看不出來，要問懂預約的人。

合併之後重送，記得帶上 `theirs` 的版號，因為這段時間可能又有人改了。真的要問使用者時，兩個版本並排，讓人選一個，不要只給「覆蓋」與「放棄」。[練習 E](./practice-e-data-layer.md) 會把它做成畫面。

### 審查時怎麼找競態

競態不會出現在測試報告裡，要主動找。看到程式碼裡的每一個 `await` 或 `.then`，問兩句：

1. **等待的這段時間，使用者或別人可能做什麼？** 換日期、再按一次、關掉頁面、別人改了同一筆。
2. **回來之後，憑什麼相信前提還成立？** 有檢查旗標、有版號、或那件事真的不可能改變。

答不出第二句，就用本章的方法：扣住請求，把順序排一遍。三個請求 6 種，四個 24 種，都還排得完。

## 動手練習

1. **選做法**。(a) 搜尋框的建議清單，邊打邊出現；(b) 儀表板每 10 秒重抓一次；(c) 筆記的自動儲存；(d) 按「匯出」後產生檔案，要 20 秒。讀取或寫入？該用哪一種？

   <details>
   <summary>參考解答</summary>

   - (a) 讀取。防抖減少請求，再配「只往前走」或取消。慢速網路上只認最後一個，打字期間清單會一直不動。
   - (b) 讀取。前一次還沒回來就不要送下一次，等它回來再開始算 10 秒。用固定的 `setInterval` 加取消，後端一慢就永遠沒有結果，也就是本章的飢餓。
   - (c) 寫入。排隊，而且可以跳過中間的：正在送第一版時又改了三次，等第一版回來，直接送最新的那一版。
   - (d) 不屬於讀，也不屬於單純的寫。按第二次應該看到「正在產生」，不要再開一份。離開頁面也不該取消，結果改用通知或信箱送達。

   </details>

2. **寫一個不依賴 React 的 `latest(fn)`**。包住任何非同步函式，連續呼叫時，只有最後一次的結果標成 `fresh`，其餘是 `stale`；過期的失敗不要丟出來，最後一次的失敗要丟。

   <details>
   <summary>參考解答</summary>

   `ch25/latest.ts`：

   ```ts
   export function latest<A extends unknown[], R>(fn: (signal: AbortSignal, ...args: A) => Promise<R>): (...args: A) => Promise<Outcome<R>> {
     let last: AbortController | undefined;
     return async (...args) => {
       last?.abort();
       const mine = (last = new AbortController());
       try {
         const value = await fn(mine.signal, ...args);
         return mine.signal.aborted ? { is: "stale" } : { is: "fresh", value };
       } catch (e) {
         if (mine.signal.aborted) return { is: "stale" };
         throw e;
       }
     };
   }
   ```

   回傳 `stale` 而不丟例外，呼叫端就不能忘記處理它：型別上，要先看 `is` 才拿得到 `value`（[Ch 7](./07-narrowing.md)）。測試時讓 `fn` 故意不理 `signal`，確認正確性來自檢查，沒有依賴取消。

   ```text
   6 種順序的結果：--2 --2 --2 --2 --2 --2
   ```

   </details>

3. **找出兩個競態**。這段在會議室頁面上，`room` 是 props：

   ```tsx
   useEffect(() => {
     const c = new AbortController();
     (async () => {
       const today = await getToday(room, c.signal);
       const photos = await loadPhotos(today.photoIds);
       setView({ today, photos });
     })();
     return () => c.abort();
   }, [room]);

   const rename = async (title: string) => { await patch(id, { title }); setView((v) => ({ ...v, title })); };
   ```

   <details>
   <summary>參考解答</summary>

   第一個：`loadPhotos` 沒有收到 `signal`。`today` 回來之後才換會議室，取消不會有任何作用，舊的照片與資料會蓋上來。把 `signal` 傳進去，並在 `setView` 之前檢查 `c.signal.aborted`。

   第二個：`rename` 等待期間，使用者可能已經換到別間。回來後的 `setView` 會把 A 間的新名字寫到 B 間的畫面上。`setView` 的函式更新保證拿到最新的 state，不保證那份 state 還是同一間。更新前比對 `v` 屬於哪一間，或者寫入之後改成重抓。

   附帶一個：async 函式的失敗沒有人接，取消時會變成 `unhandledrejection`。

   </details>

## 本章重點整理

- 回應的到達順序沒有保證。用「誰最後到」決定畫面，三個請求的六種順序裡有四種最後是錯的。
- 取消、忽略、只認最後一號都能修好讀取的競態；取消另外省下連線，所以當預設。
- `abort()` 停的是瀏覽器的等待。後端與你自己的後續程式都可能繼續，更新前仍要檢查。
- 讀取，新的作廢舊的；寫入，新的等舊的。多人改同一筆，用版號擋住遺失更新。
- 防抖只減少請求，不處理先後。

## 自我檢核

- [ ] 能列出三個請求的到達順序，並指出 v1 在哪幾種會出錯
- [ ] 能說明為什麼判斷 `signal.aborted` 比判斷 `AbortError` 可靠
- [ ] 能解釋「只送改的欄位」為什麼仍會產生沒有人要的時段
- [ ] 有人說「加個 debounce 就好了」，能舉出它失效的操作方式
- [ ] 知道什麼時候**不**該取消，並說出改用什麼

## 延伸閱讀

- **[useEffect：Fetching data with Effects](https://react.dev/reference/react/useEffect#fetching-data-with-effects)** — React 官方文件
  - **讀哪裡**：這一節與下面的深入說明「What are good alternatives to data fetching in Effects?」
  - **學到什麼**：忽略旗標的標準寫法，以及官方為什麼建議再往前走一步，用快取或框架
  - **前提知識**：讀完本章
- **[Fixing Race Conditions in React with useEffect](https://maxrozen.com/race-conditions-fetching-data-react-with-useeffect)** — Max Rozen
  - **讀哪裡**：全文，很短。React 官方文件也引用它
  - **學到什麼**：旗標與 `AbortController` 兩種清理的對照。文中提到 IE 的考量現在可以略過
  - **前提知識**：[Ch 17](./17-effects.md)
- **[AbortSignal.any()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static)** — MDN
  - **讀哪裡**：範例，留意「使用者取消」與「逾時」怎麼分開
  - **學到什麼**：合成訊號的 `reason` 取自先響的那一個。它的範例用名稱判斷，可以和本章的做法比較
  - **前提知識**：[Ch 4](./04-modern-javascript.md) 的取消
- **[RFC 9110 的 If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match)** — IETF
  - **讀哪裡**：13.1.1 節，特別是「變更看起來已經套用過」時可以回成功的那段
  - **學到什麼**：版本檢查的標準語意，和它與重送之間的關係
  - **前提知識**：HTTP 標頭與狀態碼

順序對了，還是有很多浪費：換到明天再換回來，同一份資料又抓一次；三個元件要同一天的預約，就要約好由誰去抓。這些請求其實都在問同一件事：後端現在是什麼樣子？

→ [Ch 26 — 伺服器狀態與快取](./26-server-state-cache.md)

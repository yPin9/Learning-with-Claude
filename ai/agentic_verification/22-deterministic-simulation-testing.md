# Ch 22 — Deterministic simulation testing

> **目標**：理解 deterministic simulation testing（DST，確定性模擬測試）的核心：把時間、網路、排程、隨機性全部收進一個由 seed 驅動的模擬器，讓並發與網路 bug 變成「給一個整數就能精確重現」的普通 bug；親手用約 200 行 Python 寫出一個迷你 DST 框架，在 `tabsplit` 的帳本服務上掃 seed 找到兩個新造的 bug（lost update、重試造成的重複記帳），示範同一個 seed 逐字重現、改程式之後同一個 seed 為什麼不再是同一個情境、決定性怎麼從 `set` 漏出去；再讓 Hypothesis 接管模擬器的每一個選擇，把 48 行的失敗軌跡縮成 13 行。最後對照 FoundationDB、TigerBeetle VOPR、Antithesis、madsim/turmoil 的做法。

> **環境**：Python 3.13.16、Hypothesis 6.170.35，macOS 26.6 arm64，2026-12-09 實跑。框架是自己寫的，不依賴任何 DST 套件；範例在 [`lab/ch22/`](./lab/ch22/)，`bash lab/ch22/run.sh` 重現本章每一段輸出，連跑兩次逐字相同（牆上時間不印）。FoundationDB、TigerBeetle、Antithesis、madsim、turmoil 本章只讀一手文件，**未實測**。

## 為什麼需要這個？

先假想一個場景。`tabsplit` 長出一個帳本服務：手機 app 把「alice 付了 34.40，三人平分」送給 API，API 讀出帳本、用 `allocate` 算分攤、寫回去。範例測試一筆一筆送，全綠。上線後兩台 API 機器開始同時處理請求，大約每週有一兩次對帳對不起來，少了一筆。你加 log 想抓它，那週沒出現；拿到測試環境重放當天的請求，順序對了、時機不對，也沒出現。這種「觀察它就消失」的 bug 有個名字叫 heisenbug。

在 agent 時代，這類程式更常見，也更難審。請 agent「加上 timeout 和重試」，拿到一段讀起來完全合理的 `while True: ... rpc(..., timeout=100)` 並不意外；這段程式每一行都對，卻沒有回答「如果第一次其實成功了、只是回覆掉了呢？」。這類 bug 不在任何單一執行路徑上，錯在兩條路徑交錯的方式，或一則訊息消失的時機。[Ch 15](./15-property-based-testing.md) 的 PBT 隨機化的是**輸入**；這裡需要隨機化、而且能重現的，是**世界**：誰先跑、訊息多久到、哪一則掉了、時鐘走到哪。

在 DST 之前，大家怎麼測這類系統？三種做法，各有致命傷：

- **壓力測試 + 亂插 sleep**：多跑幾次、多開幾個執行緒，期待撞上。撞上了也重現不了，因為作業系統的排程每次都不同。
- **在真實叢集上注入故障**：Jepsen 是代表（對真實資料庫斷網、殺行程，再檢查一致性），公開了許多資料庫的分析報告。但 FoundationDB 論文的相關研究一節直接點出這類方法缺少「確定性的可重現性」。
- **形式化規格**：TLA+ 這類工具驗證的是設計，不是你寫出來的那份程式碼（Part 4 的 [Ch 28](./28-design-level-verification.md) 處理）。

FoundationDB 走了第四條路，而且從開發一開始就走：SIGMOD 2021 的論文說，整個資料庫是「從頭就為了讓這種測試成為可能而打造」的。Will Wilson 2014 年在 Strange Loop 的演講〈Testing Distributed Systems w/ Deterministic Simulation〉摘要是這樣描述的：測試時把硬碟、網路連線、機器本身都換成「履行同樣契約、但狀態對開發者完全透明」的軟體，同一串事件可以無限次重播。本章就是把這個想法縮到最小、親手做一遍。

## 先建立直覺

想像你在拍一場有風、有雨、有路人走過的戲。實景拍攝每一次都不同，演員出錯了也重拍不出同一個錯。改到攝影棚：風扇、灑水器、臨演的走位全部由同一張「場記表」決定，場記表由一個編號產生。某一條出了問題，報出編號，整場戲分毫不差地再演一次。

```
 真實世界的不確定來源                       模擬世界
 ───────────────────────                   ──────────────────────────────────────
 牆上時鐘 time.time()        ──┐
 網路延遲、丟包、重排        ──┤           seed ─▶ PRNG ─┬─▶ 模擬時鐘（只有事件推動它）
 OS 執行緒排程               ──┼── 全部 ──▶               ├─▶ 排程器（同時就緒的誰先跑）
 random / uuid / os.urandom  ──┘  換掉                    ├─▶ 模擬網路（延遲、丟包）
                                                          └─▶ 工作負載（誰記哪幾筆）
                                                                     │
                                                     單執行緒逐一執行事件 ▼
                                                     軌跡（trace） ──▶ oracle：有沒有違反不變式？
                                                                     │
                                         紅：回報 seed（＝完整重現指令）；綠：換下一個 seed
```

這個類比有一個限制：攝影棚只模擬你搭進去的布景。模擬器沒有建模的東西（例如本章的框架不模擬硬碟和機器當機），DST 就完全看不到。這是 DST 最重要的盲點，後面會再回來。

> 如果你對「seed 決定一切」還不熟，先回看 [Ch 15 的「seed、derandomize 與 CI profile」](./15-property-based-testing.md)。差別在範圍：Ch 15 的 seed 決定輸入；這裡的 seed 決定整個世界。RPC 的 at-most-once / at-least-once 語意與冪等，[分散式系統課 Ch 3](../../systems/distributed_systems/03-rpc-and-message-semantics.md) 用 Go 講過，本章直接使用這些詞。

## 迷你 DST 框架：四個零件

`lab/ch22/sim.py` 約 190 行，四個零件全部吃同一個 `random.Random(seed)`。節點的程式寫成一般的 `async`/`await`，但不跑在 asyncio 上，而是由我們自己的排程器一步一步推。

> **語法速讀（Python）**：`async def f()` 定義協程（coroutine）函式，呼叫它只產生一個協程物件，不會執行；`await x` 暫停目前協程，等 `x` 有結果。`__await__` 是讓物件可以被 `await` 的特殊方法，裡面的 `yield self` 把控制權連同「我在等誰」交回給驅動者。`coro.send(None)` 讓協程跑到下一個 `await`；協程結束時丟 `StopIteration`，回傳值在 `.value`。`heapq.heappush(q, (a, b, c, fn))` 把 tuple 放進最小堆積，tuple 逐欄比大小，所以先比時間 `a`，相同再比 `b`。`self.x, self.y = 1, 2` 一次指定多個屬性。`int | random.Random` 是型別註記，表示兩種型別都可以。`lambda: f.set(None)` 是沒有參數的匿名函式。`try: ... except StopIteration as stop:` 攔下指定的例外並命名為 `stop`。程式碼裡單獨一行的 `...` 是本章截掉的部分，完整版在 `sim.py`。

```python
class Future:
    def set(self, value: Any) -> None:
        if self.done:  # 逾時之後才到的回覆：直接忽略
            return
        self.done, self.value = True, value
        for t in self.waiters:
            self.sim.ready(t)

    def __await__(self):
        if not self.done:
            yield self  # 交還控制權給排程器，並告訴它「我在等這個」
        return self.value

class Task:
    def step(self) -> None:
        try:
            awaited = self.coro.send(None)  # 跑到下一個 await 為止
        except StopIteration as stop:
            self.result.set(stop.value)
            return
        awaited.waiters.append(self)

class Sim:
    def at(self, delay: int, fn: Callable[[], None]) -> None:
        self._seq += 1
        heapq.heappush(self._q, (self.now + delay, self.rng.random(), self._seq, fn))

    def run(self, limit: int = 60_000) -> None:
        while self._q:
            t, _, _, fn = heapq.heappop(self._q)
            ...
            self.now = t
            fn()

    def send(self, src: str, dst: str, msg: dict[str, Any]) -> None:
        ...
            dropped = self.now < f.until and self.rng.random() < f.drop
        if dropped:
            self.log(src, f"-> {dst} {describe(msg)}  #{n} DROPPED")
            return
        lat = self.rng.randint(f.lat_lo, f.lat_hi)
        ...
        wire = copy.deepcopy(msg)  # 真的網路會序列化；不讓兩個節點共用同一個 dict
        self.at(lat, lambda: self.nodes[dst].deliver(src, wire))
```

四個零件各自的責任：

1. **模擬時鐘**：`sim.now` 是整數毫秒，**只有** `run` 從堆積取出事件時才會前進。`sleep(30)` 不是睡 30 毫秒，是「在 `now + 30` 放一個事件」。沒有事件的空檔直接跳過，所以 1000 個 seed、總計 1738 秒的模擬時間，在我們的機器上 1.3 到 1.7 秒跑完（量了三次；牆上時間每次不同，沒放進比對輸出）。FoundationDB 論文說的是同一件事：離散事件模擬在 CPU 不忙時可以把時鐘快轉到下一個事件，跑得比真實時間快任意倍。
2. **排程器**：堆積的鍵是 `(時間, 隨機數, 流水號)`。同一毫秒就緒的工作誰先跑，由 PRNG 抽的隨機數決定（這就是「種子化的排程器」）；流水號保證永遠不會比到 `fn`，順序是全序。
3. **模擬網路**：每則訊息的延遲是 `randint(1, 10)` 毫秒，所以後送的可能先到（重排）；故障期間（`t < until`）以機率 `drop` 丟包。`deepcopy` 擋掉一個模擬器自己的 bug：兩個節點共用同一個 dict，現實中不可能發生。
4. **協程**：`Future.__await__` 的 `yield self` 把控制權交回 `Task.step`，`step` 把自己登記在那個 future 的等待名單；future 被 `set` 時，排程器把等待者重新放回堆積。整個模擬只有一個執行緒，任何時刻只有一個協程在跑。

`rpc` 建立在這四個零件上：送出請求、建一個 future、同時排一個「`timeout` 毫秒後把 future 設成 `TIMEOUT`」的事件。回覆和逾時誰先到，誰就贏；輸的那個呼叫 `set` 時被第一行的 `if self.done` 吞掉。

## 情境：tabsplit 的帳本服務

`lab/ch22/ledger.py` 在模擬世界裡擺了五台機器，分攤用的是 `lab/ch22/tabsplit/`（`tabsplit` 的副本）裡真正的 `allocate`：

```
  phA（alice 的手機，記 3 筆）─┐                 ┌─ w1 ─┐
                                ├─ 隨機挑一台 ──┤      ├── store：帳本 = 餘額 + 已套用的 expense id 清單 + 版本號
  phB（bob 的手機，記 2 筆）  ─┘                 └─ w2 ─┘
  每筆之間停 0–1000ms（--think）；逾時 100ms 就等 20ms、重新隨機挑一台重試，直到收到 ok
```

worker 的第一版（v1）是最直接的讀-改-寫：

> **語法速讀（Python，補充）**：`{"op": "get", "id": e["id"]}` 是 dict 字面值，`e["id"]` 取 dict 的值；`v["applied"] + [e["id"]]` 把兩個 list 接成一個新 list（不改動原本的）。`r == TIMEOUT` 比對哨兵字串，判斷 rpc 是不是逾時了。

```python
    async def record_v1(self, e: dict[str, Any]) -> dict[str, Any]:
        r = await self.rpc("store", {"op": "get", "id": e["id"]}, STORE_TIMEOUT)
        if r == TIMEOUT:
            return {"ok": False, "err": "store-timeout"}
        v = r["value"]
        new = {"balances": apply_expense(v["balances"], e), "applied": v["applied"] + [e["id"]]}
        w = await self.rpc("store", {"op": "put", "id": e["id"], "value": new}, STORE_TIMEOUT)
        if w == TIMEOUT:
            return {"ok": False, "err": "store-timeout"}
        return {"ok": True}
```

逾時常數都有來由：一筆正常要 6 段訊息（手機→worker→store→worker→store→worker→手機），每段最多 10ms，所以手機等 100ms；worker 等 store 一來一回最多 20ms，給 30ms。

模擬跑完之後，`check` 這個 oracle 檢查幾條不變式，每條違反帶一個標籤，掃 seed 時才分得出是哪一種 bug：

| 標籤 | 不變式 | 性質 |
|---|---|---|
| `LOST` / `DUP` | 帳本的 `applied` 清單裡，每筆花費恰好出現一次 | 安全性（safety） |
| `MODEL` | 餘額等於「每筆照順序套用一次」的模型。加法可交換，任何先後順序結果都一樣，所以模型不必猜真實順序 | 安全性 |
| `SETTLE>0`、`SETTLE=0` | 對最終餘額呼叫 `settle`：每筆轉帳 > 0、轉完歸零（`settle.py` 的 docstring） | 安全性 |
| `INCOMPLETE` | 每支手機最後都收到全部的 ok | 活性（liveness） |

活性那一條有個設計細節：故障只在 `t < 2000ms` 注入，之後網路「痊癒」。原因是 `LOST` 檢查的是「`applied` 裡沒有這筆」，一筆從來沒送達的花費也會被標成 `LOST`，但那是活性問題，不是 lost update。`run.sh` 第 6 節實測了不痊癒的情況：v3 在**永久** 20% 丟包下 1000 個 seed 仍然全部完成（手機無限重試，每次嘗試都有一定機率整趟成功）；永久 80% 丟包時，1000 個 seed 全部 `INCOMPLETE`，**也全部 `LOST`**（`MODEL` 也是）。痊癒期保證每筆最後都送達，`LOST` 才只代表安全性被破壞。原則是：安全性在任何時刻都必須成立；活性只在故障停止後才要求。

## 掃 seed、找到 bug、精確重現

> **語法速讀（shell）**：`$` 開頭是我們打的指令，其餘是輸出。`python dst.py one --seed 22` 跑一個 seed；`sweep --seeds 0:1000` 跑 seed 0 到 999（含頭不含尾）。`| head -1` 只留第一行。`VAR=值 指令` 只對這一個指令設定環境變數。`...` 是我們截掉的部分。

```
$ python dst.py one --version v1 --seed 1
seed=1 version=v1 faults=quiet events=30 sim_time=1871ms trace=ae838daffe3e
violations: none
$ python dst.py one --version v1 --seed 22
seed=22 version=v1 faults=quiet events=30 sim_time=1724ms trace=2752366d1abd
violations: ['LOST', 'MODEL']
   lost=['b1']
   balances={'alice': 1649, 'bob': 499, 'carol': -2148} model={'alice': -239, 'bob': 4275, 'carol': -4036}
$ python dst.py sweep --version v1 --faults quiet --seeds 0:1000
version=v1 faults=quiet seeds=0:1000: 76/1000 failed (simulated 1738s in total)
  LOST       76
  MODEL      76
  first failing seeds: [0, 3, 5, 8, 17, 22, 38, 40]
```

沒有任何網路故障（`quiet`：不丟包、延遲 1–10ms），1000 個 seed 裡 76 個少了一筆。seed 1 那種世界就是範例測試看到的世界。`--trace` 印出 seed 22 的完整軌跡，關鍵在中段（節錄；`#n` 是第幾則訊息，括號是這則的延遲）：

```
t=  615   phB -> w2 kind=req op=record id=b1  #7 (+7ms)
t=  622    w2 -> store kind=req op=get id=b1  #8 (+7ms)
t=  627   phA -> w2 kind=req op=record id=a2  #9 (+9ms)
t=  629 store -> w2 kind=reply ver=1 ok=True  #10 (+7ms)
t=  636    w2 -> store kind=req op=get id=a2  #11 (+1ms)
t=  636    w2 -> store kind=req op=put id=b1  #12 (+9ms)
t=  637 store -> w2 kind=reply ver=1 ok=True  #13 (+8ms)
t=  645    w2 -> store kind=req op=put id=a2  #14 (+4ms)
...
seed=22 version=v1 faults=quiet events=30 sim_time=1724ms trace=2752366d1abd
```

`a2` 的 `get`（#11）和 `b1` 的 `put`（#12）在同一毫秒送出，延遲抽到 1ms 對 9ms，`get` 先到 store，讀到的是還沒有 `b1` 的版本 1；`a2` 的 `put`（#14）把整份帳本蓋回去，`b1` 就不見了。這是教科書上的 lost update，在這裡它有一個地址：**seed 22，第 11 到 14 則訊息**。再跑一次，軌跡雜湊仍是 `2752366d1abd`；`run.sh` 第 2 節印出整條軌跡，再跑一次比對雜湊。這就是 DST 改變的東西：heisenbug 變成一個可以貼進 issue、交給 agent、寫成回歸測試的整數。

## 修 bug：一把鎖、compare-and-set、冪等

### 「加一把鎖」：seed 22 綠了

把 seed 22 交給 agent，一個看起來合理的修法是在 handler 外面包一把 `asyncio.Lock`。我們的 `v1lock` 就是這樣（`Lock` 是框架裡模擬的協程鎖）：

```
$ python dst.py one --version v1lock --seed 22
seed=22 version=v1lock faults=quiet events=30 sim_time=869ms trace=779c7fd53094
violations: none
$ python dst.py sweep --version v1lock --faults quiet --seeds 0:1000
version=v1lock faults=quiet seeds=0:1000: 36/1000 failed (simulated 1735s in total)
  LOST       36
  MODEL      36
  first failing seeds: [0, 3, 5, 8, 17, 38, 40, 44]
$ python dst.py one --version v1 --seed 0 | head -1; python dst.py one --version v1lock --seed 0 | head -1
seed=0 version=v1 faults=quiet events=30 sim_time=2388ms trace=7072a333c9ae
seed=0 version=v1lock faults=quiet events=30 sim_time=2388ms trace=7072a333c9ae
```

seed 22 綠了，因為那次兩個請求剛好都落在 w2，鎖擋住了。掃一遍還有 36 個紅。seed 0 的兩條軌跡雜湊**完全相同**：那次 `a1` 落在 w1、`b2` 落在 w2，鎖在兩台不同的機器上，從頭到尾沒有派上用場。協程鎖只鎖得住同一個行程裡的協程；跨機器的競爭要在 store 那一端解決。

還有一個更微妙的事：改了程式之後，seed 22 還是同一個情境嗎？

```
seed 22：前 10 行相同，第 11 行開始分岔
  v1    : t=  636    w2 -> store kind=req op=get id=a2  #11 (+1ms)
  v1lock: t=  636    w2 -> store kind=req op=put id=b1  #11 (+1ms)
  總事件數 30 vs 30；模擬結束時間 1724ms vs 869ms
```

鎖讓 `a2` 晚一步送 `get`，第 11 則訊息從 `get a2` 變成 `put b1`，抽到的延遲 `+1ms` 也就給了另一則訊息。從這裡開始，PRNG 的每一次抽取都落在不同的事件上，後面整條軌跡都不同，模擬結束時間從 1724ms 變成 869ms。**所以「失敗的 seed 現在綠了」幾乎不代表什麼**：你測到的已經是另一個世界。驗證修法要靠重掃整個範圍。

### compare-and-set 與冪等

`v2` 改用帶版本號的條件寫入：`cas` 只有在版本仍是讀到的那個時才寫，否則重讀重算。`v3` 再加一行冪等檢查：

```python
            v = r["value"]
            if idempotent and e["id"] in v["applied"]:
                return {"ok": True}  # 之前某次嘗試已經寫進去了
            new = {"balances": apply_expense(v["balances"], e), "applied": v["applied"] + [e["id"]]}
            w = await self.rpc("store", {"op": "cas", "id": e["id"], "ver": r["ver"], "value": new}, STORE_TIMEOUT)
```

```
version=v2 faults=quiet seeds=0:1000: 0/1000 failed (simulated 1737s in total)
version=v2 faults=lossy seeds=0:1000: 386/1000 failed (simulated 1824s in total)
  DUP        386
  MODEL      386
  first failing seeds: [0, 2, 4, 6, 9, 10, 20, 22]
version=v3 faults=quiet seeds=0:1000: 0/1000 failed (simulated 1737s in total)
version=v3 faults=lossy seeds=0:1000: 0/1000 failed (simulated 1823s in total)
```

v2 在安靜的網路上全綠，一打開 5% 丟包（`lossy`）就有 386 個 seed 把同一筆記了兩次：store 已經寫入、回覆卻掉了，worker 逾時回報失敗，手機重試，第二次 `cas` 讀到新版本、照樣成功。這是 at-least-once 重試配上非冪等操作的標準結局。v3 在兩種網路上都是 0。

0/1000 也不能直接讀成「v2 在沒故障時是對的」。把兩筆之間的停頓拿掉（`--think 0`，兩支手機連續送）：

```
version=v1 faults=quiet seeds=0:1000: think=0 946/1000 failed (simulated 165s in total)
  LOST       946
  MODEL      946
version=v2 faults=quiet seeds=0:1000: think=0 53/1000 failed (simulated 193s in total)
  DUP        53
  MODEL      53
version=v3 faults=quiet seeds=0:1000: think=0 0/1000 failed (simulated 193s in total)
version=v3 faults=lossy seeds=0:1000: think=0 0/1000 failed (simulated 298s in total)
$ python dst.py one --version v2 --think 0 --seed 11 --trace | grep -E "conflict|TIMEOUT|DROPPED|^seed|^viol|dup="
t=   26 store -> w1 kind=reply ok=False err=conflict  #11 (+2ms)
t=   57 store -> w1 kind=reply ok=False err=conflict  #21 (+9ms)
t=  100   phA rpc phA.1 to w1 TIMEOUT
seed=11 version=v2 faults=quiet events=45 sim_time=294ms trace=6082acf3d6da
violations: ['DUP', 'MODEL']
   dup=['a1x2']
```

沒有任何一則 `DROPPED`。兩次 `cas` 衝突讓 w1 處理 `a1` 超過 100ms，手機逾時重試，原本那次最後還是寫進去了。**逾時不等於失敗**，這個 bug 根本不需要丟包。v3 在密集負載加丟包下仍是 0/1000，這才是比較有說服力的證據，而且它來自我們沒有拿來調參數的那個負載。

## 底層機制：決定性從哪裡來、從哪裡漏

決定性來自三個約束：單執行緒、所有選擇都向同一個 PRNG 要、事件順序是全序（時間 → 隨機數 → 流水號）。只要節點的程式不偷看外部世界，同一個 seed 就走出同一串 PRNG 抽取、同一條軌跡。FoundationDB 論文描述的是同一套約束：網路、硬碟、時間、PRNG 全部抽象化；資料庫程式本身是確定性的，避免多執行緒（每個核心部署一個節點）；而且加 log 通常不影響事件順序，所以保證精確重現。

最後那一點值得對照：我們的 `trace` 也是在模擬器裡記的，加多少行都不消耗 PRNG。反過來，只要某段程式多抽或少抽一次亂數（例如 `v1lock` 改變了誰先送），後面全部的抽取就錯位，這正是上一節「同一個 seed 不同世界」的機制。

決定性從哪裡漏？任何不經過 `sim.rng` 與 `sim.now` 的東西：`time.time()`、模組層級的 `random.random()`、`uuid.uuid4()`、`os.urandom`、真的執行緒、真的 socket、會自己開執行緒的第三方函式庫，還有一個 Python 特有的：**`str` 的雜湊每個行程不同**（`PYTHONHASHSEED`），所以字串 `set` 的迭代順序也不同。`ledger.py` 的 `leaky=True` 故意示範最後這一種，用 `set` 決定兩支手機的啟動順序：

```python
    order = [c for n in {c.name for c in clients} for c in clients if c.name == n] if leaky else clients
```

偵測方法是**跨行程比指紋**：用不同的 `PYTHONHASHSEED` 起兩個行程，跑同一段 seed，把每條軌跡的雜湊再雜湊成一個指紋。指紋不同，就是有東西漏了。

```
PYTHONHASHSEED=1 version=v1 faults=quiet seeds=0:200 leaky=False: fingerprint=340f28702ab0 {'fail': 22, 'pass': 178}
PYTHONHASHSEED=2 version=v1 faults=quiet seeds=0:200 leaky=False: fingerprint=340f28702ab0 {'fail': 22, 'pass': 178}
PYTHONHASHSEED=1 version=v1 faults=quiet seeds=0:200 leaky=True: fingerprint=c1b67550f9e8 {'fail': 19, 'pass': 181}
PYTHONHASHSEED=2 version=v1 faults=quiet seeds=0:200 leaky=True: fingerprint=340f28702ab0 {'fail': 22, 'pass': 178}
== leaky 版：seed 0..199 裡失敗的 seed
PYTHONHASHSEED=1 [0, 3, 5, 8, 17, 22, 38, 43, 44, 61, 76, 86, 95, 109, 136, 143, 163, 168, 199]
PYTHONHASHSEED=2 [0, 3, 5, 8, 17, 22, 38, 40, 43, 44, 61, 63, 76, 86, 95, 100, 109, 136, 143, 167, 168, 199]
```

沒漏的版本兩個行程指紋相同。漏了的版本，seed 40、63、100、167 在一個行程紅、另一個綠。換成真實情境就是：「CI 回報 seed 40 失敗，我在本機跑 seed 40 是綠的」，DST 最重要的承諾當場作廢。`1` 和 `2` 這兩個值是在本機的 Python 3.13.16 試出會讓 `{"phA", "phB"}` 排成不同順序的組合；你的環境若兩個值剛好排成同一順序，多試幾個。這個檢查應該進 CI：比的是軌跡，不是通過與否，所以即使漏洞剛好沒改變結果也抓得到。

## 故障率不是照現實設的

`lossy` 的 5% 丟包是刻意調高的，健康的網路不會這樣掉包。把丟包率當變數掃（每格 1000 個 seed；一個 seed 可能同時有兩種標籤，所以標籤數加總可能超過失敗數）：

| 丟包率 | v1 失敗 | v2 失敗 | v3 失敗 |
|---|---|---|---|
| 0 | 76（LOST 76） | 0 | 0 |
| 0.1% | 83（DUP 7、LOST 77） | 8 | 0 |
| 1% | 157（DUP 88、LOST 72） | 93 | 0 |
| 5% | 416（DUP 374、LOST 57） | 386 | 0 |
| 20% | 860（DUP 853、LOST 50） | 861 | 0 |

如果設成比較「像現實」的 0.1%，v2 的重複記帳 1000 個 seed 只露臉 8 次；5% 時 386 次。模擬的目的不是重現生產環境的分布，是讓罕見的狀態變常見。FoundationDB 論文把這件事叫 buggification（原始碼在 `flow/include/flow/Buggify.h`）：資料庫程式**自己配合**模擬，例如讓一個平常會成功的操作沒必要地回傳錯誤；它也大量使用 swarm testing，讓每次模擬的故障組合不同，增加多樣性。我們的框架只有一組固定的故障設定，這是它和工業級 DST 的主要差距之一。

## 用 Hypothesis 驅動：把故障情境縮到最小

seed 掃描找到的反例是「整個世界」：seed 0 的 v2 失敗有 48 行軌跡，要從裡面找出關鍵那則訊息得自己讀。[Ch 15](./15-property-based-testing.md) 的縮小可以幫忙，前提是縮小的對象是**選擇**，不是 seed：整數 seed 縮小只會得到「最小的失敗 seed」，不會得到更簡單的世界。`lab/ch22/sim_props_test.py` 讓 Hypothesis 直接產生模擬器的每一個選擇：

> **語法速讀（Python，補充）**：`@given`、`st.lists` 在 [Ch 15](./15-property-based-testing.md) 介紹過。`st.builds(f, a, b)` 從 `a`、`b` 各抽一個值再呼叫 `f(值a, 值b)`；`st.sets(x, max_size=3)` 產生最多 3 個元素的集合；`st.randoms(...)` 產生一個 `random.Random` 物件。`@settings(database=None, deadline=None, max_examples=300)` 關掉反例資料庫與單次執行的時間上限，並把產生次數設為 300。

```python
plans = st.builds(to_plan, st.lists(expense, max_size=3), st.lists(expense, max_size=3))
drops = st.sets(st.integers(1, 40), max_size=3)   # 要丟掉第幾則訊息

@settings(database=None, deadline=None, max_examples=300)
@given(rng=st.randoms(use_true_random=False), plan=plans, drop=drops)
def test_v2(rng: Any, plan: dict[str, Any], drop: set[int]) -> None:
    check_safety("v2", rng, plan, drop)
```

`st.randoms(use_true_random=False)` 產生一個 `random.Random` 的子類別，它的每一次抽取（延遲、同時間的先後、挑哪台 worker、打字空檔）都是 Hypothesis 的選擇，失敗時會一起縮小（6.170.35 的 docstring 寫明 `use_true_random=False` 時值由 Hypothesis 產生並縮小）。`Sim` 本來就接受傳入一個 `Random` 物件，排程與網路的程式碼不用改；為了 `drop`，`Sim` 多了 `msg_no`（訊息流水號）和 `drop_set` 兩個欄位：不再擲骰子丟包，直接指定第幾則訊息消失。檔名用 `*_test.py` 是 Ch 15 實測過的理由（不讓 Hypothesis 收集這個檔的字面常數）。

```
$ python -m pytest -q --hypothesis-seed=0 -W ignore::RuntimeWarning sim_props_test.py
...
E       Failing test case: test_v2(
E           # The test always failed when commented parts were varied together.
E           rng=HypothesisRandom(generated data),
E           plan=to_plan(
E               [],  # or any other generated value
E               [{
E                    'amount': 1,  # or any other generated value
E                    'weights': [1, 1, 1],  # or any other generated value
E                }],
E           ),
E           drop={5},
E       )
E       t=    0   phB -> w1 kind=req op=record id=b1  #1 (+1ms)
E       t=    1    w1 -> store kind=req op=get id=b1  #2 (+1ms)
E       t=    2 store -> w1 kind=reply ver=0 ok=True  #3 (+1ms)
E       t=    3    w1 -> store kind=req op=cas id=b1 ver=0  #4 (+1ms)
E       t=    4 store -> w1 kind=reply ver=1 ok=True  #5 DROPPED
E       t=   33    w1 rpc w1.2 to store TIMEOUT
E       t=   33    w1 -> phB kind=reply ok=False err=store-timeout  #6 (+1ms)
E       t=   54   phB -> w1 kind=req op=record id=b1  #7 (+1ms)
...
E       t=   59    w1 -> phB kind=reply ok=True  #12 (+1ms)
E       violations=['DUP', 'MODEL'] dup=['b1x2'] ...
...
2 failed, 1 passed in ...s
```

一支手機、一筆花費、一則丟掉的訊息（#5，`cas` 成功的回覆），所有延遲都縮到 1ms、打字空檔縮到 0。13 行軌跡（12 則訊息加一次逾時），bug 的因果一眼看完。`# or any other generated value` 是 Hypothesis 的註解：那些值換成別的也照樣失敗，和 bug 無關。

`test_v1` 回報 `Hypothesis found 2 distinct failures`，因為兩條 `assert` 在不同行，Hypothesis 把它們當成兩個 bug 分別縮小。重複記帳那個和上面一樣；lost update 縮成兩支手機各一筆、零丟包、同一毫秒送出：

```
    | t=    0   phA -> w1 kind=req op=record id=a1  #1 (+1ms)
    | t=    0   phB -> w1 kind=req op=record id=b1  #2 (+1ms)
    | t=    1    w1 -> store kind=req op=get id=a1  #3 (+1ms)
    | t=    1    w1 -> store kind=req op=get id=b1  #4 (+1ms)
    | t=    2 store -> w1 kind=reply ver=0 ok=True  #5 (+1ms)
    | t=    2 store -> w1 kind=reply ver=0 ok=True  #6 (+1ms)
    | t=    3    w1 -> store kind=req op=put id=a1  #7 (+1ms)
    | t=    3    w1 -> store kind=req op=put id=b1  #8 (+1ms)
...
    | violations=['LOST'] lost=['a1']
```

注意標籤只有 `LOST`，沒有 `MODEL`：縮小器把金額縮成 1 分、三人平分，`allocate` 把這 1 分分給付款人 alice 自己，這筆花費對餘額毫無影響，少了它餘額照樣對得上。只靠「餘額對不對」這條 oracle，這個最小反例會被放過；`applied` 清單那條才抓到它。縮小器很擅長找到 oracle 的盲角，這是好事，前提是你有不只一條 oracle。

兩個實務細節。第一，`HypothesisRandom(generated data)` 不是 seed，報告裡沒有可以直接貼回去的整數；要留住這個反例，用 Ch 15 講過的 `@reproduce_failure`（綁版本），或在 `st.randoms(note_method_calls=True)` 下讓 Hypothesis 印出每次抽取的值，再寫成固定的回歸測試。第二，pytest 會印一堆 `RuntimeWarning: coroutine ... was never awaited`。`run.sh` 第 8 節的探針顯示，300 個例子裡 Hypothesis 有 51 次在 `run()` 內部丟出 `StopTest`（選擇用完時中途喊停），留下建立了但沒啟動的協程。這不影響結果，所以用 `-W ignore::RuntimeWarning` 關掉。

## 工業界怎麼做

**FoundationDB**（Zhou et al.，SIGMOD 2021）：用 Flow（C++ 的語法擴充，提供類似 async/await 的並發原語與 actor 模型）寫整個資料庫，同一份程式碼可以在生產環境執行，也可以在確定性模擬裡執行。模擬注入機器、機架、資料中心層級的當機與重開、網路分割與延遲、硬碟行為（例如重開機時未同步寫入的損毀），並隨機化事件時間。官方文件〈Simulation and Testing〉說他們每晚跑數萬次模擬，估計累計約一兆 CPU 小時，並說模擬通常有「about a 10-1 factor of real-to-simulated time」。論文也坦白列出限制：模擬抓不到效能問題（例如不完美的負載平衡演算法），也測不到第三方函式庫與沒用 Flow 寫的自家程式。

**TigerBeetle VOPR**（Viewstamped Operation Replicator）：官方文件說模擬器把時鐘、網路、硬碟操作全部換掉，會丟包、重排、分割網路、損毀「硬碟」的讀寫；結果由 seed 加 Git commit 決定，`./zig/zig build vopr -- 123` 就是精確重現。文件宣稱 VOPR 的一分鐘相當於真實世界好幾天的測試；〈Safety〉頁說它以 1000 倍速度、在 1024 個核心上全天候執行。這些數字是**廠商自述**，我們沒有辦法驗證。

**Antithesis**：商業服務，2018 年由 Will Wilson 與 Dave Scherer 創立（兩人都是上面那篇 FoundationDB 論文的作者，論文上的單位就寫 antithesis.com）。它的做法是在虛擬化層做確定性：官網描述基礎是「a custom deterministic hypervisor that runs your whole system on a single CPU core」，所以不必改寫你的程式。**未實測**（本課沒有帳號，也不在本機跑任何容器）。理論上它解決的正是我們框架最大的限制：第三方函式庫、真的執行緒，都被 hypervisor 一起收進決定性裡。

**madsim / turmoil（Rust）**：走「換掉 runtime」路線。madsim（crates.io 0.2.34）是「類似 tokio、但有 deterministic simulation」的 async runtime，用 `package = "madsim-tokio"` 取代 tokio，再以 `RUSTFLAGS="--cfg madsim"` 編譯進模擬模式，平常編譯時兩者相同。turmoil（tokio-rs，0.7.2）在單一執行緒裡跑多台模擬主機，`Builder` 有 `rng_seed`、`fail_rate`、`repair_rate`、`min_message_latency`/`max_message_latency`、`enable_random_order`；`Sim` 有 `host`、`client`、`run`、`partition`/`repair`、`hold`/`release`。和本章的框架概念一一對應：`rng_seed` 是我們的 seed，`fail_rate` 是 `drop`，`hold`/`release` 手動扣住、放行一條連線上的訊息，和 Hypothesis 版用 `drop` 指定第幾則訊息消失是同一種「精確控制故障」的想法（我們是丟掉，它是延後）。本章只讀了 docs.rs 的 API 列表，**未實測**。

**Jepsen** 是對照組：在真實叢集上做黑箱故障注入，能測任何系統、不必改程式，但沒有確定性重現。分散式系統課的 [Ch 43](../../systems/distributed_systems/43-testing-distributed-systems.md) 有 Jepsen 的 nemesis 與線性一致性檢查器，並在 Go 的模擬器上掃 seed 攻擊 Raft；本章不重講，接著處理 agent 寫的服務程式。

## 對比與取捨

| 做法 | 能重現 | 要改程式嗎 | 看得到什麼 | 成本 |
|---|---|---|---|---|
| 範例 / 整合測試 | 是 | 否 | 你寫出的那一種交錯 | 低 |
| 壓力測試 + 亂插 sleep | 否 | 否 | 偶爾撞上 | 低，但失敗無法除錯 |
| Jepsen（真實叢集） | 否 | 否 | 真實系統、真實 OS 與網路 | 高；要叢集 |
| 自寫 DST（本章） | 是 | 要：I/O、時間、亂數都經過模擬層 | 你建模的故障 | 中；模擬器本身要維護 |
| FoundationDB / TigerBeetle 式 | 是 | 從設計起就為模擬而寫 | 網路、硬碟、時鐘、當機 | 高；架構決策 |
| madsim / turmoil | 是（在 runtime 內） | 換掉 tokio | 網路、時間、排程 | 中；限 Rust async |
| Antithesis | 是（hypervisor 層） | 否（要打包部署） | 整個系統含第三方 | 商業授權 |

## 在 tabsplit 上：抓到什麼、漏掉什麼

這章的 bug 是新造的，不是 B1–B12。`run.sh` 第 9 節把 4 個版本 × 2 種故障 × 1000 個 seed 共 8000 次模擬的標籤加總：`DUP` 1143、`LOST` 197、`MODEL` 1316，`SETTLE>0`、`SETTLE=0`、`INCOMPLETE` 都是 0。逐項說明：

| 編號 | 結果 | 原因 |
|---|---|---|
| 本章的 lost update、重複記帳 | **抓到** | 這正是 DST 的目標：交錯與故障 |
| **B1** | **漏掉（實測）** | seed 0–999 的 5000 筆花費裡有 383 筆違反「同權重差 ≤ 1」（第一筆：3440 分三人平分得 `[1148, 1146, 1146]`），oracle 標記 0 次。`MODEL` 的模型呼叫的是**同一個** `allocate`，和實作同源，B1 在兩邊一起出現、互相抵銷 |
| **B5** | **漏掉，結構上碰不到** | 0/8000。`settle` 要產生 0 元轉帳，必須有一對債務人與債權人同時歸零、而且兩邊都還有下一個人，也就是至少兩個債務人和兩個債權人（Ch 15 的最小反例是四人）。本章帳本只有三個人 |
| B2、B6、B7、B8 | 不適用 | 花費以整數進入模擬，沒經過 `parse_amount` / `parse_line` |
| B3、B4 | 不適用 | 沒用到 `fx` |
| B9、B10、B11、B12 | 不適用 | `eval`、import 方向、依賴名稱、同義反覆的測試都不是執行期的交錯問題；HTTP handler 在模擬裡是重寫的，沒有執行 `api.py` |

結論很直接：`tabsplit` 的 12 個 bug 全是單執行緒、純函式的錯，DST 不是抓它們的那一層。更普遍的教訓在 B1 那一列：**DST 是一個 harness，抓不抓得到由 oracle 決定**。把 Ch 15 的「同權重差 ≤ 1」加進 `check`，B1 在模擬裡一樣會被抓到，但功勞屬於 property，不屬於模擬。

## 踩雷集錦

1. **失敗的 seed 綠了，就以為修好了**：`v1lock` 讓 seed 22 轉綠，掃一遍還有 36 個紅。改程式會改變 PRNG 的抽取順序，seed 22 已經是另一個世界（第 11 行就分岔）。驗證修法一律重掃整個範圍，最好再換一個沒調過參數的負載（本章的 `--think 0`）。
2. **在一個負載下 0/1000，就以為沒有 bug**：v2 在預設負載 0/1000，密集負載 53/1000。DST 只搜尋你給它的世界的分布；負載太稀疏，並發 bug 根本沒機會出現。
3. **決定性悄悄外洩**：`set` 的迭代順序、`time.time()`、全域 `random`、`uuid4`、第三方函式庫的背景執行緒。外洩不一定改變結果，所以「通過數一樣」證明不了什麼；要比軌跡指紋，而且要跨行程比（同一行程內跑兩次，字串雜湊種子相同，抓不到 `set` 外洩）。
4. **在永遠不痊癒的故障下檢查活性**：永久 80% 丟包時，修好的 v3 在 1000 個 seed 全部報 `INCOMPLETE` 和 `LOST`，真正的安全性問題會淹沒在這種雜訊裡。永久 20% 丟包反而沒事，因為手機無限重試；重試有上限、或故障是網路分割這類「整條路不通」時，就一定要有痊癒期。把不變式分成安全性（隨時成立）和活性（故障停止後成立）。
5. **故障率照生產環境設**：0.1% 丟包下 v2 的重複記帳 1000 個 seed 只出現 8 次。模擬要讓罕見事件變常見；配合「每個 seed 的故障組合不同」（swarm testing）效果更好。
6. **以為模擬器什麼都模擬了**：本章框架沒有當機重啟、沒有硬碟、沒有時鐘漂移，這些 bug 一個都找不到。FoundationDB 論文自己也承認測不到沒用 Flow 寫的程式碼。每加一種故障，都要問「我的模擬器有沒有建模它」。

## 進階：再往深一層

**補上故障模型。**當機（丟掉某台 worker 所有進行中的協程）、重複投遞（網路把同一則訊息送兩次）、時鐘漂移（每台機器各自的 `now` 偏移）。重複投遞對 v3 是好測驗。我們**推測**冪等檢查擋得住同一個請求到兩次，因為 `applied` 和版本號在同一筆紀錄裡、用 CAS 一起寫；這沒有實測，就是動手練習第 1 題。

**不可交換的操作。**我們的 `MODEL` oracle 能成立，是因為記帳是加法、任何順序結果都一樣。換成「改名」「刪除一筆」這類順序有意義的操作，就需要線性一致性檢查器（例如 Jepsen 的 Knossos/Elle），把歷史和所有合法的序列化比對；分散式系統課 [Ch 43](../../systems/distributed_systems/43-testing-distributed-systems.md) 有一個暴力版的實作。

**放進 agent 迴圈。**回報給 agent 的是「seed + 版本 + 縮小後的軌跡」，不是一段 log。驗收條件寫成「整個 seed 範圍與第二種負載都通過」，不是「這個 seed 通過」，否則 `v1lock` 這種修法也能過關。CI 的切法和 Ch 15 一樣：固定一段 seed 範圍擋回歸（可重現，但盲點固定），另排一個每晚換範圍的工作找新 bug；跨行程指紋檢查也放進 CI。[Ch 39](./39-sandbox-permissions-replay.md) 會把同樣的「可回放」想法用在 agent 本身的軌跡上。

## 動手練習

1. 在 `Sim.send` 加一個 `dup` 機率：訊息有機率被投遞兩次。重掃 v2、v3，v3 還是 0 嗎？如果不是，讀縮小後的軌跡找出原因。
2. 把 `Client.main` 的重試間隔改成 `random.randint(10, 50)`（模組層級的 `random`，不是 `self.sim.rng`）。重試只在逾時後發生，所以要加 `--faults lossy`：跑兩次 `fingerprint --faults lossy` 比較，再跑兩次 `sweep --faults lossy` 看失敗數是否改變。
3. 在 `check` 加上 Ch 15 的「同權重差 ≤ 1」，重跑第 9 節。B1 現在被標記幾次？這個數字和「5000 筆裡 383 筆」為什麼可能不同？
4. 把 `PEOPLE` 加到四個人（`make_workload` 的權重選項也要改成四個元素），掃 v3，看 `SETTLE>0`（B5）會不會出現、多常出現。

## 本章重點整理

- DST 把時間、網路、排程、隨機性收進一個 seed 驅動的單執行緒模擬器；一個 seed 就是一份完整的重現指令。
- 決定性來自三個約束：單執行緒、所有選擇都向同一個 PRNG 要、事件全序。任何繞過它們的東西都會外洩，要用跨行程的軌跡指紋檢查。
- 改了程式，同一個 seed 就是另一個世界；驗證修法要重掃整個範圍、換負載再掃。
- 模擬的故障率要遠高於現實，才能讓罕見的交錯變常見；安全性隨時檢查，活性等故障停止後檢查。
- 讓 Hypothesis 產生模擬器的每一個選擇，可以把 48 行的失敗軌跡縮成 13 行；縮小也會找到 oracle 的盲角。
- DST 只是 harness，找不找得到由 oracle 決定；`tabsplit` 的 B1–B12 都是單執行緒的錯，DST 不是那一層。

## 自我檢核

- [ ] 不看本章，畫出模擬時鐘、排程器、模擬網路、協程四個零件如何互動，並說明 `sleep(30)` 在模擬裡到底做了什麼
- [ ] agent 交來一個修法，附上「seed 22 現在通過了」。你會要求什麼額外證據？用本章 `v1lock` 的數據說明原因
- [ ] 解釋為什麼 v2 在完全不丟包的網路上也會重複記帳，以及 v3 那一行冪等檢查為什麼必須和 CAS 寫在同一筆紀錄上
- [ ] 同事說「我們的模擬兩次跑出來的通過數一樣，所以是確定性的」。你會怎麼反駁？
- [ ] 想一段你的 agent 最近寫過、含 timeout 或重試的程式。它的哪些依賴（時間、網路、亂數、執行緒）要先抽換掉，才能放進這樣的模擬器？

## 延伸閱讀

### 論文

- **[FoundationDB: A Distributed Unbundled Transactional Key Value Store](https://www.foundationdb.org/files/fdb-paper.pdf)** — Jingyu Zhou 等 21 位作者（Apple、Snowflake、antithesis.com），SIGMOD（2021）
  - **核心貢獻**：完整描述 FoundationDB 的架構，其中一節是確定性模擬測試的設計：Flow、故障注入、buggification、swarm testing，以及模擬的已知限制
  - **讀哪裡**：§4 Simulation Testing（Flow、故障注入、test oracle、限制）與 §6.2 同名的經驗談（加 log 不破壞精確重現；為了擴大可模擬的範圍，把依賴改用 Flow 重寫，例如以自寫的 Paxos 取代 ZooKeeper）；相關研究一節對 Jepsen 等方法的比較。交易與儲存的章節可以先跳過
  - **和本章的關聯**：本章框架的三個決定性約束都能在這裡找到對應。前提知識：知道什麼是 actor 模型與 async/await

### 演講 / 部落格

- **[Testing Distributed Systems w/ Deterministic Simulation](https://www.youtube.com/watch?v=4fFDFbi3toc)** — Will Wilson（Strange Loop 2014；[議程頁](https://thestrangeloop.com/2014/testing-distributed-systems-w-slash-deterministic-simulation.html)）
  - **這場說什麼**：當時在 FoundationDB 工程團隊的 Wilson 介紹「把硬體元件換成履行同樣契約的軟體、事件可以無限重播」的做法；本章只引用了議程頁的摘要
  - **為什麼值得看**：這是 FoundationDB 團隊公開介紹這套方法的早期演講（2014 年，比論文早七年）；之後他與 Dave Scherer 創立了 Antithesis
  - **前提知識**：知道分散式系統會遇到哪些故障（當機、分割、訊息遺失）；[分散式系統課 Ch 2](../../systems/distributed_systems/02-failure-and-network-models.md) 的故障模型夠用
- **[What's the big deal about Deterministic Simulation Testing?](https://notes.eatonphil.com/2024-08-20-deterministic-simulation-testing.html)** — Phil Eaton（2024）
  - **這篇說什麼**：約三千字，從「把亂數與時間抽成參數」、改寫一個既有函式、單執行緒加非同步 I/O，一路走到分散式系統，再談其他不確定來源與「那 Jepsen 呢？」
  - **讀哪裡**：整篇；「Other sources of non-determinism」一節是本章「決定性從哪裡漏」的補充
  - **前提知識**：知道什麼是 race condition、看得懂簡單的 Go 或 Python

### 官方文件

- **[FoundationDB — Simulation and Testing](https://apple.github.io/foundationdb/testing.html)**
  - **讀哪裡**：整頁，很短
  - **學到什麼**：本章引用的「每晚數萬次模擬」「約一兆 CPU 小時」「10-1 factor」出處；注意這些是專案自述的估計
  - **前提知識**：無，讀完本章即可
- **[TigerBeetle — VOPR](https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/internals/vopr.md)** 與 **[Safety](https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/concepts/safety.md)**
  - **讀哪裡**：VOPR 頁整頁；Safety 頁講模擬測試的那段
  - **學到什麼**：「seed + Git commit = 精確重現」在一個生產級資料庫上的實際用法，以及他們模擬哪些硬碟故障。前提知識：知道 Viewstamped Replication 是一種共識協定就夠
- **[turmoil](https://github.com/tokio-rs/turmoil)**、**[madsim](https://github.com/madsim-rs/madsim)**
  - **讀哪裡**：兩個 README；turmoil 的 [`Builder` API](https://docs.rs/turmoil/0.7.2/turmoil/struct.Builder.html)
  - **學到什麼**：在 Rust 生態裡不重寫程式、只換 runtime 的 DST。前提知識：tokio 的基本用法
- **[Antithesis — What is Antithesis](https://antithesis.com/product/what_is_antithesis/)** 與 **[文件](https://antithesis.com/docs/)**
  - **讀哪裡**：產品頁對 deterministic hypervisor 的說明
  - **學到什麼**：在虛擬化層做確定性的取捨；本課未實測
  - **前提知識**：知道 hypervisor（虛擬機監視器）大致做什麼

### 本 repo 的相關課程

- **[分散式系統課 Ch 43 — 測試分散式系統](../../systems/distributed_systems/43-testing-distributed-systems.md)**：Go 寫的模擬器上掃 seed 攻擊 Raft、Jepsen 的 nemesis、線性一致性檢查器。本章的帳本服務是單一 store，那裡處理的是有共識協定的複製系統

Part 3 的每一種預言（property、mutation、differential、contract、模擬）都拆開看過了，單獨用每一種都有盲點：本章的 DST 看不到 B1，Ch 15 的 PBT 看不到交錯。下一個練習把它們組成一套，在 `tabsplit` 上量出每一層各自抓到哪幾號 bug。

→ [練習 C — 組一套 PBT + mutation + differential 的預言組合](./practice-c-oracle-stack.md)

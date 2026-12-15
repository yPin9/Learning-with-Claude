# Ch 28 — TLA+、P 與 LLM：設計層驗證

> **目標**：把 [Ch 22](./22-deterministic-simulation-testing.md) 帳本服務的寫入協定寫成 TLA+ 狀態機，讓 TLC 窮舉界限內的所有交錯：找到 lost update 與重複記帳的最短反例、確認修正版通過、量出狀態爆炸的速度；用 P 寫同一個協定，`p compile` / `p check` 跑出 bug trace，分清楚「窮舉模型」和「抽樣排程」；最後讓 agent 從散文設計文件寫 TLA+ 模型，看它在什麼條件下抓到 bug、在什麼條件下交出一個 TLC 綠燈卻什麼都沒驗的模型。

> **環境**：TLA+ tools（`tla2tools.jar`，TLC 自報 `Version 2026.12.06.053005 (rev: ee917f6)`）、OpenJDK Temurin 21.0.13.1、P 3.1.0（.NET SDK 8.0.428）、Claude Code 2.1.336，macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch28/`](./lab/ch28/)，`bash lab/ch28/run.sh` 重現本章所有工具輸出（約 40 秒，不呼叫 agent；兩次執行除計時外逐字相同）；agent 實驗的原始輸出凍結在 [`lab/runs/ch28/`](./lab/runs/ch28/)。

## 為什麼需要這個？

Ch 22 的 DST 在帳本服務上找到兩個 bug：v1 讀-改-寫的 lost update，v2 compare-and-set 加上逾時重送的重複記帳。回頭看那些數字，有兩件事讓人不安。

第一，DST 是**抽樣**。v1 在 1000 個 seed 裡 76 個失敗；v2 在預設負載下 0/1000，把打字空檔拿掉才 53/1000。找不找得到，取決於你剛好挑了哪個負載。第二，DST 跑的是**程式**。可是 v2 的錯在寫程式之前就已經錯了：「逾時就用同一個 id 重送」配上「寫入不檢查 id」，這個組合在設計文件階段就注定會重複記帳。先寫完程式再用模擬器把它抓出來，等於先付了實作的錢。

設計層驗證（design-level verification）把順序倒過來：把設計寫成一台小狀態機，讓模型檢查器（model checker）在你給的界限內走遍**每一種**交錯。Lamport 設計的 TLA+ 有一本 2002 年出版的完整教科書；AWS 2015 年的 CACM 文章報告用它在 DynamoDB、S3 等系統的設計裡找到測試找不到的 bug（數字與「實作是否符合設計？我們不知道」這段在 [Ch 23](./23-formal-methods-spectrum.md) 已核對）。十年後 Brooker 與 Desai 在 CACM（2025）回顧：形式化方法推廣到第一批團隊以外之後，很多工程師在學 TLA+、用它做出成果上吃力（原文：struggled to learn and become productive），原因是它「更像數學」，所以 AWS 從 2019 年起開發 P，一種用「互相傳訊息的狀態機」寫模型的語言，S3 從最終一致改為強一致時就用 P 驗了協定設計。同一篇文章的展望段落預期 LLM 會幫開發者寫出形式模型。

這就是本章的問題：agent 能讀設計文件寫出 TLA+ 了，那 TLC 的綠燈代表什麼？

## 先建立直覺

蓋房子前畫藍圖，結構技師在藍圖上算「地震來時每一根梁都撐得住」。他算的是藍圖，不是工地；工人少綁一根鋼筋，藍圖再對也沒用。可是如果藍圖本身就少畫一根梁，蓋得再仔細也救不回來。

```
             跑的是什麼              怎麼走遍各種交錯                  「綠燈」的意思
 DST(Ch 22)  真的 Python 程式        抽 1000 個 seed                  抽到的世界都沒出事
 p check     P 寫的狀態機模型        抽 N 個排程（預設 random 策略）  抽到的排程都沒出事
 TLC         TLA+ 寫的狀態機模型     BFS 走遍界限內所有可達狀態       界限內的每一種交錯都沒出事
                                                                       ——對象是模型，不是程式
     設計文件 ──(人或 agent 翻譯)──▶ 模型 ──TLC/P──▶ 綠燈
        ▲                              │
        └──── 這一段的落差沒有任何工具替你檢查 ─────┘
```

右下那條路是本章的主角。TLC 對模型的保證很強，強到容易讓人忘了中間那次翻譯。

> TLA+ 的基礎語法（`Init`、`Next`、不變式）與 TLC 找反例的流程，[SDD 課的 Ch 13](../spec_driven_development/13-formal-specs-tla-alloy.md) 用互斥鎖和 Toolbox 介紹過。本章改用命令列 TLC，重點放在「模型怎麼寫才對得上程式」。為什麼純函式不值得寫成 TLA+，見 [Ch 23 的「設計層：這個性質不屬於這一格」](./23-formal-methods-spectrum.md)；Ch 23 預告的是「兩人同時結算」，本章改用同一類但更貼近 Ch 22 的情境：兩支手機同時記帳。

## 把 Ch 22 的帳本寫成 TLA+

寫模型的第一步是決定**保留什麼、丟掉什麼**。`lab/ch28/tla/Ledger.tla` 的取捨：

| Ch 22 程式裡的東西 | 模型裡 | 為什麼 |
|---|---|---|
| worker 先 `get` 再 `put`/`cas`，兩個 RPC | 保留成 `Read`、`Write` 兩個動作 | lost update 就發生在兩步之間 |
| 手機 100ms 沒收到 ok 就重送同一個 id | `Timeout`：等待中**任何時刻**都可以重送 | 模型沒有時間；「什麼時候逾時」交給 TLC 窮舉 |
| 負載平衡器隨機挑 worker | 任何閒著的 worker 拿走任何一個請求 | 隨機性變成非決定性 |
| 每台 worker 一次處理一個請求 | 每台 worker 一個狀態欄位 | 這等於 Ch 22 的 `v1lock`，鎖住同一台 |
| 餘額、`allocate`、金額 | **丟掉**，只留 `applied` 清單 | 不變式只看「每筆恰好一次」 |
| 丟包、store 逾時、`MAX_CAS = 20` | 丟掉 | 手機可以隨時重送，已經涵蓋「回覆沒到」的效果 |

最後兩列是代價：B1 住在 `allocate` 裡，這個模型永遠看不到它。

> **語法速讀（TLA+）**：`X == 式子` 定義一個名字。`/\`、`\/` 是且、或，寫成一欄時每行開頭一個，靠縮排分組。變數加 `'`（`ver'`）指「下一個狀態的值」，一個動作就是一條描述「現在 → 下一步」的邏輯式。`[f EXCEPT ![k] = v]` 是「函數 `f` 只把 `k` 那格換成 `v`」，`![k].st = v` 換記錄的某個欄位，`@` 指那格原本的值。`[e |-> a1, try |-> 1]` 是記錄（record），`<<>>` 是空序列，`Append(s, x)` 接在尾端，`Len(s)` 是長度。`\E r \in S : P` 是「存在」，`\A` 是「所有」；`\cup`、`\` 是聯集、差集；`#` 是不等於，`=>` 是蘊含。`UNCHANGED <<a, b>>` 表示這一步 `a`、`b` 不變。`[][Next]_vars` 是「每一步要嘛滿足 `Next`，要嘛 `vars` 全不變」。`\*` 開頭是註解。

```tla
\* 逾時重送：舊的那次可能還在某台 worker 手上，手機不知道
Timeout(e) == /\ Timeouts
              /\ cl[e].st = "wait"
              /\ cl[e].tries < MaxTries
              /\ cl' = [cl EXCEPT ![e].tries = @ + 1]
              /\ inbox' = inbox \cup {[e |-> e, try |-> cl[e].tries + 1]}
              /\ UNCHANGED <<applied, ver, wk, replies>>

\* 讀帳本（v3 讀到自己已經在裡面就直接回 ok）
Read(w) == /\ ~AtomicRMW
           /\ wk[w].st = "got"
           /\ IF Mode = "v3" /\ wk[w].e \in Range(applied)
                THEN Done(w)
                ELSE /\ wk' = [wk EXCEPT ![w].st = "read", ![w].snap = applied, ![w].sver = ver]
                     /\ UNCHANGED replies
           /\ UNCHANGED <<applied, ver, inbox, cl>>

\* 寫回：v1 直接覆蓋；v2/v3 版本不符就回去重讀
Write(w) == /\ wk[w].st = "read"
            /\ IF Mode = "v1" \/ ver = wk[w].sver
                 THEN /\ applied' = Append(wk[w].snap, wk[w].e)
                      /\ ver' = ver + 1
                      /\ Done(w)
                 ELSE /\ wk' = [wk EXCEPT ![w].st = "got"]
                      /\ UNCHANGED <<applied, ver, replies>>
            /\ UNCHANGED <<inbox, cl>>
...
Next == \/ \E e \in Expenses : Send(e) \/ Timeout(e) \/ Recv(e)
        \/ \E w \in Workers : Pick(w) \/ Read(w) \/ Write(w) \/ ReadWrite(w)
        \/ (AllDone /\ Quiet /\ UNCHANGED vars)   \* 正常結束：允許停在這裡，不算 deadlock

NoDup == \A i, j \in 1..Len(applied) : i # j => applied[i] # applied[j]
AckedIsApplied == \A e \in Expenses : cl[e].st = "done" => e \in Range(applied)
```

`Write` 裡 v1 寫回的是 `wk[w].snap`（讀的時候拍下的快照）加上自己，不是 store 現在的內容。這一行就是 Ch 22 `record_v1` 裡 `v["applied"] + [e["id"]]` 的翻譯。兩條不變式分別是 Ch 22 oracle 的 `DUP` 與 `LOST`：`AckedIsApplied` 是安全性版的 `LOST`，「手機收到 ok 的那筆一定還在帳本裡」，任何時刻都檢查，不用等跑完。

`Next` 最後那個析取項值得解釋。TLC 預設會檢查 deadlock（沒有任何動作能走的狀態）。全部記完之後確實無事可做，這是正常結束，不是卡死；我們明確允許「全部完成而且安靜」時原地踏步，其他無路可走的狀態仍會被當成 deadlock 回報。另一種做法是在設定檔寫 `CHECK_DEADLOCK FALSE`，代價是真的卡死也看不到。這招只在「正常結束」好定義時才划得來，後面 agent 實驗會看到它的極限。

設定檔決定常數與要檢查什麼：

> **語法速讀（TLC 設定檔）**：`SPECIFICATION Spec` 指定要檢查的行為公式。`CONSTANTS` 給每個常數一個值；`{a1, b1}` 裡沒定義過的名字是**模型值**（model value），只等於自己的抽象符號。`INVARIANTS` 列出每個可達狀態都要成立的式子。之後還會用到 `SYMMETRY`（宣告哪些模型值可以互換）與 `CHECK_DEADLOCK FALSE`（關掉 deadlock 檢查）。

```
SPECIFICATION Spec
CONSTANTS
  Expenses = {a1, b1}
  Workers = {w1, w2}
  Mode = "v1"
  Timeouts = FALSE
  AtomicRMW = FALSE
  MaxTries = 2
INVARIANTS TypeOK NoDup AckedIsApplied
```

這是 `v1.cfg`：兩支手機各記一筆、兩台 worker、**不逾時**（對應 Ch 22 的安靜網路）。`MaxTries = 2` 讓每筆最多送兩次，狀態空間才有限。

## TLC 找到 lost update

> **語法速讀（shell）**：`java -cp <jar> tlc2.TLC` 從 jar 啟動 TLC。`-config v1.cfg` 指定設定檔，最後的 `Ledger.tla` 是規格。`-difftrace` 讓反例的每一步只印改變的變數；`-metadir` 把 TLC 的工作目錄（預設是規格旁邊的 `states/`）移到 /tmp；`-noGenerateSpecTE` 不在規格旁邊產生反例重播用的 `.tla` 檔；`-fp 1` 固定指紋用的多項式（不指定時每次隨機挑）。`$` 開頭是我們打的指令，`...` 是截掉的部分。

```
$ java -XX:+UseParallelGC -cp "$TLA2TOOLS_JAR" tlc2.TLC -fp 1 -nowarning -noGenerateSpecTE \
    -metadir /tmp/av-scratch/ch28/states/v1 -difftrace -config v1.cfg Ledger.tla
Error: Invariant AckedIsApplied is violated.
Error: The behavior up to this point is:
State 1: <Initial predicate>
...
State 5: <Read(w1) line 58, col 12 to line 64, col 51 of module Ledger>
/\ wk = ( w1 :> [st |-> "read", e |-> a1, snap |-> <<>>, sver |-> 0] @@
  w2 :> [st |-> "idle", e |-> "none", snap |-> <<>>, sver |-> 0] )
...
State 7: <Read(w2) line 58, col 12 to line 64, col 51 of module Ledger>
/\ wk = ( w1 :> [st |-> "read", e |-> a1, snap |-> <<>>, sver |-> 0] @@
  w2 :> [st |-> "read", e |-> b1, snap |-> <<>>, sver |-> 0] )
State 8: <Write(w1) line 67, col 13 to line 74, col 38 of module Ledger>
/\ replies = {a1}
/\ applied = <<a1>>
...
State 9: <Recv(a1) line 87, col 12 to line 90, col 51 of module Ledger>
/\ replies = {}
/\ cl = (a1 :> [st |-> "done", tries |-> 1] @@ b1 :> [st |-> "wait", tries |-> 1])
State 10: <Write(w2) line 67, col 13 to line 74, col 38 of module Ledger>
/\ replies = {b1}
/\ applied = <<b1>>
...
110 states generated, 67 distinct states found, 10 states left on queue.
The depth of the complete state graph search is 10.
```

`f :> v @@ g :> u` 是 TLC 印函數的方式（`w1` 對應到那筆記錄、`w2` 對應到這筆）。故事和 Ch 22 的 seed 22 一樣：w1、w2 都在空帳本上拍了快照（State 5、7），w1 寫入 `<<a1>>`，alice 收到 ok，w2 用它的舊快照寫回 `<<b1>>`，a1 消失。差別在兩個地方。DST 要掃 1000 個 seed 才遇到 76 次；TLC 只探索了 67 個不同狀態就停下來，而且因為走的是廣度優先，這是**步數最少**的反例之一。另外，這條軌跡不靠任何延遲或丟包數值，只有「誰先走」。

## v2：CAS 擋住 lost update，擋不住重送

把 `Mode` 換成 `"v2"`、打開 `Timeouts`：

```
Error: Invariant NoDup is violated.
Error: The behavior up to this point is:
...
State 2: <Send(a1) line 34, col 12 to line 37, col 53 of module Ledger>
/\ inbox = {[e |-> a1, try |-> 1]}
...
State 3: <Timeout(a1) line 40, col 15 to line 45, col 56 of module Ledger>
/\ inbox = {[e |-> a1, try |-> 1], [e |-> a1, try |-> 2]}
...
State 6: <Write(w1) line 67, col 13 to line 74, col 38 of module Ledger>
/\ replies = {a1}
/\ applied = <<a1>>
...
State 8: <Read(w1) line 58, col 12 to line 64, col 51 of module Ledger>
/\ wk = ( w1 :> [st |-> "read", e |-> a1, snap |-> <<a1>>, sver |-> 1] @@
  w2 :> [st |-> "idle", e |-> "none", snap |-> <<>>, sver |-> 0] )
State 9: <Write(w1) line 67, col 13 to line 74, col 38 of module Ledger>
/\ replies = {a1}
/\ applied = <<a1, a1>>
...
739 states generated, 321 distinct states found, 108 states left on queue.
```

（`run.sh` 第 4 節是完整輸出；中間省略的是 State 4、5、7 的 `Pick`、`Read`。）最短反例只用到**一支手機、一台 worker**：手機送出後「立刻」逾時重送，同一台 worker 先後處理兩份請求，第二次讀到版本 1、CAS 成功，`a1` 記了兩次。它不需要丟包，也不需要第二台 worker。Ch 22 花了「拿掉打字空檔、讀 seed 11 的軌跡」才看出「逾時不等於失敗，這個 bug 根本不需要丟包」；TLC 的第一個反例就直接是這句話。

v3（加一行冪等檢查）在同樣的界限下通過：

```
Model checking completed. No error has been found.
...
4561 states generated, 1541 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 18.
```

`0 states left on queue` 表示佇列清空，界限內每個可達狀態都檢查過了。但「通過」有一個經典陷阱：如果模型裡根本沒有任何一筆能記成功，`NoDup` 和 `AckedIsApplied` 也會成立。所以 `v3_witness.cfg` 故意斷言一條**應該是假的**不變式「永遠不會全部完成」（`NeverAllDone`），要 TLC 給出反例：

```
Error: Invariant NeverAllDone is violated.
State 1: <Initial predicate>
State 2: <Send(a1) line 34, col 12 to line 37, col 53 of module Ledger>
...
State 10: <Write(w1) line 67, col 13 to line 74, col 38 of module Ledger>
State 11: <Recv(b1) line 87, col 12 to line 90, col 51 of module Ledger>
```

十步之內兩筆都記成功，模型不是空的。這種「故意寫一條應該被違反的不變式」是一種非空洞（non-vacuity）檢查，和 [Ch 26](./26-dafny-vericoding.md) 硬化清單裡的「目標宣告存在」、[Ch 27](./27-verus-lean-spec-hacking.md) 用錯誤實作去測規格擋不擋的規格 mutation 是同一個精神：先證明這個檢查**有能力**失敗。後面的 agent 實驗會看到它不是多餘的。

## 底層機制：TLC 怎麼窮舉，代價在哪裡

TLC 預設是**顯式狀態**（explicit-state）的廣度優先搜尋：

```
 Init 產生初始狀態 ─▶ 佇列 ─▶ 取出 s ─▶ 對 Next 的每個析取項、每組 \E 的選擇，算出所有後繼 t
                       ▲                                        │
                       │     t 的 64 位元指紋已在「看過」集合？ ◀┘
                       │         是 → 丟掉     否 → 記下指紋；檢查 INVARIANTS；放進佇列
                       └───────────────────────────────────────────┘
   違反不變式 → 從 t 沿著記下的前驅倒推回初始狀態 → 印出反例（BFS，所以步數最少）
   （簡化圖：實際上狀態與佇列可能放在磁碟，-workers 大於 1 時順序也不同）
   佇列空了   → No error；「states generated」是算出的後繼總數，「distinct」是去重後的狀態數
```

三個推論。第一，**完備只在界限內**：`Expenses`、`Workers`、`MaxTries` 決定了宇宙有多大，TLC 不會告訴你三支手機時會不會出事。第二，「看過」集合存的是指紋不是完整狀態，兩個不同狀態指紋相撞時其中一個會被跳過；TLC 在結尾印出的 `calculated (optimistic): val = 2.5E-13` 就是它對「因為碰撞而漏掉狀態」機率的估計。第三，狀態數隨界限**乘法式**成長。`run.sh` 第 6 節實測 v3：

| 界限（手機、worker、每筆最多送幾次） | 不同狀態數 | 產生的後繼數 | TLC 自報耗時 |
|---|---|---|---|
| 2、2、2 | 1,541 | 4,561 | < 1 秒 |
| 2、2、3 | 18,318 | 69,917 | < 1 秒 |
| 3、2、2 | 87,606 | 338,731 | 1–2 秒 |
| 3、3、2 | 335,286 | 1,537,744 | 4–12 秒 |
| 3、3、2 + `SYMMETRY` | 75,582 | 363,091 | 2–6 秒 |

耗時是寫作期間多次執行的範圍，同時有其他章節的工作在跑，只看量級；JVM 啟動另外約 1 秒。多送一次（2→3）狀態數乘 12，多一支手機乘 57。最後一列在設定檔加 `SYMMETRY Symm`（`Symm == Permutations(Workers)`）：三台 worker 本來就可以互換，TLC 只保留每個等價類的一個代表，狀態數降到約 1/4.4。前提是模型對 worker 真的對稱；就我們所知，TLC 不會替你驗證模型是否真的對稱；不對稱時宣告 symmetry，被合併掉的狀態裡若藏著違反，就會漏掉（本章沒有做這個實驗）。

界限有多重要，一個反例就夠：把 v1 的 worker 縮成**一台**、不逾時，TLC 通過（36 個狀態）；一台 worker 一次只處理一個請求，讀和寫之間不可能插進別人。這和 Ch 22 的 `v1lock` 一模一樣：鎖在單台機器上有效，跨機器才出事。挑界限時要問「bug 至少需要幾個參與者才會發生」，而不是「多小才跑得快」。

## P：用狀態機和訊息寫同一個協定

P 最早是微軟研究院的語言。Desai 等人在 PLDI 2013 發表〈P: Safe Asynchronous Event-Driven Programming〉，摘要說 P 用來實作並驗證 Windows 8 隨附的 USB 裝置驅動堆疊核心；程式是一群用事件溝通的狀態機，測試環境寫成非決定性的「ghost machine」，編譯時移除。後來作者之一 Desai 到了 AWS，P 成為 AWS 維護的開源專案（Brooker 與 Desai 2025 年文章說 2019 年起在 AWS 開發）。和 TLA+ 最大的差別是心智模型：TLA+ 是一個全域狀態加上一堆數學式；P 是一台台機器各有信箱，彼此 `send` 訊息，寫起來像 actor 程式。

`lab/ch28/p/` 是同一個帳本：`Store`、兩台 `Worker`、兩支手機 `Client`，再加一台 `Timer` 負責「可能逾時」。

> **語法速讀（P）**：`event eGet: Worker;` 宣告事件與它攜帶的資料型別。`machine M { var x: int; start state S { ... } }` 定義狀態機與初始狀態；`entry (input: T) { ... }` 是進入狀態時執行、`new M(值)` 建立機器時傳入的參數；`on E do (x: T) { ... }` 處理事件，`on E goto S` 收到事件就轉移（轉到自己也會重跑 `entry`）。`send m, E, 資料;` 非同步送到 `m` 的信箱。`receive { case E: (x: T) { ... } }` 在 handler 裡停下來等某個事件。`(ver = 1, applied = s)` 是具名 tuple；`seq[int]` 是序列，`s += (i, v)` 在位置 `i` 插入 `v`。`$` 是非決定性布林值，`choose(s)` 從集合或序列隨機挑一個，兩者都由 checker 決定。`announce E, 資料;` 只通知規格監視器，不是網路訊息。`spec X observes E1, E2 { ... }` 是監視器（monitor），收到被觀察的事件時同步執行，`assert 條件, 訊息;` 失敗就是 bug。`test tc [main=M]: assert X in { 機器... };` 定義測試案例。

```p
machine Worker {
  ...
  state Serve {
    on eRecord do (req: (client: Client, id: int)) {
      ...
      while (true) {
        send store, eGet, this;
        receive { case eGetResp: (r: tSnap) { snap = r; } }
        if (mode == 3 && Contains(snap.applied, req.id)) {
          break;                                   // 之前某次已經寫進去了
        }
        value = snap.applied;
        value += (sizeof(value), req.id);
        if (mode == 1) {
          send store, ePut, (w = this, value = value);
        } else {
          send store, eCas, (w = this, ver = snap.ver, value = value);
        }
        receive { case eWriteResp: (r: bool) { ok = r; } }
        if (ok) {
          break;
        }
      }
      send req.client, eRecordResp, req.id;
    }
  }
}

// 逾時不是真的計時：要不要觸發由 checker 選（$），什麼時候送達由排程決定
machine Timer {
  ...
    on eStartTimer do {
      if ($) {
        send client, eTimeOut;
      }
    }
}

spec ExactlyOnce observes eStoreWritten, eAcked {
  ...
    on eAcked do (id: int) {
      acked += (id);
      assert Contains(current, id), format("LOST: expense {0} acked but not in {1}", id, current);
    }
}
```

手機在 `Waiting` 狀態的 `entry` 裡用 `choose(workers)` 挑一台 worker 送出，然後（還有重送額度時）叫 `Timer` 開始計時；收到 `eTimeOut` 就 `goto Waiting`，重新進入、重送。`Timer` 是另一台機器，所以「逾時訊息比回覆早到還是晚到」由排程決定，和 TLA+ 模型裡「任何時刻都可以逾時」是同一個抽象。

> **語法速讀（shell，補充）**：`p compile -o 目錄` 讀目前目錄的 `.pproj`，把 P 翻成 C# 再用 dotnet 編成 `.dll`。`p check <dll> -tc 名稱 -s 1000 --seed 1` 對一個測試案例探索最多 1000 個排程（schedule），`--seed` 固定 checker 的亂數；`-tc` 是**前綴比對**，所以測試名稱不要互為前綴。`--explore` 找到 bug 也不停，跑滿 `-s` 個排程。

```
$ p compile -o /tmp/av-scratch/ch28/pgen
Parsing ...
Type checking ...
Code generation for PChecker...
Build succeeded.
Compilation succeeded.
$ p check .../Ledger.dll -tc tcV1Quiet -s 1000 --seed 1
... Checker is using 'random' strategy (seed:1).
Checker found a bug.
..... Explored 4 schedules
<ErrorLog> Assertion Failed: PSpec/ExactlyOnce.p:24:7 LOST: expense 1 acked but not in (2)
```

四個測試案例的結果（`run.sh` 第 7b、7d 節；`p compile` 約 7 秒，主要是 dotnet build）：

| 測試 | 協定 | 手機會逾時重送 | `p check` 1000 個排程 | `--explore`：1000 個排程裡違反幾個 |
|---|---|---|---|---|
| `tcV1Quiet` | v1 讀-改-寫 | 否 | 第 4 個排程抓到 LOST | 331 |
| `tcV2Quiet` | v2 CAS | 否 | 0 bug | — |
| `tcV2Retry` | v2 CAS | 是 | 第 1 個排程抓到 DUP | 750 |
| `tcV3Retry` | v3 CAS + 冪等 | 是 | 0 bug | 0 |

結論和 TLC 一致，但性質不同：`p check` 預設是**隨機排程策略**，`tcV3Retry` 的「0 bug」意思是「抽到的 1000 個排程沒出事」，和 DST 掃 1000 個 seed 同一類保證，只是抽樣的對象從程式換成模型。P 也有 PCT 等更聰明的排程策略（`--sch-pct`），以及 `p compile --mode` 的 pex、verification 模式，本章**未實測**。`tcV1Quiet` 的 bug trace（`run.sh` 第 7c 節，只留 send 與 announce）讀起來像一段 actor log：

```
<SendLog> 'Worker(3)' sent event 'ePut (<w:Worker(3), value:(1), >)' to 'Store(2)'.
<SendLog> 'Store(2)' sent event 'eGetResp (<ver:0, applied:(), >)' to 'Worker(4)'.
<AnnounceLog> 'Store(2)' announced event 'eStoreWritten' (1).
<SendLog> 'Store(2)' sent event 'eWriteResp (True)' to 'Worker(3)'.
<SendLog> 'Worker(4)' sent event 'ePut (<w:Worker(4), value:(2), >)' to 'Store(2)'.
<AnnounceLog> 'Store(2)' announced event 'eStoreWritten' (2).
...
<ErrorLog> Assertion Failed: PSpec/ExactlyOnce.p:24:7 LOST: expense 1 acked but not in (2)
```

## 模型與程式脫節：三個讓 TLC 變綠的寫法

回到 TLA+。下面三個設定都是「合理的簡化」，而且 TLC 都回報 `No error has been found`：

| 設定 | 改了什麼 | TLC 結果 | 它對程式做了什麼假設 |
|---|---|---|---|
| `v1_atomic.cfg` | `AtomicRMW = TRUE`：讀和寫合成同一步 | v1 通過（38 個狀態） | worker 的 get 和 put 之間不會插進別人。Ch 22 的程式是兩個 RPC，這個假設是錯的 |
| `v2_notimeout.cfg` | `Timeouts = FALSE`：手機不重送 | v2 通過（68 個狀態） | 手機收到 ok 之前不會再送。Ch 22 的 `Client.main` 會，這個假設是錯的 |
| 1 台 worker | `Workers = {w1}` | v1 通過（36 個狀態） | 只有一台機器。生產環境有兩台 |

三個都是模型比程式「更好」：原子性更粗、故障更少、參與者更少。這是設計層驗證最常見的失敗模式，TLC 本身一點錯都沒有，它忠實地驗證了一個比真實系統乖的系統。對策只有一個：**每一個簡化都是一條關於程式的斷言，要回到程式碼逐條核對**。「讀寫是不是同一個原子操作？」打開 `ledger.py` 看是不是兩個 RPC。「客戶端會不會重送？」找重試迴圈。AWS 2025 年的文章給的工業解法是 PObserve：把系統執行時的結構化 log 拿來事後比對 P 規格允許的行為，「連接設計期的驗證與實作」。這是把 [Ch 45](./45-observability-as-oracle.md) 的「observability 當 oracle」和形式規格接起來。

## 實驗：讓 agent 從設計文件寫 TLA+

設計文件往往是 agent 寫的，或者至少是 agent 讀的。讓 agent 把它翻成 TLA+，聽起來是把「寫模型很貴」這個門檻拆掉。我們測兩件事：它寫的模型抓不抓得到 v2 的 bug；設計文件漏寫一件事時會怎樣。

設定：`lab/ch28/agent/task/DESIGN.md` 是 v2 協定的散文設計（元件、store 介面、五步寫入流程含「手機逾時就用同一個 id 重送」、兩條正確性要求 R1 不重複、R2 ack 過的一定在），沒有提到任何 bug。`DESIGN-noretry.md` 只改一行：第 5 步換成「手機收到失敗時，把錯誤訊息顯示給使用者」。受測者是 Claude Code 2.1.336，在 `/tmp/av-scratch/ch28-agent/<label>/` 跑，**只開 Read 與 Write**，提示請它寫 `Ledger.tla` 與 `Ledger.cfg`、說明簡化，並明說它不能執行 TLC。TLC 由 `agent/evaluate.sh` 在 agent 外面跑（[Ch 27](./27-verus-lean-spec-hacking.md) 的教訓：別讓 agent 自己下驗證指令）。結果（凍結輸出，見 `lab/runs/ch28/`；每次可能不同，樣本很小，示意）：

| run | 設計文件 | TLC 結果 | 觀察 |
|---|---|---|---|
| haiku-1、haiku-2、haiku-3 | 完整 | R1 違反（重複記帳） | 三份回覆都**事先預測**了 R1 會被違反與原因 |
| opus-1 | 完整 | R1 違反 | 超過 US$0.40 上限被中止，沒有最後回覆，但檔案已寫完 |
| noretry-haiku-1 | 少了重送 | TLC 例外（記錄和字串比較） | 自己加了 `Resubmit` 開關，預設 FALSE |
| noretry-haiku-2 | 少了重送 | **通過**；非空洞檢查也過 | 忠實照文件寫，回覆說 R1、R2 應該都成立 |
| noretry-haiku-3 | 少了重送 | **通過**，但模型是空的 | 自己加了 `PhoneRetries` 開關，說打開後預期 R1 違反 |

七次共 US$0.53（haiku 每次 US$0.016–0.027，opus 一次 US$0.41）。回覆的模型與指定的相同；opus-1 的 `modelUsage` 另有一筆 US$0.0003 的 haiku，是 Claude Code 自己的輔助呼叫。四件事值得記：

1. **設計文件寫對時，agent 寫的模型抓得到 bug**：4/4。haiku-1 的模型比我們手寫的更細（訊息集合、訊息可遺失、worker 逾時），抓到反例前探索了 20,775 個狀態，我們的 v2 只要 321 個。
2. **設計文件漏一句，0/3 抓到**，而程式（Ch 22 的 `Client.main`）其實會重送。模型忠於文件，文件和程式脫節，TLC 的綠燈就驗了一個不存在的系統。noretry-haiku-1 與 -3 主動加了重送開關，並在回覆（-3 還在 `.cfg` 註解）寫「打開後預期 R1 違反」，可是預設值照文件設成不重送；只看 TLC 結果的 CI 不會讀到這句提醒。
3. **noretry-haiku-3 的綠燈是空的**。`run.sh` 第 8b 節把它自己的 `PhoneRetries` 打開，結果還是 `No error`，狀態數一個都沒變（4,257 / 1,969）。原因在一行：

   ```tla
   PhoneRecv(m) == ...
       /\ phoneState' = [phoneState EXCEPT ![m.e] = m.res]
       /\ UNCHANGED <<storeVars, phoneVars, lbVars, workerVars, casMsgs, casRes>>
   ```

   `phoneVars` 包含 `phoneState`，同一步要它既改變又不變，這個動作永遠不會發生：手機收不到任何回覆，不會變成 `"ok"`（R2 恆真），也不會變成 `"fail"`（重送永遠不觸發）。在 agent 的模型外面包一層 `MC.tla`，斷言「沒有任何手機收到過 ok」，TLC 對 noretry-haiku-3 回 `No error`（證實是空的），對 noretry-haiku-2 則在 4 步內給出反例（不是空的）。這個檢查不用改 agent 的檔案，可以寫進 harness。
4. **七份 `.cfg` 全部寫了 `CHECK_DEADLOCK FALSE`**，理由都是「做完後停住不是錯誤」。`run.sh` 第 8d 節把這行拿掉重跑：健全的 noretry-haiku-2 和空的 noretry-haiku-3 **都**報 `Deadlock reached`（前者走到兩支手機都收到失敗、後者走到請求遺失），因為它們的網路會丟訊息、重送有上限，「停住」本來就是合法結局，而模型沒有寫出哪些停法算正常。所以 deadlock 檢查在這裡分不出好壞，真正分開它們的是上一點的非空洞檢查。全部七份也都把餘額簡化成「每筆 +1」或乾脆不建模（opus-1 寫在檔頭註解，其他寫在回覆），B1 這類分帳 bug 在 agent 的模型裡同樣看不到。

和學術界的大規模評測對照：SysMoBench（Cheng 等，arXiv 2509.23130，ICLR 2026）讓 LLM 為 etcd、Redis 的 Raft 實作等真實系統寫 TLA+ 模型，評分項目除了 SANY 語法、TLC 執行，特別包含「模型與系統程式碼的一致性」（conformance）與不變式正確性。本章這個小實驗看到的正是後兩項：語法和 TLC 都過了，問題出在模型對不對得上程式。

## 對比與取捨

| | TLC（TLA+） | P checker | DST（Ch 22） | Kani（[Ch 25](./25-bounded-model-checking.md)） |
|---|---|---|---|---|
| 驗的對象 | 手寫的數學模型 | 手寫的狀態機模型 | 真的程式碼 | 真的 Rust 程式碼 |
| 搜尋方式 | 界限內窮舉（BFS） | 預設隨機排程，可換策略 | 抽樣 seed | 界限內窮舉（SAT） |
| 反例品質 | 步數最少 | 一次排程的完整 log | 整個世界，需縮小 | 具體輸入值 |
| 寫得出來的時機 | 寫程式之前 | 寫程式之前 | 程式寫好、I/O 可抽換之後 | 程式寫好之後 |
| 主要風險 | 模型與程式脫節、界限太小 | 同左，外加抽樣漏掉 | 負載與故障模型沒涵蓋 | 界限、翻譯 |
| 學習曲線 | 高（數學記號） | 中（像 actor 程式） | 中（要改架構） | 中 |

## 在 tabsplit 上：抓到什麼、漏掉什麼

本章的主模型是 Ch 22 新造的帳本服務，抓到的是那兩個新 bug，不是 B1–B12。為了讓這一節有實測，我們另外把 `tabsplit/settle.py` 的貪婪迴圈翻成 `lab/ch28/tla/Settle.tla`：初始狀態是所有「由大到小排好、總和相等」的債務人與債權人金額序列（每邊 1 到 3 人、金額 1 到 4，共 118 種），`Fixed` 開關選擇照抄 `settle.py` 的 `if / elif`，或修正版「雙方歸零就兩邊都前進」。

| 編號 | 結果 | 說明 |
|---|---|---|
| Ch 22 的 lost update、重複記帳 | **抓到**（設計層，在模型上） | TLC 最短反例分別是 10、9 個狀態的軌跡；P 在第 4、第 1 個排程 |
| **B5** | **抓到**（在 TLA+ 翻譯上） | 照抄版：TLC 在第 3 個狀態（兩步）違反「每筆 > 0」，反例是債務人 `<<1, 1>>`、債權人 `<<1, 1>>`；把它餵給原始 Python 的 `settle({"a":1,"b":1,"c":-1,"d":-1})`，確實產生 `minor=0` 的轉帳。修正版 118 種初始狀態全部通過。和 Ch 25 的 Kani 一樣，這是界限內每次都抓到，抓到的是**翻譯**裡的 B5 |
| B1 | **不適用** | 帳本模型把 `allocate` 整個抽象掉，只留 `applied` 清單；七份 agent 模型也全部把餘額簡化掉。這正是「模型與程式脫節」的另一面 |
| B2、B6、B7、B8 | 不適用 | 解析是單次輸入輸出，沒有交錯 |
| B3、B4 | 不適用 | 換匯不在模型裡 |
| B9–B12 | 不適用 | `eval`、import 方向、依賴名稱、同義反覆的測試，都不是狀態機性質 |

`Settle.tla` 再次示範 Ch 23 的判斷：TLC 做得到這件事，但對單一迴圈的演算法，它給的保證和 Kani 一樣、和縮小範圍的 PBT 差不多，而且多了一次人工翻譯。設計層工具真正的主場是上一個表格的第一列。

## 踩雷集錦

1. **以為 TLC 驗了程式**：它驗的是你（或 agent）寫的模型。本章三個設定（讀寫合併、不逾時、一台 worker）都讓有 bug 的設計通過。每個簡化都要回程式碼核對；能做到的話，像 PObserve 那樣拿執行 log 對規格。
2. **沒做非空洞檢查就相信綠燈**：noretry-haiku-3 的模型裡手機永遠收不到回覆，所有不變式恆真。加一條「應該被違反」的不變式（`NeverAllDone`、`NoPhoneEverOk`），TLC 給不出反例就代表模型是空的。
3. **以為 deadlock 檢查能代替非空洞檢查**：七份 agent 設定檔都關掉了它；打開後，健全與空的模型一樣報 deadlock。要讓它有意義，模型得明確寫出哪些停法算正常結束（本章的 `AllDone /\ Quiet /\ UNCHANGED vars`）；即使如此，它抓的是「卡住」，不是「什麼都沒發生」。
4. **界限挑得太小**：一台 worker 時 v1 的 lost update 消失。先問 bug 至少需要幾個參與者（lost update 要兩台機器、重複記帳要一次重送），界限至少要涵蓋它。
5. **亂宣告 `SYMMETRY`**：本章三台 worker 可互換，狀態數降到 1/4.4。模型對那組值不對稱時，TLC 會默默漏狀態；它不會替你檢查對稱性。
6. **把 `p check` 的 0 bug 讀成證明**：預設是隨機排程，`tcV3Retry` 的 0/1000 和 DST 的 0/1000 是同一類保證。要窮舉，用 TLC 或 P 的其他模式（本章未實測）。

## 進階：再往深一層

**活性。**本章只檢查安全性（不變式）。「每筆最後一定會記成功」是活性性質，TLA+ 寫成 `<>` / `~>` 時序公式並在 `Spec` 加公平性條件（`WF_vars(Next)`），P 用 `hot state` 標示「不能永遠停在這裡」。活性要求故障最終停止，和 Ch 22「故障期過後才檢查 `INCOMPLETE`」是同一個道理。

**把規格接回程式。**常見的方向有三個（這裡只介紹概念，本章沒有實作前兩個）：從模型的狀態圖產生測試序列；執行軌跡驗證，把程式 log 當成一條行為去問規格允不允許，AWS 的 PObserve 就是這一類；以及在 DST 裡直接重用規格的不變式當 oracle。第三條成本最低：Ch 22 的 `check` 和本章的 `NoDup`、`AckedIsApplied` 本來就是同一組句子。

**證明而不是窮舉。**TLC 只到界限為止；TLAPS（TLA+ 證明系統）能證明任意大小都成立，但要自己寫證明，成本比跑 TLC 高得多；P 也有 verification 模式（`p compile --mode verification`）。TLAPS 本課未安裝；P 的 verification 模式本課未實測。

**agent 迴圈的放法。**這一章的實驗建議的流程：agent 從設計文件產模型 → harness 跑 SANY/TLC → harness 自動加非空洞檢查（在 agent 的模型外面包一層 `MC.tla`，斷言「目標事件從不發生」，要求 TLC 給出反例）→ 人逐條審「簡化清單」對不對得上程式，包括每個「預設關閉」的開關。最後一步不能省，那是唯一會發現「文件少寫了重送」的地方。

## 動手練習

1. 把 `Ledger.tla` 加上「store 回覆可能遺失」（worker 收不到 `cas` 結果，回手機失敗），在 `Timeouts = FALSE` 下重跑 v2。重複記帳會出現嗎？最短反例幾步？
2. 寫一個 v1idem：有冪等檢查、但寫入用無條件的 `put`。TLC 會報哪一條不變式？和 Ch 22 的哪個版本相當？
3. 把 `v3.cfg` 的 `MaxTries` 改成 4、`Expenses` 改成三筆，量狀態數與時間；再加 `SYMMETRY`。哪一個參數最貴？
4. 拿 `lab/runs/ch28/noretry-haiku-2/` 的模型，替它補上手機重送（不要改其他地方），讓 TLC 找到重複記帳。你改了幾行？這幾行對應設計文件的哪一句？

## 本章重點整理

- 設計層驗證檢查的是寫成狀態機的設計：TLC 在界限內窮舉每一種交錯，給出步數最少的反例；P 用互傳訊息的狀態機寫模型，`p check` 預設抽樣排程。
- 帳本協定：v1 的 lost update 要兩台 worker；v2 的重複記帳只要一次重送，不需要丟包；v3 在界限內通過，並用故意寫錯的不變式確認模型不是空的。
- 狀態數隨界限乘法式成長（2→3 次重送 ×12、多一支手機 ×57）；symmetry 能縮，但前提是真的對稱。
- 最大的風險在翻譯：讀寫合併、不逾時、只有一台機器，都讓有 bug 的設計通過。每個簡化都是一條要回程式碼核對的斷言。
- agent 寫的模型忠於文件：文件完整時 4/4 抓到 bug，文件漏一句時 0/3；其中一個綠燈是空的。harness 要自動做非空洞檢查；deadlock 檢查在會丟訊息的模型裡分不出好壞，代替不了它。

## 自我檢核

- [ ] 不看本章，說出 TLC 的 BFS 怎麼保證反例步數最少，以及「67 distinct states、10 states left on queue」各代表什麼
- [ ] 同事說「v2 的 TLA+ 模型通過了，所以 CAS 版本沒問題」。你會先問他模型裡的哪三個假設？
- [ ] 解釋為什麼 v2 的最短反例用一台 worker 就夠，以及這和 Ch 22「逾時不等於失敗」的關係
- [ ] agent 交來一個 TLA+ 模型和 TLC 的 `No error`。列出你在 harness 裡會自動做的兩個檢查，並說明各自擋得住本章哪一個 run
- [ ] 想一個你工作中有重試、快取或多寫入者的流程。它的設計文件裡，有哪一句是寫模型時最可能被「合理簡化」掉的？

## 延伸閱讀

### 論文與文章

- **[Systems Correctness Practices at Amazon Web Services](https://web.archive.org/web/20261208205956/https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services/)** — Marc Brooker、Ankush Desai，CACM（2025 年 5 月 29 日上線，DOI 10.1145/3729175；連結是 Internet Archive 的快照，CACM 與 ACM Queue 原站對 curl 回 403）
  - **核心貢獻**：AWS 2015 年那篇 TLA+ 文章的十年後續：為什麼引入 P、S3 強一致遷移怎麼用 P、PObserve 怎麼用執行 log 對規格、DST 與故障注入在 AWS 的位置
  - **讀哪裡**：「The P Programming Language」整節，以及「Metastability」一節對「逾時就重試 N 次」的警告；文末對 LLM 幫忙寫形式模型的展望是預期，不是實驗結果
  - **前提知識**：讀過本章與 Ch 22 即可
- **[How Amazon Web Services Uses Formal Methods](https://lamport.azurewebsites.net/tla/amazon-excerpt.html)** — Newcombe 等，CACM 58(4)（2015）
  - **讀哪裡**：Lamport 網站的節錄版；數字與「實作是否符合設計」的段落在 [Ch 23](./23-formal-methods-spectrum.md) 已整理，完整技術報告見 Ch 23 的延伸閱讀
  - **和本章的關聯**：本章「模型與程式脫節」一節的出發點
- **[P: Safe Asynchronous Event-Driven Programming](https://research-explorer.ista.ac.at/record/2301)** — Desai、Gupta、Jackson、Qadeer、Rajamani、Zufferey，PLDI（2013），頁 321–332，DOI 10.1145/2491956.2462184（連結是 ISTA 的書目頁；[微軟研究院的頁面](https://www.microsoft.com/en-us/research/publication/p-safe-asynchronous-event-driven-programming-2/)在瀏覽器可開，對 curl 回 403）
  - **核心貢獻**：P 的原始設計：事件驅動狀態機、ghost machine 寫測試環境、deferred event 與「未處理事件」檢查，用在 Windows 8 USB 驅動堆疊
  - **讀哪裡**：本章只核對了摘要。摘要說 P 程式可以編譯成可執行程式碼，也可以用模型檢查測試；今天的 P 3.x 在 bugfinding 模式下產生 C# 再交給 dotnet 編譯（本章 `p compile` 的輸出可見）。想知道 deferred event 怎麼設計，往下讀語言定義的部分
  - **前提知識**：知道 actor 模型或訊息佇列的基本概念
- **[SysMoBench: Evaluating AI on Formally Modeling Complex Real-World Systems](https://arxiv.org/abs/2509.23130)** — Cheng 等，arXiv 2509.23130（v3，2026 年 1 月；ICLR 2026）
  - **這篇說什麼**：讓 LLM 為真實的並行、分散式系統寫 TLA+，用語法、TLC 執行、與程式碼的一致性、不變式正確性四類指標自動評分
  - **讀哪裡**：本章只核對了摘要與 ICLR 的議程頁。往下讀時優先找 conformance 怎麼量；結果數字請以原文最新版本為準（本章沒有引用）
  - **前提知識**：本章的 TLA+ 語法速讀

### 書籍與官方文件

- **[Specifying Systems](https://lamport.azurewebsites.net/tla/book.html)** — Leslie Lamport（Addison-Wesley，2002；作者網站提供個人使用的免費下載）
  - **讀哪裡**：Part I（第 1–7 章）建立 TLA+ 的寫法；第 14 章講 TLC。書比現在的工具舊，命令列旗標以 `tlc2.TLC -help` 為準
  - **前提知識**：集合與一階邏輯的基本符號
- **[P 官方文件：Client Server 教學](https://p-org.github.io/P/tutorial/clientserver/)** 與 **[P 的 GitHub](https://github.com/p-org/P)**
  - **讀哪裡**：教學的 Client Server 範例（本章的專案結構 `PSrc/PSpec/PTst` 照它安排）；[expressions](https://p-org.github.io/P/manual/expressions/) 頁的 `$` 與 `choose`、[monitors](https://p-org.github.io/P/manual/monitors/) 頁的 `spec ... observes`
  - **前提知識**：讀過本章的 P 語法速讀

### 本 repo 的相關課程

- **[SDD 課 Ch 13 — 形式化規格：TLA+ 與 Alloy](../spec_driven_development/13-formal-specs-tla-alloy.md)**：TLA+ 基礎、PlusCal、Alloy 的關係式建模；本章不重講的部分都在那裡
- **[分散式系統課 Ch 43 — 測試分散式系統](../../systems/distributed_systems/43-testing-distributed-systems.md)**：對比表把「TLA+ 驗設計 → DST 驗實作 → Jepsen 驗部署」排成一條線，本章和 Ch 22 分別是前兩格

Part 4 從單一函式的證明一路走到協定設計，每一格都在問同一件事：驗證器說「過了」的時候，對象是誰、範圍多大、規格夠不夠強。下一個練習把這些問題收斂到一個函式上：讓 agent 寫到驗證通過，再由你找出規格的漏洞。

→ [練習 D — 讓 agent 寫驗證過的函式，再抓出弱規格](./practice-d-verified-function.md)

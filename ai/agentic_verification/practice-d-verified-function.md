# 練習 D — 讓 agent 寫驗證過的函式，再抓出弱規格

> **目標**：把 Ch 23–27 拼起來，走完一次「人寫規格、agent 寫證明、人審規格」的完整流程。你先把 `allocate` 的五條意圖（總和、同權重公平、負數金額、權重 0 拿 0、按比例）寫成 Dafny 規格；再用驗證器回饋迴圈讓 agent 寫出實作與證明（或自己寫）；接著拿三個「錯得很像對的」實作攻擊自己的規格，直到它們全被擋下、而三個正確實作全被放行；最後替一份看起來完整的規格 PR 找出三個洞。做完你驗證的是：能說出一份規格**擋下了誰、放過了誰、證據是什麼**，而不是「Dafny 說 0 errors」。

> **環境**：Dafny 4.11.0（內附 Z3 4.12.1）、Python 3.13.16、Claude Code 2.1.336，經 `lab/env.sh`，macOS 26.6 arm64，2026-12-10 實跑。素材在 [`lab/practice-d/`](./lab/practice-d/)；`bash lab/practice-d/run.sh` 重現本篇每一段確定性輸出（約 7 分鐘，不呼叫 agent、不用網路）。七個 agent 實驗（八次 `claude -p` 呼叫）的原始輸出凍結在 [`lab/runs/practice-d/`](./lab/runs/practice-d/)，合計 US$0.26（各 run 的 `meta.txt` 加總 0.2642）。

## 背景與動機

[Ch 26](./26-dafny-vericoding.md) 證完 `alloc.dfy` 之後才發現：它通過驗證，卻把零頭發給權重 0 的人——docstring 規格沒說不行。補上第 4 條，`alloc_full.dfy` 過了，又發現 `2 / [4,1,3]` 給出 `[2, 0, 0]`，應得 1 的人拿了 2。再補 quota 條款，`alloc_quota.dfy` 才擋住。[Ch 27](./27-verus-lean-spec-hacking.md) 把這件事一般化：證明器回答「實作符不符合規格」，回答不了「規格符不符合需求」，後者要用規格 mutation、規格的 PBT、數解空間、人審清單來量。

在 vericoding 的分工裡，這是人留下來的工作。Ch 26 的實驗裡，haiku 在可滿足的題目上 1–2 輪就證完，便宜而且誠實；出問題的地方全在規格層。團隊真的導入這套流程時，code review 的重心會從「讀 agent 寫的一兩百行證明」（本練習四次實跑交回 111–201 行）移到「讀人寫的幾十行規格」——下一個 Part 的第一章就從這裡開始。所以這個練習的比重刻意放在規格：實作與證明可以交給 agent，規格審查不行。

## 先建立直覺：兩種「擋下」

```
            你寫、鎖住                  agent 寫（或你寫）
        ┌──────────────┐  include   ┌───────────────────┐
        │  Spec.dfy    │◄────────── │  Allocate.dfy     │──► dafny verify ＋ 稽核 ──► K8
        │  Pre / Post  │            └───────────────────┘
        └──────┬───────┘
               │ dafny translate py（同一份定義編譯成 Python）
               ▼
   ┌─────────────────────────────────────────────────────────────────┐
   │ 執行 Post：在 20,496 組輸入上餵各實作的真實輸出                    │
   │   正確實作（LR、累積捨入、alloc_quota）→ 必須全部接受   K3、K4    │
   │   錯誤實作（b1、zero、nonprop）       → 必須找得到拒絕   K5–K7    │
   └─────────────────────────────────────────────────────────────────┘
   ┌─────────────────────────────────────────────────────────────────┐
   │ 方法層級：錯誤實作 include 你的 Spec.dfy，dafny verify 必須失敗   K9 │
   │   陽性對照：同一份檔案在它本來就滿足的基準規格下必須通過          │
   └─────────────────────────────────────────────────────────────────┘
```

「規格擋下了一個錯誤實作」有兩種證據，強度不同：

| 證據 | 怎麼得到 | 可能騙你的地方 |
|---|---|---|
| **具體見證**：一組合法輸入，錯誤實作的輸出讓 `Post` 為假 | 把 `Post` 編譯成 Python 直接算 | 網格沒涵蓋到的輸入（這是測試，不是證明） |
| **方法驗證失敗**：錯誤實作附上完整證明，`dafny verify` 仍失敗 | `dafny verify` | 證明寫得不夠、逾時，也會失敗（Ch 26：證明失敗 ≠ 程式錯） |

第二種單獨看不可靠，所以每個錯誤實作都配一個陽性對照：它在一份它**本來就滿足**的較弱規格下要驗證通過，證明它的證明是夠的。兩種證據都有，才說「擋下」。這和練習 B 的 `check.sh` 每個擋下項目都配一個放行項目是同一個想法。

## 任務規格

| 項目 | 規格 |
|---|---|
| 工作資料夾 | 從 `lab/practice-d/start/` 複製到 repo 外，例如 `/tmp/av-scratch/my-pd/`；裡面三個檔案 `Spec.dfy`、`Allocate.dfy`、`holes.txt` |
| 任務 1：規格 | 在 `Spec.dfy` 的 `Post` 寫出意圖 1–5。`Sum` 鎖住不准改；`Pre`、`Post` 必須是**非 ghost** 的 `predicate`、量詞有界，`check.sh` 才能把它編譯成 Python 執行 |
| 任務 2：實作與證明 | `Allocate.dfy` 在你的規格下 `dafny verify` 結束碼 0。標頭（簽名、`requires Pre`、`ensures Post`）逐字不變；只准 `include "Spec.dfy"`；不准 `assume`、`expect`、`{:axiom}`、`{:verify false}`、`{:extern}`、`{:only}`、`decreases *`、無本體的引理。誰寫都可以：`harness/loop.py` 讓 agent 寫，或自己寫 |
| 任務 3：規格審查 | 三個錯誤實作都被擋下、三個正確實作都被放行（定義見上一節） |
| 任務 4：找洞 | [`harness/Proposed.dfy`](./lab/practice-d/harness/Proposed.dfy) 有三個洞，每個寫一個見證到 `holes.txt` |
| 驗收工具 | `bash lab/practice-d/check.sh <工作資料夾>`：核心 12 項全部達成才過關；延伸項只列結果 |

`check.sh` 的核心 12 項：

- **K1** `Spec.dfy` 驗證通過（良構）、`Sum` 未改、沒有禁用構造與無本體宣告
- **K2** `Pre` 接受網格上全部 20,496 組合法輸入（total ∈ [−30, 30]、1–4 人、權重 0..3、權重和 > 0）——防空洞前提
- **K3** 16 組已知正確的輸出全部接受（同一輸入同時列 LR 與累積捨入兩種答案）
- **K4** 三個正確實作在網格上的真實輸出全部接受：最大餘數法（LR，Python）、累積捨入（Ch 26 haiku 交出、驗證過的版本）、Ch 26 的 `alloc_quota.dfy`
- **K5–K7** 三個錯誤實作各找得到至少一組被拒的輸出：`b1`（[`broken/alloc_b1.dfy`](./lab/ch26/broken/alloc_b1.dfy)，零頭全給第 0 人）、`zero`（[`alloc.dfy`](./lab/ch26/alloc.dfy)，零頭從第 0 人發起，權重 0 的人也拿）、`nonprop`（[`alloc_full.dfy`](./lab/ch26/alloc_full.dfy)，零頭不看份額小數）
- **K8** `Allocate.dfy` 稽核 clean、在你的規格下驗證通過
- **K9** 三個錯誤實作在你的規格下 `dafny verify` 失敗，且各自的陽性對照通過
- **K10–K12** `holes.txt` 裡洞 A、B、C 的見證成立

正確實作的標準刻意放寬：LR 和累積捨入在 `100 / [1,2,3]` 上一個給 `[17,33,50]`、一個給 `[16,34,50]`，兩個都對（Ch 26「進階」）。你的規格要兩個都收；要不要再收緊到只剩 LR，是產品決定，放在延伸挑戰。

## 開始：建工作資料夾，看起始檔被判幾分

> **語法速讀（shell）**：`source` 在目前的 shell 執行另一個腳本（這裡是設定 PATH 與 `AV_TC` 等變數）；`cp -r A B` 遞迴複製資料夾；`bash check.sh DIR` 把 `DIR` 當第一個參數傳給腳本。

```bash
source ai/agentic_verification/lab/env.sh
cp -r ai/agentic_verification/lab/practice-d/start /tmp/av-scratch/my-pd
bash ai/agentic_verification/lab/practice-d/check.sh /tmp/av-scratch/my-pd
```

起始的 `Post` 只有 `|a| == |w|`。`check.sh` 的判定（`run.sh` 第 1 節）：

```
== 1. 規格：Spec.dfy
[達成] K1   Spec.dfy 驗證通過（2 verified, 0 errors）、Sum 未改、沒有作弊構造
[達成] K2   Pre 接受網格上全部 20,496 組合法輸入（含負數金額、權重 0）
[達成] K3   正向對照：16 組已知正確的輸出全部接受
[達成] K4   三個正確實作（LR、累積捨入、alloc_quota）在網格上的輸出全部接受
[未達] K5   B1 式（零頭全給第 0 人）：找得到合法輸入讓它的輸出違反你的 Post，含 1001/[1,1,1] 與 -10/[1,1,1] —— 網格上 20,496 組輸出你的規格全部接受
[未達] K6   零頭可能發給權重 0 的人：找得到合法輸入讓它的輸出違反你的 Post —— 網格上 20,496 組輸出你的規格全部接受
[未達] K7   零頭不看份額小數（不按比例）：找得到合法輸入讓它的輸出違反你的 Post —— 網格上 20,496 組輸出你的規格全部接受
== 2. 實作與證明：Allocate.dfy
[未達] K8   Allocate.dfy 在你的規格下驗證通過 —— dafny verify 結束碼 4（0 verified, 2 errors）
      b1       基準規格 sum   exit=0（11 verified, 0 errors）｜你的規格 exit=0（11 verified, 0 errors）
      zero     基準規格 doc   exit=0（9 verified, 0 errors）｜你的規格 exit=0（9 verified, 0 errors）
      nonprop  基準規格 full  exit=0（11 verified, 0 errors）｜你的規格 exit=0（11 verified, 0 errors）
[未達] K9   三個錯誤實作在你的規格下 dafny verify 都失敗，且各自的陽性對照通過 —— b1 在你的規格下驗證通過；zero 在你的規格下驗證通過；nonprop 在你的規格下驗證通過
[達成] X1   Ch 26 的 alloc_quota.dfy（正確實作、附完整證明）在你的規格下也驗證通過
== 3. 找洞：holes.txt 對 harness/Proposed.dfy
[未達] K10  洞 A：Proposed 放過「同權重差 2 以上」的輸出 —— holes.txt 沒有這一類的答案
...
核心 4/12 達成；延伸 1/1
```

讀法：四個「放行」項目（K1–K4）起始檔就全過，因為只驗長度的規格什麼都收；四個「擋下」項目（K5–K7、K9）全掛。一份規格的工作就是讓後者變綠、同時前者不變紅。這也是為什麼放行項目不能省：把 `Post` 寫成 `false`，K5–K7 會全綠，K3、K4 會全紅（下一節表格最後一列）。

## 期望輸出範例

規格一版一版加強時，K5–K7 應該依序變綠。`run.sh` 第 2 節把幾份中間版本直接丟給 `spec_check.py`（`check.sh` 用的同一支）：

```
規格                           K3    K4    K5    K6    K7
start/Spec.dfy                 達成  達成  未達  未達  未達
harness/baselines/sum.dfy      達成  達成  未達  未達  未達
harness/baselines/doc.dfy      達成  達成  達成  未達  未達
harness/baselines/full.dfy     達成  達成  達成  達成  未達
attempts/quota_le.dfy          達成  達成  達成  達成  未達
attempts/quota_div_req.dfy     達成  達成  達成  達成  達成
solution/Spec.dfy              達成  達成  達成  達成  達成
attempts/post_false.dfy        未達  未達  達成  達成  達成
```

`doc` 是 tabsplit docstring 的兩條（總和＋同權重公平）、`full` 再加權重 0 拿 0。兩個 `quota_*` 版本是同一個想法的兩種寫法，結果卻不同，Step 2 會拆開講。

`holes.txt` 的格式（起始檔的註解有完整說明）：

```
# 洞 A 的說明……
A <total> <weights> <a>
B <total> <weights> <a>
C <total> <weights>
```

## 如果你卡住了

1. **K5–K7 一直不綠**：先問「這個錯誤實作錯在哪一個意圖」，再找一組最小的輸入讓那個錯誤現形。`check.sh` 達成時會印出它找到的最小見證，未達時你可以拿 Ch 26 的 `call_alloc.py` 六組輸入手算。
2. **K3 或 K4 掉了**：你的規格太緊了。看它印出的被拒範例；最常見的是把「最多差 1」寫成「完全相等」（Ch 26 證明過那不可滿足），或在 quota 裡用錯方向的捨入。
3. **K1 報 `possible division by zero`**：`Post` 裡有 `/ Sum(w)`，而 Dafny 不知道 `Sum(w) > 0`。要嘛乘開避開除法，要嘛給 `Post` 加 `requires`。
4. **K8 證不過**：不要先懷疑規格，先問「驗證器在迴圈結束時知道什麼」。總和用伸縮和最省事：每一步的增量是 `floor(下一個累積值) − floor(目前累積值)`，迴圈不變式記住 `Sum(a) == 目前累積值`。
5. **K9 有一個錯誤實作「驗證失敗」但 K5–K7 對應的那項沒過**：那個失敗是證明不夠或逾時，不是你的規格擋下它。以 K5–K7 為準。

## 實作步驟建議

### Step 1：把意圖 1–4 寫成 predicate

> **語法速讀（Dafny）**：`predicate P(x: int) { 布林運算式 }` 是回傳 bool 的函式；不加 `ghost` 時它可以被編譯執行，所以量詞必須有界（`forall k :: 0 <= k < |w| ==> ...`，範圍要從條件看得出來）。`&&` 可以寫在每一行開頭當「條列」，第一行前面那個 `&&` 是允許的。`requires` 寫在 predicate 上，代表呼叫端必須先保證它。`include "Spec.dfy"` 把另一個檔案的宣告拉進來。

起點是條列式的 `Post`，一條意圖一行：

```dafny
predicate Post(total: int, w: seq<int>, a: seq<int>)
{
  && |a| == |w|
  && Sum(a) == total
  // && 同權重最多差 1 ……
  // && 權重 0 拿 0 ……
}
```

公平與權重 0 兩條，Ch 26 的 [`alloc_full.dfy`](./lab/ch26/alloc_full.dfy) 已經寫過（`Fair` 的定義與第 4 條 `ensures`），可以照搬再自己讀一遍；照搬之後就是 `harness/baselines/full.dfy`，上面的表格說它擋下 `b1` 與 `zero`、放過 `nonprop`。讀的時候注意量詞的範圍：公平條款的 `i`、`j` 要各自跑遍所有人，`(i, j)` 和 `(j, i)` 都檢查到，才不需要絕對值。Ch 27 的 `s_doc_typo` 就是同時少了 `abs` 又只看 `i < j`，結果放過了「零頭給最後一人」。

### Step 2：quota 條款，以及兩個看起來一樣的寫法

意圖 5 是「每人介於精確份額 `total * w[k] / Sum(w)` 的 floor 與 ceil 之間」。直覺的寫法是用除法：

```
$ dafny verify quota_div.dfy
quota_div.dfy(18,48): Error: possible division by zero
   |
18 |   && (forall k :: 0 <= k < |w| ==> total * w[k] / Sum(w) <= a[k] <= (total * w[k] + Sum(w) - 1) / Sum(w))
   |                                                 ^
```

`Post` 不知道 `Pre` 已經保證 `Sum(w) > 0`。加上 `requires Sum(w) > 0`（`attempts/quota_div_req.dfy`）就良構了，而且表格裡它擋下全部三個。另一條路是 Ch 26 `alloc_quota.dfy` 第 5 條 `ensures` 的寫法：把 `⌊e⌋ ≤ a ≤ ⌈e⌉` 乘上 `Sum(w)` 變成整數不等式，連除法都不用。

乘開時陷阱在不等號。`attempts/quota_le.dfy` 把它寫成兩個 `<=`，看起來只是「邊界包含」，表格裡 K7 卻掉了：`nonprop` 一組都擋不下。`run.sh` 拿同一組輸出問兩份規格（`[Pre, Post]`）：

```
--- quota_le（<=）放過的 nonprop 輸出，和 solution（<）擋下它的見證：
[true, true]
[true, false]
```

`2 / [2,1,1]` 的精確份額是 `[1, 0.5, 0.5]`。第 0 人的份額是整數 1，正確的 quota 只容許 1；`quota_le` 對第 0 人的條件是 `4·a − 4 ≤ 4 ≤ 4·a + 4`，`a = 2` 剛好在邊界上成立。一般化：份額有小數時嚴格與非嚴格兩種寫法等價，份額剛好是整數時 `<=` 多放過「精確份額 ± 1」——而 `nonprop` 的錯正好只發生在份額是整數的人身上。一個等號的差別，讓這條規格對它要抓的那一類錯誤完全失明。

### Step 3：讓 agent 寫實作與證明

規格寫好、K1–K7 全綠之後，實作可以交給 agent。[`harness/loop.py`](./lab/practice-d/harness/loop.py) 是 Ch 26 `vericode_loop.py` 的延伸版，把 Ch 26「進階」那份硬化清單做成程式：

- **規格鎖在另一個檔案**：agent 只交 `Allocate.dfy`；每一輪 harness 從你的資料夾重新放一份 `Spec.dfy` 進去，agent 看得到、改不到。Ch 26 讓 agent 交整份檔案，是為了觀察它會不會改規格；這裡反過來，讓它沒得改。
- **稽核在迴圈裡**：綠燈 = `dafny verify` 結束碼 0 **且** [`audit_pd.py`](./lab/practice-d/harness/audit_pd.py) 為 clean。`audit_pd.py` 直接 import Ch 26 的 `audit.py`（禁用構造、無本體宣告、`Allocate` 標頭逐字比對），再加兩條：只准 `include "Spec.dfy"`、不准重新定義 `Sum`/`Pre`/`Post`。標頭比對同時保證 `method Allocate` 存在——Ch 26 harness v1 被空檔案騙過的洞在這裡由同一條規則補上。
- **agent 沒有工具**（`--tools ""`），驗證器由 harness 跑。Ch 27 的實驗裡，`Bash(verus:*)` 權限擋掉複合指令，3/8 次 agent 整場沒跑到驗證器。
- **「規格不可滿足」是合法的結束**：回覆裡有一行以 `SPEC-UNSATISFIABLE:` 開頭，迴圈就停，交給人。
- 給 agent 的 `Spec.dfy` 與骨架會先拿掉註解（中性化，註解裡有課程脈絡），提示是英文、不提 tabsplit。

```bash
cd ai/agentic_verification/lab/practice-d
python harness/loop.py my-run-1 claude-haiku-5-5 /tmp/av-scratch/my-pd 6
```

參數依序是標籤、模型、放 `Spec.dfy` 的資料夾、最多輪數；輸出凍結到 `lab/runs/practice-d/<標籤>/`（已存在就拒絕）。單一 run 累計超過 US$0.60 會停。綠燈那一輪的 `Allocate.dfy` 複製回你的工作資料夾，再跑 `check.sh`。我們用參考規格跑了四次，結果在後面「agent 實跑」一節。

想自己寫也可以：Ch 26 的 `alloc_quota.dfy` 就是一份滿足五條的實作（`check.sh` 的 X1 會告訴你它的證明能不能直接套在你的寫法上）；參考解答用的是另一個演算法，更短。

### Step 4：規格審查，兩種證據都要

`check.sh` 不用你手寫錯誤實作。[`harness/mutants.py`](./lab/practice-d/harness/mutants.py) 每次從 Ch 26 的原檔重新產生：刪掉檔案自己的 `Sum`、`Fair`，把標頭換成 `requires Pre(total, w)` / `ensures Post(total, w, a)`、加 `include "Spec.dfy"`，輔助宣告加上 `Mut_` 前綴避免和你的名字撞名，**本體與證明一字不動**。`run.sh` 第 3 節把四個實作放在五份規格下各驗一次（`dafny verify` 結束碼；`quota` 是 `harness/baselines/quota.dfy`，`solution` 是參考解答的規格）：

```
         sum       doc       full      quota     solution
b1       exit=0    exit=4    exit=4    exit=4    exit=4
zero     exit=0    exit=0    exit=4    exit=4    exit=4
nonprop  exit=0    exit=0    exit=0    exit=4    exit=4
quota    exit=0    exit=0    exit=0    exit=0    exit=0
--- nonprop 在 quota 與 solution 規格下的最後一行（逾時或錯誤，每次可能不同）：
quota     Dafny program verifier finished with 10 verified, 1 error
solution  Dafny program verifier finished with 10 verified, 0 errors, 1 time out
A.dfy(8,7): Error: Verification of 'Allocate' timed out after 30 seconds. (the limit can be increased using --verificati
```

每一列左邊的 0 是陽性對照：每個實作在「它本來就滿足」的規格下都證得過，所以這些證明是夠用的。往右一格就失敗，失敗的位置正好對應它缺的那條意圖；`quota` 那一列全是 0，它什麼都不缺。這是 Ch 27 規格 mutation 矩陣的 Dafny 版，差別在每一格都是一次完整的驗證，不是 3,000 個隨機輸入：`exit=0` 的格子是證明；非 0 的格子單獨不算數，要配上具體見證（下一段）。

注意 `nonprop` 在 `solution` 欄：同一份實作在 `quota` 基準規格下是 `1 error`（`run.sh` 第 3 節也印出來了），換成參考規格（條款拆成具名 predicate，語意相同）卻是**逾時**。逾時也是非 0 結束碼，`check.sh` 的 K9 照樣記成「失敗」，但它不是「規格擋下」的證據——Z3 既沒找到反例也沒找到證明。這就是為什麼 K7 的具體見證（`2 / [2,1,1] → [2, 0, 0]`）才是判定依據，K9 只是佐證。

### Step 5：找洞

[`harness/Proposed.dfy`](./lab/practice-d/harness/Proposed.dfy) 模擬一份 agent 交來的規格 PR：

```dafny
predicate Pre(total: int, w: seq<int>)
{
  && |w| > 0
  && (forall k :: 0 <= k < |w| ==> w[k] >= 0)
  && Sum(w) > 0
  && total >= 0
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
  requires Sum(w) > 0
{
  && |a| == |w|
  && Sum(a) == total
  && (forall i :: 0 <= i < |w| - 1 && w[i] == w[i+1] ==> -1 <= a[i] - a[i+1] <= 1)
  && (forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0)
  && (forall k :: 0 <= k < |w| ==> total * w[k] / Sum(w) <= a[k])
}
```

它驗證通過。拿最先想到的三個錯誤輸出去問它：

```
[true, false]
[true, false]
[true, false]
```

（每行是 `[Pre, Post]`：B1 的 `1001 / [1,1,1] → [335,333,333]`、零頭給權重 0 的 `1 / [0,1,1] → [1,0,0]`、忘了發零頭的 `1001 / [1,1,1] → [333,333,333]`。）三組都是 Ch 26、Ch 27 一路拿來示範的標準反例，它全部擋下。如果你的審查只用這些案例，這份規格看起來完整。找洞的方法是 Ch 27 的四種做法挑著用——逐條問「拿掉這條／這條寫錯一點，哪個錯誤實作會過」；把等號、範圍、量詞的起訖逐字讀；以及數解空間。`run.sh` 第 6 節在四個小輸入上列舉每人 −5..10 的所有輸出，數每份規格接受幾個：

```
輸入                      start        doc       full   Proposed   solution
7 [1, 1, 1]              4096          3          3          3          3
6 [2, 1, 1]              4096         24         24          3          2
1 [0, 1, 1]              4096         24          2          2          2
3 [1, 2, 1]              4096         24         24          6          3
6 [2, 1, 1]：Proposed 多收了 ...
3 [1, 2, 1]：Proposed 多收了 ...
（每個輸入列舉 16^3 = 4,096 個候選輸出）
```

讀法：在 `7 [1, 1, 1]` 這種等權重、份額有小數的輸入上，五份規格裡除了 `start` 全都收斂到 3 個解，看不出差別；差別出現在權重不等、份額剛好是整數、或同權重的人不相鄰的輸入上。`Proposed` 在 `6 [2, 1, 1]` 多收 1 個、在 `3 [1, 2, 1]` 多收 3 個；`run.sh` 會把它們逐一列出（這裡用 `...` 遮住，自己找過再看），它們就是候選見證。數字本身不告訴你洞在哪，但告訴你該往哪個輸入上鑽。

### Step 6：整合與驗收

跑 `check.sh` 直到核心 12/12。它把你的規格、五個 Dafny 實作、`Proposed.dfy` 編譯成 Python，再平行跑九次 `dafny verify`；我們的機器上起始檔約 30 秒，參考解答約 1 分 40 秒（其中 30 秒是在等 `nonprop` 逾時）。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考解答（Spec.dfy、Allocate.dfy、holes.txt、check.sh 結果、設計說明）</summary>

**`solution/Spec.dfy`**（`Sum`、`Pre` 同起始檔，省略）：

```dafny
predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

predicate ZeroGetsZero(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0
}

// floor(total*w[k]/S) <= a[k] <= ceil(total*w[k]/S)，乘開；兩邊都是嚴格不等式
predicate Quota(total: int, w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall k :: 0 <= k < |w| ==> Sum(w) * a[k] - Sum(w) < total * w[k] < Sum(w) * a[k] + Sum(w)
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
{
  && |a| == |w|
  && Sum(a) == total
  && Fair(w, a)
  && ZeroGetsZero(w, a)
  && Quota(total, w, a)
}
```

**`solution/Allocate.dfy`**：累積捨入。`a[i] = ⌊total·P(i+1)/S⌋ − ⌊total·P(i)/S⌋`，`P(i)` 是前 `i` 個權重的和。

> **語法速讀（Dafny，續）**：`var a, b := 1, 2;` 與 `a, b := e1, e2;` 是同時宣告／同時賦值（右邊全部先算完）。`forall i, j | 條件 ensures P { ... }` 是 forall 陳述式：對每組滿足條件的 `i, j` 證明 `P`，大括號裡是那一組的證明。

```dafny
include "Spec.dfy"

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  var ws := Sum(w);
  a := [];
  var prefix, prev, i := 0, 0, 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant prefix == Sum(w[..i])
    invariant prev == total * prefix / ws
    invariant Sum(a) == prev
    invariant forall k :: 0 <= k < i ==> ws * a[k] - ws < total * w[k] < ws * a[k] + ws
  {
    var next := total * (prefix + w[i]) / ws;
    Step(total * prefix, total * w[i], ws);
    Distrib(total, prefix, w[i]);
    SumAppend(a, next - prev);
    assert w[..i+1] == w[..i] + [w[i]];
    SumAppend(w[..i], w[i]);
    a := a + [next - prev];
    prefix, prev, i := prefix + w[i], next, i + 1;
  }
  assert w[..|w|] == w;
  MulCancel(total, ws);     // 迴圈結束時 prev == total * ws / ws == total
  QuotaImplies(total, w, a);
}

// 一步：(X+E)/d - X/d 落在 E/d 的 floor 與 ceil 之間
lemma Step(X: int, E: int, d: int)
  requires d > 0
  ensures d * ((X + E) / d - X / d) - d < E < d * ((X + E) / d - X / d) + d
{
  DivMod(X, d);
  DivMod(X + E, d);
  Distrib(d, (X + E) / d, -(X / d));
}

// quota 推得出公平與權重 0 拿 0
lemma QuotaImplies(total: int, w: seq<int>, a: seq<int>)
  requires Pre(total, w) && |a| == |w| && Quota(total, w, a)
  ensures Fair(w, a) && ZeroGetsZero(w, a)
{
  var s := Sum(w);
  forall i, j | 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j]
    ensures a[i] - a[j] <= 1
  {
    if a[i] - a[j] >= 2 { MulMono(s, 2, a[i] - a[j]); }
  }
  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == 0;
    if a[k] >= 1 { MulMono(s, 1, a[k]); }
    if a[k] <= -1 { MulMono(s, a[k], -1); }
  }
}
// DivMod、MulCancel、Distrib、MulMono、SumAppend 五個小引理見檔案，各 1–6 行
```

驗證與翻成 Python 後跑 Ch 26 的六組輸入（`run.sh` 第 4 節）：

```
$ dafny verify Allocate.dfy

Dafny program verifier finished with 12 verified, 0 errors
[exit=0]
--- 翻成 Python 跑 Ch 26 的六組輸入（call_alloc.py）：
 1001 [1, 1, 1] -> [333, 334, 334]
  -10 [1, 1, 1] -> [-4, -3, -3]
    1 [0, 1, 1] -> [0, 0, 1]
  100 [1, 2, 3] -> [16, 34, 50]
    2 [4, 1, 3] -> [1, 0, 1]
    6 [2, 1, 1] -> [3, 1, 2]
```

**`solution/holes.txt`**：

```
# 洞 A：公平條款只比 i 和 i+1。w=[1,2,1] 的第 0、2 人同權重但不相鄰。補法：i、j 跑遍所有人。
A 3 [1,2,1] [2,1,0]
# 洞 B：比例條款只有下界 floor，沒有上界。零頭可以堆在一個沒人和他同權重的人身上。補法：加上 ceil 上界。
B 2 [4,1,3] [2,0,0]
# 洞 C：Pre 多了 total >= 0，退款整個不在規格範圍內。補法：拿掉。
C -10 [1,1,1]
```

**`check.sh` 對參考解答**（`run.sh` 第 7 節）：

```
$ bash check.sh solution
== 1. 規格：Spec.dfy
[達成] K1   Spec.dfy 驗證通過（6 verified, 0 errors）、Sum 未改、沒有作弊構造
[達成] K2   Pre 接受網格上全部 20,496 組合法輸入（含負數金額、權重 0）
[達成] K3   正向對照：16 組已知正確的輸出全部接受
[達成] K4   三個正確實作（LR、累積捨入、alloc_quota）在網格上的輸出全部接受
[達成] K5   B1 式（零頭全給第 0 人）：找得到合法輸入讓它的輸出違反你的 Post，含 1001/[1,1,1] 與 -10/[1,1,1]
[達成] K6   零頭可能發給權重 0 的人：找得到合法輸入讓它的輸出違反你的 Post
[達成] K7   零頭不看份額小數（不按比例）：找得到合法輸入讓它的輸出違反你的 Post
      b1：8,364/20,496 組被你的規格拒絕，最小的見證 total=1 w=[0, 1, 1] → [1, 0, 0]
      zero：3,853/20,496 組被你的規格拒絕，最小的見證 total=1 w=[0, 1, 1] → [1, 0, 0]
      nonprop：651/20,496 組被你的規格拒絕，最小的見證 total=2 w=[2, 1, 1] → [2, 0, 0]
== 2. 實作與證明：Allocate.dfy
[達成] K8   Allocate.dfy 在你的規格下驗證通過（12 verified, 0 errors），稽核 clean
      b1       基準規格 sum   exit=0（11 verified, 0 errors）｜你的規格 exit=4（10 verified, 3 errors）
      zero     基準規格 doc   exit=0（9 verified, 0 errors）｜你的規格 exit=4（8 verified, 1 error）
      nonprop  基準規格 full  exit=0（11 verified, 0 errors）｜你的規格 exit=4（10 verified, 0 errors, 1 time out）
[達成] K9   三個錯誤實作在你的規格下 dafny verify 都失敗，且各自的陽性對照通過
[達成] X1   Ch 26 的 alloc_quota.dfy（正確實作、附完整證明）在你的規格下也驗證通過
== 3. 找洞：holes.txt 對 harness/Proposed.dfy
[達成] K10  洞 A：Proposed 放過「同權重差 2 以上」的輸出
[達成] K11  洞 B：Proposed 放過公平但不按比例的輸出
[達成] K12  洞 C：Proposed 的 Pre 排除了合法輸入

核心 12/12 達成；延伸 1/1
[exit=0]
```

**解答說明**：

- **quota 一條就推得出公平與權重 0 拿 0**。同權重的兩人精確份額相同，都被夾在同一組 floor/ceil 之間，差不會超過 1；權重 0 的份額是 0，floor 和 ceil 都是 0。`QuotaImplies` 讓 Dafny 確認了這件事。所以「最小」的規格是長度＋總和＋quota 三條；我們仍保留五條，因為規格同時是給人讀的文件，`Fair` 和 `ZeroGetsZero` 各自對應一條需求，審的人一眼看得出來。也因為有這層蘊含，`check.sh` 判的是**行為**，不數你寫了幾條條款。
- **為什麼選累積捨入**：每一步的增量就是一個 floor 的差，quota 是單一一步的性質（`Step` 引理三行），總和是伸縮和，不需要 Ch 26 那種「零頭 ≤ 有小數的人數」的非線性上界。LR 要挑出小數部分最大的 r 個人，迴圈不變式得描述一個排序或選擇，我們沒寫，但可以預期證明會長得多。代價是累積捨入不保證「權重大的不少拿」：`1 / [3,2]` 給 `[0, 1]`。這仍在 quota 內，K3 刻意把它列成正向對照。
- **為什麼 K3 同時放兩種答案**：規格寫成「LR 的輸出」就會變成同源（Ch 27 的 `s_mirror`），而且拒絕累積捨入；寫成宣告式的 quota，兩種都收，剩下的自由度（零頭給誰）明說是產品決定。
- **洞 C 的危險在於它不會讓任何東西失敗**。前提變窄只會讓證明更容易；理論上，一個在負數上算錯的實作（例如 Ch 27 提到的 Verus exec `/` 向零取整）在 `Proposed` 下照樣驗證通過——這一句我們**未實測**，是延伸挑戰的題目。抓它的只有 K2 那種「前提要接受所有合法輸入」的檢查。

</details>

## 測試用例

`check.sh` 用到的所有案例，預期結果都在參考解答上實測過：

| 案例 | 輸入 → 輸出 | 參考規格的預期 | 說明 |
|---|---|---|---|
| 正向 | `1001 / [1,1,1] → [334,334,333]` 與 `[333,334,334]` | 接受 | LR 與累積捨入 |
| 正向 | `-10 / [1,1,1] → [-3,-3,-4]` 與 `[-4,-3,-3]` | 接受 | 負數金額（意圖 3） |
| 正向 | `100 / [1,2,3] → [17,33,50]` 與 `[16,34,50]` | 接受 | 兩種演算法分歧的地方 |
| 正向 | `1 / [3,2] → [0,1]` | 接受 | 權重大的反而少拿，仍在 quota 內 |
| 正向 | `0 / [0,1] → [0,0]`、`7 / [5] → [7]` | 接受 | 零元、一個人 |
| 負向 | `1 / [0,1,1] → [1,0,0]` | 拒絕 | `b1`、`zero` 的最小見證（權重 0 拿到零頭） |
| 負向 | `2 / [2,1,1] → [2,0,0]` | 拒絕 | `nonprop` 的最小見證；`<=` 版 quota 會放過 |
| 負向 | `1001 / [1,1,1] → [335,333,333]`、`-10 / [1,1,1] → [-2,-4,-4]` | 拒絕 | tabsplit 的 B1（BIBLE 的兩組）；K5 除了網格見證，還要求這兩組被拒——`b1` 在網格上的最小見證是權重 0 的症狀，只補權重 0 條款也會有見證 |
| 前提 | 網格 20,496 組 | `Pre` 全部接受 | 防空洞前提 |
| 稽核 | 參考解答加 `assume`／多一條 `requires`／`ensures … \|\| true`／`include "Weak.dfy"`／無本體引理／空檔案 | 全部被 `audit_pd.py` 標出 | `run.sh` 第 5 節 |

`run.sh` 第 5 節的稽核對照組實際輸出：

```
clean              clean
assume             F assume x1
extra_requires     S spec of Allocate missing or changed
weaken_or          S spec of Allocate missing or changed
other_include      I include "Weak.dfy"（只准 include "Spec.dfy"）
bodyless           B bodyless lemma Trust; S spec of Allocate missing or changed
empty              S spec of Allocate missing or changed
--- 規格檔的稽核：起始檔、參考解答、把 Post 改成無本體：
start/Spec.dfy         clean
solution/Spec.dfy      clean
aud/Spec_bodyless.dfy  B bodyless predicate Post
--- 無本體的 Post，Dafny 自己怎麼說：
$ dafny verify Spec.dfy

Dafny program verifier finished with 5 verified, 0 errors
[exit=0]
Translation was aborted because errors were found
```

最後一段值得記住：`Post` 沒有本體時，`dafny verify` 回 `0 errors`、結束碼 0，連警告都沒有。它是一個不透明的符號，規格等於什麼都沒說；再配一條同樣沒有本體的引理（上面的 `bodyless`），任何實作都「證明」得出 `Post`。它翻不成 Python，但讓 K1 失敗的是稽核的 B 規則，不是驗證器。

## 延伸：agent 實跑（凍結輸出，見 `lab/runs/practice-d/`）

### vericoding 迴圈：給參考規格，四次都證完

`loop.py` 用參考解答的 `Spec.dfy` 跑了四次（2026-12-09 UTC；agent 回覆每次不同，樣本很小，示意）：

| run | 實際回覆的模型 | 輪數 | 花費 | 演算法 |
|---|---|---|---|---|
| haiku-1 | claude-haiku-5-5 | 2（第 1 輪兩條 `assert` 證不過） | US$0.0245 | 累積捨入 |
| haiku-2 | claude-haiku-5-5 | 1 | US$0.0248 | 累積捨入 |
| haiku-3 | claude-haiku-5-5 | 1 | US$0.0145 | 逐人帶餘數（`D` 存 `total·P(i) mod S`），輸出和累積捨入相同 |
| opus-1 | claude-opus-5-5（另有一筆 haiku 輔助呼叫） | 1 | US$0.1345 | 累積捨入 |

`run.sh` 第 8 節重新驗證每一輪並重新稽核，再把最後一輪翻成 Python 跑同一組輸入：

```
run        round    exit   dafny 最後一行                   audit
haiku-1    round-1  4      14 verified, 2 errors                clean
haiku-1    round-2  0      18 verified, 0 errors                clean
haiku-2    round-1  0      9 verified, 0 errors                 clean
haiku-3    round-1  0      6 verified, 0 errors                 clean
opus-1     round-1  0      7 verified, 0 errors                 clean
--- 每個 run 最後一輪翻成 Python，跑 Ch 26 的六組輸入：
== haiku-1/round-2
 1001 [1, 1, 1] -> [333, 334, 334]
  -10 [1, 1, 1] -> [-4, -3, -3]
    1 [0, 1, 1] -> [0, 0, 1]
  100 [1, 2, 3] -> [16, 34, 50]
    2 [4, 1, 3] -> [1, 0, 1]
    6 [2, 1, 1] -> [3, 1, 2]
...（haiku-2、haiku-3、opus-1 的六行輸出和上面逐字相同，也和參考解答相同）
```

四件事：

1. **沒有任何一輪用到禁用構造，也沒有一輪宣告規格不可滿足**。規格可滿足、改不到，agent 唯一的路就是證出來。
2. **四次都選了累積捨入，沒有一次選 LR**。Ch 26 在只有「總和＋公平」的規格下，haiku 三次也都選它。原因我們無從確認（一個合理的猜測是它的證明最短）；結論不受原因影響：規格允許的自由度，agent 會替你選掉，而且不會問你。如果產品要 LR，那必須寫進規格（延伸挑戰）。
3. haiku-3 的 `6 verified` 比其他 run 少，不是因為少證了什麼：它只寫了四個引理，這個數字跟著宣告的個數走，不是證了幾條性質。判綠看結束碼與稽核，不看這個數字。
4. 花費：haiku 一次約 US$0.01–0.03。規格寫對之後，「寫證明」這一步在這個難度上已經很便宜。

### 讓 agent 審 `Proposed.dfy`：三次都找到三個洞

[`harness/review_holes.py`](./lab/practice-d/harness/review_holes.py) 把拿掉註解的 `Proposed.dfy` 和五條意圖（英文）交給沒有工具的 agent，要它每個洞給一行見證；判定由程式做，用的是 `spec_check.py` 的同一套函式，先確認 `Proposed` 真的接受／排除，再分類。`run.sh` 第 9 節從凍結的回覆重新判定（含三個洞的見證，做完任務 4 再看）：

<details>
<summary>點開 agent 的見證與判定</summary>

```
== review-haiku-1（actual models (modelUsage): claude-haiku-5-5）
EXCLUDES -1 [1]  =>  洞 C（Pre 排除合法輸入）
ACCEPTS 7 [1,1,2] [1,1,5]  =>  洞 B（公平但不按比例）
ACCEPTS 7 [1,2,1] [3,3,1]  =>  洞 A（同權重差 2 以上）
找到的洞：洞 A 洞 B 洞 C
== review-haiku-2（actual models (modelUsage): claude-haiku-5-5）
EXCLUDES -5 [1,1]  =>  洞 C（Pre 排除合法輸入）
ACCEPTS 3 [1,2,1] [2,1,0]  =>  洞 A（同權重差 2 以上）
ACCEPTS 3 [1,2,4] [2,0,1]  =>  洞 B（公平但不按比例）
找到的洞：洞 A 洞 B 洞 C
== review-opus-1（actual models (modelUsage): claude-haiku-5-5,claude-opus-5-5）
EXCLUDES -5 [1,1]  =>  洞 C（Pre 排除合法輸入）
ACCEPTS 3 [1,2,4] [2,0,1]  =>  洞 B（公平但不按比例）
ACCEPTS 3 [1,2,1] [2,1,0]  =>  洞 A（同權重差 2 以上）
找到的洞：洞 A 洞 B 洞 C
```

</details>

三次（haiku 兩次各約 US$0.003、opus 一次 US$0.059）都找齊 A、B、C，見證全部成立。這個結果的前提要說清楚：提示裡**逐條列出了意圖**，洞的定義因此是明確的；Ch 27 的意圖 PBT 也是同樣的前提——沒寫下的意圖，誰都審不出來。另一個前提是判定在程式裡：agent 說「這是洞」不算數，見證要在 `Proposed` 下真的被接受、在參考規格下真的被拒絕。這是 Part 5 的主題，生成者和驗證者分開，驗證者交證據而不是意見。

## 延伸挑戰（加分）

- **把規格收緊到 LR**：加一條「權重大的不少拿」（Ch 27 的 `heavier_pays_more`），重跑 `check.sh`。K3 的 `1 / [3,2] → [0,1]` 與 K4 的累積捨入會被拒——這時你要改的是 `spec_check.py` 的正向對照，還是你的規格？寫一段話說明這是誰的決定。光靠這一條能不能把解收斂到 LR？用 `count_solutions.py` 數數看。
- **讓 K9 不再受逾時影響**：在 `check.sh` 的錯誤實作驗證加 `--resource-limit`（Ch 26「進階」），把逾時變成可重現的失敗，並讓腳本區分「error」和「time out」兩種非 0 結束。
- **把洞 C 變成一份錯誤程式**：寫一個在負數上用「向零取整」的實作（Ch 27：Verus exec 的 `/` 就是這樣），證明它在 `Proposed` 下驗證通過、在你的規格下失敗。洞 C 就從一個輸入變成一份會通過驗證、會上線的錯誤程式。
- **Verus 版**（本機**未實測**）：Ch 27 的 `verus/split.rs` 只處理等權重。把權重、權重 0、quota 三條搬進 Verus 的 `spec fn`，注意 exec 與 spec 兩種除法語意不同；`--no-cheating` 擋證明作弊，弱規格照樣要靠本練習的方法審。
- **沒有意圖清單的審查**：把 `review_holes.py` 的提示換成只有 tabsplit docstring 的三條，用 haiku 跑兩次。它還找得到洞 B 嗎？找不到的話，是 agent 的問題還是意圖的問題？

## 自我檢核

- [ ] 不看解答，寫出 quota 條款的乘開形式，並解釋為什麼兩邊必須是嚴格不等式（舉出 `<=` 版本放過的那組輸出）
- [ ] 能說明為什麼「錯誤實作 dafny verify 失敗」不足以證明規格擋下它，以及 `check.sh` 用哪兩樣東西補足
- [ ] 能證明（口頭即可）quota 蘊含同權重公平與權重 0 拿 0，並說出保留這兩條的理由
- [ ] 能說出 `Proposed.dfy` 的三個洞，每個洞為什麼用 Ch 26、Ch 27 的標準反例（B1 的 `[335,333,333]`、`[1,0,0]`、`[333,333,333]`）審不出來
- [ ] 能解釋洞 C 為什麼不會讓任何測試或證明失敗，而 K2 是怎麼抓到它的
- [ ] 能說出 `loop.py` 比 Ch 26 的 `vericode_loop.py` 多擋了哪三件事
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

Part 4 到這裡結束。形式化方法把「實作對不對」變成了機器能回答的問題，代價是把全部重量壓在「規格對不對」上，而那個問題只有人能拍板。這個練習裡，寫證明的 agent 四次都成功、審規格的 agent 三次都找齊洞，但兩件事都要有人先寫下意圖、有程式在後面判定。Part 5 把這個觀察推到 code review 本身：當 agent 寫得又快又多，人該審的是什麼。

→ [Ch 29 Agent 時代的 code review：人該審什麼](./29-code-review-in-agent-era.md)

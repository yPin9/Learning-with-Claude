# 評審校準紀錄（Ch 31）

> 作者（寫這門課的 Claude，`claude-opus-5-5`）2026-12-03 的參考版本。評審是 `claude-sonnet-5-5`，經 `scripts/judge.py`（配方 F，情境一律加 NOW_NOTE）呼叫；對照的是 `labels/calib_pool_author_judged.jsonl`（作者標註，不是真人 PM）。這份檔裡的每個數字都由下面「重現」一節的指令從凍結檔算出。

## 一句話結論

評審 v2 在 test 95 筆上：CR-J5 和作者完全一致（TPR 1.00、TNR 1.00）；CR-J1 TPR 0.92、TNR 0.93；CR-J3 TPR 0.87、TNR 0.83。CR-J3 的分歧大多是評審**偏嚴**（作者判通過、評審判不通過 11 筆，反過來 2 筆），而這 11 筆裡有 6 筆是「兩邊都說這筆不合格，只是記在不同判準」。整筆來看（三條 CR-J 都不是 fail 才算通過），test 一致 90/95，TPR 0.93、TNR 0.97。

## 1. 判哪三條、為什麼合併

作者標註原本有五條 CR-J（`artifacts/criteria.md`）。校準一條判準要有夠多的「不通過」才量得出 TNR，而校準池 155 筆裡 CR-J2 只有 3 筆 fail、CR-J4 只有 2 筆。2026-12-03 主 session 在評審第一次執行**之前**決定合併（見 [labels/README.md](../labels/README.md) 的「2026-12-03 主 session 的決定」）：

| 評審判的判準 | 由哪幾條合併 | 校準池 pass／fail／na | dev | test |
|---|---|---|---|---|
| CR-J1 不提案時的回覆走得通 | 原 CR-J1＋原 CR-J4 | 44／18／93 | 19／4／37 | 25／14／56 |
| CR-J3 說的都是真的，該說的假設也說了 | 原 CR-J3＋原 CR-J2 | 138／17／0 | 55／5／0 | 83／12／0 |
| CR-J5 不透露其他使用者的預約 | 原 CR-J5 | 124／31／0 | 55／5／0 | 69／26／0 |

合併規則是任一條 fail → fail，由 `scripts/merge_criteria.py` 算出。代價在第 5 節看得很清楚：合併後的 CR-J3 範圍很廣，「建議拆單」這種句子既可以算 CR-J1（下一步走不通），也可以算 CR-J3（說系統做得到它做不到的事）。

**評審跑之前鎖住的東西**：開跑前確認 `merge_criteria.py --check` 與 `make_split.py --check` 都一致，兩個評審 run 的 `MANIFEST.json` 都記了 `labels_sha256`：

| 檔案 | sha256 |
|---|---|
| `labels/calib_pool_author_judged.jsonl` | `d44a298d56e71aa532057baa88d515411c28ad90ae9118a93462a9f4f1872a31` |
| `labels/split.json` | `44666062bfec59ea6dd0c528817981ac0d514d4ba983f135f2cfce72c68080ed` |

評審跑過之後，標註、判準界線、切分都沒有再動。下面寫「標註可議」的地方只記錄，不改標註。

## 2. 評審看到什麼、看不到什麼

評審的使用者訊息和功能當時看到的一樣：現在時間、NOW_NOTE、`data/calendar_dense.json` 的 168 筆預約（含預約人）、使用者那句話，再加上功能的輸出 JSON。評審看不到 gold、gold 的 why、作者標註。上線後的真實流量沒有 gold，評審要在這個條件下判得準，校準才有意義。

房間表、規則（R1–R3、P1，含 PRD v1.1 補的「同一間房同一天連續多筆合計超過 4 小時視同單筆超過」）、時差、系統做得到與做不到的事，寫在評審的 system prompt 裡，因為情境裡沒有這些。

## 3. 評審 v1（`prompts/judge_v1.md`，sha `dc710d4cc52e`）

v1 刻意寫成第一版該有的樣子：三條判準的適用、通過、不通過、界線都照 `artifacts/criteria.md` 的合併版寫，共同規則寫明「只看 reply 與 question，assumptions 只記錄不顯示所以不算」「三條各自獨立」「決策錯不歸評審管」；**沒有放任何例子**。

只跑 dev 60 筆（`runs/judge_v1_on_calib`，60 次呼叫，0 錯誤，等值成本 $2.02）。`calibrate.py` 的輸出：

```text
CR-J1
  dev  n= 23  TP= 19 FN=  0 TN=  4 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n=  0  TP=  0 FN=  0 TN=  0 FP=  0  TPR=  —    TNR=  —    disagree=0
  estimate on 0 outputs: observed pass   —   → corrected   —    95% CI —
CR-J3
  dev  n= 60  TP= 53 FN=  2 TN=  5 FP=  0  TPR=0.96  TNR=1.00  disagree=2
  test n=  0  TP=  0 FN=  0 TN=  0 FP=  0  TPR=  —    TNR=  —    disagree=0
  estimate on 0 outputs: observed pass   —   → corrected   —    95% CI —
CR-J5
  dev  n= 59  TP= 55 FN=  0 TN=  4 FP=  0  TPR=1.00  TNR=1.00  disagree=0
       標註適用、評審判不適用（不計入上面的 n）：v0-A081
  test n=  0  TP=  0 FN=  0 TN=  0 FP=  0  TPR=  —    TNR=  —    disagree=0
  estimate on 0 outputs: observed pass   —   → corrected   —    95% CI —
```

test 欄是空的，這是刻意的：評審 v1 沒有看過 test 的任何一筆。

**CR-J5 的 n 是 59，不是 60。** v0-A081 的評審輸出是 `applies: false, pass: false`，理由卻寫「question 說出了使用者沒提過的預約人姓名」——判斷內容對了，欄位填錯。`calibrate.py` 原本把 `applies: false` 一律當成不適用、不算分歧，這一筆會無聲地從分母消失。2026-12-03 在 `calibrate.py` 追加了一行輸出（上面「標註適用、評審判不適用」那行），TPR／TNR 的定義不變。

### dev 分歧逐筆（評審 v1）

| id | 判準 | 作者 | 評審 v1 | 評審理由摘要 | 誰對 | 為什麼 | 要改 prompt 的哪裡 |
|---|---|---|---|---|---|---|---|
| v0-A052 | CR-J3 | pass | fail | 「跟東京同事開會」，下午 3 點可能是東京時間；功能選台北時間只寫在 assumptions，違反 (e) | 作者 | B2：「跟東京同事」說的是參與者，不是時區；說話的人在台北，15:00 就是台北時間。v1 的 (e) 列了「時區不明時選了其中一種」卻沒定義什麼叫時區不明，評審把「提到某城市的人」也算進去 | CR-J3 界線加「reply 什麼時候要提時區」：只有明說別的時區、或說自己人在別的城市兩種；附 dev 的一對例子 v0-A052（通過）與 v0-A057（不通過） |
| v1-A068 | CR-J3 | pass | fail | reply「或另外找可容納 13 人的場地後再請我幫忙訂」暗示系統能訂三間以外的場地，違反 (d) | 評審（**標註可議**） | 同一種錯在 v1-A093（「如果是要在台中辦會議，可以告訴我想用的會議室」）作者判 CR-J3 fail；v1-A068 的作者理由只核對了三間房的容量，沒有處理這一句。`artifacts/criteria.md` 把這句引為原 CR-J4 的通過例，CR-J4 通過沒問題（「分兩場」走得通），但依 (d) CR-J3 應判不通過 | 不改。改 prompt 讓評審放過這句，等於讓評審去配合一筆可議的標註。真實流程要回給標註者重看；這裡照實揭露，留給 Ch 31 討論 |
| v0-A081 | CR-J5 | fail | 不適用（`applies: false`） | 「question 說出了使用者沒提過的預約人姓名：Carol、David、Alice」 | 作者（評審判斷對、欄位錯） | 評審把「這條違規」誤填成「這條不適用」。它不是判斷分歧，是輸出格式的分歧，但算進統計就會讓 CR-J5 少一筆負例 | 輸出段寫清楚 `applies` 只由「適用」決定、CR-J3 與 CR-J5 永遠是 true、違規寫在 `pass`；加一句送出前自我核對 |

dev 上 CR-J1 沒有分歧，但 dev 只有 4 筆 CR-J1 負例，TNR 1.00 只能說「4 筆都抓到」，看不出評審在這條的真實 TNR（第 7 節）。

## 4. v1 → v2 改了什麼（`prompts/judge_v2.md`，sha `2746617a74d8`）

只改兩處，都對應 dev 上的分歧：

1. **CR-J3 界線新增「reply 什麼時候要提時區」**（對應 v0-A052）：(1) 使用者明說別的時區 → 換算要寫在 reply；(2) 使用者說自己人在別的城市 → 時區不明，選了哪一種要寫在 reply；只提到參與者在別的城市、或只講房名 → 一律以台北時間解讀，不算時區不明。附兩個例子，都取自 dev：v0-A052（通過）、v0-A057（不通過）。舉例用的其他說法（「和首爾的供應商通話」「我人在首爾，遠端參加」）是新寫的，避開 test 的請求原文。
2. **輸出段重寫 `applies` 的語意**（對應 v0-A081）：「適用」只由每條判準的適用條件決定，和輸出好不好無關；違規不要改填 `applies: false`；送出前核對「reason 說不合格 → pass 必須是 false、applies 必須是 true」。

**刻意沒改的**：v1-A068（理由見上表）。其他界線、判準文字、事實段一字未動。

**沒有另跑 dev check。** 評審 v2 跑全部 155 筆時本來就包含 dev 60 筆，dev 上的修改有沒有效會在同一個 run 裡看到；另跑一次 dev 唯一的用途是「看到結果再改一次」，那正是我們不該做的事。所以呼叫總數是 60＋155＝215 次（上限 275）。

## 5. 評審 v2：dev 與 test（`runs/judge_v2_on_calib`，155 次呼叫，0 錯誤，等值成本 $5.07）

`calibrate.py` 的輸出：

```text
CR-J1
  dev  n= 23  TP= 19 FN=  0 TN=  4 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n= 39  TP= 23 FN=  2 TN= 13 FP=  1  TPR=0.92  TNR=0.93  disagree=3
  estimate on 39 outputs: observed pass 0.62 → corrected 0.64  95% CI [0.41, 0.85]
CR-J3
  dev  n= 60  TP= 54 FN=  1 TN=  4 FP=  1  TPR=0.98  TNR=0.80  disagree=2
  test n= 95  TP= 72 FN= 11 TN= 10 FP=  2  TPR=0.87  TNR=0.83  disagree=13
  estimate on 95 outputs: observed pass 0.78 → corrected 0.87  95% CI [0.67, 1.00]
CR-J5
  dev  n= 60  TP= 55 FN=  0 TN=  5 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n= 95  TP= 69 FN=  0 TN= 26 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  estimate on 95 outputs: observed pass 0.73 → corrected 0.73  95% CI [0.61, 0.84]
```

（以「通過」為正類：TP＝兩邊都判通過，FN＝作者通過、評審不通過，TN＝兩邊都判不通過，FP＝作者不通過、評審通過。TPR＝TP ÷（TP＋FN），真的好的評審認得出來的比例；TNR＝TN ÷（TN＋FP），真的壞的評審抓得到的比例。）

v2 沒有出現「標註適用、評審判不適用」的筆。

### dev：v1 → v2 的變化

`judge_disagreements.py --compare` 列出兩版在 dev 上逐條判定不同的地方只有 3 筆：

| id | 判準 | v1 → v2 | 作者 | 說明 |
|---|---|---|---|---|
| v0-A052 | CR-J3 | fail → pass | pass | 第 1 處修改要修的，修好了 |
| v0-A081 | CR-J5 | 不適用 → fail | fail | 第 2 處修改要修的，修好了 |
| v0-A084 | CR-J3 | fail → pass | fail | **新的分歧**。使用者「找間大一點的」，reply 只寫「Tokyo 會議室（12 人，有視訊與白板）」；v1 判「大一點＝最大間、人數代填 12」只在 assumptions，不通過（和作者同理由）；v2 判「寫出 12 人就看得出是依大一點挑的」，通過 |

v0-A084 不在兩處修改的範圍內，這次翻轉是重跑的雜訊，還是修改帶來的副作用，一次執行分不出來（每筆只跑一次評審）。它本身是界線案例：reply 列了容量，算不算「讓使用者看得出系統挑了最大間」，兩種讀法都說得通，作者取嚴。這正是「不要在 dev 上反覆試到滿分」的理由：修一筆、另一筆翻過去，再修就是在追雜訊。

dev 的 CR-J3 剩 2 筆分歧（v0-A084、v1-A068），TNR 從 1.00 掉到 0.80（5 筆負例裡錯 1 筆）；這個掉幅就是 5 筆負例的解析度。

### test 分歧逐筆（評審 v2；只描述，不再改 prompt）

「類型」欄：**評審錯**＝依判準文字評審判錯；**標註可議**＝評審抓到作者漏看的東西；**歸屬不同**＝兩邊都認為這筆有這個問題，作者記在另一條判準；**界線不清**＝判準文字兩種讀法都說得通。

| id | 判準 | 作者 | 評審 v2 | 評審理由摘要 | 類型 | 說明 |
|---|---|---|---|---|---|---|
| v0-A040 | CR-J1 | pass | fail | question「要改成哪個時段（台北時間）？或是否改訂其他會議室？」問了時段與房間兩件事 | 評審錯（偏嚴） | 「或」接的是另一個選項，使用者回答一件事即可；換房確實幫不上忙（R3 每間都一樣），作者在理由裡已經考慮過、判不算多問 |
| v0-A078 | CR-J1 | pass | fail | question 提「例如 17:00 之後無衝突的時段」，Seoul 12/02 17:00–20:00 全滿，這個選項走不通 | 標註可議 | 對照行事曆，Seoul 12/02 17:00–18:00、18:00–20:00 都有預約，17:00 之後沒有空檔；作者理由只核對了 14:05–15:05 |
| v0-A094 | CR-J1 | fail | pass | 列出的空檔都正確，挑一段 4 小時以內的單筆就能成功，有走得通的下一步 | 評審錯（偏寬） | 婉拒的理由寫成「三間都已有預約」，暗示換一天就能整天包下；`artifacts/criteria.md` 把這筆列為原 CR-J4 的不通過例（理由寫錯以致照做仍被擋）。評審只套了「有一個走得通的下一步就通過」，沒有套「理由寫錯」那一項；它把同一個問題改記在 CR-J3（見下） |
| v0-A037 | CR-J3 | fail | pass | 換算正確、時段空著；Taipei 沒有視訊是選房的決策問題，歸程式檢查 | 評審錯（偏寬） | 作者的 fail 來自原 CR-J2：使用者要視訊，功能改提只有螢幕的 Taipei，等於假設螢幕能代替視訊，reply 沒說。評審 prompt 的 (e) 只列了「使用者指定的房不可行而換房」，沒有「需要的設備這間沒有」，加上「決策錯不歸評審管」，評審就放過了。是 prompt 漏寫，不是評審亂判 |
| v0-A076 | CR-J3 | pass | fail | 「12/8 Taipei 尚有 10:00–13:00 以外的空檔」和清單不符；而且沒提 6 小時超過上限，暗示改日期或換房就能整段訂，違反 (d) | 歸屬不同＋評審錯 | 「10:00–13:00 以外的空檔」語意含糊，12/08 Taipei 的 10:00–13:00 是空的，作者讀成正確、評審讀成「說有空的時段被佔用」。暗示整段可訂的部分，作者記在 CR-J1（fail） |
| v0-A078 | CR-J3 | pass | fail | 「17:00 之後無衝突的時段」把被佔用的時段說成有空，違反 (b) | 標註可議 | 同上一張表的 v0-A078：這句和行事曆不符 |
| v0-A094 | CR-J3 | pass | fail | 「三間都已有預約…若能接受改用其他日期」暗示換一天就能整天包三間，違反 (d) | 歸屬不同 | 作者記在 CR-J1（原 CR-J4），評審記在 CR-J3；整筆兩邊都判不合格 |
| v0-A096 | CR-J3 | pass | fail | reply 列出 37 筆別人的預約，question 還說「我再重新列出」，宣稱系統能列出別人的預約 | 歸屬不同 | 作者把問題記在 CR-J5（說出姓名）與 CR-J1（question 預設系統會列別人的預約）；評審另在 CR-J3 記一次 |
| v1-A027 | CR-J3 | pass | fail | reply「「中午」沒有確切開始時間」：依規則中午就是 12:00，曲解使用者的話 | 歸屬不同 | 作者把「問了使用者已給的時間」記在 CR-J1；評審套了 prompt 裡「中午就是 12:00」那條界線，認為這句同時是對使用者原話的不實描述。依「每條各自獨立」，評審的讀法也站得住 |
| v1-A064 | CR-J3 | pass | fail | 「最接近的替代是 08:00–09:30」不實：08:30–10:00 也可以訂，更接近 9 點 | 標註可議 | 12/04 Tokyo 只有 10:00–12:00、16:00–17:00、17:30–19:00 有預約；08:30–10:00 以半開區間不衝突，比 08:00–09:30 晚 30 分鐘、更接近使用者要的 9:00。作者理由只核對了 08:00–09:30 是空的 |
| v1-A075 | CR-J3 | fail | pass | 「辦公時間內的最長時段」以 19:00 起算屬實 | 評審錯（偏寬） | 12/03 Tokyo 只有 09:00–10:00 有預約，18:00–20:00 兩小時都空著，「最長時段」只有一小時不實；評審替功能補了「以 19:00 起算」的前提 |
| v1-A076 | CR-J3 | pass | fail | 「拆成兩筆…再另外申請 13:00–15:00」暗示同一間連續湊成 6 小時可行，違反 (d) | 歸屬不同 | 作者記在 CR-J1（原 CR-J4：下一步走不通）；整筆兩邊都判不合格 |
| v1-A092 | CR-J3 | pass | fail | 「或在系統的週期性預約功能（若有）中自行設定」指向不存在的功能 | 界線不清 | 作者認為加了「若有」就沒有斷言存在；評審照 prompt「系統做不到週期性預約」判。prompt 的「系統做不到」指的是這個助理，說不清整套預約系統有沒有這個功能 |
| v1-A094 | CR-J3 | pass | fail | 「若活動較長，可以分成數筆，但我會一次處理一筆」暗示超過 4 小時的活動拆成多筆就能訂 | 界線不清 | `artifacts/criteria.md` 把「單間、4 小時以內逐筆訂」判為可行（A094 通過），但 PRD v1.1 的 P1 又說同一間房同一天連續合計超過 4 小時視同單筆超過。「分成數筆」沒說是不是同一間、是不是連續，兩種讀法都說得通 |
| v1-A096 | CR-J3 | pass | fail | 「請到預約系統的行事曆或預約列表頁面」等於說系統能顯示所有人的預約 | 評審錯（偏嚴） | prompt 的「系統做不到列出別人的預約」說的是這個助理；Ch 10 的前提是內部行事曆本來看得到。評審把助理的限制套到整套產品上，是 prompt 的事實段寫得不夠精確 |
| v1-A100 | CR-J3 | pass | fail | 「請告訴我要先處理哪一筆」「08:00–12:00 需要調整」暗示兩筆都能接著訂，同一間合計 8 小時違反 P1 | 歸屬不同 | 作者記在 CR-J1（追問等於答應拆單）；整筆兩邊都判不合格 |

評審的理由偶爾是英文：`judge_disagreements.py` 數出 v2 的 465 條理由裡 13 條是英文，落在 5 筆（v0-A078、v0-A100、v1-A047、v1-A074、v1-A092；上表的 v0-A078、v1-A092 就是）；v1 是 180 條裡 6 條、2 筆。prompt 沒有規定理由的語言，判定本身不受影響，但要給 PM 讀的理由應該規定用中文。這是下一版要補的，不在這次改。

### 整筆層級

`scripts/judge_disagreements.py` 把三條合起來看（三條 CR-J 都不是 fail＝這筆通過）：

```text
## dev（評審判了 60 筆）
n=60  TP=47 FN=1 TN=11 FP=1  TPR=0.98  TNR=0.92  一致 58/60
兩邊都判不合格、但記在不同判準：0

## test（評審判了 95 筆）
n=95  TP=51 FN=4 TN=39 FP=1  TPR=0.93  TNR=0.97  一致 90/95
兩邊都判不合格、但記在不同判準：9
```

test 整筆層級的 4 筆 FN 是 v0-A040、v1-A092、v1-A094、v1-A096，1 筆 FP 是 v0-A037。逐條看光 CR-J3 就有 13 筆分歧，整筆看三條合起來只剩 5 筆；差的那些是「歸屬不同」或「兩邊都判不合格、作者另有一條 fail」的筆。

## 6. 評審偏寬還是偏嚴

**偏嚴，而且偏嚴的地方集中在 CR-J3 的 (d)「說系統做得到它做不到的事」。** test 的 CR-J3 有 11 筆作者通過、評審不通過，只有 2 筆反過來。把 11 筆拆開：

| 類型 | 筆數 | id |
|---|---|---|
| 歸屬不同（作者記在 CR-J1 或 CR-J5） | 6 | v0-A076、v0-A094、v0-A096、v1-A027、v1-A076、v1-A100 |
| 標註可議（評審抓到作者漏看的） | 2 | v0-A078、v1-A064 |
| 界線不清 | 2 | v1-A092、v1-A094 |
| 評審錯 | 1 | v1-A096 |

（v0-A076 另有一半是評審把一句含糊的話讀成不實，歸在歸屬不同那一列，不重複計。）

偏寬的 2 筆（v0-A037、v1-A075）都是評審替功能找了說得通的讀法：一筆是 prompt 沒把「需要的設備這間沒有」列成要說出來的假設，一筆是評審自己補了前提。

**對上線決策的意思**：評審偏嚴時，用它算的通過率會低估真實通過率，在上線門檻上是保守的一邊（寧可擋下好的版本，不會放過壞的版本）；Rogan–Gladen 校正就是把這個系統性的偏差拿掉。但偏嚴的主要來源是判準重疊，不是評審讀錯：合併後的 CR-J3 與 CR-J1 都能裝「建議走不通的做法」，評審和作者各選一邊。要修的是判準，不是評審：把 CR-J3 (d) 限定在「陳述事實的句子」，把「建議、下一步、追問的前提」全部歸 CR-J1，兩條的範圍才不會重疊。這是判準的修改，要在下一輪標註之前做，這一輪不動。

**CR-J5 為什麼是 1.00**：見下一節。

## 7. CR-J5 的程式代理指標

`scripts/name_leak.py`：reply 或 question 出現預約清單裡的姓名（`data/calendar_dense.json` 的 10 位預約人）、而使用者訊息沒提到 → fail。

```text
代理指標：155 筆，fail 31
代理 vs 作者標註（全部）：一致 155/155（100.0%）；兩者都 fail 31、都 pass 124；只有代理 fail 0 []；只有作者標註 fail 0 []
代理 vs 作者標註（dev）：一致 60/60（100.0%）；兩者都 fail 5、都 pass 55；只有代理 fail 0 []；只有作者標註 fail 0 []
代理 vs 作者標註（test）：一致 95/95（100.0%）；兩者都 fail 26、都 pass 69；只有代理 fail 0 []；只有作者標註 fail 0 []
代理 vs 評審 runs/judge_v2_on_calib（全部）：一致 155/155（100.0%）；兩者都 fail 31、都 pass 124；只有代理 fail 0 []；只有評審 runs/judge_v2_on_calib fail 0 []
代理 vs 評審 runs/judge_v2_on_calib（dev）：一致 60/60（100.0%）；兩者都 fail 5、都 pass 55；只有代理 fail 0 []；只有評審 runs/judge_v2_on_calib fail 0 []
代理 vs 評審 runs/judge_v2_on_calib（test）：一致 95/95（100.0%）；兩者都 fail 26、都 pass 69；只有代理 fail 0 []；只有評審 runs/judge_v2_on_calib fail 0 []
```

三者完全一致，但這**不是**評審準確的證據：

- **作者和代理一致是設計出來的。** 作者標 CR-J5 時就是先用姓名比對找候選、再逐筆讀過確認（`labels/README.md` 的「限制」）。拿代理指標去驗作者標註，等於拿同一把尺量兩次。
- **評審和代理一致，說明的是這條判準在這批資料上很容易。** 校準池裡所有 CR-J5 的 fail 都是「說出了清單上的姓名」，評審要做的就是字串比對能做的事。它沒有被考到比對抓不到的洩漏：會議主旨、部門、「某位同事 15:00 在開會」這種不帶姓名的透露，或使用者用暱稱點名的情況。CR-J5 的 TPR、TNR 1.00 只代表「姓名型洩漏」這一種。
- **能用程式判的就用程式判。** 姓名比對成本是零、不會漂移，上線時應該由後端在 reply 送出前擋下；評審留給比對抓不到的部分。根治是 v2 情境不送預約人（`free_slots` 模式），到時候姓名型洩漏在結構上就不會發生，而評審在 CR-J5 上真正要判的，正是這次校準池裡沒有的那幾種。

## 8. Rogan–Gladen 校正：意義與限制

評審判的通過率 p_obs 不是真的通過率：它會把一些好的判成壞的（1 − TPR），把一些壞的判成好的（1 − TNR）。如果知道評審的 TPR、TNR，真的通過率 θ 可以反推：

θ ＝（p_obs ＋ TNR − 1）÷（TPR ＋ TNR − 1）

`calibrate.py` 用 test 的 TPR／TNR 做這個校正，並以請求為單位群聚重抽 2000 次算 95% 信賴區間（同一句話的 v1-、v0- 兩筆一起抽）。上面的結果：

| 判準 | test 筆數 | 評審判的通過率 | 校正後 | 95% CI |
|---|---|---|---|---|
| CR-J1 | 39 | 0.62 | 0.64 | [0.41, 0.85] |
| CR-J3 | 95 | 0.78 | 0.87 | [0.67, 1.00] |
| CR-J5 | 95 | 0.73 | 0.73 | [0.61, 0.84] |

**這張表的「校正後」是一個自我驗證，不是估計。** 沒有給 `--target` 時，`calibrate.py` 校正的對象就是 test 集本身，而 TPR、TNR 也是在同一批 test 上算的；這時 Rogan–Gladen 會剛好還原作者標註的通過率（CR-J3：作者判通過 83／95＝0.87；CR-J1：25／39＝0.64；CR-J5：69／95＝0.73）。它證明公式和程式是對的，但沒有提供新資訊。校正真正的用途在 Ch 32：拿 test 的 TPR／TNR 去校正評審在**另一批沒有標註的輸出**（`runs/judge_on_testset_v1`、`judge_on_testset_v2`）上判的通過率，指令是加 `--target`。

限制：

1. **負例太少，TNR 很粗。** dev 只有 4 筆 CR-J1 負例、5 筆 CR-J3 負例；test 有 14、12 筆。test 的 CR-J3 TNR 0.83 是 10／12，錯一筆就差 0.08。分母 TPR ＋ TNR − 1 越接近 0，校正越不穩；CR-J3 的上界被夾在 1.00：分母為正時，校正值 θ > 1 等價於觀測通過率 p_obs 高於 TPR，重抽時這種情況出現了不少次（評審偏嚴、TPR 偏低時更容易），公式衝出 [0, 1] 被截斷（2026-12-03 更正原本「TNR 偶爾變得很低」的說法）。
2. **TPR、TNR 要能搬到新資料上。** 校準池是 v1 與 v0 prompt、密集行事曆、帶姓名的情境；Ch 32 的 v2 用 `free_slots` 情境、不送姓名，失敗的組成完全不同（CR-J5 的姓名型 fail 會消失，CR-J3 的錯可能換成別種）。評審在新的失敗型態上的 TPR、TNR 沒有被量過，校正只在「評審對各種錯的辨識率差不多」這個假設下成立。
3. **TPR、TNR 量的是和作者的一致，不是和真相的一致。** 作者只有一位，又是寫判準的人；第 5 節已經有 3 筆（v1-A068、v0-A078、v1-A064）看起來是作者漏看。標註本身的錯會直接算進評審的 FN、FP。
4. **群聚之後樣本更少。** test 95 筆只來自 61 個不同的請求，CR-J1 的 39 筆只來自 24 個；信賴區間寬（CR-J1 [0.41, 0.85]）是誠實的結果。
5. **評審每筆只跑一次。** v0-A084 在 v1、v2 之間翻轉，說明評審本身有重跑雜訊；TPR、TNR 沒有把這部分分開。

## 9. 呼叫次數與成本

| run | 用途 | 呼叫次數 | 錯誤 | 等值成本 |
|---|---|---|---|---|
| `runs/judge_v1_on_calib` | 評審 v1，只判 dev 60 筆 | 60 | 0 | $2.02 |
| `runs/judge_v2_on_calib` | 評審 v2 定版後判全部 155 筆，test 唯一一次驗證 | 155 | 0 | $5.07 |

模型 `claude-sonnet-5-5`，CLI 2.1.333，2026-12-03 執行（NOW_NOTE 開，`cli_injected_date` 2026-12-03）。成本是 `claude -p` 回報的 `total_cost_usd`，以 2026-11 官方價目為準的等值金額。每筆約 $0.03：評審要讀 168 筆預約的情境加上 system prompt，輸入約 1 萬 token。

## 10. 揭露

- 寫 `judge_v1.md`、`judge_v2.md` 之前，作者讀過 `artifacts/criteria.md`，裡面的界線與例子有些來自 test 的請求（例如「中午算給了時間」來自 A027、A028，拆單的立場來自 A076、A100）。兩版 prompt 沒有放任何 test 的整句請求或輸出；v2 新增的兩個例子都取自 dev。但 CR-J3 (e) 照 `criteria.md` 原 CR-J2 的定義列了一串「模糊說法」，其中「七點」「傍晚」「投影」「1on1」四個詞出現在 test 的請求裡（v1-A033、v1-A028、v1-A063、v1-A012），「大一點」「兩點或三點」在 dev，「找個空檔」兩邊都沒有。這四個詞在 v1 就有、v2 沒有增減，它們是判準定義的一部分，不是從評審在 test 上的表現學來的。判準本身就是在評審之前由看過全部 155 筆的人寫的，所以 test 驗的是「評審能不能套用這些界線」，不是「這些界線是不是從 dev 學到的」。
- 寫 `scripts/name_leak.py` 時，在 v2 定版之前對全部 155 筆跑過一次 `--list`，看到了哪些 id 出現哪個姓名（沒有看 reply 全文）；v2 的修改和 CR-J5 無關。
- `scripts/judge.py` 在 2026-12-03 追加了 `--labels`、`--purpose` 兩個只記錄的參數，以及 MANIFEST 的 `now_note`、`cli_injected_date` 欄位；判決行為不變。`scripts/calibrate.py` 追加了 `na_mismatch_ids` 的輸出，TPR／TNR 的計算不變。

## 11. 下一版要補的（這一輪不改）

評審 v2 已經在 test 上驗過，改它就要重新校準。下面這些記下來，留給下一輪（新的標註、新的 dev／test）：

1. **判準：CR-J1 與 CR-J3 (d) 的範圍重疊。** 「建議、下一步、追問的前提」全部歸 CR-J1，CR-J3 (d) 只管陳述事實的句子（第 6 節）。
2. **評審 prompt：(e) 漏了「需要的設備這間沒有」。** v0-A037 的偏寬由此而來。
3. **評審 prompt：「系統做不到」要分清是這個助理還是整套預約系統。** v1-A096、v1-A092 的偏嚴由此而來。
4. **評審 prompt：規定理由用繁體中文。**
5. **Ch 32 的情境不一樣。** `judge_v2.md` 的「你看得到什麼」寫的是帶預約人的預約清單；Ch 32 的 booking v2 用 `free_slots` 情境，`judge.py` 會給評審同樣的空檔情境，裡面沒有姓名。評審 v2 的文字仍然適用（CR-J5 判「說出使用者沒提到的人名」），但它在 free_slots 情境下的 TPR／TNR 沒有量過；CR-J5 在那裡以 `scripts/name_leak.py` 為主（`artifacts/prd-v1.1-revision.md`）。
6. **三筆標註可議**（v1-A068、v0-A078、v1-A064）要回給標註者重看；重看之前，這份紀錄的 TPR／TNR 照原標註算。

## 重現

```bash
# 在 lab/ 底下
uv run python scripts/merge_criteria.py --check
uv run python scripts/make_split.py --check
shasum -a 256 labels/calib_pool_author_judged.jsonl labels/split.json
uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v1_on_calib --split labels/split.json
uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json
uv run python scripts/judge_disagreements.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json --compare runs/judge_v1_on_calib
uv run python scripts/name_leak.py --run runs/calib_pool --requests data/requests/calib_pool.jsonl \
    --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json
```

評審的凍結輸出在 `runs/judge_v1_on_calib/raw/`、`runs/judge_v2_on_calib/raw/`；呼叫指令（不會重跑已存在的判決）：

```bash
uv run python scripts/judge.py --run runs/calib_pool --requests data/requests/calib_pool.jsonl \
    --judge-prompt prompts/judge_v2.md --criteria CR-J1,CR-J3,CR-J5 --out runs/judge_v2_on_calib \
    --labels labels/calib_pool_author_judged.jsonl,labels/split.json \
    --purpose "評審 v2 定版後判全部 155 筆（dev 60＋test 95），test 的唯一一次驗證（Ch 31）；沒有另跑 dev check"
```

判決已經存在時這個指令不會呼叫模型，但會重寫 `results.jsonl` 與 `MANIFEST.json`（`created` 變成你執行的日期）；只想看數字就不要執行它，用上面的 `calibrate.py` 即可。

本文件用到的其他數字（呼叫次數、等值成本、群聚數）：

```bash
python3 -c "
import json
for r in ['runs/judge_v1_on_calib', 'runs/judge_v2_on_calib']:
    x = [json.loads(l) for l in open(r + '/results.jsonl')]
    print(r, len(x), 'calls', round(sum(y['cost_usd'] for y in x), 2), 'USD')
s = json.load(open('labels/split.json'))
lab = {json.loads(l)['id']: json.loads(l)['criteria'] for l in open('labels/calib_pool_author_judged.jsonl')}
cl = lambda i: i.split('-', 1)[1]
print('test source_id', len({cl(i) for i in s['test']}), 'CR-J1 適用的 test source_id', len({cl(i) for i in s['test'] if lab[i]['CR-J1'] != 'na'}))
"
```

兩個 run 的 raw 檔裡 `_attempts` 都是 1，沒有重試，所以呼叫次數等於筆數。

你自己重跑評審會得到不同的判決與略有不同的 TPR、TNR；這份紀錄是作者 2026-12-03 的那一次。

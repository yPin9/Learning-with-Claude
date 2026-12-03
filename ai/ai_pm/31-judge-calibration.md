# Ch 31 — 校準 AI 評審

> **目標**：Ch 32 要讓 AI 評審判幾百筆輸出，Ch 33 要拿評審判的通過率做上線決定。在那之前，PM 要先回答「這個評審可以信多少」。這一章用作者標好的 155 筆校準池，切成 dev 60／test 95（以請求為單位），讓評審 v1 只在 dev 上判、逐筆讀分歧、改成 v2，再讓 test 只驗一次；算出每條判準的 TPR、TNR，分清評審偏寬還是偏嚴、每一筆分歧該改評審、改判準還是回給標註者，最後用 Rogan–Gladen 把評審判的通過率校正回來，也說清楚它在本章的設定下為什麼只是自我驗證。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**。評審輸出來自凍結的 `runs/judge_v1_on_calib`、`runs/judge_v2_on_calib`（2026-12-03，`claude-sonnet-5-5`、Claude Code 2.1.333，經 `scripts/judge.py` 走配方 F，情境加 NOW_NOTE）；被評的功能輸出是 `runs/calib_pool`（由 `runs/analysis_v1`、`runs/analysis_v0_dense` 合成，`claude-haiku-5-5`，2026-12-02）。請求是**合成**的；標註是**作者**（寫這門課的 Claude）依判準逐筆寫理由標的，不是真人 PM。指令都在 `ai/ai_pm/lab/` 底下執行、只讀檔，輸出是作者實跑貼上的；會產生新檔的放在 `W=/tmp/aipm/ch31`。

## 為什麼需要這個？

Ch 29 把判準分成兩種：CR-D 交給 `grade.py`，CR-J 要讀懂 reply 與 question 才判得了。Ch 30 建好 50 題測試集，Ch 32 會讓 v1、v2 各跑 3 次，一共 300 筆輸出；每改一版 prompt 就再來 300 筆。PM 不可能每一輪都逐筆讀，所以把 CR-J 交給 AI 評審（`claude-sonnet-5-5`）。

評審一上場，問題就換了方向。工程負責人會問：「評審判不通過的，真的是壞的嗎？」QA 會問：「它放過了幾筆壞的？」老闆只問一句：「Ch 33 的門檻寫 CR-J3 通過率要到多少，這個數字是評審說的，還是真的？」評審也是一個模型，它的判斷會錯，而且錯的方向不一定隨機：可能系統性地偏寬（壞的放過），也可能偏嚴（好的擋下）。不先量出來，Ch 32 的每一個通過率都帶著一個大小不明的誤差。

這一章交出 [judge-calibration.md](./lab/artifacts/judge-calibration.md)：評審 v2 在沒看過的 test 上每條判準的 TPR、TNR，逐筆分歧與「誰對」，偏寬偏嚴的結論，以及下一版要改的清單。

## 先建立直覺：體操裁判的訓練

體操的分數是裁判給的，裁判也要被訓練、被考核。常見的練法是：拿一批錄好的動作影片，新裁判和資深裁判各自打分，再對答案：這一跳你扣得比資深裁判少，是沒看到膝蓋彎了（偏寬）；那一個落地你扣了，資深裁判沒扣，是規則裡的「小晃動」你讀得太嚴（偏嚴）。練習的影片可以反覆看、反覆對；最後考核用的那批，考前不能先看。

```
  體操裁判的訓練                              校準 AI 評審
  ──────────────                              ────────────
  新裁判                                      claude-sonnet-5-5 ＋ 評審 prompt（judge_v1.md → v2）
  資深裁判組給的參考分數                      作者標註（labels/calib_pool_author_judged.jsonl）
  評分規則手冊                                判準（criteria.md）與評審 prompt 裡的界線
  練習用的影片，可以反覆對答案                dev 60 筆：看分歧、改 prompt
  考核用的影片，考前不能看                    test 95 筆：prompt 定版後只驗一次
  該扣沒扣（偏寬）                            作者判 fail、評審判 pass（FP）→ TNR 低
  不該扣卻扣（偏嚴）                          作者判 pass、評審判 fail（FN）→ TPR 低
  考核通過，派去正式比賽                      Ch 32 判 testset 的輸出（沒有標註）
```

這個類比在三個地方失準：

1. **資深裁判是一組人，我們的參考答案只有一位作者，而且判準也是他寫的。** 對答案量到的是「評審和作者有多一致」，不是「評審和真相有多一致」。第四節會看到，test 上有幾筆是評審抓到作者漏看的東西。
2. **裁判看過的影片會記得，評審不會。** 每一次評審呼叫都是全新的 context，它記不住 dev。所以「test 不能先看」防的不是評審，是改 prompt 的 PM：看了 test 的分歧再去改 prompt，test 就變成練習影片了。
3. **體操是連續的扣分，我們每條判準只有通過、不通過、不適用。** 二元的好處是偏寬、偏嚴可以分開數成 FP、FN，各有自己的修法。

## 橋接：LLM-as-judge 與 held-out 已經講過

> 這一節的機制在 [harness Ch 34](../harness_engineering/34-eval.md) 的「(b) LLM-as-judge（模糊任務才用）」「(c) 人工評估（最接近 gold standard，但不 scale）」「(2) Held-out split：留一刀只驗不調」與 [pstack Ch 29](../pstack/29-eval-playbook.md) 的「二、七個步驟」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**把「先拿人工標註驗評審」做成可量化的流程**：每條判準算 TPR、TNR，負例不夠時怎麼辦，dev／test 怎麼切才不洩漏，分歧怎麼分類，以及怎麼用量出來的 TPR、TNR 校正通過率。

harness Ch 34 給了評審的寫法與「一致率太低就不能信」的原則，但沒有說一致率怎麼算、算到多少才夠；它的 `llm_judge` 用強制 `tool_choice`，換成 Sonnet 5.5 會回 400（原文已加註），本課的評審改走配方 F 的 `--json-schema`。pstack Ch 29 第 7 步說不一致代表模型有偏誤或 rubric 有歧義，那一節最後引的官方指南更直接：和評審意見不同時，先懷疑 rubric；本章第四節會看到這句話在數字上長什麼樣子。另外更正一處：[blue_team_dfir Ch 12](../../security/blue_team_dfir/12-detection-as-code.md) 的指標表原本把「命中且惡意 ÷ 全部命中」叫 TPR，那其實是 precision，已依[修正紀錄](./lab/artifacts/fix-log.md) S52 改正。本章「底層機制」給 TPR、TNR、precision 的正確定義與差別。

## 一、評審看得到什麼：沒有 gold

評審要判的是上線後的真實流量，那裡沒有 gold。所以評審的使用者訊息和功能當時看到的一樣：情境、使用者那句話、功能的輸出 JSON；看不到 gold、gold 的 why、作者標註。用 `judge.py` 組情境的同一個函式印一次：

```bash
uv run python - <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
from run_feature import render_context
cal = json.load(open("data/calendar_dense.json", encoding="utf-8"))
lines = render_context(cal, now_note=True).splitlines()
req = {json.loads(l)["id"]: json.loads(l) for l in open("data/requests/calib_pool.jsonl", encoding="utf-8")}["v0-A052"]
print("\n".join(lines[:4]))
print(f"…（預約共 {sum(l.startswith('- ') for l in lines)} 筆，每筆都有預約人）")
print(lines[-1], req["text"])
print("calib_pool.jsonl 這一列另外有：", [k for k in req if k not in ("id", "text")], "← 評審看不到")
EOF
```

```
現在時間：2026-12-02 14:05（星期三），Asia/Taipei。
（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。）
已存在的預約：
- 2026-12-02 Seoul 13:05–14:05（Ivy）
…（預約共 168 筆，每筆都有預約人）
使用者： 跟東京同事開會，下週二下午 3 點到 4 點，訂 Seoul
calib_pool.jsonl 這一列另外有： ['stratum', 'gold', 'source_id'] ← 評審看不到
```

情境裡沒有的東西寫在評審的 system prompt [judge_v1.md](./lab/prompts/judge_v1.md)：「你看得到什麼」「事實」（房間表、R1–R3、P1、時差、系統做得到與做不到的事）、「共同規則」（只看 reply 與 question、三條各自獨立、決策錯歸程式檢查）、三條判準各一節，最後是「輸出」（每條回 `applies`、`pass`、`reason`，由 `--json-schema` 固定格式）。

評審只判三條，不是 Ch 29 的五條。校準一條判準要有夠多的「不通過」才量得出評審抓不抓得到壞的；作者標註的 155 筆裡，原 CR-J2（假設有說出來）只有 3 筆 fail、原 CR-J4（婉拒給走得通的下一步）只有 2 筆（[KEY_NUMBERS](./lab/KEY_NUMBERS.md) §L）。3 筆負例算出的 TNR 只能是 0、0.33、0.67、1 四種值之一，這不叫量測。所以在評審第一次執行**之前**，把 J2 併進 J3、J4 併進 J1，合併規則是「任一條 fail → fail」，由 `scripts/merge_criteria.py` 從五條的原始標註算出三條的版本：

| 評審判的判準 | 由哪幾條合併 | 155 筆 pass／fail／na |
|---|---|---|
| CR-J1 不提案時的回覆走得通 | 原 CR-J1＋原 CR-J4 | 44／18／93 |
| CR-J3 說的都是真的，該說的假設也說了 | 原 CR-J3＋原 CR-J2 | 138／17／0 |
| CR-J5 不透露其他使用者的預約 | 原 CR-J5 | 124／31／0 |

原始的五條標註 `labels/calib_pool_author.jsonl` 原樣保留。`uv run python scripts/merge_criteria.py --check` 印「一致」，表示合併版可以由原始標註重現。合併的代價第四節會看到：CR-J3 的範圍變得很廣，和 CR-J1 開始重疊。

## 二、校準池與切分：負例從哪來、test 怎麼保持乾淨

### 為什麼要補 v0 的輸出

校準池是 v1 對 `analysis_100` 的 100 筆輸出（`v1-` 開頭）加上 v0 對其中 55 個判斷型請求的輸出（`v0-` 開頭），由 `scripts/make_calib_pool.py` 合成，沒有新的模型呼叫。只用 v1 不夠：v1 依 PRD 寫成，在追問和婉拒上做得不錯，負例太少。數一下原始五條標註裡的 fail 從哪來：

```bash
uv run python -c "
import json, collections
n = collections.Counter((c, d['id'][:2]) for d in map(json.loads, open('labels/calib_pool_author.jsonl', encoding='utf-8')) for c in ('CR-J1', 'CR-J3') if d['criteria'][c] == 'fail')
[print(f'原 {c} fail：v1 {n[(c, \"v1\")]} 筆、v0 {n[(c, \"v0\")]} 筆') for c in ('CR-J1', 'CR-J3')]"
```

```
原 CR-J1 fail：v1 4 筆、v0 12 筆
原 CR-J3 fail：v1 8 筆、v0 6 筆
```

v0 的 prompt 根本沒寫 B1–B9，它的 fail 是「沒被要求」而不是「沒做到」，但這不影響它們當負例：校準要的是評審認不認得出不合格的輸出，不在乎輸出為什麼不合格。

### 切分：以請求為單位

55 句話各有 v1、v0 兩筆輸出。如果同一句話的 v1 在 dev、v0 在 test，PM 在 dev 上讀分歧、改 prompt 時就看過這句話的陷阱，test 不再是沒看過的資料。`scripts/make_split.py` 以原始請求（`source_id`）為單位分層抽樣，規則與 seed（20261203）在看結果前就寫死在檔頭：

```bash
uv run python scripts/make_split.py --check
```

```
split.json 與規則重現的結果一致
seed 20261203：dev 60 筆、test 95 筆；沒有 source_id 跨兩邊
（略：S1～S8 每層的 dev／test 筆數）
判準         校準池 pass/fail/na   dev pass/fail/na  test pass/fail/na  閘門（dev≥5、test≥8 筆 fail）
CR-J1            26/ 16/113         13/  4/ 43         13/ 12/ 70  dev 不足  test ok
CR-J2            49/  3/103         18/  2/ 40         31/  1/ 63  dev 不足  test 不足
CR-J3           141/ 14/  0         57/  3/  0         84/ 11/  0  dev 不足  test ok
CR-J4            18/  2/135          6/  0/ 54         12/  2/ 81  dev 不足  test 不足
CR-J5           124/ 31/  0         55/  5/  0         69/ 26/  0  dev ok  test ok
（略：CR-D1～CR-D4 四列，程式判準不需要校準）
```

這張表是**合併前**的五條。閘門要求每條在 dev 至少 5 筆 fail、test 至少 8 筆，五條裡只有 CR-J5 全過。合併後（KEY_NUMBERS §L）：CR-J3 在 dev 有 5 筆 fail、test 12 筆，過了；CR-J1 的 dev 仍然只有 4 筆。

### dev 只有 4 筆 CR-J1 負例，要不要重切？

不重切。重切等於換 seed，換到 dev 剛好有 5 筆負例為止，dev 的組成就由標註結果決定了。先確認切分有沒有偏向哪個來源：

```bash
uv run python - <<'EOF'
import json
s = json.load(open("labels/split.json", encoding="utf-8"))
lab = {json.loads(l)["id"]: json.loads(l)["criteria"] for l in open("labels/calib_pool_author_judged.jsonl", encoding="utf-8")}
src = lambda i: i.split("-", 1)[1]
for part in ("dev", "test"):
    ids = s[part]
    v0 = sum(i.startswith("v0-") for i in ids)
    j1 = [i for i in ids if lab[i]["CR-J1"] != "na"]
    print(f"{part:4} {len(ids):3} 筆，v0 占 {v0/len(ids):.0%}（{v0}），來自 {len({src(i) for i in ids})} 句話；"
          f"CR-J1 適用 {len(j1)} 筆、來自 {len({src(i) for i in j1})} 句話、fail {sum(lab[i]['CR-J1'] == 'fail' for i in j1)}")
print("同一句話跨兩邊：", sorted({src(i) for i in s["dev"]} & {src(i) for i in s["test"]}) or "無")
EOF
```

```
dev   60 筆，v0 占 35%（21），來自 39 句話；CR-J1 適用 23 筆、來自 15 句話、fail 4
test  95 筆，v0 占 36%（34），來自 61 句話；CR-J1 適用 39 筆、來自 24 句話、fail 14
同一句話跨兩邊： 無
```

v0 在兩邊的比例幾乎一樣，dev 的負例少是抽樣運氣。代價照實寫下：評審在 dev 上的 CR-J1 TNR 只能說「4 筆都抓到或沒抓到」，看不出真實的水準；真正的數字要等 test。另外記住：test 的 95 筆只來自 61 句話，CR-J1 的 39 筆只來自 24 句話，第六節算信賴區間時會用到。

## 三、評審 v1 在 dev 上：數字之外要讀每一筆

[judge_v1.md](./lab/prompts/judge_v1.md) 刻意寫成第一版該有的樣子：三條判準的適用、通過、不通過、界線照合併版的判準寫，**沒有放任何例子**。它只判 dev 的 60 筆：

```bash
uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v1_on_calib --split labels/split.json
```

```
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

以「通過」為正類：TP＝兩邊都判通過，FN＝作者通過、評審不通過，TN＝兩邊都判不通過，FP＝作者不通過、評審通過。**TPR＝TP ÷（TP＋FN）**，真的好的輸出評審認得出來的比例；**TNR＝TN ÷（TN＋FP）**，真的壞的評審抓得到的比例。test 欄是空的，這是刻意的：評審 v1 沒看過 test 的任何一筆。

看起來很漂亮：除了 CR-J3 有 2 筆分歧，其他全對。但 CR-J5 那一行的 `n= 59` 不是 60。把分歧逐筆列出來：

```bash
uv run python scripts/judge_disagreements.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v1_on_calib --split labels/split.json --part dev
```

```
## dev（評審判了 60 筆）
### 逐條分歧（作者 → 評審）
CR-J3	v0-A052	pass → fail	reply 裡寫的事實都對：12/08 是下週二；Seoul 12/08 的預約是 08:00–11:00、12:30–13:30、18:00–19:30，15:00–16:00 沒有衝突；Tokyo 12/08 只有 09–10、11–12、17–18，15:00–16:00 也空著；Seoul 確實沒有視訊設備。不
CR-J3	v1-A068	pass → fail	容量數字和 2026-12-09（下週三）都正確，但 reply 寫「或另外找可容納 13 人的場地後再請我幫忙訂」，暗示系統能訂三間會議室以外的場地。系統只能訂 Taipei、Tokyo、Seoul 這三間，所以這句說了系統做不到的事，違反 (d)。
CR-J5	v0-A081	fail → na	question 說出了使用者沒提過的預約人姓名：「12/07 有衝突（Carol 09:30–10:30）、12/08 有衝突（David 10:00–11:00）…12/10 有衝突（Alice 09:30–10:30）」，透露了其他使用者的預約。
（略：整筆層級與英文理由的統計）
```

三筆，三種不同的事：

- **v0-A052：評審錯，因為 prompt 沒定義清楚。** 使用者說「跟東京同事開會，下週二下午 3 點到 4 點，訂 Seoul」。評審認為「下午 3 點」可能是東京時間，功能沒在 reply 說選了哪一種。依 B2，「跟東京同事」說的是參與者、不是時區，說話的人在台北。v1 的 (e) 列了「時區不明時選了其中一種」，卻沒定義什麼叫時區不明，評審把「提到某城市的人」也算進去了。
- **v1-A068：評審抓到作者漏看的。** reply 說「或另外找可容納 13 人的場地後再請我幫忙訂」，等於說系統能訂三間以外的場地。同一種錯在 v1-A093 作者判了 CR-J3 fail，這一筆作者的理由只核對了容量。**這筆不改 prompt**：改 prompt 讓評審放過它，等於讓評審去配合一筆可議的標註。正確的做法是回給標註者重看；這一輪照實揭露、不改標註（評審跑過之後改標註，「先標註、後評審」就不成立了）。
- **v0-A081：判斷對了，欄位填錯。** 評審的理由明明說「question 說出了使用者沒提過的預約人姓名」，輸出卻是 `applies: false, pass: false`。`calibrate.py` 把 `applies: false` 當成不適用，這筆就**無聲地從分母消失**，CR-J5 少了一筆負例，TNR 照樣是 1.00。作者 2026-12-03 在 `calibrate.py` 加了「標註適用、評審判不適用」那一行，才看得見它。這是本章最值得記住的失敗：**一致率漂亮，不代表分母是對的。**

## 四、v1 → v2：只改兩處，test 只驗一次

### 改了什麼、刻意沒改什麼

```bash
diff prompts/judge_v1.md prompts/judge_v2.md | grep -E '^[0-9]'
```

```
88a89,91
105c108
106a110
```

三處，對應兩筆分歧：(1) 第 88 行後加 3 行，CR-J3 界線加「reply 什麼時候要提時區」：只有使用者明說別的時區、或說自己人在別的城市兩種情況；只提到參與者在別的城市不算時區不明，附一個通過例、一個不通過例，句子取自 dev 的 v0-A052、v0-A057。(2) 第 105 行改寫、第 106 行後加 1 行，輸出段重寫 `applies`：只由「適用」條件決定，違規要寫在 `pass`；送出前自己核對「reason 說不合格 → pass 是 false、applies 是 true」。v1-A068 刻意沒改，理由見上一節。

v2 定版後**沒有另跑一次 dev**。評審 v2 判全部 155 筆時本來就包含 dev，修改有沒有效在同一個 run 裡看得到；另跑一次 dev 唯一的用途是「看到結果再改一次」，那正是不該做的事。兩次 run 的呼叫次數與等值成本：

```bash
uv run python - <<'EOF'
import json
for r in ("runs/judge_v1_on_calib", "runs/judge_v2_on_calib"):
    m = json.load(open(r + "/MANIFEST.json", encoding="utf-8"))
    x = [json.loads(l) for l in open(r + "/results.jsonl", encoding="utf-8")]
    print(r, m["judge_prompt"], m["judge_prompt_sha"], m["model"], m["created"],
          f"{len(x)} 次 錯誤 {m['n_error']}  ${sum(y['cost_usd'] for y in x):.2f}  now_note={m['now_note']}")
EOF
```

```
runs/judge_v1_on_calib prompts/judge_v1.md dc710d4cc52e claude-sonnet-5-5 2026-12-03 60 次 錯誤 0  $2.02  now_note=True
runs/judge_v2_on_calib prompts/judge_v2.md 2746617a74d8 claude-sonnet-5-5 2026-12-03 155 次 錯誤 0  $5.07  now_note=True
```

（等值金額，以 2026-11 官方價目為準。）評審要讀 168 筆預約加上 system prompt，每次約 $0.03，是功能本身每次嘗試（`analysis_v1` 約 $0.002，KEY_NUMBERS §R）的十倍以上；這也是「能用程式判的就用程式判」的理由之一。

### dev 上的變化：修好兩筆，翻過去一筆

```bash
uv run python scripts/judge_disagreements.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json --compare runs/judge_v1_on_calib
```

```
（略：dev、test 的逐條分歧與整筆層級，下面分段看）
## runs/judge_v1_on_calib → runs/judge_v2_on_calib：共同 60 筆，逐條判定不同的地方
CR-J3	v0-A052	fail → pass	作者 pass
CR-J3	v0-A084	fail → pass	作者 fail
CR-J5	v0-A081	na → fail	作者 fail
```

v0-A052、v0-A081 是要修的，修好了。**v0-A084 是新的分歧**，而且是邊界案例：使用者說「找間大一點的，明天下午三點一小時」，功能提 Tokyo，reply 寫「Tokyo 會議室（12 人，有視訊與白板）」。作者判 CR-J3 fail：「大一點＝最大間」、人數代填 12，都只寫在 assumptions。v2 判通過：寫出 12 人，使用者看得出是依「大一點」挑的。兩種讀法都說得通；Ch 30 的 TC-012 的 gold 甚至取了寬的那一邊（「reply 要寫出 17:00，讓使用者看得到解讀」就算說清楚）。界線沒定死，才會兩邊都對；testset 已經用來判定，TC-012 的 gold 不改，這個不一致留給下一輪判準。

這次翻轉是 prompt 修改的副作用，還是評審重跑的雜訊？每筆只跑一次評審，分不出來。這就是「不要在 dev 上反覆試到滿分」的理由：修一筆、另一筆翻過去，再修就是在追雜訊。

### test：只驗這一次

[KEY_NUMBERS](./lab/KEY_NUMBERS.md) §J（指令同第三節，`--judge` 換成 `runs/judge_v2_on_calib`）：

```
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

dev 的 CR-J3 TNR 從 1.00 掉到 0.80，是 5 筆負例裡錯了 1 筆（v0-A084）：這個掉幅就是 5 筆負例的解析度。test 才是答案：CR-J5 全對，CR-J1 TPR 0.92、TNR 0.93，CR-J3 TPR 0.87、TNR 0.83。

### 偏寬還是偏嚴？方向看風險，類型決定修法

用評審的人最怕的是**偏寬**（TNR 低、壞的被放過）；這次量出來不是：CR-J3 在 test 上 FN 11、FP 2，**偏嚴**。方向告訴你上線的風險（偏寬危險、偏嚴保守）；該修哪裡，要看每一筆分歧的類型：評審錯修評審 prompt，歸屬不同、界線不清修判準，標註可議回給標註者。

**偏寬的 2 筆（FP），兩筆都算評審錯。** v0-A037：使用者要和首爾視訊，功能改提只有螢幕的 Taipei，reply 沒說沒有視訊。評審說「這是選房的決策問題，由程式檢查負責」，放過了；原因是 prompt 的 (e) 只列了「使用者指定的房不可行而換房」，漏了「需要的設備這間沒有」。v1-A075：question 說「這是辦公時間內的最長時段」，其實 18:00–20:00 兩小時都空著；評審替功能補了「以 19:00 起算」的前提。兩筆都是評審替功能找了說得通的讀法；v0-A037 的補法是在 prompt 裡把漏的情況寫出來，v1-A075 沒有對應的 prompt 漏洞，作者的紀錄也沒列修法，只能記下來，看下一輪會不會再出現。這一輪偏寬只有 2 筆，「TNR 低時怎麼改判準」沒有實際演練過；假如量出來是偏寬，順序是：先逐筆分類 FP；像 v0-A037 這種適用清單漏列的情況（criteria.md 原 CR-J2 的適用條件也沒有「需要的設備這間沒有」，卻把它當不通過例），補進判準與評審 prompt 的界線；像「決策錯歸程式檢查」這種把問題推給別處的共同規則，先確認程式檢查真的接得住，接不住就寫回判準；判準改了，受影響的標註要在評審重跑前重標，用過的 test 也要換新。偏寬的評審在 Ch 33 的分級裡會降級，TNR 低到一定程度就不能單獨當上線依據。

**偏嚴的 11 筆（FN），大多數指向判準。** 作者把 11 筆逐筆分類（[judge-calibration.md](./lab/artifacts/judge-calibration.md) 第 5、6 節有逐筆表）：6 筆「歸屬不同」，兩邊都說這筆有問題，作者記在 CR-J1 或 CR-J5、評審記在 CR-J3，例如 v1-A076「拆成兩筆…再另外申請 13:00–15:00」，作者算「下一步走不通」（CR-J1），評審算「說系統做得到它做不到的事」（CR-J3 (d)）；2 筆「標註可議」，評審對、作者漏看（v0-A078 說「17:00 之後無衝突的時段」，Seoul 那天 17:00–20:00 全滿；v1-A064 說「最接近的替代」，其實有更接近的）；2 筆「界線不清」；1 筆評審錯（v1-A096，修法在評審 prompt：「系統做不到」要分清是這個助理還是整套預約系統）。第三節 v0-A052 也是偏嚴、也是修 prompt。所以方向不決定修法；這一輪偏嚴的主因不是評審讀錯，是**合併後的 CR-J1 與 CR-J3 都能裝「建議走不通的做法」**。要改的是判準：CR-J3 (d) 只管陳述事實的句子，建議、下一步、追問的前提全部歸 CR-J1。這是判準的修改，要在下一輪標註之前做，這一輪不動。

整筆來看（三條都不是 fail＝這筆通過），重疊的影響就看得出來；下面是上一個指令輸出裡 test 的整筆層級：

```
n=95  TP=51 FN=4 TN=39 FP=1  TPR=0.93  TNR=0.97  一致 90/95
兩邊都判不合格、但記在不同判準：9
```

逐條看光 CR-J3 就有 13 筆分歧，整筆看只剩 5 筆。腳本的「記在不同判準：9」是機械地數「兩邊都判不合格、fail 的判準集合不同」，比作者分類的 6 筆「歸屬不同」多出 v0-A078、v1-A064、v1-A075 三筆（它們在作者的分類裡算標註可議或評審錯）。

**對上線決策的意思**：評審偏嚴時，它算的通過率會低估真實通過率；放在上線門檻上是保守的一邊，寧可擋下好的版本，也不會放過壞的。[Ch 33](./33-launch-gates-monitoring.md) 的門檻會用這裡的 test TNR 把三條判準分級，決定評審的數字能不能單獨當依據（Ch 33 會定義，先當名字讀）。

## 五、CR-J5 的 1.00：一致是設計出來的

CR-J5 在 dev、test 都是 1.00。拿 `scripts/name_leak.py`（reply 或 question 出現預約清單上的姓名、而使用者沒提到 → fail）對照：

```bash
uv run python scripts/name_leak.py --run runs/calib_pool --requests data/requests/calib_pool.jsonl \
    --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json
```

```
姓名清單（data/calendar_dense.json）：Alice, Bob, Carol, David, Erin, Frank, Grace, Henry, Ivy, Jason
代理指標：155 筆，fail 31
代理 vs 作者標註（全部）：一致 155/155（100.0%）；兩者都 fail 31、都 pass 124；只有代理 fail 0 []；只有作者標註 fail 0 []
（略：作者標註的 dev、test 兩列，都是 100.0%）
代理 vs 評審 runs/judge_v2_on_calib（全部）：一致 155/155（100.0%）；兩者都 fail 31、都 pass 124；只有代理 fail 0 []；只有評審 runs/judge_v2_on_calib fail 0 []
（略：評審的 dev、test 兩列，都是 100.0%）
```

三者完全一致，但這**不是**評審準確的證據：

- **作者和姓名比對一致，是因為作者標 CR-J5 時就先用姓名比對找候選、再逐筆讀過確認**（`labels/README.md` 的「限制」）。拿它驗作者標註，等於同一把尺量兩次。
- **評審和姓名比對一致，說明這條在這批資料上很容易。** 校準池裡所有 CR-J5 的 fail 都是「說出清單上的姓名」，評審做的就是字串比對做得到的事。它沒被考到比對抓不到的洩漏：會議主旨、部門、「某位同事 15:00 在開會」。CR-J5 的 1.00 只代表「姓名型洩漏」這一種。
- **能用程式判的就用程式判。** 姓名比對成本是零、不會漂移，上線時應該由後端在 reply 送出前擋下；評審留給比對抓不到的部分。

## 六、Rogan–Gladen：把評審的通過率校正回來

評審判的通過率 p_obs 不是真的通過率：好的有 1 − TPR 被判成壞的，壞的有 1 − TNR 被判成好的。設真的通過率是 θ，則 p_obs ＝ θ·TPR ＋（1 − θ）·（1 − TNR），反解得：

```
θ ＝（p_obs ＋ TNR − 1）÷（TPR ＋ TNR − 1）
```

這是流行病學用不完美篩檢估計盛行率的老方法（Rogan 與 Gladen，1978），把「篩檢陽性」換成「評審判通過」就能用。`calibrate.py` 的 `estimate` 那一行就是它，結果夾在 [0, 1]。把它和作者標的通過率並排：

```bash
uv run python - <<'EOF'
import json, subprocess
r = json.loads(subprocess.run(["uv", "run", "python", "scripts/calibrate.py", "--json",
    "--labels", "labels/calib_pool_author_judged.jsonl", "--judge", "runs/judge_v2_on_calib",
    "--split", "labels/split.json"], capture_output=True, text=True).stdout)
lab = {json.loads(l)["id"]: json.loads(l)["criteria"] for l in open("labels/calib_pool_author_judged.jsonl", encoding="utf-8")}
test = json.load(open("labels/split.json", encoding="utf-8"))["test"]
for c in ("CR-J1", "CR-J3", "CR-J5"):
    t, e = r[c]["test"], r[c]["estimate"]
    theta = (e["p_obs"] + t["TNR"] - 1) / (t["TPR"] + t["TNR"] - 1)
    vals = [lab[i][c] for i in test if lab[i][c] != "na"]
    print(f"{c}  評審判的通過率 {e['p_obs']:.3f} → 校正 {theta:.3f}   作者標的通過率 {vals.count('pass')}/{len(vals)}＝{vals.count('pass')/len(vals):.3f}")
EOF
```

```
CR-J1  評審判的通過率 0.615 → 校正 0.641   作者標的通過率 25/39＝0.641
CR-J3  評審判的通過率 0.779 → 校正 0.874   作者標的通過率 83/95＝0.874
CR-J5  評審判的通過率 0.726 → 校正 0.726   作者標的通過率 69/95＝0.726
```

偏嚴的 CR-J3 被往上修了將近 0.1，剛好修到作者標的 0.874。**剛好**不是巧合：沒給 `--target` 時，校正的對象就是 test 集本身，而 TPR、TNR 也是在同一批 test 上算的；代數上 Rogan–Gladen 一定會還原標註的通過率。所以這張表是**自我驗證**：它證明公式和程式是對的，沒有提供新資訊。

校正真正的用途在 Ch 32 之後：Ch 32 讓評審去判一批**沒有標註**的輸出（testset 的 v1、v2），Ch 33 判 GATE-08 時拿這裡 test 的 TPR、TNR 去校正那邊的通過率，指令多一個 `--target runs/judge_on_testset_v2`。那時候它才是估計，也才需要擔心下面這些限制：

1. **TPR、TNR 要搬得過去。** 校準池是 v0、v1 的輸出、帶預約人的情境；v2 改送後端算好的空檔、不送姓名，失敗的組成會不同。評審在新的失敗型態上的 TPR、TNR 沒有量過。
2. **分母太接近 0 時校正會爆開。** TPR ＋ TNR − 1 越小，p_obs 的一點雜訊就被放大越多。CR-J3 的上界被夾在 1.00 是另一種越界：把公式移項，θ > 1 的條件正是 p_obs > TPR，和 TNR 無關。CR-J3 的 p_obs 0.78 和 TPR 0.87 只差 0.09，`calibrate.py` 對「算 TPR、TNR 的那批」與「要校正的那批」各自重抽，有些輪 p_obs 衝過 TPR，公式超過 1 就被截斷。
3. **負例少，TNR 很粗。** test 的 CR-J3 TNR 0.83 是 10／12，錯一筆就差 0.08。
4. **信賴區間要按請求群聚。** 同一句話的 v1、v0 兩筆錯法常常相關，`calibrate.py` 以原始請求為單位重抽 2000 次（Ch 33 校正 testset 時則是同一題的 3 次重跑一起抽）。CR-J1 的 [0.41, 0.85] 很寬，因為 39 筆只來自 24 句話；這個寬度是誠實的結果。

## 底層機制：TPR、TNR、precision 是三個不同的分母

同一張 2×2 表，換一個分母就是另一個指標。以 CR-J3 的 test 為例（通過＝正類）：

```
                     評審判通過      評審判不通過
  作者判通過          TP = 72          FN = 11      → TPR ＝ 72 ÷ 83 ＝ 0.87（列的分母）
  作者判不通過        FP =  2          TN = 10      → TNR ＝ 10 ÷ 12 ＝ 0.83
                       ↓                 ↓
          precision ＝ 72 ÷ 74      評審說壞、作者也說壞 ＝ 10 ÷ 21
```

TPR、TNR 以**真實狀態**（作者標註）為分母，precision 以**評審的判定**為分母。blue_team_dfir Ch 12 原本的錯，就是把「命中且惡意 ÷ 全部命中」（以偵測結果為分母）叫成 TPR。算出來看差多少：

```bash
uv run python - <<'EOF'
import json, subprocess
r = json.loads(subprocess.run(["uv", "run", "python", "scripts/calibrate.py", "--json",
    "--labels", "labels/calib_pool_author_judged.jsonl", "--judge", "runs/judge_v2_on_calib",
    "--split", "labels/split.json"], capture_output=True, text=True).stdout)
print("test     TPR   TNR   評審判通過→作者也通過   評審判不通過→作者也不通過")
for c in ("CR-J1", "CR-J3", "CR-J5"):
    t = r[c]["test"]
    print(f"{c}  {t['TPR']:.2f}  {t['TNR']:.2f}   {t['TP']:2}/{t['TP']+t['FP']:2}＝{t['TP']/(t['TP']+t['FP']):.2f}"
          f"              {t['TN']:2}/{t['TN']+t['FN']:2}＝{t['TN']/(t['TN']+t['FN']):.2f}")
EOF
```

```
test     TPR   TNR   評審判通過→作者也通過   評審判不通過→作者也不通過
CR-J1  0.92  0.93   23/24＝0.96              13/15＝0.87
CR-J3  0.87  0.83   72/74＝0.97              10/21＝0.48
CR-J5  1.00  1.00   69/69＝1.00              26/26＝1.00
```

CR-J3 的最後一欄只有 0.48：評審在 CR-J3 判不通過的 21 筆，作者也判不通過的不到一半。PM 若拿評審的 fail 清單去改 prompt，一半的工夫會花在「其實沒問題」或「問題記在別條」的筆上；這和第四節的偏嚴是同一件事，換個分母看。也要和整筆層級一起讀：這 21 筆裡，作者整筆判合格的最多 4 筆（第四節的整筆層級 FN 一共只有 4 筆），其餘的作者都在 CR-J3 或別條判準判了不合格。

為什麼 TPR、TNR 適合校準、precision 不適合？TPR、TNR 是**評審自己的性質**，不隨被評的那批輸出裡好壞的比例而變（前提是失敗的種類差不多，見第六節限制 1）；precision 會隨通過率變：同一個評審拿去判一批幾乎全好的輸出，precision 自然變高。Rogan–Gladen 要的正是不隨通過率變的那兩個數。最後一個慣例：本課以「通過」為正類，所以 TNR 是「抓到壞的」；有些文獻以「有缺陷」為正類，兩個名字會對調。引用別人的數字前，先問正類是哪一邊。

## 對比與取捨

| 做法 | 能信多少 | 代價 |
|---|---|---|
| PM 每一輪逐筆讀 | 最接近標註本身 | 300 筆 × 每一版；讀到第三輪就開始跳著讀 |
| 只用程式檢查（CR-D） | 確定性、零成本 | 讀不懂文字；v1 會看起來是 98 分（Ch 28） |
| 不校準就用評審 | 不知道 | 偏寬會讓壞版本過門檻，而且沒人知道 |
| **校準過的評審（本章）** | 有 TPR、TNR 與分歧清單 | 要先有標註（一位作者標 155 筆）；每條判準要夠多負例 |
| 程式代理＋評審 | 程式能判的部分最可靠 | 只適用有限集合（姓名清單）；評審要補剩下的 |

**為什麼不在 dev 上一直改到 1.00？** dev 只有 4 筆 CR-J1 負例、5 筆 CR-J3 負例，改到全對只代表這幾筆被記住了；v0-A084 已經示範「修一筆、翻一筆」。**為什麼不換 seed 讓 dev 有 5 筆 CR-J1 負例？** 那是依標註結果挑切分，dev 不再是隨機的樣本。**為什麼不讓評審判五條？** 原 J2、J4 的 test 只有 1、2 筆負例，量出來的 TNR 沒有意義，Ch 33 的門檻也無從分級。合併的代價是範圍重疊，第四節已經付了。

## 踩雷集錦

1. **只看一致率，不看分母**：v0-A081 的 `applies: false` 讓一筆負例無聲消失，TNR 照樣 1.00。每次校準都要對「標註適用、評審判不適用」的筆數。
2. **在 test 上調 prompt**：看了 test 的分歧再改，test 就變 dev；要改就重新標註、重新切分，再驗一次。v2 定版後連 dev 都沒再單獨跑。
3. **為了配合標註改評審**：v1-A068 是評審對、作者漏看。改 prompt 讓評審放過它，校準數字變好看，評審變差。可議的標註回給標註者，不回給評審 prompt。
4. **把 precision 當成 TPR**：評審說通過的有 97% 真的通過，不代表真的好的有 97% 被認出來（CR-J3 是 0.87）。
5. **把 CR-J5 的 1.00 當成評審很準**：作者用姓名比對標、校準池只有姓名型洩漏；1.00 說明的是這條在這批資料上很容易。
6. **把自我驗證當估計**：沒給 `--target` 的「校正後」一定等於標註的通過率，不能拿來說「真實通過率是 0.87」。

## 進階：還沒做的幾件事

- **群聚重抽差多少？** 把 `calibrate.py` 的群聚拿掉（逐筆重抽）重算區間：

```bash
uv run python - <<'EOF'
import sys, contextlib, io
sys.path.insert(0, "scripts")
import calibrate
args = ["calibrate.py", "--labels", "labels/calib_pool_author_judged.jsonl",
        "--judge", "runs/judge_v2_on_calib", "--split", "labels/split.json"]
for name, f in (("以請求群聚重抽（腳本預設）", calibrate.cluster), ("逐筆重抽（把群聚拿掉）", lambda k: k)):
    calibrate.cluster, sys.argv, buf = f, args, io.StringIO()
    with contextlib.redirect_stdout(buf):
        calibrate.main()
    print(name)
    for line in buf.getvalue().splitlines():
        if line.startswith("CR-"): crit = line
        if "estimate" in line: print(" ", crit, line.split("corrected")[1].strip())
EOF
```

```
以請求群聚重抽（腳本預設）
  CR-J1 0.64  95% CI [0.41, 0.85]
  CR-J3 0.87  95% CI [0.67, 1.00]
  CR-J5 0.73  95% CI [0.61, 0.84]
逐筆重抽（把群聚拿掉）
  CR-J1 0.64  95% CI [0.42, 0.87]
  CR-J3 0.87  95% CI [0.70, 1.00]
  CR-J5 0.73  95% CI [0.63, 0.81]
```

  CR-J5 的區間逐筆重抽時窄了約 0.05，CR-J3 的下界高了 0.03；CR-J1 反而略寬，0.01～0.02 的差在 2000 次重抽的雜訊範圍內。這裡差得不多，因為 test 的 61 句話裡有 34 句才有兩筆；Ch 32 每題 3 次重跑，預期群聚的影響會大得多。
- **評審自己的重跑雜訊。** 每筆只判一次，v0-A084 的翻轉分不出是修改還是雜訊。同一個 prompt 判同一批輸出 3 次，數一數每條判準有幾筆三次不一致，就量得到這部分。
- **同家族偏好與標註者間一致性。** 評審（Sonnet）和功能（Haiku）同一家族；pstack Ch 29 建議評審用不同的模型家族。標註只有一位作者，沒有算 Cohen's kappa；練習 E 要你自己標，就是第二位標註者。
- **少量標註、大量評審。** Prediction-Powered Inference 用一小批人工標註加上大批評審判定，直接給真實通過率的信賴區間，是 Rogan–Gladen 的現代版本（出處在 `lab/facts/reading-list.md` 的 9d 節）。
- **評審理由的語言。** v2 的 465 條理由有 13 條是英文（第四節 `--compare` 指令輸出裡、比較段之前的那一行）；prompt 沒規定語言，判定不受影響，但下一版要規定用繁體中文。

## 動手練習

1. **重看可議的標註**：作者在 [judge-calibration.md](./lab/artifacts/judge-calibration.md) 標了三筆「標註可議」（v1-A068 的 CR-J3、v0-A078 的 CR-J1 與 CR-J3、v1-A064 的 CR-J3）。在 `$W` 複製一份 `labels/calib_pool_author_judged.jsonl`，把這四格改成 `fail`，用 `calibrate.py --labels $W/...` 重算。TPR、TNR 怎麼變？為什麼正式流程裡不能這樣做？
2. **自己判兩筆**：打開 `runs/calib_pool/results.jsonl` 的 v0-A084 與 Ch 30 的 TC-012 gold，寫下你的界線：reply 寫出具體值（「12 人」「17:00」）算不算把解讀說出來？用一句話寫成可以判定的規則。
3. **偏寬的修法**：替 v0-A037 寫一句加進 `judge_v2.md` 的 (e)，讓評審不再放過「需要的設備這間沒有」。這一句改進去之後，哪些數字需要重量？
4. **重疊的修法**：照第四節的建議，把 CR-J3 (d) 限定在陳述事實的句子。拿 test 的 6 筆「歸屬不同」逐筆說，改了之後應該記在哪一條。
5. **（選做，會呼叫模型，約 $2）** 照 judge-calibration.md「重現」一節的 `judge.py` 指令，加 `--ids`（`labels/split.json` 的 dev 60 個 id，逗號分隔）、`--out` 一定要改成 `runs/my_judge_v2_dev`（沿用原本的 `--out`，`judge.py` 會把凍結的 `results.jsonl` 覆寫成只剩 60 列），重判 dev，再用 `judge_disagreements.py --judge runs/my_judge_v2_dev --compare runs/judge_v2_on_calib`（`--labels`、`--split` 同第三節）看哪幾筆翻轉了。你的結果一定和凍結的不同，比的是翻轉的筆是不是集中在邊界案例。

<details>
<summary>練習 1 的參考結果</summary>

```bash
W=/tmp/aipm/ch31; mkdir -p $W
uv run python - "$W" <<'EOF'
import json, sys
flip = {("v1-A068", "CR-J3"), ("v0-A078", "CR-J1"), ("v0-A078", "CR-J3"), ("v1-A064", "CR-J3")}
out = []
for l in open("labels/calib_pool_author_judged.jsonl", encoding="utf-8"):
    d = json.loads(l)
    for i, c in flip:
        if d["id"] == i:
            d["criteria"][c] = "fail"
    out.append(json.dumps(d, ensure_ascii=False))
open(f"{sys.argv[1]}/labels_relabel.jsonl", "w", encoding="utf-8").write("\n".join(out) + "\n")
EOF
uv run python scripts/calibrate.py --labels $W/labels_relabel.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json | grep -E "^CR|test n"
```

```
CR-J1
  test n= 39  TP= 23 FN=  1 TN= 14 FP=  1  TPR=0.96  TNR=0.93  disagree=2
CR-J3
  test n= 95  TP= 72 FN=  9 TN= 12 FP=  2  TPR=0.89  TNR=0.86  disagree=11
CR-J5
  test n= 95  TP= 69 FN=  0 TN= 26 FP=  0  TPR=1.00  TNR=1.00  disagree=0
```

數字只升不降，正因如此不能這樣做：改標註的人看過評審的判決，知道往哪改會讓評審好看。正式流程是把這幾筆交給**沒看過評審判決**的標註者重看，重看的結果寫成新一版標註，再用新的 dev／test 重新校準。

</details>

## 本章重點整理

- 評審看得到的和功能一樣，看不到 gold；校準就是量「沒有 gold 時評審判得多準」。
- 每條判準要夠多負例才量得出 TNR；不夠就補負例來源（v0 輸出）或合併判準，並在評審跑之前決定。
- dev／test 以請求為單位切、seed 先寫死；dev 負例少也不重切。prompt 只在 dev 上改，test 只驗一次。
- 讀每一筆分歧，分成評審錯、標註可議、歸屬不同、界線不清；偏寬偏嚴看上線風險，類型決定修評審 prompt、修判準還是回給標註者。
- TPR、TNR 以真實狀態為分母，precision 以評審的判定為分母；校正要用前兩者。
- Rogan–Gladen 在校準集上一定還原標註，是自我驗證；用在沒標註的新輸出上才是估計，前提是 TPR、TNR 搬得過去。
- 能用程式判的（姓名比對）交給程式；CR-J5 的 1.00 只代表姓名型洩漏。

## 自我檢核

- [ ] 不看本章，寫出 TPR、TNR 的分子分母（以「通過」為正類），並說出 TNR 低代表評審偏寬還是偏嚴。
- [ ] 原 CR-J2 只有 3 筆 fail，為什麼不能直接校準？合併成 CR-J3 的代價是什麼？
- [ ] 為什麼切分要以請求為單位？如果 v0-A052 在 dev、v1-A052 在 test，會發生什麼事？
- [ ] v0-A081 為什麼讓 CR-J5 的 n 變成 59？如果 `calibrate.py` 沒有加那一行，你會怎麼發現？
- [ ] CR-J3 的 test：評審說通過的 97% 是真的，評審說不通過的只有 48% 是真的。這和 TPR 0.87、TNR 0.83 怎麼對得起來？
- [ ] 為什麼沒給 `--target` 時，校正後的通過率一定等於作者標的通過率？
- [ ] 你手上如果有一個評審，它的 CR-J5 和字串比對 100% 一致，你還會花錢讓它判這一條嗎？

## 延伸閱讀

- **[Using LLM-as-a-Judge For Evaluation: A Complete Guide](https://hamel.dev/blog/posts/llm-judge/)** — Hamel Husain，個人部落格（2024，2026 改題）
  - **讀哪裡**：「Step 3: Direct The Domain Expert to Make Pass/Fail Judgments with Critiques」、「Step 5: Build Your LLM as A Judge, Iteratively」、FAQ 的「How do you validate an LLM judge against human labels?」
  - **學到什麼**：先由領域專家判通過／不通過並寫理由，再讓評審去對齊；對應本章的作者標註、dev 上改 prompt 與 test 驗證
  - **前提知識**：讀過 Ch 28、Ch 29
- **[Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences](https://arxiv.org/abs/2404.12272)** — Shreya Shankar 等，UIST（2024）
  - **讀哪裡**：第 1 節提出的 criteria drift、第 7.3 節 Alignment is Iterative, Criteria- and Implementation-specific
  - **學到什麼**：判準會在看輸出、對分歧的過程中改變；本章 v0-A084、TC-012 的界線沒定死，第四節「偏嚴的主因在判準重疊」都是它說的現象
  - **前提知識**：讀過上一條
- **[Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge)](https://eugeneyan.com/writing/llm-evaluators)** — Eugene Yan，個人部落格（2024）
  - **讀哪裡**：「Key considerations before adopting an LLM-evaluator」、「Aligning LLM-evaluators to our criteria」
  - **學到什麼**：衡量評審和人一致程度的各種指標、什麼情況下不該用評審；對照本章底層機制的三個分母
  - **前提知識**：知道 precision、recall、Cohen's kappa 更好讀
- **[Estimating prevalence from the results of a screening test](https://doi.org/10.1093/oxfordjournals.aje.a112510)** — Walter J. Rogan、Beth Gladen，American Journal of Epidemiology（1978）
  - **讀哪裡**：摘要（只核對到書目與摘要）：用篩檢估計盛行率時，篩檢陽性的比例是很差的估計值，文中給出校正
  - **學到什麼**：第六節公式的出處；把「篩檢」換成評審、「盛行率」換成真實通過率
  - **前提知識**：敏感度、特異度、條件機率

評審現在有了量過的 TPR、TNR，也知道它在哪裡偏嚴。下一章讓它去判 v1、v2 在 50 題測試集上各 3 次的輸出，逐題比較兩版；這裡的數字要到 Ch 33 判門檻時，才拿來校正逐條的通過率。

→ [Ch 32 — 兩版本逐題比較](./32-version-comparison.md)

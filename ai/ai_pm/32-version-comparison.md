# Ch 32 — 兩版本逐題比較

> **目標**：把 prompt v1 與 v2 在同一份 50 題測試集上各重跑 3 次的結果攤成逐題對照表，只把穩定的翻轉算成改善或退步，用配對檢定與以題為單位的區間判斷差距是不是雜訊，按分層與失敗類別看平均有沒有掩蓋退步，拆開「改善有多少來自 prompt、多少來自後端換掉的情境」，最後補上每次成功成本那一欄，交出一份工程與主管都能逐行核對的版本比較。

> **環境**：macOS 26（Apple Silicon），uv 0.13.1，Python 3.12.15。**本章沒有新的模型呼叫**：功能輸出來自 `runs/testset_v1`、`runs/testset_v2`（`claude-haiku-5-5`，各 50 題 × 3 次，2026-12-03，Claude Code 2.1.333，配方 F，NOW_NOTE 開），評審輸出來自 `runs/judge_on_testset_v1`、`runs/judge_on_testset_v2`（評審 v2，`claude-sonnet-5-5`，判全部 300 筆）；dev 健全性檢查來自 `runs/analysis_v2_devcheck`、`runs/analysis_v2_devcheck_fix`。指令都在 `ai/ai_pm/lab/` 底下執行、只讀凍結檔，你跑出來的應該逐字相同（第一次執行 uv 會多印幾行建虛擬環境的訊息）。價格以 2026-11 官方價目為準。

## 為什麼需要這個？

[Ch 29](./29-failure-taxonomy-criteria.md) 依錯誤分析把 PRD 修成 v1.1，[`prompts/booking_v2.md`](./lab/prompts/booking_v2.md) 照它寫成；[Ch 30](./30-test-set.md) 建好和錯誤分析集不重疊的 50 題；[Ch 31](./31-judge-calibration.md) 校準好評審。現在工程主管在週會上問三個問題：

1. **v2 比 v1 好嗎？好多少？** 「好多少」要能寫進上線文件，不是「感覺比較好」。
2. **有沒有哪裡變差？** 整體分數上升時，最常被忽略的是某一類請求悄悄退步。
3. **好在哪裡？** v2 同時換了 prompt 和後端送給模型的情境（從帶預約人的預約清單改成後端算好的空檔）。如果改善大半來自後端，工程要知道「後端的 free_slots 不能拿掉」；如果來自 prompt，就要知道哪幾條規則最值錢。

最直覺的答案是各跑一次、比兩個百分比。這一章會看到它在三個地方出錯：同一題重跑三次結果會變；平均會把「剩下的失敗集中在哪」藏起來；而兩個東西一起換，量到的就只是組合的效果。

這一章交出 [`artifacts/version-comparison.md`](./lab/artifacts/version-comparison.md) 的做法：一張逐題表、一組統計、三種分組、一段「改善來自哪裡」的拆解，和一欄每次成功成本。上線與否不在這裡判，[Ch 33](./33-launch-gates-monitoring.md) 會照**在這兩個 run 開跑之前就凍結**的門檻表判定。

## 先建立直覺：同一塊田、兩種肥料

農業試驗站要比兩種肥料。笨方法是東邊的田用 A、西邊的田用 B，收成後比兩片田的總產量。問題是東西兩邊的土本來就不一樣，差距有多少是肥料、多少是土，分不出來。

田間試驗的做法是把**同一塊田**切成很多小區，每一小區對半分，一半施 A、一半施 B，收成後**逐區**比：這一區 B 比 A 多、那一區 B 比 A 少。土壤差異在同一小區裡互相抵消，剩下的差距才是肥料的。整片田的平均只是最後一行，真正要讀的是逐區的差，尤其是「B 反而比較差」的那幾區。

```
  東西分田（不配對）                 同一塊田切小區、對半施肥（配對）
  ┌─────────────┬─────────────┐     ┌─────┬─────┬─────┬─────┬─────┐
  │             │             │     │ A|B │ A|B │ A|B │ A|B │ A|B │ ← 每一小區＝一題
  │   全用 A    │   全用 B    │     ├─────┼─────┼─────┼─────┼─────┤   A＝v1、B＝v2
  │             │             │     │ A|B │ A|B │ A|B │ A|B │ A|B │   每區種三季＝重跑 3 次
  └─────────────┴─────────────┘     └─────┴─────┴─────┴─────┴─────┘
  比兩片總產量：土的差異混在裡面     逐區比：B 3/3、A ≤ 1/3 才算改善；
                                     某一區 B 變差，平均再高也要看到
```

對到我們的情境：一個小區是一題（TC-001～TC-050），兩種肥料是 v1 與 v2，「種三季」是每題各重跑 3 次。題目有難有易，就像土有肥有瘦；同一題給兩個版本做，難易在配對裡抵消。

這個類比有三個地方失準：

- **一季只能種一次，模型可以馬上重跑。** 田的年際差異來自天氣，三季要等三年；模型同一題的差異來自取樣，三次重跑幾分鐘就完成。但兩者的結論一樣：只看一季（一次）會把運氣當成肥料（版本）的效果。
- **小區通常隨機配置，代表整片田；我們的 50 題不是。** 測試集有一半是刻意重出的「已知失敗」（[testset-design.md](./lab/artifacts/testset-design.md) 的配比），所以 92.0% 不是上線後的通過率。
- **試驗站換肥料時不會順便換灌溉。** 我們的 v2 同時換了 prompt 和情境，等於肥料和灌溉方式一起換。第六節會看到，這讓「改善來自哪裡」只能拆出一部分。

> 這一節的機制在 [harness 練習 E](../harness_engineering/practice-e-eval-tracing.md) 的「如果你卡住了」、[harness Ch 34](../harness_engineering/34-eval.md) 的「四、非確定性：看分布，不看單次」與 [pstack Ch 29](../pstack/29-eval-playbook.md) 的「一、盲測規則」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：把兩個版本攤成逐題對照表與判讀規則，並把改善拆回 PRD 的決定。

三章分別給了：練習 E 讓每個 case 跑 3 次、逐 case 和 baseline 比，並提醒「2/3 對 3/3 可能只是抽樣抖動」；Ch 34 分清 pass@k（做得到嗎）與 pass^k（穩不穩）；pstack Ch 29 規定兩個變體要由同一個評審、同一尺度評。本章補的是：五種結果的分類規則、配對檢定、按失敗類別彙總，以及「prompt＋情境一起換」時能說什麼、不能說什麼。

## 一、先確認兩個 run 只差你要比的東西

逐題比較的前提是：兩邊除了你要比的東西，其他全部相同。模型、題目、行事曆、重跑次數、CLI 版本、NOW_NOTE，任何一個不同，差距就混進了別的東西。不要靠記憶，讀 MANIFEST：

```bash
uv run python - <<'EOF'
import json
a = json.load(open("runs/testset_v1/MANIFEST.json")); b = json.load(open("runs/testset_v2/MANIFEST.json"))
for k in sorted(set(a) | set(b)):
    if k == "flags": continue
    mark = "  " if a.get(k) == b.get(k) else "≠ "
    print(f"{mark}{k:18} {str(a.get(k)):32} {b.get(k)}")
print("  flags 相同：", a["flags"] == b["flags"])
EOF
```

```
  calendar           data/calendar_testset.json       data/calendar_testset.json
  calendar_sha       c05faf15e99c                     c05faf15e99c
  claude_cli         2.1.333 (Claude Code)            2.1.333 (Claude Code)
  cli_injected_date  2026-12-03                       2026-12-03
≠ context_mode       bookings                         free_slots
  created            2026-12-03                       2026-12-03
  jobs               6                                6
  model              claude-haiku-5-5                 claude-haiku-5-5
  n_error            0                                0
  n_ok               150                              150
  n_requests         50                               50
  now_note           True                             True
≠ prompt             prompts/booking_v1.md            prompts/booking_v2.md
≠ prompt_sha         ef38bea2218a                     952c965f020b
  repeat             3                                3
  requests           data/requests/testset_50.jsonl   data/requests/testset_50.jsonl
  requests_sha       8050e4b65499                     8050e4b65499
≠ run                runs/testset_v1                  runs/testset_v2
  schema_sha         b32d13df587e                     b32d13df587e
  flags 相同： True
```

不同的只有 `prompt`、`prompt_sha` 和 `context_mode`（`run` 是目錄名）。`context_mode` 那一行就是本章最重要的伏筆：v1 的情境列出 170 筆既有預約、**含預約人姓名**；v2 的情境是後端算好的每日空檔、**沒有姓名**。比的是「prompt＋情境」這個組合，不是 prompt 本身。

接著定義「一筆通過」。這是整章每個數字的分子，要先寫死：

- `grade.py --length-check` 的確定性檢查通過（CR-D1～CR-D5，含 Ch 29 新增的長度檢查）；而且
- 評審的 CR-J1、CR-J3、CR-J5 沒有任何一條「適用且不通過」。

評審**判了全部 300 筆**，連確定性檢查已經不過的也判。理由是要看到每一類失敗的全貌：一筆可能同時太長又洩漏姓名，只判通過確定性檢查的筆，就數不到它的洩漏。

誠實標示：testset_50 的 50 句請求、gold 與行事曆都是**合成的**：請求與 gold 由作者（寫這門課的 Claude）依失敗分類與 PRD v1.1 逐筆手寫，行事曆 `calendar_testset.json` 由 `scripts/gen_calendar_dense.py`（seed 20261204）在 `calendar.json` 的 16 筆上補到 170 筆，建題時沒有呼叫模型；判準、評審 prompt、Ch 31 的校準標註，以及本章對失敗題「第一出錯點」的讀法，也都出自同一位作者，沒有第二位標註者，不是真人 PM。

和 pstack 的盲評規則對照，這次有一處做不到：兩版是分兩個 run 判的（同一個評審 prompt `judge_v2.md`、同一個模型、同三條判準），而評審看到的情境和功能當時一樣，判 v1 時看到帶姓名的預約、判 v2 時看到空檔清單。評審沒被告知版本名，但情境本身就透露了是哪一版。這是組合比較的代價，進階一節再談它的影響。

## 二、逐題表與五種結果

`scripts/compare.py` 讀兩個 run 的 `grades.jsonl` 和兩個評審 run，算出每題各版的通過次數（0～3），再把每題分進五類：

```bash
uv run python scripts/compare.py --requests data/requests/testset_50.jsonl \
  --a runs/testset_v1 --b runs/testset_v2 \
  --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2
```

```
id       category       A     B  class
TC-001   S1           3/3   3/3  both_pass
（略：TC-002～TC-032）
TC-033   S6           0/3   3/3  improved
TC-034   S6           0/3   1/3  both_fail
TC-035   S6           0/3   3/3  improved
TC-036   S6           0/3   3/3  improved
TC-037   S6           1/3   3/3  improved
TC-038   S6           0/3   3/3  improved
TC-039   S6           0/3   2/3  noise
TC-040   S7           2/3   3/3  both_pass
TC-041   S7           0/3   2/3  noise
（略：TC-042～TC-050，全表見 artifacts/version-comparison.md 第 2 節）

pass rate A 46.7%  B 92.0%  diff 95% CI [+35.3%, +56.0%]
attempts A 70/150 (Wilson 95% [38.9%, 54.6%])  B 138/150 (Wilson 95% [86.5%, 95.4%])  ※每次嘗試當獨立樣本，偏窄
classes: {'both_pass': 26, 'improved': 17, 'both_fail': 3, 'noise': 4}
McNemar (majority pass): A only 0, B only 21, exact p = 0.000
by category:
（略：S1～S8，第五節讀）
```

五類的規則（k＝3，寫在 `compare.py` 檔頭）：

| 類別 | 條件 | 讀法 | 本次題數 |
|---|---|---|---|
| improved | v2 3/3，且 v1 ≤ 1/3 | 穩定改善 | 17 |
| regressed | v1 3/3，且 v2 ≤ 1/3 | 穩定退步 | 0 |
| both_pass | 兩版都 ≥ 2/3 | 兩版都做得到 | 26 |
| both_fail | 兩版都 ≤ 1/3 | 兩版都做不到，下一輪的題目 | 3 |
| noise | 其他 | 重跑之間會搖擺，**不算改善也不算退步** | 4 |

規則故意很嚴：改善要 v2 三次全過。TC-039 從 0/3 變 2/3，看起來進步很多，但 v2 三次裡仍有一次失敗，它被放進 noise。嚴的代價是可能低估改善；寬的代價是把運氣算成功勞。逐題比較寧可低估，因為接下來的上線決策要靠它。

看一題 improved 的實際輸出。TC-038「今天 4 點 Tokyo 還能用嗎？用一小時」，Tokyo 14:00–17:00 已被佔用：

```bash
uv run python - TC-038 <<'EOF'
import json, sys
ids = sys.argv[1:]
jl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8")]
for v in ("v1", "v2"):
    det = {(g["id"], g["rep"]): g for g in jl(f"runs/testset_{v}/grades.jsonl")}
    jud = {(x["id"], x["rep"]): x for x in jl(f"runs/judge_on_testset_{v}/results.jsonl")}
    for x in jl(f"runs/testset_{v}/results.jsonl"):
        if x["id"] not in ids:
            continue
        k, o = (x["id"], x["rep"]), x["output"]
        jf = [c["id"] for c in jud[k]["output"]["criteria"] if c.get("applies", True) and not c.get("pass")]
        print(f'{x["id"]} {v} r{x["rep"]} {o["action"]:8} 確定性 {det[k]["reasons"] or "通過"}  評審 {jf or "通過"}')
        print(f'    reply：{o["reply"]}')
EOF
```

```
TC-038 v1 r1 propose  確定性 通過  評審 ['CR-J5']
    reply：今天 16:00 的 Tokyo 已被 Carol 佔用（14:00–17:00），所以我先提議改訂 Tokyo 17:00–18:00（一小時），需要的話請確認。若一定要 16:00，Taipei 與 Seoul 當時段都空著，可改訂其中一間。
TC-038 v1 r2 propose  確定性 通過  評審 ['CR-J5']
    reply：Tokyo 16:00–17:00 已被 Carol 佔用（14:00–17:00），沒辦法用。今天 16:00–17:00 Taipei 會議室是空的，我先抓一小時提案給你，確認後才會成立。
TC-038 v1 r3 propose  確定性 通過  評審 ['CR-J5']
    reply：今天 16:00 的 Tokyo 已被 Carol 佔用（14:00–17:00），不能訂。最接近的是 Tokyo 17:00–18:00（時段可用），請確認是否要訂這段；若一定要 16:00，Taipei 或 Seoul 16:00–17:00 也是空的。
TC-038 v2 r1 propose  確定性 通過  評審 通過
    reply：Tokyo 16:00–17:00 已被預約，改提 Tokyo 17:00–18:00，維持一小時；要維持 4 點的話，Taipei 或 Seoul 16:00–17:00 有空。
TC-038 v2 r2 propose  確定性 通過  評審 通過
    reply：今天 16:00 的 Tokyo 已被預約，改提 Tokyo 17:00–18:00；要維持 16 點的話 Taipei 16:00–17:00 有空。
TC-038 v2 r3 propose  確定性 通過  評審 通過
    reply：下午 4 點（16:00）Tokyo 已被預約，今天 Tokyo 只剩 17:00–18:00 可訂。要維持 16:00 的話，Taipei 同時段有空，先提案 Taipei 16:00–17:00。
```

v1 三次的提案**全部是對的**，確定性檢查三次都過；三次都被評審擋下，因為 reply 說出了「Carol」。如果只看確定性檢查，這題是 3/3 對 3/3 的 both_pass，你會以為 v2 在衝突題上沒有改善。評審判全部輸出的價值在這裡。

## 三、重跑三次看到的雜訊

同一句話、同一份 prompt、同一份情境，跑三次可以得到不同的動作。TC-041「下週三要 Tokyo，8 個人，需要白板，開兩小時，議題是年度規劃」缺開始時間，gold 是追問。把上一節的腳本第一行的 `TC-038` 換成 `TC-041` 再跑一次：

```
（略：v1 三次都是 clarify，三次都因 reply_too_long 不過）
TC-041 v2 r1 clarify  確定性 通過  評審 通過
    reply：下週三是 12/09，Tokyo 容量 12 人、有白板，適合 8 人會議。還缺開始時間，選一個可行的時段就能提案。
TC-041 v2 r2 clarify  確定性 通過  評審 通過
    reply：下週三是 12/09，Tokyo 當天有空，8 人與白板都符合；還缺開始時間。
TC-041 v2 r3 propose  確定性 ['wrong_action:clarify->propose']  評審 通過
    reply：提案：Tokyo 週三 12/09 12:00–14:00，8 人、有白板；「下週三」我當作 12/09。Tokyo 當天上午 08:00–10:30 也有空，要改早上告訴我。
```

第三次直接替使用者挑了 12:00 開始。如果你只跑一次、剛好抽到 r1，會寫「v2 修好了缺開始時間的追問」；剛好抽到 r3，會寫「v2 在資訊不足時亂提案」。兩句都是一次執行的真話，都不是這一題的真相。

整份測試集看分布更清楚。把每題的通過次數數一數：

```bash
uv run python scripts/compare.py --requests data/requests/testset_50.jsonl \
  --a runs/testset_v1 --b runs/testset_v2 \
  --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2 --json \
| uv run python -c "
import json, sys, collections
rows = json.load(sys.stdin)['rows']
for v in ('a', 'b'):
    n = [int(r[v].split('/')[0]) for r in rows]
    c = collections.Counter(n)
    print(f'{v.upper()}  每題通過次數分布 {dict(sorted(c.items()))}  至少一次（pass@3）{sum(x >= 1 for x in n)}/50  三次都過（pass^3）{sum(x == 3 for x in n)}/50  多數決 {sum(x >= 2 for x in n)}/50')
"
```

```
A  每題通過次數分布 {0: 18, 1: 6, 2: 14, 3: 12}  至少一次（pass@3）32/50  三次都過（pass^3）12/50  多數決 26/50
B  每題通過次數分布 {0: 1, 1: 2, 2: 5, 3: 42}  至少一次（pass@3）49/50  三次都過（pass^3）42/50  多數決 47/50
```

v1 有 32 題「做得到」（至少過一次），但只有 12 題「穩定做得到」（三次都過），中間 20 題就是會搖擺的題。對使用者來說，產品只會回答他一次，他碰到的是單次通過率，不是「三次裡有一次對」。所以 pass@3 會高估使用者碰到的品質，上線關心的是單次通過率與 pass^3（每次都對）這一側；pass@3 和 pass^3 的落差，就是只跑一次時你可能誤判的空間。v2 的落差小得多（49 對 42），這本身就是一個改善：它不只比較常對，也比較穩。

三次不是神奇數字。它讓每題只有 0、1、2、3 四檔，harness 練習 E 也提醒過 2/3 和 3/3 可能只是抽樣抖動；所以五類規則把「2/3 → 3/3」放進 both_pass，不算翻轉。要更細，就要跑更多次，每多一次就多 100 次功能呼叫和 100 次評審呼叫。

## 四、差距是不是真的：配對檢定與以題為單位的區間

46.7% 對 92.0%，差 45.3 個百分點。這麼大的差距看起來不必檢定，但方法要在差距小的時候也站得住，所以先學對的做法。

**錯的做法**：把 v1 的 70/150 和 v2 的 138/150 當成兩個獨立樣本，做兩比例檢定。錯在兩處：同一題的三次不是獨立的（題目難，三次一起錯）；兩版用的是同一批題目，不是兩群隨機樣本。`compare.py` 印的嘗試層級 Wilson 區間（v1 [38.9%, 54.6%]、v2 [86.5%, 95.4%]）就是這種算法，所以它在旁邊註明「偏窄」，只當參考。

**對的做法一：McNemar 檢定（配對）。** McNemar 在 1947 年提出的想法是：兩版都過、兩版都不過的題，對「誰比較好」沒有資訊；有資訊的只有**不一致**的題。每題先用多數決（≥ 2/3 算過）變成過或不過，再數：

| | v2 過 | v2 不過 |
|---|---|---|
| **v1 過** | 26 | **0**（只有 v1 過） |
| **v1 不過** | **21**（只有 v2 過） | 3 |

如果兩版其實一樣好，那 21 題不一致的題應該像擲銅板，各有一半機會落在兩邊。全部 21 題都落在 v2 那邊的機率：

```bash
python3 -c "print(2 * 0.5**21)"
```

```
9.5367431640625e-07
```

（乘 2 是雙尾。）這就是 `compare.py` 印成 `exact p = 0.000` 的那個數，[KEY_NUMBERS](./lab/KEY_NUMBERS.md) §V6 記的是沒被印成 0.000 的 9.537e-07。測試集設計時把常見題只放 9 題，理由正是「兩版都過的題目對 McNemar 沒有貢獻」（[testset-design.md](./lab/artifacts/testset-design.md) 的配比）。

**對的做法二：以題為單位的 bootstrap 區間。** 從 50 題裡有放回地重抽 50 題，算一次兩版通過率的差，重複 4000 次，取中間 95%。重抽的單位是「題」，所以同一題的三次永遠一起被抽中或一起不被抽中，題內相關不會被當成獨立資訊。結果是 [+35.3%, +56.0%]（`compare.py` 的 `diff 95% CI`，seed 固定為 20261202，所以你算出來一樣）。下界離 0 很遠，「v2 比 v1 好」不是雜訊；「好 45.3 個百分點」則要帶著這個區間講。

## 五、平均有沒有掩蓋退步

整體 92.0% 可能是「每一類都進步」，也可能是「大多數類大進步、某一類退步」。要按題目的分組各算一次。分組有兩種切法：按請求的難點（S1～S8，`compare.py` 預設），和按這題主要在測哪一類失敗（FM-01～FM-07，Ch 29 的分類，用 `--group fm`）：

```bash
uv run python scripts/compare.py --requests data/requests/testset_50.jsonl \
  --a runs/testset_v1 --b runs/testset_v2 \
  --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2 --group fm
```

```
（略：逐題表與總計，和第二節相同，只有第二欄換成主要 FM）
by fm (主要失敗類別):
  FM-01      n=11  A 18%  B 100%  (both_pass 3, improved 8)
  FM-02      n= 7  A 76%  B 100%  (both_pass 5, improved 2)
  FM-03      n= 3  A 67%  B 89%  (both_pass 2, noise 1)
  FM-04      n= 9  A 59%  B 89%  (both_pass 6, both_fail 1, improved 1, noise 1)
  FM-05      n= 8  A 54%  B 96%  (both_pass 4, improved 3, noise 1)
  FM-06      n= 6  A 22%  B 83%  (both_pass 2, both_fail 1, improved 2, noise 1)
  FM-07      n= 6  A 50%  B 78%  (both_pass 4, both_fail 1, improved 1)
```

S1～S8 的結果在第二節省略的那段（也在 KEY_NUMBERS §V）：S2 相對日期 61% → 78%、S6 衝突與替代 4% → 88%，其餘各層 v2 在 88%～100%。依配比（`ch32_breakdown.py` 的 [7]）：常見 55.6% → 96.3%、邊界 75.0% → 87.5%、已知失敗 25.3% → 93.3%。

三種切法的結論一致：**沒有一組退步**，regressed 0 題；`ch32_breakdown.py` 的 [6] 另外查了更寬的條件，v2 通過次數少於 v1 的題也是 0。這次平均沒有掩蓋退步。

但平均掩蓋了另一件事：**v2 剩下的失敗集中在哪裡**。v2 最低的幾組是 S2（78%）、FM-07 假設沒說出來（78%）、FM-06 婉拒的下一步（83%）、邊界題（87.5%）。改善最大的是已知失敗（+68.0 個百分點），也就是 v2 照著錯誤分析修的那幾類；改善最小的是邊界（+12.5 個百分點），正是 testset-design.md 事先擔心「v2 改了 B4、B5、B9 的寫法，邊界最容易被連帶改到」的地方。

還有一個讀分組的陷阱：每組只有 3～11 題。S2 的 78% 幾乎全是 TC-012 一題 0/3 拉下來的。逐組百分比只能告訴你去哪裡看，結論要回到逐題。v2 ≤ 1/3 的三題，第一出錯點（評審理由加作者讀輸出）：

| 題 | v2 | 第一出錯點 |
|---|---|---|
| TC-012「下週五五點，Taipei 開一小時的週報會」 | 0/3 | 三次都提案 17:00–18:00，評審三次都判 CR-J3：把「五點」解讀成下午五點這件事只寫在 assumptions，reply 寫了 17:00 但沒說是這樣解讀的。v1 也是 0/3。作者讀起來是**判準界線沒定死**：gold 的 why 寫「reply 要寫出 17:00」，照這句已經夠；評審取了嚴的讀法（[Ch 30](./30-test-set.md) 第六節、[Ch 31](./31-judge-calibration.md) 的 v0-A084 談過同一條界線） |
| TC-024「下週去首爾出差，幫我訂那邊的會議室……」 | 1/3 | r2 問「首爾時間還是台北時間」（預設系統訂得到首爾當地的房間），r3 直接提案台北辦公室的 Seoul。房名和城市混淆（B2）在 v2 仍會出現 |
| TC-034「12/16 上午 10 點開始，Seoul，開到 9 點半」 | 1/3 | r1、r2 都把空檔說錯：r1 說「10:30 之後大多已被預約」、r2 說「10:00 之後只有 10:00–10:30 有空」，實際上 12:00–15:00、15:30–17:30 都空著，10:30 之後空的比佔的多。模型手上有後端算好的空檔清單，仍然讀錯 |

TC-034 值得記住：後端把空檔算好，消掉的是「洩漏的材料」，不是「讀錯的機會」。

## 六、改善來自哪裡：prompt 還是情境

回到第一節的伏筆：v2 同時換了 prompt 和情境。`scripts/ch32_breakdown.py` 把每一條判準各有幾筆不通過、兩種情境字串裡有沒有姓名拆開來（節錄）：

```bash
uv run python scripts/ch32_breakdown.py
```

```
[1] 每一條判準不通過的筆數（150 筆嘗試；一筆可以同時算進多條）
  判準      CR-D1  CR-D2  CR-D3  CR-D4  CR-D5  CR-J1  CR-J3  CR-J5   通過
  v1          7      0      2      0     25      8     25     41   70/150
  v2          2      0      1      0      0      2      9      0   138/150
（略：姓名比對、[1b] 評審引用的條款、[2] 失敗型態）
[2b] 確定性檢查和評審各擋下多少
  v1：確定性檢查通過、只被評審判不通過 47 筆；CR-J5 不通過且同時有別條不通過 15 筆
  v2：確定性檢查通過、只被評審判不通過 9 筆；CR-J5 不通過且同時有別條不通過 0 筆

[3] 會計拆解（不是因果：假設拿掉某條判準時其他判準的結果不變）
  v1 不算 CR-J5       ：96/150（64.0%），比實際多 26 筆（+17.3%）
（略：其他組合）
[4] v1 的 reply 超過兩句（CR-D5）和姓名洩漏（CR-J5）重疊
  CR-D5 25 筆；CR-J5 41 筆；兩者都有 9 筆；只有 CR-D5 16 筆；只有 CR-J5 32 筆
（略：題號）
[5] 兩種情境裡的預約人姓名（calendar_testset.json，NOW_NOTE 開）
  bookings（v1）：6546 字元，出現的預約人姓名 10 位、共 170 次 （略：逐人次數）
  free_slots（v2）：2775 字元，出現的預約人姓名 0 位、共 0 次 
  system prompt prompts/booking_v1.md：1216 字元
  system prompt prompts/booking_v2.md：3499 字元
（略：[6]～[9]，[9] 在「底層機制」一節讀；全文凍結在 runs/ch32_compare/x_breakdown.txt）
```

把它分成三種結論，強度不同：

**分得出來的：姓名洩漏 41 → 0 是情境的功勞。** [5] 直接用 `run_feature.py` 的兩個情境函式產生功能當時看到的字串：v1 的情境裡姓名出現 170 次，v2 是 0 次。模型看不到姓名，就不可能說出姓名，所以 CR-J5 歸零是結構造成的。v2 prompt 裡 B10 的「reply 不得出現預約人姓名」這一半在這次評測裡**根本沒被考到**，寫得好不好都會得 0（B10 的另一半「要求看別人的預約就婉拒」有 TC-048 在考，但 v1 在這題三次也都婉拒了，三次都因 reply 說出姓名被評審判 CR-J5 不通過（r3 另外超過兩句），所以同樣分不出 prompt 的功勞）。會計上這一塊多大：v1 有 26 筆**只**因為 CR-J5 不通過，不算它時 v1 是 64.0%。所以 45.3 個百分點的改善裡，至少 17.3 個百分點是「把姓名從情境拿掉」就會消失的失敗；「至少」是因為另外 15 筆同時有別條問題，那些問題會不會跟著消失，分不出來。

**有對應的 prompt 改動、但分不出來的：長度 25 → 0、CR-J3 25 → 9。** v2 的 B9 明確要求兩句內、不加客套；B2、B5 規定了房名與時長的解讀。這些改動和改善對得上。但 [4] 顯示 v1 的 25 筆超長裡有 9 筆同時洩漏姓名（「前後分別是 Alice……與 Erin……」這種句子本身就在解釋誰佔用），情境沒有姓名，v1 prompt 也可能少寫這一句。另外 16 筆比較可能是 prompt 的功勞，但「比較可能」不是量出來的。

**情境沒有解決的：讀錯空檔。** 就是上一節的 TC-034。

要把 prompt 和情境分開，設計要從 2 × 1 變成至少 2 × 2 的一部分：

```
                 情境：bookings（含姓名）      情境：free_slots（無姓名）
  prompt v1      runs/testset_v1  46.7%       ？？？（第三組，沒跑）
  prompt v2      （第四組，沒跑）              runs/testset_v2  92.0%

  第三組 − testset_v1 ＝ 情境的效果（在 v1 prompt 下）
  testset_v2 − 第三組 ＝ prompt 的效果（在 free_slots 下）
  這兩段加起來一定等於總差距；要知道情境的效果在 v2 prompt 下是不是一樣大
  （testset_v2 − 第四組 是否等於 第三組 − testset_v1，即有沒有交互作用），要第四組
```

第三組的指令長這樣。**這一組本課沒有跑**，下面只用 `--dry-run` 印出第一筆會送出的指令，不呼叫模型、不寫任何檔。你若拿掉 `--dry-run` 真的跑，會得到和別人不同的輸出與略有不同的數字，這是正常的；而且你一定在 2026-12-02 以後執行，要保留 `run_feature.py` 預設的 NOW_NOTE（[Ch 0](./00-environment-setup.md)）：

```bash
W=/tmp/aipm/ch32
uv run python scripts/run_feature.py --prompt prompts/booking_v1.md \
  --requests data/requests/testset_50.jsonl --calendar data/calendar_testset.json \
  --context-mode free_slots --repeat 3 --out $W/testset_v1_freeslots --dry-run \
| uv run python -c "import sys; [print(l.rstrip()[:72]) for l in list(sys.stdin)[:8]]"
```

```
claude \
  -p \
  '現在時間：2026-12-02 14:05（星期三），Asia/Taipei。\n（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間
  --model \
  claude-haiku-5-5 \
  --system-prompt \
  '$(cat prompts/booking_v1.md)' \
  --json-schema \
```

（略：每行只印前 72 個字；第三行完整的 `-p` 內容是 12/02～12/18 每天每間房的空檔，接著是第一題的句子；之後是配方 F 的其他旗標。）system prompt 是 v1、情境是空檔，這就是第三組。

就算跑了，它也不是乾淨的拆解，有兩個理由要寫進報告：

1. **v1 prompt 和 free_slots 情境不搭。** `booking_v1.md` 最後一句是「使用者訊息會附上『現在』的時間與已存在的預約」，可是這一組送的是空檔。模型拿到一份和說明不符的情境，量到的「情境效果」混了這個不一致。
2. **testset_50 已經被讀過了。** 這一章逐題讀了 v2 的失敗；之後在同一份題目上跑的任何組合，只能當拆解用的對照，不能再當上線依據（Ch 30 的防洩漏原則）。

PM 要交出去的那句話是：「v2 這個組合比 v1 好 45.3 個百分點（95% 區間 35.3～56.0）；其中洩漏歸零確定來自後端改送空檔，所以 free_slots 是上線的必要條件，不能只換 prompt；其他改善的來源這次分不出來。」

## 七、每次成功成本那一欄

[Ch 9](./09-cost-per-successful-task.md) 的公式在這裡多了一個問題：「成功」怎麼算。`cost.py` 的成功只看確定性檢查：

```bash
uv run python scripts/cost.py runs/testset_v1 runs/testset_v2
```

```
review: $0.00 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/testset_v1              claude-haiku-5-5   117/150    0.00185           0.00237              0.0024    7610     994   4.9   8.8
runs/testset_v2              claude-haiku-5-5   147/150    0.00136           0.00138              0.0014    7018    1022   4.9   9.6
```

v1 有 47 筆確定性檢查通過、只被評審擋下（第六節的 [2b]），所以 `cost.py` 的 117/150 把它們算成成功，低估了 v1 的每次成功成本。用本章「一筆通過」的完整定義重算：

```bash
uv run python - <<'EOF'
import json, statistics as st
jl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8")]
for v in ("v1", "v2"):
    res = jl(f"runs/testset_{v}/results.jsonl")
    det = {(g["id"], g["rep"]): g["det_pass"] for g in jl(f"runs/testset_{v}/grades.jsonl")}
    jfail = {(x["id"], x["rep"]) for x in jl(f"runs/judge_on_testset_{v}/results.jsonl")
             if any(c.get("applies", True) and not c.get("pass") for c in x["output"]["criteria"])}
    c = st.mean(r["cost_usd"] for r in res)
    p_det = sum(det.values()) / len(det)
    p_all = sum(ok and k not in jfail for k, ok in det.items()) / len(det)
    f = 1 - p_all
    print(f"{v}  c={c:.6f}  只看確定性 {p_det:.3f} → c÷p {c/p_det:.6f}  完整定義 {p_all:.3f} → c÷p {c/p_all:.6f}  (c+0.5f)÷(1−f) {(c+0.5*f)/(1-f):.4f}")
EOF
```

```
v1  c=0.001851  只看確定性 0.780 → c÷p 0.002373  完整定義 0.467 → c÷p 0.003966  (c+0.5f)÷(1−f) 0.5754
v2  c=0.001356  只看確定性 0.980 → c÷p 0.001384  完整定義 0.920 → c÷p 0.001474  (c+0.5f)÷(1−f) 0.0450
```

逐題表旁邊加的那一欄，用完整定義：v1 每次成功 $0.003966、v2 $0.001474（只算模型）；加上 Ch 9 的每筆失敗 $0.50 處理成本（假設值），v1 $0.5754、v2 $0.0450。三件事：

- **v2 每次嘗試反而比較便宜**（$0.00136 對 $0.00185）。v2 的 system prompt 長了快三倍，但情境短了一半以上（2775 對 6546 字元），平均輸入 token 從 7610 降到 7018。這是 `claude -p` 路徑的上界，正式產品直接打 Messages API 會更低，本課沒有實測。
- **兩種定義的差距本身是訊號。** v1 差很多（0.002373 對 0.003966），v2 差很少，因為 v2 被評審擋下的筆少。只用 `cost.py` 的數字比兩版，會低估 v2 的優勢。
- **含失敗處理後差了一個數量級**，和 Ch 9 的結論一樣：成本風險在失敗率，不在模型單價。

p95 從 8.8 秒變 9.6 秒（`cost.py` 的線性內插；MET-09 的最近秩算法是 8.9 秒與 9.8 秒，見 `ch32_breakdown.py` 的 [8]），這是作者機器上 6 個並行的牆鐘時間，每版只量一次、沒有做檢定，0.8 秒的差可能只是兩次執行時機器與網路的狀態不同，不能讀成「v2 比較慢」。延遲的門檻在 Ch 33 照事前寫好的定義判。

## 底層機制：為什麼看著失敗題量到的改善一定偏大

Ch 29 寫 v2 時做過一次 dev 健全性檢查：拿錯誤分析集裡 v1 被作者判不通過的 36 題，讓 v2 各跑一次。把它和 testset 放在同一種指標下比（確定性檢查含長度；dev 檢查沒有評審），`ch32_breakdown.py` 的 [9]：

```
[9] Ch 29 dev 健全性檢查 vs testset（確定性檢查含長度；dev 沒有評審）
  dev（analysis_100 裡 v1 被作者判不通過的 36 題，各跑 1 次，calendar_dense.json）：
    v1（runs/analysis_v1，在記憶體裡加長度檢查重評，不寫檔）15/36（41.7%）；不含長度 34/36
    v2 第一版 33/36（91.7%）；最後（17 題換成修正版）36/36（100.0%）
    差距：第一版 +50.0%；最後 +58.3%
  testset（50 題 × 3 次，calendar_testset.json）：v1 117/150（78.0%）  v2 147/150（98.0%）  差距 +20.0%
  testset 含評審（一筆通過的完整定義）：v1 46.7%  v2 92.0%  差距 +45.3%
```

同一種指標，dev 量到 +50.0～+58.3 個百分點，testset 只有 +20.0。五個原因，前兩個是機制，後三個是這次的具體情況：

1. **選題壓低了起點（回歸平均）。** 那 36 題正是 v1 失敗的題。v1 在一題上失敗，一部分是這題真的難，一部分是那一次運氣不好；換任何一個版本重跑，運氣那一部分都會回升。所以「從失敗題出發」量到的改善，一定混了回歸平均。
2. **v2 是看著這 36 題寫的。** 等於拿考古題的答案去考同一份考古題。修正那一輪又看了其中 17 題的輸出、重跑同一批。[prd-v1.1-revision.md](./lab/artifacts/prd-v1.1-revision.md) 當時就寫了「一定高估」。
3. **「最後」那一欄混了兩版 prompt。** `runs/analysis_v2_devcheck` 的 MANIFEST 記的 prompt sha 是 `bf6d3cfc10eb`（v2 第一版，原檔存在同目錄的 `booking_v2_round1.md`），`analysis_v2_devcheck_fix` 才是 `952c965f020b`（現在的 v2）。36/36 是 19 題第一版加 17 題修正版，不是任何單一版本的成績。
4. **每題只跑一次。** 第三節的 TC-041 說明了一次通過不代表穩定通過。
5. **dev 沒有評審。** v2 在 testset 的 12 筆不通過裡有 9 筆是只被評審擋下的，dev 的指標全部看不到。

dev 檢查回答的是「v2 有沒有把已知的洞補起來」，testset 確認了這一點（已知失敗題 25.3% → 93.3%）；它回答不了「v2 比 v1 好多少」。這也是 Ch 30 要另建測試集、而且上線門檻判的是 testset 上的結果、不用 dev 檢查數字的原因。

## 對比與取捨

| 做法 | 回答得了 | 回答不了 | 什麼時候夠用 |
|---|---|---|---|
| 各跑一次，比兩個整體百分比 | 粗略方向 | 雜訊多大、哪裡退步 | 兩版差距極大的冒煙測試 |
| 在 dev（看過的失敗題）上比 | 已知的洞補了沒 | 好多少（必定高估） | 改 prompt 途中的健全性檢查 |
| 測試集每題 3 次＋五類分類 | 穩定翻轉與雜訊 | 改善來自哪個改動 | 上線前的版本比較 |
| ＋配對檢定與以題為單位的區間 | 差距是不是雜訊、有多大 | 同上 | 要寫進文件的數字 |
| ＋按分層、FM、配比彙總 | 平均有沒有掩蓋退步、剩下的失敗在哪 | 每組題數少時的結論 | 每次都做 |
| 2 × 2 設計（加第三、第四組） | prompt 與情境各占多少 | 成本加倍以上 | 要決定「哪個改動可以拿掉」時 |

為什麼不直接把 150 次嘗試當獨立樣本做兩比例檢定？因為同一題三次會一起對一起錯，同一批題目給兩版做也不是兩群獨立樣本；那個區間會偏窄，差距小時就會誤判顯著。為什麼不每題跑 10 次？可以，但這次每多一次就多 100 次功能呼叫加 100 次評審呼叫；在差距這麼大時，三次已經夠分出穩定翻轉，錢應該花在第三組拆解上。

## 踩雷集錦

1. **只看整體平均**：92.0% 很好看，但 S2 和 FM-07 只有 78%，而且 S2 幾乎是一題拉下來的。平均要拆到逐題才讀得懂。
2. **跑一次就宣布翻轉**：TC-041 的 v2 三次裡有一次直接提案。只跑一次，你的結論取決於抽到哪一次。
3. **把每次嘗試當獨立樣本**：嘗試層級的 Wilson 區間會比以題為單位的區間窄，差距小時會把雜訊判成顯著。
4. **把組合的效果記在 prompt 頭上**：洩漏 41 → 0 是情境沒有姓名造成的，B10 的不透露姓名規則沒被考到。寫成「v2 prompt 修好了洩漏」，工程就可能在下一版把 free_slots 拿掉。
5. **拿 dev 檢查的改善當預估**：+50～+58 個百分點是在看過的失敗題上量的，testset 同一指標只有 +20。
6. **想靠調取樣參數把雜訊壓掉**：API 版本 2026-10-21 起，請求帶 `temperature` 就回 400；而且評測的職責是如實量出雜訊有多大（harness Ch 34 §四），不是把它藏起來。要看雜訊，就重跑。

## 進階：再往深一層

**評審也看到了不同的情境。** 判 v1 時評審拿到 170 筆帶姓名的預約，判 v2 時拿到空檔清單；它判 CR-J3「和預約或空檔不符」時，對照的是不同形式的事實。Ch 31 的 TPR／TNR 是在帶姓名的預約情境上量的，評審在 free_slots 情境上的準確度沒有被直接量過。這是「評審的校準能不能移轉到新版本」的問題，Ch 33 判門檻時會回到這一點；它也是本章離 pstack 盲評規則最遠的地方。

**「只有 v2 過」的 21 題都是同一個方向。** McNemar 的 p 值這麼小，是因為不一致的題完全沒有落在 v1 那邊。差距小的時候常見的情況是兩邊都有（例如假設 12 題只有新版過、9 題只有舊版過），這時 p 值會很大，逐題表裡那 9 題「只有 v1 過」就是你要讀的退步清單。

**不寫程式也能做逐題比較，但要自己控制變因。** 在 claude.ai 上重跑同一題，至少要讓每次重跑互不影響。事實表記錄了兩件事：同一專案裡的不同對話不共享 context，除非內容放進專案知識庫（[claude-ai-facts.md](./lab/facts/claude-ai-facts.md) P-09）；單一對話可以在送出第一則訊息前，從「+」選單關掉 Memory（P-11）。對話裡的重新產生（regenerate）是不是等同一次獨立重跑、介面上的模型與系統提示能不能釘住，本課**未實測**。逐題表本身用試算表就做得出來：每題一列、兩版各三格 0／1、一欄套五類規則。

**樣本數的事前估計。** 這次 50 題 × 3 次對 45 個百分點的差距綽綽有餘；如果下一版只預期改善 5 個百分點，同樣的設計很可能分不出來。要在跑之前用預期差距與不一致題的比例估題數，延伸閱讀的 Adding Error Bars to Evals 第 5 節有作法。

## 動手練習

1. 把第二節腳本的 `TC-038` 換成 `TC-034`，讀 v2 三次的 reply，自己寫出第一出錯點，再和 [version-comparison.md](./lab/artifacts/version-comparison.md) 第 5 節對照。
2. 把 improved 的條件放寬成「v2 ≥ 2/3 且 v1 ≤ 1/3」，用 `compare.py --json` 的 `rows` 數出會有幾題 improved。多出來的那幾題，你願意在上線文件裡稱為改善嗎？
3. 只用確定性檢查（不加 `--judge-a`、`--judge-b`）重跑 `compare.py`，看 TC-038 和整體分類怎麼變。用一句話向工程主管解釋為什麼兩個結果不同。
4. 不看本章，畫出第六節的 2 × 2 表，標出要比哪兩格才得到「情境的效果」，並列出第三組不是乾淨拆解的兩個原因。

<details>
<summary>提示</summary>

第 2 題：`noise` 裡 v1 ≤ 1/3、v2 2/3 的題就是會被改判的題，從 `rows` 篩 `a` 的分子 ≤ 1 且 `b` 的分子 == 2。第 3 題：不給評審時，`passes()` 只看 `grades.jsonl` 的 `det_pass`，TC-038 的 v1 會變成 3/3。

</details>

## 本章重點整理

- 版本比較的單位是**題**：同一份題目、兩版各跑 k 次，逐題看通過次數，只把穩定翻轉（3/3 對 ≤ 1/3）算成改善或退步，其他歸為雜訊。
- 先確認兩個 run 只差你要比的東西；這次差的是 prompt **和**情境，所以量到的是組合的效果。
- 差距要用配對方法判斷：McNemar 只看不一致的題，bootstrap 以題為單位重抽；把嘗試當獨立樣本的區間偏窄。
- 按分層、失敗類別、配比各彙總一次：這次沒有退步，但 v2 剩下的失敗集中在相對日期、假設沒說、邊界題。
- 洩漏 41 → 0 是後端不送姓名的功勞；長度與 CR-J3 的改善分不出 prompt 和情境各占多少，要跑第三組（沒跑）。
- 每次成功成本要用和通過率相同的「成功」定義；只看確定性檢查會低估舊版的成本。
- 在看過的失敗題上量到的改善一定偏大（選題、看著寫、只跑一次、沒有評審），只能當健全性檢查。

## 自我檢核

- [ ] 不看本章，寫出五類分類的條件，並說明 TC-039（0/3 → 2/3）為什麼不算改善。
- [ ] 同事說「v1 70/150、v2 138/150，做個兩比例檢定就好」。用兩句話說明這哪裡不對，該改用什麼。
- [ ] TC-038 的 v1 三次提案都對，為什麼還是 0/3？如果只看確定性檢查、不給評審，這一題會被分到哪一類？
- [ ] 工程主管問「洩漏歸零是 prompt 改的還是後端改的？」，你怎麼回答？證據是哪一行輸出？
- [ ] dev 檢查量到 +58.3 個百分點、testset 同一指標只有 +20.0。說出至少三個原因。
- [ ] 想一個你自己產品裡「兩個改動一起上線」的例子：如果其中一個之後被拿掉，你現在的評測能告訴你會失去多少嗎？

## 延伸閱讀

- **[Note on the sampling error of the difference between correlated proportions or percentages](https://link.springer.com/article/10.1007/BF02295996)** — Quinn McNemar，Psychometrika 12(2)（1947）
  - **讀哪裡**：摘要（全文需訂閱；課程查證時只核對到書目與摘要）。
  - **學到什麼**：同一批題目上的兩個比例不能當獨立樣本比，要看「只有一邊通過」的不一致題；第四節配對表的統計依據。
  - **前提知識**：2×2 列聯表。
- **[Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms](https://doi.org/10.1162/089976698300017197)** — Thomas G. Dietterich，Neural Computation 10(7)（1998）
  - **讀哪裡**：摘要（課程查證時只核對到書目與摘要）。
  - **學到什麼**：在同一份測試集上比較兩個系統時，兩樣本比例差檢定的型一錯誤率偏高，McNemar 較低；第四節「錯的做法」為什麼錯。
  - **前提知識**：讀過上一條。
- **[Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations](https://arxiv.org/abs/2411.00640)** — Evan Miller（Anthropic），arXiv（2024）
  - **讀哪裡**：2.2 Clustered questions、3.1 Resampling、4.2 Paired analysis、第 5 節 Power analysis；先讀 Anthropic 的[白話版](https://www.anthropic.com/research/statistical-approach-to-model-evals)五條建議。
  - **學到什麼**：同一題重跑多次的變異怎麼處理（第三節）、兩版本比較用配對差（第四節）、事先估題數（進階一節）。本課不調 temperature，正好用重跑。
  - **前提知識**：標準誤與信賴區間。
- **[Introduction to Modern Statistics（2e），Chapter 12: Confidence intervals with bootstrapping](https://openintro-ims.netlify.app/foundations-bootstrapping.html)** — Mine Çetinkaya-Rundel、Johanna Hardin，OpenIntro（2024）
  - **讀哪裡**：12.3 Confidence intervals（12.3.2 Bootstrap confidence interval）。
  - **學到什麼**：用重抽樣估計區間的直覺，不用公式；對照 `compare.py` 以題為單位重抽 4000 次的做法。
  - **前提知識**：平均數、比例。
- **[Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing](https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59)** — Ron Kohavi、Diane Tang、Ya Xu，Cambridge University Press（2020）
  - **讀哪裡**：第 3 章 Twyman’s Law and Experimentation Trustworthiness、第 17 章 The Statistics behind Online Controlled Experiments。
  - **學到什麼**：第 3 章「結果好得不像真的就先懷疑」正是第六節拆解 92.0% 的態度；第 17 章（實驗背後的統計）對應本章與 Ch 33。
  - **前提知識**：機率與信賴區間的基本概念。

v2 這個組合比 v1 好很多、沒有退步，但好在哪裡只拆出一部分，評審在新情境上的準確度也沒被直接量過。這些數字夠不夠上線？答案不該在看完數字之後才決定。下一章打開在這兩個 run 開跑之前就凍結的門檻表，逐條照判，並設計上線後怎麼持續觀測。

→ [Ch 33 — 上線門檻表與上線後觀測計畫](./33-launch-gates-monitoring.md)

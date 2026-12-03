# Ch 14 — 需求優先排序：RICE、MoSCoW、Kano 與它們的盲點

> **目標**：把 Ch 13 選定的方案拆成十條需求，讓 Claude 準備 RICE 的輸入、PM 用腳本算分數；用 MoSCoW 劃出第一版範圍並寫下每條排除的理由；把 Kano 分類標成待驗證的推測；看懂三個框架各在哪裡騙人，以及 AI 功能特有、RICE 抓不到的排序因子（評測成本、錯誤代價、每次成功成本）。

> **環境**：macOS 26（Apple Silicon），uv 0.13.1，Python 3.12.15，sqlite3 3.51.0。本章**沒有新的模型呼叫**：Claude 的草稿來自凍結的 `runs/ch14_prioritization`（2026-12-03，Claude Code 2.1.333，配方 P，`claude-opus-5-5`）。Reach 從合成的 `data/events.db` 查出來。指令都在 `ai/ai_pm/lab/` 底下執行，會產生新檔的都寫到 `W=/tmp/aipm/ch14`；你跑出來的數字應該和本章逐位相同。

## 為什麼需要這個？

[Ch 13](./13-three-solutions.md) 選了 OPT-B「一句話訂會議室」，並從 OPT-A 嫁接了兩樣東西：提案卡上的設備標示與雙時區顯示。下一週，三個人會來找 PM：

- 工程主管：「第一版到底做哪些？要排幾週？」
- 業務：「有兩家客戶一直在問固定會議能不能設定每週重複、或一次把一整年都訂起來（FB-15、FB-29），這個什麼時候做？」
- 設計：「提案卡上要放幾欄？雙時區是一定要的嗎？」

一頁需求（[Ch 6](./06-starter-card-one-pager.md)）列了五條主要需求，但沒有先後、沒有成本、也沒有寫「這一版不做什麼」的理由。PM 這一步要交出的是一份**排序**：每條需求為什麼排在這裡、第一版的範圍劃在哪、被排除的寫明為什麼、這個範圍要多少時間。

常見的做法是挑一個框架填表：RICE 算分、MoSCoW 標四類、Kano 歸類。問題是每個框架都會在某個地方騙你，而且 AI 功能多了幾個它們都沒設計進去的因子。這一章交出兩份檔案：[prioritization.csv](./lab/artifacts/prioritization.csv)（十條需求、RICE 的輸入與每一格的理由、MoSCoW、Kano）與 [prioritization.md](./lab/artifacts/prioritization.md)（分數表、第一版範圍、Kano 假設、三個框架的盲點，以及一個時程前提：**這一版至少 31.7 人週**）。

## 先建立直覺：搬家時決定帶哪些行李

搬家時，卡車只有一台，你會把東西分成四堆：**必帶**（證件、藥、筆電，少了它搬過去也住不下去）、**想帶**（好睡的枕頭，少了會不舒服但活得下去）、**可以不帶**（第二套餐具，有空位才放）、**這次不帶**（鋼琴，等新家量好尺寸再說）。這就是 MoSCoW。

在同一堆裡，你會想先裝哪件：用得多、重要、確定會用到、又不佔空間的先裝。這是 RICE 的直覺。牙刷沒帶會抓狂，帶了沒人稱讚；朋友送的新咖啡機沒人期待，帶了是驚喜。這是 Kano。

```
  搬家                                     第一版（OPT-B）
  ┌─────────────────────────────────┐      ┌──────────────────────────────────────────┐
  │ 卡車容量（固定）                  │      │ 時間範圍：這一版排多少人週                  │
  │ 必帶：證件、藥、筆電               │      │ Must：少了它不能上線或會違反護欄             │
  │ 想帶：好睡的枕頭                   │ ──▶  │ Should：重要，少了仍能上線                  │
  │ 可以不帶：第二套餐具               │      │ Could：有餘力才做                          │
  │ 這次不帶：鋼琴                     │      │ Won't（這一版）：寫明理由與何時再談           │
  └─────────────────────────────────┘      └──────────────────────────────────────────┘
  一件行李值不值得先裝：多常用 × 多重要 × 多確定 ÷ 佔多少空間   ≈  RICE
  牙刷（沒帶會抓狂、帶了沒感覺）／咖啡機（沒期待、帶了驚喜）     ≈  Kano 的必要／魅力
```

這個類比教得最準的一點：**必帶的東西把卡車塞滿九成時，把護照改標成「想帶」不會讓它變得可以不帶**。要嘛換大一點的車，要嘛真的少帶。這一章最重要的發現就是這件事。

類比在三個地方失準：

1. 箱子的體積量得到，**人週是猜的**。本章所有的 Effort 都是假設，沒有工程估算。
2. 行李彼此很少有依賴，需求有：雙時區顯示（REQ-05）建立在時區換算（REQ-04）上，換算錯了，顯示兩欄只是把錯的時間顯示兩次。
3. 「確定會用到」在行李上靠經驗；AI 需求的 Confidence 有一部分是在說**評測集太小**，不是需求本身不確定。PoC 每層只有 1～2 題，給不出高把握。

> 這一節的機制在 [ai_bdd Ch 18](../ai_bdd/18-clarify-skill.md) 的「clarify-interview：我們自己的訪談 skill」已經講過一部分：它的 Ranking 規則用 impact × uncertainty 各 1–3 分替待釐清問題排序、寫明平手規則，並提醒序數分數不是量測值。[ai_bdd Ch 16](../ai_bdd/16-tasks-binder.md) 的「一、起點，以及原版 tasks 看得到什麼」講了 MVP 優先：先交出能獨立驗收的故事，不照層切。這裡只補 AI 功能／PM 角度缺的那一塊：**排的是需求**，用 RICE、MoSCoW、Kano 三個框架，Reach 從事件資料查、Effort 把建評測集算進去，並看出三個框架各自騙人的地方。

ai_bdd 排的是「先問哪個問題」與「先實作哪個故事」，兩者都假設範圍已經定了。本章處理的是更前面的一步：範圍本身怎麼定，以及被排除的東西要留下什麼紀錄。

## 一、先拆需求，再分工：誰定什麼

排序的單位是**需求**，不是方案。OPT-B 是一個方案，裡面有十件可以分開做、分開驗的事。拆需求這一步交給 Claude，但遊戲規則由 PM 先定好。凍結的 prompt 在 `runs/ch14_prioritization/prompt.md`，關鍵的幾條（節錄）：

```
2. RICE 的輸入（**不要算 RICE 分數**，PM 會用腳本從你的表算）：
   - Reach：從 rice_reach.csv 挑一個分群，寫分群名稱；理由一句話。
   - Impact：只能用 0.25、0.5、1、2、3（極小、小、中、大、極大），理由寫出它作用在哪個阻礙或哪個指標。
   - Confidence：只能用 100%、80%、50%；依據是洞察卡的信心，和這條需求有沒有在 poc_v0 試跑過（哪一層、幾題過）。
   - Effort：人週，拆成「開發」與「建評測集」兩欄（……不需要模型的需求寫 0），全部標假設。
3. MoSCoW：……Must 的判準是「少了它，第一版不能上線或會違反護欄」；每條沒進 Must 的都要寫排除或降級的理由。
4. Kano：……這裡沒有問卷，所以每一條都要寫你的推測依據，並標「推測，未經問卷」。
```

（略：輸入檔清單、CSV 欄位、輸出格式，見原檔。）

指令照實保留在 `runs/ch14_prioritization/MANIFEST.json`：配方 P，`--max-turns 12`，`--tools "Read,Write,Edit,Bash,Skill"`。這次呼叫在 2026-12-03 稍早，還沒有加 `--permission-mode acceptEdits`，所以 prompt 要 Claude 只讀檔、把整份草稿寫在回覆裡，由人存檔（[Ch 0](./00-environment-setup.md) 說明了 `-p` 模式下寫檔為什麼會被拒，實驗紀錄在 KEY_NUMBERS §E 的 `runs/ch00_permissions`）。MANIFEST 記錄這次跑了 8 輪，等值成本 $0.76（依官方價目換算，以 2026-11 官方價目為準）。

分工整理自 [prioritization-review.md](./lab/artifacts/prioritization-review.md)：

| 項目 | 誰定的 |
|---|---|
| 需求數 8–10、至少一兩條該排除；Impact 與 Confidence 的允許值；Effort 拆成開發與建評測集；Kano 要標推測 | PM 在 prompt 裡給定 |
| Reach 的分群與每週數字 | PM 先寫好 `sql/rice_reach.sql`、跑出結果，當作輸入 |
| 拆出哪十條、每條的 RICE 輸入、MoSCoW、Kano 與理由 | Claude 提出，PM 改了其中幾條（第六節逐欄比對） |
| RICE 分數 | 兩邊都不手算，由 `scripts/rice.py` 算 |

「PM」在這門課裡是作者（寫這門課的 Claude）扮演的，不是真人 PM。定案的十條需求：

| 需求 | 一句話 | 來源 |
|---|---|---|
| REQ-01 | 打一句話，系統回一張單筆預約的提案卡 | OPT-B 核心 |
| REQ-02 | 按「確認」才成立；按「修改」進入已帶好內容的表單 | 產品規則；起點卡 G2 |
| REQ-03 | 沒通過確定性檢查的提案不出現（衝突、辦公時間、4 小時、容量與設備、時區重算） | R1–R3、P1、B3、B4 |
| REQ-04 | 對方時區講的時間照對方時區解讀、換算成台北時間，回覆寫出換算 | B1 |
| REQ-05 | 提案卡用兩欄列出台北時間與對方時間 | OPT-A 嫁接 |
| REQ-06 | 分清房名與城市（Tokyo 房間對東京時間），分不出來就追問 | B2 |
| REQ-07 | 缺日期或時間只追問一個問題；做不到的婉拒、說明怎麼做 | B5–B8 |
| REQ-08 | 提案卡列出這間房的容量與全部設備 | OPT-A 嫁接 |
| REQ-09 | 不可行時提最接近的替代：同房換時段或同時段換房 | B4 |
| REQ-10 | 用一句話建立週期性預約 | TH-06（使用者要求） |

`source` 欄是 PM 定案時加的：每條需求都要對得回行為規則、產品規則、嫁接或使用者要求。「來源」裡的 B1–B9 是行為規則（[Ch 16](./16-ai-prd.md) 的 PRD 會定義，先當名字讀），R1–R3 與 P1 是 [Ch 2](./02-case-and-data.md) 的產品規則。Ch 16 寫 PRD 時，用這一欄把每條 REQ 對回它要落實的規則。

## 二、Reach：從事件資料查，不要抄

RICE 的四個輸入裡，Reach 是唯一能從資料查出來的。我們的單位是**每週預約筆數**，因為一句話功能作用在「一筆預約」上（使用者數另有 `sql/reach_segments.sql`）。查詢寫在 `sql/rice_reach.sql`，每個分群的定義在檔頭註解：

```bash
sqlite3 -header -column data/events.db < sql/rice_reach.sql
```

```
segment            bookings  weeks  per_week
-----------------  --------  -----  --------
all                6293      13.0   484.1
mobile             1556      13.0   119.7
remote_tz          1431      13.0   110.1
equip_filter       1965      13.0   151.2
city_named         1849      13.0   142.2
city_named_remote  598       13.0   46.0
rebooked           319       13.0   24.5
```

`data/events.db` 全部是**合成**資料：36 家租戶的預約與事件由 `scripts/gen_events.py` 用固定 seed 產生，不來自任何真實系統（見 [data/README.md](./lab/data/README.md)）。基準期 2026-09-01～11-30 共 91 天，週數由查詢自己算（13.0），不手填。

讀這張表要記住三件事：

- **它是上限**。484.1 是「每一筆預約都改走一句話」的情況，剛上線只會有一部分。所有需求按同一個比例高估時，排名不受影響；只有部分需求用上限、部分用細分群時，排名就歪了。
- **分群的精細程度不一樣**。用 `all` 的需求一律拿到 484.1，用細分群的只有它的十分之一到三分之一。落差有一部分只是「有沒有找到更細的分群」。REQ-09（衝突時給替代）的衝突量沒有直接的分群（動手練習 3 會找代理），只好用 `all`；REQ-10 沒有週期性會議的分群，CSV 的 `reach_reason` 直接寫「這一列的 Reach 不可信」。
- **代理指標有方向**。`equip_filter` 是「建立預約的 session 用過設備篩選」，在意設備卻沒用篩選的人不在裡面，所以偏低，低估 REQ-08。

為什麼 Reach 不寫進 CSV、而是讓 `rice.py` 每次現場跑這支查詢？因為手抄的數字會和資料庫脫鉤：資料重新產生、查詢改了定義，CSV 裡的舊數字不會跟著變。CSV 只寫分群名稱。Claude 起草時看到的是同一支查詢的凍結輸出 `runs/ch14_prioritization/rice_reach.csv`，和上面逐列相同。

## 三、Impact、Confidence、Effort：每一格旁邊都有理由

Impact 只能用 0.25、0.5、1、2、3，Confidence 只能用 100%、80%、50%，這兩組刻度是 prompt 規定的，`rice.py` 也照同一組檢查。三級的 Confidence 在 prioritization.md 寫成判準：

- **100%**：效果由確定性規則直接保證，而且已有實跑佐證（只有 REQ-03：規則和 `grade.py` 的檢查同一套，PoC 已經實際攔到 P03）。
- **80%**：依據的洞察信心高，或效果大部分由確定性行為保證，涉及模型的部分在 `poc_v0` 對應的層試過也過了。
- **50%**：洞察信心中或低、沒有洞察支持、對應的層沒過或沒試，或題數太少，代表不了這條需求要處理的說法範圍。

REQ-03 的 100% 有一個前提要看清楚：`grade.py` 攔得到 P03，是因為 gold 寫了 `needs: ["video"]`；正式後端只拿得到模型輸出的欄位，schema 沒有「使用者要求的設備」，今天攔不下（[Ch 8](./08-text-poc.md) 的 T3）。所以 REQ-03 要做到 100%，還得先完成 [Ch 11](./11-feasibility-value.md) 條件 1 的那件事（schema 加設備與來源時區欄位、後端重驗）；定案只說明開發 1.5 → 2 人週是併進了時區重算（第六節），沒寫這 2 人週有沒有算進這件事。100% 是「做完這件事之後」的把握，不是現況；而且那些新欄位也是模型抽出來的，後端驗到的是模型自洽、不是模型對（Ch 11 的「條件 1 後來怎麼了」）。三級刻度裝不下這種保留，要寫進理由欄；定案 CSV 的 `confidence_reason` 沒寫，這是參考解答漏掉的一處。「不靠模型」本身不等於高信心：REQ-05、REQ-08 都不靠模型，信心看的是它們依據的洞察。Effort 是**開發＋建評測集**，評測集指的是讓這條需求能被測的題目與 gold。

每一格都有理由欄。看排最後的 REQ-06：

```bash
uv run python -c "
import csv
for r in csv.DictReader(open('artifacts/prioritization.csv', encoding='utf-8', newline='')):
    if r['id'] == 'REQ-06':
        for k in ('reach_segment', 'impact', 'impact_reason', 'confidence', 'confidence_reason', 'effort_build_pw', 'effort_eval_pw', 'moscow_reason'):
            print(f'{k}: {r[k]}')
"
```

```
reach_segment: city_named_remote
impact: 1
impact_reason: 作用在時區護欄與 MET-11：房名和城市同名的租戶重訂率 6.98%、其他租戶 4.28%；但這只是資料線索、沒有回饋支持，和跨時區的效果也還沒拆開
confidence: 0.5
confidence_reason: 沒有洞察卡支持（insights.md 的資料線索、待驗證假設）；poc_v0 的 S4 只有 1 題（1/1）
effort_build_pw: 0.5
effort_eval_pw: 1.5
moscow_reason: 這種誤讀 REQ-03 的重算抓不到：模型把「Tokyo 三點」當成 Tokyo 房間的台北三點時，程式不知道使用者指的是東京時間；Reach 雖小，錯一次就是訂錯時間
```

MET-11 是訂錯房重訂率（MET 編號 [Ch 18](./18-metrics-dictionary.md) 會定義，先當名字讀）。注意開發只要 0.5 人週，建評測集卻要 1.5：房名和城市的歧義有很多說法，要寫夠多題才知道模型分不分得清。這是 AI 需求常見的形狀：不靠模型的需求（REQ-02、03、05、08）評測都寫 0；靠模型的需求裡，REQ-04、06、07、09 都是測它比做它貴（例外是 REQ-01 的 3 對 2 與 Won't 的 REQ-10 的 3 對 1.5）。

現在讓腳本算分數：

```bash
uv run python scripts/rice.py artifacts/prioritization.csv
```

```
Reach 分群（sql/rice_reach.sql，基準期 13.0 週，預約筆數／週）：
（略：七個分群，和第二節的查詢結果相同）

| 排名 | 需求 | MoSCoW | Kano | Reach 分群 | Reach（筆／週） | Impact | Confidence | Effort（開發＋評測，人週） | RICE |
|---|---|---|---|---|---|---|---|---|---|
| 1 | REQ-03 | Must | 必要 | all | 484.1 | 1 | 100% | 2＋0＝2 | 242.1 |
| 2 | REQ-01 | Must | 魅力 | all | 484.1 | 2 | 80% | 3＋2＝5 | 154.9 |
| 3 | REQ-08 | Should | 一維 | equip_filter | 151.2 | 2 | 50% | 1＋0＝1 | 151.2 |
| 4 | REQ-02 | Must | 必要 | all | 484.1 | 0.5 | 80% | 1.5＋0＝1.5 | 129.1 |
| 5 | REQ-09 | Must | 魅力 | all | 484.1 | 1 | 50% | 1＋1.5＝2.5 | 96.8 |
| 6 | REQ-05 | Could | 一維 | remote_tz | 110.1 | 0.5 | 80% | 0.5＋0＝0.5 | 88.1 |
| 7 | REQ-04 | Must | 必要 | remote_tz | 110.1 | 2 | 80% | 1＋1.5＝2.5 | 70.5 |
| 8 | REQ-07 | Must | 無差異 | all | 484.1 | 1 | 50% | 1.5＋2＝3.5 | 69.2 |
| 9 | REQ-10 | Won't | 一維 | all | 484.1 | 0.5 | 50% | 3＋1.5＝4.5 | 26.9 |
| 10 | REQ-06 | Must | 必要 | city_named_remote | 46.0 | 1 | 50% | 0.5＋1.5＝2 | 11.5 |

工作量分配（人週，假設）：Must 19、Should 1、Could 0.5、Won't 4.5
這一版（不含 Won't）合計 20.5 人週；Must 占 92.7%（DSDM 建議不超過 60%）；Must 裡建評測集占 44.7%
要讓 Must 不超過 60%，這一版至少要排 31.7 人週
```

同一份輸出在 [KEY_NUMBERS](./lab/KEY_NUMBERS.md) §P。**RICE 排名和 MoSCoW 不一致的地方，就是要人判斷的地方**：

- **REQ-06 排最後，卻是 Must**。RICE 算的是平均效果，表達不了「少了它會違反護欄」：它守的錯，REQ-03 的確定性重算抓不到，錯一次就是訂錯時間。
- **REQ-05（Could）排在 REQ-04（Must）前面**。REQ-05 只要 0.5 人週，分母小就把分數撐高；但它依賴 REQ-04。RICE 一條一條算，看不到需求之間的依賴。
- **REQ-08（Should）排第 3**。便宜、Impact 大，是 Should 裡最該先做的，和 MoSCoW 一致。

## 四、MoSCoW：Must 占 92.7%，這才是要處理的發現

MoSCoW 要綁一個時間範圍才有意義。我們的範圍是「第一版上線到試點」（[Ch 27](./27-pilot-plan.md)）。定案的分類：

| MoSCoW | 需求 | 沒進 Must 的理由（摘要；全文在 CSV 的 `moscow_reason`） |
|---|---|---|
| Must | REQ-01、02、03、04、06、07、09 | — |
| Should | REQ-08 | 少了仍能上線，設備不符的護欄由 REQ-03 守；但它是使用者沒講設備時唯一的補救，約 1 人週 |
| Could | REQ-05 | 換算的正確性已由 REQ-03、REQ-04 守住，雙欄顯示是增量 |
| Won't（這一版） | REQ-10 | 一頁需求已列為不做；會碰 MET-10 護欄，等 PRB-02 的調查；遇到時由 REQ-07 婉拒 |

`rice.py` 的最後兩行才是這份排序最重要的輸出。把它拆開看：

```bash
uv run python scripts/rice.py artifacts/prioritization.csv --json | uv run python -c "
import json, sys
d = json.load(sys.stdin); s = d['summary']
must = [x for x in d['ranked'] if x['moscow'] == 'Must']
b = sum(x['effort_build_pw'] for x in must); e = sum(x['effort_eval_pw'] for x in must)
print(f\"Must {len(must)} 條：開發 {b:g}＋建評測集 {e:g}＝{b + e:g} 人週（評測占 {e / (b + e):.1%}）\")
print(f\"這一版 {s['effort_this_release_pw']:g} 人週，Must 占 {s['must_share']:.1%}\")
print(f\"Must ÷ 0.6 = {s['min_release_pw_for_must_le_60pct']:g} 人週；比這一版多 {s['min_release_pw_for_must_le_60pct'] - s['effort_this_release_pw']:.1f} 人週，全部是緩衝\")
"
```

```
Must 7 條：開發 10.5＋建評測集 8.5＝19 人週（評測占 44.7%）
這一版 20.5 人週，Must 占 92.7%
Must ÷ 0.6 = 31.7 人週；比這一版多 11.2 人週，全部是緩衝
```

MoSCoW 的維護組織 Agile Business Consortium（DSDM）建議 Must 的工作量通常不超過時間範圍的 60%。用意是留緩衝：估計是猜的，猜錯時可以砍 Should、Could 保住 Must。我們的 Should 加 Could 只有 1.5 人週，等於沒有緩衝，任何一條 Must 低估一週，整版就延期。

最省事的修法是把幾條 Must 改成 Should。我們真的試一次，看看會發生什麼（對照組寫到暫存目錄）：

```bash
W=/tmp/aipm/ch14; mkdir -p "$W"
uv run python - artifacts/prioritization.csv "$W/downgrade.csv" <<'EOF'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8", newline="")))
for r in rows:
    if r["id"] in ("REQ-04", "REQ-06", "REQ-09"):
        r["moscow"] = "Should"
with open(sys.argv[2], "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
print("降級：REQ-04、REQ-06、REQ-09 → Should")
EOF
uv run python scripts/rice.py "$W/downgrade.csv" | tail -3
```

```
降級：REQ-04、REQ-06、REQ-09 → Should
工作量分配（人週，假設）：Must 12、Should 8、Could 0.5、Won't 4.5
這一版（不含 Won't）合計 20.5 人週；Must 占 58.5%（DSDM 建議不超過 60%）；Must 裡建評測集占 33.3%
要讓 Must 不超過 60%，這一版至少要排 20 人週
```

比例「合格」了，這一版的總工作量還是 20.5 人週，一週都沒少。REQ-04 守的是「時區換算錯誤 = 0」，REQ-06 守的錯 REQ-03 抓不到，REQ-09 是一頁需求主要需求 2 寫明要做的。它們改標成 Should，上線前還是得做：真的砍掉 REQ-04、REQ-06，就違反起點卡的護欄；砍掉 REQ-09，就推翻已定案的一頁需求，所有衝突都退回表單。**降級湊比例只是改標籤，緩衝一樣是零**，就像把護照改標「想帶」。

參考解答在兩條路之間選了第二條：

1. 把 Must 降級湊比例：上面剛試過，只是改標籤。
2. **照 Must 的工作量排時間範圍**：這一版至少排 31.7 人週，多出來的 11.2 人週當緩衝。

取捨要講清楚：選第 2 條的代價是**第一版晚上線**。工程主管第一個問題的答案，從 20.5 人週變成至少 31.7 人週（人週全是假設）。換來的是：估計錯的時候有地方吸收，不必在上線前一週臨時砍掉一條守護欄的需求。這個數字在 prioritization.md 寫成時程前提，[Ch 16](./16-ai-prd.md) 的 PRD 照抄、[Ch 26](./26-business-proposal.md) 的一頁商業提案用它編人力預算；工程估過人週之後重跑 `rice.py`，比例和最低人週會跟著更新。

**Won't 也要有證據。** REQ-10 不只是「一頁需求說不做」，還有資料上的理由：

```bash
sqlite3 -header -column data/events.db < sql/ghost_by_lead_time.sql
```

```
lead_time        live_bookings  ghosts  ghost_pct
---------------  -------------  ------  ---------
0 當天           1772           128     7.2
1 前一天         1378           210     15.2
2 提前 2–6 天    1767           390     22.1
3 提前 7 天以上  667            215     32.2
```

週期性預約會把預約推到「提前 7 天以上」這一區，幽靈預約率 32.2%，而 MET-10 幽靈預約率是「不得上升」的護欄（基準 16.9%，KEY_NUMBERS §B）。提前天數和幽靈率是相關、不是已證實的因果（[Ch 12](./12-insights-problem-statement.md) 的 INS-06 已經把這個 32.2% 寫成「張力，不是佐證」；幽靈預約是另案的 PRB-02），所以寫的是「這一版不做，等調查」，不是「永遠不做」。業務的問題有了答案，答案裡有日期條件。

## 五、Kano：沒有問卷，就是推測

Kano 模型（狩野紀昭等人 1984 年的論文）把功能分成必要、一維、魅力、無差異等類。分類本來要靠問卷：每個功能成對問「有這個功能你覺得如何」與「沒有這個功能你覺得如何」，依兩題答案的組合歸類。**我們沒有問卷**，所以 CSV 每一格的 `kano_reason` 都以「推測，未經問卷」開頭。先檢查有沒有漏標，再看分布：

```bash
uv run python -c "
import csv
from collections import Counter
rows = list(csv.DictReader(open('artifacts/prioritization.csv', encoding='utf-8', newline='')))
tagged = [r['id'] for r in rows if r['kano_reason'].startswith('推測，未經問卷')]
print(f'kano_reason 以「推測，未經問卷」開頭：{len(tagged)}/{len(rows)}')
print('Kano 分布：', dict(Counter(r['kano'] for r in rows)))
print('Kano × MoSCoW：', sorted(Counter((r['kano'], r['moscow']) for r in rows).items()))
"
```

```
kano_reason 以「推測，未經問卷」開頭：10/10
Kano 分布： {'魅力': 2, '必要': 4, '一維': 3, '無差異': 1}
Kano × MoSCoW： [(('一維', 'Could'), 1), (('一維', 'Should'), 1), (('一維', "Won't"), 1), (('必要', 'Must'), 4), (('無差異', 'Must'), 1), (('魅力', 'Must'), 2)]
```

最後一行說出 Kano 在這份清單上的盲點：**四條「必要」全部是 Must**，而且都是守正確性的需求（確認才成立、確定性檢查、換算、分清房名；後三條是 AI 正確性的防線）。使用者不會把「算對」當成一項功能，所以它們一定被推成「必要」。這時 Kano 只是把「護欄」換了個名字，沒有提供 MoSCoW 以外的新資訊。

Kano 真正有用的地方在另外兩格，也是推測最可能錯的兩格：

- **REQ-01 的「魅力」會退化**。回饋裡沒有人要求打一句話；但 FB-23 說競品已經有 AI 助理。Kano 指南把這叫做驚喜的自然衰退：今天的魅力，明天變一維，後天變必要。用單一時間點的分類劃範圍，會低估它的急迫性。
- **REQ-07 的「無差異」有前提**。追問與婉拒寫得好不好多半不影響滿意度，前提是婉拒有說明可以怎麼做；婉拒得莫名其妙，就會從無差異掉成不滿。

這兩格要驗證，最便宜的方法是 [Ch 15](./15-validation-plan.md) 的試用順便問成對的 Kano 題。在那之前，PRD 或簡報引用 Kano 時，要寫「推測」，不要寫「分類結果」。

## 六、失敗示範：Claude 的草稿差在哪裡

PM 改了哪些、為什麼改，比定案本身更值得學。先把草稿的 CSV 從凍結的 `result.md` 抽出來，用同一支腳本算：

```bash
W=/tmp/aipm/ch14; mkdir -p "$W"
uv run python - runs/ch14_prioritization/result.md "$W/draft.csv" <<'EOF'
import pathlib, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
fence = "`" * 3
body = text.split(fence + "csv\n", 1)[1].split(fence, 1)[0]
pathlib.Path(sys.argv[2]).write_text(body, encoding="utf-8")
print("草稿 CSV：", len(body.splitlines()) - 1, "列需求")
EOF
uv run python scripts/rice.py "$W/draft.csv"
```

```
草稿 CSV： 10 列需求
（略：Reach 分群與表頭）
| 1 | REQ-03 | Must | 必要 | all | 484.1 | 1 | 100% | 1.5＋0＝1.5 | 322.7 |
（略：第 2～4 名和定案相同）
| 5 | REQ-05 | Must | 一維 | remote_tz | 110.1 | 1 | 80% | 1＋0＝1 | 88.1 |
（略：第 6、7 名是 REQ-04、REQ-07，分數和定案相同）
| 8 | REQ-09 | Should | 魅力 | equip_filter | 151.2 | 1 | 50% | 1＋1.5＝2.5 | 30.2 |
（略：第 9、10 名是 REQ-10、REQ-06，和定案相同）

工作量分配（人週，假設）：Must 17、Should 3.5、Could 0、Won't 4.5
這一版（不含 Won't）合計 20.5 人週；Must 占 82.9%（DSDM 建議不超過 60%）；Must 裡建評測集占 41.2%
要讓 Must 不超過 60%，這一版至少要排 28.3 人週
```

草稿和定案逐欄比一次，看 PM 到底動了哪些數字：

```bash
W=/tmp/aipm/ch14
uv run python - artifacts/prioritization.csv "$W/draft.csv" <<'EOF'
import csv, sys
load = lambda p: {r["id"]: r for r in csv.DictReader(open(p, encoding="utf-8", newline=""))}
final, draft = load(sys.argv[1]), load(sys.argv[2])
cols = ("reach_segment", "impact", "confidence", "effort_build_pw", "effort_eval_pw", "moscow", "kano")
for k in final:
    d = [f"{c} {draft[k][c]} → {final[k][c]}" for c in cols if draft[k][c] != final[k][c]]
    req = "需求句不同" if draft[k]["requirement"] != final[k]["requirement"] else "需求句相同"
    print(k, req, "；".join(d) if d else "（數字與分類相同）")
EOF
```

```
REQ-01 需求句不同 （數字與分類相同）
REQ-02 需求句不同 （數字與分類相同）
REQ-03 需求句不同 effort_build_pw 1.5 → 2
REQ-04 需求句不同 （數字與分類相同）
REQ-05 需求句不同 impact 1 → 0.5；effort_build_pw 1 → 0.5；moscow Must → Could
REQ-06 需求句不同 （數字與分類相同）
REQ-07 需求句不同 （數字與分類相同）
REQ-08 需求句不同 （數字與分類相同）
REQ-09 需求句不同 reach_segment equip_filter → all；moscow Should → Must
REQ-10 需求句相同 （數字與分類相同）
```

RICE 的輸入與 MoSCoW 只在三條上有改（REQ-03、05、09），Kano 一格都沒動。九條需求句都改過，多半是措辭；REQ-04、REQ-07 是補上一頁需求與行為規則裡的細節（「回覆寫出換算」「只缺時長先抓一小時並說明」）。

草稿不差：十條的切法、大部分的 Reach、Impact、Confidence 和理由，定案都照收。差的是四個地方：

**1. 把護欄綁在顯示上。** 草稿的 REQ-05 寫的是「提案卡同時列出台北時間與對方時間（略：換算的例子），系統再用標準時區資料自己重算一次，跟模型的結果不一致就不送出提案（嫁接自 OPT-A）」。前半是顯示，後半是「時區換算錯誤 = 0」的確定性防線。綁在一起，雙欄顯示就跟著搭上 Must。定案把重算併進 REQ-03（開發 1.5 → 2 人週），REQ-05 只剩顯示（Impact 1 → 0.5、開發 1 → 0.5 人週），降成 Could。**一條需求裡同時有護欄和體驗時，先拆開再排**。

**2. 和已定案的文件衝突，卻沒有說。** 草稿把 REQ-09 限在「設備不符」，判 Should。但一頁需求的主要需求 2 寫明「沒有可行的就說明，並給同房換時段或同時段換房的替代」，範圍是任何不可行，不只設備。和已定案文件衝突時，要嘛照它，要嘛明寫推翻它的理由；草稿兩樣都沒做。定案依 B4 改寫範圍，判 Must。

**3. Reach 分群一換，名次就跟著換。** REQ-09 的分群從 `equip_filter`（151.2）改成 `all`（484.1），分數從 30.2 變 96.8，名次從第 8 升到第 5。定案的理由站得住（任何衝突都會用到替代），但這也說明 Reach 的分群選擇是排序裡最好操作的槓桿：**選分群的人等於在選名次**。所以 `reach_reason` 必填，而且要寫出高估或低估的方向。

**4. 有加總，沒有拿去比。** 草稿在盲點一節寫了「Must 太多（10 條裡有 7 條）」，也加了 Must 的人週（開發 10、評測集 7）；但它沒有算這占這一版多少、也沒有和 60% 比，所以看不出「沒有緩衝」這件事。腳本一跑就看得到：連草稿自己的版本都是 82.9%。條數會騙人，工作量占比才是緩衝的單位。

還有一處小錯，兩份檔案一對就看得出來：草稿寫「RICE 把價值相加，表達不了『少了它整個功能不能上線』」，定案改成「把價值相乘相除」。RICE 是乘除，不是相加（下一節）。草稿裡的文字敘述也要對過，不是只有數字要對。

## 底層機制：RICE 是一個比值

```
RICE = Reach × Impact × Confidence ÷ Effort
       └── 預期效果（打過折）──┘    └ 成本 ┘
```

Confidence 是一個折扣：沒把握的效果打五折或八折。Effort 在分母，所以 RICE 衡量的是「每一人週換到多少效果」，不是效果有多大。兩個後果：

- **便宜的東西會浮上來**。REQ-05 和 REQ-04 的 Reach、Confidence 相同，Impact 是 0.5 對 2，但 Effort 是 0.5 對 2.5，所以 REQ-05 排在前面。分母小的需求，Impact 稍微高估一點，名次就跳很多。
- **Effort 怎麼算，決定誰浮上來**。傳統需求的 Effort 是開發工時；AI 需求要加上建評測集。看看如果只算開發，排名會怎麼變：

```bash
uv run python scripts/rice.py artifacts/prioritization.csv --json | uv run python -c "
import json, sys
d = json.load(sys.stdin)
def score(x, k): return x['reach_per_week'] * x['impact'] * x['confidence'] / (x['effort_build_pw'] + k * x['effort_eval_pw'])
dev = sorted(d['ranked'], key=lambda x: (-score(x, 0), x['id']))
rk = {x['id']: i for i, x in enumerate(dev, 1)}
print('需求    MoSCoW  評測人週  只算開發（名次／RICE）  開發＋評測（名次／RICE）')
for x in d['ranked']:
    print(f\"{x['id']}  {x['moscow']:<6}  {x['effort_eval_pw']:>6g}    {rk[x['id']]:>3}／{score(x, 0):>6.1f}            {x['rank']:>3}／{x['rice']:>6.1f}\")
"
```

```
需求    MoSCoW  評測人週  只算開發（名次／RICE）  開發＋評測（名次／RICE）
REQ-03  Must         0      2／ 242.1              1／ 242.1
REQ-01  Must         2      1／ 258.2              2／ 154.9
REQ-08  Should       0      6／ 151.2              3／ 151.2
REQ-02  Must         0      7／ 129.1              4／ 129.1
REQ-09  Must       1.5      3／ 242.1              5／  96.8
REQ-05  Could        0      8／  88.1              6／  88.1
REQ-04  Must       1.5      4／ 176.2              7／  70.5
REQ-07  Must         2      5／ 161.4              8／  69.2
REQ-10  Won't      1.5     10／  40.3              9／  26.9
REQ-06  Must       1.5      9／  46.0             10／  11.5
```

只算開發時，靠模型的需求（REQ-09、REQ-04、REQ-07）排在第 3～5；把評測算進去，它們掉到第 5～8，不靠模型的 REQ-08、REQ-02 升上來。**不把評測成本放進 Effort，靠模型的需求會一律看起來比實際便宜。** 這不代表要把它們排後面（它們多半是 Must），而是時程要照實際的成本排。

`rice.py` 本身是一道檢查：Impact、Confidence、MoSCoW、Kano 只收允許值，分群必須是查詢裡有的，五個理由欄不能空。故意弄壞三格試試：

```bash
W=/tmp/aipm/ch14; mkdir -p "$W"
uv run python - artifacts/prioritization.csv "$W/bad.csv" <<'EOF'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8", newline="")))
for r in rows:
    if r["id"] == "REQ-05": r["impact"] = "1.5"                 # 不在允許的五級裡
    if r["id"] == "REQ-06": r["reach_segment"] = "tokyo_users"   # 查詢裡沒有這個分群
    if r["id"] == "REQ-10": r["kano_reason"] = ""                # 推測依據留白
with open(sys.argv[2], "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
EOF
uv run python scripts/rice.py "$W/bad.csv" > "$W/bad.out"; echo "exit=$?"; tail -6 "$W/bad.out"
```

```
exit=1
工作量分配（人週，假設）：Must 17、Should 1、Could 0、Won't 0
這一版（不含 Won't）合計 18 人週；Must 占 94.4%（DSDM 建議不超過 60%）；Must 裡建評測集占 41.2%
要讓 Must 不超過 60%，這一版至少要排 28.3 人週
[FAIL] REQ-05：impact 1.5 不在 0.25／0.5／1／2／3
[FAIL] REQ-06：reach_segment「tokyo_users」不在 rice_reach.sql 的分群裡（all, mobile, remote_tz, equip_filter, city_named, city_named_remote, rebooked）
[FAIL] REQ-10：kano_reason 是空的
```

三格都被抓到，exit 是 1。但注意 FAIL 上面那三行：腳本照樣印了工作量摘要，而且是**把不合規的三列排除之後**算的（Won't 變成 0、合計 18 人週）。這幾行數字是錯的，只是看起來和正常輸出一模一樣。有 FAIL 時，先修 CSV，摘要一個字都不要抄。

這道檢查擋得住「格式錯」，擋不住「理由錯」：`impact_reason` 寫了一個不存在的指標、`confidence_reason` 說 PoC 過了其實沒過，腳本都會放行。理由的真假要人核對，或交給 [Ch 5](./05-grounding-check.md) 那種回到來源的核對。

## 對比與取捨

| 框架 | 回答什麼 | 在這份清單上怎麼騙人 | 我們拿它做什麼 |
|---|---|---|---|
| RICE | 每一人週換到多少效果 | Reach 精細度不一、護欄型需求天生吃虧、看不到依賴、Effort 是猜的 | 在同一類裡排先後；找出和 MoSCoW 不一致的地方 |
| MoSCoW | 這一版的範圍劃在哪 | Must 的判準幾乎什麼都說得通；不管 Must 裡先做哪條 | 劃範圍、寫排除理由、算 Must 的工作量占比 |
| Kano | 使用者對有沒有這個功能的感受 | 沒有問卷就是猜；AI 正確性需求一律被推成「必要」 | 標出要驗證的假設，交給 Ch 15 |

**為什麼不只用一個框架？** 因為它們回答不同的問題。只用 RICE，REQ-06 會被砍掉，然後第一版會把「Tokyo 三點」訂錯。只用 MoSCoW，七條 Must 之間沒有先後，也看不出 92.7% 的問題（那個數字要 Effort 才算得出來）。只用 Kano，四條必要都是 Must，什麼也沒多學到。三個一起用，**不一致的地方**才是有資訊的地方。

**為什麼不把三個框架加權合成一個總分？** 合成總分會把「少了它不能上線」這種門檻條件，換成可以被其他高分項抵掉的分數。REQ-06 的 Must 是門檻，不是權重；資料分級（[Ch 10](./10-data-classification.md)）也是門檻。門檻和分數要分開寫，這和 Ch 13 評分標準先寫「使用者價值低於 4 分不選」是同一個道理。

## 踩雷集錦

1. **降級湊比例**：把 REQ-04、REQ-06、REQ-09 改成 Should，Must 從 92.7% 降到 58.5%，合計還是 20.5 人週。比例是緩衝的指標，不是要達成的目標；要嘛擴大時間範圍，要嘛真的砍掉一條並寫明後果。
2. **把 Kano 的推測寫成分類結果**：沒有成對問卷，「REQ-01 是魅力」只是 PM 的猜測。寫進 PRD 或簡報時要標「推測，未經問卷」，並寫出怎麼驗。
3. **Reach 選分群不寫方向**：用 `all` 的需求天然佔便宜，用代理指標的天然吃虧。`reach_reason` 要寫「上限」「偏低」「不可信」這類方向，否則讀的人看不出分數裡有多少是分群選擇造成的。
4. **Effort 只算開發**：AI 需求的評測集常常比開發貴（REQ-06 是 0.5 對 1.5）。只算開發，靠模型的需求會在 RICE 裡集體往前擠，時程也會少排將近一半（Must 的 44.7% 是評測）。
5. **讓 Claude 順便把分數算好**：就算輸入都對、乘除也算對，分數寫死在文字裡就沒辦法重算；第六節 PM 改了三條的輸入，手寫的分數會全部過期，還不會有人發現。prompt 寫明「不要算 RICE 分數」，分數一律由腳本從 CSV 算；Reach 由腳本現場查，不手抄。
6. **有 FAIL 還讀摘要**：`rice.py` 遇到不合規的列，exit 1，但仍印出排除那些列後的工作量摘要。看到 `[FAIL]` 就停，修好 CSV 再跑。

## 進階：AI 功能特有、RICE 沒抓到的排序因子

prioritization.md 的最後一節列了六個因子，這裡補上它們的數字從哪裡來：

- **評測集的先後**：REQ-04、06、07、09 的評測題共用同一套評分器（`scripts/grade.py`）與同一份題目，先建起來，後面每一條都變便宜。RICE 逐條算，看不到這種「先做基礎建設」的好處。所以 Must 的 8.5 人週評測，可以預期是前重後輕，不是平均攤在七條上。
- **錯誤代價不對稱**：時區一錯就是整場錯過（FB-19），設備一錯就是客戶改成電話會議（FB-20）。Impact 是平均值，少數錯誤的嚴重度要另外看；REQ-06 Reach 只有 46.0 仍放 Must，就是這個理由。
- **非確定性落在哪個欄位**：同一句話重跑 5 次，動作、房間、日期與起訖時間都只有 1 種組合，但回覆與假設每次寫法都不同（KEY_NUMBERS §N，`runs/nondet_v0`、`runs/nondet_v0b`）。提案卡上「替使用者做的假設」（REQ-01）沒辦法用 gold 逐字比對，要另外設計評分方式，驗證成本比 Effort 欄寫的高。
- **每次成功成本與延遲**：Haiku 每次成功的模型成本一般題 $0.00085、難題 $0.00123，p95 延遲 3.7 秒與 5.9 秒（KEY_NUMBERS §C，[Ch 9](./09-cost-per-successful-task.md)；`claude -p` 路徑的上界，以 2026-11 官方價目為準）。REQ-07 的追問讓一筆預約多一次呼叫，REQ-09 的替代讓難題變多，兩者都推高每次成功成本與等待時間，這些不在 Effort 裡。
- **資料分級是閘門，不是分數**：句子可能夾帶客戶名（FB-09、FB-24），能送什麼由 Ch 10 決定，不能拿 RICE 分數抵。
- **副作用護欄**：訂房變容易，隨手佔房可能變多。RICE 只算正面效果；MET-10（基準 16.9%，不得上升）是 REQ-01 上線後要盯的，也是 REQ-10 被排除的理由之一。

**把排序決定寫成決策紀錄。** 「選第 2 條路、至少 31.7 人週」是一個會被反覆質疑的決定。Nygard 的架構決策紀錄（ADR）四欄（Context、Decision、Status、Consequences）很適合：Context 寫 Must 92.7% 與 60% 的建議，Decision 寫照工作量排時間，Consequences 寫「第一版晚上線、有 11.2 人週緩衝、工程估過後重跑」。prioritization.md 那一段實質上就是這四欄。

## 動手練習

1. 假設你替 S4（房名與城市混淆）補了 10 題評測，PoC 上全過，你決定把 REQ-06 的 Confidence 從 0.5 改成 0.8。複製 CSV 到 `$W`，改完跑 `rice.py`：REQ-06 的分數與名次變多少？它的 MoSCoW 該不該因此改變？
2. 把 REQ-08 升成 Must（理由：Ch 15 的試用如果證明使用者確實看設備才按確認）。跑 `rice.py`，記下 Must 占比與最低人週。和第四節的 31.7 比，多了多少？
3. 寫一支查詢替 REQ-09 找比 `all` 更準的 Reach：`data/events.db` 裡有沒有任何事件看得出「使用者原本想要的房或時段不可行」？如果沒有，在 `reach_reason` 裡要怎麼寫？
4. 替 REQ-01 和 REQ-07 各寫一組 Kano 成對問題（有的話／沒有的話），用會議室預約的情境，各一句話。

<details>
<summary>提示</summary>

1. 分數＝46.0 × 1 × 0.8 ÷ 2，名次自己跑。Confidence 變高不會讓「少了它違反護欄」這件事改變，MoSCoW 的判準和 RICE 是兩條線。
2. 改 `moscow` 一欄就好，Must 占比與最低人週讓腳本算，不要手算。
3. 先列出基準期有哪些事件：`sqlite3 data/events.db "SELECT name, COUNT(*) FROM events GROUP BY name;"`。七種事件裡沒有一種直接記錄「想要的房或時段不可行」；最接近的是 `room_filter_used` 的 `result_count`（套用篩選後畫面上可訂的房間數，定義見 [events.md](./lab/artifacts/events.md)），`json_extract(props, '$.result_count') = 0` 可以當代理。它有方向：只看得到用了篩選的 session，也混進只是來看空檔、沒有要訂的人，而且單位是篩選次數、不是預約筆數。`reach_reason` 要寫出你用的替代分群、它高估還是低估；要不要補一個事件，是 [Ch 19](./19-event-spec.md) 事件規格那一類的問題。
4. 問題要具體到一個情境，例如「在手機上打一句『明天下午兩點 Tokyo 一小時』就收到提案卡，你覺得如何？」。

</details>

## 本章重點整理

- 排序的單位是需求。拆需求、準備輸入可以交給 Claude；規則（允許值、Effort 的拆法、Kano 要標推測）與分數由 PM 和腳本定。
- Reach 從事件資料現場查（合成資料、是上限），CSV 只寫分群名稱；選分群就是在選名次，所以要寫方向。
- RICE 是比值：Effort 在分母，便宜的會浮上來；AI 需求的 Effort 一定要含建評測集，這一版 Must 的工作量有 44.7% 是評測。
- MoSCoW 的 Must 占 92.7%，遠超過 DSDM 建議的 60%。降級湊比例只是改標籤；參考解答選擇照 Must 的工作量排時間，這一版至少 31.7 人週，代價是晚上線。
- Kano 沒有問卷就是推測；在 AI 正確性需求上它只是把護欄換了名字，真正有資訊的是會退化的魅力與有前提的無差異。
- 三個框架不一致的地方，才是要人判斷的地方；門檻（護欄、資料分級）要和分數分開寫。

## 自我檢核

- [ ] 不看本章，寫出 RICE 的公式，並說出為什麼 REQ-05（Could）的分數比 REQ-04（Must）高。
- [ ] 工程主管說「Must 超過 60% 沒關係，把 REQ-06 改成 Should 就好」。用本章的實跑輸出回答他。
- [ ] Must 19 人週、DSDM 建議 60%，這一版至少要幾人週？比現在的 20.5 多出來的部分是什麼？
- [ ] 指出 Claude 草稿的 REQ-05 犯了什麼錯，定案怎麼拆。
- [ ] 為什麼四條「必要」全部是 Must 這件事，說明 Kano 在這份清單上沒有提供新資訊？哪兩格的 Kano 才值得驗證？
- [ ] 你負責的產品裡，有沒有一條需求是「測它比做它貴」？你排它的時候有把測試成本算進去嗎？

## 延伸閱讀

- **[RICE: Simple prioritization for product managers](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers)** — Sean McBride，Intercom（2018，2025 更新）
  - **讀哪裡**：「RICE: Four factors for assessing priority」（四個因子各附例子）、「How is a RICE score calculated?」、「How to use RICE scores effectively」。
  - **學到什麼**：RICE 的原始定義，以及 Confidence 怎麼把「沒把握」折進分數；對照本章第三節，看 AI 功能的 Impact 與 Confidence 為什麼多半來自還沒驗證的假設。
  - **前提知識**：無。
- **[What is MoSCoW Prioritization?](https://www.agilebusiness.org/resource/what-is-moscow-prioritization/)** — Agile Business Consortium，官方說明（2026）
  - **讀哪裡**：「The MoSCoW Rules」四類定義、「MoSCoW Relating to a Specific Timeframe」、「Ensuring Effective Prioritisation」底下的「Balancing the Priorities」。
  - **學到什麼**：MoSCoW 要綁時間範圍才有意義；Must 的工作量通常不超過 60% 的建議出自這裡，本章第四節的 92.7% 就是拿它比。
  - **前提知識**：無。
- **[The Complete Guide to the Kano Model](https://foldingburritos.com/blog/kano-model/)** — Daniel Zacarias，Folding Burritos（2015，2022 更新）
  - **讀哪裡**：「The Four Categories of Features」、「The Natural Decay of Delight」、「The Question Pair that Uncovers Customer Perceptions」與「Evaluation table」。
  - **學到什麼**：成對問卷怎麼問、答案怎麼對到分類（動手練習 4 會用到）；驚喜會隨時間退化，對應本章 REQ-01 的「魅力」為什麼最可能猜錯。
  - **前提知識**：無。
- **[魅力的品質と当り前品質](https://www.jstage.jst.go.jp/article/quality/14/2/14_KJ00002952366/_article/-char/ja/)** — 狩野紀昭、瀬楽信彦、高橋文夫、辻新一，《品質》14 卷 2 號（1984）
  - **讀哪裡**：J-STAGE 書誌頁確認出處即可；全文需認證，讀不到時改讀上一條的英文轉述（課程查證時只核對到書誌頁）。
  - **學到什麼**：Kano 模型的原始出處，「魅力品質」與「當然品質」兩個原始用語；本章第五節引用的出處。
  - **前提知識**：讀全文需要日文閱讀能力。
- **[Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)** — Michael Nygard，Cognitect 部落格（2011）
  - **讀哪裡**：全文；重點是 Context、Decision、Status、Consequences 四欄，以及文末的 Experience Report。
  - **學到什麼**：把「照 Must 的工作量排時間、至少 31.7 人週」這種會被反覆質疑的排序決定，用同一個格式留下理由（本章進階一節）。
  - **前提知識**：無。

排序回答了「先做什麼、做多少」，但整份排序押在幾個還沒驗證的假設上：使用者真的比較喜歡打一句話嗎？提案卡放了設備，他們會看嗎？REQ-05、REQ-08 的去留也等著答案。下一章挑出最危險的那個假設，設計一週內最便宜的測試，並在看到結果之前寫好通過與停損的門檻。

→ [Ch 15 — 最小驗證計畫](./15-validation-plan.md)

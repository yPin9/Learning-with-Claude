# Ch 36 — 選修 A：介面基本規則與四種介面狀態

> **目標**：把 Ch 23 原型的 12 張截圖與 Ch 24 的設計回饋，收成七條可以驗收的介面規則（U1～U7：一個畫面一個主要動作、視覺層級、間距刻度、按鈕寫動詞、狀態說清楚、分清楚誰說的、空狀態給起點），再把「一句話訂會議室」的空狀態、載入中、錯誤（含 AI 的提案沒過後端檢查）、成功四種狀態做成可切換的原型 `states.html`，用 Playwright 斷言與截圖。你也會看到：哪兩條規則能用腳本量、量了之後規則本身被改寫；「等超過 6 秒就提示」這個門檻在測試集上會對 30% 的請求亮起；以及為什麼這份四狀態原型**不能**拿去給人試用。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Playwright Python 1.64.1、chromium 156.0.8078.4。本章**沒有新的模型呼叫**，也沒有 Claude 草稿：規則（`artifacts/ui-rules.md`）與四狀態原型（`artifacts/prototype/states.html`）都是作者（寫這門課的 Claude）扮演 PM 寫的，不是真人 PM。原型裡的模型輸出和 Ch 23 是同一份凍結假資料（`fixtures.json`，來自 `runs/poc_v0`、`runs/costhard_v0_haiku`，2026-12-02，`claude-haiku-5-5`，prompt v0），請求句子全部是**合成**資料。Playwright 的點擊與斷言是確定性的，輸出與截圖凍結在 `runs/ch36_states`（截圖的雜湊為什麼不拿來比，見第二節）。延遲的數字來自 KEY_NUMBERS §C、§R、§V3 與凍結的 `results.jsonl`。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

Ch 33 的上線決策是「只開試點」，[launch-decision.md](./lab/artifacts/launch-decision.md) 第 4 節「試點要做的事」第 3 點附了一句建議（不是門檻）：GATE-06（p95 延遲）離門檻很近，**「處理中」的介面狀態先做出來**。同一週，設計與 RD 拿著 Ch 25 的交付文件來問 PM：

- **設計**：Ch 24 的設計回饋列了 14 條，哪些是「這個畫面的問題」、哪些是「每個畫面都該遵守的規則」？下次做新畫面，我要對照什麼？
- **前端**：交付文件寫了 HO-E11（逾時）、HO-E12（API 錯誤）、HO-E14（後端檢查沒過）、HO-E24（空字串）該顯示什麼字，可是第一次打開、什麼都還沒打的時候畫面長怎樣？等了快 10 秒還沒結果時呢（v2 在測試集上的 p95 是 9.6 秒，KEY_NUMBERS §V3）？
- **RD**：成功的提案卡上，哪些東西是後端核對過的、哪些是模型說的？v1.0 的後端不檢查設備，畫面要不要讓使用者知道？

Ch 23 的原型是為了一個決策句做的（只看提案卡能不能判斷要不要確認），它刻意沒有空狀態，載入中只有一行字。現在要交的是另一樣東西：**一份短到記得住、而且能驗收的規則清單，加上一個四種狀態都點得到、每個狀態都有斷言的原型**。這一章交出 [artifacts/ui-rules.md](./lab/artifacts/ui-rules.md)（U1～U7，每條附 index.html 的違反實例與 states.html 的做法）、[artifacts/prototype/states.html](./lab/artifacts/prototype/states.html) 與它的檢查 `check_states.py`（15 項）、4 張狀態截圖，以及一張「Ch 24 的哪幾條回饋在這裡處理了、哪幾條刻意沒處理」的對照。

## 先建立直覺：路口的交通號誌與路標

站在一個陌生的路口等過馬路。好的路口，行人能在兩秒內知道三件事：**現在該做什麼**（小綠人在走，或紅色小人站著）、**還要等多久**（倒數的秒數）、**往哪裡走會到哪**（路名牌、方向指標）。而且一個方向只有一個主要指示：如果同一個斑馬線前同時亮著綠人和紅人，所有人都會停下來猶豫。

壞的路口也有固定長相。號誌壞了只剩一片黑，你不知道是在等還是沒人管；施工時有人在路邊手寫一塊「此路不通」，你分不出那是交通局的告示還是住戶自己掛的；路名牌只寫「往市區」，到了第一次來的人手上沒有用。

```
  路口（行人視角）                            一句話訂會議室的畫面
  ─────────────────                           ──────────────────────
  一個方向一個主要指示                        U1 一個畫面一個實心主要按鈕
  號誌最大、路名牌其次、廣告最小              U2 先看到做決定要用的那一行
  號誌桿、標線的間隔有規範                    U3 間距只用 6 格固定刻度
  「行人請走地下道」：說了往哪走              U4 按鈕寫動詞：「找會議室」不訂、「確認預約」才訂
  倒數秒數；號誌故障時閃黃燈                  U5 載入中、錯誤：發生什麼、留下什麼、下一步
  交通局的號誌 vs 路邊手寫的告示              U6 系統核對過的 vs AI 說的 vs AI 猜的
  第一次到的路口：地圖看板＋繞道指示          U7 空狀態：例句＋做不到的事＋改用表單
```

這個類比在三個地方失準：

1. **號誌是確定性的，提案卡不是。** 同一個路口、同一個時相，燈號永遠一樣；同一句話送給模型，提案卡的 `reply` 每次寫法不同（Ch 7），而且錯的提案（P03 給了沒有視訊的房）和對的提案長得一模一樣。號誌不會「看起來是綠燈、其實是紅燈」，AI 的成功狀態會。U6 就是為這個失準而寫的。
2. **倒數秒數之所以準，是因為號誌自己決定時相；模型回應要多久沒人能事先知道。** 所以 states.html 的載入中不給倒數，只在等太久時改口（第三節會看到，「太久」這個門檻本身就是個猜測）。
3. **號誌規範是全國一致的法規；U1～U7 只在這份原型有效。** 它們是作者讀過這 12 張截圖與 14 條回饋後歸納的，不是設計系統，也沒有被真人使用者驗證過（[artifacts/README.md](./lab/artifacts/README.md) 的索引寫「只在這份有效」）。

（Ch 20 用過「朋友照路線說明走」的類比，那是講文件能不能被沒有上下文的人執行；這裡講的是站在原地的人怎麼讀現場的指示。路口的意象刻意用行人視角，不用開車的人，避開本課已偏多的汽車類比。）

## 橋接：降級與串流已經講過

> 這一節的機制在 [AI 應用 Ch 25](../ai_applications/25-ops.md) 的「降級策略(Degradation)」與 [harness Ch 8](../harness_engineering/08-streaming.md) 的「為什麼 agent 幾乎都要串流」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**降級與等待在畫面上長什麼樣子、用什麼字**，以及 repo 完全沒有的介面基本規則。

- AI 應用 Ch 25 給的是後端的五種降級（換小模型、跳過選用功能、回快取並明確標示、回「系統忙碌，請稍後」、斷路器）。它有一句和本章直接相關：快取答案要**明確標示**。那是 U6「分清楚誰說的」的後端版本。
- harness Ch 8 說明串流改善的是感知延遲：別讓使用者對著空白畫面等。本章的載入中狀態解決同一個問題，但用的不是串流，理由在「底層機制」。

repo 裡沒有任何一章教介面規則本身（層級、間距、按鈕文字），這部分整節是新寫的。Ch 23 給了原型與它的 12 張截圖，Ch 24 給了 14 條設計回饋，本章把兩者收成規則。

## 一、從 12 張截圖收成七條規則

規則不是先想好再找例子，是反過來：把 Ch 23 的截圖逐張看，把 Ch 24 的回饋逐條讀，找出「會在下一個畫面再犯一次」的那種錯。先看清單：

```bash
grep -E '^\| U[0-9]' artifacts/ui-rules.md | cut -d'|' -f2,3,6
```

```
 U1 | 一個畫面一個主要動作 | 腳本：主要按鈕數 
 U2 | 視覺層級：先看到要做決定的資訊 | 人看 
 U3 | 間距用固定刻度 | 腳本：間距值種類 
 U4 | 按鈕寫動詞，說清楚按了會發生什麼 | 人看 
 U5 | 狀態要說清楚：發生了什麼、有沒有留下結果、下一步 | 人看＋腳本斷言文字 
 U6 | 分清楚誰說的：系統核對過的、AI 說的、AI 猜的 | 人看 
 U7 | 空狀態要教人怎麼開始，也要給另一條路 | 人看 
```

七條分成兩群。U1～U4 是任何介面都適用的基本功；U5～U7 在一般產品也成立，但在 AI 功能上特別容易出事：模型要好幾秒才回、輸出可能沒過檢查、模型會自己補值。

ui-rules.md 每條都寫四件事：規則本身、在 NLB 上為什麼重要、index.html 的實例（截圖檔名）、states.html 怎麼做（截圖檔名）。第四欄「怎麼檢查」最重要：**一條規則如果說不出怎麼驗，交給設計與前端就只是一句口號。** 七條裡兩條能用腳本量（U1、U3），一條部分能（U5 的文字由斷言確認），其他四條是人看截圖判斷，判斷寫在各條裡，讀者拿同一批截圖可以自己對。

舉 U4 看「從截圖收成規則」的過程。[12_backend_fail_K31.png](./lab/artifacts/prototype/screenshots/12_backend_fail_K31.png) 上「送出」與「送出預約」並排：前者把句子交給模型（不會訂），後者用表單直接訂。字面差兩個字，後果完全不同。PRD 對這個功能最重要的承諾是「模型的輸出不會直接建立預約，按確認才算」（HO-E02），而按鈕文字是使用者**唯一**看得到這個承諾的地方。所以規則寫成「動詞＋受詞，而且要能從字面分出會不會建立預約」；states.html 把句子的按鈕改叫「找會議室」，會建立預約的只剩「確認預約」與「建立預約」。

## 二、量得到的兩條：主要按鈕與間距

U1 與 U3 由 `check_states.py` 量。它同時檢查 states.html 的四種狀態並截圖，截圖寫到暫存，不覆寫 LAB 的 `screenshots/`：

```bash
uv run playwright install chromium          # 第一次；Ch 23 裝過就不用
W=/tmp/aipm/ch36
uv run python artifacts/prototype/check_states.py --shots $W/shots
```

```
html states.html sha256 cdc06bab4dba
index index.html sha256 e663abeb3158
PASS 靜態：沒有 new Date／Date.now／fetch／外部網址
PASS 靜態：內嵌的假資料和 fixtures.json 完全相同
chromium 156.0.8078.4
（略：四種狀態、切換器與兩項守門（沒有對外請求、沒有 JavaScript 錯誤）共 13 項 PASS，全文見 runs/ch36_states/output.txt）

規則量測 (a)：每個畫面看得到、沒停用的主要按鈕（main 裡實心藍底的 button）
  states.html  empty                    1  找會議室
  states.html  loading（slow=on）         0  —
  states.html  error backend_fail       1  建立預約
  states.html  error timeout            1  改用表單
  states.html  error api_error          1  改用表單
  states.html  success P04              1  確認預約
  states.html  success → 修改             1  確認預約
  index.html   input                    1  送出
  index.html   loading                  0  —
  index.html   proposal P04             2  送出、確認預約
  index.html   edit P04                 2  送出、送出預約
  index.html   clarify P08              2  送出、回答
  index.html   decline P09              1  送出
  index.html   timeout                  1  送出
  index.html   backend_fail K31         2  送出、送出預約
規則量測 (b)：margin／padding／gap 用到的不同長度值
  index.html   9 種：.25rem .35rem .45rem .5rem .75rem 1rem 1.25rem 1.5rem 3rem
  states.html  6 種：.25rem .5rem .75rem 1rem 1.5rem 2rem
15 checks, 15 passed, 0 failed
screenshots: states-empty.png, states-error.png, states-loading.png, states-success.png
```

和凍結的 `runs/ch36_states/output.txt` 一致。截圖的 sha256 不保證每次都和 MANIFEST 相同：`states-loading.png` 偶爾會不同，肉眼看不出差別。所以截圖拿來給人看，判定一律看斷言與量測的文字輸出，不比對截圖的雜湊。

**「主要按鈕」怎麼算。** 腳本在每個畫面跑一段 JavaScript：`main` 裡看得到、沒停用、背景色是兩種實心藍之一的 `button`。這是一個操作型定義，好處是能量，壞處是它只認顏色：哪天設計把主要按鈕改成綠色，量測會說「0 個」。規則和量測要一起改，這一點寫在交接時要講清楚。

**U3 為什麼值得量。** index.html 用了 9 種間距值，其中 .35rem、.45rem 和刻度上的 .25rem、.5rem 只差一點點。肉眼在截圖上幾乎看不出來，這正是它要用腳本量的理由。對 PM 來說，「間距只用 `--sp-1`～`--sp-6` 這 6 格」是一句交給前端時可以驗收的話。

### 邊界：一個主要按鈕，但放錯了地方

看 index.html 那半張表的 decline P09 與 timeout：都只有 1 個主要按鈕，照「不超過一個」的寫法算通過。可是那個按鈕是「送出」：這兩個畫面上使用者該做的是改用表單（[10_decline_P09.png](./lab/artifacts/prototype/screenshots/10_decline_P09.png)、[11_timeout.png](./lab/artifacts/prototype/screenshots/11_timeout.png)），強調放在一個已經失敗過一次的動作上。

這個發現改寫了規則本身。U1 原本的意思是「主要按鈕不超過一個」，看了量測才加上後半句「**而且要是使用者在這個畫面最該做的那件事**」（ui-rules.md 審查紀錄第 2 條）。所以 `check_states.py` 斷言的不是個數，是「恰好一個、而且是哪一個」：錯誤的 timeout 畫面主要按鈕必須是「改用表單」。「一個」是必要條件，不是充分條件；量測的價值常常在於逼你把規則講精確。

## 三、空狀態與載入中

states.html 的狀態都是網址參數（Ch 23 的「狀態就是網址」），每個都能直接打開：

```
states.html?state=empty
states.html?state=loading&case=P04&slow=on
states.html?state=error&error=backend_fail        （另有 error=timeout、error=api_error）
states.html?state=success&case=P04                （case 可以是 P04、P05、P01、P03）
```

### 空狀態（U7）

index.html 沒有空狀態：輸入框一打開就帶好凍結的句子，那是為了試用方便（受測者不必自己打字），不是產品設計。[states-empty.png](./lab/artifacts/prototype/screenshots/states-empty.png) 補上它，由上到下是：

1. 輸入框空白，下方一行說可以講什麼（日期、開始時間、多久、幾個人、要不要視訊、別的時區）。
2. 「可以這樣說」三句例句做成按鈕，點了帶進輸入框、焦點回到輸入框。三句是 P01、P04、P05 的原句，按「找會議室」會得到那句話的凍結輸出。
3. 「一句話做不到的事」：一次只訂一間房一段時間、不能取消修改、不能週期性、不能超過 4 小時（照 B6、B7）。
4. 「改用表單」：不用這個功能也能完成任務的路。

**取捨**：例句只挑三句會成功的，沒放會被追問或婉拒的句子。空狀態要示範的是「這樣講會成功」；能力邊界用第 3 點的文字說，不用失敗的例子示範。另一個邊界：空字串按「找會議室」不會送出，畫面提示「請先輸入一句話，或點下面的例句。」並把焦點留在輸入框（HO-E24），這也由斷言檢查。

### 載入中（U5）

[01_loading.png](./lab/artifacts/prototype/screenshots/01_loading.png)（index.html）只有一行「正在處理你的句子…」。它沒回答使用者最在意的兩件事：到底訂了沒、等很久時能怎麼辦。[states-loading.png](./lab/artifacts/prototype/screenshots/states-loading.png) 的 `role="status"` 區塊依序說：正在找會議室與時段、複述使用者的句子、「還沒有建立任何預約。」；等超過 6 秒，同一個區塊補一句「比平常久。可以繼續等，也可以改用表單自己選時段。」並出現「改用表單」。

截圖用 `slow=on` 直接顯示那一句；計時本身由另一項斷言檢查：送出後 6 秒內不出現「比平常久」，之後出現，提案照常到達。6 秒寫在 states.html 的 PM 設定裡，依據是 KEY_NUMBERS §C：Ch 9 難題組 Haiku 的 p95 是 5.9 秒（`cost.py` 的線性內插，`claude -p` 在作者機器上的數字）。ui-rules.md 審查紀錄第 4 條特別寫了：這個門檻**沒有**引用 Response Times 那篇文章的秒數（作者沒有逐字核對文中的數字），改用本課自己量到的 p95。

### 邊界：「平常」是哪一版的平常

5.9 秒量的是 v0 prompt、稀疏行事曆、20 題。ui-rules 寫在 Part 7 之後，那時已經有 v1、v2 在測試集上的延遲。用同一個 6 秒去數凍結的 `duration_ms`（只讀檔）：

```bash
uv run python - <<'EOF'
import json
for run in ("cost_v0_haiku", "costhard_v0_haiku", "testset_v1", "testset_v2"):
    d = [json.loads(l)["duration_ms"] for l in open(f"runs/{run}/results.jsonl", encoding="utf-8")]
    over = sum(1 for x in d if x > 6000)
    print(f"{run:18s} {len(d):3d} 筆  超過 6 秒 {over:3d} 筆（{over/len(d):.0%}）  最長 {max(d)/1000:.1f} 秒")
EOF
```

```
cost_v0_haiku       20 筆  超過 6 秒   0 筆（0%）  最長 4.2 秒
costhard_v0_haiku   20 筆  超過 6 秒   1 筆（5%）  最長 6.2 秒
testset_v1         150 筆  超過 6 秒  45 筆（30%）  最長 15.1 秒
testset_v2         150 筆  超過 6 秒  45 筆（30%）  最長 13.5 秒
```

在門檻的來源（難題組）上，6 秒大約是 p95，「比平常久」只對 20 筆裡的 1 筆亮起；在測試集上，它對 30% 的請求亮起。KEY_NUMBERS §V3 的 p95 是 v1 8.8 秒、v2 9.6 秒（同樣是 `cost.py` 的線性內插），p50 兩版都是 4.9 秒。一句對三成請求都出現的「比平常久」，已經不是在描述例外。

這組數字要小心讀，兩邊不是同一種量法：

- **輸入大小不同。** KEY_NUMBERS §R：難題組平均輸入 2552 token，testset_v1 7610、testset_v2 7018（測試集用的是較密的行事曆，v1 還送全部預約）。
- **並行數不同。** testset 的 MANIFEST 記 `"jobs": 6`（6 個 `claude -p` 同時跑）；難題組的 MANIFEST 沒有記並行數。
- **都是 `claude -p` 路徑**，含 CLI 啟動與結構化輸出多的一次往返，正式產品直接打 Messages API 會快一些，本課沒有實測。
- **測試集是刻意配比的題目**（常見、邊界、已知失敗），不是真實流量的分布。

所以 30% 不是對正式產品的預測。它說明的是一件 PM 該改的事：**這個門檻是從一次量測抄來的常數，量測的條件換了，它沒跟著換。** PRD 第 7 節對 MET-09 本來就寫了「門檻在 Ch 33 重量後定」；載入中的提示時間應該跟著試點版本（v2）的延遲分布定，最好在試點時用正式呼叫路徑重量。這件事沒有改 states.html（它和 Ch 37 的凍結檢查釘在一起），列在本章的進階。

## 四、錯誤狀態：AI 的提案沒過後端檢查

AI 功能的錯誤狀態比一般表單多一種：模型回了、格式也對，但提案違反規則。哪些凍結輸出會走到哪個狀態，看假資料的後端檢查欄（只讀檔）：

```bash
uv run python - <<'EOF'
import json
fx = json.load(open("artifacts/prototype/fixtures.json", encoding="utf-8"))
for c in fx["cases"]:
    o, b = c["model_output"], c["backend_check_v1_0"]
    if o["action"] != "propose":
        print(c["id"], o["action"], "→ 不是提案，不會進成功狀態")
        continue
    verdict = "通過 → 可以畫成提案卡" if b["passed"] else f'沒過 {b["failed"]} → 錯誤狀態'
    print(c["id"], "propose", o["room"], f'attendees={o.get("attendees")}', "| 後端", verdict)
EOF
```

```
P04 propose Tokyo attendees=1 | 後端 通過 → 可以畫成提案卡
P05 propose Taipei attendees=5 | 後端 通過 → 可以畫成提案卡
P01 propose Taipei attendees=4 | 後端 通過 → 可以畫成提案卡
P03 propose Taipei attendees=None | 後端 通過 → 可以畫成提案卡
P08 clarify → 不是提案，不會進成功狀態
P09 decline → 不是提案，不會進成功狀態
K31 propose Tokyo attendees=None | 後端 沒過 ['P1_over_4h'] → 錯誤狀態
```

K31「幫我訂 12/24 整天的 Tokyo」被 v0 提成 08:00–20:00，違反單筆最長 4 小時（P1）。它是從 Ch 9 難題組借來的（Ch 23 第二節講過為什麼要借）。P03 的「通過」是刻意的：v1.0 的後端不知道句子要求了什麼設備，這筆會到使用者面前，第五節會處理。追問（P08）與婉拒（P09）是模型的另外兩種回覆，不在「空、載入、錯誤、成功」四種狀態裡，看 index.html 的 `09_clarify_P08.png`、`10_decline_P09.png`。

[states-error.png](./lab/artifacts/prototype/screenshots/states-error.png) 照 U5 的三問寫：

| 要回答的 | 畫面上的字 | 依據 |
|---|---|---|
| 發生了什麼 | 「找不到符合條件的時段」，**不說是哪一條沒過** | PRD 第 6 節（原因可能牽涉別人的預約）；哪些原因可以說是 HO-Q15，還沒有結論 |
| 有沒有留下結果 | 「沒有建立任何預約。」 | Ch 24 DF-11：逾時與失敗時使用者最先擔心「到底訂到了沒」 |
| 下一步 | 表單，**只帶日期**，不帶開始結束時間、不帶房間 | HO-E14：沒過的是 P1、R2、R3 時不帶時間（Ch 24 DF-12：帶入的 08:00–20:00 本身就違反 P1） |

主要按鈕是表單的「建立預約」，句子的「找會議室」降成次要樣式（U1）；兩者並排時，一個字面是「找」、一個是「建立」（U4）。逾時（`error=timeout`）與 API 錯誤（`error=api_error`）沒有截圖，有斷言：標題各照 HO-E11、HO-E12 的字，同樣說「沒有建立任何預約。」，主要按鈕是「改用表單」，表單全空，因為模型的輸出不存在或不可靠。

**還沒解決的一處。** 表單上方一律寫「單筆最長 4 小時，只能訂 08:00–20:00」，這是每張表單都有的固定說明。K31 的使用者讀到它，多半猜得到原因。它沒有違反「不說哪一條沒過」（它不是針對這一筆的訊息），但效果很接近；HO-Q15 定案後再決定要不要直接說。這是一個規則之間有張力、PM 選擇照現有決定寫、並把張力寫下來的例子。

## 五、成功狀態：分清楚誰說的

成功狀態是 AI 功能最容易出事的地方：畫面越整齊，使用者越以為「系統都看過了」。[02_proposal_P04.png](./lab/artifacts/prototype/screenshots/02_proposal_P04.png) 有兩個問題（Ch 24 DF-02）：「1 人」是模型在使用者沒講人數時自己填的，樣式卻和確定的欄位一樣；「為什麼推薦這間」底下放的是模型的 `reply` 原文，標題讀起來卻像系統的理由。

[states-success.png](./lab/artifacts/prototype/screenshots/states-success.png) 把來源分成三層（U6）：

```
  預約提案：請確認
  Tokyo，2026-12-08（星期二）18:00–19:30（台北時間）   ← U2：做決定要用的那一行在最上面
  房間／時間（台北欄＋倫敦欄）／時長／人數 1 人 [暫定]／容量／設備
  [確認預約]  [修改]
  ┌ 為什麼推薦這間 ──────────────────────────────────┐
  │ 系統核對過          ← 後端確定性檢查，這筆通過了的    │
  │ 系統沒有核對，請你看一眼  ← 設備；有別的時區再加時區換算 │
  │ AI 的說明（原文）    ← reply 一字不改，左邊線區隔      │
  │ AI 替你做的假設      ← assumptions 照 v1.0 顯示       │
  └──────────────────────────────────────────────┘
```

「系統核對過」只列 v1.0 後端**做得到、而且這筆通過了**的檢查（PRD 第 4 節：房間存在、結束晚於開始、在 08:00–20:00 之內、不超過 4 小時、不和既有預約重疊、不是過去的時段，模型填了人數時加上容量）。斷言寫死了兩個 case 的數目：P04 7 項、2 項沒核對；P03 模型沒填人數，少了容量那項，是 6 項，沒核對的第一項是設備。

**不列「設備符合」是這條規則最重要的一個決定。** PRD 第 4 節寫明 v1.0 的後端檢查不了設備；列上去，就是畫面替系統說了它沒做的事，而 P03（要視訊卻給了只有螢幕的 Taipei）正好會被標成設備符合（ui-rules.md 審查紀錄第 3 條）。

「暫定」標籤從哪來，要誠實看：

```bash
sed -n '460,467p' artifacts/prototype/states.html
```

```
  /* PM 寫的介面文案與標記：不是模型輸出，所以不放進 fixtures */
  var PM = {
    examples: ['P01', 'P04', 'P05'],
    // DF-02：句子沒講人數、模型自己填了值的 case（看 assumptions 原文判斷，PM 手填）
    provisional_attendees: { P04: '你沒有提人數，AI 先填了 1 人' },
    // 載入超過這麼久就提示可以改用表單；KEY_NUMBERS §C 難題組 p95 是 5.9 秒，PM 取 6 秒
    slow_ms: 6000
  };
```

哪一筆的人數是模型猜的，schema 沒有欄位能說，是 PM 讀 `assumptions` 原文後手填的。正式產品做不到這件事，要等 HO-SC3（prompt 改成「句子講了才填人數，否則不填」）。手填的值放在 `PM` 物件、不放進 `fixtures.json`，是為了守住「假資料一字不改」：靜態檢查比對的是 fixtures，PM 的介面文案另外放，兩者不會混。

最後一個邊界由斷言守著：**成功狀態只畫通過後端檢查的提案。** 打開 `?state=success&case=K31`、`case=P08`、`case=P09`，畫面退回 P04 的提案卡；在空狀態打 P08 的原句送出，也不會出現 P08 的回覆。這對應 REQ-03：沒過後端的提案永遠不出現在使用者面前，原型也不能因為「切換器方便」而破例。

## 六、檢查有沒有牙齒，以及這份不是試用版

### 兩次故意改壞

斷言和量測是兩回事。先在副本裡把 index.html 的欄位列距 .35rem 搬回提案卡（`sed -i ''` 是 macOS 的寫法；Linux 改成 `sed -i`）：

```bash
W=/tmp/aipm/ch36
mkdir -p $W/spacing && cp artifacts/prototype/states.html $W/spacing/
sed -i '' 's/gap: var(--sp-2) var(--sp-4); margin: var(--sp-2) 0;/gap: .35rem var(--sp-4); margin: var(--sp-2) 0;/' $W/spacing/states.html
uv run python artifacts/prototype/check_states.py --html $W/spacing/states.html --shots $W/spacing/shots | grep -E 'FAIL|種|checks'
```

```
  index.html   9 種：.25rem .35rem .45rem .5rem .75rem 1rem 1.25rem 1.5rem 3rem
  states.html  7 種：.25rem .35rem .5rem .75rem 1rem 1.5rem 2rem
15 checks, 15 passed, 0 failed
```

15 項全過，量測從 6 種變成 7 種。U3 在這支腳本裡是**量測**，不是斷言：它會告訴你，但不會攔你。要不要把它升級成斷言（例如「states.html 只能有 6 種」）是 PM 和前端的約定，這份 LAB 沒有做。

再試一次好心的改動：前端覺得「找不到符合條件的時段」太含糊，順手補一句原因：

```bash
W=/tmp/aipm/ch36
mkdir -p $W/tamper && cp artifacts/prototype/states.html $W/tamper/
sed -i '' "s/'請用下面的表單選房間與時段，日期已經幫你帶好。'/'單筆最長 4 小時。請用下面的表單選房間與時段，日期已經幫你帶好。'/" $W/tamper/states.html
uv run python artifacts/prototype/check_states.py --html $W/tamper/states.html --shots $W/tamper/shots | grep -E '^FAIL|checks'
```

```
FAIL error backend_fail：不顯示提案、不說哪條沒過、說沒建立預約；HO-E14 只帶日期不帶時間與房間: Locator expected not to contain text '4 小時'
15 checks, 14 passed, 1 failed
```

這一句對 K31 是對的，但它替 HO-Q15 做了一個還沒有人做的決定。斷言攔下的不是錯字，是越權。

### 對回 Ch 24 的設計回饋

ui-rules.md 末尾有一張表，列 states.html 順手處理的回饋（下表照抄它的分類，只縮短說明）：

| DF | states.html 怎麼處理 | 在哪看 |
|---|---|---|
| DF-01 跨日的日期沒標時區 | 拿掉獨立日期列，兩個時區欄各帶完整日期與星期 | `states-success.png` |
| DF-02 假設的值長得和確定的值一樣 | 「暫定」標籤（U6） | `states-success.png` |
| DF-06 成功畫面缺對方時間、設備、取消入口 | 只加了對方時間 | 斷言（沒有截圖） |
| DF-07 房間下拉看不到設備與容量 | 選項寫「Tokyo（12 人，視訊設備、白板）」 | `states-error.png`（收合時看不到選項） |
| DF-08 載入中沒有進度感、沒有其他選擇 | U5 | `states-loading.png` |
| DF-11 逾時沒說有沒有建立預約 | U5 | `error=timeout` 的斷言 |
| DF-12 預填值本身違規 | HO-E14 | `states-error.png` |

沒處理的也寫了：DF-04 的短期那一半要改租戶設定的顯示文字，原型沒動房間設定；DF-09、DF-10、DF-13、DF-14 是 prompt 或交付文件的待決問題，畫面不自己決定。另外兩條沒有出現在這兩張清單裡：DF-05（理由與假設和欄位一樣重）在 U2 的說明裡被點名，DF-03（錯的提案和對的長得一樣）則和 U6 有一段衝突，接著看。

### 這份不是試用版

```bash
grep -n '為什麼不用 Ch 36' artifacts/usability-test-plan.md
```

```
33:**為什麼不用 Ch 36 的 states.html**：它的成功狀態有「系統沒有核對，請你看一眼：這間房有沒有你要的設備」，會提醒受測者去看設備，P03 就更容易被看出來，量不到設備清單本身的作用（[ui-rules.md](ui-rules.md) U6 的最後一段）。states.html 是給設計與 RD 討論四種狀態用的，不是試用版。
```

U6 對產品是對的：v1.0 的後端沒核對設備，畫面就該請使用者看一眼。可是 Ch 23 的決策句要量的正是「使用者只看設備清單，看不看得出 P03 錯」；畫面先提醒了，量到的就是提醒的效果，不是設備清單（REQ-08）的效果。Ch 24 的 DF-03 因此判定「試用前不改」。**同一條規則，對產品是改善，對實驗是污染。** 所以兩份原型分工：states.html 給設計與 RD 討論狀態，試用照 Ch 37 的計畫用 index 系列另做（那個試用版目前還沒做，Ch 37 會講前置條件）。

## 底層機制：四種畫面是請求狀態機的投影

Ch 25 的交付文件畫了一張請求的狀態圖：`submitted → waiting → shown_proposal｜shown_clarify｜shown_decline｜fallback_*`，外加 `rejected_input`。四種介面狀態是這張圖投影到畫面上的結果：

```
  請求的狀態（handoff.md 第 2 節）          畫面（states.html）
  ─────────────────────────────            ─────────────────────
  （還沒有請求）                     ──▶   empty
  rejected_input（空字串，HO-E24）   ──▶   empty ＋ 提示，不呼叫模型
  waiting                            ──▶   loading（role="status"；6 秒後改口）
  fallback_backend_rejected          ──▶   error：找不到符合條件的時段＋只帶日期的表單
  fallback_timeout／api_error        ──▶   error：沒有及時處理完／無法處理＋空白表單
  fallback_schema_invalid            ──▶   同 api_error（HO-E13：當 HO-E12 處理）
  fallback_clarify_limit             ──▶   （states.html 沒做；HO-E16：請改用表單＋空白表單）
  shown_proposal（只有後端通過的）   ──▶   success：三層來源的提案卡
  shown_clarify、shown_decline       ──▶   （不在四種裡，看 index.html）
```

PM 需要知道的有三件事：

1. **畫面狀態由請求狀態決定，不是由前端心情決定。** 每個 `fallback_*` 都不顯示模型的話（PRD 第 6 節），所以錯誤畫面裡沒有任何模型寫的字；只有 `shown_*` 會。這也是為什麼「成功」只接受後端通過的提案。
2. **狀態變化要讓輔助科技也知道。** 載入中用 `role="status"`（禮貌地唸），錯誤用 `role="alert"`（立刻唸），出結果時焦點移到標題；這些由斷言檢查（例如「焦點移到錯誤標題」）。它對應 WCAG 2.2 的 4.1.3 Status Messages，完整的無障礙檢查是 Ch 37 的事。
3. **為什麼載入中不用串流。** harness Ch 8 說串流改善感知延遲，但這個功能的輸出是一筆結構化的提案，要先過後端檢查才能顯示（HO-E14：沒過的提案不顯示）。邊生成邊顯示，會讓一筆可能被擋下的提案先出現在使用者面前、再被收回。PRD 與交付文件都沒有談串流，這一段是 PM 依 HO-E14 推出的判斷，不是已經寫下的決定；如果之後要做，能串的頂多是「正在做什麼」的進度文字，不是提案本身。

## 對比與取捨

| 做法 | 好處 | 代價 | 什麼時候用 |
|---|---|---|---|
| 只引用通用準則（Nielsen 十條、WCAG） | 現成、有共同語言（Ch 24 就這樣用） | 太抽象，交給前端時無法驗收 | 寫設計回饋、討論問題 |
| **從截圖與回饋收成 5–7 條本地規則（本章）** | 每條有實例、有檢查方式，能驗收 | 只在這份產品有效；人看的那幾條仍靠判斷 | 交給設計與前端、做下一個畫面前 |
| 完整的設計系統（元件庫、token） | 一致性最好 | 一個功能的 PM 做不起，也不該由 PM 做 | 多個團隊共用介面時 |

**為什麼不直接改 index.html？** 最省事，但 Ch 23 的檢查與 Ch 24 的設計回饋都釘了它的 sha256，改了之後 Ch 24 那 14 條回饋就指不到它在講的那一版。另存 states.html，兩版可以並排對照，ui-rules 的每條規則也才能同時引用「違反」與「符合」的截圖。

**為什麼不給倒數或進度百分比？** 模型要跑多久事先不知道（第三節的最長一筆是 15.1 秒），假的倒數比沒有倒數更糟：時間到了還沒好，使用者會以為壞了。所以只說「正在做什麼」，太久時改口並給另一條路。

**為什麼不在載入中放「取消」？** PRD 沒有定義取消這個請求的語意（取消後算不算一次請求、要不要記事件），畫面不自己發明；用「改用表單」代替（ui-rules.md「刻意不做的」）。

## 踩雷集錦

1. **規則寫成口號**：「介面要清楚」「層級要分明」交給前端沒辦法驗收。每條規則都要寫「怎麼檢查」，量不了的寫「人看」，並附一張違反與一張符合的截圖。
2. **只量個數，不量是哪一個**：decline 與 timeout 都只有一個主要按鈕，強調卻放在已經失敗過的「送出」上。斷言要寫「恰好一個，而且是這一個」。
3. **畫面替系統說它沒做的事**：在「系統核對過」裡列「設備符合」，P03 就會被系統背書。只列後端真的做了、而且這一筆通過的檢查。
4. **從一次量測抄門檻**：6 秒來自 v0 難題組的 p95，換到測試集上對 30% 的請求亮起。門檻要寫出依據，依據的條件換了就重量。
5. **好心說出原因**：錯誤訊息補一句「單筆最長 4 小時」對 K31 是對的，但它替還沒定案的 HO-Q15 做了決定。斷言要守住 PRD 刻意的取捨，不只守住錯字。
6. **把討論用的原型拿去試用**：U6 的「請你看一眼設備」會提醒受測者，污染 REQ-08 的量測。原型要寫清楚它是給誰用、回答什麼問題的。

## 進階：請 Claude 依規則審、之後的版本、正式延遲

- **請 Claude 依規則逐條審原型（未實測）。** 選修 A 刻意不呼叫模型，LAB 裡沒有這種審查的凍結輸出。如果你要做，Ch 24 的經驗可以直接搬：只開 Read 的工作階段要在 prompt 裡列出每一張截圖的檔名，並把規則全文（含「怎麼檢查」欄）與 PRD 第 4、6 節交給它。下面的 prompt 是示意，作者沒有跑過：

  ```
  （示意，未實測）工作目錄裡有 ui-rules.md 與這幾張截圖：<逐一列出檔名>。
  請逐條對照 U1～U7，對每張截圖寫：符合／違反／看不出來，違反的寫出畫面上的原文。
  「看不出來」比猜的好；U1、U3 有腳本量測，不要從截圖估數字。
  ```

  拿回來的東西要像 Ch 24 一樣逐條核對：Ch 24 的初稿就曾經從截圖推論「系統知道條件沒被滿足」，那在 v1.0 不成立。
- **v1.1 之後要拿掉一層。** 這份規則只用 PRD v1.0 與交付文件。Ch 29 的 PRD v1.1 改成「assumptions 只記錄不顯示」，照 v1.1 改版時，成功狀態的「AI 替你做的假設」那一層要拿掉（ui-rules.md 審查紀錄第 5 條）。連帶的一件事審查紀錄沒寫：「暫定」標籤是 PM 讀 `assumptions` 原文手填的，假設不再顯示之後，標籤的依據也要換。
- **載入門檻的正式做法。** 試點時用正式呼叫路徑量延遲分布，把「比平常久」設在試點版本的某個百分位，並寫進設定值（和逾時秒數一樣，PRD 第 6 節）。同時要想清楚它和逾時（HO-E11）的關係：提示出現之後多久會直接逾時，畫面要不要預告。
- **HO-Q15 定案之後。** 如果決定 P1、R2、R3 這類只跟使用者自己的句子有關的原因可以說，錯誤狀態就可以分兩種文案；第六節那支斷言要跟著改，不然它會攔下正確的改動。

## 動手練習

1. **改主要按鈕**：在 `$W/btn/` 的 states.html 副本裡，把提案卡的「修改」按鈕從次要樣式改成主要（找 `class: 'secondary', text: '修改'`，把 `'secondary'` 換成 `null`）。先預測哪一項會不通過，再用 `check_states.py --html` 跑。
2. **替追問寫狀態規則**：U5 的三問（發生什麼、留下什麼、下一步）套到 index.html 的 [09_clarify_P08.png](./lab/artifacts/prototype/screenshots/09_clarify_P08.png)：哪一問沒回答？你的修改建議裡，哪些是畫面能改的、哪些屬於 prompt（提示：Ch 24 DF-09 的處理原則是畫面不改模型的字）？
3. **重定門檻**：用第三節那段行內腳本，改成算 testset_v2 的 `duration_ms` 第 80、90 百分位。如果你要讓「比平常久」大約只對一成的請求出現，會設幾秒？寫下這個數字的三個限制。
4. **找第八條規則**：再看一次 Ch 24 的 14 條回饋，找一條沒有被 U1～U7 涵蓋、但下一個畫面也會再犯的錯，照 ui-rules.md 的四欄格式寫成 U8，並寫出怎麼檢查。

<details>
<summary>練習 1、3 的提示</summary>

練習 1：該不通過的是「success P04」那一項，斷言是 `primaries("success P04", ...) == ["確認預約"]`。作者 2026-12-03 實跑時，腳本沒有印出 FAIL 行，而是在 `AssertionError` 之後接著丟出 `IndexError: list index out of range` 整支停掉、沒有最後的統計：那個斷言沒有訊息，`check()` 取訊息第一行時崩潰（`check_prototype.py` 也有同一行寫法）。如果你看到的是 `FAIL success P04…` 與 `15 checks, 14 passed, 1 failed`，表示 LAB 已經修好。兩種結果都說明斷言攔下了改動，差別在檢查工具會不會好好說話。

練習 3：百分位用 `statistics.quantiles` 或自己排序取位置都可以，寫明是哪一種算法（[Ch 18](./18-metrics-dictionary.md) 提醒過 `cost.py` 用線性內插、MET-09 的 SQL 用最近秩）。三個限制至少包括：`claude -p` 路徑、6 個並行、測試集的題目配比不是真實流量。

</details>

## 本章重點整理

- 介面規則要從真實的截圖與回饋收出來，每條寫實例與「怎麼檢查」；U1～U7 只在這份產品有效，不是通用法則。
- 能量的就量：U1（主要按鈕）、U3（間距值種類）由腳本量；量測逼出了 U1 的後半句「而且要是最該做的那件事」。
- 四種狀態各回答不同的問題：空狀態給起點與另一條路、載入中說還沒訂且太久時給出口、錯誤說沒留下結果與下一步、成功分清楚系統核對過的、AI 說的與 AI 猜的。
- AI 功能的成功狀態最危險：只列後端真的做了的檢查，不替系統背書設備；手填的「暫定」要和凍結假資料分開放。
- 門檻要寫依據，依據的量測條件換了就重量：6 秒在測試集上對 30% 的請求亮起。
- 同一條規則可以對產品是改善、對實驗是污染；states.html 給討論用，不給試用。

## 自我檢核

- [ ] 不看本章，寫出 U1～U7 的名稱，並說出哪兩條由腳本量。
- [ ] index.html 的 decline 與 timeout 只有一個主要按鈕，為什麼仍然違反 U1？
- [ ] 「系統核對過」為什麼不列「設備符合」？P04 與 P03 各列幾項，差在哪？
- [ ] K31 的錯誤狀態為什麼只帶日期？逾時與 API 錯誤為什麼給空白表單？
- [ ] 6 秒這個門檻的依據是什麼？為什麼在 testset 上會對 30% 的請求亮起，這個 30% 又不能當成正式產品的預測？
- [ ] 把間距改成 .35rem，`check_states.py` 為什麼仍然 15 項全過？
- [ ] states.html 為什麼不能拿去試用？用一句話說出它和 DF-03 的關係。

## 延伸閱讀

- **[10 Usability Heuristics for User Interface Design](https://www.nngroup.com/articles/ten-usability-heuristics/)** — Jakob Nielsen，Nielsen Norman Group（1994，頁面標示 2026-08-20 更新）
  - **讀哪裡**：十條全讀，特別是 1: Visibility of System Status、3: User Control and Freedom、5: Error Prevention、9: Help Users Recognize, Diagnose, and Recover from Errors
  - **學到什麼**：U5 的三問幾乎是第 1、9 條的落地；第 3 條對應「提案要使用者確認才成立」與每個退路都有「改用表單」
  - **前提知識**：無
- **[Designing Empty States in Complex Applications: 3 Guidelines](https://www.nngroup.com/articles/empty-state-interface-design/)** — Kate Kaplan，Nielsen Norman Group（2021）
  - **讀哪裡**：三條準則：Use Empty States to Communicate System Status、Use Empty States to Provide Learning Cues、Use Empty States to Provide Direct Pathways for Key Tasks
  - **學到什麼**：U7 的三段（說明能做什麼、可以點的例句、改用表單）分別對應這三條
  - **前提知識**：無
- **[Error-Message Guidelines](https://www.nngroup.com/articles/error-message-guidelines/)** — Evan Sunwall、Tim Neusesser，Nielsen Norman Group（2023）
  - **讀哪裡**：Visibility Guidelines、Communication Guidelines、Efficiency Guidelines 三組準則
  - **學到什麼**：錯誤狀態要看得到、講人話、告訴使用者下一步；拿來對照第四節的表，想想 PRD「不說哪一條沒過」的取捨犧牲了使用者什麼、換到什麼
  - **前提知識**：無
- **[Response Times: The 3 Important Limits](https://www.nngroup.com/articles/response-times-3-important-limits/)** — Jakob Nielsen，Nielsen Norman Group（1993，2024-01-31 更新）
  - **讀哪裡**：全文的三個時間界線，以及「Web-Based Application Response Time」
  - **學到什麼**：載入狀態在什麼時間點要給什麼回饋的一般原則；讀完回來看第三節，想想本課為什麼沒有直接抄文中的秒數，而是用自己量的分布
  - **前提知識**：無
- **[People + AI Guidebook](https://pair.withgoogle.com/guidebook/)** — Google PAIR（持續更新）
  - **讀哪裡**：[Trust + Explanations](https://pair.withgoogle.com/guidebook/chapters/trust-and-explanations)、[Errors + Graceful Failures](https://pair.withgoogle.com/guidebook/chapters/errors-and-graceful-failures) 兩章
  - **學到什麼**：AI 出錯時介面怎麼接住、怎麼讓使用者知道該信多少；對應 U6 的三層來源與錯誤狀態
  - **前提知識**：無

這份原型的規則與狀態都是作者看截圖判斷的，還沒有被任何真實的使用方式檢驗過：用鍵盤走得完嗎？對比夠嗎？讀螢幕軟體聽得到狀態變化嗎？真人用起來會卡在哪？下一章用 axe-core、對比計算與鍵盤走查回答前三題，並把第四題寫成一份還沒執行的試用計畫。

→ [Ch 37 — 選修 A：無障礙檢查與試用回饋](./37-accessibility-usability.md)

# Ch 4 — 用 Claude 整理使用者回饋

> **目標**：用 Claude 把 30 則去識別後的回饋拆成逐則觀察、提出主題草稿，再由人合併、拆分、改則數、換代表原句，定案成一張每條都帶 FB 編號的主題表與需求句；並學會現在的配方 P 怎麼讓 Claude 把草稿直接寫成檔案。

> **環境**：macOS 26（Apple Silicon），uv 0.13.1，Python 3.12.15，Claude Code 2.1.333。本章**沒有新的模型呼叫**：Claude 的草稿來自凍結 run `ai/ai_pm/lab/runs/ch04_synthesis`（2026-12-02，配方 P、`claude-opus-5-5`，一次呼叫），定案版是 `lab/artifacts/themes.md`，審查紀錄是 `lab/artifacts/themes-review.md`。本章的指令都在 `ai/ai_pm/lab/` 底下執行；除了第三節在暫存目錄 `/tmp/aipm/ch04` 準備工作目錄、以及選做的那一次模型呼叫，其餘都只讀檔，你跑出來的輸出應該和本章逐字相同。

## 為什麼需要這個？

[Ch 3](./03-deidentify-before-ai.md) 結束時，我們手上有一份可以交給 Claude 的 `data/feedback/deid/batch1.csv`：預約系統這兩個月收到的 30 則回饋，人名、公司、電話都換成了代號。

下週的產品會議上，會有三個人問三個問題：

- 工程主管：「使用者最常抱怨的是哪幾件事？各有幾則？」
- 業務主管：「客戶說明年沒有 AI 就換掉，這件事排第幾？」
- 設計師：「你說手機版很難用，是誰說的？原話是什麼？」

PM 要交出去的不是一段「使用者普遍覺得……」的摘要，而是一張**主題表**：每個主題列出支持它的回饋編號、則數、一兩句逐字的代表原句，和一句「使用者需要…，因為…」的需求句。[Ch 6](./06-starter-card-one-pager.md) 的一頁需求、Ch 12 的洞察卡都從這張表往下寫，任何一句話都要能追回 FB 編號。

Claude 很適合做這件事的前半段：30 則回饋讀一遍、逐則拆開、提出候選主題，一分鐘內交得出草稿。但哪幾則算同一個主題、哪一句最有代表性、哪一則是單一軼事，要由人決定。這一章交出 `artifacts/themes.md`：TH-01～TH-06 六個主題、五則沒有成為主題的回饋，以及從 Claude 草稿到定案的主要修改與理由。

## 先建立直覺：整理衣櫃

整理衣櫃有兩種做法。一種是先去買六個收納箱，貼好「上衣、褲子、外套……」的標籤，再把衣服一件件塞進去；塞到最後總有幾件哪個箱子都不對，只好硬擠進「其他」。另一種是先把衣櫃整個倒空，所有衣服攤在床上，一件一件拿起來看，看著看著自然堆出幾堆：「上班穿的」「只在冬天穿的」「其實一年沒穿的」，最後才替每一堆取名字、決定要什麼樣的箱子。

整理回饋也一樣。先定好「介面、效能、整合、價格、bug」再往裡塞，是買好箱子再硬塞；把 30 則全部拆開攤平、由下而上堆出主題，是倒空衣櫃。

```
  先買箱子再硬塞（預設類別）              先倒出來攤開（由下而上）
  ┌────────┐┌────────┐┌────────┐        FB-01 FB-02 … FB-30   ← 30 則全部攤開
  │ 介面   ││ 整合   ││ 其他   │          │ 拆成 55 條觀察（痛點／請求／稱讚）
  └───▲────┘└───▲────┘└───▲────┘          ▼
      │ 塞      │ 塞      │ 塞不下的      相近的堆在一起 → 命名 → TH-01～TH-06
   FB-xx     FB-xx     FB-06 FB-14 …        │ 堆不起來的 → 單則清單（不丟）
                       （幽靈預約被拆散）    ▼
                                          主題表：支持、則數、原句、需求句
```

右邊那一堆「訂了不用、佔著房間」，在左邊會被拆散到「介面」「其他」裡，因為事先沒人想到要準備這個箱子。這個主題（TH-04 幽靈預約）後來一路走到 Ch 12 的問題陳述。

這個類比有三處失準：

1. **一件衣服只能放一堆，一則回饋可以支持兩個主題。** FB-17 同時抱怨手機流程太長、又想在 Slack 裡一句話訂房，它在 TH-01 和 TH-05 各算一次。
2. **衣服不會互相矛盾，回饋會。** FB-05 說設計師「幾乎都用手機訂房」，同一家租戶的 FB-18 說「大家都是用電腦訂」。衣櫃裡沒有這種事；回饋裡，矛盾本身就是要記下來的資料。
3. **整理衣櫃可以丟東西，整理回饋不行。** 堆不起來的那幾則（bug、價格、單一軼事）不能消失，要列在「沒有成為主題」的清單裡，寫明去處。

> 這一節的機制在 [ai_bdd Ch 9](../ai_bdd/09-rule-files.md) 的「三、規則提取器：說的、罵的、做的」已經講過：把自由文字歸進分類、計數、附原文與出處、保留沒分到類的那一桶再由人審；[AI 應用 練習 A](../ai_applications/practice-a-prompting.md) 的「Level 1 — 基本結構化」練過用 XML tag 把指令和範例分開、會議逐字稿裡沒有 action item 就不准硬編。這裡只補 PM 角度缺的那一塊：**由下而上**讓 Claude 提主題、由人修訂主題表、按回饋編號去重計數、把主題寫成需求句。

ai_bdd Ch 9 的分類表 `signatures.yaml` 是人先寫好的，用正規式比對，對象是 code review 留言；那是「先買箱子」，適合類別已知、要重複跑很多次的情況。使用者回饋的類別事先不知道，所以本章倒過來做。

## 一、先看清楚手上的 30 則

回饋是**合成資料**：作者（寫這門課的 Claude）先定好主題設計與陷阱，再逐則手寫，沒有任何一則來自真實使用者（`data/feedback/README.md`）。先看它的組成：

```bash
uv run python - <<'EOF'
import csv
from collections import Counter
rows = list(csv.DictReader(open("data/feedback/deid/batch1.csv", encoding="utf-8")))
print(len(rows), "則", rows[0]["id"], "～", rows[-1]["id"], rows[0]["date"], "～", rows[-1]["date"])
for col in ("channel", "tenant", "role"):
    print(col, dict(Counter(r[col] for r in rows).most_common()))
print("含換行的則數", sum("\n" in r["text"] for r in rows))
EOF
```

```
30 則 FB-01 ～ FB-30 2026-10-01 ～ 2026-11-28
channel {'app_feedback': 13, 'support_email': 9, 'interview': 4, 'app_store_review': 2, 'sales_note': 2}
tenant {'客戶甲': 8, '客戶乙': 7, '客戶戊': 6, '客戶丁': 5, '客戶丙': 4}
role {'員工': 13, '行政': 7, '主管': 5, 'IT 管理員': 3, '業務': 2}
含換行的則數 7
```

三件事在交給 Claude 之前就該知道：

- **來源不一樣，份量不一樣。** `sales_note` 是我們自己的業務轉述客戶的話（role 是 `業務`），隔了一手；`app_store_review` 是公開評論，常有誇大。這不是說它們不算數，而是讀的時候要帶著這個標籤。
- **客戶甲（北辰設計）有 8 則，最多。** 一家租戶講得多，不代表它的問題最普遍。
- **7 則含換行。** 客服信有署名與聯絡方式，CSV 的一列不等於檔案的一行；用 `wc -l` 數不出 30。

再看幾則後面會反覆出現的原文：

```bash
uv run python - <<'EOF'
import csv
rows = {r["id"]: r for r in csv.DictReader(open("data/feedback/deid/batch1.csv", encoding="utf-8"))}
for i in ("FB-05", "FB-11", "FB-17", "FB-18", "FB-27"):
    r = rows[i]; print(f'{i} {r["channel"]} {r["tenant"]} {r["role"]}：{r["text"]}\n')
EOF
```

```
FB-05 interview 客戶甲 主管：我們的設計師幾乎都用手機訂房，人在工地或客戶那邊臨時要約會議，步驟一多就放棄，想說回公司再訂，回來房間常常已經被訂走了。

FB-11 app_feedback 客戶戊 員工：手機版的房間清單只有房名，看不到容量和設備，要一間一間點進去看。上次點到第三間才找到有螢幕的，後來乾脆改用電腦訂。

FB-17 app_feedback 客戶戊 員工：現在的 booking flow 太 long 了，mobile 上要 click 很多次才 confirm 得到。我們 team 整天都在 Slack，如果可以直接在 Slack 打一句 "book a room for 4 people tomorrow 3pm" 就搞定，efficiency 會好很多。

FB-18 app_feedback 客戶甲 行政：說句公道話，網頁版訂房很順，三步就好。我們公司大家都是用電腦訂，手機版很少人在用，改手機版應該不急。

FB-27 interview 客戶甲 主管：上週五老闆臨時要跟日本客戶視訊，行政幫他訂了 Tokyo，結果視訊設備怎麼接都沒有畫面，客戶在線上乾等了二十五分鐘，老闆當場說年底要換掉這套系統。後來才知道那台設備壞了兩個禮拜，一直沒人報修。（受訪者：人員L）
```

FB-27 是整批裡最有畫面的一則：客戶乾等、老闆當場說要換系統。記住它，第六節會看到它怎麼差點被放大成趨勢。

## 二、為什麼不能一句「幫我整理回饋」

把 CSV 丟給 Claude、打一句「幫我整理這些回饋」，會拿到一段讀起來很順的摘要。問題不在它寫得好不好，而在**它交出來的東西沒辦法檢查**。一句話的指示沒有回答下面五件事，Claude 只好自己決定：

| 沒說清楚的事 | Claude 自己決定的結果 | 下游誰會被卡住 |
|---|---|---|
| 分析單位是什麼 | 以「則」為單位，一則講兩件事只算一件 | FB-17 的 Slack 需求被手機流程蓋掉 |
| 每個說法的出處 | 「多位使用者反映」，沒有編號 | 設計師問「誰說的」，答不出來 |
| 怎麼計數 | 「很多人」「普遍」，或數觀察條數而非回饋則數 | 工程主管問「幾則」，數字不能重算 |
| 原句要不要逐字 | 改寫成更通順的版本 | 引號裡的話使用者沒說過 |
| 沒歸類的怎麼辦 | 不提 | 單則的 bug、價格意見消失 |

本課沒有凍結「一句話」版本的輸出，所以這裡不展示它的結果；上表是我們要在 prompt 裡事先堵住的洞，不是實測。凍結 run 用的 prompt（`runs/ch04_synthesis/prompt.md`）把五件事都寫成了規則。節錄：

```
請用 Read 讀完整個檔案，然後照下面三步整理。只讀檔，不要寫檔、不要執行指令；結果直接寫在回覆裡，全部用繁體中文。

## 第一步：逐則拆觀察

每一則回饋拆成一到多條觀察，每條標類型（痛點／請求／稱讚／其他）。用表格：
（略：表頭）
30 則都要出現；一則講了兩件事就拆成兩列。

## 第二步：提出 3–6 個主題

從觀察歸納主題。每個主題列出：

- 支持：支持這個主題的 FB 編號（同一則只算一次）
- 則數：支持的 FB 數
- 原句：1–2 句代表原句，從 text 逐字複製（不改字、不刪字、不加字），用「」包起來，每句後面緊接著標出處，例如「……」（FB-07）

## 第三步：需求句

每個主題寫一句「使用者需要…，因為…」。
```

（略：開頭交代資料的一段、主題表的格式範例與「沒有歸進主題的回饋」的要求，全文見 `runs/ch04_synthesis/prompt.md`）

每一條規則都對應一個檢查：「30 則都要出現」可以數、「同一則只算一次」可以比對、「逐字複製」可以做字串比對（[Ch 5](./05-grounding-check.md) 的 `trace.py cite` 就是做這件事）。**寫 prompt 時先想好你要怎麼檢查它的輸出**，這是本章最重要的一個習慣。

「痛點／請求／稱讚」三分也不是隨便選的。使用者的請求（FB-06 的「過了 15 分鐘沒人報到，就自動釋放」、FB-12 的「出官方的聊天機器人」）是他們想到的解法，不是問題本身；先把它和痛點分開標，後面寫需求句時才不會把解法照抄進去。

## 三、讓 Claude 交草稿：配方 P 與這次凍結的 run

PM 工作一律用配方 P（[Ch 0](./00-environment-setup.md)）：在只放了必要檔案的工作目錄裡跑 `claude -p`，用 `--setting-sources project` 隔開你個人的設定與 skill。凍結 run 的指令（`runs/ch04_synthesis/command.sh`）：

```bash
cp ai/ai_pm/lab/data/feedback/deid/batch1.csv batch1.csv
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 8 --output-format json --tools "Read,Write,Edit,Bash,Skill" < /dev/null > output.json
```

仔細看會發現它**少了兩個旗標**：`--permission-mode acceptEdits` 和 `--allowedTools`。這是照實保留的歷史：這次 run 是 2026-12-02 跑的，那時配方 P 還沒有這兩個旗標，`-p` 非互動模式下沒有人能按「允許」，所以 prompt 乾脆要求 Claude「只讀檔、結果直接寫在回覆裡」，再由人把回覆存成 `result.md`。MANIFEST 看得出來：

```bash
uv run python - <<'EOF'
import json
m = json.load(open("runs/ch04_synthesis/MANIFEST.json", encoding="utf-8"))
o = json.load(open("runs/ch04_synthesis/output.json", encoding="utf-8"))
print("model", m["model"], "| cli", m["claude_cli"], "| started", m["started"])
print("--permission-mode 在指令裡？", "--permission-mode" in m["command"])
print("跑完後工作目錄的檔案", m["workdir_files_after"])
print({k: m["result"][k] for k in ("num_turns", "duration_ms", "input_tokens", "output_tokens", "permission_denials", "total_cost_usd")})
print("result.md 和 output.json 的 result 欄位一字不差？", open("runs/ch04_synthesis/result.md", encoding="utf-8").read() == o["result"])
EOF
```

```
model claude-opus-5-5 | cli 2.1.333 (Claude Code) | started 2026-12-02T15:39:58+08:00
--permission-mode 在指令裡？ False
跑完後工作目錄的檔案 ['batch1.csv', 'prompt.md']
{'num_turns': 2, 'duration_ms': 59671, 'input_tokens': 24198, 'output_tokens': 6921, 'permission_denials': 0, 'total_cost_usd': 0.2167347}
result.md 和 output.json 的 result 欄位一字不差？ True
```

讀法：工作目錄裡沒有多出任何檔案，Claude 沒有試著寫檔（`permission_denials` 是 0），草稿全在回覆裡；`result.md` 是那段回覆的原文，沒有改過。一次呼叫、2 個 turn（讀檔、回答）、約 60 秒。`total_cost_usd` 約 $0.217 是依官方價目換算的等值金額（Opus 5.5 單價以 2026-11 官方價目為準），用訂閱登入時不會逐次計費。

**你現在要用的配方 P** 多了兩個旗標。`--permission-mode acceptEdits` 讓 Claude 在工作目錄裡寫得進檔案（[KEY_NUMBERS](./lab/KEY_NUMBERS.md) §E 的 `runs/ch00_permissions`：只列 `--tools Read,Write` 時檔案沒有產生、Write 被拒；加了 `acceptEdits` 才寫得出來）；`--allowedTools "Bash(uv run python scripts/*)"` 只放行課程腳本，本章的 prompt 不叫 Claude 執行指令，用不到它，保留是為了和全課同一組旗標。準備工作目錄（會產生新檔，所以放在暫存目錄）：

```bash
W=/tmp/aipm/ch04
mkdir -p "$W/work" && cp data/feedback/deid/batch1.csv runs/ch04_synthesis/prompt.md "$W/work/"
uv run python - "$W/work/prompt.md" <<'EOF'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text(encoding="utf-8")
old = "只讀檔，不要寫檔、不要執行指令；結果直接寫在回覆裡"
new = "不要執行指令；結果寫進這個資料夾的 themes_draft.md（只寫這一個檔），回覆裡只說寫了哪個檔"
assert s.count(old) == 1
p.write_text(s.replace(old, new), encoding="utf-8")
print("改好了：", new)
EOF
ls "$W/work"
```

```
改好了： 不要執行指令；結果寫進這個資料夾的 themes_draft.md（只寫這一個檔），回覆裡只說寫了哪個檔
batch1.csv
prompt.md
```

工作目錄裡只有**去識別後**的 CSV 和 prompt。`data/feedback/raw/` 和 `private/`（代號對照表）絕對不能出現在這裡：工作目錄裡的檔案 Claude 本來就讀得到（凍結 run 沒有 `acceptEdits` 也讀了 `batch1.csv`），讀到的東西都可能進到它的回覆；加了 `acceptEdits` 之後，它還能在這裡寫檔、改檔。然後在工作目錄裡跑：

```bash
cd "$W/work"
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config \
  --no-session-persistence --max-turns 8 --output-format json --tools "Read,Write,Edit,Bash,Skill" \
  --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
```

這一段會呼叫模型，本章不貼它的輸出：作者沒有用這組旗標重跑 ch04，章節裡分析的一律是凍結的 `result.md`。你跑出來的 `themes_draft.md` 會和凍結版不同（主題切法、代表句、甚至則數都可能不同），這是正常的；第五、六節的方法對你的草稿一樣適用。跑完記得 `cd` 回 `ai/ai_pm/lab/`：後面每一段指令都用 `runs/…`、`artifacts/…` 這種相對於 lab 的路徑。

## 四、讀第一步：逐則觀察

拿到草稿，先別急著看主題，先檢查第一步有沒有做完：

```bash
uv run python - <<'EOF'
import re
from collections import Counter
text = open("runs/ch04_synthesis/result.md", encoding="utf-8").read()
step1 = text.split("## 第二、三步")[0]
obs = re.findall(r"^\| (FB-\d+) \| (\S+) \| (.+?) \|$", step1, re.M)
print("觀察列數", len(obs))
print("類型", dict(Counter(t for _, t, _ in obs).most_common()))
per = Counter(fb for fb, _, _ in obs)
print("出現的 FB", len(per), "／30；拆成 2 列以上的", sum(n >= 2 for n in per.values()), "則；最多一則拆成", max(per.values()), "列")
EOF
```

```
觀察列數 55
類型 {'痛點': 36, '請求': 12, '其他': 5, '稱讚': 2}
出現的 FB 30 ／30；拆成 2 列以上的 23 則；最多一則拆成 3 列
```

30 則都在，大部分被拆成兩條以上。抽幾列對照原文（引自 `result.md`）：

```
| FB-17 | 痛點 | 手機上訂房流程長，要點很多次才能確認 |
| FB-17 | 請求 | 在 Slack 用一句自然語言直接訂房 |
| FB-03 | 痛點 | 手機版訂房層級太多，全公司都不滿，給一星 |
| FB-23 | 請求 | 加入 AI 助理（沒有說明具體要解決什麼） |
| FB-23 | 其他 | 客戶以競品為由，表示明年沒有 AI 就考慮換掉（流失風險） |
```

- **FB-17 拆得對。** 中英夾雜的一則被拆成兩件事，後面才能分別進 TH-01 和 TH-05。
- **FB-03 有一處誇大。** 原文是一位商店評論者說「全公司都受不了」，觀察寫成「全公司都不滿」，把一個人的說法寫成了事實。則數沒受影響（它仍只算 1 則），但這種句子如果一路抄進一頁需求，就會變成「整家公司都不滿」。
- **FB-23 處理得好。** 業務轉述的「趕快加 AI」被標成沒有具體問題的請求，風險另外標成「其他」。

觀察這一層，Claude 交出的品質已經相當好；這是它擅長的部分：逐則、細讀、不漏。

## 五、讀第二步：主題由下而上浮現

Claude 提了 6 個主題（T1～T6）和 4 則沒歸進主題的回饋（FB-10、18、23、30）。先做兩件機械的事：則數和它自己列的支持清單對不對得上？和定案版比，差在哪？下面這段腳本自動把草稿的每個主題對到定案版重疊最多的那一個，你拿自己跑出來的 `themes_draft.md` 換掉第一個參數也能用：

```bash
uv run python - runs/ch04_synthesis/result.md artifacts/themes.md <<'EOF'
import re, sys
def themes(path):
    rows = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^\| ((?:T|TH-)\d+) (.+?) \| (FB-[^|]+) \| (\d+)", line)
        if m:
            rows[m.group(1)] = (m.group(2), re.findall(r"FB-\d+", m.group(3)), int(m.group(4)))
    return rows
draft, final = themes(sys.argv[1]), themes(sys.argv[2])
for k, (name, fbs, n) in draft.items():
    a = set(fbs)
    best = max(final, key=lambda f: len(a & set(final[f][1])) / len(a | set(final[f][1])))
    b = set(final[best][1])
    print(f"{k} 則數 {n}／清單 {len(a)}（{'一致' if n == len(a) else '不一致'}）→ {best}  {len(a)} → {len(b)}"
          f"  少算 {','.join(sorted(b - a)) or '—'}  多算 {','.join(sorted(a - b)) or '—'}")
EOF
```

```
T1 則數 7／清單 7（一致）→ TH-01  7 → 8  少算 FB-11  多算 —
T2 則數 6／清單 6（一致）→ TH-03  6 → 5  少算 —  多算 FB-27
T3 則數 5／清單 5（一致）→ TH-04  5 → 5  少算 —  多算 —
T4 則數 5／清單 5（一致）→ TH-02  5 → 5  少算 —  多算 —
T5 則數 4／清單 4（一致）→ TH-05  4 → 4  少算 —  多算 —
T6 則數 2／清單 2（一致）→ TH-06  2 → 2  少算 —  多算 —
```

這是本章的邊界範例，要讀仔細：

- **則數全部和自己的清單一致。** 這次凍結輸出沒有「則數算錯」的錯，12 句代表原句也都逐字存在（這是 Ch 5 用 `trace.py cite` 對同一份草稿跑出的結果，凍結在 `runs/ch05_grounding/cite_claude.txt`：OK 6、WARN 0、FAIL 0）。故意改錯則數、改錯原句的對照組在 Ch 5。
- **錯在清單本身。** T1 少了 FB-11（「一間一間點進去看……乾脆改用電腦訂」，是手機上步驟多到放棄的同一個痛點）；T2 多了 FB-27（設備壞了沒人修，不是「不知道哪間有設備」）。

腳本只能告訴你「草稿和定案哪裡不同」，不能告訴你哪一邊對；定案那一欄是人讀原文判斷的，理由在下一節。換成你自己的草稿時，「少算／多算」是你要回頭讀原文的清單，不是錯誤清單。

**主題從哪裡來的。** 「把零散的紀錄攤開、由下而上分群再命名」這個做法有很長的歷史。親和圖（affinity diagram）通常追溯到日本學者川喜田二郎在 1960 年代提出的 KJ 法（依英文維基百科「Affinity diagram」條目，2026-12-03 查閱；本課延伸閱讀清單沒有收這個出處），UX 研究把它用在一面牆的便利貼上。心理學的主題分析（thematic analysis）由 Braun 與 Clarke 在 2006 年的論文裡整理成六個階段，後來改過名稱；作者網站上的現行名稱是：熟悉資料、編碼（coding）、產生初步主題、發展與審查主題、精修定義與命名、寫成報告。對照本章的分工：

| 主題分析的階段 | 本章誰做 | 產物 |
|---|---|---|
| 熟悉資料、編碼 | Claude（第一步） | 55 條逐則觀察 |
| 產生初步主題 | Claude（第二步） | T1～T6 草稿 |
| 審查主題、定義命名 | 人 | TH-01～TH-06、單則清單 |
| 寫成報告 | 人（Claude 起草需求句） | 主題表與需求句 |

Claude 做得最好的是前兩格：量大、要細、不能漏。後兩格是判斷：「設備壞了」和「不知道有什麼設備」算不算同一件事，取決於你要拿這張表去決定什麼。

## 六、人定案：拆、補、換、刪解法

`artifacts/themes-review.md` 逐條記錄了從草稿到定案的 11 條修改。審查者是作者扮演的 PM（寫這門課的 Claude，不是真人 PM），每一條都寫了依據的 FB 編號。它不是逐字的差異清單：把草稿和定案的原句、需求句兩欄逐格比對，還有幾處小改沒寫進去（T1 第一句原句截短、T1 與 T2 的需求句改寫、T6 的需求句拿掉「設定重複預約」）。審查紀錄寫的是判斷，要看全部差異就直接比對兩份檔案。歸成五類：

**1. 拆：T2 拿掉 FB-27，主題收窄（6 → 5）。** Claude 把「設備資訊不透明」和「設備狀態不可靠」併成一個主題，後者只有 FB-27 一則。FB-27 訂的是對的房間（Tokyo 有視訊設備），問題是設備壞了兩週沒人報修：負責的人（設施維護）和解法都不同。FB-27 移到「沒有成為主題」，標單則。這一節講的是人怎麼定案；怎麼證明每一則都核對過（cite、對照組、逐列填原因的核對表、核對不過標待確認而不刪），是 [Ch 5](./05-grounding-check.md) 的事。

**2. 補：T1 加進 FB-11（7 → 8）。** Claude 只把 FB-11 歸到設備主題；它同時在講手機上找房間要點很多次、最後放棄改用電腦。定案時 FB-11 同時支持 TH-01 和 TH-03。

**3. 拒絕把單則放大成趨勢。** 草稿最後一段是這樣寫的（`result.md` 原文）：

```
另外有一點提醒：FB-23 和 FB-27 都有明確的換系統風險。FB-27 的風險來自 T2（設備故障），所以排優先順序時，T2 可能要比它的則數看起來更重要一些。
```

這是本章最重要的失敗範例。它聽起來很有見地，但它做的事是：拿**一則**訪談裡的「老闆當場說年底要換掉這套系統」去加重一個 6 則的主題。FB-27 是整批最生動的故事，越生動越容易被放大。定案不接受這個建議：流失風險記成要去合約與續約資料核對的訊號，排序留到 [Ch 14](./14-prioritization.md) 用明確的方法做。

**4. 換代表原句：代表問題，不代表解法或單一租戶的數字。** 草稿 T3（幽靈預約）引的是 FB-28「大約三成最後沒有人出現」和 FB-06「能不能設定……就自動釋放？」。前者是一家租戶自己匯出的數字，放在代表句會讓人以為三成是整體比例；後者是使用者提的解法。定案換成描述問題的兩句：

```
「想訂的時段都顯示被訂走，走過去一看根本沒人。」（FB-14）
「系統上全滿，但走一圈有一半是空的。」（FB-22）
```

T2 的兩句也都換了（FB-27 那句隨著 FB-27 拆出去；FB-02 從請求句換成同一則描述痛點的句子），T1、T4、T5 各換了一句，理由都是同一類：選能把痛點和後果一起講出來的那一句。換掉不代表原句錯：FB-21 那句也是逐字的，換成 FB-19（夏令時間結束後時差從 7 小時變 8 小時）是因為它說明了熟手為什麼也會算錯。

**5. 需求句刪掉解法。** 這是最常被忽略的一類。對照草稿和定案：

| 主題 | Claude 草稿 | 定案 |
|---|---|---|
| 幽靈預約 | 使用者需要沒人用的預約能**自動釋放**、**爽約的人看得到**，因為… | 使用者需要在房間實際空著的時候訂得到，因為系統顯示全滿、現場卻沒有人… |
| 跨時區 | 使用者需要系統自動用**每位與會者的當地時間顯示**會議時間，因為… | 使用者需要不必自己換算，就能確定會議在台北和對方當地各是幾點，因為… |
| 聊天工具 | 使用者需要在平常用的 **Teams、Slack、LINE 裡**直接訂房… | 使用者需要在討論會議的當下就把房間訂好、不必切到另一個 app… |

草稿的需求句已經替產品做了設計決定：要做自動釋放、要做在地時間顯示、要做三個聊天工具的整合。需求句的寫法是「使用者需要〔在什麼情境下能做到什麼〕，因為〔做不到會發生什麼〕」，做法留到 [Ch 13](./13-three-solutions.md) 比較三個解法時再選。這和 Jobs to Be Done 的想法一樣：使用者「僱用」產品去完成一件事，回饋裡的「想要 X 功能」要改寫成那件事。

最後確認每一則都有去處，沒有一則同時被當成主題支持又被列進單則清單：

```bash
uv run python - <<'EOF'
import csv, re
from collections import Counter
ids = [r["id"] for r in csv.DictReader(open("data/feedback/deid/batch1.csv", encoding="utf-8"))]
uses, parked = Counter(), set()
for line in open("artifacts/themes.md", encoding="utf-8"):
    cells = line.split(" | ")
    if line.startswith("| TH-"):
        uses.update(set(re.findall(r"FB-\d+", cells[1])))
    elif len(cells) > 2 and "（單則）" in cells[2]:
        parked |= set(re.findall(r"FB-\d+", cells[1]))
print("支持至少一個主題", len(uses), "則；其中支持兩個主題的", sorted(f for f, n in uses.items() if n > 1))
print("沒有成為主題（單則）", len(parked), "則", sorted(parked))
print("沒有去處", sorted(set(ids) - set(uses) - parked) or "無", "｜兩邊都出現", sorted(set(uses) & parked) or "無")
EOF
```

```
支持至少一個主題 25 則；其中支持兩個主題的 ['FB-11', 'FB-17', 'FB-24', 'FB-25']
沒有成為主題（單則） 5 則 ['FB-10', 'FB-18', 'FB-23', 'FB-27', 'FB-30']
沒有去處 無 ｜兩邊都出現 無
```

25＋5＝30。定案版還做了兩件草稿沒做的事：主題編號改成人定的 TH-01～TH-06（後面每一章都沿用，例如幽靈預約一律是 TH-04），以及每個主題多一欄「注意」，寫下則數背後的限制，例如 TH-01 的反例 FB-18 和 FB-05 是同一家租戶，手機訂房的比例要用事件資料確認（Ch 12 會做）。

草稿裡也有沒改、但值得記下的好判斷：FB-18 被看成 T1 的反證而不是支持，Claude 還自己發現 FB-18 和 FB-01、FB-05 同屬客戶甲；FB-23 沒被當成任何主題的支持。審查不是挑錯，是把對的留下、把要判斷的地方判斷完。

## 底層機制：則數自洽，清單卻會錯

為什麼 Claude 的則數全對、清單卻有兩處要改？因為這兩件事的難度完全不同。

- **則數是數自己寫下的清單。** 「FB-01、FB-03、FB-05……」寫完，數一下有幾個，這是對自己輸出的一致性，模型做得穩，腳本也查得到。
- **清單是讀每一則時做的判斷。** 「FB-11 算不算手機步驟多？」「FB-27 和設備資訊是不是同一件事？」這些判斷在 Claude 讀完 30 則、一次寫出整張表的過程中做完。它不會回頭重讀每一則再確認，而且判斷標準取決於「這張表要拿來做什麼」，這件事 prompt 沒告訴它。
- **代表句逐字與否是字串比對，有沒有代表性是判斷。** 前者 Ch 5 的腳本做得到，後者要人讀。

所以分工是這樣切的：**能寫成字串比對或計數的，交給腳本（Ch 5）；要回答「這一則真的在講這個問題嗎」的，留給人。** 把 prompt 寫得更長，可以讓第一類錯誤變少，但不會讓第二類消失，因為第二類的對錯取決於 PM 的目的。

還有一件事屬於資料本身：**則數不是使用者比例。** 回饋是自己找上門的樣本，會寫信的人、會留評論的人本來就偏向不滿意；TH-01 有 8 則，不代表 27% 的使用者覺得手機難用。主題表回答的是「有哪些問題、證據在哪」，「多少人有這個問題」要用事件資料回答（Ch 11、Ch 12 用 `data/events.db`）。

## 對比與取捨

| 做法 | 快不快 | 能追溯嗎 | 會漏掉什麼 | 什麼時候用 |
|---|---|---|---|---|
| 一句「幫我整理回饋」 | 最快 | 不能：沒編號、原句可能被改寫 | 單則、矛盾、則數口徑 | 自己先看個大概，不交給任何人 |
| 預設類別＋腳本歸類（ai_bdd Ch 9 式） | 快、可重複 | 能 | 沒有預先準備箱子的新主題（例如幽靈預約） | 類別已知、每週要跑同一批分類 |
| Claude 由下而上起草＋人定案（本章） | 草稿一分鐘、審查要讀原文 | 能：每條帶 FB 編號 | 審查者偷懶時，草稿的判斷原封不動進定案 | 新一批回饋、類別未知 |
| 全人工親和圖 | 最慢 | 能 | 人累了也會漏，30 則以上很吃力 | 團隊要一起建立共識時 |

為什麼不直接用預設類別？因為事先列出的類別反映的是我們已經知道的事，回饋最有價值的部分恰好是我們不知道的事。為什麼不全交給 Claude、連審查也讓它做？因為審查要回答的是「這張表要拿去決定什麼」，例如 FB-27 該不該加重 TH-03，取決於我們把設備維護算不算這個產品的責任，這是 PM 的取捨。

## 踩雷集錦

1. **把則數當比例**：「TH-01 有 8 則，所以 27% 的使用者覺得手機難用」。回饋是自選樣本，比例要用事件資料量。
2. **讓最生動的那一則決定優先順序**：FB-27 的「老闆當場說年底要換掉這套系統」只有一則。單則要標「1（單則）」，流失訊號去合約資料核對，不拿來加重主題。
3. **需求句裡藏了解法**：「使用者需要自動釋放」已經替工程選好做法。需求句只寫使用者要能做到什麼、做不到會怎樣。
4. **以為腳本全 OK 就是定案**：這次草稿的則數與原句全部通過機械檢查，清單仍有兩處要改。腳本查一致性，不查判斷。
5. **代表句選了單一租戶的數字**：FB-28 的「大約三成」是一家租戶自己匯出的，放在代表句會被讀成整體比例，移到「注意」欄。
6. **把原始資料放進 Claude 的工作目錄**：工作目錄裡的檔案 Claude 都讀得到，配方 P 加了 `acceptEdits` 之後還改得動。只放去識別後的 CSV。

## 進階：重跑、claude.ai 與之後的 skill

**同一份 prompt 重跑會怎樣？** 本章只有一次凍結呼叫，沒有量同一份 prompt 重跑時主題切法變動多少。你自己跑第三節的指令，拿第五節的腳本和定案版比，會看到自己那一次的「少算／多算」。如果你跑兩次，兩份草稿互相比，也是同一支腳本（把第二個參數換成另一份草稿）；兩次都同意的切法比較穩，兩次不同的地方就是要人判斷的地方。

**在 claude.ai 做同一件事。** 開一段新對話、上傳去識別後的 CSV、貼上同一份 prompt。介面上傳的步驟本課未實測，不寫點擊路徑；限制依官方說明（查證日 2026-12-02，事實表 P-20：對話上傳每段最多 20 個檔案）。差別在紀錄：claude.ai 的回覆沒有 `MANIFEST.json`、沒有輸入檔的 sha256，你要自己把回覆存檔、記下日期與模型。消費方案的對話可能被用於改進模型（事實表 D-02，取決於你的隱私設定），這也是 Ch 3 要先去識別的原因之一。

**結構化輸出的變體。** 主題表也可以要求 Claude 輸出 JSON（每個主題一個物件，`support` 是 FB 編號陣列），解析更穩。本章選 Markdown 表格，是因為它就是要交給人看的產物，Ch 5 的 `trace.py cite` 也是讀 Markdown 表格。

**包成 skill。** 這份 prompt 在 [Ch 21](./21-workflow-to-skills.md) 會被包成 `pm-feedback-synthesis` skill，[Ch 22](./22-run-log-versioning.md) 再依本章與練習 A 的人工修改改版。前面幾章先用 prompt 與腳本把方法做熟，知道每一步為什麼存在，再收成 skill。

## 動手練習

1. 不看 `themes.md`，讀 FB-11 原文，寫一句話判斷它該不該支持 TH-01、TH-03 或兩者都支持，再對照定案。
2. 把草稿 T5 的需求句改寫成不含任何特定工具名稱的版本，和定案版比較差在哪。
3. FB-29 想「一次把一整年的都訂起來」。寫兩三句話說明它和 TH-04 幽靈預約的張力，再對照 `themes.md` TH-06 的「注意」欄。
4. 照第三節的現行配方 P 自己跑一次，得到 `$W/work/themes_draft.md`，用第五節的腳本把它和 `artifacts/themes.md` 比較，挑出一個「少算」或「多算」，回原文判斷誰對。

<details>
<summary>提示</summary>

- 第 1 題：問自己「這一則的使用者最後放棄了什麼、為什麼放棄」。
- 第 2 題：先寫「使用者在什麼情境下要做到什麼」，再寫「做不到會怎樣」，最後檢查句子裡有沒有名詞是某個產品或功能。
- 第 4 題：你的草稿主題名稱和編號不會是 T1～T6，腳本會自動配對到重疊最多的 TH；如果配對看起來不合理，那通常表示你的草稿切法和定案很不一樣，值得逐則讀。

</details>

## 本章重點整理

- 整理回饋先把每一則拆成觀察（痛點／請求／稱讚），再由下而上堆出主題；預設類別會讓沒準備箱子的主題（例如幽靈預約）散掉。
- prompt 的每一條規則都要對應一個檢查：30 則都出現、按 FB 去重計數、原句逐字、未歸類的要列出。
- 現行配方 P 要加 `--permission-mode acceptEdits` 才寫得進檔案；2026-12-03 以前的 `ch04_synthesis` 沒有它，草稿在回覆裡、由人存檔，MANIFEST 照實保留。
- 這次草稿的則數與原句都通過機械檢查，錯在清單本身（少 FB-11、多 FB-27），以及把一則軼事建議拿來加重主題。
- 人定案的五個動作：拆、補、拒絕放大單則、換代表句、需求句刪掉解法；每一處修改寫下依據的 FB 編號。
- 則數不是使用者比例；比例要用事件資料量。

## 自我檢核

- [ ] 不看本章，說出一句「幫我整理回饋」沒有回答的五件事，以及每一件會讓下游哪個問題答不出來。
- [ ] 同事說「Claude 的主題表腳本檢查全部 OK，可以直接用」。用本章的例子說明這句話缺了什麼。
- [ ] 把「使用者需要報到機制，因為很多人訂了不來」改寫成合格的需求句。
- [ ] FB-27 為什麼不能加重 TH-03？說出兩個理由（一個關於則數，一個關於問題本身）。
- [ ] 現行配方 P 比 `runs/ch04_synthesis` 的指令多了哪兩個旗標？各自解決什麼問題？工作目錄裡不能放什麼？
- [ ] 想一份你手上的回饋或訪談紀錄：你會先定類別再分，還是先攤開再分？為什麼？

## 延伸閱讀

- **[Doing Reflexive TA](https://www.thematicanalysis.net/doing-reflexive-ta/)** — Virginia Braun、Victoria Clarke，thematicanalysis.net（持續更新）
  - **讀哪裡**：「Six phases for analysis」的六個階段，以及緊接著說明「階段會來回反覆、不是死規則」的那一段。
  - **學到什麼**：第五節分工表裡六個階段名稱的出處；本章的分工是 Claude 做 Coding 與 Generating initial themes，人做 Reviewing、Defining and naming。原始論文是 Braun 與 Clarke 2006 年的〈Using thematic analysis in psychology〉。
  - **前提知識**：無。
- **[Affinity Diagramming for Collaboratively Sorting UX Findings and Design Ideas](https://www.nngroup.com/articles/affinity-diagram/)** — Kara Pernice、Rachel Krause，Nielsen Norman Group（2024）
  - **讀哪裡**：「Steps to Affinity Diagramming」三步與「Dos and Don’ts」。
  - **學到什麼**：人工分群的標準做法；拿來對照 Claude 的主題草稿哪裡分得太粗（T2 把設備資訊與設備故障併在一起）。
  - **前提知識**：無。
- **[The Mom Test](https://www.momtestbook.com/)** — Rob Fitzpatrick，Robfitz Ltd（2013）
  - **讀哪裡**：第 2 章 Avoiding bad data（第 27–46 頁）。
  - **學到什麼**：讚美、「我會用」這類假設性說法、對未來的承諾，都不能直接當需求證據；對應第二節拆觀察時把發生過的事（痛點）和使用者的意見、請求分開標。
  - **前提知識**：無。
- **[Know Your Customers' "Jobs to Be Done"](https://hbr.org/2016/09/know-your-customers-jobs-to-be-done)** — Clayton M. Christensen 等，Harvard Business Review（2016）
  - **讀哪裡**：頁面摘要與摘要裡的退休族換屋案例（全文需訂閱）。
  - **學到什麼**：把「想要 X 功能」改寫成「在什麼情境下想完成什麼事」，就是第六節需求句的寫法。
  - **前提知識**：無。
- **[Reduce hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Basic hallucination minimization strategies」的 Use direct quotes for factual grounding 與 Verify with citations。
  - **學到什麼**：要求每條主題附 FB 編號與逐字原句，就是官方建議的「先抽原文引句再分析」；下一章把它變成可以自動檢查的規則。
  - **前提知識**：無。

主題表定案了，但「12 句原句都逐字存在、則數都對」目前還是我們引用別人跑的結果。下一章用 `trace.py cite` 自己跑這些檢查，並故意把草稿改錯，看腳本抓不抓得到。

→ [Ch 5 — 回到原始資料核對 AI 的分析](./05-grounding-check.md)

# Ch 22 — 執行紀錄與版本管理

> **目標**：把 Part 1–5 每一次 Claude 呼叫與人的定案記成一次一列的 run log（日期、run、站、輸入批次與是否去識別、skill 與版本、產物、人工修改與理由、採用與否）；從 run log 找出兩次審查都改過的地方，把 pm-feedback-synthesis 從 1.0.0 改成 1.1.0；版本號寫在 frontmatter、改了什麼寫進 CHANGELOG、舊版留在 `versions/` 隨時可以回滾；最後用同一批回饋跑新舊兩版並排比較。你會看到新版把清單上的 11 處修改點降到 0，也會看到它帶來的過度拆分與約兩倍的成本，以及為什麼結論是「採用，但要追蹤過度拆分」。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Claude Code 2.1.333。本章**沒有新的模型呼叫**；引用的模型輸出來自凍結的 `runs/ch21_with_skill`、`runs/ch22_v100`、`runs/ch22_v110`（2026-12-03，配方 P、`claude-opus-5-5`），cite 輸出凍結在 `runs/ch22_compare`。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。回饋是**合成**資料；修改點是作者（寫這門課的 Claude，扮演 PM）依事前寫好的清單逐處數的，不是真人 PM。

## 為什麼需要這個？

[Ch 21](./21-workflow-to-skills.md) 把前面各章的做法收成 pm-* skill，之後每一批回饋都會用它們跑。跑過兩三輪，PM 主管一定會拿著兩份主題表來問三件事：

- 「上週那份和這週這份，是同一版 skill 做的嗎？讀的是同一批回饋嗎？」
- 「你說改過 skill 之後比較好。好在哪？跟什麼比？」
- 「新版要是在下一批回饋上出事，退得回舊版嗎？退回去的那份跟原本的一字不差嗎？」

沒有紀錄的話，三個問題都只能憑記憶回答。更麻煩的是第四個問題，沒人會問、但它決定 skill 能不能變好：**定案的主題表裡，哪些地方是人改的、為什麼改？** 人工修改是改 skill 唯一的證據。它們散落在每一份 `*-review.md` 裡，不收攏到同一張表，就看不出哪一種錯一再出現。

這一章交出三份東西：[run-log.md](./lab/artifacts/run-log.md)（31 列，Part 1–5 加練習 B 的四列）、pm-feedback-synthesis 1.1.0 與它的 [CHANGELOG.md](./lab/skills/pm-feedback-synthesis/CHANGELOG.md)，以及新舊兩版的並排比較與決定 [skill-versioning.md](./lab/artifacts/skill-versioning.md)。

## 先建立直覺：商品攝影師的交件紀錄與修圖預設

接案拍商品照的攝影師，修圖靠一組自己調的預設（preset）：白平衡、曝光、對比、銳利度都存在裡面。一批照片匯入、套上預設，再一張一張微調。攝影師請款要附交件紀錄，每交一批記一列：日期、哪個客戶哪天拍的、套了哪個預設的哪一版、手動又調了什麼、為什麼、客戶收了沒有。記錯了不改舊列，另記一列更正。翻紀錄發現連續兩批都得手動把陰影拉亮，就把這一步寫進預設、存成新版，附一句說明改了什麼、為什麼；舊版另存一份，新版出問題可以換回去。預設的名字一直叫「白底商品」，裡面的數值卻換過好幾次，所以紀錄寫的是版本，不是名字。客戶隔年回來說「照去年那批的色調做」，翻紀錄就知道要用哪一版。

```
  商品攝影師                                PM 工作流
  ──────────                                ──────────
  交件紀錄：交一批記一列                    run log：一次執行一列
    記錯不改舊列，另記一列更正                寫錯不改舊列，加一列「更正第 n 列」
  預設名＋版本：套的是哪一版                skill 名＋metadata.version＋sha256：用的是哪一版
  哪個客戶、哪一天拍的那一批                輸入批次＋是否去識別：讀的是哪一批資料
  手動又調了什麼、為什麼                    人工修改與理由
  預設的版本說明：改了什麼、為什麼          CHANGELOG：改了什麼、為什麼、怎麼驗、已知的缺點
  舊版預設另存：新版有問題就換回            versions/1.0.0/SKILL.md：複製回去就是回滾
  隔年追得回去：那批套的是哪一版            哪幾份定案是哪一版 skill、讀哪一份輸入做的
```

這個類比在三個地方失準：

1. **同一個預設套在同一張照片上，結果一模一樣；同一版 skill 跑兩次，輸出不一樣。** 本章的 1.0.0 在同一批回饋上跑了兩次，有兩個主題挑了不同的代表句。版本號釘住的是「指令」，不是「結果」，所以判斷新版有沒有變好之前，要先量同一版自己重跑會差多少。
2. **攝影師的交件紀錄跟著請款走，不記就收不到錢。** PM 的 run log 沒有這種外力逼你記；本章 run log 的第 1–20 列就是事後回填的。
3. **預設改了什麼，看數值就知道，套上去當場看得到效果；skill 改的是文字規則，光讀規則看不出效果。** 所以 skill 的新版要先在同一批輸入上跑過、照事前寫好的清單比過，才決定要不要用（第五節）。

下面橋接的 [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md) 記的是 agent 在過程中做了哪些決定；交件紀錄多記了一件事：每一批套的是哪一版預設。本章兩件都要：每一次 run 做了什麼，用的是哪一版 skill。

> 這一節的機制在 [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md) 的「二、show-me-your-work：一份 TSV」、[SDD 練習 E](../spec_driven_development/practice-e-spec-kit-run.md) 的「觀察記錄框架」、[ai_bdd Ch 6](../ai_bdd/06-workflows-are-grown.md) 的「一、帳本：先記錄，不急著立規則」，以及 [pstack Ch 28](../pstack/28-skill-authoring.md) 的「進階：再往深一層」、[ai_bdd Ch 17](../ai_bdd/17-constitution-and-presets.md) 的「修憲要升版」、[ai_bdd Ch 11](../ai_bdd/11-skill-engineering-skill.md) 的「五、盲測：改造前後，agent 做事有沒有不同」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：PM 每跑一次工作流要記哪些欄位（輸入批次與是否去識別、skill 版本、人工修改與理由、採用與否），以及不一定用 git 的 PM 怎麼替 skill 定版號、留舊版、換版前比較。

各舊章給了什麼：pstack Ch 26 的決策日誌只能追加、證據欄「Never a paragraph」，我們的 run 欄照用這條，每列都要指到一個存在的 `runs/` 目錄。SDD 練習 E 要每跑完一步就記「我改了什麼、為什麼工具沒修好」，那就是我們的「人工修改與理由」。ai_bdd Ch 6 先記帳、到 retro 才決定改規則，對應本章「同一種修改出現兩次才改 skill」。pstack Ch 28 主張技能的 changelog 連負面結果也要記，ai_bdd Ch 17 用 semver 判斷 AI 會讀的參數改動該升哪一版，ai_bdd Ch 11 在同一個任務上比較改造前後。這些都記的是 coding agent 的執行，靠 shell 與 git；本章補的是 PM 那一側的欄位，以及在 claude.ai 上管 skill 版本的做法。

## 一、一次一列：run log 的九欄

欄位照 `skills/pm-workflow/SKILL.md` 第 4 節（Ch 21 寫的 router skill）。每一欄都在回答某個人會問的問題：

| 欄 | 寫什麼 | 誰會問什麼 |
|---|---|---|
| # | 流水號，不重編 | 別的文件要能寫「run log 第 26 列」 |
| 日期 | 取 `MANIFEST.json` 的 `created` | 這是在哪個決定之前還是之後跑的 |
| run | `runs/` 底下的目錄 | 證據在哪；原始輸出、指令、輸入的 sha 都在那 |
| 站 | ST-01～ST-12（[stage-contracts.md](./lab/artifacts/stage-contracts.md)） | 這是流程的哪一步 |
| 輸入批次（去識別） | 「batch1（是）」 | 資料主管：有沒有把沒去識別的東西交給 Claude |
| skill 與版本 | 「pm-feedback-synthesis 1.1.0」；還沒有 skill 時寫「無（只有 prompt）」 | 這份草稿是照哪一版指令做的 |
| 產物 | 連到定案或草稿 | 結果在哪 |
| 人工修改與理由 | 一句話摘要＋審查紀錄的條號 | 改 skill 的依據 |
| 採用 | 是／部分／否／待定 | 定案到底是誰的意見 |

讀 [run-log.md](./lab/artifacts/run-log.md) 時，最有資訊量的是那些不是「是」的列：

- **第 11 列（否）**：`runs/ch12_insights_attempt1`。配方 P 沒給寫檔權限，Write 被拒（MANIFEST 的 `permission_denials` 是 1），Claude 只回了一段摘要。失敗的 run 照樣記，因為它解釋了第 12 列為什麼存在，也讓下一個人不必再踩一次。
- **第 14 列（部分）**：`runs/ch13_options`。Claude 的草稿依評分標準選了 OPT-A，PM 依評分標準的文字改了三格使用者價值，結論翻成 OPT-B。「部分」告訴讀的人：定案的結論不是 Claude 的。
- **第 22、25 列（否，比較用）**：同一版 skill 為了比較而跑，草稿不取代定案。

表上有 31 列，九欄用 `|` 分隔，結構上的錯誤可以交給腳本。寫一支小檢查（存在暫存目錄，不進 LAB）：

```bash
W=/tmp/aipm/ch22
mkdir -p $W
cat > $W/check_runlog.py <<'EOF'
import re, os, sys
from collections import Counter
path = sys.argv[1]
rows = [l for l in open(path, encoding="utf-8") if re.match(r"^\| \d+ \|", l)]
problems, adopt = [], Counter()
for i, l in enumerate(rows, 1):
    c = [x.strip() for x in l.strip().strip("|").split("|")]
    if len(c) != 9:
        problems.append(f"第 {c[0]} 列：{len(c)} 欄，應為 9 欄"); continue
    n, run, batch, used = c[0], c[2], c[4], c[8]
    if int(n) != i:
        problems.append(f"第 {n} 列：編號不連續（應為 {i}），不要插隊或刪列")
    for p in re.findall(r"`(runs/[^`]+)`", run):
        if not os.path.isdir(p):
            problems.append(f"第 {n} 列：{p} 不存在")
    if "（否）" in batch:
        problems.append(f"第 {n} 列：輸入沒有去識別")
    adopt[used.split("（")[0]] += 1
print(f"{path}：{len(rows)} 列；採用 {dict(adopt)}")
for p in problems:
    print("  [FAIL]", p)
print(f"問題 {len(problems)} 個")
sys.exit(1 if problems else 0)
EOF
uv run python $W/check_runlog.py artifacts/run-log.md
```

```
artifacts/run-log.md：31 列；採用 {'是': 21, '否': 4, '部分': 2, '待定': 4}
問題 0 個
```

在副本上加一列寫壞的，看它抓得到什麼：

```bash
cp artifacts/run-log.md $W/run-log-copy.md
echo '| 33 | 2026-12-04 | `runs/ch22_v120` | ST-02 | batch3（否） | pm-feedback-synthesis 1.2.0 | 主題表草稿 | 看起來不錯 | 是 |' >> $W/run-log-copy.md
uv run python $W/check_runlog.py $W/run-log-copy.md
```

```
$W/run-log-copy.md：32 列；採用 {'是': 22, '否': 4, '部分': 2, '待定': 4}
  [FAIL] 第 33 列：編號不連續（應為 32），不要插隊或刪列
  [FAIL] 第 33 列：runs/ch22_v120 不存在
  [FAIL] 第 33 列：輸入沒有去識別
問題 3 個
```

（exit code 是 1。）三個錯都抓到了，但這一列最糟的地方它沒抓到：「人工修改與理由」寫的是「看起來不錯」。這一欄是之後改 skill 的唯一依據，寫成感想就等於沒記。腳本管得了格式與證據在不在，管不了理由寫得具不具體；這一欄要寫成「代表句換成痛點句 ×3」這種數得出來、指得到條號的句子。

## 二、回填、補記與輸入版本

### 紀錄晚了：回填

第 1～20 列是 Ch 22 才回填的：Part 1–4 跑的時候還沒有 run log。回填靠兩樣東西，每一次 run 的 `MANIFEST.json`（日期、模型、指令、每個輸入檔的 sha256、結果）與每一份審查紀錄。run-log.md 的檔頭把回填的限制寫明了：日期取 MANIFEST 的 `created`；Part 2 的功能 run 沒有記開始時間，同一天內照站的順序排，**不代表實際先後**。回填的紀錄可以用，前提是它說清楚自己是回填的、哪些欄位是推出來的。

檔頭還列了「不在表上的 run」（Ch 0 的旗標實驗、Part 6 以後的 run），並寫明是 `ls runs/` 逐一對過的。一份說得出自己**沒記什麼**的紀錄，別人才有辦法核對它有沒有漏。

### 漏記了：補在最後，不插隊

第 28～31 列是練習 B（排會功能，Part 2–3）。回填當下練習 B 由另一條工作線同時在做，沒有列到；發現之後照規則補在最後，不插進第 10 列後面，也不改舊列的編號。這四列的「採用」是「待定」：練習 B 的審查紀錄在寫這幾列時還沒定稿，欄位裡寫明「定稿後加一列摘要，不改這一列」。

審查紀錄用的是同一個原則。[themes-review.md](./lab/artifacts/themes-review.md) 原本有 11 條改動，2026-12-03 Ch 4 驗證時逐格比對，又發現 4 處沒記到，補成第 12～15 條，條號接在 11 之後、前 11 條不動。run log 第 5 列的摘要寫的是「第 1–11 條」；第 14、15 條又是「需求句拿掉解法」，和下一節的規則 A 同一型。

### 輸入版本：草稿讀到的是哪一版

[Ch 15](./15-validation-plan.md) 提過：Claude 起草時讀的 insights.md、options.md、prioritization.md，在那之後被人改過，所以讀者重跑會讀到比 Claude 當時更完整的輸入。run log 一列一個 run，MANIFEST 裡記著每個輸入檔當時的 sha256，兩者合起來就答得出「當時讀的是哪一版」：

```bash
uv run python - <<'EOF'
import hashlib, json, os, re
rows = [l for l in open("artifacts/run-log.md", encoding="utf-8") if re.match(r"^\| \d+ \|", l)]
checked, nosha = 0, []
for l in rows:
    n = l.split("|")[1].strip()
    for r in re.findall(r"`(runs/[^`]+)`", l.split("|")[3]):
        inputs = json.load(open(f"{r}/MANIFEST.json")).get("inputs")
        if not isinstance(inputs, list):
            nosha.append(r); continue
        checked += 1
        changed = [x["lab_path"] for x in inputs
                   if os.path.exists(x.get("lab_path", "")) and x.get("sha256")
                   and hashlib.sha256(open(x["lab_path"], "rb").read()).hexdigest() != x["sha256"]]
        if changed:
            print(f"第 {n} 列 {r}：輸入和現在的檔案不同 → {', '.join(changed)}")
print(f"查了 {checked} 個 run；inputs 不是清單格式、這支沒查的 {len(nosha)} 個")
EOF
```

```
第 8 列 runs/ch06_drafts/starter_card：輸入和現在的檔案不同 → artifacts/themes.md
（略：第 9～20 列，輸入是 themes.md、insights.md、options.md、prd.md 等被人改過的產物，有幾列另含 scripts/trace.py）
第 22 列 runs/ch21_with_skill：輸入和現在的檔案不同 → scripts/trace.py
（略：第 23～27 列同樣是 scripts/trace.py）
第 31 列 runs/practice_b/options：輸入和現在的檔案不同 → artifacts/practice-b/problem-statement.md, artifacts/practice-b/poc-report.md
查了 23 個 run；inputs 不是清單格式、這支沒查的 15 個
```

這是作者 2026-12-03 跑的結果；LAB 之後還會被其他章節修改，你跑出來的清單可能更長。大部分「不同」是預期中的：產物被人審過、改過，本來就是流程的目的。要留意的是腳本，第 22～27 列的 run 之後 `scripts/trace.py` 改過，那 Ch 21–22 的 cite 結果還算數嗎？重跑一次、和凍結的輸出比：

```bash
for v in v100 v110; do
  uv run python scripts/trace.py cite runs/ch22_$v/workdir_after/themes-draft.md --csv data/feedback/deid/batch1.csv > $W/cite_$v.txt
  echo "exit=$?" >> $W/cite_$v.txt
  tail -n +2 runs/ch22_compare/cite_$v.txt | diff - $W/cite_$v.txt && echo "$v 和凍結的 cite 輸出相同"
done
```

```
v100 和凍結的 cite 輸出相同
v110 和凍結的 cite 輸出相同
```

（凍結檔的第一行是指令本身，所以用 `tail -n +2` 跳過。）工具改了，結果沒變，這次比較仍然成立。沒有 sha，我們連「要不要重跑」都不知道。另外 15 個 run 的 MANIFEST 用別的欄位記 sha（功能 run 記 `prompt_sha`、`calendar_sha` 這類逐檔欄位（排會的 run 是 `freebusy_sha` 等），觸發測試記 `input_sha256`，`runs/ch05_grounding` 的 `inputs` 是對照表），這支腳本沒有讀；要查它們得改讀那些欄位。MANIFEST 的格式不統一，是這門課 LAB 自己的毛病，你自己的 run 最好從第一天就固定一種寫法。

## 三、從重複的人工修改找出要改的地方

run log 第 5 列（Ch 4，batch1）與第 7 列（練習 A，batch2）是同一份 prompt 在兩批不同回饋上的結果。把兩份審查紀錄逐條排在一起，一大半的改動是同一種。CHANGELOG 把它們歸成三條規則：

| 規則 | 內容 | Ch 4 審查的條號 | 練習 A 審查的條號 |
|---|---|---|---|
| A | 代表句與需求句只講問題，不講做法；痛點和請求混在一起就拆開 | 2、6、7、8、9 | 1、8 |
| B | 不放大單則與誇大；二手轉述的解法不算支持；性質不同的單則不湊成主題；不排優先順序 | 3、「沒改、但值得記下的」第 1 點 | 2、3、6、7 |
| C | 主題要窄（負責人不同就拆）；主題表加「注意」欄；未歸類的寫成 cite 查得到的表 | 1、11 | 4、7、10 |

三個刻意的取捨：

1. **只收兩次都出現的。** Ch 4 第 4 條（支持清單漏了 FB-11）、練習 A 第 9 條（一則業務轉述的解讀）只出現一次，是個別判斷，寫成規則等於替某一批資料寫答案。這就是 ai_bdd Ch 6 帳本的做法：先記，重複了才立規則。
2. **規則裡不寫 FB 編號。** 寫進去，skill 就帶著 batch1 的答案去讀下一批。
3. **判斷題不硬塞進規則。** Ch 4 第 5 條把代表句換成「把痛點和後果一起講」的那一句，那是「哪一句比較有代表性」的判斷，不是問題與做法之分，沒有算進規則 A。（第六節會看到同型的問題在新版又出現。）

### 先寫清單，再跑

「人工修改點有沒有減少」是判斷新版好不好的主要依據。看過輸出再決定數什麼，很容易只數新版改善的那幾項。所以作者在跑任何比較之前，先寫好 [skill-review-checklist.md](./lab/artifacts/skill-review-checklist.md)：C1～C8 是 1.1.0 想減少的錯（代表句是請求句、需求句寫進解法、主題混了性質不同的問題……），C9（cite FAIL）、C10（支持清單列了不該列的）是對照項，新版沒有針對它們。清單的檔頭記了寫好的時間（2026-12-03 01:42）與定稿時的 sha256：

```bash
shasum -a 256 artifacts/skill-review-checklist.md | cut -c1-12
```

```
959094056465
```

和 [skill-versioning.md](./lab/artifacts/skill-versioning.md) 第 2 節記的 `959094056465b52a…` 相同。要誠實說清楚它證明了什麼：sha 只證明清單在記錄之後沒被改過，「在跑之前寫好」是作者自己的紀錄，檔案本身證明不了。能補強的是每一處都列了位置，別人可以拿同一份清單重數。

## 四、版本號、CHANGELOG 與舊版

### 版號怎麼升

CHANGELOG 的檔頭定了這個 skill 的規則：只改說明文字或修錯升 patch；加規則或改輸出格式升 minor；改了輸入或輸出的合約、下一站讀不了升 major。

1.1.0 加了三條規則、主題表多一欄「注意」、未歸類從條列改成表。輸出格式變了，為什麼不是 major？因為**下一站讀得懂**：ST-03 的 `trace.py cite` 照樣讀新格式（第二節重跑的 `$W/cite_v110.txt` 寫著 `總計：OK 14、WARN 0、FAIL 0`），欄位只多不少。對照 [ai_bdd Ch 17](../ai_bdd/17-constitution-and-presets.md) 的修憲規則：把 `acceptance_format` 改成另一個值算 major，因為已經寫好的產物會一夕之間不合規。這裡沒有這種事，已經定案的 themes.md 不會因為 1.1.0 而變成錯的。判斷的依據是**下游會不會壞**，不是改動的行數。

版本號放在 SKILL.md frontmatter 的 `metadata.version`。Agent Skills 規格的 `metadata` 欄位是「字串鍵對字串值」的對照表，範例裡就放了 `version`（2026-12-03 對照 agentskills.io 規格頁的 metadata field 段）。值要是字串，所以一律加引號：`1.0` 這種兩段的版號不加引號，YAML 會讀成數字。帶著這個欄位的 skill 在 Claude Code 照樣被載入與叫用（`runs/ch22_v110` 的 MANIFEST：`skills_seen_at_init` 與 `skill_calls` 都有 pm-feedback-synthesis）。

```bash
grep -n 'version:' skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md skills/pm-feedback-synthesis/SKILL.md
shasum -a 256 skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md skills/pm-feedback-synthesis/SKILL.md | cut -c1-12
```

```
skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md:5:  version: "1.0.0"
skills/pm-feedback-synthesis/SKILL.md:5:  version: "1.1.0"
a90bfc2a3ad7
2d3c6ef320db
```

### 版本號會說謊，sha 不會

版本號是人寫的標籤。有人改了 SKILL.md 卻忘了升版，標籤就不再代表內容。路徑也一樣：MANIFEST 記的 `lab_path` 是「當時從哪裡複製」，那個路徑上的檔案之後可能換了內容。對三個 run 檢查一次：

```bash
uv run python - <<'EOF'
import hashlib, json, glob
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
here = {sha(p): p for p in glob.glob("skills/pm-feedback-synthesis/**/SKILL.md", recursive=True)}
for r in ["ch21_with_skill", "ch22_v100", "ch22_v110"]:
    s = json.load(open(f"runs/{r}/MANIFEST.json"))["skills_in_project"][0]
    now = "相同" if sha(s["lab_path"]) == s["sha256"] else "已經不同"
    print(f"{r}：記的 {s['lab_path']}（{s['version']}）→ 那個路徑現在的內容{now}；"
          f"同 sha 的檔案在 {here.get(s['sha256'], '找不到')}")
EOF
```

```
ch21_with_skill：記的 skills/pm-feedback-synthesis/SKILL.md（1.0.0）→ 那個路徑現在的內容已經不同；同 sha 的檔案在 skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md
ch22_v100：記的 skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md（1.0.0）→ 那個路徑現在的內容相同；同 sha 的檔案在 skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md
ch22_v110：記的 skills/pm-feedback-synthesis/SKILL.md（1.1.0）→ 那個路徑現在的內容相同；同 sha 的檔案在 skills/pm-feedback-synthesis/SKILL.md
```

第一行是真實的邊界案例：Ch 21 跑的時候，`SKILL.md` 這個路徑放的是 1.0.0；改版之後同一個路徑放的是 1.1.0。只看路徑，會以為 Ch 21 用的是新版。路徑像預設的名字，改版之後名字沒變、內容變了；sha 才分得出是哪一版。所以 run log 寫版本號給人讀，MANIFEST 記 sha 給機器核對，兩個都要。

### CHANGELOG 寫什麼

[CHANGELOG.md](./lab/skills/pm-feedback-synthesis/CHANGELOG.md) 的 1.1.0 那一段分四塊：**改了什麼**（三條規則、輸出格式、第五步自查；description 沒改，因為 Ch 21 的觸發測試 15 句全對）、**為什麼**（上一節那張表，每條規則對回兩份審查紀錄的條號）、**怎麼驗**（同一批輸入、新舊各跑一次、用事前寫的清單數）、**已知的缺點**（規則文字裡的例子取自 batch1、batch2 本身）。最上面還有一段「未發布：下一版候選（沒有實跑）」，對應 Keep a Changelog 的 Unreleased：想到的改法先寫下來，標明還沒驗。

### 回滾：把舊版複製回去

舊版完整保留在 `versions/1.0.0/SKILL.md`。在暫存目錄模擬一個專案，裝上 1.1.0，再回滾：

```bash
rm -rf $W/proj && mkdir -p $W/proj/.claude/skills
cp -R skills/pm-feedback-synthesis $W/proj/.claude/skills/
S=$W/proj/.claude/skills/pm-feedback-synthesis
grep 'version:' $S/SKILL.md
cp $S/versions/1.0.0/SKILL.md $S/SKILL.md
grep 'version:' $S/SKILL.md
uv run python - "$S/SKILL.md" <<'EOF'
import hashlib, json, sys
got = hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()
pinned = json.load(open("runs/ch22_v100/MANIFEST.json"))["skills_in_project"][0]["sha256"]
print("回滾後", got[:12], "｜ch22_v100 釘的", pinned[:12], "｜相同" if got == pinned else "｜不同")
EOF
```

```
  version: "1.1.0"
  version: "1.0.0"
回滾後 a90bfc2a3ad7 ｜ch22_v100 釘的 a90bfc2a3ad7 ｜相同
```

「退回去的跟原本的一字不差嗎？」現在答得出來：sha 相同。真的回滾時，CHANGELOG 要記一筆（哪天、為什麼、退到哪一版），run log 之後的列寫 1.0.0。

### 不用 git 的版本管理：claude.ai 上的 skill

很多 PM 不用 git，skill 是上傳到 claude.ai 用的。下面只用 [事實表](./lab/facts/claude-ai-facts.md) 有記的說法，**本課沒有實測 claude.ai 的上傳與回滾**：

- 上傳的是 ZIP，ZIP 的根是 skill 資料夾本身，資料夾名要和 skill 名一致（S-10、S-11）。所以**版本號放在 ZIP 檔名，不能放在資料夾名**。
- 清單上的 skill 可以下載、刪除；刪除後重新上傳檔案可以加回（S-22）。回滾就是刪掉現在這版、上傳舊版的 ZIP，前提是舊版的 ZIP 你自己留著。個人 skill 在 claude.ai 有沒有版本歷史：未查證。
- Team／Enterprise 分享出去的 skill，你更新之後，對方下次使用時自動拿到新版（S-18）。對方不一定知道換了版，所以版本號要寫在 SKILL.md 裡，換版要另外通知。
- 介面路徑：說明中心的 skill 文章寫的是 Customize > Skills；另一篇 2026-12-02 更新的說明寫側欄的 Customize 已改名為 Plugins（Free、Pro、Max、Ultra 已上線，Team 自 2026-11-30 起逐步推出，Enterprise 在之後幾週），兩個名稱都可能看到；新版頁面的上傳按鈕名稱未查證（O-03、O-04）。

本機做得到的是打包。每一版各打一個 ZIP，只放 SKILL.md（CHANGELOG 與 `versions/` 留在本機）：

```bash
rm -rf $W/releases && mkdir -p $W/releases
for v in 1.0.0 1.1.0; do
  src=skills/pm-feedback-synthesis/SKILL.md
  [ $v = 1.0.0 ] && src=skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md
  rm -rf $W/pkg && mkdir -p $W/pkg/pm-feedback-synthesis
  cp $src $W/pkg/pm-feedback-synthesis/SKILL.md
  (cd $W/pkg && zip -qr $W/releases/pm-feedback-synthesis-$v.zip pm-feedback-synthesis)
done
ls $W/releases
unzip -l $W/releases/pm-feedback-synthesis-1.1.0.zip
```

```
pm-feedback-synthesis-1.0.0.zip
pm-feedback-synthesis-1.1.0.zip
Archive:  $W/releases/pm-feedback-synthesis-1.1.0.zip
  Length      Date    Time    Name
---------  ---------- -----   ----
        0  12-03-2026 03:04   pm-feedback-synthesis/
     6136  12-03-2026 03:04   pm-feedback-synthesis/SKILL.md
---------                     -------
     6136                     2 files
```

（日期時間是作者打包的時間，你的會不同。）`releases/` 這個資料夾就像攝影師另存舊版預設的地方：每一版一個 ZIP，檔名帶版號，旁邊放 CHANGELOG。沒有 git 也一樣能回答「上個月用的是哪一版」。

## 五、同一批輸入，新舊兩版並排

比較的設計：同一句任務文字（「整理 batch1.csv 這批使用者回饋」）、同樣的工作目錄內容，差別只有 `.claude/skills/pm-feedback-synthesis/SKILL.md` 的版本。1.0.0 在 batch1 上跑了兩次（Ch 21 的 `runs/ch21_with_skill` 與這裡的 `runs/ch22_v100`），兩次之間的差異就是**雜訊底線**：什麼都沒改也會有的變化。新版的改善要超過它才算。

先從三個 MANIFEST 讀出執行面的數字：

```bash
uv run python - <<'EOF'
import json
print(f"{'run':22}{'版本':7}{'skill sha':14}{'turns':>6}{'秒':>6}{'輸出token':>10}{'等值成本':>9}")
for r in ["ch21_with_skill", "ch22_v100", "ch22_v110"]:
    m = json.load(open(f"runs/{r}/MANIFEST.json"))
    s, res = m["skills_in_project"][0], m["result"]
    print(f"{r:22}{s['version']:7}{s['sha256'][:12]:14}{res['num_turns']:>6}"
          f"{res['duration_ms']/1000:>6.0f}{res['output_tokens']:>10}{res['total_cost_usd']:>9.4f}")
EOF
```

```
run                   版本     skill sha      turns     秒   輸出token     等值成本
ch21_with_skill       1.0.0  a90bfc2a3ad7       7    51      5424   0.2472
ch22_v100             1.0.0  a90bfc2a3ad7       7    56      6114   0.2650
ch22_v110             1.1.0  2d3c6ef320db      10   115     12663   0.5108
```

（等值成本是 `total_cost_usd`，以 2026-11 官方價目為準換算的美元；用訂閱登入時不會逐次計費。）

再看主題怎麼切。這支只讀三份凍結的草稿，數每個主題的則數、代表句出自哪一則、哪些回饋沒進任何主題：

```bash
uv run python - <<'EOF'
import re
ALL = {f"FB-{i:02d}" for i in range(1, 31)}
def themes(path):
    out = {}
    for l in open(path, encoding="utf-8"):
        if re.match(r"^\| T\d", l):
            c = [x.strip() for x in l.strip().strip("|").split("|")]
            out[c[0][:2]] = (set(re.findall(r"FB-\d+", c[1])), re.findall(r"」（(FB-\d+)）", c[3]))
    return out
runs = {"1.0.0 第一次": "ch21_with_skill", "1.0.0 第二次": "ch22_v100", "1.1.0": "ch22_v110"}
T = {k: themes(f"runs/{r}/workdir_after/themes-draft.md") for k, r in runs.items()}
for k, t in T.items():
    used = set().union(*(s for s, _ in t.values()))
    print(f"{k}：沒進主題 {len(ALL - used)} 則 {' '.join(sorted(ALL - used))}")
    print("   " + "  ".join(f"{n}={len(s)}則({'、'.join(q)})" for n, (s, q) in t.items()))
a, b = T["1.0.0 第一次"], T["1.0.0 第二次"]
print("1.0.0 兩次的支持清單逐主題相同：", all(a[n][0] == b[n][0] for n in a))
EOF
```

```
1.0.0 第一次：沒進主題 4 則 FB-10 FB-18 FB-23 FB-30
   T1=7則(FB-01、FB-05)  T2=6則(FB-02、FB-11)  T3=5則(FB-22、FB-28)  T4=5則(FB-04、FB-21)  T5=4則(FB-09、FB-12)  T6=2則(FB-15、FB-29)
1.0.0 第二次：沒進主題 4 則 FB-10 FB-18 FB-23 FB-30
   T1=7則(FB-01、FB-08)  T2=6則(FB-02、FB-11)  T3=5則(FB-28、FB-14)  T4=5則(FB-04、FB-21)  T5=4則(FB-09、FB-12)  T6=2則(FB-15、FB-29)
1.1.0：沒進主題 8 則 FB-08 FB-09 FB-10 FB-13 FB-18 FB-23 FB-27 FB-30
   T1=5則(FB-01、FB-05)  T2=5則(FB-02、FB-07)  T3=5則(FB-04、FB-21)  T4=5則(FB-14、FB-26)  T5=2則(FB-15、FB-29)  T6=3則(FB-12、FB-17)
1.0.0 兩次的支持清單逐主題相同： True
```

（T 編號是各草稿自己的順序：1.1.0 的 T3 是跨時區、T4 是佔房，T5 是週期性會議、T6 是聊天工具，兩組都和 1.0.0 對調了。）1.0.0 的兩次，支持清單逐主題完全相同，代表句只有 T1、T3 各換了一句。雜訊底線很低。

最後是作者依清單逐處數的修改點（全文與每處位置在 skill-versioning.md 第 3 節）：

| 項目 | 1.0.0（Ch 21） | 1.0.0（Ch 22 重跑） | 1.1.0 |
|---|---|---|---|
| C1 代表句是請求句或解法 | 4 | 4 | 0 |
| C2 代表句是單一租戶數字、誇大、極端故事 | 1 | 1 | 0 |
| C3 需求句寫進解法或指定工具 | 4 | 4 | 0 |
| C5 主題混了性質不同的問題 | 1 | 1 | 0 |
| C8 未歸類的沒寫成 cite 查得到的表 | 1 | 1 | 0 |
| C4、C6、C7 | 0 | 0 | 0 |
| **C1～C8 小計** | **11** | **11** | **0** |
| C9 cite FAIL、C10 不該列的支持（對照） | 0 | 0 | 0 |

1.0.0 兩次都是 11，而且落在同樣的位置（例如 C1 都是 T5 的 FB-09「希望能在 Teams 裡直接訂。」與 FB-12「可以出官方的聊天機器人嗎？」這類請求句）。1.1.0 是 0，差距遠大於雜訊底線。對照項 C9、C10 三份都是 0，差異不像是重跑的隨機性造成的。

## 六、決定：採用，但要追蹤過度拆分

只看上表會直接換版。可是讀 1.1.0 的草稿時，PM 會動手改的地方不只清單上那十項。下面四處是**看過輸出之後**才列的，所以不和上表的 0 相加，也不能拿來跟 1.0.0 比（1.0.0 沒有用同樣的眼光找過）：

| # | 1.1.0 的草稿 | PM 會怎麼改 | 和哪條規則有關 |
|---|---|---|---|
| N1 | FB-08（手機版編輯按鈕藏在第三層）拆成單則 | 併回 T1，它就是「手機上步驟多、找不到」 | 規則 C 的「主題要窄」用過頭 |
| N2 | FB-13（時段格子太小點錯）拆成單則 | 同上，併回 T1 | 規則 C 用過頭 |
| N3 | FB-09（業務轉述）整則移出聊天工具主題 | 它描述的情境（聊到一半跳出去訂房、回來忘了要邀誰）正是那個主題的痛點，該留；只有轉述的做法不算 | 規則 B 被讀成「業務轉述一律不算」 |
| N4 | 聊天工具主題的代表句選了 FB-17 講「booking flow 太長」的半句 | 換成同一則講 Slack 的半句：代表句要代表主題，不是代表這一則 | 規則 A 沒說代表句要和主題對得上 |

N1～N3 是同一種偏移：規則把一個方向的錯（主題太寬、轉述被當支持）壓下去，草稿就往反方向偏（主題太窄、該算的不算）。上一節的輸出看得到結果：沒進主題的從 4 則變 8 則，T1 從 7 則掉到 5 則，而定案 [themes.md](./lab/artifacts/themes.md) 的 TH-01 是 8 則，連 FB-08、FB-13 都在。**這種偏移在清單上看不到，因為清單是照舊版的錯寫的。** 這是本章最重要的失敗範例：事前寫好的清單擋得住「挑對自己有利的項目數」，擋不住「新版犯了舊版沒犯過的錯」。

另外兩個代價都寫下來：輸出 token 從 6114 到 12663、等值成本從 0.2650 到 0.5108，約兩倍；時間從約 56 秒到約 115 秒（多了自查與第二次 cite）。以一批回饋整理一次的頻率，這不是決策因素，但不寫就沒人知道。

### 決定與它的條件

skill-versioning.md 第 5 節的決定，也是 run log 第 26 列的「採用」欄：

- **採用 1.1.0。** 清單上的 11 處是兩次人工審查都改過、1.0.0 每次都會再犯的錯，新版把它們消掉；代價是 PM 要多看一眼過度拆分。照 [stage-contracts.md](./lab/artifacts/stage-contracts.md)，ST-03 本來就由人決定「哪些單則不成主題」，N1～N3 會在那一步被抓到。
- **不回滾，但寫好回滾條件。** 下一批回饋上如果過度拆分變多（例如單則超過一半），把 `versions/1.0.0/SKILL.md` 複製回 `SKILL.md`，CHANGELOG 記一筆。條件要在看到下一批結果之前寫，理由和清單一樣。
- **下一版候選先寫進 CHANGELOG 的「未發布」，不實跑。** 規則 B 改寫成「業務轉述的使用者情境照算支持，只有轉述的做法不算」；規則 C 補「同一種問題的不同畫面細節放在同一個主題」；規則 A 補「代表句要和主題對得上」；改之前先把 N1～N4 加進清單。

### 11 → 0 是最佳情況

最該寫在決定旁邊的限制是**樣本內**。batch1 是規則 A、B、C 的來源之一（Ch 4 的審查就是審 batch1）；更直接的是，1.1.0 的規則文字裡舉的例子就取自這兩批：「全公司都…」是 batch1 一則商店評論的原話，「每週浪費一整天」來自 batch2，「設施維護、bug、價格、帳號」正是 batch1 沒成主題的那幾類。規則沒寫 FB 編號，但模型讀到這些例子，等於拿到了 batch1 的部分答案。所以 11 → 0 是 batch1 上的最佳情況，在規則沒看過的一批上不會這麼乾淨。要知道新版在新資料上好多少，得拿一批規則沒看過的回饋（例如 Final Project 的 final_batch）跑新舊兩版；這一輪沒有跑。

其他限制：1.1.0 只跑了一次，只能說「差距遠大於 1.0.0 自己的重跑差異」，不能說它每次都是 0；數的人也是寫規則的人，計數不是盲評。

## 底層機制：一次 run 的輸出由什麼決定

```
  任務文字（prompt.md）  ─┐
  SKILL.md（sha 釘住）   ─┤
  輸入檔（逐檔 sha）     ─┼──▶ claude -p（模型 ID、CLI 版本、旗標）──▶ 草稿
  工作目錄的其他檔案     ─┘           │
                                     └─ 沒有釘住的：模型每次取樣不同、
                                        CLI 注入的執行日期（Ch 0）
```

MANIFEST 把左邊四樣與中間的設定全部記下來，run log 用一列指到它。右下角那兩樣記不住，也釘不住。所以這門課說的「可重現」不是「重跑得到一字不差的輸出」，而是**輸出不同的時候，說得出差異可能來自哪裡**：指令變了（sha 不同）、輸入變了（輸入 sha 不同）、工具變了（trace.py 的 sha 不同），還是三者都沒變、只是重跑（那就是雜訊底線）。第五節的比較能成立，是因為前三者只有 SKILL.md 不同，第四者另外量過。

## 對比與取捨

| 做法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 不記，靠聊天紀錄 | 零成本 | 說不出哪一版、改了什麼；人工修改散在各處，看不出重複 | 一次性的探索 |
| 只存產物檔案 | 結果都在 | 不知道哪一份是 Claude 寫的、哪一份是人改的 | 沒有要改進流程時 |
| **run log 一次一列＋MANIFEST（本章）** | 每列指得到證據；人工修改收在同一欄，重複的看得出來 | 要紀律，晚了就得回填；理由欄寫不具體就失效 | 同一個流程會反覆跑、要改 skill |
| 全自動 trace（每次呼叫都記） | 不漏 | 記不到人改了什麼、採不採用，而那正是改 skill 的依據 | 上線後的功能呼叫（Ch 10 的呼叫紀錄、Ch 19 的事件） |

版本的保留方式有四種：原地覆寫 SKILL.md（回滾不了，不要用）、`versions/<版號>/` 資料夾加 CHANGELOG（本章，有沒有 git 都能用，回滾後 sha 可核對）、git tag（工程師、skill 在 repo 裡）、claude.ai 上傳加本機留每版 ZIP（刪掉再上傳舊 ZIP，S-22，未實測）。

**為什麼不全部交給 git？** git 的歷史能回答「哪一版」，回答不了「這次 run 用了哪一版、人改了什麼、採不採用」，那些要靠 run log。而且 skill 上傳到 claude.ai 之後就離開 git 了。`versions/` 資料夾不依賴任何工具，有 git 時兩者並用。

**為什麼不讀兩份草稿、憑感覺說哪份好？** 1.1.0 的草稿讀起來確實比較乾淨，可是「比較乾淨」裡就藏著過度拆分。事前寫好的清單讓比較可以重數，清單外的新錯另外列，兩者不混在一起。

## 踩雷集錦

1. **只記成功的 run**：第 11 列 Write 被拒、什麼都沒寫出來，照樣是一列。少了它，第 12 列的指令為什麼和別人不一樣就沒人說得清。
2. **改了 skill 不升版**：版本號是人寫的標籤，忘了升就說謊。MANIFEST 記 sha，核對時以 sha 為準；`ch21_with_skill` 的路徑現在指到 1.1.0，只有 sha 認得出它用的是 1.0.0。
3. **一次的修改就寫成規則**：Ch 4 第 4 條、練習 A 第 9 條都只出現一次，寫進 skill 等於替某一批資料寫答案。重複了才立規則。
4. **只數新版改善的那幾項**：清單照舊版的錯寫，新版的新錯（N1～N3 過度拆分）在清單上永遠是 0。清單數完，還要讀一次新版的輸出，把清單外的修改另外列。
5. **用規則的來源批次驗證規則**：batch1 既是規則的來源，又是比較用的輸入，11 → 0 因此偏樂觀。結論旁邊要寫「樣本內」，並說要用哪一批才驗得了。
6. **回頭改舊列、插隊補列**：練習 B 的四列漏記，補在第 28～31 列，不插到前面。審查紀錄的補記也是接在第 11 條之後。改舊列會讓所有「第 n 列」的引用失效。

## 進階：再往深一層

- **讓 router skill 寫 run log**。`skills/pm-workflow/SKILL.md` 第 4、5 節把本章的欄位規則與「從 run log 改 skill」的五步寫成了 skill，每跑完一站就加一列。skill 沒有規定誰填哪一欄；我們建議 Claude 起草那一列，人填「人工修改與理由」與「採用」。理由欄要人寫，因為那是人改的。
- **Claude 在回覆裡提出的疑慮也要有地方記**。`runs/ch22_v100` 與 `runs/ch22_v110` 的回覆都提醒「FB-06 的分機 2305 沒遮掉」（`ch22_v100` 另外點名 FB-08 的「轉 315」）。[Ch 3](./03-deidentify-before-ai.md) 刻意保留分機（租戶已換代號，單獨的分機認不出是誰），所以 PM 不必改，但這個「看過、決定不改、理由是什麼」現在的 run log 沒有欄位放。動手練習第 2 題會補上。
- **規則反過來檢查定案**。拿 C1「代表句是請求句」去讀定案 themes.md，TH-05 的第一句代表句是 FB-09 的「希望能在 Teams 裡直接訂。」，照清單會被數一次。從審查歸納出來的規則可能比當初的人工定案更嚴；要決定以哪一邊為準，並寫下來。
- **盲評**。本章的計數不是盲的：數的人知道哪一份是新版，也是寫規則的人。[ai_bdd Ch 11](../ai_bdd/11-skill-engineering-skill.md) 的做法是用亂數分派、讓評分的腳本看不到是哪一組；PM 的版本可以請另一個人拿清單數兩份去掉版本資訊的草稿。Part 7 比較功能 prompt 的兩個版本時，會用同樣的設計：同一批輸入、先量重跑的雜訊、事前寫好判準。

## 動手練習

1. **自己數一次**：拿 [skill-review-checklist.md](./lab/artifacts/skill-review-checklist.md)，對 `runs/ch22_v100/workdir_after/themes-draft.md` 逐項數 C1～C8，每一處寫下位置，再和 skill-versioning.md 第 3 節的 11 處對。數得不一樣的地方，是清單的哪一句沒寫死？
2. **補一欄**：在 `$W/run-log-copy.md`（重新從 LAB 複製一份乾淨的）加第十欄「Claude 提出的疑慮與處理」，回填第 25、26 列（分機 2305：Ch 3 決定保留，理由）。改 `check_runlog.py` 讓它接受 10 欄，再跑一次。
3. **定版號**：下面三種改動各升哪一版？(a) 規則 B 改寫成「業務轉述的使用者情境照算支持」；(b) 主題表拿掉「注意」欄；(c) 把輸出檔名從 `themes-draft.md` 改成 `themes.md`。
4. **寫 1.2.0 的 CHANGELOG 草稿**：從「未發布」的三條候選出發，寫「改了什麼、為什麼、怎麼驗、已知的缺點」四塊。「怎麼驗」要寫清楚用哪一批回饋、跑幾次、清單要先加哪幾項。不要實跑。

<details>
<summary>練習 3 的提示</summary>

先問下一站讀不讀得懂。(a) 輸出格式不變，是修正一條被讀錯的規則，照 CHANGELOG 的字面是 patch；但它會改變主題怎麼切，skill-versioning.md 第 5 節也把它留成「要看改完的輸出格式有沒有變」，寫下你的選擇與理由。(b) `trace.py cite` 仍讀得懂，照字面是 minor；可是 stage-contracts.md 把「注意」欄寫進了 ST-03 定案主題表的格式，拿掉它等於改了合約，判 major 也說得通。(c) 下一站找不到檔案就讀不了，是 major。

</details>

## 本章重點整理

- run log 一次一列、九欄；最重要的是「人工修改與理由」，它是改 skill 唯一的證據，寫成感想就等於沒記。腳本管格式與證據在不在，管不了理由具不具體。
- 紀錄晚了就回填，並寫明哪些欄位是推出來的；漏了補在最後，不插隊、不改舊列。
- 同一種人工修改在兩次 run 都出現才寫成規則；規則裡不寫 FB 編號。
- 版本號寫在 `metadata.version` 給人讀，sha 記在 MANIFEST 給機器核對；路徑會換內容，只有 sha 認得出當時用的是哪一版。升哪一版看下游會不會壞。
- 換版前，同一批輸入跑新舊兩版，同一版重跑一次當雜訊底線，用事前寫好的清單數；清單外的新錯另外列。
- 1.1.0：清單上的修改點 11 → 0，但過度拆分三則、成本約兩倍，而且 11 → 0 是 batch1 上的最佳情況。決定是採用、寫好回滾條件、追蹤過度拆分。

## 自我檢核

- [ ] 不看本章，說出 run log 的九欄，並各舉一個「誰會問什麼」。
- [ ] run log 第 14 列的「採用」為什麼是「部分」？如果寫成「是」，三個月後的讀者會誤會什麼？
- [ ] `ch21_with_skill` 的 MANIFEST 寫它用的是 `skills/pm-feedback-synthesis/SKILL.md`。為什麼不能照這個路徑去讀它當時的 skill？要怎麼找到正確的檔案？
- [ ] 1.1.0 改了輸出格式，為什麼只升 minor？什麼樣的改動會讓它變成 major？
- [ ] 1.0.0 跑兩次的修改點都是 11，這個「兩次」在比較裡扮演什麼角色？沒有它，1.1.0 的 0 能說明什麼、不能說明什麼？
- [ ] 為什麼 N1～N4 不能和清單上的 0 相加，也不能拿來跟 1.0.0 比？
- [ ] 你手上有沒有一個反覆使用的 prompt 或 skill？上一次改它，依據是什麼？

## 延伸閱讀

- **[Semantic Versioning 2.0.0](https://semver.org/)** — Tom Preston-Werner，semver.org（持續更新，規格版本 2.0.0）
  - **讀哪裡**：「Summary」、「Semantic Versioning Specification (SemVer)」、FAQ 的「How should I deal with revisions in the 0.y.z initial development phase?」
  - **學到什麼**：MAJOR／MINOR／PATCH 各在什麼情況遞增；本章把「公開的 API」換成「下一站讀得懂的輸出」，pm-eval 這類還在 0.y.z 的 skill 適用 FAQ 那一條
  - **前提知識**：無
- **[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/)** — Olivier Lacan 建立並維護的社群慣例（持續更新）
  - **讀哪裡**：「How do I make a good changelog?」底下的「Guiding Principles」與「Types of changes」，以及「Can changelogs be bad?」
  - **學到什麼**：變更紀錄是寫給人看的；CHANGELOG 最上面的「未發布：下一版候選」就是 Unreleased 段，本章另外加了「怎麼驗」與「已知的缺點」兩塊
  - **前提知識**：無
- **[Specification（Agent Skills）](https://agentskills.io/specification)** — Agent Skills 開放標準（持續更新）
  - **讀哪裡**：「SKILL.md format」底下 Frontmatter 的 name、description、metadata field（metadata 一段是本章 2026-12-03 另行核對）、「Validation」
  - **學到什麼**：`metadata` 是字串對字串的對照表，版本號放這裡、要加引號的依據
  - **前提知識**：讀過 Ch 21
- **[Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Evaluation and iteration」（Build evaluations first）、「Workflows and feedback loops」
  - **學到什麼**：先寫評測再改 skill，和本章「先寫清單、再跑新舊兩版」是同一件事
  - **前提知識**：讀過 Ch 21

這一章改的是回饋整理那一站的 skill。下一個練習換成 PRD 那一站，而且換成排會功能：你要自己寫出 pm-prd skill，用它跑兩輪、每輪記一列 run log，用冷讀找缺口，再依 run log 改版、並排比較。

→ [練習 C — 寫出 pm-prd skill](./practice-c-prd-skill.md)

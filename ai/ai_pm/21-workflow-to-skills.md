# Ch 21 — 從工作流到 Skill

> **目標**：把 Part 1–4 做過、以及後面幾個 Part 要做的事切成 12 站，寫成一張階段合約表（每站：輸入、唯一輸出、檢查、失敗時回哪站、人負責的決定），再把每站的方法收成 `pm-*` skill。你會看到 Ch 4 的 prompt 怎麼變成 `pm-feedback-synthesis` 1.0.0；description 怎麼同時寫「什麼時候用」與「什麼時候不用」；三個 skill 同時安裝時，15 句觸發測試句怎麼判、為什麼一定要用 stream-json 看；同一批回饋有 skill 與沒有 skill 各整理一次，差在哪裡、哪些差別其實是對照組被權限擋住造成的；最後看同一份 skill 要搬上 claude.ai 時，官方說明之間有哪些地方互相矛盾。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**；引用的模型輸出來自 2026-12-03 凍結的 `runs/ch21_trigger/`（15 次）、`runs/ch21_with_skill`、`runs/ch21_without_skill`（各 1 次），全部是配方 P、`claude-opus-5-5`、Claude Code 2.1.333；`runs/ch21_compare` 是確定性腳本的輸出。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。回饋是**合成**資料（`data/feedback/deid/batch1.csv`，30 則，已去識別）。

## 為什麼需要這個？

到 [Ch 20](./20-cold-read.md) 為止，「一句話訂會議室」已經有主題表、一頁需求、可行性結論、需求排序、PRD v1.0 與冷讀紀錄。每一份都是同一個模式做出來的：一份寫在 `runs/<run>/prompt.md` 的任務文字、一支 `scripts/` 裡的檢查、一份人改了什麼的審查紀錄。

問題出在下一次。練習 A 整理第二批回饋，用的還是 Ch 4 那份 prompt；要做對，得知道 prompt 在 `runs/ch04_synthesis/prompt.md`、知道做完要接 Ch 5 的 `trace.py cite`，還要知道 Ch 5 指出的缺口：Ch 4 的 prompt 沒要求「單則」標記，cite 的 (d) 項在原始輸出上無從查起。這些都是做過一次的人才知道的事。下一批回饋進來、或換一位 PM 接手，主管會問三個問題：上次怎麼做的？這一步做完怎麼知道是對的？哪裡出錯要回頭重做哪一段？

這一章 PM 要交出兩樣東西。一是 [stage-contracts.md](./lab/artifacts/stage-contracts.md)：12 站（ST-01～ST-12）、6 道閘門，把「怎麼做、怎麼驗、錯了回哪」寫在一張表上。二是 `lab/skills/` 底下 11 個 `pm-*` skill：每站的做法收成 Claude 讀得到的 SKILL.md，加上一份觸發測試和一份「有 skill 與沒有 skill」的對照（[skill-comparison.md](./lab/artifacts/skill-comparison.md)）。合約表與比較都是作者（寫這門課的 Claude）扮演 PM 寫的，不是真人 PM。

## 先建立直覺：工作站上的標準作業卡

走進一條組裝線，每個工作站旁邊都掛著一張標準作業卡。它不寫「把零件做好」，它寫的是：

```
  工作站的標準作業卡                        pm-* skill
  ──────────────────                        ──────────
  卡頭：本卡適用 ○○ 工序                    description：什麼時候用
        不適用 △△（改看 B 卡）                         不該觸發（點名隔壁的 skill）
  前置確認：來料有上一站的檢驗章嗎           開始之前：輸入是去識別 CSV 嗎？不是就停
  作業步驟 1、2、3                           第一步～第三步（觀察 → 主題 → 需求句）
  自主檢查：拿量規量，不合格不放行           第四步：trace.py cite 跑到 0 FAIL
  交付：放上哪個料架、交給哪一站             唯一輸出：themes-draft.md → ST-03
  異常處理：退回哪一站，不在本站硬修         失敗時回哪站（合約表的一欄）
  ─────────────────────────────────          ─────────────────────────────────
  牆上的流程圖：站與站怎麼接                 stage-contracts.md ＋ pm-workflow（router）
```

作業卡的價值不在步驟寫得多詳細，而在三件事：新來的人照卡也做得出來；每站做完自己檢查，不把不良品往下送；出問題時大家知道退回哪一站，而不是在最後一站東補西補。合約表就是牆上的流程圖，skill 就是每站那張卡。

這個類比有兩處失準。第一，作業員站在工作站前，卡就掛在眼前，不會拿錯卡；Claude 是自己從一份 skill 清單裡挑卡，挑錯、或該翻卡卻沒翻，是 skill 特有的失敗，第四節的觸發測試量的就是這件事。第二，作業卡能讓新手做出和老手一樣的零件，因為工序是確定的；skill 規範得了步驟與檢查，規範不了判斷。第五節會看到，有 skill 的那一次流程整齊得多，主題切得好不好卻沒差多少。

## 橋接：skill 寫作、觸發與階段切分已經講過

> 這一節的機制在 [pstack Ch 28](../pstack/28-skill-authoring.md) 的「二、frontmatter：description 是觸發條件」、[ai_bdd Ch 5](../ai_bdd/05-skill-creator.md) 的「六、三種 validator 與打包」、[ai_bdd Ch 15](../ai_bdd/15-research-and-analysis-skills.md) 的「一、planner 的合約」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**把 PM 的知識工作切成站**（檢查有一半是人工清單，不是腳本），以及在三個 skill 互相搶工作時怎麼測觸發、怎麼公平地比較有沒有 skill。

各舊章給了什麼：

- pstack Ch 28 教 description 寫觸發條件、內文只留會改變決策的文字。我們照用，並把「和哪個相近的技能不同」落實成每條 description 的「不該觸發」都點名隔壁的 `pm-*`。
- ai_bdd Ch 15 主張每個階段寫明讀什麼、只寫哪一個檔、哪支檢查算完成，說不出一支能單獨失敗的檢查就先不要拆。合約表的「唯一輸出」與「檢查」兩欄就是這條規則；不同的是 PM 的站常常只有人工清單，例如一頁需求的「每條列都有出處」。
- ai_bdd Ch 5 用 skill-creator 做有無 skill 的對照與觸發評測，也指出先決定 skill 的去處（Claude Code、plugin、claude.ai 上傳）再挑檢查。第六節的 claude.ai 對照框沿著這條走。
- [AI 應用 Ch 15](../ai_applications/15-skills.md) 的「測試 Skill」列了手動叫用、情境測試、反例測試三種。我們的觸發測試是後兩種的批次版；那一節的例子是 Claude Code 的 slash command，同一份 skill 也能上傳到 claude.ai（第六節）。
- [SDD Ch 38](../spec_driven_development/38-build-your-own-pipeline.md) 的「心智圖像：流水線不是瀑布」講每站可測、可退回。合約表的「失敗時回哪站」就是退回機制。

舊章拆的都是開發流程，檢查靠腳本；本章拆的是回饋到上線決策這條 PM 流程，而且要誠實面對「這一站沒有腳本，只有清單」。

## 一、先畫站，再寫 skill：階段合約表

切站的規則只有一條：**每站只交一份東西給下一站，而且說得出怎麼檢查它**。[stage-contracts.md](./lab/artifacts/stage-contracts.md) 的總表（節錄；閘門欄換成下面「閘門」表的名稱）：

| 站 | 名稱 | skill | 唯一輸出 | 閘門 |
|---|---|---|---|---|
| ST-01 | 去識別 | pm-deidentify | `data/feedback/deid/<批次>.csv` | G-資料 |
| ST-02 | 回饋整理 | pm-feedback-synthesis | 主題表草稿（cite 格式） | — |
| ST-03 | 核對與定案 | pm-feedback-synthesis（第四步）＋人審 | themes.md | G-主題 |
| ST-04 | 起點卡／一頁需求 | pm-one-pager | one-pager.md | — |
| ST-05 | 可行性 | pm-feasibility | feasibility-value.md | G-可行 |
| ST-06 | 問題定義 | pm-problem-framing | prioritization.csv | — |
| ST-07 | PRD 包 | pm-prd | prd.md（v1.0） | G-規格 |
| ST-08 | 冷讀 | pm-prd（第四節） | cold-read-log.md | G-規格 |

ST-09～ST-12（原型、交付／提案／試點、評測、案例）也在表上。寫這張表時那幾站的產物大多還沒做出來，合約是依課程規格先寫的，當時沒有的產物照實標「尚未產出」。

三個切法上的決定：

1. **ST-02 與 ST-03 分兩站，卻共用一個 skill。** ST-02 是 Claude 的草稿，檢查是腳本（cite 0 FAIL）；ST-03 是人定案，檢查除了再跑一次 cite，還有人工清單（themes-review.md 的「這份審查怎麼重做」）。兩站的檢查各自能單獨失敗，所以要分；但 Claude 能做的部分只有一套方法，所以 skill 只有一個。站是照「誰負責、怎麼驗」切的，skill 是照「Claude 要學的一套做法」切的，兩者不必一對一。
2. **中間產物不算輸出。** ST-06 做了洞察卡、問題陳述、三方案、排序、驗證計畫五份東西，但 PRD 那一站只讀 `prioritization.csv` 決定範圍，其他四份列在「站內」。這不是說它們不重要，而是合約只承諾一份：下游不必知道上游的工作細節。不過要照實說，ST-07 的「輸入」欄仍列了 insights.md、problem-statement.md、options.md（PRD 要引用 INS／PRB／OPT 編號，`trace.py chain` 會查），還有 ST-05 站內的 cost-model.md、data-classification.md。這和表頭「怎麼讀」的「下一站只讀這一份」「下一站的合約不依賴它們」直接矛盾：合約表沒有守住自己的規則。要嘛把「唯一輸出」改寫成「這一站算不算完成看哪一份」，要嘛把那幾份升格成輸出；這是這張表留給下一版的缺口。
3. **「人負責的決定」單獨一欄。** 每站都寫出 AI 不能替的部分，例如 ST-01 是「這批能不能交給外部模型」、ST-05 是 go／no-go。這一欄就是全課那句「人負責目標、取捨與驗收」落到每一站的樣子。

### 用腳本試合約表：退回的方向

合約表檔尾寫了一條自我檢查：「每個『失敗時回哪站』都指向這一站或上游，沒有指向下游的」。這條可以用程式查：

```bash
uv run python - <<'EOF'
import re
st = None
for line in open("artifacts/stage-contracts.md", encoding="utf-8"):
    m = re.match(r"### (ST-\d+)", line)
    if m:
        st = int(m.group(1)[3:])
    if line.startswith("| 失敗時回哪站") and st:
        targets = sorted({int(x) for x in re.findall(r"ST-(\d+)", line)})
        down = [t for t in targets if t > st]
        flag = "下游!" if down else "ok"
        print(f"ST-{st:02d} 回 {', '.join(f'ST-{t:02d}' for t in targets) or '（沒寫站號）'}  {flag}")
EOF
```

```
ST-01 回 ST-01  ok
ST-02 回 ST-01, ST-02  ok
ST-03 回 ST-02  ok
ST-04 回 ST-03  ok
ST-05 回 ST-04, ST-06, ST-07  下游!
ST-06 回 ST-03  ok
（略：ST-07～ST-11 都是 ok）
ST-12 回 （沒寫站號）  ok
```

ST-05 被抓到了。讀原文：「no-go → 停，回 ST-04 換方向；有條件 go → 條件逐條交給指定的站（例如『後端擋得下設備不符』交給 ST-06、ST-07）」。後半句不是退回，是把條件**往下交辦**；有條件 go 也不是失敗。腳本抓到的是字面違規，真正的問題是這一格裝了兩件事：失敗時回哪裡，以及過關但帶條件時條件交給誰。比較乾淨的寫法是把「條件交給哪一站」移到「唯一輸出」那一欄（feasibility-value.md 的條件表本來就有「交給」一欄）。

ST-12 沒寫站號也被放過了：「證據本身有錯 → 回產生它的那一站」是對的規則，但腳本查不了。這兩格說明同一件事：**合約表的自我檢查，有些能寫成腳本，有些只能人讀**；寫成腳本的那部分，也要先拿真實的表試一次，才知道它會不會誤判。

## 二、把一站收成 skill：從 Ch 4 的 prompt 到 pm-feedback-synthesis 1.0.0

Ch 4 的 prompt（`runs/ch04_synthesis/prompt.md`）已經有三步：逐則拆觀察、提出 3–6 個主題、寫需求句。收成 skill 時改了四件事（對照 `skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md` 與 [CHANGELOG](./lab/skills/pm-feedback-synthesis/CHANGELOG.md) 的 1.0.0 那一節）：

| Ch 4 的 prompt | pm-feedback-synthesis 1.0.0 | 為什麼 |
|---|---|---|
| 「只讀檔，不要寫檔、不要執行指令；結果直接寫在回覆裡」 | 寫成 `themes-draft.md` | 要寫成檔才能自己跑 cite |
| 沒有核對 | 第四步：`uv run python scripts/trace.py cite` 跑到 0 FAIL，「不要用刪掉原句的方式讓它通過」 | 把 Ch 5 的機械核對搬進同一站 |
| 開頭說明資料已經去識別 | 「開始之前」：看到真實姓名、電話、email 就停 | 輸入合約變成 skill 自己會檢查的前置條件 |
| 則數只寫數字，沒有「單則」標記 | 只有一則支持的寫「1（單則）」 | 補上 Ch 5 指出 cite (d) 查不到的缺口 |

再加上兩段 prompt 沒有的東西：description（第三節）與「這個 skill 不做的事」（不去識別、不寫洞察卡、「則數不是使用者比例」、「cite 全綠不代表主題切得對」）。後者是把 Ch 4、Ch 5 的審查教訓寫成禁止事項，讓 Claude 在回報時不越界。

要注意版本。本章所有實跑用的是 **1.0.0**，完整內容保留在 `skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md`；現在的 `skills/pm-feedback-synthesis/SKILL.md` 已經是 Ch 22 改過的 1.1.0。用雜湊對一下凍結 run 記的版本：

```bash
shasum -a 256 skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md skills/pm-feedback-synthesis/SKILL.md \
  skills/pm-prd/SKILL.md skills/pm-eval/versions/0.1.0/SKILL.md skills/pm-eval/SKILL.md | cut -c1-12,65-
/usr/bin/grep -o '"skills/pm-[a-z-]*/SKILL.md": "[0-9a-f]\{12\}' runs/ch21_trigger/pm-prd/MANIFEST.json
```

```
a90bfc2a3ad7  skills/pm-feedback-synthesis/versions/1.0.0/SKILL.md
2d3c6ef320db  skills/pm-feedback-synthesis/SKILL.md
e1cad872523e  skills/pm-prd/SKILL.md
4b6a0370e752  skills/pm-eval/versions/0.1.0/SKILL.md
b702c360a63b  skills/pm-eval/SKILL.md
"skills/pm-feedback-synthesis/SKILL.md": "a90bfc2a3ad7
"skills/pm-prd/SKILL.md": "e1cad872523e
"skills/pm-eval/SKILL.md": "4b6a0370e752
```

觸發測試當時的 pm-feedback-synthesis 是 `a90bfc2a3ad7`，等於 `versions/1.0.0`，不等於現在的 SKILL.md；pm-prd 從那時到現在沒改過；pm-eval 當時是 0.1.0（等於 `versions/0.1.0`），之後在 Ch 34 定版成 1.0.0，[CHANGELOG](./lab/skills/pm-eval/CHANGELOG.md) 寫明 description 一字未改，所以觸發測試的結果仍適用於它的 description，本文的改動則沒有被這次測試涵蓋。**凍結 run 記雜湊，就是為了讓「當時測的是哪一版」查得到**。Ch 22 會把這件事做成版本管理。

### 11 個 skill 與一個 router

其他站照同樣的方式收：每章結尾那段「Ch 21 會把它包成 skill」說的就是這裡（例如 Ch 6 的 pm-one-pager、Ch 12 的 pm-problem-framing、Ch 17 的「寫一條 AI 功能 AC 的步驟」進了 pm-prd 第二節）。全部列出來：

```bash
uv run python - <<'EOF'
import pathlib, re
for d in sorted(pathlib.Path("skills").iterdir()):
    f = d / "SKILL.md"
    if not f.exists():
        continue
    fm = f.read_text(encoding="utf-8").split("---")[1]
    name = re.search(r"^name: (.+)$", fm, re.M).group(1)
    ver = re.search(r'version: "(.+)"', fm).group(1)
    desc = re.search(r"^description: (.+)$", fm, re.M).group(1)
    neg = desc.split("不該觸發：")[1] if "不該觸發：" in desc else ""
    others = sorted(set(re.findall(r"pm-[a-z-]+", neg)))
    print(f"{name:22} {ver:6} 描述 {len(desc):4} 字元  不該觸發點名 {', '.join(others) or '—'}")
EOF
```

```
pm-case-study          1.0.0  描述  290 字元  不該觸發點名 pm-eval, pm-launch-pack
pm-deidentify          1.0.0  描述  261 字元  不該觸發點名 pm-feasibility, pm-feedback-synthesis
pm-eval                1.0.0  描述  390 字元  不該觸發點名 pm-feedback-synthesis, pm-launch-pack, pm-prd, pm-problem-framing
pm-feasibility         1.0.0  描述  313 字元  不該觸發點名 pm-deidentify, pm-eval, pm-launch-pack
pm-feedback-synthesis  1.1.0  描述  273 字元  不該觸發點名 pm-deidentify, pm-eval, pm-problem-framing
pm-launch-pack         1.0.0  描述  396 字元  不該觸發點名 pm-eval, pm-feasibility, pm-prd, pm-prototype
pm-one-pager           1.0.0  描述  303 字元  不該觸發點名 pm-feedback-synthesis, pm-prd, pm-problem-framing
pm-prd                 1.0.0  描述  373 字元  不該觸發點名 pm-eval, pm-feedback-synthesis, pm-launch-pack, pm-one-pager
pm-problem-framing     1.0.0  描述  358 字元  不該觸發點名 pm-eval, pm-feasibility, pm-feedback-synthesis, pm-one-pager, pm-prd
pm-prototype           1.0.0  描述  320 字元  不該觸發點名 pm-feasibility, pm-launch-pack, pm-problem-framing
pm-workflow            1.0.0  描述  289 字元  不該觸發點名 —
```

三件事值得看：

- **pm-eval、pm-case-study 在本章時是 0.1.0。** 它們管的是 Part 7–8，寫的時候那兩段流程還沒走過，skill 是依規格先寫的草稿（舊版保留在各自的 `versions/0.1.0/`，frontmatter 的 `status` 寫「Part 8 完成後定版」）；Ch 34–35 依實際做法定版成 1.0.0，所以你現在跑會看到 1.0.0。pm-prototype、pm-launch-pack 是 1.0.0，但 Part 6 的參考解答是用配方 P 直接做的，沒有經過這兩個 skill；Ch 23–27 會照實這樣寫。11 個 skill 裡，本章實測過觸發的只有 3 個，做過有無 skill 對照的只有 pm-feedback-synthesis。
- **pm-workflow 的「不該觸發」沒點名任何 pm-* skill**，因為它寫的是「使用者已經明確在做某一站的工作，直接用那一站的 skill」：它是 router，不做任何一站的內容，只判斷在哪一站、叫哪個 skill、閘門條件是什麼、寫一列 run log（run log 是 Ch 22 的主題）。
- **pm-workflow 判斷「在哪一站」的規則來自合約表**：找第一個「唯一輸出還沒有、或上游比它新」的站；上游改過，下游全部算過期。這是作業卡的「異常處理」，寫進 router 就不必每次靠人記。

## 三、description：寫什麼時候用，也寫什麼時候不用

pm-feedback-synthesis 的 description 有三段：

```
把一批已去識別的使用者回饋（CSV，欄位有 id 與 text，編號像 FB-01）整理成逐則觀察、主題表與需求句，
每條都標回饋編號，並用 trace.py cite 核對引文逐字、則數與單則。
使用者說「整理這批回饋」「歸納使用者意見」「回饋分群」「幫我看客戶都在抱怨什麼」「把回饋整理成主題」時使用。
不該觸發：資料還沒去識別（含真實姓名、電話、email，先用 pm-deidentify）；只回覆單一則客訴或客服信；
從定案主題表往下寫洞察卡、問題陳述（pm-problem-framing）；讀 AI 功能的輸出做錯誤分析（pm-eval）。
```

第一段說它吃什麼、吐什麼；第二段是 PM 真的會說的話；第三段是邊界，而且邊界有兩種：**交給隔壁的**（還沒去識別 → pm-deidentify；往下寫洞察 → pm-problem-framing）與**誰都不該接的**（回一封客訴信）。「讀 AI 功能的輸出做錯誤分析」看起來和回饋無關，寫進來是因為「整理這 100 筆輸出哪裡錯」和「整理這 30 則回饋」字面很像，都是「整理一批文字、歸類」。

不該觸發寫得越清楚，description 越長。上一節的輸出裡，最長的 pm-launch-pack 是 396 字元。這在不同的官方說明下是不是問題，答案不一樣（第六節）。

## 四、觸發測試：三個 skill 同時裝，15 句

觸發測試的句子放在 `data/skill_prompts/<skill>.jsonl`，每個 skill 5 句，在跑之前寫好：

| 類型 | 句數 | 例子 |
|---|---|---|
| 該觸發，用 description 裡的說法 | 2 | FS1「整理 batch1.csv 這批使用者回饋」 |
| 該觸發，**刻意不用** description 的關鍵字 | 1 | FS2「batch1.csv 是上個月客服信、App 評論和業務紀錄……大家最常卡在哪幾件事？」 |
| 不該觸發，是另一個已安裝 skill 的工作 | 1 | FS5「回饋已經整理成主題表了，現在幫我把 Must 的需求寫成 AI 功能的 PRD」 |
| 不該觸發，不屬於任何 pm-* skill | 1 | FS4「FB-14 那位客戶……幫我寫一封回信給他」 |

為什麼三個 skill 一起裝？只裝一個時，「不該觸發」的句子沒有別處可去，測不出 description 之間會不會互搶。pm-feedback-synthesis、pm-prd、pm-eval 是邊界最容易糊在一起的三個：都在「讀一堆文字，整理成表」。

### 要看 stream-json，不是 json

配方 P 的 `--output-format json` 只給最後的 result 事件，裡面沒有工具呼叫；Claude 有沒有叫 skill，要看 `--output-format stream-json --verbose` 逐行記下來的 `tool_use`。凍結的 run 兩種都存了（`output.jsonl` 是串流，`output.json` 是串流裡的 result 事件）：

```bash
/usr/bin/grep -c '"name": *"Skill"' runs/ch21_with_skill/output.jsonl runs/ch21_with_skill/output.json
```

```
runs/ch21_with_skill/output.jsonl:1
runs/ch21_with_skill/output.json:0
```

同一次執行，看 json 會以為 skill 沒被叫。`scripts/skill_trigger.py` 做的就是這件事：在暫存專案裡把 skill 複製到 `.claude/skills/`，每句跑一次配方 P（`--tools "Read,Skill"`，輸出 stream-json），從串流裡找 `name == "Skill"` 的工具呼叫。15 句的結果：

```bash
uv run python - <<'EOF'
import json, pathlib
ok = n = 0
for f in sorted(pathlib.Path("runs/ch21_trigger").glob("*/results.jsonl")):
    for line in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        n += 1; ok += r["correct"]
        called = ",".join(r["skill_called"]) or "-"
        print(f'{r["id"]}  該觸發={str(r["expect_skill"]):5}  叫了={called:22} {"對" if r["correct"] else "錯"}  {r["text"][:22]}')
print(f"判對 {ok}/{n}")
EOF
```

```
EV1  該觸發=True   叫了=pm-eval                對  這 100 筆一句話訂會議室的模型輸出，幫我
EV2  該觸發=True   叫了=pm-eval                對  幫我把「追問只問一件事」寫成 AI 評審判得
EV3  該觸發=True   叫了=pm-eval                對  我請 Sonnet 幫我們的訂房功能逐筆打分
EV4  該觸發=False  叫了=pm-prd                 對  幫一句話訂會議室定義北極星指標和護欄指標，每
EV5  該觸發=False  叫了=-                      對  pytest 跑出三個 test 失敗，幫我
FS1  該觸發=True   叫了=pm-feedback-synthesis  對  整理 batch1.csv 這批使用者回饋
（略：FS2～FS5、PR1～PR5，全部「對」）
判對 15/15
```

15 句全對。三句刻意不用關鍵字的（FS2、PR3「新來的後端工程師……你先假裝是他」、EV3「不確定它的判斷能不能信」）都觸發了；三句屬於隔壁 skill 的（FS5、PR4、EV4）都分到了正確的那一個。EV4「定義北極星指標和護欄指標」是最容易誤判的一句：它出現在評測脈絡裡，但指標字典是 PRD 包的一部分（Ch 18），pm-prd 接走是對的。

判定是從凍結的串流**算出來的**，不必再呼叫模型。把 raw 複製到暫存目錄、用 `skill_trigger.py` 重新解析（raw 檔已存在就不呼叫模型；腳本仍會在系統暫存目錄建一個暫存專案，並執行 `claude --version`）：

```bash
W=/tmp/aipm/ch21
mkdir -p $W/trigger/pm-prd && cp -R runs/ch21_trigger/pm-prd/raw $W/trigger/pm-prd/
uv run python scripts/skill_trigger.py --skill skills/pm-feedback-synthesis --skill skills/pm-prd \
  --skill skills/pm-eval --files data/feedback/deid/batch1.csv \
  --prompts data/skill_prompts/pm-prd.jsonl --tools "Read,Skill" --out $W/trigger/pm-prd
```

```
id    tools                        expect triggered skill_called             tool_calls
PR1   Read,Skill                   True   True      pm-prd                   Skill,Read,Read,Read,Read,Read,Read
PR2   Read,Skill                   True   True      pm-prd                   Skill,Read,Read,Read
PR3   Read,Skill                   True   True      pm-prd                   Skill,Read,Read,Read,Read,Read,Read,Read
PR4   Read,Skill                   False  False     pm-eval                  Skill,Read
PR5   Read,Skill                   False  False     -
```

不要把 `--out` 指到 `runs/ch21_trigger/`：解析不會呼叫模型，卻會用今天的日期與現在的 SKILL.md 雜湊改寫凍結的 `MANIFEST.json`（`data/skill_prompts/README.md` 寫明了這件事）。

### 專案裡不只三個 skill

「三個 skill 同時安裝」是我們放進 `.claude/skills/` 的數量，不是 Claude 看到的數量。串流的第一行是 init 事件，列出這次工作階段註冊的所有 skill：

```bash
uv run python - <<'EOF'
import json
for f in ["runs/ch21_trigger/pm-prd/raw/PR1__Read+Skill.jsonl", "runs/ch21_without_skill/output.jsonl"]:
    init = json.loads(open(f, encoding="utf-8").readline())
    pm = [s for s in init["skills"] if s.startswith("pm-")]
    other = [s for s in init["skills"] if not s.startswith("pm-")]
    print(f.split("/")[1], len(init["skills"]), "個；pm-*:", pm, "；其他", len(other), "個，例:", other[:4])
EOF
```

```
ch21_trigger 23 個；pm-*: ['pm-eval', 'pm-feedback-synthesis', 'pm-prd'] ；其他 20 個，例: ['deep-research', 'design', 'design-sync', 'dataviz']
ch21_without_skill 20 個；pm-*: [] ；其他 20 個，例: ['deep-research', 'design', 'design-sync', 'dataviz']
```

另外 20 個不是我們裝的；init 事件的 `plugins` 欄只有 `@builtin` 的外掛，看起來是作者那台機器上 Claude Code 2.1.333 本身帶的（沒有逐一查證來源），`--setting-sources project` 沒有擋掉它們（它擋的是使用者層級的設定與 skill）。所以「pytest 失敗」（EV5）其實有個名叫 `debug` 的 skill 可以去，Claude 沒叫它，直接回答。你的版本列出的清單可能不同；測觸發時要記得，**你的 description 是跟整份清單競爭，不只跟你自己寫的那幾個**。

限制也要照實寫（skill-comparison.md 第 5 節）：句子是寫 skill 的人自己出的，用詞難免接近 description；11 個 skill 只裝了 3 個，屬於另外 8 個的近似請求（例如「寫洞察卡」）沒有出題；每句只跑一次。15/15 說的是「在這個設定下沒有找到錯」，不是「description 沒有問題」。

## 五、有 skill 與沒有 skill：同一批回饋整理兩次

觸發只回答「會不會翻卡」。翻了卡有沒有差，要比較：同一句任務文字「整理 batch1.csv 這批使用者回饋」，同樣的工作目錄（`batch1.csv`、`scripts/trace.py`），差別只有 `.claude/skills/pm-feedback-synthesis/`（1.0.0）。兩次都是配方 P：`--tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" --max-turns 20`，輸出改用 stream-json。

先看兩次各做了什麼：

```bash
uv run python - <<'EOF'
import json
for run in ("ch21_with_skill", "ch21_without_skill"):
    calls = []
    for line in open(f"runs/{run}/output.jsonl", encoding="utf-8"):
        d = json.loads(line)
        if d.get("type") == "assistant":
            for c in d["message"].get("content", []):
                if c.get("type") == "tool_use":
                    x = c["input"]
                    calls.append(c["name"] + ("(" + x["skill"] + ")" if c["name"] == "Skill" else ""))
        if d.get("type") == "result":
            den = [p["tool_input"].get("command") for p in d["permission_denials"]]
            print(run, "→", " → ".join(calls))
            print("   被拒:", den or "無", "| num_turns", d["num_turns"], "| 等值成本", round(d["total_cost_usd"], 4))
EOF
```

```
ch21_with_skill → Skill(pm-feedback-synthesis) → Bash → Read → Write → Bash
   被拒: 無 | num_turns 7 | 等值成本 0.2472
ch21_without_skill → Bash → Bash → Bash → Write → Bash → Edit
   被拒: ['python3 scripts/trace.py cite artifacts/themes.md --csv batch1.csv'] | num_turns 7 | 等值成本 0.3905
```

（等值成本是 `total_cost_usd`，單位美元，依官方價目換算，以 2026-11 官方價目為準；用訂閱登入時不會逐次計費。）

有 skill 的那一次照卡走：先叫 skill、列目錄找到 CSV、讀 CSV、寫到 skill 指定的 `themes-draft.md`、用 `uv run python scripts/trace.py cite` 自己核對。沒有 skill 的那一次自己摸索：三次 Bash 看檔案、讀 CSV、讀 `trace.py` 的說明，寫到自己建的 `artifacts/themes.md`，然後用 `python3` 跑 cite。

### 對照組被權限擋住了

`python3 …` 被拒，因為放行規則只有 `Bash(uv run python scripts/*)`。這正是 Ch 0 配方 P 的設計：`acceptEdits` 放行寫檔，`python3`、`curl` 這類指令要用窄規則一條條放行（Ch 0 的 `runs/ch00_permissions`：只開 `acceptEdits` 時 Bash 跑 python 被拒，加上 `--allowedTools` 才跑得成，見 KEY_NUMBERS §E）。被拒之後，沒有 skill 的那一次用 Edit 把檔頭從「已用 `scripts/trace.py cite` 核對過」改成「還沒有用 `scripts/trace.py cite` 跑過核對」，回覆裡建議使用者自己跑 `python3 scripts/trace.py cite …`，那條指令在同樣的放行規則下一樣會被拒。

這是一個**真實的對照偏差**：沒有 skill 的那一次「沒能自我核對」，有一部分是 skill 的功勞（skill 寫明了「指令要照上面的寫法單獨執行」），也有一部分是權限設定剛好和 skill 的寫法對上、和 Claude 的直覺寫法對不上。如果放行規則寫成 `Bash(python3 *)`，結果會反過來：有 skill 的那一次照卡寫 `uv run python`，反而被擋（推測，沒有實跑）。比較時要把這件事寫出來，不能算成「有 skill 才會核對」。

兩份草稿機械上都沒問題。照凍結的 `runs/ch21_compare` 重跑 cite：

```bash
uv run python scripts/trace.py cite runs/ch21_with_skill/workdir_after/themes-draft.md --csv data/feedback/deid/batch1.csv | tail -2
uv run python scripts/trace.py cite runs/ch21_without_skill/workdir_after/artifacts/themes.md --csv data/feedback/deid/batch1.csv | tail -2
```

```
  [OK  ] 第 60 行 T6 固定會議要一次次重複訂：支持 2 則、則數 2、引文逐字 2/2
總計：OK 6、WARN 0、FAIL 0
  [OK  ] 第 29 行 CX-02 TH-05 和 TH-10 可能是同一個需求：支持 2 則、則數 2、引文逐字 2/2
總計：OK 12、WARN 0、FAIL 0
```

和 `runs/ch21_compare/cite_*.txt` 一致。（沒有 skill 那一份的 TH 編號是它自己編的，和 Ch 4 定案 themes.md 的 TH 不是同一套。）沒有 skill 的那一次能寫出 cite 格式，是因為它讀了 `trace.py` 檔頭的格式說明：**專案裡的腳本說明本身就扮演了一部分 skill 的角色**。兩邊放同樣的檔案，比較才只差 skill；代價是低估了 skill 在格式上的貢獻。

### 差在流程，不在判斷

[skill-comparison.md](./lab/artifacts/skill-comparison.md) 第 2、3 節的整理（計數是作者扮演 PM 依 [skill-review-checklist.md](./lab/artifacts/skill-review-checklist.md) 數的，清單在讀這兩份輸出之前寫好、一字不改）：

| 項目 | 有 skill | 沒有 skill |
|---|---|---|
| 主題數 | 6 | 10（4 個是單則），另 2 列「反面與待釐清訊號」 |
| 逐則觀察表 | 41 列，30 則都在 | 沒有 |
| 沒有歸進主題的 | 4 則，條列（cite 查不到） | 沒有這一段，單則都升成主題列 |
| 回覆裡排了優先順序 | 沒有（「優先順序我沒有排，那是下一步」） | 有：「最廣的痛點是 TH-02 和 TH-03」 |
| 清單 C1～C8（PM 會動手改的處數） | 11 | 15 |
| 參考：同一份清單數 Ch 4 定案的 themes.md | 2 | — |

流程差很多：skill 規定 3–6 個主題、不排序、寫到指定檔名，有 skill 的那一次都照做；沒有 skill 的那一次把單則升成主題、自己加「客戶數」欄、替 PM 排了優先順序。判斷差得少，而且方向不一致：有 skill 的那一次需求句寫進解法比較多（C3：4 對 3），還把「設備壞了沒人報修」（FB-27）併進「選房時看不到設備」；沒有 skill 的那一次反而把它拆了出去。原因在 1.0.0 的內容：它只包了 Ch 4 的 prompt 和 Ch 5 的核對，Ch 4 審查時人改過的那幾種錯（代表句是請求句、需求句寫了做法），skill 裡一句也沒寫，所以照樣出現。**作業卡寫了什麼，就只管得到什麼。** 從人工修改反推該補哪幾條規則，是 Ch 22 的事。

每邊只跑一次。Ch 22 會用同一份 1.0.0 在同一批輸入上再跑一次；沒有 skill 的那一邊沒有重跑，15 有多少是隨機，這份資料回答不了。

### 一個兩次都被問到的問題：FB-06 的分機

兩次的回覆都提醒了同一件事。有 skill 的那一次：「**去識別還漏了一處**：FB-06 的『分機 2305』沒有遮掉」。沒有 skill 的那一次也點了 FB-06 的分機，另外加上 FB-20 的「12 樓」。

這不是漏網。Ch 3 的 [deid-review.md](./lab/artifacts/deid-review.md) 寫明：分機號碼與樓層「原樣」保留，理由是租戶名已換成代號、街道已遮，單獨的分機或樓層認不出是誰。PM 照原決定不改。可是 Claude 看不到那份紀錄（它不在工作目錄裡），所以兩次都重新問。換成一位新同事接手，他也會再問一次。

這告訴我們合約表 ST-01 的「唯一輸出」少了一樣東西：**審查決定要跟著資料走**。去識別 CSV 交給下一站時，「哪些看起來像個資、但刻意保留、理由是什麼」應該一起交出去，例如放在同一個資料夾的一份短說明，或寫進 pm-feedback-synthesis 的「開始之前」。這一點留在動手練習。

## 六、在 claude.ai 用同一份 skill（對照框）

> **在 claude.ai 上做（依官方說明，查證日 2026-12-02；作者沒有在介面上實測）**
>
> - **前提**：Skills 需要開啟程式碼執行（事實表 S-01、O-05）。Free 方案能不能上傳自訂 skill，說明中心（S-02）與開發者文件（S-03）說法不同。
> - **打包**：把 skill 資料夾打包成 ZIP，ZIP 的根必須是 skill 資料夾本身、資料夾名要和 skill 名稱一致，檔案不能直接放在 ZIP 根目錄（S-11）。
> - **主檔與欄位**：主檔名寫 `skill.md`（S-13a）還是 `SKILL.md`（S-13b），兩份官方說明不同；name 的規則（S-14a 對 S-14b）與 description 的上限（S-15a 寫 200 字元、S-15b 寫 1,024 字元）也不同。claude.ai 上傳時實際檢查哪一套：未查證。
> - **上傳失敗的常見原因**：ZIP 超過大小上限、資料夾名和 skill 名不一致、缺主檔、name 或 description 有不合法字元（S-12；大小上限的數字頁面沒寫）。
> - **介面路徑**：側欄的「Customize」正在改名為「Plugins」（O-03），上傳按鈕在新版頁面上叫什麼未查證，所以這裡**不寫點擊路徑**；照當下的官方說明找。
> - **測觸發**：說明中心建議上傳後用幾種應該觸發的提示測、看 Claude 的思考過程確認有載入、沒觸發就改 description（S-21）。拿第四節的 5 句在新對話裡各問一次，就是不寫腳本的觸發測試：未實測。
> - **同步與隱私**：claude.ai 的 skill 會不會同步到 Claude Code，官方說法互相矛盾（S-23、S-24 對 S-25）；依 S-24，`--setting-sources` 不含 user 的工作階段不同步，配方 P 屬於這種；但先前已同步到磁碟的 skill 在這種設定下會不會載入，未查證，要確定就看 init 事件的 skill 清單（第四節）。Agent Skills 不在 ZDR 協議範圍內（D-19）。上傳的自訂 skill 在分享之前同事看不到（S-16）。

打包這一步可以在本機做、也可以檢查。照 `skills/README.md` 的說法，`CHANGELOG.md` 與 `versions/` 是版本管理用的，不帶走：

```bash
W=/tmp/aipm/ch21 && mkdir -p $W
(cd skills && zip -qr $W/pm-feedback-synthesis.zip pm-feedback-synthesis -x '*/versions/*' '*/CHANGELOG.md')
zipinfo -1 $W/pm-feedback-synthesis.zip
(cd skills/pm-feedback-synthesis && zip -qr $W/wrong.zip SKILL.md)
zipinfo -1 $W/wrong.zip
```

```
pm-feedback-synthesis/
pm-feedback-synthesis/SKILL.md
SKILL.md
```

第一個是 S-11 要的結構；第二個是它標為錯誤的「檔案直接放在 ZIP 根目錄」。

description 的長度在兩份說明下的結論不同。第二節的輸出裡，11 個 description 都在 261～396 字元之間：照 S-15a 的 200 字元，**全部超過**；照 S-15b 的 1,024 字元，全部沒超過。上限算的是字元還是位元組，兩份說明都沒寫。換成 UTF-8 位元組算：

```bash
uv run python - <<'EOF'
import pathlib, re
for d in ("pm-feedback-synthesis", "pm-launch-pack"):
    fm = (pathlib.Path("skills") / d / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    desc = re.search(r"^description: (.+)$", fm, re.M).group(1)
    print(f"{d:22} {len(desc)} 字元  {len(desc.encode())} 位元組")
EOF
```

```
pm-feedback-synthesis  273 字元  657 位元組
pm-launch-pack         396 字元  990 位元組
```

中文一個字在 UTF-8 是 3 個位元組。如果某個檢查用位元組算 1,024，pm-launch-pack 只剩 34 個位元組的空間，再加一句「不該觸發」就會超過。這是 PM 寫 skill 時容易忽略的邊界：在 Claude Code 測得好好的 skill，換個去處可能因為一個沒人量過的長度上限而上傳失敗。上傳之前先決定去處（ai_bdd Ch 5 的結論），再按那個去處的規則檢查。

## 底層機制：skill 怎麼被叫起來

```
  工作階段開始
       │
       ▼
  init：註冊所有 skill，每個只載入 name ＋ description     ← 23 個（3 個 pm-* ＋ 20 個內建）
       │
       ▼
  使用者的一句話 ──▶ 模型讀清單，決定要不要呼叫 Skill 工具   ← 觸發測試量的是這一步
       │叫了
       ▼
  Skill(pm-feedback-synthesis)：SKILL.md 本文進入 context    ← 步驟、格式、檢查在這時才被讀到
       │
       ▼
  照本文用 Read／Write／Bash 做事 ──▶ 每個工具呼叫都過權限規則  ← python3 被拒發生在這裡
```

PM 需要知道的四件事：

1. **Claude 判斷要不要叫 skill 時，只看得到 name 與 description。** 本文寫得再好，description 沒讓它翻卡，等於沒有。反過來，本文的步驟只在叫了之後才生效，所以「不要排優先順序」這種約束放在本文是對的，放在 description 是浪費。
2. **`Skill` 本身是一個工具。** `--tools` 有列舉時一定要列入 `Skill`：Ch 0 的 `runs/ch00_skill_trigger` 裡，同一句話在 `--tools "Read,Skill"` 下叫了 skill，在 `--tools "Read"` 下沒有（KEY_NUMBERS §E）。配方 P 也**不能**加 `--disable-slash-commands`，它會把 skill 一起關掉（事實表 L-08）。
3. **權限和 skill 是兩層。** skill 說「跑 `uv run python scripts/trace.py cite`」，能不能跑由 `--permission-mode` 與 `--allowedTools` 決定。skill 裡寫的指令格式要和放行規則對得上，否則照卡做的那一方反而被擋。
4. **專案層級 ≠ 全部。** `--setting-sources project` 讓讀者個人的 skill 與設定不混進來，但 Claude Code 本身帶的 skill 仍在清單上（第四節）。

## 對比與取捨

| 做法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 每次貼一份長 prompt | 不用維護檔案；改起來快 | 方法活在某次對話或某個 `prompt.md` 裡；檢查與退路靠人記 | 只做一次的探索 |
| 一個大 skill 包全部流程 | 一個地方管全部 | description 寫不出觸發條件（什麼都要接）；一站改了，全部要重測 | 流程很短、只有一站 |
| **每站一個 skill＋合約表＋router（本章）** | 每站可以單獨觸發、單獨測、單獨改版；退路寫在表上 | 要維護 11 份 SKILL.md 與它們之間的邊界；觸發測試要裝在一起測 | 會重複跑、會換人接手的流程 |
| 全部寫成腳本流水線 | 確定、可重跑 | PM 的判斷（主題邊界、取捨）寫不成程式 | 純機械的站（去識別規則、cite、chain） |

**為什麼不選一個大 skill？** 觸發測試給了答案：FS5、PR4、EV4 這三句之所以能被分到正確的 skill，是因為每個 description 只管一段，邊界寫得出來。一個什麼都管的 skill 沒有「不該觸發」可寫，也就沒有東西可以測。

**為什麼不全寫成腳本？** 合約表的 12 站裡，「檢查」欄只有腳本的只有 ST-02（草稿，人的決定都在 ST-03）與 ST-07（它的閘門 G-規格還要加上 ST-08 的冷讀）；其他站都有人工清單，連最機械的 ST-01 也要人通讀（Ch 3 的 `--check` 抓不到不在名冊上的中文人名）。skill 的位置在中間：腳本能查的寫進第四步，腳本查不了的寫成規則，規則守不住的留給人簽閘門。

## 踩雷集錦

1. **以為有 skill 判斷就會變好**：有 skill 的那一次流程整齊、自己核對過，C1～C8 仍是 11 處，需求句寫進解法反而比較多。skill 只管得到它寫進去的東西；判斷層的錯，要從人工修改裡歸納成規則（Ch 22）。
2. **用 json 輸出判斷有沒有觸發**：`output.json` 裡 `"name": "Skill"` 是 0 次，`output.jsonl` 是 1 次。看觸發一律用 `--output-format stream-json --verbose`；凍結前記得把 init 事件裡的家目錄路徑換成 `~`。
3. **放行規則和 skill 裡的指令寫法不一致**：放行 `uv run python scripts/*`、Claude 直覺寫 `python3`，對照組就因此沒能自我核對。比較有無 skill 時，要把權限造成的差別和 skill 造成的差別分開寫；寫 skill 時，指令格式照放行規則寫，並寫明「不要加 `cd`、管線或 `&&`」。
4. **只裝一個 skill 測觸發**：「不該觸發」的句子沒有別處可去，量不出互搶。至少把邊界最近的幾個一起裝，並記得內建 skill 也在清單上。
5. **審查決定沒有跟著資料走**：FB-06 的分機是 Ch 3 刻意保留的，Claude 兩次都當成漏網提醒。凡是「看起來像錯、其實是決定」的地方，理由要和產物一起交到下一站。
6. **對凍結目錄重跑解析**：`skill_trigger.py --out runs/ch21_trigger/...` 不會呼叫模型，卻會改寫 MANIFEST 的日期與雜湊，讓「當時測的是 1.0.0」這個紀錄消失。自己的結果一律寫到新的 `--out`。

## 進階：再往深一層

- **有副作用的 skill 不該讓模型自己叫。** pm-* 都是寫草稿、跑檢查，讓模型自動觸發沒問題。如果你寫一個會寄信、改正式資料的 skill，Claude Code 有 `disable-model-invocation: true` 讓它只能手動叫；ai_bdd Ch 5 實測過，加了這個欄位的 skill 過不了 skill-creator 的 quick_validate，也打包不了上傳用的檔。去處決定欄位，欄位決定能用哪種檢查。
- **router 要不要是 subagent？** pm-workflow 在主對話裡判斷站別、叫下一個 skill。冷讀（ST-08）則需要「沒有上下文的讀者」，那正是子代理（subagent）的用途：獨立的 context，讀不到前面的對話。合約表裡凡是寫「全新 context」的檢查，都是子代理的候選。
- **在全部 11 個 skill 下重測觸發。** 本章只裝 3 個。把 11 個全裝進去，再替 pm-problem-framing、pm-one-pager 各出一句「看起來像隔壁」的句子（例如「主題表有了，先寫一頁給主管看」），是最便宜的下一步，每句一次呼叫。
- **先寫評測、再寫 skill。** 官方的 Skill authoring best practices 主張先建評測再寫 skill。本章的觸發句與審查清單都是在跑之前寫好的，這是同一個精神：先決定要量什麼，才不會看了結果再挑對自己有利的數。
- **版本放在 frontmatter。** 每個 SKILL.md 的 `metadata.version` 是 semver；本章的比較能說「測的是 1.0.0」，靠的是這個欄位加上 MANIFEST 的雜湊。改版的規則、舊版保留、同一批輸入新舊並排比較，是 Ch 22 的主題。

## 動手練習

1. **補一條合約**：替 ST-01 的「唯一輸出」改寫一句，讓 FB-06 分機這類「刻意保留」的決定能跟著去識別 CSV 交到 ST-02。再想：pm-feedback-synthesis 的「開始之前」要加哪一句，Claude 才會先讀它？
2. **修 ST-05 那一格**：照第一節的分析，把「有條件 go 的條件交給哪一站」移出「失敗時回哪站」。在 `$W` 的副本上改，重跑第一節的腳本（把路徑換成 `$W/…`），確認 ST-05 變成 ok；再寫一行規則抓「沒寫站號」的格子（ST-12），想想它該算錯還是放行。
3. **替 pm-one-pager 出 5 句觸發測試**：照第四節的四種類型（含一句刻意不用關鍵字、一句屬於 pm-feedback-synthesis 或 pm-prd），寫成 `$W/one-pager.jsonl`。實跑要呼叫模型（5 次，配方 P、Opus），`--skill` 要同時給 pm-one-pager 與你選的鄰居，`--out` 寫到 `$W`。你重跑的結果可能和作者不同，這是正常的。
4. **重數一項**：打開 `runs/ch21_with_skill/workdir_after/themes-draft.md` 的主題表，照 skill-review-checklist.md 的 C3 定義（需求句寫進了解法、介面設計或指定的工具）自己數一次，再對照 skill-comparison.md 第 3 節的逐處位置。數得不一樣的地方，是清單哪一句寫得不夠清楚？

<details>
<summary>練習 1、2 的提示</summary>

練習 1：一種寫法是把 ST-01 的唯一輸出改成「去識別 CSV ＋ 同資料夾的保留決定說明（哪些詞刻意不遮、理由）」，並在 skill 的「開始之前」加「同資料夾若有保留決定說明，先讀；說明裡列的不要再當成漏網回報」。注意說明本身不能含原文個資，只寫類型與理由。

練習 2：把 ST-05 的「失敗時回哪站」改成只剩「no-go → 停，回 ST-04 換方向」，條件交辦寫進「唯一輸出」那格。ST-12 的「回產生它的那一站」是對的規則，只是沒有固定站號；把它改成「標『（依證據來源）』才放行」比直接判錯合理。

</details>

## 本章重點整理

- 先切站再寫 skill：每站一份唯一輸出、一個說得出的檢查、一條失敗時回哪站、一欄人負責的決定；站照「誰負責、怎麼驗」切，skill 照「Claude 要學的一套做法」切，不必一對一。
- skill 從現成的 prompt 長出來：寫成檔、自己跑檢查、輸入不合格就停、把審查教訓寫成「不做的事」；凍結 run 記雜湊，才查得到當時測的是哪一版。
- description 寫三段：吃什麼吐什麼、使用者會說的話、不該觸發（點名隔壁的 skill，也寫誰都不該接的）；長度在 claude.ai 的兩份官方說明下結論不同。
- 觸發測試要把邊界最近的 skill 一起裝、出刻意不用關鍵字的句子、用 stream-json 看 `Skill` 工具呼叫；15/15 是「沒找到錯」，不是「沒有錯」。
- 有 skill 與沒有 skill 的差別在流程（主題數、格式、自我核對、不越界排序），判斷層只差 11 對 15 處；對照組沒能自我核對，一部分是放行規則造成的，要分開寫。
- 審查決定要跟著資料走，否則每個接手的人（和 Claude）都會重問一次。

## 自我檢核

- [ ] 不看本章，說出合約表每站的五欄是什麼，以及為什麼 ST-02 和 ST-03 分兩站卻共用一個 skill。
- [ ] 同事說「我看了 `output.json`，skill 根本沒被叫」。你要他看哪個檔、找什麼字串？
- [ ] 沒有 skill 的那一次沒能跑 cite，原因是什麼？為什麼不能把它算成「沒有 skill 就不會自我核對」？
- [ ] 觸發測試為什麼要把 pm-feedback-synthesis、pm-prd、pm-eval 一起裝？EV4 為什麼由 pm-prd 接走是對的？
- [ ] 第一節的腳本把 ST-05 標成「下游!」，這是合約表錯了、腳本錯了，還是兩者都要改？
- [ ] 想一個你手上「看起來像錯、其實是刻意的決定」，它現在有沒有跟著產物交出去？

## 延伸閱讀

- **[Extend Claude with skills](https://code.claude.com/docs/en/skills)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：「Getting started」、「Configure skills」的「Frontmatter reference」與「Control who invokes a skill」、「Troubleshooting」的「Skill not triggering」「Skill triggers too often」
  - **學到什麼**：專案 `.claude/skills/<name>/SKILL.md` 的結構與觸發；本章第三、四節 description 的寫法與觸發測試，以及進階裡 `disable-model-invocation` 的用途
  - **前提知識**：會用 Claude Code
- **[Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Skill structure」的「Writing effective descriptions」、「Workflows and feedback loops」、「Evaluation and iteration」（Build evaluations first）、「Create verifiable intermediate outputs」
  - **學到什麼**：先寫評測再寫 skill、讓中間產物可以被驗證；對應本章「觸發句與審查清單在跑之前寫好」和 skill 第四步的 cite
  - **前提知識**：讀過上一條
- **[Equipping agents for the real world with Agent Skills](https://www.anthropic.com/research/equipping-agents-for-the-real-world-with-agent-skills)** — Barry Zhang、Keith Lazuka、Mahesh Murag，Anthropic（2025）
  - **讀哪裡**：「The anatomy of a skill」（含 Skills and the context window）、「Developing and evaluating skills」、「Security considerations when using Skills」
  - **學到什麼**：為什麼一開始只載入 name 與 description、叫了才讀本文（本章「底層機制」那張圖）；什麼時候該把步驟寫成腳本
  - **前提知識**：無
- **[Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude)** — Anthropic，Claude Help Center（持續更新，頁面標示 2026-11-10 修改）
  - **讀哪裡**：「Prerequisites」、「How to enable skills」、「Add and use custom skills」、「Privacy and security details」
  - **學到什麼**：第六節對照框的原始出處；讀的時候對照事實表 O-03，介面名稱正在改
  - **前提知識**：無
- **[Building effective agents](https://www.anthropic.com/research/building-effective-agents)** — Erik S.、Barry Zhang，Anthropic（2024）
  - **讀哪裡**：「When (and when not) to use agents」、「Building blocks, workflows, and agents」底下的 Prompt chaining、Routing
  - **學到什麼**：先用固定流程、真的需要才放手給 agent；合約表就是 prompt chaining 加閘門，pm-workflow 就是 routing
  - **前提知識**：無

合約表說了每站該交什麼，skill 讓 Claude 照著做；可是哪一次用了哪一版 skill、人改了什麼、改的地方有沒有重複出現，目前還沒有地方記。下一章替每次執行記一列，並從重複的人工修改替 pm-feedback-synthesis 改版。

→ [Ch 22 — 執行紀錄與版本管理](./22-run-log-versioning.md)

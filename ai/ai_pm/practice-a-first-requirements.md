# 練習 A — 30 則新回饋到一頁需求

> **目標**：把 Ch 3 的去識別與 Part 1（Ch 4–6）的方法在一批新回饋上從頭走一次。輸入是 batch2（FB-31～FB-60，30 則合成回饋，主題是跨辦公室排會）；你要交出四樣東西：去識別後的 CSV 與你的人工複核清單、PM 定案的主題表、一份「人改了什麼」的審查紀錄、一頁需求「排會建議」。每一樣都要過腳本檢查，而且你要說得出腳本全綠之後，還有哪些錯是你自己讀出來的。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Claude Code 2.1.333。指令都在 `ai/ai_pm/lab/` 底下執行，暫存放 `W=/tmp/aipm/pa`，貼出的輸出是作者實跑的結果（路徑寫成 `$W`）。作者寫這份練習時**沒有新的模型呼叫**；參考解答裡 Claude 的輸出來自凍結的 `runs/practice_a/synthesis`、`runs/practice_a/one_pager`（2026-12-02，`claude-opus-5-5`，配方 P，各一次呼叫）。你自己做會有兩次配方 P 呼叫。回饋、名冊、公司與人名**全部是合成的**，生成方式見 [data/feedback/README.md](./lab/data/feedback/README.md) 的開頭一段。

## 背景與動機

Ch 3–6 用 batch1 做出了「一句話訂會議室」的一頁需求。一個月後，客戶成功團隊又轉來 30 則回饋，這次幾乎都在講同一件事：**排會**。要約的人分散在台北、東京、首爾、倫敦、紐約，主辦人一個一個私訊問誰有空，問完房間沒了，改期後有人沒收到通知。

主管在週會上丟了一句：「排會這件事，下週一給我一頁：使用者到底在痛什麼、如果做『排會建議』要做到哪裡、不做什麼。」會議上還會有三個人問問題：

- 工程主管會問：「這個『10 則』是哪 10 則？我自己點得進去看嗎？」→ 主題表的每個數字都要回得到原文。
- 法務會問：「你把客戶的回饋貼進 Claude 了？裡面有沒有姓名、電話？」→ 交給 Claude 的只能是去識別後的版本，而且你要證明遮乾淨了。
- 設計主管會問：「這一頁裡哪些是使用者說的、哪些是你猜的？」→ 一頁需求的每一句都要標出處或「假設」。

這份練習模擬的就是這一週：PM 自己做去識別、讓 Claude 交主題與一頁需求的草稿、自己審、自己定案。核心主張和全課一樣：**人負責目標、取捨與驗收；AI 負責研究、草稿與產出。** Claude 會交出一份引用格式全對、腳本全綠的草稿；這份練習的重點是全綠之後你還讀得出什麼。

> 這份練習用到的方法在 [Ch 3](./03-deidentify-before-ai.md)（去識別）、[Ch 4](./04-feedback-synthesis.md)（拆觀察與主題）、[Ch 5](./05-grounding-check.md)（`trace.py cite` 的四種核對）、[Ch 6](./06-starter-card-one-pager.md)（一頁需求與出處檢查）都講過；這裡不重講，只把它們接成一條線、換一個案例。AI 起草時自己加需求的現象，[ai_bdd Ch 12](../ai_bdd/12-spec-kit-1x.md) 的「四、跑一次 /speckit-specify，再畫產物地圖」有實測。

**不要先看答案**：[data/feedback/README.md](./lab/data/feedback/README.md) 「batch2 與 final_batch」節裡摺疊的「作者筆記：batch2 的設計與陷阱」、`data/feedback/private/` 裡的 `review_terms.csv`、`mapping.csv`、`deid_log_batch2.csv`，以及 `artifacts/practice-a/`，都是本練習的答案。做完再打開。

## 任務規格

**輸入**（都在 `lab/` 底下）：

| 檔案 | 內容 | 誰能看 |
|---|---|---|
| `data/feedback/raw/batch2.csv` | FB-31～FB-60 原文，含個資 | 只有你；不准進 Claude 的工作目錄 |
| `data/feedback/private/roster.csv` | 名冊（模擬 CRM 匯出） | 只有你 |
| `runs/practice_a/synthesis/prompt.md` | 拆觀察、提主題、寫需求句的 prompt（和 Ch 4 同一份，只換檔名） | 你和 Claude |
| `runs/practice_a/one_pager/prompt.md` | 起草一頁需求的 prompt（方向「排會建議」由 PM 在 prompt 裡給定） | 你和 Claude |

**交付物與驗收標準**（全部放在 `$W`）：

| 交付物 | 驗收標準 |
|---|---|
| `review_terms.csv` | 你的人工複核清單：規則和名冊漏掉、你讀過後決定要遮的詞，每列寫 `found_in` 與 `how_found` |
| `deid/batch2.csv` | 用你的清單產生；`deid.py --check` 確定殘留 0、疑似 0；再用 LAB 的參考清單掃一次也是 0、0 |
| `themes.md` | 3–6 個主題，表頭有「主題、支持、則數、原句、需求句」；沒成為主題的回饋另列一張有「支持、則數、原句」欄的表；`trace.py cite` 0 FAIL；TH 編號只在本練習有效 |
| `themes-review.md` | Claude 原始主題 → 你的定案的編號對照，加上逐條改動，每條寫依據的 FB；至少 5 條 |
| `one-pager.md` | 六段（問題、目標使用者、目標與成功指標、範圍與不做、主要需求 3–5 條、待解問題），60 行以內；每一條列都有出處（TH、FB、產品規則或假設）；`prov.py` 問題 0 |
| `one-pager-review.md` | 草稿 → 定案改了什麼；至少一條是「腳本沒抓到、你讀出來的」 |

**規則**：

- Claude 的工作目錄裡只能有去識別後的 CSV（或你的 `themes.md`）和 prompt。`raw/`、`private/`、你的 `review_terms.csv` 都不能進去。
- 主題表裡的引文從 CSV 逐字複製；則數是「有幾則回饋提到」，不是「多少使用者受影響」。
- 一頁需求的方向固定是「排會建議」（使用者選好參加的人和會議長度，系統列出幾個大家都有空、也有合適房間的時段）。方向是 PM 給的，不是讓 Claude 選。

## 實作步驟建議

先準備暫存目錄：

```bash
cd ai/ai_pm/lab
export W=/tmp/aipm/pa          # 你的工作區：原始對照表、複核清單都在這裡
export C=/tmp/aipm/pa-claude   # Claude 的工作目錄，故意不放在 $W 底下
mkdir -p $W $C
```

### Step 1：第一輪去識別，讓 `--check` 列出它懷疑的

```bash
uv run python scripts/deid.py data/feedback/raw/batch2.csv --no-review --out-dir $W/pass1
uv run python scripts/deid.py --check --no-review $W/pass1/deid/batch2.csv
```

```
batch2：30 列（不含人工複核清單）
  規則：email 1、證號 0、員編 1、手機 2、市話 2（共 6 處）
  名冊：內文 16 處 → 14 人、2 家公司
  人工複核：內文 0 處
  tenant 欄：30 列換成公司代號（5 家）
  → $W/pass1/deid/batch2.csv
  → $W/pass1/private/mapping.csv（這一批 19 列）
  → $W/pass1/private/deid_log_batch2.csv（52 筆替換紀錄）
== $W/pass1/deid/batch2.csv（30 列）
確定殘留（規則或名冊抓得到卻還在）：0
疑似（需要人判斷）：3
（略：三筆疑似的內容，見參考解答）
已列入允許清單而略過：0
```

`--check` 列出的 3 筆是它懷疑的；它**不懷疑**的才是這一步的重點。把 `$W/pass1/deid/batch2.csv` 的 30 則從頭讀一遍，找規則、名冊與 `--check` 都沒反應、但讀了認得出是誰或在哪裡的字串。Ch 3 的人工複核就是在做這件事。

### Step 2：寫人工複核清單，重跑到 0／0，再拿參考清單自評

`review_terms.csv` 的欄位是 `term,kind,same_as,found_in,how_found,note`（`kind` 是 `person`、`company`、`address`；`same_as` 對不到本名就留空）。先寫表頭：

```bash
printf 'term,kind,same_as,found_in,how_found,note\n' > $W/review_terms.csv
```

把你決定要遮的詞一列一列加進去，然後重跑。`--out-dir $W` 會寫出 `$W/deid/` 與 `$W/private/`，不會動到 LAB 的檔案：

```bash
uv run python scripts/deid.py data/feedback/raw/batch2.csv --review $W/review_terms.csv --out-dir $W
uv run python scripts/deid.py --check --review $W/review_terms.csv $W/deid/batch2.csv
```

要到「確定殘留 0、疑似 0」才算這一輪做完。接著自評：不帶 `--review`，`--check` 會改用 LAB 的參考複核清單判「確定殘留」。

```bash
uv run python scripts/deid.py --check $W/deid/batch2.csv
cmp $W/deid/batch2.csv data/feedback/deid/batch2.csv && echo 和參考版一致
```

這裡出現確定殘留，就是你漏遮的詞。回去讀那一則，想清楚為什麼 Step 1 讀的時候沒認出來，再補進清單，直到這一步也是 0、0。`cmp` 只是參考：你遮得比參考版多（或 `kind` 選得不同）也會不一致，那時用 `diff` 看差在哪，說得出理由就好。

### Step 3：讓 Claude 拆觀察、提主題

照 Ch 4 的做法準備工作目錄（只放去識別後的 CSV 和 prompt），用配方 P 呼叫。工作目錄放在 `$C` 而不是 `$W` 底下，是為了讓 `private/` 和複核清單離 Claude 讀得到的地方遠一點：

```bash
mkdir -p $C/synth && cp $W/deid/batch2.csv runs/practice_a/synthesis/prompt.md $C/synth/
( cd $C/synth && claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project \
    --strict-mcp-config --no-session-persistence --max-turns 8 --output-format json \
    --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits \
    --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json )
uv run python -c "import json,sys; sys.stdout.write(json.load(open(sys.argv[1]))['result'])" \
  $C/synth/output.json > $C/synth/result.md
```

`claude -p` 那一段會呼叫模型，作者沒有重跑；你跑出來的草稿會和凍結版不同（主題切法、代表句、則數都可能不同），這是正常的。凍結那次（`runs/practice_a/synthesis/command.sh`）是 2026-12-02 跑的，沒有 `--permission-mode` 與 `--allowedTools` 兩個旗標（當時的配方 P 還沒有，[Ch 4](./04-feedback-synthesis.md) 第三節講過為什麼照實保留）；prompt 要 Claude 只讀檔、把結果寫在回覆裡，所以加了這兩個旗標之後，草稿也應該還在 `output.json` 的 `result` 欄位（這一點作者沒有用新旗標實跑確認）。沒有 Claude Code 可以用的話，拿凍結版做後面的步驟：`cp runs/practice_a/synthesis/result.md $C/synth/`。

上面那行擷取對凍結檔跑一次，和凍結的 `result.md` 一字不差：

```bash
uv run python -c "import json,sys; sys.stdout.write(json.load(open(sys.argv[1]))['result'])" \
  runs/practice_a/synthesis/output.json > $W/frozen_result.md
cmp $W/frozen_result.md runs/practice_a/synthesis/result.md && echo 一字不差
```

```
一字不差
```

`trace.py cite` 可以直接對整份回覆跑：它只檢查表頭同時有「支持」與「原句」的表，逐則觀察那張表會被略過。先對凍結版跑一次，看看「全綠」長什麼樣（凍結版是對參考的去識別版寫的，所以 `--csv` 指向 LAB 那份；檢查你自己的草稿時換成 `$W/deid/batch2.csv`）：

```bash
uv run python scripts/trace.py cite runs/practice_a/synthesis/result.md --csv data/feedback/deid/batch2.csv
```

```
cite runs/practice_a/synthesis/result.md ← data/feedback/deid/batch2.csv（30 則回饋；檢查 1 張表、6 列）
  [OK  ] 第 60 行 T1 約人找共同空檔太耗時，希望系統推薦或讓大家投票選時：支持 15 則、則數 15、引文逐字 2/2
  [OK  ] 第 61 行 T2 跨時區可開會的時段很少，難以找到：支持 9 則、則數 9、引文逐字 2/2
  [OK  ] 第 62 行 T3 找時間、訂房間、開線上連結要分開做：支持 8 則、則數 8、引文逐字 2/2
  [OK  ] 第 63 行 T4 訂房沒考慮遠端參加者與視訊設備：支持 3 則、則數 3、引文逐字 1/1
  [OK  ] 第 64 行 T5 會議改期時通知不完整：支持 3 則、則數 3、引文逐字 2/2
  [OK  ] 第 65 行 T6 空檔資料的準確度與隱私：支持 2 則、則數 2、引文逐字 2/2
總計：OK 6、WARN 0、FAIL 0
```

六個主題、11 句引文，全部逐字存在，則數全部等於自己列的支持數。**這份表還不能交**。Ch 5 說過，腳本查得到存在、逐字、則數、單則標記，查不到「這則回饋真的在講這個主題嗎」。下一步就是做腳本做不到的那一半。

### Step 4：審主題表、定案

把 `$C/synth/result.md` 的主題表複製成 `$W/themes.md`，逐列對照 `$W/deid/batch2.csv` 原文審。Ch 4 第六節的「拆、補、換、刪解法」是骨架；審這一批時，每一列問這六個問題：

1. 這個主題是痛點還是請求？兩種混在同一列時，讀的人分不出多少則在描述問題、多少則已經指定了做法。
2. 支持清單裡每一則，**讀原文**，真的在講這個主題嗎？有沒有漏掉該在的？
3. 有沒有業務轉述的「做成某某那樣」？先講解法的回饋，不能替那個做法加票。
4. 代表句是不是整批裡最誇大、最生動的那一句？最生動的那句會讓讀的人以為那種後果很常見。
5. 需求句有沒有把誇大的說法（「每週浪費一整天」）或解法帶進來？
6. 兩則性質不同的單則，有沒有被湊成一個主題？

從這裡到 Step 6 的指令讀的是你自己寫的檔，輸出因人而異，所以不貼；作者用參考解答的檔案代入跑過一次，確認指令本身可以執行。

沒成為主題的回饋，Claude 的原始輸出是寫成條列（「沒有歸進主題的回饋」）。把它改成有「支持、則數、原句」欄的表，單則寫「1（單則）」，`cite` 的 (d) 才檢查得到。每改一處，在 `$W/themes-review.md` 記一行：改了什麼、依據哪幾則 FB。改完跑：

```bash
uv run python scripts/trace.py cite $W/themes.md --csv $W/deid/batch2.csv
```

### Step 5：Claude 起草一頁需求，你改定

一頁需求的 prompt 讀的是你**定案後**的主題表，不是 Claude 的原始輸出（Ch 6 第二節的順序：先改定上游，再起草下游）。prompt 第一段寫死了「主題 TH-01～TH-06，另有 5 則單則」，那是作者定案版的數字。先把檔案複製過去：

```bash
mkdir -p $C/onepager && cp $W/themes.md runs/practice_a/one_pager/prompt.md $C/onepager/
```

你的定案不一樣，就先改 `$C/onepager/prompt.md` 的這一句，再呼叫：

```bash
( cd $C/onepager && claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project \
    --strict-mcp-config --no-session-persistence --max-turns 8 --output-format json \
    --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits \
    --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json )
uv run python -c "import json,sys; sys.stdout.write(json.load(open(sys.argv[1]))['result'])" \
  $C/onepager/output.json > $C/onepager/result.md
```

出處檢查用 Ch 6 第三節的 `prov.py`。Ch 6 的版本把主題表寫死成 `artifacts/themes.md`、錯誤訊息寫「不在 batch1」；這裡改成第一個參數讀主題表，其餘規則不變（每一條列都要有括號出處；同一個括號裡同時標 TH 和 FB 時，FB 要在那個 TH 的支持清單裡，或是單則；`--show` 另外列出「只標假設」的條列）：

```bash
cat > $W/prov.py <<'EOF'
import re, sys, pathlib
# 用法：prov.py <主題表> <要檢查的檔案>...（Ch 6 的版本把主題表寫死成 artifacts/themes.md）
args = [a for a in sys.argv[1:] if a != "--show"]
themes = pathlib.Path(args[0]).read_text(encoding="utf-8")
support, singles = {}, set()
for line in themes.splitlines():
    if m := re.match(r"\| (TH-\d\d) [^|]*\| ([^|]*) \|", line):
        support[m[1]] = set(re.findall(r"FB-\d\d", m[2]))
    if m := re.match(r"\| [^|]+ \| (FB-\d\d) \| 1（單則）", line):
        singles.add(m[1])
known_fb = set().union(*support.values()) | singles

def ths(s):  # 「TH-01～TH-03」展開成三個
    out = set(re.findall(r"TH-\d\d", s))
    for a, b in re.findall(r"TH-(\d\d)～TH-(\d\d)", s):
        out |= {f"TH-{i:02d}" for i in range(int(a), int(b) + 1)}
    return out

show = "--show" in sys.argv
for path in args[1:]:
    items, assume_only, problems = 0, [], []
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not re.match(r"\s*(- |\d+\. )", line) or line.rstrip().endswith("："):
            continue  # 只看條列；以「：」結尾的是帶出子項目的引言
        items += 1
        tags = [g for g in re.findall(r"（([^（）]*)）", line)
                if re.search(r"TH-\d\d|FB-\d\d|產品規則|假設", g)]
        if not tags:
            problems.append(f"第 {n} 行 沒有出處：{line.strip()[:28]}…")
        elif all(not re.search(r"TH-|FB-|產品規則", g) for g in tags):
            assume_only.append(f"第 {n} 行 {line.strip()[:34]}…")
        for g in tags:
            for th in ths(g) - support.keys():
                problems.append(f"第 {n} 行 {th} 不存在")
            ok = set().union(*(support.get(t, set()) for t in ths(g))) | singles
            for fb in re.findall(r"FB-\d\d", g):
                if fb not in known_fb:
                    problems.append(f"第 {n} 行 {fb} 不在主題表裡")
                elif ths(g) and fb not in ok:
                    problems.append(f"第 {n} 行 {fb} 不在 {'、'.join(sorted(ths(g)))} 的支持清單，也不是單則")
    print(f"{path}：條列 {items}，只標假設 {len(assume_only)}，問題 {len(problems)}")
    for p in problems + (assume_only if show else []):
        print("  " + p)
EOF
```

```bash
uv run python $W/prov.py $W/themes.md $C/onepager/result.md --show
```

「問題」要修到 0；「只標假設」那幾條逐一問：主題表裡真的沒有依據嗎？然後做腳本做不到的事：把每一條需求拿到最難的情境下試一次。這一批有台北、東京、首爾、倫敦、紐約五地，[Ch 2](./02-case-and-data.md) 第六節列的時區事實（東京、首爾比台北快 1 小時，倫敦 12 月慢 8 小時，紐約 12 月慢 13 小時）加上 R3 的 08:00–20:00，夠你算出哪一條需求寫得出來、做不出來。改定的版本存成 `$W/one-pager.md`，改了什麼寫進 `$W/one-pager-review.md`。

### Step 6：交件前一次跑完

```bash
uv run python scripts/deid.py --check --review $W/review_terms.csv $W/deid/batch2.csv
uv run python scripts/deid.py --check $W/deid/batch2.csv
uv run python scripts/trace.py cite $W/themes.md --csv $W/deid/batch2.csv
uv run python $W/prov.py $W/themes.md $W/one-pager.md
wc -l $W/one-pager.md
```

前四行都要 0 個問題（`--check` 是「確定殘留 0、疑似 0」，`cite` 是「FAIL 0」），最後一行不超過 60。

## 測試用例

第 1～3 條就是 Step 1～2 本身，第 10 條直接讀凍結檔；其餘都在 `$W/t/` 的副本上做，不動 LAB 的檔案。「實跑」欄是作者跑出的結果：第 1 條的輸出見 Step 1；第 2 條三列清單就做得到，第 3 條要完整清單才是 0、0，兩條的輸出都在參考解答第一段；第 10 條就是 Step 3 那份全綠的輸出；第 4、6～9 條的完整輸出貼在表格下面；第 5、11、12 條會透露答案，輸出放在參考解答裡。

| # | 輸入／操作 | 預期 | 實跑 |
|---|---|---|---|
| 1 | Step 1：`--check --no-review` 掃第一輪 | 確定殘留 0、疑似 3，exit 1 | 相同 |
| 2 | 你的清單 → 用你的清單 `--check` | 確定殘留 0、疑似 0，exit 0 | 相同 |
| 3 | 自評：不帶 `--review` 再 `--check`；`cmp` 參考版 | 0、0；「和參考版一致」 | 相同 |
| 4 | 個資殘留：在去識別版放回一支國際格式手機與一個名冊上的姓名 | 確定殘留 2（手機、名冊），另有疑似 1（長數字），exit 1 | 相同 |
| 5 | 漏詞的清單：只放 `--check` 懷疑的那 3 個詞 | 用你的清單掃：0、0（**看起來過了**）；用參考清單掃：確定殘留 > 0，exit 1 | 相同 |
| 6 | 主題表支持欄加一個不存在的 FB-61（則數一起改） | FAIL (a)「FB-61 不存在」 | 相同 |
| 7 | 代表句刪掉兩個字（模型改寫原句的典型樣子） | FAIL (b)，指出從哪個字開始對不上 | 相同 |
| 8 | 則數改得比支持清單多 1 | FAIL (c)「則數寫 4，支持欄列了 3 則」 | 相同 |
| 9 | 一列只剩一則支持，則數寫「1」 | FAIL (d)「只有一則支持，沒有標『單則』」；改成「1（單則）」後 OK | 相同 |
| 10 | Claude 的原始主題表（凍結版）原樣跑 `cite` | 全部 OK（**邊界**：全綠不代表能交，見參考解答） | 相同 |
| 11 | 一頁需求刪掉一條需求的出處 | `prov.py`：「第 N 行 沒有出處」 | 相同 |
| 12 | 一頁需求把一個 FB 標到它不支持的 TH 底下 | `prov.py`：「FB 不在 TH 的支持清單，也不是單則」 | 相同 |

第 4 條：從參考的去識別版做一份副本，放回 FB-55 原本的國際格式手機，並把「人員K」換回名冊上的本名「江柏翰」：

```bash
mkdir -p $W/t
sed -e 's/我的手機 〔手機〕/我的手機 +886 935 246 810/' -e 's/我要找人員K/我要找江柏翰/' \
  data/feedback/deid/batch2.csv > $W/t/leak.csv
uv run python scripts/deid.py --check $W/t/leak.csv
```

```
== $W/t/leak.csv（30 列）
確定殘留（規則或名冊抓得到卻還在）：2
  FB-55   手機     「+886 935 246 810」  …有人的空檔？⏎我的手機 +886 935 246 810…
  FB-55   名冊／複核  「江柏翰」  …我要找江柏翰、人員Q 和紐約的兩位同…
疑似（需要人判斷）：1
  FB-55   長數字    「886 935 246 810」  …人的空檔？⏎我的手機 +886 935 246 810…
已列入允許清單而略過：0
```

同一支手機被報兩次：一次是規則（確定殘留），一次是「長數字」線索（疑似）。`--check` 寧可多報，由人判斷。

第 6～9 條：在 Claude 原始主題表的副本上一次做四處修改。Claude 的原始輸出就是你 Step 4 的起點，用它做不會透露你的定案：

```bash
cp runs/practice_a/synthesis/result.md $W/t/broken.md
uv run python - $W/t/broken.md <<'EOF'
import sys, pathlib
p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
edits = [
    ("FB-42、FB-50、FB-57 | 3 |", "FB-42、FB-50、FB-57、FB-61 | 4 |"),  # (a) 不存在的 FB
    ("系統裡直接看到兩地", "系統裡看到兩地"),                            # (b) 改寫原句
    ("FB-38、FB-52、FB-58 | 3 |", "FB-38、FB-52、FB-58 | 4 |"),        # (c) 則數不符
    ("FB-51、FB-56 | 2 |", "FB-56 | 1 |"),                              # (d) 只剩一則
    ("；「要顯示我有沒有空可以，但會議標題、跟誰開會，不應該讓整個公司都看得到。」（FB-51）", ""),
]
for old, new in edits:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
EOF
uv run python scripts/trace.py cite $W/t/broken.md --csv data/feedback/deid/batch2.csv
```

```
cite $W/t/broken.md ← data/feedback/deid/batch2.csv（30 則回饋；檢查 1 張表、6 列）
  [OK  ] 第 60 行 T1 約人找共同空檔太耗時，希望系統推薦或讓大家投票選時：支持 15 則、則數 15、引文逐字 2/2
  [FAIL] 第 61 行 T2 跨時區可開會的時段很少，難以找到：支持 9 則、則數 9、引文逐字 1/2
         - (b) 不在 FB-33 原文裡：「有沒有辦法在系統裡看到兩地都在上班的…」；「沒有辦法在系統裡」之後，引文是「看到兩地都在上班」，原文是「直接看到兩地都在」
  [OK  ] 第 62 行 T3 找時間、訂房間、開線上連結要分開做：支持 8 則、則數 8、引文逐字 2/2
  [FAIL] 第 63 行 T4 訂房沒考慮遠端參加者與視訊設備：支持 3 則、則數 4、引文逐字 1/1
         - (c) 則數寫 4，支持欄列了 3 則
  [FAIL] 第 64 行 T5 會議改期時通知不完整：支持 4 則、則數 4、引文逐字 2/2
         - (a) FB-61 不存在
  [FAIL] 第 65 行 T6 空檔資料的準確度與隱私：支持 1 則、則數 1、引文逐字 1/1
         - (d) 只有一則支持，沒有標「單則」
總計：OK 2、WARN 0、FAIL 4
```

`assert` 是為了確定每一處修改真的套上了：原句被改過、字串對不上時，腳本會在這裡停下，而不是產生一份「沒改到卻全綠」的對照組。第 9 條的後半，把 T6 的則數補上標記：

```bash
sed 's/| FB-56 | 1 |/| FB-56 | 1（單則） |/' $W/t/broken.md > $W/t/fixed_d.md
uv run python scripts/trace.py cite $W/t/fixed_d.md --csv data/feedback/deid/batch2.csv | grep -E "第 65 行|總計"
```

```
  [OK  ] 第 65 行 T6 空檔資料的準確度與隱私：支持 1 則、則數 1、引文逐字 1/1
總計：OK 3、WARN 0、FAIL 3
```

## 完整參考解答

**做完再看**！主題切法沒有唯一答案；對答案時看的是「你的每個決定說得出依據嗎」，不是「和作者切得一不一樣」。參考產物在 [artifacts/practice-a/](./lab/artifacts/practice-a/themes.md)：`themes.md`（定案主題表）、`claude-themes.md`（Claude 原始主題表的機械擷取）、`cite-check.txt`（兩份表的 `cite` 輸出）、`one-pager.md`（定案一頁需求）、`review.md`（兩段的審查紀錄）。審查者是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

<details>
<summary>點開參考解答</summary>

### 一、去識別：`--check` 懷疑 3 個，漏了 2 個

Step 1 的三筆疑似：

```
疑似（需要人判斷）：3
  FB-47   暱稱     「阿凱」  …我們業務的阿凱最慘，他要約東京的客戶、…
  FB-50   公司     「豐岳科技」  …我們跟「豐岳科技 年度合約續約」那場會，…
  FB-55   英文名    「Kevin」  …我要找人員K、Kevin 和紐約的兩位同事開會，…
```

三個都該遮：暱稱和不在名冊的英文名認得出是誰；「豐岳科技」是租戶的客戶，出現在會議標題裡，名冊只收我們自己的客戶，所以抓不到。

測試用例第 5 條就是複核清單只放這三列的結果。在 `$W/t/` 做，不動你自己的清單：

```bash
mkdir -p $W/t
cat > $W/t/review3.csv <<'EOF'
term,kind,same_as,found_in,how_found,note
阿凱,person,,batch2 FB-47,--check 暱稱,暱稱；名冊對不到是誰
豐岳科技,company,,batch2 FB-50,--check 公司,租戶的客戶，出現在會議標題
Kevin,person,,batch2 FB-55,--check 英文名,不在名冊的英文名
EOF
uv run python scripts/deid.py data/feedback/raw/batch2.csv --review $W/t/review3.csv --out-dir $W/t/r3 | sed -n 4p
uv run python scripts/deid.py --check --review $W/t/review3.csv $W/t/r3/deid/batch2.csv | sed -n 2,3p
uv run python scripts/deid.py --check $W/t/r3/deid/batch2.csv
```

```
  人工複核：內文 3 處 → 2 人、1 家公司
確定殘留（規則或名冊抓得到卻還在）：0
疑似（需要人判斷）：0
== $W/t/r3/deid/batch2.csv（30 列）
確定殘留（規則或名冊抓得到卻還在）：2
  FB-36   名冊／複核  「柯品妤」  …兩三個。我們現在都是秘書柯品妤手動對三個人的行事曆，她…
  FB-53   名冊／複核  「內湖瑞光路」  …順便登記訪客車位？我們在內湖瑞光路那棟，訪客車位只有兩格。…
疑似（需要人判斷）：0
已列入允許清單而略過：0
```

用自己的三列清單掃，0、0，看起來過了；改用參考清單掃，出現兩個確定殘留。這兩個是 `--check` 也沒有線索的：「柯品妤」是全名，前面是「秘書」不是「柯小姐」這種姓加稱謂，`--check` 的稱謂規則對不上；「內湖瑞光路」沒有段、巷、弄、號、樓，地址規則對不上。只有從頭讀才找得到。這就是 Step 1 要你讀全文、而不是只處理 `--check` 列出來的原因：**你自己的 `--check` 0／0，只證明你清單上的詞都遮掉了，不證明清單是完整的。**

完整的清單（`how_found` 照實寫是怎麼找到的）：

```
term,kind,same_as,found_in,how_found,note
阿凱,person,,batch2 FB-47,--check 暱稱,暱稱；名冊對不到是誰
豐岳科技,company,,batch2 FB-50,--check 公司,租戶的客戶，出現在會議標題
Kevin,person,,batch2 FB-55,--check 英文名,不在名冊的英文名
柯品妤,person,,batch2 FB-36,人工通讀,不在名冊；--check 沒有抓到
內湖瑞光路,address,,batch2 FB-53,人工通讀,地址片段；沒有段、巷、弄、號、樓
```

清單補齊、存成 `$W/review_terms.csv` 之後，重跑並自評：

```bash
uv run python scripts/deid.py data/feedback/raw/batch2.csv --review $W/review_terms.csv --out-dir $W | sed -n 4p
uv run python scripts/deid.py --check $W/deid/batch2.csv | sed -n 2,3p
cmp $W/deid/batch2.csv data/feedback/deid/batch2.csv && echo 和參考版一致
awk -F, 'NR>1 && $2=="text"{print $1}' $W/private/deid_log_batch2.csv | sort -u | wc -l
```

```
  人工複核：內文 5 處 → 3 人、1 家公司、1 處地址
確定殘留（規則或名冊抓得到卻還在）：0
疑似（需要人判斷）：0
和參考版一致
      13
```

最後一行是內文被替換過的回饋則數：30 則裡有 13 則含個資。清單列的順序和參考清單不同也沒關係，`deid.py` 依「第一次出現」的順序給代號，產出一字不差。

### 二、主題表：Claude 的 6 列 → 定案的 6 個主題＋5 則單則

先看 Claude 的逐則觀察：

```bash
grep '^| FB-' runs/practice_a/synthesis/result.md | cut -d'|' -f2 | sort -u | wc -l
grep '^| FB-' runs/practice_a/synthesis/result.md | cut -d'|' -f3 | sort | uniq -c
```

```
      30
   2  其他 
  30  痛點 
   1  稱讚 
  15  請求 
```

四類加起來 48 列觀察，30 則都有。第一步做得完整，問題在第二步。定案的主題表（`themes.md` 只留三欄，原句、需求句、注意欄見原檔）：

```bash
grep -E '^\| (TH-|只公開|行事曆|業務|價格|訪客)' artifacts/practice-a/themes.md | cut -d'|' -f2-4
```

```
 TH-01 確認誰有空要一個一個問，來回好幾輪 | FB-31、FB-32、FB-35、FB-36、FB-43、FB-45、FB-47、FB-48、FB-55、FB-60 | 10 
 TH-02 跨時區能開會的時段很少，要自己對時差 | FB-31、FB-33、FB-36、FB-40、FB-44、FB-47、FB-48、FB-49、FB-52 | 9 
 TH-03 時間談定了，房間已經沒了 | FB-32、FB-37、FB-45、FB-52、FB-54 | 5 
 TH-04 遠端參加的人被漏掉：連結、人數、視訊設備 | FB-34、FB-38、FB-42、FB-46、FB-54、FB-58 | 6 
 TH-05 請求：希望系統直接列出可行的時段 | FB-37、FB-41、FB-45、FB-48、FB-49、FB-54 | 6 
 TH-06 改期之後，不是每個人都收到新的時間或連結 | FB-42、FB-50、FB-57 | 3 
 只公開有沒有空，不公開會議內容 | FB-51 | 1（單則） 
 行事曆同步延遲 | FB-56 | 1（單則） 
 業務轉述「做成投票表單」 | FB-59 | 1（單則） 
 價格 | FB-39 | 1（單則） 
 訪客停車 | FB-53 | 1（單則） 
```

編號對照（摘自 [review.md](./lab/artifacts/practice-a/review.md)）：

| Claude | 定案 | 支持數 Claude → 定案 |
|---|---|---|
| T1 約人找共同空檔太耗時，希望系統推薦或讓大家投票選時段 | TH-01（痛點）＋ TH-05（請求） | 15 → 10 ＋ 6 |
| T2 跨時區可開會的時段很少，難以找到 | TH-02 | 9 → 9 |
| T3 找時間、訂房間、開線上連結要分開做 | TH-03 時間談定了，房間已經沒了 | 8 → 5 |
| T4 訂房沒考慮遠端參加者與視訊設備 | TH-04 遠端參加的人被漏掉 | 3 → 6 |
| T5 會議改期時通知不完整 | TH-06 | 3 → 3 |
| T6 空檔資料的準確度與隱私 | 拆成 FB-51、FB-56 兩則單則 | 2 → 1 ＋ 1 |

最關鍵的五個改動，每一個 `cite` 都抓不到：

1. **T1 拆成痛點與請求**。15 則混在一列，「一個一個問」的痛點和「希望系統推薦或讓大家投票」的請求分不開。TH-05 的注意欄寫明它背後的痛點是 TH-01～TH-03，做方案時不能直接把請求當需求。
2. **FB-59 移出 T1**。業務轉述「做成投票表單那樣」是先講解法；背後的需要已經由 TH-01 的其他則支持。留在 T1，等於讓一則二手轉述替「投票」這個做法加票。
3. **代表句拿掉誇大與最生動的那句**。T1 的代表句「喬一個會議時間比開會本身還累」來自 FB-35，那則的「全部門每週至少浪費一整天」是一位 app store 評論者的說法，Claude 還把「甚至每週浪費一整天」寫進需求句。T5 的代表句來自 FB-57（首爾同事等到半夜，之後不參加了），是整批最生動的一則。定案都換成描述做法的句子，FB-35、FB-57 留在支持清單，注意欄寫明只算 1 則。
4. **連結問題從 T3 移到 TH-04**。T3 把「時間和房間分開找導致房間被訂走」和「線上連結要另外開、換房後連結沒更新」放在一起；後者的受害者是遠端參加的人，和 T4 同一群人、同一種後果。T3 收窄成 5 則，TH-04 擴大成 6 則。
5. **T6 拆開，不成主題**。FB-51 是任何排會解法都要守的限制（只給空閒／忙碌，不給會議內容），FB-56 是要轉工程的 bug。各只有一則，列進第二張表、標單則，處理欄寫它們對排會方向的影響。

`review.md` 還記了 FB-41（客戶甲是我們的租戶，「現在用的競品」語意不清，改成待問業務）、T2 換代表句（Claude 選的兩句都是請求）等其他改動；也記了「沒改、但值得記下的」：FB-57 放進 TH-02 也說得通，則數就變 10，重點是寫出理由。定案版跑 `cite`：

```bash
uv run python scripts/trace.py cite artifacts/practice-a/themes.md --csv $W/deid/batch2.csv | tail -1
```

```
總計：OK 11、WARN 0、FAIL 0
```

Claude 的原始表 6 列全綠，定案表 11 列全綠。兩份都綠，差別全在腳本看不到的那一層。

### 三、一頁需求：出處全對的草稿，有一條需求做不到

```bash
wc -l runs/practice_a/one_pager/result.md artifacts/practice-a/one-pager.md
uv run python $W/prov.py artifacts/practice-a/themes.md runs/practice_a/one_pager/result.md artifacts/practice-a/one-pager.md --show
```

```
      46 runs/practice_a/one_pager/result.md
      55 artifacts/practice-a/one-pager.md
     101 total
runs/practice_a/one_pager/result.md：條列 30，只標假設 3，問題 0
  第 8 行 - 則數是「幾則回饋提到」，不等於「多少使用者受影響」（假設：影響範…
  第 45 行 - 「上班時間」怎麼定：每個人自己設定、看所在地，還是公司統一規定（…
  第 47 行 - 參加者會不會包含公司外部或沒有帳號的人？themes.md 沒有…
artifacts/practice-a/one-pager.md：條列 32，只標假設 1，問題 0
  第 51 行 - 列出共同空檔本身是確定性計算；AI 負責哪一段（一句話描述會議、…
```

草稿問題 0：每一條都有出處，FB 都標在對的 TH 底下。「只標假設」的三條裡有兩條標錯了：第 8 行說則數不等於受影響人數，那是讀主題表的規則，主題表自己寫了，不是假設；第 47 行說外部參加者「themes.md 沒有資料」，可是 TH-01 的支持則裡就有：FB-47 要約「東京的客戶」、FB-48 要約「東京客戶」，FB-43 是「客戶要來的時候」。`--show` 不判斷對錯，它把該讀的那幾行挑出來。

最重要的改動腳本完全看不到。草稿的需求 4：

```
4. 參加者橫跨不同時區時，每個時段都標出各參加者的當地時間，而且只列出各地都在上班時間內的時段（TH-02；FB-33、FB-52）。
```

用 Ch 2 的時區事實算一次：紐約 12 月比台北慢 13 小時，紐約 09:00 是台北 22:00，已經超出 R3 的 08:00–20:00。FB-44 自己就說能開的只有「台北早上 8、9 點（紐約前一天晚上 7、8 點）或台北晚上」。照草稿的寫法，台北與紐約的會議永遠列不出任何時段。定案：

```
4. 跨時區時，每個時段標出各參加者的當地時間；各地沒有共同上班時段時要明說，並列出最接近的選項讓主辦人決定誰遷就，例如紐約 09:00 = 台北 22:00 已超出 08:00–20:00（TH-02；FB-44）。
```

對應的成功指標也從「所有建議時段都落在每位參加者的上班時間內」改成「每個建議時段都不違反預約規則，所列各地當地時間全部正確」。其他三個主要改動（全文見 [one-pager.md](./lab/artifacts/practice-a/one-pager.md) 與 review.md 第二段）：

- **補上最大的前提**：系統要讀得到參加者的空閒／忙碌，而且只讀這一層（FB-51、FB-56）。草稿的需求 1「系統列出幾個（例如 3 個）所有參加者都有空的時段」沒交代空檔資料從哪裡來，整個方向的可行性壓在這上面。
- **問「AI 負責哪一段」**：選人、選長度、列出共同空檔、附可訂房間，這些本身是確定性計算。定案把「AI 負責什麼」寫進待解問題，留給練習 B 的文字型 PoC 回答，而不是預設。
- **成功指標換量測段落**：草稿量「從選完參加者到預約成功，中位時間不超過 5 分鐘」，但 TH-01 痛的是來回好幾天，那段時間大多在等人回覆。定案改量「從發起到預約成立的總時間」，先量現行做法的基準，門檻標假設；FB-54 的「省下一半的時間」是一位使用者的估計，不能當基準。

最後，測試用例第 11、12 條在定案的副本上做（`sed -i ''` 是 macOS 寫法，Linux 用 `sed -i`）：

```bash
cp artifacts/practice-a/one-pager.md $W/t/bad1.md
sed -i '' -e 's/（產品規則 R1–R3、P1）。/。/' -e 's/（TH-02；FB-44）。/（TH-02；FB-58）。/' $W/t/bad1.md
uv run python $W/prov.py artifacts/practice-a/themes.md $W/t/bad1.md
```

```
$W/t/bad1.md：條列 32，只標假設 1，問題 2
  第 43 行 沒有出處：3. 建議的時段與房間都遵守預約規則：同房不重疊、08:…
  第 44 行 FB-58 不在 TH-02 的支持清單，也不是單則
```

### 四、這份練習想讓你看到的

三個腳本（`deid.py --check`、`trace.py cite`、`prov.py`）對作者的參考解答都是全綠，對 Claude 的草稿也都是全綠。腳本擋下的是格式與計數的錯，這些錯 Claude 這次一個都沒犯；需要人的是三件事：從頭讀原文找規則漏掉的個資、讀懂每一則回饋屬於哪裡、把每條需求拿到最難的情境下算一次。

</details>

## 如果你卡住了

1. **Step 2 自評一直有確定殘留，可是你讀不出哪裡有個資**：`--check` 的輸出會印出那一則的編號和前後文。回去讀那一則的**原文**（`raw/batch2.csv`），問自己：如果你是那家公司的同事，看到這句話，認不認得出是誰、在哪裡？全名不一定帶「先生／小姐」，地址不一定帶「號」。
2. **主題切不下去，每個主題都跟別的重疊**：先別急著分主題。回到 Step 3 的逐則觀察表，只看「類型」欄：把所有「請求」先抽出來放一邊，剩下的痛點通常會自己分群。一則回饋可以同時支持兩個主題，但要說得出它在兩邊各講了什麼。
3. **`cite` 報 (b) 不逐字，可是你明明是複製的**：空白不是原因：比對時它已經忽略空白與換行（全形空白也一樣）。常見原因是標點被換掉，例如從 Excel 或輸入法複製時，全形「？」變成半形「?」、引號被換成彎引號。`cite` 會印出從哪個字開始對不上，剩下的差異一定是字不同。
4. **不知道哪些是 Claude 加的需求**：拿一頁需求草稿的每一條，到你的主題表裡找它標的 TH 那一列，讀那一列的原句與需求句。主題表裡找不到的內容（例如「每位參加者的上班時間」這個概念從哪來？）就是 Claude 自己補的，要嘛標假設、要嘛刪。
5. **一頁需求超過 60 行**：先刪「問題」段裡重複主題表的描述，那段的用途是讓讀者知道痛點與則數，不是重寫主題表。真的放不下，代表方向太大，把一部分移到「不做」。
6. **沒有 Claude Code 或不想用終端機**：可以在 claude.ai 上傳 `$W/deid/batch2.csv` 並貼同一份 prompt，這條路徑本課**未實測**，不提供點擊路徑。上傳的只能是去識別後的版本；個人方案的對話是否用於訓練取決於你的隱私設定（[事實表](./lab/facts/claude-ai-facts.md) D-02、D-04，依官方說明，查證日 2026-12-02）。腳本仍在本機跑。

## 延伸挑戰（加分）

- **補一張起點卡**：參考解答跳過了起點卡，直接從主題表起草一頁需求。照 Ch 6 的七欄為「排會建議」寫一張，再拿它重跑 Step 5，比較一頁需求的草稿多了或少了什麼。
- **同一份 prompt 跑兩次**：Step 3 用同一份 prompt 再跑一次，把兩次的主題表都過 `cite`、都和你的定案比。兩次草稿的主題切法一樣嗎？哪些差異會改變你最後的定案，哪些不會？
- **FB-57 該不該進 TH-02**：參考解答沒有放（它的主軸是改期沒通知到人），但 review.md 承認放進去也說得通。寫一段兩邊的論點，決定一邊，改主題表、重跑 `cite`。
- **分機號碼要不要遮**：`grep -n 分機 $W/deid/batch2.csv` 會看到 FB-33 的「分機 1203」留著，`--check` 也沒有標。它和人名已經分開了；你會遮嗎？寫下你的理由，如果要遮，決定加進 `review_terms.csv` 還是改規則。
- **給 `prov.py` 加一條規則**：一頁需求「問題」段要交代主題表的每一個 TH，或在「範圍與不做」說明為什麼不處理。對草稿與定案各跑一次，看看草稿漏了什麼（Ch 6 動手練習第 3 題是同一個問題在 batch1 上的版本）。

## 自我檢核

- [ ] `deid.py --check --review 我的清單` 掃出 0、0，證明了什麼、沒證明什麼？這份練習可以再跑哪一個指令知道清單漏了詞？真實工作沒有參考清單時，靠什麼？
- [ ] 我的人工複核清單裡，每一列的 `how_found` 都寫了是 `--check` 抓到還是我讀出來的
- [ ] 不看測試用例，寫出讓 `trace.py cite` 分別報 (a)、(b)、(c)、(d) 的四種改法；再舉一個這批資料裡 `cite` 全綠、主題表卻還不能交的實例
- [ ] 我的主題表裡，痛點和請求沒有混在同一列；業務轉述的解法沒有替任何主題加票
- [ ] 不查表：R3 的台北 08:00–20:00，換成紐約 12 月是幾點到幾點？草稿需求 4「只列出各地都在上班時間內的時段」為什麼在台北與紐約之間做不到？你的一頁需求每一條都這樣算過了嗎？
- [ ] 我的兩份審查紀錄裡，至少各有一條是腳本全綠之後我自己讀出來的
- [ ] 我能說出我的主題切法和參考解答的一個差異，以及我為什麼這樣切

Part 1 到這裡結束：你能把一批回饋安全地交給 Claude、拿回一份可回溯的主題表、收斂成一頁需求。這一頁留了一個大問題沒回答：排會建議裡到底哪一段需要 AI、模型做不做得到。Part 2 從能力邊界開始回答它；練習 B 會帶著 PoC 的證據回頭調整這份一頁需求的範圍。

→ [Ch 7 — AI 能做與不能做：把能力邊界換成產品風險](./07-ai-capability-boundaries.md)

# Ch 34 — 一頁產品案例與證據索引

> **目標**：把前面各章的產物壓成一頁產品案例，順序是使用者問題、有出處的洞察、選了什麼與放棄什麼、前後對照、上線結論、學到什麼。每一句可以被質疑的話編成宣稱 C1…，每條宣稱在證據索引裡指到某個產物的某個位置（EV-01…）。先用 `trace.py evidence` 檢查證據在不在、指不指得到，再請全新 context 的 Claude 逐條讀證據，找出證據撐不住的宣稱。找到之後改宣稱，證據不動。參考答案有 40 條宣稱、59 條證據，Claude 判了 6 條「部分支持」，6 條都改了。第一次審查因為工作目錄的路徑被攤平而失敗，那次紀錄也保留著。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Claude Code 2.1.333。本章**沒有新的模型呼叫**。逐條審查的結果凍結在 `runs/ch34_claim_check`（配方 P、`claude-opus-5-5`、只開 Read，2026-12-03），失敗的第一次在 `runs/ch34_claim_check_attempt1`。上游檢查和 `trace.py evidence` 的輸出凍結在 `runs/ch34_upstream`、`runs/ch34_evidence`，兩者都是確定性腳本跑出來的。案例和證據索引（`artifacts/case-study.md`、`evidence-index.md`）由作者（寫這門課的 Claude，`claude-opus-5-5`）扮演 PM 撰寫。案例引用的回饋、請求、行事曆和產品事件全部是**合成**資料，評測標註與門檻判定也都由作者完成。指令在 `ai/ai_pm/lab/` 底下執行，只讀檔；會產生新檔的指令寫到 `W=/tmp/aipm/ch34`。

## 為什麼需要這個？

「一句話訂會議室」跑完了一輪，Ch 33 照事前寫好的門檻判定「只開試點」。季度產品回顧時，主管給你五分鐘和一頁紙，要你說清楚這個功能做了什麼、有沒有效、接下來需要什麼。台下每個人關心的事不一樣：

- 主管：「所以 AI 有效嗎？92% 指的是什麼的 92%？」
- 財務：「這個功能回本嗎？」
- 資料負責人：「洩漏是 0 筆，可是那是模型變乖了，還是我們根本沒把姓名給它？」
- 隔壁組的 PM：「你們那些回饋，真的是使用者講的嗎？」

前面三十幾章的產物都在 LAB 裡，每一份都查得到出處。難的是壓縮。幾十份產物壓成一頁，最先被刪的是限定詞：「離線評測的通過率」會縮成「通過率」，「在 ICC 為 0 的假設下量得出」會縮成「量得出」，「則數同票，我們挑了其中兩個」會縮成「前三大」。這些縮寫一個一個看都還說得過去，放在一起就成了一份比證據說得更滿的案例。本章的參考案例在審查前就有六處這種情況，第五節會一條一條看。

誠實的案例通常不好看。本案的結論是：只開試點，因為 GATE-03 差了一次；改善有一大塊分不出是 prompt 的功勞還是情境的功勞；商業提案不回本；試點的規模量不出護欄；資料全部是合成的，標註只有作者一個人做。這一頁要把這些都寫進去，而且每一句都要查得到證據。

本章交出兩份檔：[case-study.md](./lab/artifacts/case-study.md) 是一頁案例，宣稱 C1～C40；[evidence-index.md](./lab/artifacts/evidence-index.md) 是證據索引，EV-01～EV-59。另外附上兩道檢查的凍結紀錄：腳本檢查證據在不在，Claude 逐條判斷證據撐不撐得住宣稱。

## 先建立直覺：博物館的展品說明牌與館藏登錄號

博物館展櫃旁的說明牌只有幾行字，例如「青瓷碗，北宋，越窯，某年入藏」，每個詞都可能被追問。說明牌角落有一串館藏登錄號，拿去翻登錄簿，就查得到物件放在哪個庫房、哪一櫃、哪一層，入藏來源和鑑定紀錄也在裡面。每年盤點時，登錄員拿著登錄簿逐號到庫房找實物。研究員改說明牌時要讀鑑定報告：報告只寫到「傳為北宋」，說明牌就不能寫「北宋」。要改的是說明牌，碗留在原處不動。

```
  博物館                                        一頁產品案例
  ──────                                        ──────────────
  說明牌上的一句話                              案例裡的一句宣稱，句尾標〔C26〕
  說明牌角落的館藏登錄號                        證據編號 EV-39、EV-40
  登錄簿：登錄號 → 庫房、櫃位、層架             證據索引：EV → 產物路徑＋《段落》＋`逐字片段`
  年度盤點：逐號到庫房找得到實物                trace.py evidence：路徑在、標題在、片段在那一節
  研究員審稿：鑑定報告撐不撐得住「北宋」        全新 context 的 Claude 逐條讀：支持／部分支持／不支持
  鑑定只到「傳為」→ 改說明牌，碗不動            證據只撐一半 → 改宣稱，證據檔一個字不動
  複製品要標「複製品」                          合成資料、作者標註、模擬試點都要寫明
```

這個類比有三處對不上：

1. **碗只有一個，登錄號永遠指著它；我們的證據是檔案，後面的工作會改到它。** 本章寫完時，Claude 審查讀過的 30 個檔裡已經有 2 個被別章改過（見進階一節）。所以檔案要用 sha256 釘住，不能假設檔案一直是原來的樣子。
2. **一張說明牌通常只對應一件物件；我們的一條宣稱常常要好幾條證據合起來才撐得住。** C36 就用了五條。有些證據本身又是一份敘述文件，等於說明牌去引用另一張說明牌。所以規定數字類宣稱至少要指到一份腳本輸出或凍結 run。
3. **碗壞了可以送去修復，但案例這一站不修證據。** 證據錯了，要回到產生它的那一站（例如 Ch 32 的比較）修好、重新凍結，案例再改引用。在案例這一站能改的只有寫法。

> 這一節的機制在 [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md) 的「二、show-me-your-work：一份 TSV」與「三、交回前：和 transcript 對帳」、[SDD Final](../spec_driven_development/final-project-ship-with-sdd.md) 的「5b. 驗收矩陣」與「階段 6：誠實復盤（第 12-14 天）」、[AI 應用 Final](../ai_applications/final-project-ship-it.md) 的「最後的 Write-up」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：產品案例的版型；一種讓證據指到 PM 產物的索引格式，產物包括回饋編號、方案評分、凍結的評測輸出和門檻判定；以及腳本判斷不了「證據撐不撐得住」時，該交給誰判、判完怎麼改。

pstack Ch 26 的決策日誌規定 evidence 欄只能放指標，也就是 commit、`file:line`、產物，「Never a paragraph」。交回之前要逐列核對，每個指標都要解析得到，而且真的顯示那一列宣稱的東西；日誌只能追加，不能改。SDD Final 的驗收矩陣把每條驗收條件對到情境和測試結果，沒做完的不能當成通過；復盤要照實寫出沒有改善的維度。AI 應用 Final 的 Write-up 列了作品集要回答的八個問題。這些都是工程師面對程式和驗收條件的做法。本章把同一套紀律搬到產品案例上，差別有三：宣稱是寫給主管、財務看的自然語言；證據散在 PM 的各份產物裡；「這句話有沒有說過頭」腳本判不了，要有人一條一條讀。

## 一、一頁案例的六段：每一句可以被質疑的話都是一條宣稱

案例分六段，每一段都有一個特別容易說過頭的地方：

| 段 | 寫什麼 | 本案的宣稱 | 最容易說過頭的地方 |
|---|---|---|---|
| 1. 使用者問題 | 回饋則數、主題、基準數字 | C1～C3 | 把挑選寫成排名；沒寫資料是合成的 |
| 2. 有出處的洞察 | INS 編號、則數、租戶數、信心 | C4～C6 | 信心「中」寫成「高」 |
| 3. 選了什麼、放棄什麼 | 方案評分與門檻、放棄的去了哪 | C7～C13 | 省掉評分標準本身的限定 |
| 4. 前後對照 | 離線評測、成本、改善來源 | C14～C24 | 把離線通過率當成線上通過率；組合改動的功勞全記給 prompt |
| 5. 上線結論 | 照門檻表判的結論、商業面、試點 | C25～C34 | 判定剛好卡在門檻上時，換一種算法 |
| 6. 學到什麼 | 有證據的心得、還沒做的計畫 | C35～C40 | 把本案的數字寫成普遍結論 |

寫法的規則（前兩條來自 pm-case-study 1.0.0 的第一節，後兩條是本案的做法）：

- 宣稱的句尾標〔C1〕〔C2〕…，用全形六角括號，`trace.py evidence` 只認這種寫法。
- 編號不重排。撤回的宣稱保留原編號，寫進檔尾的修訂紀錄。凍結的審查結果用的是審查前的編號，不重排它才讀得懂。
- 架構細節不寫。prompt 的內容、`claude -p` 的旗標、schema 的欄位，這一頁都不放；只留決策和證據。
- 還沒做的計畫寫成「計畫，還沒做」（C39）。限制也算一條宣稱（C40）。

第 5 段長這樣（節錄）：

```text
## 5. 上線結論：只開試點
（略：C25）
- 七條達到上線欄；GATE-03（後端擋不下的決策錯）是 4 次，上線欄要 ≤ 3 次，落在試點欄，所以結論是**只開試點**〔C26〕。
- 這 4 次只有 3 筆輸出：其中一筆同時被記了 `missing_equipment` 和 `wrong_room`。按筆數算是 3，八條就全到上線欄。門檻事前寫明按原因次數算，我們照原版判，不在看到結果之後改算法，算法留給下一版門檻〔C27〕。（略：C28）
- 商業面不回本：只算直接價值，12 個月 ROI 保守 −99.8%、樂觀 −91%〔C29〕。（略：C30～C32）
- 試點只量得出夠大的主要指標改善，量不出護欄：（略）要證明幽靈預約率上升不超過 3 個百分點，ICC 為 0 時也約需 16.2 週〔C33〕。（略：C34）
```

C27 是整頁最難下筆的一句，因為它主動告訴讀者「換一種算法我們就過了」。如果不寫，審查者自己翻到 launch-decision.md 的檢討段時，會開始懷疑你還藏了什麼。寫出來，結論反而更可信。

**五件不能漏寫的事。** 這一頁必須寫到五件事：結論只開試點；改善有多少來自情境分不出來；提案不回本；試點量不出護欄；資料是合成的，標註是作者做的。另外還有兩件：數字是離線的，模擬的試點資料不能引用。下面這段腳本只讀檔，用關鍵字找出每一件事落在哪幾條宣稱：

```bash
uv run python - <<'EOF'
import re, pathlib
md = pathlib.Path("artifacts/case-study.md").read_text(encoding="utf-8").split("## 修訂紀錄")[0]
seg = {}
for line in md.splitlines():
    pos = 0
    for m in re.finditer(r"〔(C\d+)〕", line):
        seg[m.group(1)] = line[pos:m.start()]
        pos = m.end()
checks = [("結論只開試點", r"只開試點"), ("改善來源分不出", r"分不出"), ("提案不回本", r"不回本|ROI"),
          ("試點量不出護欄", r"量不出"), ("資料是合成的", r"合成"), ("作者標註", r"作者"),
          ("離線不是線上", r"線上|離線"), ("模擬資料不引用", r"模擬")]
for name, pat in checks:
    hit = [c for c, s in seg.items() if re.search(pat, s)]
    print(f"{name}：{'、'.join(hit) or '（沒有任何宣稱）'}")
EOF
```

```
結論只開試點：C26
改善來源分不出：C21
提案不回本：C29
試點量不出護欄：C33
資料是合成的：C1、C2
作者標註：C40
離線不是線上：C24
模擬資料不引用：C24
```

這段腳本只負責**定位**，告訴你該去讀哪幾條，不能證明那幾條寫對了。關鍵字也會漏。C23「92.0% 不是上線後的通過率」講的正是離線和線上的差別，可是它寫的是「上線後」，不是「線上」，所以沒被找到。第 4 段的標題「離線評測，不是線上數字」不屬於任何一條宣稱，也找不到。要確認有沒有寫對，還是得自己讀（第五節）。

## 二、證據索引：一列 EV 指到一個檔案裡的一個位置

證據索引是一張五欄的表（節錄三列，EV-21 的錨點略去一部分）：

```text
| 證據 | 支持的宣稱 | 產物 | 位置 | 種類 |
|---|---|---|---|---|
| EV-21 | C14、C15 | `runs/ch32_compare/g01_compare.txt` | `pass rate A 46.7%  B 92.0%  diff 95% CI [+35.3%, +56.0%]` （略） | 腳本輸出 |
| EV-40 | C26、C27 | `runs/ch32_compare/x_breakdown.txt` | `GATE-03：reasons 次數合計 4 {'missing_equipment': 1, 'wrong_room': 1` `帶這些原因的列 3 列` | 腳本輸出 |
| EV-42 | C27、C37 | `artifacts/launch-decision.md` | 《5. 檢討（不影響這次判定）》 `以列計是 3 列（上線欄），那時八條都到上線欄` `不能拿來改這次的結論` | 定案文件 |
```

- **產物**：一個放在反引號裡的路徑，相對於 `lab/`。
- **位置**：有兩種錨點。《段落標題》必須真的出現在那個檔裡。`逐字片段` 必須逐字出現在檔裡（比對時忽略空白）；同一列有標題的話，片段要落在那一節裡。`.txt` 檔沒有標題，只能用逐字片段。片段引用表格列時，直線要寫成 `\|`。
- **種類**：分四種，凍結 run、腳本輸出、作者標註、定案文件。種類告訴讀者這條證據可以信到什麼程度：腳本輸出可以重跑出同一個結果，定案文件是某個人寫的敘述。所以數字類的宣稱至少要有一條腳本輸出或凍結 run。

為什麼不用行號？因為檔案一改，行號就跑掉了，而且腳本只能確認那一行存在，確認不了那一行寫的是什麼。標題加逐字片段可以讓腳本驗內容。為什麼優先指向小檔？`x_breakdown.txt` 的一行比整份 KEY_NUMBERS.md 好找，審查的人也比較不會讀錯節。

**動筆之前，先確認上游全綠。** 案例會引用 `trace.py cite`、`chain`、`metrics` 的輸出。這三支檢查之中任何一支 FAIL，就代表編號鏈的上游斷了，要回到那一站修，不能在案例裡繞過去。作者寫案例之前先把它們的四份輸出（`cite` 對主題表和洞察各跑一次）凍結在 `runs/ch34_upstream`。你可以用 `freeze_sql.py --check` 重跑一次，它只比對、不寫檔：

```bash
uv run python scripts/freeze_sql.py --run ch34_upstream --check \
  '--cmd=cite_themes=uv run python scripts/trace.py cite artifacts/themes.md --csv data/feedback/deid/batch1.csv' \
  '--cmd=cite_insights=uv run python scripts/trace.py cite artifacts/insights.md --csv data/feedback/deid/batch1.csv' \
  '--cmd=chain=uv run python scripts/trace.py chain' '--cmd=metrics=uv run python scripts/trace.py metrics'
```

```
OK   runs/ch34_upstream/cite_themes.txt
OK   runs/ch34_upstream/cite_insights.txt
OK   runs/ch34_upstream/chain.txt
OK   runs/ch34_upstream/metrics.txt
```

## 三、`trace.py evidence`：證據在不在、指得到

```bash
uv run python scripts/trace.py evidence
```

```
evidence artifacts/case-study.md ↔ artifacts/evidence-index.md（宣稱 40 條、證據 59 條）
宣稱 → 證據
  [OK  ] C1（第 8 行）← EV-01、EV-02
（略：C2～C6）
  [WARN] C7（第 18 行）← EV-11、EV-55
         - 數字類宣稱只有「定案文件」支持，沒有腳本輸出或凍結 run
（略：C8～C40、EV-01～EV-59 全部 OK）
總計：宣稱 40（數字類 22）、證據 59；OK 98、WARN 1、FAIL 0
```

這支腳本的實作在 `scripts/trace_evidence.py`，檢查六件事，有任何一件 FAIL 就 exit 1：(a) 案例至少有一條宣稱，而且編號不重複；(b) 每條宣稱至少被一條 EV 引用；(c) EV 編號不重複，而且它支持的宣稱都在案例裡；(d) 產物路徑存在、是檔案，而且在 `lab/` 底下；(e) 錨點找得到，有標題的話片段要在那一節裡；(f) 種類是那四種之一。

**C7 的 WARN 為什麼留著。** C7 寫的是「OPT-A 17 比 13」。這是 PM 照評分標準打出來的分數，屬於判斷，不是腳本算的；凍結的 Claude 草稿（`runs/ch13_options/result.md`）裡只有 18 比 14。所以這條宣稱沒有腳本輸出可以指。想讓 WARN 消失，就得去找一個不相干的 `.txt` 硬塞進來，那就是在騙檢查。正確的做法是讓 WARN 留著，並在修訂紀錄裡寫明原因。

**這支檢查真的會擋嗎？** 作者準備了對照組：在 `/tmp` 的副本上故意改錯六種地方，確認每一種都會 exit 1。結果凍結在 `runs/ch34_evidence/tamper.txt`（節錄）：

```
path             改 evidence-index.md：`runs/ch32_compare/g02_name_leak_v1.txt` → `runs/ch32_compare/g02_name_leak_v9.txt`
                 exit=1（擋下）；總計：宣稱 40（數字類 22）、證據 59；OK 97、WARN 1、FAIL 1
（略：每種下面還有一到兩行 FAIL 的原因，例如 (d) 檔案不存在；heading、no_evidence、wrong_section、duplicate_claim 四種，都是 exit=1）
verbatim         改 evidence-index.md：`代理指標：150 筆，fail 41` → `代理指標：150 筆，fail 14`
                 exit=1（擋下）；總計：宣稱 40（數字類 22）、證據 59；OK 97、WARN 1、FAIL 1
對照組 6 種，擋下 6 種
```

六種改法分別是：改壞路徑、改壞標題、把一條宣稱的證據全部移走、把逐字片段放到別節、重複編號、改掉片段裡的一個數字。建對照組的是 `runs/ch34_evidence/tamper_check.py`，它把副本寫在固定路徑 `/tmp/aipm_ch34_tamper`，不是 `$W`。要重跑整個凍結目錄的比對，用 MANIFEST 裡 `reproduce` 那一行，四支輸出都會印 `OK`。

## 四、綠燈放行的過度宣稱

腳本全綠，案例就沒問題了嗎？我們來做兩個實驗。第一個：在副本上把兩條宣稱改成說過頭的版本，一條把通過率改成 95.0%，另一條把結論改成「全面上線」，證據索引一個字都不動：

```bash
export W=/tmp/aipm/ch34 && mkdir -p $W
cp artifacts/case-study.md artifacts/evidence-index.md $W/
uv run python - <<'EOF'
import os, pathlib
p = pathlib.Path(os.environ["W"]) / "case-study.md"
s = p.read_text(encoding="utf-8")
for old, new in [("92.0%（138/150）", "95.0%（138/150）"),
                 ("所以結論是**只開試點**", "所以結論是**全面上線**")]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("改了 2 處")
EOF
uv run python scripts/trace.py evidence --case $W/case-study.md --index $W/evidence-index.md > $W/tampered.txt
echo "exit=$?"; tail -1 $W/tampered.txt
```

```
改了 2 處
exit=0
總計：宣稱 40（數字類 22）、證據 59；OK 98、WARN 1、FAIL 0
```

結果照樣全綠。EV-21 指的 `g01_compare.txt` 還在，那一行 `B 92.0%` 也還在，腳本要確認的事情全都成立。它不會去讀宣稱裡寫的是 95.0% 還是 92.0%。

第二個實驗：拿審查**前**的版本，配上審查前的索引，也就是凍結在 `runs/ch34_claim_check/` 的那兩份 r0：

```bash
export W=/tmp/aipm/ch34 && mkdir -p $W
uv run python scripts/trace.py evidence --case runs/ch34_claim_check/case-study_r0.txt \
  --index runs/ch34_claim_check/evidence-index_r0.txt > $W/r0.txt; echo "exit=$?"; tail -1 $W/r0.txt
```

```
exit=0
總計：宣稱 40（數字類 24）、證據 54；OK 93、WARN 1、FAIL 0
```

說過頭的那一版也是全綠。Claude 後來判定的六條「部分支持」，當時都已經通過腳本檢查了。更要緊的是，這六條的**數字都是對的**（第五節會看到審查的說明）。缺的是「同票」「假設」「在本案的模型裡」這類限定詞，不然就是把兩件事寫成了一件。就算加一道「宣稱裡的數字要和錨點一致」的檢查，也只抓得到 95.0%，這六條一條都抓不到。

## 五、請 Claude 逐條讀：證據撐不撐得住這句話

腳本回答的是「在不在」，「撐不撐得住」要有人讀。我們找的讀者是全新 context 的 Claude，讓它扮演沒有參與這個專案的資深產品主管。準備分三步。第一，把審查前的案例和索引存成 `.txt`，凍結在 run 目錄（`case-study_r0.txt`、`evidence-index_r0.txt`），在工作目錄裡則用原本的檔名。第二，工作目錄裡只放這兩個檔、索引指到的 28 個檔和 `prompt.md`，那 28 個檔的路徑要和索引寫的**一模一樣**（第六節會看到不一樣時發生什麼事）。第三，用配方 P、只開 Read，結果寫在回覆裡。當次的指令記在 `runs/ch34_claim_check/command.sh`，結果已經凍結，你不用再跑：

```bash
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config \
  --no-session-persistence --max-turns 80 --output-format json --tools "Read" < /dev/null > output.json
```

prompt 的核心是這三句（摘自 `runs/ch34_claim_check/prompt.md`）：

```text
你要判的是腳本判不了的那一件事：**證據撐不撐得住這句話**。
常見的「部分支持」：數字對、但限定詞漏了（例如離線 vs 線上、合成資料、假設值、模擬資料）；因果說過頭（證據只說相關或只是記帳）；把計畫寫成已發生；證據只支持句子的一半；證據裡的數字和句子裡的不一樣；用了證據沒有的形容詞。
判「支持」的不必解釋，但不要為了湊數挑毛病：證據撐得住就判支持。
```

最後一句很重要。審查者如果覺得自己一定要找出問題，就會開始挑剔措辭，真正的缺口反而被淹掉。prompt 也規定不准建議改證據或補實驗，所以它能給的建議只剩改寫宣稱這一種。

```bash
uv run python - <<'EOF'
import re, pathlib, collections
res = pathlib.Path("runs/ch34_claim_check/result.md").read_text(encoding="utf-8")
rows = re.findall(r"^\| (C\d+) \| ([^|]+?) \|", res, flags=re.M)
cnt = collections.Counter(v for _, v in rows)
print(f"判定 {len(rows)} 條：", "、".join(f"{k} {v}" for k, v in cnt.items()))
print("部分支持：", "、".join(c for c, v in rows if v == "部分支持"))
EOF
```

```
判定 40 條： 部分支持 6、支持 34
部分支持： C1、C7、C13、C33、C36、C38
```

沒有任何一條被判「不支持」。舉其中一條展開來看，原文摘自 `result.md`：

```text
### C33
（略：證據原文；這一條最後的「建議改法」也略，全文見 result.md）
- **沒撐住的部分**：「量不出護欄」和 16.2 週都有撐住。但「試點量得出主要指標」寫成無條件，證據只撐得住「在 ICC＝0 的假設下，改善 ≥ 約 5 個百分點時量得出」。ICC 稍大，最小可偵測上升就到 7.0～12.4 個百分點。
```

**收到結果，先抽查引文。** 審查者也可能引錯原文。每條「部分支持」都附了「證據原文」，下面這段腳本逐段去對應的檔案裡找那段引文：

```bash
uv run python - <<'EOF'
import re, pathlib
res = pathlib.Path("runs/ch34_claim_check/result.md").read_text(encoding="utf-8")
norm = lambda s: re.sub(r"[\s*`]", "", s.replace("『", "「").replace("』", "」"))
ok = miss = 0
for line in res.splitlines():
    if not line.startswith("- **證據原文**"):
        continue
    src = None
    for tok in re.finditer(r"`([^`]+\.(?:md|txt|json))`|「((?:[^「」]|「[^」]*」)+)」", line):
        if tok.group(1):
            src = tok.group(1); continue
        flat = norm(pathlib.Path(src).read_text(encoding="utf-8"))
        for piece in filter(None, (p.strip() for p in tok.group(2).split("……"))):
            hit = norm(piece) in flat
            ok += hit; miss += not hit
            if not hit:
                print(f"  找不到：{src}：{piece[:30]}")
print(f"引文片段 {ok + miss} 段：找得到 {ok}、找不到 {miss}")
EOF
```

```
引文片段 21 段：找得到 21、找不到 0
```

21 段都找得到。我們第一次寫這段抽查時，腳本回報 3 段找不到。原因都在腳本自己：有兩段引文出自同一行裡後面才提到的 `pilot-plan.md`，腳本卻全部算到第一個檔名頭上；另一段是審查者把原文的「」換成了『』。所以抽查腳本回報「找不到」的時候，要先回頭讀原文，確認問題出在審查者還是腳本。

**PM 怎麼處理這六條。** 六條全部採用，改的都是宣稱。下面是其中兩條改寫前後的對照：

```text
C33 審查前：試點量得出主要指標、量不出護欄：每組 10 家 × 4 週，ICC 為 0 時能偵測的最小上升是 5.1 個百分點；…
C33 定稿：  試點只量得出夠大的主要指標改善，量不出護欄：每組 10 家 × 4 週，ICC 為 0 時（假設，沒有量過）能偵測的最小上升是 5.1 個百分點，ICC 0.01／0.05 時是 7.0／12.4；…
C13 審查前：PRD v1.1 新增 B10：後端改送算好的空檔、不送預約人
C13 定稿：  PRD v1.1 新增 B10（reply 與 question 不得透露其他使用者的預約），同時後端改送算好的空檔、不送預約人
```

C13 要拆開，是因為舊的寫法和 C19 互相矛盾。C19 說 B10 在這次評測裡沒有被考到，洩漏歸零靠的是情境。舊 C13 卻把 B10 寫成後端的改動，讀者會以為歸零是 B10 的功勞。另外四條也是同一類改法：C1 把「前三大」改成照實寫出同票，C7 補上評分標準本身的限定，C36 把「要逐筆讀輸出才看得到」改成「原有的檢查看不到，是讀了才發現」，C38 限定在「本案的成本模型裡」。完整的對照表在 case-study.md 檔尾的修訂紀錄。

為了讓新加的限定也有證據可指，索引**追加**了 EV-55～EV-59，原有的列一個字都沒動。下面拿審查前的索引核對：

```bash
uv run python - <<'EOF'
import re, pathlib
r0 = pathlib.Path("runs/ch34_claim_check/evidence-index_r0.txt").read_text(encoding="utf-8")
now = pathlib.Path("artifacts/evidence-index.md").read_text(encoding="utf-8")
ev = lambda s: {m.group(1): m.group(0) for m in re.finditer(r"^\| (EV-\d+) \|.*$", s, flags=re.M)}
a, b = ev(r0), ev(now)
print(f"證據列：審查前 {len(a)}、現在 {len(b)}；審查前的列逐字相同 {sum(a[k] == b.get(k) for k in a)}/{len(a)}；"
      f"追加 {'、'.join(sorted(set(b) - set(a)))}")
EOF
```

```
證據列：審查前 54、現在 59；審查前的列逐字相同 54/54；追加 EV-55、EV-56、EV-57、EV-58、EV-59
```

這和 pstack Ch 26 的「只能追加」是同一個原則：舊的列保持原樣，修正靠新增一列，所以凍結的審查結果到現在還對得上它當時讀的那些證據列。

**有一件事要誠實寫出來：改寫之後沒有再送審。** 那 6 條改寫和 5 條新證據只有 PM 自己核對過。審查呼叫的額度已經用在重跑第一次失敗的那一次（第六節）。結果是整頁裡**最後改的 6 句，反而是沒有被第二個讀者看過的 6 句**。修訂紀錄照實寫了這一點，你在 Ch 35 準備追問時，要特別留意這 6 句。

**skill 在這裡定版。** pm-case-study 和 pm-eval 都是在 Ch 21 依課程規格先寫成 0.1.0 草稿，到這一章才依實際做法定版成 1.0.0。pm-case-study 的 CHANGELOG 列了改動：證據索引改成腳本讀得懂的錨點格式；新增「開始之前先讓上游全綠」；把這六條「部分支持」寫成案例的寫法規則；把逐條審查寫成有步驟的一節。pm-eval 的改動之一是要求每一步的數字都凍結成腳本輸出，因為證據索引只能指到那裡。CHANGELOG 也寫明了限制：**兩個 1.0.0 都還沒實際跑過**，Part 8 的參考產物是直接用配方 P 和腳本做出來的，沒有透過 skill；pm-case-study 也沒有做過觸發測試。pm-eval 的 description 一個字都沒改，所以 Ch 21 的觸發測試結果仍然適用。練習 E 的參考解答也是直接用腳本做的，沒有透過 pm-eval；兩個 skill 第一次真正上場都在 Final Project：補題那一站（ST-11，`runs/final/eval_additions`）叫了 pm-eval，案例那一站（ST-12，`runs/final/case_study`）叫了 pm-case-study，兩站都先叫 pm-workflow 判站（MANIFEST 的 `skill_calls`）。

## 六、第一次審查失敗：路徑被攤平

第一次審查（`runs/ch34_claim_check_attempt1`）用的 prompt 和 r0 兩個檔，跟第二次完全相同，只有工作目錄不一樣：

```bash
uv run python - <<'EOF'
import collections, json, re, pathlib
for run in ("ch34_claim_check_attempt1", "ch34_claim_check"):
    d = pathlib.Path("runs") / run
    m = json.loads((d / "MANIFEST.json").read_text(encoding="utf-8"))["result"]
    res = (d / "result.md").read_text(encoding="utf-8")
    v = collections.Counter(re.findall(r"^\| C\d+ \| ([^|（]+)", res, flags=re.M))
    print(f"{run:26} 回合 {m['num_turns']}、被拒 {m['permission_denials']}、等值成本 ${m['total_cost_usd']:.2f}")
    print(f"{'':26} " + "、".join(f"{k.strip()} {n}" for k, n in v.most_common()))
EOF
```

```
ch34_claim_check_attempt1  回合 39、被拒 4、等值成本 $0.76
                           無法判定 35、支持 3、無法完整判定 2
ch34_claim_check           回合 35、被拒 0、等值成本 $2.40
                           支持 34、部分支持 6
```

第一次只判出 5 條：3 條支持，另外 2 條（C2、C36）只判了前半。原因是作者的執行腳本把輸入檔一律存成檔名本身，`artifacts/insights.md` 在工作目錄裡變成了 `insights.md`。prompt 列了 28 個路徑，只讀得到其中 2 個。（這次的 MANIFEST 的 `workdir_files_after` 裡看得到正確的巢狀路徑，那是作者在呼叫進行中補進去的，Claude 已經判完讀不到了，見 MANIFEST 的 `known_issue`。）下面在 `$W` 重建兩種工作目錄來對照：

```bash
export W=/tmp/aipm/ch34 && mkdir -p $W
uv run python - <<'EOF'
import os, re, shutil, pathlib
W = pathlib.Path(os.environ["W"])
prompt = pathlib.Path("runs/ch34_claim_check/prompt.md").read_text(encoding="utf-8")
paths = re.findall(r"^  - `([^`]+)`$", prompt, flags=re.M)
print(f"prompt 列的證據路徑：{len(paths)} 個")
for mode in ("flat", "nested"):
    d = W / mode
    shutil.rmtree(d, ignore_errors=True)
    for p in paths:
        dst = d / (pathlib.Path(p).name if mode == "flat" else p)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, dst)
    ok = [p for p in paths if (d / p).is_file()]
    print(f"{mode:6}：prompt 裡的路徑讀得到 {len(ok)}/{len(paths)}"
          + (f"（{'、'.join(ok)}）" if len(ok) < len(paths) else ""))
EOF
```

```
prompt 列的證據路徑：28 個
flat  ：prompt 裡的路徑讀得到 2/28（KEY_NUMBERS.md、README.md）
nested：prompt 裡的路徑讀得到 28/28
```

表上的成本是 `total_cost_usd` 依官方價目換算的等值金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費。只開 Read 的呼叫沒辦法列目錄，Claude 只能照 prompt 上的路徑去讀。讀不到的時候，它試著往上層目錄找，被擋了 4 次（`permission_denials`），然後停手。它在回覆裡把讀不到的 35 條全部標成「無法判定」，沒有自己猜，還提議拿 KEY_NUMBERS.md 的幾節當代用證據。我們沒有接受這個提議，因為代用證據不是索引指到的位置，判出來的結果等於在審另一份索引。這次失敗反而證明了一件事：prompt 裡那句「只根據工作目錄裡的這些檔案判斷」真的有作用。讀不到就說讀不到，這正是我們要的審查者。修法是在送出之前，用腳本逐一確認 prompt 列的每個路徑都是檔案（上面的 `nested` 那一行）。這條寫進了 pm-case-study 1.0.0。代價是多花了一次 Opus 呼叫，為了守住預算，原本規劃的 Ch 35 模擬追問就取消了（MANIFEST 的 note 有記錄）。

## 底層機制：腳本眼中的「一句」

`trace.py evidence` 要判斷一條宣稱是不是「數字類」，得先知道「這句話」從哪裡開始。`trace_evidence.py` 的 `claims()` 是這樣切的：從〔Cn〕往前找，碰到最近的 `。！？；`（或同一行的上一個〔Cn〕、行首）就停，中間這段就是這條宣稱的句子。接著 `is_numeric()` 把 FB-01、v2、日期這類編號拿掉，看剩下的文字裡還有沒有數字。這個切法在改寫宣稱時會出狀況：

```bash
uv run python - <<'EOF'
import json, subprocess
for f in ("runs/ch34_claim_check/case-study_r0.txt", "artifacts/case-study.md"):
    d = json.loads(subprocess.run(["uv", "run", "python", "scripts/trace.py", "evidence", "--case", f, "--json"],
                                  capture_output=True, text=True).stdout)
    for r in d["claims"]:
        if r["claim"] in ("C1", "C38"):
            print(f"{f.split('/')[-1]:17} {r['claim']:3} 數字類={r['numeric']!s:5} 腳本看到的句子：{r['text'][:34]}")
EOF
```

```
case-study_r0.txt C1  數字類=True  腳本看到的句子：30 則合成回饋整理成 6 個主題，前三大是訂房步驟多、手機上難完成
case-study_r0.txt C38 數字類=True  腳本看到的句子：4. token 不是成本的大頭：建評測集的人力是 12 個月模型花
case-study.md     C1  數字類=False 腳本看到的句子：每一句引文都逐字對得回原回饋
case-study.md     C38 數字類=False 腳本看到的句子：token 不是這個功能成本的大頭
```

C1 改寫的時候，則數那句後面加了一個句號，〔C1〕只剩下標住最後一句「每一句引文都逐字對得回原回饋」。「8 則、各 5 則」那一句現在**沒有任何標號**，違反了「每一句可以被質疑的話都要標號」這條規則。C38 也一樣，數字被分號隔到了前半句。數字類宣稱因此從 24 條變成 22 條。這兩條本來就有腳本輸出的證據，WARN 的結果沒有改變。但下一次改寫時，數字如果被推到一句沒有標號、又只指到定案文件的話，WARN 就不會出現。動手練習 1 會補上 C1 漏掉的標號。錨點的比對規則也要知道。《標題》比對時會去掉 `#`、`*`、反引號和空白，然後看標題是否「相等」，或是「以它開頭，而且下一個字不是英數字」。所以 KEY_NUMBERS.md 裡的《V》對得到「## V. 兩版本比較」，不會誤對到「## V6. 改善來源拆解」（V 後面接的 6 是英數字）。逐字片段一定要落在標題那一節裡，從那個標題一直到下一個同級或更高級的標題為止。對照組 `wrong_section` 就是在測這一條。

## 對比與取捨

| 做法 | 擋得住什麼 | 擋不住什麼 |
|---|---|---|
| 不編號的案例，文末附參考資料 | 讀者知道有哪些檔 | 哪一句靠哪一份檔，沒有人對得起來 |
| 編號＋行號 | 對得起來 | 檔案一改，行號就跑掉；腳本驗不了內容 |
| 編號＋錨點＋`trace.py evidence` | 路徑、標題、片段失效 | 證據都在，但撐不住那句話（第四節） |
| 再加「宣稱數字＝錨點數字」的比對 | 數字抄錯（95.0%） | 限定詞被刪掉；本案的 6 條全是這一種 |
| 再加全新 context 的 Claude 逐條讀（本章） | 限定詞、因果、把挑選包裝成排名 | 同一家族模型的共同盲點；只跑一次；改寫後沒再審 |
| 再加第二位人類審查者 | 上面那些大多擋得住 | 慢、貴；本課沒有做 |

**為什麼不讓寫案例的那段對話自己檢查？** 寫的人知道自己想表達什麼，讀的時候讀到的是自己的意圖，不是紙上的字。全新 context 的 Claude 手上只有檔案，第一次審查就是證明：讀不到的地方，它不會憑記憶補上。

**為什麼不改證據，讓宣稱成立？** 證據是前面各站的產出。在這一站改證據，等於為了配合故事去改評測結果，這正是 Ch 33 不准做的事：看到結果之後再移動門檻。**為什麼改寫完沒有再審一次？** 因為預算。這是取捨，不是原則。如果你有額度，把改過的那幾條和新的證據列再送一次審查，花費比第一次少很多。

## 踩雷集錦

1. **用「前三大」包裝挑選。** 則數同票時照實寫同票，再說明你挑了哪幾個、為什麼這樣挑。r0 的 C1 寫「前三大」，可是 TH-02、TH-03、TH-04 都是 5 則。
2. **把兩件事寫成一件。** 「新增 B10：後端改送算好的空檔」把回覆規則和後端改動寫成同一件事，讀者會把洩漏歸零的功勞記給 prompt，和 C19 互相矛盾。
3. **把假設寫成事實。** ICC、人週數、人週單價、採用率都是假設。帶有這些假設的數字，要嘛把假設寫出來，要嘛限定在「本案的模型裡」（C33、C38）。
4. **拿腳本的綠燈當作審查。** `trace.py evidence` 對 95.0% 和「全面上線」照樣放行。綠燈只表示證據都在，宣稱有沒有說過頭要另外讀。
5. **只開 Read，卻沒先核對路徑。** 工作目錄裡的路徑要和 prompt 寫的一模一樣，送出前用腳本逐一確認。少了這一步，一次 $0.76 的呼叫只換到 5 條判定。
6. **改寫宣稱時，把數字推到沒有標號的句子。** 加一個句號或分號，腳本看到的「這一句」就變了（底層機制一節）。改寫完，用 `--json` 看一下每條宣稱的 `text` 欄位。

## 進階：證據會漂移，審查者也有盲點

**審查時讀的版本，和現在的版本一樣嗎？** 審查讀了 30 個檔，MANIFEST 記下了每個檔當時的 sha256。拿這些值和現在的檔案比對：

```bash
uv run python - <<'EOF'
import json, hashlib, pathlib
m = json.loads(pathlib.Path("runs/ch34_claim_check/MANIFEST.json").read_text(encoding="utf-8"))
same, diff = [], []
for x in m["inputs"]:
    h = hashlib.sha256(pathlib.Path(x["lab_path"]).read_bytes()).hexdigest()
    (same if h == x["sha256"] else diff).append(x["lab_path"])
print(f"審查時讀的 {len(m['inputs'])} 個檔，現在 sha256 相同 {len(same)}、不同 {len(diff)}")
for p in diff: print("  不同：", p)
EOF
```

```
審查時讀的 30 個檔，現在 sha256 相同 28、不同 2
  不同： KEY_NUMBERS.md
  不同： artifacts/launch-decision.md
```

這是作者寫本章時（2026-12-03）跑出來的結果。LAB 之後如果又被別章修改，你看到的「不同」可能會更多。這裡要分清楚兩件事。第一，PM 依審查結果改寫時沒有動證據，第五節的 54/54 證明了這一點。第二，審查**之後**，別的章節改了兩個證據檔。LAB 只留了 sha256，沒有凍結當時的副本，所以你只能知道檔案變了，看不到變了什麼。作者拿自己當時的工作目錄副本對照（讀者重現不了，只能算是作者的說法）：KEY_NUMBERS.md 只有新增、沒有改動或刪除，R 表多五列排會 run，另外多了 J2、B2、Q、SK、I2、S3～S5 幾節；launch-decision.md 有一處節號從「第 6 節」改成「第 5 節」。新增的五列落在 EV-18 用《R》錨定的那一節裡，但不是它引的那一行；其餘改動都不在任何 EV 的錨定範圍內。`trace.py evidence` 仍然全綠，但嚴格來說，審查判的「支持」只對舊版有效。比較穩當的做法，是把證據檔也像 r0 一樣存一份副本，或是在展示前重跑一次審查。

**審查者和作者是同一個模型。** 寫案例的和逐條審查的都是 `claude-opus-5-5`。prompt 讓它扮演「沒參與的產品主管」，可以換掉 context，換不掉模型。Ch 31 花了一整章校準評審，這個審查者卻沒有校準過，34／6／0 只是一次讀的結果，不是量出來的準確率。審查者也只看得到工作目錄裡的檔：C33 的「約需 16.2 週」被判撐住，可是 [Ch 27](./27-pilot-plan.md) 的底層機制算過，照試點計畫自己的 95% 區間規則要約 20.5 週，16.2 週只是下限；這件事沒寫在 `sample_size.txt` 和 `pilot-plan.md` 裡，審查者也就判不出來。想要更穩，可以換另一個家族的模型再讀一次，或者請一位真人逐條讀那 6 條改寫。

**在 claude.ai 上做逐條審查（未實測）。** 盤點既有課程時列過一個缺口：不靠 git 與腳本，在 claude.ai 的對話裡逐條核對。本課沒有在 claude.ai 上實測，以下只根據事實表（官方說明，查證日 2026-12-02）提醒幾件事。這份案例要附 30 個檔，對話上傳每段最多 20 個檔案（P-20；同一篇說的每檔 500MB 和程式碼執行文章說的 30MB 互相矛盾，見 P-21）。專案的檔案數不限，但總內容要放得進 context（P-04）；付費方案的知識庫接近上限時會自動改用 RAG（P-05，和 P-04 互相矛盾），這時 Claude 是用檢索工具查，不會整份讀完（P-06），對「讀那一節的前後文」這種審查是個風險。同一個專案裡，不同對話不共享 context，但知識庫是共用的（P-09）；專案也有自己的記憶，單一對話可以在第一則訊息之前關掉記憶（P-10、P-11）。要的是「全新 context」，就得注意這幾個開關。

**拿去 Final Project 用。** Final 要替排會功能寫案例。照 CHANGELOG 的要求，用 pm-case-study 跑一次，補上三句該觸發、兩句不該觸發的測試，再照 skill-review-checklist 數人工修改點。到那時，這個 skill 才算真的驗過。

## 動手練習

1. **補上 C1 漏掉的標號。** 在 `$W/ex` 的副本裡，把則數那一句標成 C41（編號往後接，不重排），在索引末尾追加 EV-60，指到 `runs/ch34_upstream/cite_themes.txt` 裡 TH-01～TH-04 那四行（句子裡的四個則數都要有錨點），再跑 `trace.py evidence --case … --index …`。追加的時候不要改 EV-01 的「支持」欄，理由寫在下面的提示。
2. **一個會被擋、一個不會被擋。** pm-case-study 1.0.0 的對照組清單裡有一種「空檔」，凍結的 `tamper.txt` 沒有做這一種。把副本的 `evidence-index.md` 清空再跑一次，看 exit code 和總計。然後自己設計一種說過頭的改法：數字不改，只刪一個限定詞。確認它會被放行。
3. **你來當 PM。** 讀 `runs/ch34_claim_check/result.md` 的 C36 展開，決定採不採用，自己寫一版改法，再和 case-study.md 修訂紀錄裡的 C36 比較。你的版本有沒有把「幾乎」「與 question」補回去？
4. **替延遲加一條宣稱。** 在另一份副本（`$W/ex4`）的第 4 段加一句 v2 的 p95 延遲，標 C41，配一條腳本輸出證據和一條門檻證據。數字從 `runs/ch32_compare/x_breakdown.txt` 找，門檻從 launch-gates.md 的 GATE-06 那一節找。想一想：這句如果少了「`claude -p` 量的代理值」，逐條審查會判什麼？

<details>
<summary>練習 1、2、4 的參考做法與輸出</summary>

練習 1：在案例裡把「幽靈預約各 5 則；」改成「幽靈預約各 5 則〔C41〕；」。標號要放在分號前面：放在「幽靈預約另案（見 C6）」後面的話，腳本會從分號切開，看到的只有「本案處理前兩個 5 則的主題…」，「8 則、各 5 則」還是沒有標號，正好又踩了踩雷 6（用 `--json` 看 C41 的 `text` 就知道）。標在分號前也有代價：「本案處理前兩個 5 則的主題，幽靈預約另案」這半句仍然不屬於任何宣稱，它是範圍的決定，要不要再標一號由你判斷。然後在 EV-59 那一列後面追加：

```text
| EV-60 | C41 | `runs/ch34_upstream/cite_themes.txt` | `TH-01 訂房步驟多，手機上難完成：支持 8 則、則數 8` `TH-02 跨時區會議要自己換算，容易出錯：支持 5 則、則數 5` `TH-03 選房時不知道哪間有視訊、白板、螢幕而訂錯房：支持 5 則、則數 5` `TH-04 幽靈預約：訂了不用，佔著房間：支持 5 則、則數 5` | 腳本輸出 |
```

```
  [OK  ] C1（第 8 行）← EV-01、EV-02
  [OK  ] C41（第 8 行）← EV-60
  [OK  ] EV-60（第 74 行）runs/ch34_upstream/cite_themes.txt：錨點 4、支持 C41、腳本輸出
總計：宣稱 41（數字類 23）、證據 60；OK 100、WARN 1、FAIL 0
```

不改 EV-01，是因為審查結果是對著 EV-01 當時的樣子判的。既有的列一改，凍結的審查就對不上了。

練習 2：清空索引之後是 `exit=1`，總計 `宣稱 40（數字類 22）、證據 0；OK 0、WARN 0、FAIL 41`。40 條宣稱都沒有證據，再加上一個「找不到任何 EV-nn 列」，一共 41 個 FAIL。刪限定詞的那種改法，例如把 C33 的「（假設，沒有量過）」刪掉，跑出來是 `exit=0`，總計 `宣稱 40（數字類 22）、證據 59；OK 98、WARN 1、FAIL 0`，和原版一模一樣。

練習 4：在 C24 那一行後面加「- **延遲**：v2 的 p95 是 9.6 秒（`claude -p` 量的離線代理值，線性內插），在 GATE-06 上線欄的 10.0 秒以內〔C41〕。」，索引追加兩列：

```text
| EV-60 | C41 | `runs/ch32_compare/x_breakdown.txt` | `GATE-06：v2 duration_ms 150 筆；p95 線性內插 9553.4 ms（cost.py 的算法）` | 腳本輸出 |
| EV-61 | C41 | `artifacts/launch-gates.md` | 《GATE-06 p95 延遲（MET-09 的離線代理值）》 `上線 ≤ 10.0 秒` | 定案文件 |
```

跑出來是 `[OK  ] C41（第 39 行）← EV-60、EV-61`，總計 `宣稱 41（數字類 23）、證據 61；OK 101、WARN 1、FAIL 0`。少了「代理值」，數字還是對的，所以腳本照樣放行；但這正是 prompt 裡「數字對、但限定詞漏了」的那一種，很可能被判「部分支持」。launch-gates.md 自己就寫了 GATE-06 量的是 `claude -p` 的代理值，正式路徑還要重量。

</details>

## 本章重點整理

- 一頁案例分六段，每一句可以被質疑的話都是一條宣稱，句尾標〔Cn〕，編號不重排。結論不好看也照實寫：只開試點、來源分不出、不回本、量不出護欄、資料合成、作者標註。
- 證據索引一列對到一個產物的一個位置：路徑、《標題》、`逐字片段`、種類。數字類宣稱至少要有一條腳本輸出或凍結 run；只能指到判斷的（例如 C7）就留著 WARN，並寫明原因。
- `trace.py evidence` 只回答證據在不在、指不指得到。說過頭的 r0 和故意改成 95.0% 的副本，它都放行。
- 證據撐不撐得住，交給全新 context 的 Claude 逐條讀；收到結果先抽查引文，再決定採不採用。改的是宣稱，證據只能追加，不能修改。
- 只開 Read 的審查，工作目錄的路徑要和 prompt 一字不差，送出前用腳本確認。路徑攤平那一次，40 條只判了 5 條。
- 審查完的東西也會變：改寫後沒再審的那幾句、審查後被別章改過的證據檔，都要在案例裡誠實標出來。

## 自我檢核

- [ ] 不看本章，說出案例的六段，各舉一個最容易說過頭的地方。
- [ ] `trace.py evidence` 檢查的 (a)～(f) 是哪六件事？它為什麼放行「95.0%」？
- [ ] C7 的 WARN 為什麼不消掉？如果要消掉，你會被迫做什麼事？
- [ ] 第一次審查只判了 5 條，「5」是怎麼組成的？修法是哪一行腳本？
- [ ] 為什麼 C1、C38 改寫之後，數字類宣稱從 24 條變成 22 條？這會讓哪一種錯漏網？
- [ ] 這份案例裡，哪幾句沒有被第二個讀者看過？你在展示時會怎麼處理它們？

## 延伸閱讀

- **[The Pyramid Principle: Logic in Writing and Thinking](https://www.barbaraminto.com/textbook)** — Barbara Minto，Financial Times Prentice Hall（2009）
  - **讀哪裡**：清單沒有取得目錄，章名以書為準。先讀作者網站的 concept 頁（<https://www.barbaraminto.com/concept>）：把相似的底層事實歸成一組、從中得出一個洞察，再把洞察歸組，最後由一個論點撐起整個金字塔；首頁另外提到用 Situation、Complication、Question（SCQ）找出讀者心中的問題
  - **學到什麼**：結論先講，下面每一層都有證據撐著。一頁案例的「宣稱 ↔ 證據索引」就是把這個金字塔的每一層編號，讓人查得到
  - **前提知識**：無
- **[Working Backwards: Insights, Stories, and Secrets from Inside Amazon](https://workingbackwards.com/buy-working-backwards-the-book/)** — Colin Bryar、Bill Carr，St. Martin’s Press（2021）
  - **讀哪裡**：講 PR/FAQ（Working Backwards 流程）與六頁敘事文件（narratives）的部分。本清單拿不到目錄，章名以書為準；作者網站把這兩個主題各列為一項（Working Backwards PR/FAQ Process、Narratives & Decision Making）
  - **學到什麼**：用寫給顧客看的新聞稿逼自己先講清楚問題與好處，再往回推；一頁案例第 1 段先寫使用者問題、再寫做了什麼，是同一個順序
  - **前提知識**：無
- **[16 Startup Metrics](https://a16z.com/16-startup-metrics/)** — Jeff Jordan、Anu Hariharan、Frank Chen、Preethi Kasireddy，Andreessen Horowitz（2015）
  - **讀哪裡**：15. Chart tricks、16. Order of operations；有時間再讀 5. LTV、8. CAC
  - **學到什麼**：數字常見的誤導手法。案例第 4、5 段的通過率、成本、ROI 都要經得起這種追問，例如 92.0% 的分母是什麼、成本有沒有算人力
  - **前提知識**：無
- **[The Cognitive Style of PowerPoint: Pitching Out Corrupts Within](https://www.edwardtufte.com/book/the-cognitive-style-of-powerpoint-pitching-out-corrupts-within-ebook/)** — Edward R. Tufte，Graphics Press（2006）
  - **讀哪裡**：作者網站的介紹段，以及網站附的節錄〈PowerPoint Does Rocket Science–and Better Techniques for Technical Reports〉；全文 32 頁
  - **學到什麼**：條列式投影片會削弱推理。限定詞最容易在條列裡被刪掉，本案 r0 的六處縮寫就是這個現象的小規模版本；下一章的展示稿要把數字和證據放在敘事裡
  - **前提知識**：無

案例寫好了，每一句也查得到證據，但主管只給五分鐘。下一章把這一頁變成一份 5 分鐘的展示稿：時間怎麼分配、現場示範出狀況時有什麼備案、預期會被追問什麼、各對到哪一條證據，最後再把這套流程帶回你自己的工作，排成四週的計畫。

→ [Ch 35 — 展示稿與 30 天行動計畫](./35-demo-script-30-day-plan.md)

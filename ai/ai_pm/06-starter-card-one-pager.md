# Ch 6 — 專案起點卡與一頁需求

> **目標**：把 Ch 4–5 定案的主題表收斂成兩份短文件：給團隊內部用的七欄**專案起點卡**（starter card），和給主管、設計、工程、客戶成功看的**一頁需求**（one-pager）。每一條都標出處（TH、FB、產品規則或假設），壓在一頁。你會看到 Claude 的兩份草稿和定案差在哪裡：它把產品規則標成「假設」、自己決定第一版不做時區換算、在文件後面附了一段給 PM 的話；你也會寫一支出處檢查腳本，看它抓得到哪一種錯、抓不到哪一種。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**；Claude 的草稿來自凍結的 `runs/ch06_drafts/starter_card` 與 `runs/ch06_drafts/one_pager`（2026-12-02，配方 P，`claude-opus-5-5`，Claude Code 2.1.333，各一次呼叫）。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。回饋全部是**合成**資料；審查草稿、決定定案內容的是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

## 為什麼需要這個？

[Ch 4](./04-feedback-synthesis.md) 和 [Ch 5](./05-grounding-check.md) 交出了 [themes.md](./lab/artifacts/themes.md)：batch1 的 30 則回饋整理成六個主題，TH-01「訂房步驟多，手機上難完成」8 則、TH-02 跨時區換算 5 則、TH-03 選房不知道設備 5 則、TH-04 幽靈預約 5 則、TH-05 想在聊天工具裡訂 4 則、TH-06 固定會議 2 則，每一句原句都過了 `trace.py cite`。

主題表回答的是「使用者在抱怨什麼」。主管讀完會接著問：「所以我們要做什麼？為了誰？怎麼知道做成了？」設計會問：「哪些情境要畫？」工程會問：「有哪些規則不能破？」客戶成功會問：「客戶問到幽靈預約，我要怎麼回？」主題表一個都答不了，因為它刻意不做選擇。

PM 已經決定要評估的方向是「一句話訂會議室」（使用者打一句中文，系統回提案、追問或婉拒）。這個方向是 PM 給的，不是 Claude 選的；它對不對，Part 2–3 會用 PoC、成本與方案比較回頭檢查。這一章要交出兩份文件：

- [starter-card.md](./lab/artifacts/starter-card.md)：七欄起點卡，團隊內部對齊用，72 行。
- [one-pager.md](./lab/artifacts/one-pager.md)：一頁需求，給利害關係人讀，50 行。

兩份都先讓 Claude 起草，再由 PM 逐條改定，改了什麼記在 [one-pager-review.md](./lab/artifacts/one-pager-review.md)。

## 先建立直覺：裝修前給設計師的一頁需求單

找室內設計師之前，屋主通常會先寫一張需求單。寫得好的需求單不長，但每一行都在擋掉一種誤會：

```
  裝修需求單（屋主 → 設計師）              起點卡／一頁需求（PM → 團隊）
  ─────────────────────────              ──────────────────────────
  誰住：兩大一小，長輩偶爾來住              目標使用者：臨時要約會議的人、跨時區開會的人
  要解決什麼：廚房太暗、收納不夠            問題：步驟多、時區自己算、選房看不到設備
  預算上限、完工期限                       限制：R1–R4、P1、資料能送什麼、成本上限
  不做的事：浴室這次不動                    不做：幽靈預約、聊天工具、週期性預約
  怎樣算成功：櫃子關得上、燈夠亮            成功指標 S1–S3、護欄 G1–G6
  還沒確定：那面牆能不能拆（問結構技師）     待驗證假設 H1–H7
```

「不做的事」那一行最常被省略，也最值錢：沒寫「浴室不動」，設計師可能很認真地替浴室畫了三版。「還沒確定」那一行則讓設計師知道哪些地方先別畫死。

這個類比在兩個地方會失準：

1. **屋主不必證明自己的需要**。屋主說廚房太暗，設計師不會要他拿出證據。PM 寫的每一句卻都是從 30 則回饋推出來的，讀的人有權問「這句從哪來」，所以起點卡和一頁需求每一條都要標出處。
2. **裝修沒有人讓設計師替屋主寫需求單**。設計師起草需求單，會順手把難做的東西劃到「不做」。我們卻正是讓 Claude 起草，第四節會看到它真的這樣做了：草稿把時區換算劃進「第一版不做」。起草可以交出去，「不做什麼」的決定不行。

## 橋接：一頁 scope、可判定的完成條件、AI 起草的膨脹

> 這一節的機制在 [AI 應用 Final Project](../ai_applications/final-project-ship-it.md) 的「Phase 1:Scope(1–3 天)」、[pstack Ch 6](../pstack/06-prompting-poteto-mode.md) 的「一、五個要素」、[SDD Ch 30](../spec_driven_development/30-kiro.md) 的「三個預設檔案」、[SDD Final Project](../spec_driven_development/final-project-ship-with-sdd.md) 的「階段 3：撰寫 spec（第 4-5 天）」與 [ai_bdd Ch 12](../ai_bdd/12-spec-kit-1x.md) 的「四、跑一次 /speckit-specify，再畫產物地圖」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**限制與護欄指標這些 PM 欄位、每一句標出處，以及 Claude 起草之後人要刪改什麼**。

五個舊章節各給了一塊：

- AI 應用 Final 的 Phase 1 要求開工前寫一頁 scope：目標使用者、一個關鍵 user journey、MVP 不做什麼、成功標準。這是起點卡的骨架，但它是寫給自己的，沒有限制、沒有護欄，也不要求每句有依據。
- pstack Ch 6 的「完成檢查」要能 pass 或 fail。起點卡的成功指標與護欄照這個寫：「≥ 70%」可以判，「提升使用體驗」判不了。
- SDD Ch 30 的 `product.md` 用四行寫出產品、主要用戶、核心功能、商業目標，是一份填好的產品框定；它沒有「不做什麼」與「待驗證假設」。
- SDD Final 的 spec 範本有 Problem Statement、Goals、Non-Goals，還有 Domain Glossary、Data Model。一頁需求留前三段，拿掉後兩段（第五節）。
- ai_bdd Ch 12 實跑 `/speckit-specify`：84 個英文字的描述長成 1,773 字（`wc -w`）、多出描述裡沒有的 FR-008 與 SC-005。那是寫給 coding agent 的規格；本章看同一種傾向在 PM 文件裡長什麼樣子。

## 一、七欄起點卡：每一欄擋掉一種誤會

起點卡的七欄，每一欄都對應一個「沒寫就會出事」的問題：

| 欄 | 回答什麼 | 沒寫會怎樣 | 定案的例子（starter-card.md） |
|---|---|---|---|
| 1 目標使用者 | 誰、在什麼處境；有反例要寫 | 每個人心中的使用者不同，設計畫給自己 | 臨時要約會議的人（TH-01；FB-01、FB-05）；用電腦訂的人也在範圍（FB-18） |
| 2 情境 | 使用者會怎麼用，含「做不到時」 | 只畫 happy path，追問與婉拒沒人想 | 缺日期或時間就問一個問題；週期性預約婉拒並說明（產品規則；TH-06） |
| 3 目標 | 要改善的結果，不寫解法 | 目標寫成功能清單，做完了也不知道有沒有用 | 不訂錯房：提案之前就把容量與設備對好（TH-03） |
| 4 成功與護欄指標 | 怎麼判定做成了、什麼不能壞 | 上線後各說各話；成功指標衝高時把別的東西弄壞 | S1 一句話完成率 ≥ 70%（假設；TH-01）；G6 幽靈預約不增加（TH-04） |
| 5 限制 | 不能破的規則、資料、成本 | 做到一半才發現規則不允許 | 房名 Taipei、Tokyo、Seoul 剛好是城市名（產品規則；TH-02） |
| 6 不做什麼 | 每個沒選的主題去哪了 | 讀的人以為都會做；被問到時答不出來 | 聊天工具整合列為 H4（TH-05） |
| 7 待驗證假設 | 哪些話現在還不能當真 | 假設被當成事實寫進 PRD | H1 臨時在手機上訂房的人夠多；FB-05 與 FB-18 同一家租戶說法相反（TH-01） |

定案檔的骨架就是這七欄，各一個小標：

```bash
grep -n '^## ' artifacts/starter-card.md
```

```
6:## 1. 目標使用者
12:## 2. 情境
19:## 3. 目標
26:## 4. 成功指標與護欄指標
45:## 5. 限制
54:## 6. 不做什麼
64:## 7. 待驗證假設
```

第 4 欄把指標分成兩種，這是 PM 文件和工程 scope 最大的不同。成功指標是要往上推的（完成率、操作次數）；護欄指標是不能失守的（違規預約 = 0、未確認就成立 = 0、設備或容量不符 = 0）。定案的起點卡寫：「護欄指標（任何一項不過，就不擴大試用）」。這句話決定了護欄的用法：它不是拿來和成功指標加權平均的，而是一票否決。

門檻怎麼來？現在沒有基準數字，所以起點卡寫明「下列門檻都是先訂的（假設）；算法在 Ch 18 指標字典定義，上線前先量出基準再修正」。先訂一個會被修正的數字，比不訂好：沒有數字，就沒有東西可以修正。

## 二、讓 Claude 起草：給方向、給標記、給篇幅

起點卡的 prompt 全文在 `runs/ch06_drafts/starter_card/prompt.md`。工作目錄裡只有它和 `themes.md` 兩個檔。它做了三件事：

1. **方向由 PM 給定**：「PM 決定評估的方向是『一句話訂會議室』」。不給方向，Claude 就得自己從六個主題挑一個，那是 PM 的決定。
2. **規定出處標記**：「主題用 TH 編號、單則回饋用 FB 編號……themes.md 裡找不到依據的寫（假設）。不要編造 themes.md 沒有的回饋內容或數字。」
3. **限篇幅**：起點卡「全文 80 行以內」，一頁需求「全文 60 行以內」。ai_bdd Ch 12 看過沒有上限時 84 個英文字會長成 1,773 字；篇幅上限是最便宜的防膨脹手段。

兩次呼叫的基本資料都在 MANIFEST 裡：

```bash
uv run python - <<'EOF'
import json
for r in ("starter_card", "one_pager"):
    m = json.load(open(f"runs/ch06_drafts/{r}/MANIFEST.json", encoding="utf-8"))
    x = m["result"]
    print(r, m["model"], m["started"], f"turns={x['num_turns']}", f"in={x['input_tokens']}",
          f"out={x['output_tokens']}", f"${x['total_cost_usd']:.4f}", f"denials={x['permission_denials']}")
EOF
```

```
starter_card claude-opus-5-5 2026-12-02T15:47:49+08:00 turns=2 in=23965 out=3949 $0.1543 denials=0
one_pager claude-opus-5-5 2026-12-02T15:50:07+08:00 turns=3 in=26083 out=2692 $0.1487 denials=0
```

兩件事要知道。第一，金額是 `claude -p` 依官方價目換算的等值金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費；裡面還混了 Claude Code 自己的附帶呼叫，所以只能當上界讀，[Ch 9](./09-cost-per-successful-task.md) 會拆開。第二，`in` 是每個回合輸入的合計（含快取讀寫，見 `output.json` 的 `usage`），兩萬多 token 遠多於 prompt 加主題表：每個回合都要重送配方 P 載入的 Claude Code 系統提示與工具定義；[Ch 0](./00-environment-setup.md) 的旗標實驗看過同一個現象。

順序也是設計過的：**先起草起點卡、人改定，再拿改定後的起點卡起草一頁需求**。一頁需求的草稿沒看過起點卡的草稿版（one-pager-review.md 的檔頭寫明）。如果兩份一次生成，起點卡草稿裡的錯會原樣流進一頁需求，人要改兩次，而且第二次比較難看出來。

## 三、出處檢查：先讓腳本數一遍

pm-one-pager 的檢查規則（Ch 21 才會包成 skill，參考版本在 `skills/pm-one-pager/SKILL.md`）寫的是：每一條列都有括號出處；同一個括號裡同時標 TH 和 FB 時，FB 必須在那個 TH 的支持清單裡，或是主題表裡的單則。LAB 沒有現成的腳本做這件事，one-pager-review.md 也只說作者用過一支一次性的檢查。我們自己寫一支，它只讀 `artifacts/themes.md` 和要檢查的檔案：

```bash
W=/tmp/aipm/ch06
mkdir -p $W
cat > $W/prov.py <<'EOF'
import re, sys, pathlib
# 從定案主題表讀出：每個 TH 的支持清單、單則清單
themes = pathlib.Path("artifacts/themes.md").read_text(encoding="utf-8")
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
for path in [a for a in sys.argv[1:] if a != "--show"]:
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
                    problems.append(f"第 {n} 行 {fb} 不在 batch1")
                elif ths(g) and fb not in ok:
                    problems.append(f"第 {n} 行 {fb} 不在 {'、'.join(sorted(ths(g)))} 的支持清單，也不是單則")
    print(f"{path}：條列 {items}，只標假設 {len(assume_only)}，問題 {len(problems)}")
    for p in problems + (assume_only if show else []):
        print("  " + p)
EOF
uv run python $W/prov.py runs/ch06_drafts/starter_card/result.md artifacts/starter-card.md \
  runs/ch06_drafts/one_pager/result.md artifacts/one-pager.md
```

```
runs/ch06_drafts/starter_card/result.md：條列 37，只標假設 11，問題 0
artifacts/starter-card.md：條列 40，只標假設 4，問題 0
runs/ch06_drafts/one_pager/result.md：條列 40，只標假設 5，問題 2
  第 63 行 沒有出處：- 起點卡裡的章節指向（Ch 9、Ch 10、Ch 18…
  第 64 行 沒有出處：- 指標的詳細算法，因為已經屬於實作細節。…
artifacts/one-pager.md：條列 29，只標假設 2，問題 0
```

（`result.md` 是凍結的 `output.json` 裡 `result` 欄位的原文，沒有修改。）

先看「問題」欄。Claude 的兩份草稿在 FB 對 TH 這件事上一條都沒錯，這和 Ch 5 看到的一樣：引用格式這一層，Claude 做得很好。一頁需求草稿的兩個問題出在文件最後：它附了一段給 PM 的說明（「我刻意沒寫進去的有兩項……」）。說明本身有道理，但那不是要給同事看的文件內容，定案刪掉了。

再看「只標假設」欄：起點卡草稿 11 條，定案剩 4 條。這個落差是下一節的主角。

腳本有沒有牙齒，先拿一份故意改錯的副本試。把一頁需求第 5 條的 FB-13（手機時段格子太小，屬於 TH-01）手滑成 FB-14（屬於 TH-04 幽靈預約）：

```bash
cp artifacts/one-pager.md $W/bad1.md
sed -i '' 's/（TH-01；FB-13；FB-18）/（TH-01；FB-14；FB-18）/' $W/bad1.md
uv run python $W/prov.py $W/bad1.md
```

```
$W/bad1.md：條列 29，只標假設 2，問題 1
  第 40 行 FB-14 不在 TH-01 的支持清單，也不是單則
```

（`sed -i ''` 是 macOS 的寫法；Linux 改成 `sed -i`。）抓到了。這種錯在人讀時很難發現：FB-14 是真的回饋，編號格式也對，只是它支持的是另一個主題。

## 四、起點卡：草稿到定案改了什麼

把起點卡草稿那 11 條「只標假設」列出來：

```bash
uv run python $W/prov.py --show runs/ch06_drafts/starter_card/result.md
```

```
runs/ch06_drafts/starter_card/result.md：條列 37，只標假設 11，問題 0
  第 8 行 - 示範租戶是北辰設計台北辦公室，三間房：Taipei 6 人有螢幕…
  第 14 行 - 一句話裡少了時間或人數這類必要資訊時，系統只追問一個問題（假設）…
  第 15 行 - 要求違反預約規則時，系統婉拒並說明可以怎麼改，例如「21:00 …
  第 20 行 - 系統只提案，預約一定要使用者確認才成立；不能因此產生違反預約規則…
  第 29 行 - S4 追問效率：需要追問的工作階段中，只追問一次就能給出提案的比…
  第 32 行 - G1 違規預約數：經由一句話成立、但違反任一預約規則的預約（時段…
  第 33 行 - G2 未確認即成立數：沒有使用者確認紀錄就成立的預約，門檻 = …
  第 34 行 - G3 提案後短時間取消率：確認後 10 分鐘內被取消的比例，用來…
  第 38 行 - 必須遵守全部預約規則：同房時段不重疊、結束晚於開始、只能訂 08…
  第 39 行 - 系統只能回三種結果：一筆預約提案、一個追問、婉拒並說明可以怎麼做…
  第 54 行 - H2 訂房的麻煩主要來自步驟數，「打一句話」比「少幾個按鈕的表單…
```

逐條讀（這是作者的分類，不是腳本判的）：第 8、14、15、20、32、33、38、39 行共 8 條，內容是房間設定、預約規則、「回提案／追問／婉拒」與「確認才成立」，全部是 prompt 的「背景」段 PM 自己給的事實；真的沒有依據、需要驗證的只有第 29、34、54 行 3 條（S4 追問效率、G3 確認後取消率、H2）。草稿開頭還特別聲明：「標（假設）的是 themes.md 裡找不到依據的內容，包括產品預約規則和北辰設計的房間設定。」

Claude 沒有違反指示，它是太守規矩了。prompt 只給了三種標記：TH、FB、假設。預約規則不在 themes.md 裡，照字面只能標「假設」。結果是待驗證的清單裡混進了 8 條不需要驗證的東西，讀的人分不出哪些是真的風險。定案加了第四種標記「產品規則」（one-pager-review.md 第 1 條），第二次呼叫的 prompt 也跟著改了：

```bash
grep -c "產品規則" runs/ch06_drafts/starter_card/prompt.md runs/ch06_drafts/one_pager/prompt.md
```

```
runs/ch06_drafts/starter_card/prompt.md:0
runs/ch06_drafts/one_pager/prompt.md:1
```

一頁需求草稿因此沒有再犯同樣的錯。教訓是 prompt 層面的：**標記的種類要涵蓋所有來源**。少一格，模型會把東西塞進最接近的那一格，而且不會告訴你它塞了。

### 草稿自己做了取捨

更值得注意的一條，腳本完全看不見。起點卡草稿的「不做什麼」第 4 點（`runs/ch06_drafts/starter_card/result.md` 第 48 行，逐字）：

```
- 第一版不做跨時區換算。換算錯誤的代價是整場會議錯過（FB-19），要另外評估（TH-02；FB-04、FB-19）。
```

出處標得無懈可擊：FB-04、FB-19 都在 TH-02 的支持清單裡。可是這是一個範圍決定，而且 PM 不接受：TH-02 有 5 則，換算剛好發生在使用者打出時間的那一刻，是一句話訂房最能幫上忙的地方；拿掉它，並列第二多的主題就完全沒處理。草稿的理由（換算錯的代價很高）其實是「要做、而且要有護欄」的理由，不是「不做」的理由。定案把它放回情境、目標與護欄（G4 時區換算錯誤 = 0），只把邀請信與通知的時區顯示（FB-21）留在不做（review 第 2 條）。

這就是類比失準的第二點：讓設計師起草需求單，難做的就被劃到「不做」。和 ai_bdd Ch 12 對照，膨脹在這裡換了一種形狀：篇幅上限和「不要編造 themes.md 沒有的回饋內容或數字」擋住了多加需求，擋不住**有出處的取捨**。

腳本為什麼抓不到？在副本上把一頁需求的第 3 條改成草稿的取捨，出處原封不動：

```bash
cp artifacts/one-pager.md $W/bad2.md
sed -i '' 's/^3\. 句子用對方時區講時間時，提案寫出換算，例如「首爾 10:00 = 台北 09:00」/3. 句子用對方時區講時間時，第一版不換算，請使用者改用台北時間再說一次/' $W/bad2.md
uv run python $W/prov.py $W/bad2.md
```

```
$W/bad2.md：條列 29，只標假設 2，問題 0
```

全綠。腳本檢查的是「括號裡的編號對得上」，不是「這句話是不是 PM 要的取捨」。出處對，只證明這句話有來源；同一份來源可以支持相反的決定。

起點卡其他幾條改動（one-pager-review.md 第 3～7 條；第 8 條是不做清單補上 R4），各自擋掉一種常見的錯：

- **房間清單移出「目標使用者」**：三間房是產品設定，不是使用者。
- **設備相符從成功指標改成護欄**：草稿的 S3「設備相符率：……門檻 100%（假設）」是不能失守的條件，不是要往上推的目標，改成 G3「設備或容量不符的已確認提案 = 0」。
- **一位使用者的描述不能當基準**：草稿 S2 寫「回饋提到現行流程要『按七、八下』」，把 FB-01 的說法當比較基準；定案明寫它不是量出來的基準。
- **讀資料的規則不是產品假設**：草稿 H7「回饋則數不代表使用者占比」移到主題表與一頁需求的「問題」段；空出來的 H7 換成「模型分得清房名與城市、換算時區不出錯」，留給 Ch 7–8 的文字型 PoC 測。
- **補資料與成本的限制**：使用者打的句子會送給模型，回饋裡的會議標題就有客戶公司名（FB-09、FB-24），能送什麼留給 Ch 10；成本與等待時間上限留給 Ch 9。

## 五、一頁需求：寫給同事，不是寫給 coding agent

一頁需求的讀者是主管、設計、工程與客戶成功，他們讀完要能回答：解決什麼、為誰、做到什麼程度、不做什麼。拿 SDD Final 的 spec 範本對照，保留與拿掉的段落各有理由：

| SDD Final 的 spec 段落 | 一頁需求 | 理由 |
|---|---|---|
| Problem Statement | 保留：「問題」 | 加一句「則數是『有幾則回饋提到』，不是『多少使用者受影響』」 |
| Goals | 保留：「目標與成功指標」 | 指標壓成兩行摘要，完整定義留在起點卡 |
| Non-Goals | 保留：「範圍與不做」 | 每個沒選的主題都要出現（第六節） |
| User Stories、Acceptance Criteria | 拿掉，改成 3–5 條「主要需求」 | 驗收情境是 Ch 17 的事 |
| Domain Glossary、Data Model | 拿掉 | 讀者不寫程式；術語寫成白話 |
| （沒有） | 新增「待解問題」 | 起點卡的 H1–H7 換成同事看得懂的問句 |

篇幅是硬條件：

```bash
wc -l runs/ch06_drafts/starter_card/result.md artifacts/starter-card.md \
  runs/ch06_drafts/one_pager/result.md artifacts/one-pager.md
```

```
      58 runs/ch06_drafts/starter_card/result.md
      72 artifacts/starter-card.md
      65 runs/ch06_drafts/one_pager/result.md
      50 artifacts/one-pager.md
     245 total
```

`wc -l` 數的是換行字元。兩份 `result.md` 是回覆原文，最後一行沒有換行，所以實際各多一行：

```bash
grep -c '' runs/ch06_drafts/starter_card/result.md runs/ch06_drafts/one_pager/result.md
```

```
runs/ch06_drafts/starter_card/result.md:59
runs/ch06_drafts/one_pager/result.md:66
```

差一行不影響結論，下面沿用 `wc` 的數字（one-pager-review.md 寫的 65 行也是 `wc` 的算法）。

起點卡從 58 行變 72 行：定案加了「產品規則」的說明、補了限制與不做的項目，變長是因為補上了缺的東西。一頁需求從 65 行壓到 50 行，草稿超過了 prompt 自己訂的 60 行上限（含文件外附註）。定案做了四件事（review「一頁需求」第 1～4 條）：

1. **刪掉文件外的附註**（第三節腳本抓到的兩行）。
2. **「問題」段先交代幽靈預約**（下一節）。
3. **重寫需求 5**。草稿的第 5 條「所有提案都遵守現有規則」和第 1、2 條重複；定案把規則併進第 2 條，第 5 條改成「手機上一個輸入框加一次確認就能完成，電腦上一樣可用（TH-01；FB-13；FB-18）」。改完後五條各對一個依據。
4. **指標壓縮**：草稿把 3 個成功指標和 6 個護欄各寫一行，定案各壓成一行。

定案的主要需求第 2 條，示範一頁需求的寫法：

```
2. 只提案可行的組合：容量與設備符合句子的要求、不和既有預約衝突、在 08:00–20:00 之內、
   單筆不超過 4 小時；沒有可行的就說明，並給同房換時段或同時段換房的替代
   （TH-03；FB-02、FB-20；產品規則 R1–R3、P1）。
```

（為了閱讀折行，原文是一行。）它說了「要什麼結果」，沒說「怎麼做」：沒提模型、沒提 schema、沒提後端重驗。那些是 Ch 16 PRD 的事。

## 六、幽靈預約：沒選的主題要出現在哪裡

TH-04 幽靈預約和 TH-02、TH-03 一樣有 5 則，可是一句話訂房解決不了它：訂了不用、佔著房間，是訂房之後的事。不解決不等於不提。看 TH-04 在兩份一頁需求裡出現在哪些段落：

```bash
awk '/^## /{sec=substr($0,4)} /TH-04/{print FILENAME "｜" sec "｜第 " FNR " 行"}' \
  runs/ch06_drafts/one_pager/result.md artifacts/one-pager.md
```

```
runs/ch06_drafts/one_pager/result.md｜目標與成功指標｜第 29 行
runs/ch06_drafts/one_pager/result.md｜範圍與不做｜第 34 行
runs/ch06_drafts/one_pager/result.md｜待解問題｜第 55 行
artifacts/one-pager.md｜問題｜第 10 行
artifacts/one-pager.md｜問題｜第 11 行
artifacts/one-pager.md｜目標與成功指標｜第 23 行
artifacts/one-pager.md｜範圍與不做｜第 28 行
artifacts/one-pager.md｜待解問題｜第 47 行
```

草稿只在後三段提到 TH-04，「問題」段只有 TH-01～TH-03。只讀「問題」段的主管會以為回饋只有三個問題；客戶成功被客戶問到幽靈預約時，翻這份文件找不到第一段就有答案。定案讓 TH-04 在四個段落各負一件事（第 11 行是「則數是『有幾則回饋提到』……」那句，範圍寫 TH-01～TH-04，順帶算到）：

| 段落 | 定案怎麼寫 | 回答誰的問題 |
|---|---|---|
| 問題 | 「回饋裡另有 5 則講幽靈預約……這是另一個問題，這份需求不解決，理由見『範圍與不做』。」 | 主管：回饋到底有幾個問題 |
| 目標與成功指標 | 護欄：「訂了沒人用的比例不高於現行流程（TH-04）」 | 工程、數據：做了這個會不會讓它變糟 |
| 範圍與不做 | 「不做幽靈預約的解法（報到、自動釋放）：一句話訂房解決不了它，只用護欄確認它不會變糟」 | 設計：報到流程要不要畫 |
| 待解問題 | 「幽靈預約怎麼判定『實際沒人使用』？一句話訂房會不會讓人更隨手佔房？FB-28 的『三成』是一家租戶自己的數字，不能當基準」 | 所有人：哪些事還不知道 |

護欄那一行最容易被省略，卻最有 PM 味道：一句話訂房讓訂房變容易，也可能讓「先佔再說」變容易。不解決一個問題，至少要保證不讓它變糟，而且要說得出怎麼量。待解問題緊接著承認：怎麼量「沒人使用」，現在還不知道（起點卡 H5）。

這是 pm-one-pager 的通則：**沒選的主題要在「問題」段被看見、在「不做」說理由、在護欄看守、在待解問題承認不知道的部分**。四處各有分工，不是重複。

## 底層機制：四種出處標記，是給下游的派工單

出處標記看起來像學術引用，實際上是在分派工作。每一種標記告訴下游一件不同的事：

```
  標記        意思                     誰接手                       在哪一章
  ─────       ─────                    ─────                        ─────
  TH / FB     有回饋支持，可以回溯      洞察卡要再往下挖「為什麼」     Ch 12
  產品規則    現有系統的事實            寫成 PRD 的硬限制與行為規則    Ch 16（B1–B9）
  假設        現在沒有依據              驗證計畫挑最危險的先測          Ch 15（H1–H7）
  S / G 指標  怎麼判定做成、什麼不能壞   指標字典定義分子分母           Ch 18（MET）
```

所以標錯的代價不一樣。把產品規則標成假設（第四節的 8 條），驗證計畫會浪費力氣去「驗證」一條本來就寫在系統裡的規則；把假設標成 TH，PRD 會把一個沒人說過的需求當成使用者要的。

這也解釋了「假設」為什麼是一個需要看守的出口。起點卡的 prompt 說「不要編造 themes.md 沒有的回饋內容或數字」，一頁需求的 prompt 說「兩份文件都找不到出處的需求，不要寫進來」，但兩份都允許標「假設」，模型可以把任何東西標成假設寫進來。起點卡草稿的 S4、G3 就是這樣進來的：它們是合理的指標，PM 也保留了（定案的 S3、G5），但它們是 Claude 提的，不是使用者說的。腳本能做的是把「只標假設」的條列數出來；這些條列一條一條讀、決定留不留，是人的工作。

## 對比與取捨

| 做法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 主題表直接寫 PRD | 少一步 | PRD 的細節會蓋過方向與取捨；利害關係人讀不完 | 方向已有共識、只差細節 |
| 只寫一頁需求 | 讀者一頁看完 | 指標定義、假設清單沒有地方放 | 很小的改動 |
| **起點卡＋一頁需求（本章）** | 起點卡留完整定義，一頁需求留給讀的人；兩份互相對得上 | 多維護一份；兩份要同步 | 一個新方向剛從回饋裡長出來 |
| PR/FAQ（Working Backwards） | 從顧客看到的結果往回推，逼人講清楚好處 | 新聞稿是想像的結果，出處標不上回饋編號 | 方向還在爭論、要說服人時 |

為什麼不讓 Claude 一次生成兩份？第二節說過：起點卡草稿的錯（產品規則標成假設、時區劃出範圍）會原樣流進一頁需求。分兩次、中間讓人改定，第二份草稿站在改過的基礎上。

為什麼不乾脆讓人自己寫？可以，而且方向與「不做什麼」本來就是人寫的。讓 Claude 起草的價值在於它把主題表逐條對應到七欄的速度與完整度：草稿的照收部分（幽靈預約只用護欄看守、FB-23 不當依據、FB-18 當反例、H2 要拿簡化表單來比）都是對的，定案只改字句（review 第 9 條）。

## 踩雷集錦

1. **標記種類不夠，事實被降級成假設**：prompt 只給 TH、FB、假設三種，起點卡草稿把 8 條產品規則與設定標成假設。標記要涵蓋所有來源，少一格，模型會默默塞進最接近的那一格。
2. **出處對，取捨錯**：「第一版不做跨時區換算。……（TH-02；FB-04、FB-19）」出處完全正確，腳本全綠，但那是 PM 不接受的範圍決定。出處檢查只證明有來源，不證明決定對。
3. **沒選的主題只出現在「不做」**：只讀「問題」段的人看不到幽靈預約。沒選的主題要在問題段被看見，在不做說理由，在護欄看守。
4. **把一則回饋裡的數字當基準**：「按七、八下」「大約三成」是一位使用者或一家租戶的說法，拿來當門檻的比較基準，指標一開始就歪了。
5. **成功指標和護欄混在一起**：「設備相符率：……門檻 100%」寫成成功指標，等於說「設備錯一點也可以，只是分數低一點」。不能失守的條件要放護欄，一票否決。
6. **文件裡夾著寫給 PM 的話**：草稿最後的附註有道理，但不屬於要給同事看的文件。交出去之前看最後幾行。

## 進階：方向是誰定的、文件會在哪裡被推翻

- **方向先於評估**。本章的方向是 PM 直接給的，還沒做可行性（Part 2）與方案比較（Ch 13）。這個先後順序有代價：[Ch 13](./13-three-solutions.md) 的 [options.md](./lab/artifacts/options.md) 會明寫，「一句話訂會議室」從 Ch 6 起就是方向，評分標準不是在白紙上寫的。起點卡是對一個方向的承諾，不是對方向的證明；H1、H2 就是承認這一點的地方。
- **一頁需求只看得到回饋**。「不做幽靈預約的解法（報到、自動釋放）」是從回饋推出來的，回饋讀起來像是系統沒有這些機制。[Ch 12](./12-insights-problem-statement.md) 拿事件資料對照時會看到，報到與釋放的事件在基準期就有了。只從回饋寫的需求，可能把「使用者不知道有」誤寫成「系統沒有」；回饋和數據對不上時怎麼辦，留到那一章。
- **起點卡的編號會被沿用**。S1–S3、G1–G6、H1–H7 只在起點卡有編號，一頁需求只寫白話。後面的章節引用「一頁需求的護欄」時指的是起點卡的 G 編號；[Ch 15](./15-validation-plan.md) 的驗證計畫從 H1–H7 挑出 H1、H2、H3、H7，加上新增的合規，排成五類假設，[Ch 18](./18-metrics-dictionary.md) 會檢查哪幾條護欄有被指標字典接住。
- **這兩次呼叫沒有寫檔權限**。MANIFEST 的指令只有 `--tools "Read,Write,Edit,Bash,Skill"`，沒有 `--permission-mode acceptEdits`；prompt 也要求「只讀檔，不要寫檔」，Claude 把全文寫在回覆裡，`result.md` 是回覆原文，人再另存成草稿來改。後來的 PM 工作呼叫（2026-12-03 起）才加上寫檔權限與窄的放行規則（[Ch 0](./00-environment-setup.md)）。
- **Ch 21 會把這一章包成 skill**。`skills/pm-one-pager/SKILL.md` 已經把本章的教訓寫進去：方向沒給就停下來問、四種出處標記、問題段要交代沒選的主題、回饋裡的數字不當基準。

## 動手練習

1. **互相對一次**：pm-one-pager 的最後一條檢查是「起點卡的 S、G、H 在一頁需求裡都有對應或說明」。拿 [starter-card.md](./lab/artifacts/starter-card.md) 的 S1–S3、G1–G6、H1–H7 逐條到 [one-pager.md](./lab/artifacts/one-pager.md) 裡找。有沒有哪一條在一頁需求裡找不到？如果有，它該不該在？
2. **預測再跑**：在 `$W` 的副本上，把起點卡 G4 的出處從「（TH-02；FB-19）」改成「（TH-03；FB-19）」。先預測 `prov.py` 會不會抓到、訊息長什麼樣，再跑。
3. **補一條腳本規則**：第三節的 `prov.py` 抓不到草稿「問題」段漏掉 TH-04。加一條檢查：一頁需求的「問題」段要提到 themes.md 的每一個 TH（可以用「TH-01～TH-03」這種範圍寫法）。對草稿和定案各跑一次：草稿會報 TH-04、TH-05、TH-06 沒出現，定案會報 TH-05、TH-06。想一想：定案的「問題」段確實沒提 TH-05、TH-06，這條規則該怎麼放寬才合理？
4. **換一個方向寫起點卡**：假設 PM 改選「處理幽靈預約」當方向。只看 themes.md，寫出這個方向的「不做什麼」欄。一句話訂房（TH-01）在你的版本裡會放在哪裡？

<details>
<summary>練習 2、3 的提示</summary>

練習 2：FB-19 在 TH-02 的支持清單，不在 TH-03；它也不是單則。預期輸出是一行「第 41 行 FB-19 不在 TH-03 的支持清單，也不是單則」。

練習 3：定案的「問題」段寫 TH-01～TH-04，TH-05、TH-06 只出現在「範圍與不做」。要求「每個 TH 都出現在問題段」太嚴；合理的放寬是「每個 TH 至少出現在問題段或範圍與不做其中之一」，或者只要求則數不少於某個門檻的主題出現在問題段。門檻定多少是 PM 的判斷，寫進 skill 的規則裡，不要只寫在腳本裡。

</details>

## 本章重點整理

- 起點卡七欄各擋一種誤會；最常被省略的是「不做什麼」與「待驗證假設」，成功指標與護欄要分開，護欄是一票否決。
- 每一條都標出處，標記要有四種：TH、FB、產品規則、假設。少了產品規則，事實會被降級成假設（起點卡草稿 11 條只標假設，作者逐條讀，8 條是 prompt 背景給的規則與設定）。
- 方向與範圍是 PM 的決定。Claude 起草時會自己做取捨（第一版不做時區換算），而且出處標得無懈可擊。
- 出處檢查腳本抓得到編號對錯（FB-14 不在 TH-01），抓不到取捨對錯（把時區改成不做，全綠）。
- 一頁需求寫給同事：留問題、目標、不做、3–5 條需求、待解問題，拿掉詞彙表與資料模型；先起草起點卡、人改定，再起草一頁需求。
- 沒選的主題（幽靈預約）要在問題段被看見、在不做說理由、在護欄看守、在待解問題承認不知道。

## 自我檢核

- [ ] 不看本章，說出起點卡的七欄，以及每一欄沒寫時最可能出什麼事。
- [ ] 「設備相符率：……門檻 100%」寫成成功指標和寫成護欄，在試點結果出來時會導致什麼不同的決定？
- [ ] 起點卡草稿為什麼把預約規則標成「假設」？如果你只能改 prompt 的一句話來避免它，你改哪一句？
- [ ] `prov.py` 對「第一版不換算」的副本回報 0 個問題。換你來審，你會用什麼問題抓出這一條？
- [ ] 主管只讀一頁需求的第一段。定案和草稿的第一段，讓他對「回饋裡有幾個問題」的理解差在哪裡？
- [ ] 想一份你最近寫過或讀過的需求文件，找出一條沒有出處、其實是作者自己的取捨的句子。

## 延伸閱讀

- **[Working Backwards](https://www.allthingsdistributed.com/2006/11/working_backwards.html)** — Werner Vogels，All Things Distributed（2006）
  - **讀哪裡**：全文；重點是四步 Start by writing the Press Release、Write a Frequently Asked Questions document、Define the customer experience、Write the User Manual
  - **學到什麼**：「先寫給顧客看的結果，再往回推」的一手描述；對照本章的一頁需求，想一想它的「問題」段如果改成新聞稿會少了什麼（出處）、多了什麼（顧客看到的好處）
  - **前提知識**：無
- **[Working Backwards PR/FAQ Instructions & Template](https://workingbackwards.com/resources/working-backwards-pr-faq/)** — Colin Bryar、Bill Carr（持續更新）
  - **讀哪裡**：「Press Release Components」的 Problem 與 Solution、「Appendix 1: Watch Outs & Common Mistakes」
  - **學到什麼**：Problem 段要用顧客的角度寫；Appendix 1 的常見錯誤可以當一頁需求交出去之前的檢查清單，和本章的踩雷集錦對照
  - **前提知識**：無
- **[INSPIRED: How to Create Tech Products Customers Love（2nd Edition）](https://www.wiley.com/en-us/INSPIRED%3A+How+to+Create+Tech+Products+Customers+Love%2C+2nd+Edition-p-9781119387503)** — Marty Cagan，Wiley（2017）
  - **讀哪裡**：第 35 章 Opportunity Assessment Technique、第 36 章 Customer Letter Technique（[目錄 PDF](https://media.wiley.com/product_data/excerpt/07/11193875/1119387507-209.pdf)；本課只核對到書目與目錄）
  - **學到什麼**：兩種比 PRD 短的開工文件；可以拿來和起點卡的七欄比，看它們各自省略了哪一欄
  - **前提知識**：無
- **[Assumption Testing: Everything You Need to Know to Get Started](https://www.producttalk.org/assumption-testing/)** — Teresa Torres，Product Talk（2023）
  - **讀哪裡**：「What are the types of assumptions that product teams tend to make?」「How do you identify the riskiest assumptions?」
  - **學到什麼**：起點卡的 H1–H7 怎麼分類、哪一條最危險；本章只把假設列出來，挑哪一條先測是 Ch 15 的事
  - **前提知識**：無

一頁需求寫完，方法就齊了：去識別、整理主題、核對、收斂成一頁。下一個練習換一批回饋、換一個方向，從頭走一次。

→ [練習 A — 30 則新回饋到一頁需求](./practice-a-first-requirements.md)

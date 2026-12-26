# Ch 36 — 系統化找 confusion：差分測試的工程做法

> **目標**：把 [Ch 0](./00-environment-setup.md)／[Ch 3](./03-parser-differential-theory.md) 那個手玩的 `differ.py` 養成一個**可重用的工程框架**——會挑 oracle、會生測試向量、會把成千分歧自動歸類與最小化、會放進 CI 擋回歸——並在本機實際跑出對一組向量的真實報告。這是全課偵測能力的集大成，也是 [final](./final-project-confusion-differ-engine.md) 的地基。

> **環境**：Python 3.13 + Node.js（WHATWG URL 用長駐 node 進程算 host），實測於 Windows 11 / CP950 主機；WSL 亦可。本章所有輸出都是真跑出來的。

## 為什麼需要這個？

前面六個 Part，我們每遇到一類歧義，就臨時寫一段「餵兩個 parser、看它們分不分歧」的腳本。那樣夠你**理解**一個洞，但撐不起**持續偵測**：你沒辦法每次改一行程式就手動重跑三十個 payload、肉眼比對輸出、再判斷「這次的分歧和上次是不是同一條」。

這一章要補的，是把那個一次性的小腳本，變成一個**天天能用、能交給別人、能塞進 CI** 的東西。它要回答四個手玩腳本回答不了的問題：

1. **我該拿什麼當 oracle？** 兩個實作要「同語意」才有資格互為鏡子，挑錯了全是假陽性。
2. **測試向量從哪來？** 手寫語料覆蓋不到你想不到的輸入，得有系統地生。
3. **撞出一千個分歧後怎麼辦？** 要能自動把它們收斂成幾條根因，而不是一筆筆人工看。
4. **怎麼不讓它爛掉？** 新的 parser 版本、新的依賴，可能悄悄引入新分歧——要有東西在 CI 擋住。

[Ch 4](./04-attacker-mental-model.md) 教的是「人怎麼找錯位」，這一章教的是「**機器怎麼幫人把找錯位這件事自動化、規模化**」。兩者是同一套思路的手動版與工程版。

## 先建立直覺

把差分測試框架想成一條工廠產線，而不是一把螺絲起子：

```text
   ┌─ 原料 ─┐   ┌─ 加工 ─┐   ┌──── 品管 ────┐   ┌─ 出貨 ─┐
   測試向量  ─▶  跑多 parser ─▶  分群＋最小化＋聚類  ─▶  報告 / CI 把關
   （手寫+生成）   （oracle 組）   （把千筆收斂成幾條）   （紅/綠）
```

手玩腳本只有中間那一段「跑 parser 比結果」。工程框架把前後都補上：前面是「源源不絕的原料怎麼來」，後面是「品管怎麼把雜訊濾掉、把結論交出去」。本章就是逐段把這條產線搭起來，每一段都給可跑的程式。

> 如果你對「分歧只是候選、不是漏洞」「接受性分歧 vs 結構性分歧」還不熟，先回看 [Ch 3](./03-parser-differential-theory.md) 的「差分測試與 oracle 問題」一節——本章是把那一節的概念全部工程化，沒有那個底，這裡的程式只是在抄。

## 核心概念：怎麼挑 oracle

差分測試的全部前提是：**你手上有兩個以上「應該對同一份輸入給同一個答案」的實作。** 這組實作就是彼此的 oracle。挑 oracle 是整件事最容易被做錯、卻最少人談的一步。三種來源，由強到弱：

- **同語意的多個獨立實作**（最理想）：Python `urllib` 和 Node 的 WHATWG `URL`，都宣稱「解析 URL」，卻遵不同規格——它們就是天然的一對 oracle。XML 的 `libxml2` vs `expat`、JSON 的各語言實作，同理。
- **同一份輸入在系統裡的兩個角色**（最實用）：你的 WAF 用一套 decode、你的 app 用另一套 decode——它們不是「標準實作」，但在**你的系統裡**對同一份 bytes 各做一次解讀，分歧直接對應你的真實攻擊面。這是把差分測試接到自家程式最值錢的用法。
- **同一個實作、對「應該等價」的兩個輸入**（退而求其次）：只有一個 parser 時用變質測試（[Ch 3](./03-parser-differential-theory.md) 進階），oracle 變成「`http://A.COM/` 和 `http://a.com/` 該解出同一個 host」這種關係。

挑 oracle 的鐵律：**兩個實作必須回傳「同一種可比較的詞彙」。** 一個回傳 host 字串、另一個回傳布林「安不安全」，它們永遠「不一樣」，報出來的全是假陽性——這不是分歧，是你把蘋果和橘子放在一起比。本章 [final](./final-project-confusion-differ-engine.md) 的 HTML domain 第一版就踩了這個雷（sanitizer 回 `clean`、parser 回 `inert`），修法是把兩邊都收斂成同一個詞彙（`safe`/`unsafe`）。

## 把 differ 升級成框架：從布林到分群

[Ch 3](./03-parser-differential-theory.md) 的 `differential()` 回傳一個布林（有沒有分歧）。工程框架的第一個升級，是把它變成**分群（partition）**——誰和誰站一隊。這是 [Ch 3](./03-parser-differential-theory.md) 進階講的「分裂線比是否分歧更有訊息」的實作。

```python
# confusion_differ.py — 可重用差分測試框架（節錄：核心三件事）
def run_parsers(payload, parsers):
    """每個 parser 回傳 ('ok', value) 或 ('err', 例外類名)。結果必須可雜湊。"""
    out = {}
    for name, fn in parsers.items():
        try:
            out[name] = ("ok", fn(payload))
        except Exception as e:          # 容錯：一個 parser 爆掉不該讓整個差分停擺
            out[name] = ("err", type(e).__name__)
    return out

def partition(results):
    """把 parser 依『結果是否相同』分群。回傳 list[frozenset[name]]，群數>1=分歧。"""
    groups = {}
    for name, res in results.items():
        groups.setdefault(res, set()).add(name)
    return [frozenset(g) for g in groups.values()]

def split_signature(results):
    """分歧的指紋：只記『哪些 parser 站同一隊』，丟掉具體值。

    同一條根因（例如『所有含 \\ 的 host 都讓 WHATWG 孤立』）給出同一個簽章，
    於是上千筆分歧收斂成寥寥幾個簽章 —— 這是 triage 的關鍵。
    """
    return frozenset(partition(results))
```

`split_signature` 是這一章的靈魂：它把一次差分結果，壓成一個**與具體值無關的「分裂形狀」**。`http://a.com\@b.com/` 和 `http://x.org\@y.org/` 具體值不同，但分裂形狀都是「naive+urllib 一隊、WHATWG 一隊」——同一個簽章。這就是「把上千分歧收斂成幾條規則」能成立的機制。

跑三個 host parser 的真實輸出（urllib、WHATWG、手寫 naive）：

```text
=== (1)+(2) partition / split_signature ===
'http://example.com\\@evil.com/'
   值: {'urllib': 'evil.com', 'whatwg': 'example.com', 'naive': 'evil.com'}
   分群: [{'naive', 'urllib'}, {'whatwg'}] => 群數 2

'http://example.com#@evil.com/'
   值: {'urllib': 'example.com', 'whatwg': 'example.com', 'naive': 'evil.com'}
   分群: [{'urllib', 'whatwg'}, {'naive'}] => 群數 2

'http://safe.example/'
   值: {'urllib': 'safe.example', 'whatwg': 'safe.example', 'naive': 'safe.example'}
   分群: [{'naive', 'urllib', 'whatwg'}] => 群數 1
```

看兩個分歧 payload 的**分裂線不同**：`\` 把 WHATWG 孤立（special-scheme 下 `\`=`/` 只有它有）、`#` 把 naive 孤立（開 fragment 的規則只有手寫版漏掉）。第三個正常 URL 三方同群、不報。分裂線正是攻擊要卡進去的那一刀——知道「誰和誰站一邊」，比只知道「有分歧」能直接得多地指向可利用組態。

## 底層機制：測試向量從哪來

有了 oracle 和分群，產線缺的是源源不絕的原料。三種生成法，疊起來用：

```text
   ① 手寫語料（seed corpus）
      人根據領域知識列的刁鑽輸入：\ @ # 連續斜線、全形、best-fit…
      優點：每一筆都「有意義」；缺點：只覆蓋你想得到的

   ② grammar-based 生成
      按目標格式的文法隨機長：scheme://[歧義token雜湊]/path
      優點：結構永遠合法、能深入 parser；缺點：要寫文法

   ③ mutation（突變）
      對既有輸入做位元組級插入/刪除/替換一個歧義 token
      優點：便宜、會撞到想不到的邊角；缺點：多半無效，要靠差分篩
```

手寫語料是你領域知識的結晶，永遠先寫；grammar 補上「結構合法但你沒想到的組合」；mutation 最便宜，負責撞出連 grammar 都沒長出來的怪東西。[Ch 37](./37-fuzzing-parser-differentials.md) 會把 ② ③ 接上 coverage 回饋變成真正的差分 fuzzer，本章先用固定語料把框架其餘部分搭完。

關鍵心法：**三種來源生出來的向量，全部走同一條產線**（跑 parser → 分群 → 聚類）。生成法只是「原料供應」，產線不變。這讓你能先用小手寫語料把框架調對，再無痛接上大規模生成。

### 手寫語料的設計原則

手寫語料是你領域知識的結晶，值得花心思設計。好的 seed corpus 有三個特徵：

- **每一筆都瞄準一個已知的歧義來源**：不是隨便列正常輸入，而是「`\`（RFC vs WHATWG 的 authority 分隔）」「`#`（fragment 起點）」「連續斜線」「`0x` 開頭（IP 簡寫）」各一筆——每筆都對應 [Ch 3](./03-parser-differential-theory.md) 講過的一條文法分歧。
- **刻意混入「應該不分歧」的對照組**：`http://safe.example/` 這種正常輸入要放進去，作用是驗證「框架不亂報」——如果你的 differ 連正常輸入都喊分歧，表示 oracle 挑錯了（詞彙不可比）。對照組是語料的「陰性對照」。
- **成對設計，測方向性**：同一個技巧放兩個方向——`http://evil\@good/` 和 `http://good\@evil/`——驗證你不只能偵測分歧，還能分辨分歧倒向哪邊（[Ch 3](./03-parser-differential-theory.md) 的方向性）。

這三個特徵直接對應 [final](./final-project-confusion-differ-engine.md) 內建向量的設計：每個 domain 的 `VECTORS` 都是「幾筆瞄準已知分歧 + 至少一筆正常對照」。手寫語料的上限是「你想得到的」，所以它負責把框架調對、把已知分歧釘牢；想不到的那些，交給下一章的 fuzzer。

## 進一步：triage——把千筆分歧收斂成幾條

差分測試真正的工程難點不在「找到分歧」，在「找到太多分歧」。fuzzer 跑一晚撞出上千個「不一樣」，九成是同一條根因的不同長相。triage（分流）靠兩招：**最小化**和**聚類**。

**最小化（delta-debugging）**：把觸發分歧的長輸入，逐步刪到「再刪就不分歧」的最短形。這用的是 Zeller 的經典 `ddmin`：

```python
def ddmin(seq, is_interesting):
    """Zeller 的 ddmin。seq 可切片，is_interesting(sub)->bool。回傳近似最小子序列。"""
    assert is_interesting(seq), "ddmin 的輸入本身必須是 interesting 的"
    n = 2
    while len(seq) >= 2:
        chunk = max(1, len(seq) // n)
        subsets = [seq[i:i + chunk] for i in range(0, len(seq), chunk)]
        reduced = False
        for i in range(len(subsets)):                 # 試「只留某一塊的補集」＝增大粒度
            complement = seq[:i * chunk] + seq[(i + 1) * chunk:]
            if complement and is_interesting(complement):
                seq, n = complement, max(n - 1, 2)
                reduced = True
                break
        if reduced:
            continue
        if n >= len(seq):
            break
        n = min(len(seq), n * 2)
    return seq
```

這裡有一個不做就會踩的坑：**最小化要守住的「不變量」不能只是分裂形狀。** 如果 `is_interesting` 只檢查 `split_signature` 相同，ddmin 會漂移到「同樣形狀、卻是另一條根因」的輸入——例如某個 parser 剛好改成拋例外、也落單成一群，形狀沒變但原因全變了。修法是把「誰報錯」也綁進不變量：

```python
def _invariant(results):
    """最小化要守住的不變量：分裂形狀 + 哪些 parser 報錯。"""
    errs = frozenset(n for n, v in results.items() if v[0] == "err")
    return (split_signature(results), errs)
```

用這個不變量，把一條 62 字元的長 URL 餵給 ddmin 的真實結果：

```text
=== (3) ddmin 最小化 ===
原始: 'http://user:pass@example.com\\AABB@evil.com:8080/a/b/c?q=1#frag' (len 62 )
最小: 'http://\\v' (len 9 )
最小形的值: {'urllib': '\\v', 'whatwg': 'v', 'naive': '\\v'}
```

值得細看：ddmin 把 userinfo、port、path、query、fragment 全刪光，只留 `http://\v`——而且**保留了 `http://`**。為什麼不把 scheme 也縮短？因為 WHATWG「`\`=`/`」的規則只在 special scheme（http/https/ftp…）成立，一旦 scheme 變成別的，分歧就消失、不變量被破壞、ddmin 不敢刪。最小形因此親口告訴你根因：「**special scheme 下的 `\`**」。這比你盯著 62 字元的原始 payload 猜半天清楚得多。

**聚類**：最小化之後，把所有 Finding 依 `split_signature` 分桶，每桶留一個代表。對一組七筆語料跑完整產線的真實輸出：

```text
=== (2)+(4) 一整組語料跑差分、依簽章聚類 ===
語料 7 筆 -> 分歧 5 筆 -> 聚成 2 條根因簽章
  [簽章1] naive+urllib|whatwg
     代表最小形: 'http://\\b'  （本簽章 3 筆分歧）
  [簽章2] naive|urllib+whatwg
     代表最小形: 'p://a#'  （本簽章 2 筆分歧）
```

五筆分歧收斂成兩條根因。再看兩條代表最小形的對比：簽章 1 的 `http://\b` 保留了 `http://`（`\` 規則限 special scheme）；簽章 2 的 `p://a#` 把 scheme 縮成了 `p`（`#` 開 fragment 的規則與 scheme 無關，所以能縮）。**最小形的「縮到哪裡」本身就在報告根因**——這是 triage 省下數量級人力的地方：你看兩行，不是看五筆、更不是看一千筆。

## 進一步：放進 CI

偵測能力要變成常態防線，就得進 CI。核心設計是 **baseline**：把「已經審閱過、確認可接受的分歧」記成一組簽章，CI 只在出現**baseline 沒見過的分裂形狀**時才變紅。

```python
def ci_gate(findings, baseline):
    """baseline 是『已知可接受的分歧簽章』集合。回傳 (exit_code, 新增分歧清單)。"""
    known = set(baseline)
    regressions = [f for f in findings if _sig_key(f.signature) not in known]
    return (1 if regressions else 0), regressions

def _sig_key(sig):                       # 把 signature 轉成穩定字串，方便寫進 baseline 檔
    return "|".join(sorted("+".join(sorted(g)) for g in sig))
```

真實輸出（假設 `\` 那條已入 baseline、`#` 那條是新冒出來的）：

```text
=== (4) CI 把關：只有 baseline 沒見過的分裂形狀才讓 CI 紅 ===
baseline 已收錄 1 條簽章；本次新增（未知）分裂形狀:
   [NEW] 'p://a#'  分裂=naive|urllib+whatwg
   [NEW] 'p://c#'  分裂=naive|urllib+whatwg
CI exit code = 1 (非 0 = 擋下合併)
```

為什麼不是「有任何分歧就紅」？因為真實系統裡分歧常態存在（你可能就是故意用了兩套 parser，而且已經確認那個分歧碰不到信任邊界）。全紅的 CI 會被工程師直接關掉。baseline 的意義是：**把「已知且可接受」釘住，只對「新增的未知分裂形狀」示警**——這才是能長期活在 pipeline 裡的設計，也是 [blue_team_dfir](../blue_team_dfir/README.md) 講偵測規則時反覆強調的「可運營性」。

> 橫向對照：CI 的 baseline 思路和 [advanced_fuzzing](../advanced_fuzzing/README.md) 的 corpus／crash-dedup、以及靜態掃描的 `.semgrepignore`／baseline 檔是同一個工程模式——把「已知可接受」沉澱下來，讓告警只對「新東西」響。[Ch 38](./38-confusion-in-code-audit.md) 會把這套 baseline 思路用到 code audit 規則上。

## 對比與取捨

| 生成測試向量的方式 | 需要什麼 | 強項 | 弱點 |
|---|---|---|---|
| 手寫語料 | 領域知識 | 每筆有意義、好解讀 | 只覆蓋想得到的 |
| grammar-based | 一份文法 | 結構合法、深入 parser | 要寫文法；仍受文法想像力限制 |
| mutation | 一組種子 | 便宜、撞邊角 | 多半無效，靠差分篩 |
| coverage-guided（[Ch 37](./37-fuzzing-parser-differentials.md)） | 可插樁的 parser | 自動往沒走過的路鑽 | 工程成本最高 |

| triage 手段 | 解決什麼 | 代價 |
|---|---|---|
| 最小化（ddmin） | 長 payload 看不出根因 | 每次縮短要重跑 parser（node 用長駐進程攤平成本） |
| 聚類（split_signature） | 千筆分歧看不完 | 需要設計「與值無關的簽章」 |
| CI baseline | 分歧常態存在、全紅沒人理 | 要維護 baseline 檔、人工審新增項 |

讀表重點：**生成負責「撞得夠廣」、triage 負責「看得過來」、CI 負責「不退化」，三者缺一不可。** 只有生成沒有 triage，你會淹死在分歧裡；只有 triage 沒有 CI，這套能力過兩週就沒人跑了。

## 踩雷集錦

1. **錯誤直覺：「oracle 隨便挑兩個實作就行。」** 正確認識：兩個實作必須「同語意、回傳同一種可比較的詞彙」。拿「回 host 字串的」比「回安不安全布林的」，報出來全是假陽性。挑 oracle 比寫比對邏輯難，花時間確認「這兩個東西本來就該給同一個答案」。

2. **錯誤直覺：「最小化只要保住『還有分歧』就好。」** 正確認識：只保「split_signature 相同」會讓 ddmin 漂移到同形狀、不同根因的輸入（某 parser 改拋例外也落單成群）。不變量要綁上「誰報錯」甚至輸出類別，ddmin 才會在同一條根因裡縮短，最小形才可信。

3. **錯誤直覺：「分歧越多代表框架越厲害。」** 正確認識：沒聚類的「上千個分歧」是負資產，不是戰果。真正的產出是「收斂後的幾條根因簽章」。一個好框架的指標是**壓縮比**（千筆→幾條），不是分歧筆數。

4. **錯誤直覺：「CI 設成『有分歧就紅』最安全。」** 正確認識：真實系統分歧常態存在，全紅的 CI 會在第一週被工程師 disable。要用 baseline 只對「新增的未知分裂形狀」示警，才活得下去。可運營性和偵測力同等重要。

5. **效能陷阱：跨 runtime oracle 每次 spawn 進程。** 正確認識：最小化和 fuzzing 會呼叫 parser 成千上萬次。每次 `subprocess.run(["node", ...])` 都 spawn 一個進程，ddmin 一條長 payload 就能卡你好幾秒。用**長駐進程 + 逐行餵**（本章的 `WhatwgHost`）把成本攤平，是讓框架實用的關鍵工程細節。

## 進階：再往深一層

框架還有兩個值得往下走的方向，[final](./final-project-confusion-differ-engine.md) 會用到。

**第一，多 domain 的統一引擎。** 本章的框架只示範了 URL 一個 domain，但 `run_parsers`／`partition`／`split_signature`／`ddmin` 完全不綁定 URL——只要給它一組「同語意的 parser」和一組向量，它就能跑路徑正規化、JSON、HTML sanitizer 任何 domain。把 domain 做成可插拔的註冊表，一個引擎就能同時掃四種歧義——這正是 [final](./final-project-confusion-differ-engine.md) 的架構。框架的價值就在這種「核心不動、domain 隨插」的通用性。

**衡量框架健康的單一指標是「壓縮比」，不是分歧筆數。** 把本章兩組真實數字擺一起看——手寫語料「7 筆 → 2 條簽章」、[Ch 37](./37-fuzzing-parser-differentials.md) 的 fuzzing「6000 筆 → 12 個家族」——會發現真正有價值的產出永遠是右邊那個小數字（根因數），不是左邊撞到多少。所以報告 triage 成效時，該講的是「N 筆分歧收斂成 K 條根因」這個比值，而不是「我們找到 N 個分歧」。壓縮比高（K 遠小於 N）代表你的簽章設計抓對了根因維度、triage 真的省了人力；壓縮比接近 1（幾乎每筆都是獨立一條）則是警訊：要嘛簽章切得太細（把同根因的不同長相誤判成不同根因），要嘛 oracle 挑錯、報的根本是雜訊。把壓縮比當 KPI，你才會持續去優化「簽章抓不抓得準根因」這件真正重要的事，而不是沉迷於分歧總數這個虛榮指標。

**第二，當 oracle 只有兩個時，簽章會失效。** 注意 `split_signature` 在「只有兩個 parser」時只有一種非平凡分裂（A 一隊、B 一隊），毫無鑑別力——所有分歧都同一個簽章。這時 triage 要改用 **δ-diversity**（Nezha 的概念）：不看「誰站一隊」，改看「每個 parser 的輸出落在哪個粗類別」（err / 空 / IP / 一般字串…），用類別元組當桶。這是 [Ch 37](./37-fuzzing-parser-differentials.md) 兩方 fuzzing 的核心，本章先埋一個伏筆：**三方以上用分裂形狀聚類、兩方退回輸出類別聚類**。框架裡 `delta_bucket()` 就是為此準備的。

```python
def delta_bucket(results, classify):
    """δ-diversity（Nezha）：把每個 parser 的輸出降成粗類別，取元組當桶。
    只有兩個 parser 時 split_signature 失去鑑別力，改用這個。"""
    return tuple(classify(*results[n]) for n in sorted(results))
```

> 橫向對照：這套「生成 → 跑 → 最小化 → 聚類 → 回歸」的產線，和 [advanced_fuzzing](../advanced_fuzzing/README.md) 講的 fuzzing pipeline 骨架完全同構，差別只在這裡的「有趣訊號」是**分歧**而非 crash。你在那門課學的 corpus 管理、test-case minimization、crash 去重，可以原封不動搬來做分歧去重——[Ch 37](./37-fuzzing-parser-differentials.md) 會把兩邊正式接起來。

## 動手練習

1. **把框架搬到第三個 parser。** 在 URL oracle 組裡加入一個你手寫的 host 擷取函式（或另一個語言的 URL 實作，用長駐進程接），湊成四方。觀察哪些 payload 讓分裂從 2:2 變 3:1、哪些變 1:1:1:1——分裂越碎，越可能是「每個實作各有一套怪規則」的高危 domain。

2. **故意破壞 ddmin 的不變量。** 把 `_invariant` 改回「只比 `split_signature`」，拿本章那條 62 字元長 payload 重跑 ddmin，看它會不會漂移到一個 WHATWG 報錯的退化最小形。看到漂移，你就真的懂了為什麼不變量要綁「誰報錯」。

3. **設計一個會收斂成一條簽章的語料。** 自己寫十筆都含 `\`、但 host／scheme／path 各不同的 URL，跑聚類，確認它們全部收斂成同一條 `split_signature`。這驗證你理解「簽章與具體值無關」。

4. **建一份 baseline 並測試回歸。** 把目前所有分歧的簽章寫進一個 `baseline.txt`，確認 `ci_gate` 回 0（綠）。然後新增一個觸發**新分裂形狀**的 payload，確認 CI 變紅、且只點名那一筆新的。這是把偵測力變成防線的最後一哩。

5. **攤平 oracle 成本。** 把跨 runtime 的 node oracle 從「每次 `subprocess.run`」改成「長駐進程逐行餵」（參考 `WhatwgHost`），對同一條長 payload 各跑一次 ddmin，計時比較。你會親眼看到為什麼進程管理是框架能否實用的分水嶺。

## 本章重點整理

- 差分測試框架是一條產線：測試向量（手寫+生成）→ 跑多 parser oracle → 最小化+聚類 triage → 報告/CI 把關。手玩腳本只有中間一段。
- 挑 oracle 的鐵律是「同語意、回傳同一種可比較的詞彙」；挑錯 oracle 全是假陽性，這步比寫比對邏輯難。
- 把布林 differ 升級成 `partition`／`split_signature`：分裂形狀與具體值無關，是「把千筆分歧收斂成幾條根因」的機制。
- triage 兩招：ddmin 最小化（不變量要綁「誰報錯」以免漂移，最小形的『縮到哪』會親口報根因）、split_signature 聚類。框架好壞看壓縮比，不看分歧筆數。
- CI 用 baseline 只對「新增的未知分裂形狀」示警，才有可運營性；全紅的 CI 會被關掉。
- 跨 runtime oracle 要用長駐進程攤平 spawn 成本；框架核心不綁 domain，為 [final](./final-project-confusion-differ-engine.md) 的多 domain 引擎鋪路。
- 只有兩個 parser 時 split_signature 失去鑑別力，triage 改用 δ-diversity（輸出類別元組）——[Ch 37](./37-fuzzing-parser-differentials.md) 的核心。

## 自我檢核

- [ ] 能說出差分測試框架比手玩腳本多出的四段（挑 oracle、生向量、triage、CI），並解釋各自解決什麼。
- [ ] 能講清楚「挑 oracle 的鐵律」，並舉一個「詞彙不可比」導致假陽性的例子。
- [ ] 能不看講義寫出 `partition` 與 `split_signature`，並解釋為什麼簽章要與具體值無關。
- [ ] 能解釋 ddmin 的不變量為什麼不能只是 split_signature，以及綁「誰報錯」怎麼防漂移。
- [ ] 能看著一個最小形（如 `http://\b` vs `p://a#`）說出它報的是哪條根因。
- [ ] 能解釋 CI 為什麼用 baseline 而非「有分歧就紅」，並說出 baseline 的可運營性意義。
- [ ] 知道只有兩個 parser 時要改用 δ-diversity，並說得出理由。

## 延伸閱讀

### 論文

- **[Simplifying and Isolating Failure-Inducing Input](https://www.st.cs.uni-saarland.de/papers/tse2002/)** — Andreas Zeller、Ralf Hildebrand（IEEE TSE，2002）
  - **核心貢獻**：ddmin 的原始論文，形式化「逐步刪到不能再刪」的 delta-debugging 演算法。
  - **讀哪裡**：第 3–4 節（ddmin 的定義與例子）；收斂性證明可選讀。
  - **和本章的關聯**：本章 `ddmin` 就是這篇的直接實作；它解釋了「增大粒度」那段 for 迴圈在做什麼。
  - **前提知識**：本章讀完即可。

- **[NEZHA: Efficient Domain-Independent Differential Testing](https://www.ieee-security.org/TC/SP2017/papers/555.pdf)** — Petsios 等（IEEE S&P，2017）
  - **核心貢獻**：提出 δ-diversity，把「輸出行為的差異」當 fuzzing 導引訊號，兩方差分 triage 的學術基礎。
  - **讀哪裡**：Section 2–3（δ-diversity 的定義）；本章進階「兩方退回輸出類別聚類」就是它。
  - **和本章的關聯**：補上「只有兩個 parser 時怎麼 triage」這條本章只埋伏筆的線；[Ch 37](./37-fuzzing-parser-differentials.md) 的骨架。
  - **前提知識**：本章 + 基本 fuzzing 概念。

### 部落格 / 工程文章

- **[The Science of Fuzzing（AFL++ 文件的 triage 章節）](https://aflplus.plus/docs/)**
  - **這篇說什麼**：從工程角度講 crash 去重、最小化、corpus 管理——把這些字眼換成「分歧去重」就是本章 triage。
  - **讀哪裡**：minimization 與 crash dedup 兩節。
  - **為什麼值得讀**：讓你看到本章的 triage 不是 confusion 專屬，是所有大規模測試共享的工程。

### 官方文件 / 工具

- **[Semgrep CI baseline（官方文件）](https://semgrep.dev/docs/)**
  - **讀哪裡**：baseline scanning 一節——它用「只對新增 finding 示警」的設計，和本章 `ci_gate` 的 baseline 思路一模一樣。
  - **和本章的關聯**：本章 CI 把關的可運營性論點，在這裡有工業級的印證；[Ch 38](./38-confusion-in-code-audit.md) 會實際用到 Semgrep。
  - **前提知識**：無。

### 書籍

- **《The Fuzzing Book》** — Zeller、Gopinath、Böhme、Soremekon（線上免費）
  - **這本書的定位**：把「生成測試向量 → 最小化 → 覆蓋導引」從零講到進階，本章產線的教科書版。
  - **讀哪幾章**：Reducing Failure-Inducing Inputs（ddmin）、Grammar Fuzzing 與本章最相關；Mutation-Based Fuzzing 接 [Ch 37](./37-fuzzing-parser-differentials.md)。

框架搭起來了，但它的原料還是人手寫的。下一章我們把生成那一段換上引擎——用 grammar + mutation + coverage 的精神，讓機器自己去撞出我們想不到的分歧，並把撞到的東西沉澱成回歸測試。

→ [Ch 37 用 fuzzing 找 parser differential](./37-fuzzing-parser-differentials.md)

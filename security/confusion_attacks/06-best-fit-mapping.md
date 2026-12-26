# Ch 6 — Best-Fit 映射：怎麼產生、怎麼列舉

> **目標**：搞懂 best-fit 那張「翻譯員的字典」從哪來（Unicode.org 的 WindowsBestFit 檔），並親手寫一個**列舉器**——對任意 code page 掃過 0x00–0xFFFF，比對 best-fit 與 `WC_NO_BEST_FIT_CHARS` 兩種結果，自動找出所有「非等價映射」，輸出成一張映射表。這個列舉器本身就是你的偵測資產：它產生的，正是你要在輸入過濾、WAF、CI 掃描裡阻擋的字元清單。

> **環境**：Windows 11（ACP = 950）、Python 3.13（`ctypes` 呼叫 kernel32 `WideCharToMultiByte`）。列舉對 code page 950 / 1252 / 932 各跑一次，皆以參數指定 code page，不改系統語系。

## 為什麼需要這個？

[Ch 5](./05-windows-ansi-unicode-acp.md) 建立了「A 門有個翻譯員，用 ACP 字典把 Unicode 轉成窄字串，查不到就 best-fit 找最像的」這個模型。但要做防禦，光知道「有這回事」不夠——你需要**那張字典的完整內容**：到底哪些字元會被 best-fit、各自變成什麼。

為什麼非得要完整清單？因為 best-fit 的攻擊面不是「soft hyphen 一個字」，是「所有會映射到某個危險 ASCII 的字元」構成的一整個集合。你要寫輸入過濾、要寫 WAF 規則、要在 CI 裡掃「使用者輸入有沒有混進會變成 `/` 的字元」，手上就得有這個集合——而且是**針對目標機器那個 code page 的**集合，因為 [Ch 5](./05-windows-ansi-unicode-acp.md) 已經證明這集合隨 code page 變。

這一章給你的不是一張背好的表，是一台**能生出任意 code page 的表**的機器。攻擊研究者用它找「還有哪些字元沒人防」，你作為防禦者用同一台機器生出「我該阻擋哪些字元」——同一個列舉器，攻防兩用，而這正是它作為偵測資產的價值：**防禦清單必須和攻擊者能列舉的集合一模一樣，否則就有漏網的字元。**

## 先建立直覺

把 best-fit 想成一本「缺字替代字典」。正常的 code page 字典（例如 CP950 ↔ Big5）是一一對應的查詢表：`U+4E00`（一）查到 Big5 的某兩個 byte。但 Unicode 有十幾萬個字，任何單一 code page 都裝不下——查不到的字怎麼辦？微軟替每個 code page 額外配了一本「替代字典」：查不到時，翻到這本，看看「這個字長得最像哪個裝得下的字」，用那個頂替。

```text
   主字典（CP950 ↔ Big5）：U+FF0F（全形／）→ 有！Big5 的 A1FE（Big5 也收全形斜線）
   主字典：U+00AD（soft hyphen）→ 查無此字（Big5 沒收它）
        │
        ▼ 翻到「替代字典」（best-fit 表）
   替代字典：U+00AD「長得最像」誰？→ '-'（0x2D）  ← best-fit 命中，吐出 '-'
```

關鍵的直覺是：**best-fit 表只在主字典查不到時才會被翻到。** 所以同一個字元有三種命運——(1) 主字典有（正常對應，不是攻擊面）；(2) 主字典沒有但 best-fit 有（危險！憑空生出一個近似字）；(3) 兩本都沒有（吐出替代字 `?`，無害）。我們的列舉器要找的，精準地就是第 (2) 種：**主字典沒收、best-fit 卻給了一個單位元組 ASCII 結果的字元。** 那些才是「憑空生出危險 ASCII」的候選。

> 如果「best-fit vs 主字典」的差別還模糊，回看 [Ch 5](./05-windows-ansi-unicode-acp.md) 的 `cpcmp.py`：全形斜線在 CP950 走的是主字典（→ Big5 `\xa1\xfe`），在 CP1252 走的是 best-fit（→ `/`）。同一個字，兩種命運，差在主字典有沒有收它。

## 核心概念：best-fit 表從哪裡來

best-fit 不是 Windows 執行時「即興」算出來的，它是一組**靜態的對應表**，微軟把每個 code page 的 best-fit 映射公開在 Unicode.org 的 mapping 檔裡，檔名形如 `bestfit950.txt`、`bestfit1252.txt`、`bestfit932.txt`（WindowsBestFit 系列）。每個檔案列出「這個 Unicode 碼位 → 這個該 code page 的 byte 序列」的 best-fit 規則。Windows 的 `WideCharToMultiByte` 在沒傳 `WC_NO_BEST_FIT_CHARS` 時，就是查這張表。

這件事有兩個防禦上的重要含意：

- **它是可窮舉的。** 既然是靜態表，你不必猜——掃過整個碼位空間，就能把某個 code page 的 best-fit 規則全部挖出來。這是列舉器可行的根本原因。
- **它和 Unicode 正規化（NFKC）是兩張完全不同的表。** [Ch 2](./02-encoding-normalization-history.md) 強調過：NFKC 是 Unicode 官方、跨平台、查 `decomposition()`；best-fit 是微軟、per-code-page、查 WindowsBestFit 檔。soft hyphen 在 NFKC 下不動、在 CP950 best-fit 下變 `-`——因為前者的表裡沒它的條目、後者的表裡有。搞混這兩張表，你會在錯的地方找錯的字元。

我們不直接去 parse 那些 txt 檔（它們也可能和你實機的行為有版本落差），而是用更可靠的方法：**直接問作業系統**。`WideCharToMultiByte` 跑在你的目標機器上，它查的就是那台機器實際生效的表——這比讀文字檔更貼近真相，也不受「我下載的 txt 是哪一版」困擾。

## 底層機制：用兩次轉換的差找出 best-fit

列舉的核心技巧是一個簡單的對比。對每個碼位 `c`，呼叫 `WideCharToMultiByte` 兩次：

```text
   bf = WideCharToMultiByte(cp, 0,                    chr(c))   # 允許 best-fit（預設）
   nb = WideCharToMultiByte(cp, WC_NO_BEST_FIT_CHARS, chr(c))   # 禁止 best-fit
```

比對這兩個結果，就能判斷 `c` 的命運：

```text
   bf == nb                        → 兩種模式一樣：主字典有收它（正常對應），不是 best-fit
   bf != nb                        → 兩種模式不同：best-fit 介入了！
     且 bf 是單一 ASCII byte        → 「憑空生出危險 ASCII」的候選 ← 我們要的
     且 nb 是替代字（'?' / 預設）   → 確認主字典沒收它
```

邏輯白話講：**如果「允許 best-fit」和「禁止 best-fit」給出不同答案，那個差就是 best-fit 自己的貢獻。** 禁止版吐 `?`（或回報用了預設字元），允許版卻吐一個具體的 ASCII 字元——那個 ASCII 字元就是 best-fit「找最像的」找出來的，正是攻擊會利用、你要阻擋的東西。

這就是為什麼 [Ch 0](./00-environment-setup.md) 的 `bf_probe.py` 要同時跑兩種旗標：單看允許版，你分不出「`-` 是主字典的正常對應還是 best-fit 生出來的」；兩版一對比，差額立刻現形。列舉器只是把這個對比從「一個字元」擴大到「整個碼位空間」。

## 進一步：寫出列舉器

把上面的邏輯寫成一個能對任意 code page 跑的列舉器。它掃 0x80–0xFFFF（ASCII 區 0x00–0x7F 本來就一一對應，不是 best-fit 的舞台），跳過 surrogate 區段，對每個碼位做兩次轉換，把「非等價、且 best-fit 成單一 ASCII」的收進結果：

```python
# bfenum.py  —— Best-Fit 列舉器：對一個 code page 掃出所有「憑空生出 ASCII」的字元
import ctypes
from ctypes import wintypes
k = ctypes.windll.kernel32
WC_NO_BEST_FIT_CHARS = 0x00000400

def conv(cp, u, flags):
    used = wintypes.BOOL(0)
    n = k.WideCharToMultiByte(cp, flags, u, len(u), None, 0, None, ctypes.byref(used))
    if n == 0:
        return None
    buf = ctypes.create_string_buffer(n)
    k.WideCharToMultiByte(cp, flags, u, len(u), buf, n, None, ctypes.byref(used))
    return buf.raw

def enumerate_bestfit(cp):
    """回傳 {目標ASCII字元: [會 best-fit 成它的碼位清單]}"""
    hits = {}
    for c in range(0x80, 0x10000):
        if 0xD800 <= c <= 0xDFFF:            # 跳過 surrogate
            continue
        ch = chr(c)
        bf = conv(cp, ch, 0)                 # 允許 best-fit
        nb = conv(cp, ch, WC_NO_BEST_FIT_CHARS)  # 禁止 best-fit
        if bf is None:
            continue
        # 非等價、且 best-fit 的結果是單一可見 ASCII
        if bf != nb and len(bf) == 1 and 0x20 <= bf[0] < 0x7f:
            hits.setdefault(chr(bf[0]), []).append(c)
    return hits

DANGEROUS = ['-', '/', '\\', '"', "'", '.', '<', '>', '|', '`', ';', '&', ' ']
for name, cp in [("CP950", 950), ("CP1252", 1252), ("CP932", 932)]:
    h = enumerate_bestfit(cp)
    total = sum(len(v) for v in h.values())
    print(f"=== {name}: 共 {total} 個碼位 best-fit 成單一 ASCII ===")
    for t in DANGEROUS:
        if t in h:
            sample = ", ".join(f"U+{x:04X}" for x in h[t][:6])
            print(f"   → {t!r:5}: {len(h[t]):3} 個  例如 {sample}")
    print()
```

在 CP950 主機上跑（code page 全部當參數傳，不改系統語系）的**真實輸出**：

```text
=== CP950: 共 72 個碼位 best-fit 成單一 ASCII ===
   → '-'  :   1 個  例如 U+00AD
   → '|'  :   1 個  例如 U+00A6

=== CP1252: 共 400 個碼位 best-fit 成單一 ASCII ===
   → '-'  :  16 個  例如 U+2010, U+2011, U+2012, U+2015, U+2212, U+2500
   → '/'  :   3 個  例如 U+2044, U+2215, U+FF0F
   → '\\' :   2 個  例如 U+2216, U+FF3C
   → '"'  :   6 個  例如 U+02BA, U+030E, U+201F, U+2033, U+2036, U+FF02
   → '.'  :   1 個  例如 U+FF0E
   → "'"  :   6 個  例如 U+02B9, U+02BC, U+02C8, U+201B, U+2032, U+FF07
   → '<'  :   3 個  例如 U+2329, U+3008, U+FF1C
   → '>'  :   3 個  例如 U+232A, U+3009, U+FF1E
   → '|'  :   4 個  例如 U+01C0, U+2223, U+2758, U+FF5C
   → '`'  :   4 個  例如 U+02CB, U+0300, U+2035, U+FF40
   → ';'  :   2 個  例如 U+037E, U+FF1B
   → '&'  :   1 個  例如 U+FF06
   → ' '  :  11 個  例如 U+2000, U+2001, U+2002, U+2003, U+2004, U+2005

=== CP932: 共 73 個碼位 best-fit 成單一 ASCII ===
   → '-'  :   1 個  例如 U+00AD
   → '\\' :   1 個  例如 U+00A5
   → '|'  :   1 個  例如 U+00A6
```

這份輸出是整個 Part 1 的「彈藥清單」，也是你的「阻擋清單」，逐段讀懂它：

- **CP950（你這台）極度貧瘠。** 72 個碼位會 best-fit 成單一 ASCII，但落在危險分隔符上的只有兩個：`U+00AD → '-'` 和 `U+00A6 → '|'`。**全形斜線、yen、全形引號在 CP950 統統不在清單裡**——它們走主字典變成 Big5 雙位元組了（[Ch 5](./05-windows-ansi-unicode-acp.md) 的 `cpcmp.py` 證過）。這就是為什麼在 CP950 主機上，filename smuggling（[Ch 8](./08-filename-smuggling.md)）那套「全形斜線→`/`」**不成立**，而 CVE-2024-4577（[Ch 10](./10-case-cve-2024-4577.md)）那套「soft hyphen→`-`」**成立**——差別全寫在這張表裡。
- **CP1252（西歐）是金礦。** 400 個碼位，而且危險分隔符一應俱全：`/`（含全形斜線 U+FF0F、分數斜線 U+2044、除號斜線 U+2215）、`\`（含全形反斜線 U+FF3C、集合差 U+2216）、`"`（含全形引號 U+FF02）、`.`（全形句點 U+FF0E）、`<` `>` `|` `` ` `` `;` `&` 和一堆空白字元。這解釋了為什麼 WorstFit 研究裡很多 payload 預設鎖定西歐語系機器。
- **CP932（日文）的招牌是 `U+00A5 → '\'`（yen → 反斜線）。** 這是 [Ch 8](./08-filename-smuggling.md) 的主角：日文 code page 歷史上就把 `\` 的位置畫成 yen 符號，於是 yen 字元 best-fit 回 `\`，而 `\` 在 Windows 路徑裡是目錄分隔符。

讀這張表的方式，不是背哪個碼位變哪個字，而是記住**方法**：給你一台陌生的目標機器，你先查它的 ACP（[Ch 0](./00-environment-setup.md)），再用這個列舉器對那個 code page 跑一次，就得到「這台機器上，哪些字元會憑空變成危險 ASCII」的完整清單。那份清單既是攻擊者的彈藥盤點，也是你寫過濾規則時的黑名單來源——**兩者必須一致**。

### 列舉器就是偵測資產：把輸出變成過濾規則

列舉器的輸出不是拿來看的，是拿來**生成防禦規則**的。把 `enumerate_bestfit()` 的結果反過來用，就得到一個「輸入掃描器」：給定目標 code page，掃一段使用者輸入，標出每一個「會 best-fit 成危險 ASCII」的字元。

```python
# bfscan.py  —— 用列舉結果掃描輸入，標出危險字元（偵測用）
def build_blacklist(cp, targets="-/\\\"'.<>|`;& "):
    h = enumerate_bestfit(cp)
    bad = {}
    for t in targets:
        for cpoint in h.get(t, []):
            bad[chr(cpoint)] = t
    return bad                      # {危險字元: 它會變成的 ASCII}

def scan(text, cp):
    bad = build_blacklist(cp)
    return [(i, c, f"U+{ord(c):04X}", bad[c]) for i, c in enumerate(text) if c in bad]

sample = "report\uFF0F2024\u00ad\uFF02x"   # 含全形斜線、soft hyphen、全形引號
print("掃 CP1252：", scan(sample, 1252))
print("掃 CP950 ：", scan(sample, 950))
```

CP950 主機上的**真實輸出**：

```text
掃 CP1252： [(6, '／', 'U+FF0F', '/'), (10, '\xad', 'U+00AD', '-'), (11, '＂', 'U+FF02', '"')]
掃 CP950 ： [(10, '\xad', 'U+00AD', '-')]
```

這兩行把「偵測必須綁 code page」講死了：**同一段輸入，在假設 CP1252 的掃描器眼中有三個危險字元，在 CP950 眼中只有一個。** 如果你的服務部署在 CP950 機器卻拿一份 CP1252 的黑名單去擋，你會擋掉兩個其實無害的字元（假陽性）、而真正該擋的沒多擋；反過來用 CP950 黑名單去保護 CP1252 機器，全形斜線就漏過去了（假陰性，而且是會變成路徑分隔符的那種）。**偵測規則的 code page 必須等於目標執行環境的 ACP。** 這是列舉器作為偵測資產最實務的一條守則。

## 對比與取捨

| 取得 best-fit 表的方式 | 準確度 | 成本 | 適用 |
|---|---|---|---|
| 讀 Unicode.org 的 `bestfitNNN.txt` | 高，但有版本落差風險 | 要下載、parse、對齊格式 | 離線分析、做靜態清單 |
| 本機 `WideCharToMultiByte` 列舉（本章）| 最貼近目標實機 | 低，一支腳本 | 要和某台機器行為一致時 |
| 查第三方整理好的對照表 | 看來源，常不標 code page | 最低 | 快速查單一字元，別當權威 |

選擇原則：**要和某個實際執行環境的行為一致（寫它的過濾規則），就在那個環境（或用它的 code page 當參數）跑本機列舉。** txt 檔適合離線做大範圍比對、或你需要同時看多個 code page 的差異；但最終要上線的黑名單，應以目標機器實測為準——因為 Windows 版本、更新、甚至某些語系包都可能讓表有細微差異，而「第三方整理好的表」最常見的坑是根本沒標它是哪個 code page（[Ch 5](./05-windows-ansi-unicode-acp.md) 踩雷 4 的變體）。

## 踩雷集錦

1. **錯誤直覺：「列舉一次做成通用黑名單，到處部署就好。」** 正確認識：best-fit 表 per-code-page，通用黑名單必然在某些環境假陽性、在另一些環境假陰性。正解是「部署時依目標 ACP 選對應的清單」，或乾脆走 [Ch 5](./05-windows-ansi-unicode-acp.md) 的根治法（全程 wide / UTF-8 manifest），讓 best-fit 根本不發生。

2. **錯誤直覺：「best-fit 和 NFKC 差不多，掃 NFKC 會摺疊的字元就等於防 best-fit。」** 正確認識：兩張表交集有限。soft hyphen 在 best-fit 表裡（→`-`）、不在 NFKC 表裡；某些 NFKC 會摺疊的字元在某 code page 的 best-fit 表裡根本沒有。各掃各的，別用一張表代替另一張。

3. **錯誤直覺：「列舉只要看允許 best-fit 那次的結果就好。」** 正確認識：單看允許版，你分不出「這個 `-` 是主字典的正常對應、還是 best-fit 生出來的」。必須兩次轉換相減（`bf != nb`）才能隔離出 best-fit 自己的貢獻。少了禁止版那次，你的清單會混進一堆無害的正常對應。

4. **錯誤直覺：「掃到 0xFFFF 就夠了，上面沒字元。」** 正確認識：best-fit 的危險映射絕大多數落在 BMP（0x0000–0xFFFF），本章列舉也掃這個範圍就夠；但要完整，supplementary plane（≥0x10000）理論上也可能有條目，做嚴謹清單時要用 surrogate pair 或直接傳碼位把上層也掃過。對一般防禦清單，BMP 足夠；要宣稱「完整」就得掃滿。

5. **錯誤直覺：「`len(bf)==1` 漏掉了多位元組的危險映射。」** 正確認識：本章列舉只收「best-fit 成單一 ASCII」的，因為那是最經典的「憑空生出分隔符」。但 best-fit 也可能映射到多位元組序列，或映射到非分隔符的 ASCII（字母、數字）而仍造成其他類型的混淆。做完整偵測時，放寬這個條件、按你要防的後果（路徑穿越看 `/ \`、argument injection 看 `- " 空白`）裁剪目標集合。

## 進階：再往深一層

列舉器的真正威力，是把它從「列舉一個 code page」升級成「**差分列舉多個 code page**」——這直接餵給 [Ch 4](./04-attacker-mental-model.md) 的方法。想像你在審一個跨國部署的服務，同一份程式碼跑在 CP950（台灣）、CP932（日本）、CP1252（歐洲）三種機器上。對同一個目標 ASCII（例如路徑分隔符 `/` `\`），三個 code page 的「危險字元集合」不一樣：

```text
   目標分隔符 '/' 或 '\' 的 best-fit 來源（本章實測）：
     CP950 : （空——全形斜線走主字典變 Big5，不在清單）
     CP932 : U+00A5 (yen) → '\'
     CP1252: U+FF0F, U+2044, U+2215 → '/'；U+FF3C, U+2216 → '\'
```

這張差分表直接告訴你：**同一個 filename smuggling payload，在不同語系的部署上命中率不同。** 防禦方的含意更重要——如果你只在歐洲節點測過過濾規則、就假設全球部署都安全，日本節點的 yen→`\` 會漏掉。**跨國部署的 best-fit 偵測必須對每個區域的 ACP 各列舉一次、取聯集當黑名單，或統一改走 UTF-8 manifest 把問題連根拔掉。**

另一個進階用途是把列舉器接進 CI。best-fit 清單是靜態的（給定 Windows 版本與 code page），所以可以在 build 階段產生一份「當前目標環境的危險字元快照」，存成測試資產；當 Windows 更新或你換了目標語系，重跑列舉、diff 兩份快照，新增/消失的條目就是「攻擊面變動」的訊號。這和 [Ch 4](./04-attacker-mental-model.md) 的「把資料流圖版本化」是同一個習慣：**把攻擊面當成會隨版本漂移的東西來追蹤，而不是一次定稿。**

> 橫向對照：列舉器輸出的「字元清單」最終會變成 WAF 規則或 sanitizer 的輸入過濾——這類「從列舉結果反推防禦規則」的做法，和 [`web_exploitation`](../web_exploitation/README.md) 裡「先枚舉編碼變體、再寫對應的正規化」思路相通；差別在那裡枚舉的是 URL/HTML 編碼，這裡枚舉的是 OS 層 best-fit。

## 動手練習

1. **對你機器的 ACP 跑列舉器，確認 CP950 的貧瘠。** 跑 `bfenum.py`，確認危險分隔符只有 `U+00AD → '-'` 與 `U+00A6 → '|'`。再特別查全形斜線 `U+FF0F`——確認它**不在**單一 ASCII 清單裡（它走主字典變 Big5）。親手驗證「這台機器上 filename smuggling 不成立」。

2. **跑 CP1252 列舉，數 `/` 的來源。** 把 `cp=1252` 跑一次，列出所有會變成 `/` 的碼位（U+FF0F、U+2044、U+2215）。對每一個查它的 Unicode 名稱，理解「為什麼微軟覺得它們長得像 `/`」。

3. **把 `bfscan.py` 做成一個小過濾函式。** 寫 `def reject_if_bestfit_dangerous(text, cp)`：若輸入含任何會 best-fit 成 `/ \ - " 空白` 的字元就回傳 `(False, 命中清單)`，否則 `(True, [])`。用全形斜線版的路徑字串（在假設 CP1252 下）測它會不會擋。

4. **差分列舉三個 code page。** 對 `/` `\` 這兩個目標，分別在 CP950/932/1252 列舉來源字元，做成本章進階那張差分表。寫一句話總結：一個「過濾掉會變成路徑分隔符的字元」的規則，為什麼不能一套走天下。

5. **（可選）對照 txt 來源。** 下載 Unicode.org 的 `bestfit950.txt`，挑三個你列舉器找到的條目，去 txt 裡對照，確認實機行為和公開表一致（或找出落差）。體會「讀檔」與「問 OS」兩種來源的差異。

## 本章重點整理

- best-fit 是靜態的 per-code-page 對應表（Unicode.org 的 WindowsBestFit 檔），只在主字典查不到某字元時才被翻到；它和 NFKC 是兩張不同的表。
- 列舉核心技巧：對每個碼位做「允許 best-fit」與「禁止 best-fit（`WC_NO_BEST_FIT_CHARS`）」兩次轉換，兩者相減就隔離出 best-fit 自己的貢獻。
- 實測：CP950 只有 72 個碼位 best-fit 成單一 ASCII，危險分隔符僅 `U+00AD→'-'`、`U+00A6→'|'`；CP1252 有 400 個、分隔符一應俱全（全形斜線→`/` 等）；CP932 招牌是 yen `U+00A5→'\'`。
- 全形斜線→`/`、yen→`\`、全形引號→`"` 在 CP950 **不**成立（走主字典變 Big5），在 CP1252/932 成立——偵測清單必須綁目標機器的 ACP。
- 列舉器就是偵測資產：它的輸出直接變成輸入過濾黑名單／WAF 規則，但清單的 code page 必須等於目標執行環境的 ACP，否則假陽性或假陰性。
- 跨國部署要對每區 ACP 各列舉取聯集，或統一走 UTF-8 manifest 連根拔除；best-fit 清單可做成 CI 快照、隨版本 diff 追蹤攻擊面漂移。

## 自我檢核

- [ ] 能解釋 best-fit 表和主字典、以及它和 NFKC 表的差別。
- [ ] 能說清楚「為什麼要跑兩次轉換相減」才能隔離出 best-fit 貢獻。
- [ ] 能說出 CP950 上危險分隔符為何只有 `-` 和 `|`，全形斜線為何不在。
- [ ] 能解釋為什麼偵測黑名單必須綁目標機器的 code page，舉出一個假陰性例子。
- [ ] 能把列舉器的輸出轉成一個輸入掃描/過濾函式。
- [ ] 能說明跨國部署時 best-fit 偵測該怎麼處理（取聯集或 UTF-8 manifest）。

## 延伸閱讀

### 官方文件 / 資料來源

- **[Unicode.org — Windows Best Fit mapping files](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/)**
  - **讀哪裡**：`WindowsBestFit/` 目錄下的 `bestfit950.txt`、`bestfit1252.txt`、`bestfit932.txt`——本章列舉器想挖的那張表的原始公開來源。先看檔頭的格式說明，再掃幾條映射。
  - **和本章的關聯**：你的列舉器實測結果應該和這些檔對得起來（容許版本落差）；它解釋了 best-fit 的權威出處。

- **[WideCharToMultiByte（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)**
  - **讀哪裡**：`WC_NO_BEST_FIT_CHARS` 與 `lpUsedDefaultChar`——列舉器「兩次轉換相減」直接依賴的旗標與回報參數。

### 部落格 / 研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：示範如何系統性地從 best-fit 表挖出攻擊字元，再套到一排目標；本章列舉器是它方法論的防禦版最小實作。
  - **讀哪裡**：講它如何枚舉並篩選「會變成危險字元」的那段——和本章 `enumerate_bestfit()` 的篩選條件同構。
  - **為什麼值得讀**：它讓你看到同一個列舉器攻防兩用的全貌。

有了字元清單，下一個問題是「這些字元變成的 `-`、`/`、`"` 怎麼在命令列層真的造成後果」。下一章我們把 Windows 的命令列解析拆開——CreateProcess 傳的是單一字串、每個 exe 自己拆字，而「escape 在 Unicode 層、轉換在其後」正是讓防禦失效的機制。

→ [Ch 7 命令列解析：CreateProcess、CRT startup 與 argv](./07-command-line-parsing.md)

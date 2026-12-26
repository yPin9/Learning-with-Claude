# Ch 8 — Filename smuggling：全形斜線與 yen／won

> **目標**：搞懂 best-fit 把某些字元變成路徑分隔符（`/`、`\`）的**機制**，以及它一旦跨過信任邊界後的影響等級（路徑穿越，概念層）；用 [Ch 6](./06-best-fit-mapping.md) 的列舉器把「哪些字元在某 code page 會變成分隔符」這個偵測樣態掃出來。本機 CP950 這招**不成立**，用 CP932/CP1252 的映射佐證並標未實測。收在：偵測（輸入掃描、檔名白名單）與修補（轉換後再驗證、UTF-8 manifest）。

> **環境**：Windows 11（ACP = 950）、Python 3.13（`ctypes` 呼叫 kernel32）。本機 CP950 的分隔符映射佐證，用 `WideCharToMultiByte(932/1252, …)` 跑出，不改系統語系。

## 為什麼需要這個？

[Ch 5](./05-windows-ansi-unicode-acp.md) 到 [Ch 7](./07-command-line-parsing.md) 建好了全部零件：A 門會 best-fit（Ch 5）、哪些字元會變成什麼可以列舉（Ch 6）、命令列與路徑最終由 Windows 用 `/` `\` 當分隔符解析（Ch 7 的拆字、檔案 API 的路徑解析）。這一章把零件組起來，看一個具體後果類型：**當 best-fit 生出的那個 ASCII 字元剛好是路徑分隔符，一個「看起來不含分隔符、通過了檔名檢查」的輸入，會在轉換之後變成帶 `/` 或 `\` 的路徑。**

為什麼這值得單獨一章？因為路徑分隔符是檔案系統信任邊界的核心。幾乎每個「接受使用者給的檔名、再去開那個檔」的功能，都會做一道「檔名不准含 `/` `\`、不准含 `..`」的檢查來防路徑穿越（path traversal）。這道檢查看的是**轉換前**的字串——如果那時分隔符還藏在一個全形字元或 yen 符號裡，檢查看不出來、放行；等到真正組路徑、開檔時，best-fit 已經把它變成真正的分隔符了。這是 [Ch 1](./01-confusion-overview.md) 公式「驗證卡在轉換之前」在檔案系統上的化身。

本課是防禦取向，所以這一章的定位很明確：我們要讓你看懂**機制**（為什麼某字元會變分隔符）、認得**偵測樣態**（哪些字元該掃、該擋），並在每個展示後立刻給對應的偵測與修補。我們**不**寫「讀取他人檔案」的操作步驟——影響等級用概念層一句話帶過，重點全放在「怎麼在輸入掃描和檔名白名單裡攔下它」。

## 先建立直覺

把檔名檢查想成機場安檢，分隔符 `/` `\` 是「違禁品」：

```text
   安檢員（檔名檢查）只認得「金屬刀子」形狀的違禁品（ASCII 的 / 和 \）
        │
   旅客（輸入）帶的是一把「陶瓷刀」（全形斜線 ／ 或 yen 符號 ¥）
        │  安檢員看了：這不是金屬刀，形狀也不像，放行
        ▼
   登機後（best-fit 轉換）：陶瓷刀遇到某種環境（特定 code page）
        │  「變成」了金屬刀 —— 它本來就是刀，只是安檢器材認不出材質
        ▼
   機上（檔案 API 組路徑）：現在手上是一把真刀（真正的 / 或 \）
```

直覺的要點有兩個。第一，**安檢員的「違禁品清單」是按 ASCII 寫的，但真正生效的分隔符是轉換之後的**——清單和現場脫節。第二，**「陶瓷刀會不會變金屬刀」取決於環境（code page）**：同一把全形斜線，在 CP1252 的環境會變成真 `/`，在你的 CP950 環境卻變成一個 Big5 雙位元組字（根本不是刀，安檢放行也沒事）。所以這招的成敗完全綁 code page——這點我們會用實測講死。

> 如果「驗證看到的值 ≠ 執行生效的值」這個骨架還不熟，回看 [Ch 1](./01-confusion-overview.md) 把 soft hyphen 案例逐項對號入座那段——filename smuggling 是同一個骨架，只是生效的字元從 `-` 換成 `/` `\`。

## 核心概念：哪些字元會變成分隔符

路徑分隔符在 Windows 有兩個：`/`（正斜線，多數 API 也接受）和 `\`（反斜線，原生分隔符）。用 [Ch 6](./06-best-fit-mapping.md) 的列舉器，針對這兩個目標，掃出各 code page 下「會 best-fit 成它們」的來源字元——這張表就是 filename smuggling 的偵測樣態：

```python
# sepenum.py  —— 列舉會 best-fit 成路徑分隔符的字元（偵測樣態）
import ctypes
from ctypes import wintypes
k = ctypes.windll.kernel32
WC_NO_BEST_FIT_CHARS = 0x00000400
def conv(cp, u, flags):
    n = k.WideCharToMultiByte(cp, flags, u, len(u), None, 0, None, None)
    if n == 0: return None
    b = ctypes.create_string_buffer(n); k.WideCharToMultiByte(cp, flags, u, len(u), b, n, None, None)
    return b.raw
def sources_for(cp, targets="/\\"):
    out = {t: [] for t in targets}
    for c in range(0x80, 0x10000):
        if 0xD800 <= c <= 0xDFFF: continue
        ch = chr(c); bf = conv(cp, ch, 0); nb = conv(cp, ch, WC_NO_BEST_FIT_CHARS)
        if bf and bf != nb and len(bf) == 1 and chr(bf[0]) in targets:
            out[chr(bf[0])].append(c)
    return out
for name, cp in [("CP950", 950), ("CP932", 932), ("CP1252", 1252)]:
    s = sources_for(cp)
    print(f"{name}: '/' <- {[f'U+{x:04X}' for x in s['/']]}   '\\\\' <- {[f'U+{x:04X}' for x in s['\\\\']]}")
```

CP950 主機上的**真實輸出**：

```text
CP950: '/' <- []   '\\' <- []
CP932: '/' <- []   '\\' <- ['U+00A5']
CP1252: '/' <- ['U+2044', 'U+2215', 'U+FF0F']   '\\' <- ['U+2216', 'U+FF3C']
```

這三行把 filename smuggling 的「地形」講死了，逐行讀懂：

- **CP950（你這台）：兩個分隔符的來源都是空集合。** 全形斜線 `U+FF0F` 在 CP950 走主字典變成 Big5 的 `\xa1\xfe`（[Ch 5](./05-windows-ansi-unicode-acp.md) 實測過），不是 `/`。**所以在 CP950 主機上，filename smuggling 這招直接不成立**——沒有任何單一字元會 best-fit 成路徑分隔符。這不是壞消息，是「你的環境剛好對這招免疫」的實證。
- **CP932（日文）：`U+00A5`（yen 符號 ¥）會變成 `\`。** 這是歷史包袱——日文 code page 把 `\` 的位元組位置畫成了 yen 符號，於是 yen 字元 best-fit 回 `\`。對日文環境部署的服務，`¥` 就是一個隱形的目錄分隔符。韓文的 won 符號 `₩`（U+20A9）在 CP949 有類似角色（本機未跑 CP949，標為理論預期）。
- **CP1252（西歐）：`/` 有三個來源（分數斜線 U+2044、除號斜線 U+2215、全形斜線 U+FF0F），`\` 有兩個（集合差 U+2216、全形反斜線 U+FF3C）。** 西歐環境是 filename smuggling 最肥沃的土壤。

**本機 CP950 不成立，以上 CP932/CP1252 的映射皆為 `WideCharToMultiByte` 以參數指定 code page 跑出的實測佐證（未改系統語系）。** 若要在真的 CP932/CP1252 系統上觀察「全路徑在檔案 API 層被解析成穿越」的端到端行為，本機未跑，標為**理論預期**：預期 best-fit 發生後路徑分隔符生效、檔名檢查若在轉換前就會被繞過。

## 底層機制：分隔符在轉換後才生效

把機制畫成資料流，標出轉換點與信任邊界的相對位置（[Ch 4](./04-attacker-mental-model.md) 的畫法）：

```text
   使用者送檔名： report¥2024.txt   （CP932 環境；¥ = U+00A5）
      │
      ▼
   〔信任決策〕檔名白名單/黑名單檢查
      │          看到的是 wide 字串 "report¥2024.txt"
      │          檢查「不含 \ 或 /」→ ¥ 不是 \，通過 ✓
      ▼
   【轉換邊界】A 門 ANSI 轉換（best-fit, CP932）
      │          ¥ (U+00A5) → \ (0x5C)
      ▼
   〔執行〕檔案 API 組路徑、解析
                最終路徑含真正的 \ → 多了一層目錄邊界
                影響等級：路徑穿越（path traversal，概念層）
```

機制的核心就這一句：**分隔符是在 best-fit 轉換「之後」才出現的，而檢查在「之前」。** 檢查看到的 `¥` 是個無害的貨幣符號，執行時的 `\` 是個目錄分隔符——同一個位置、兩種身份，差一次轉換。

影響等級用概念層講清楚就好，不展開操作：如果攻擊者能讓 best-fit 生出的分隔符配合 `..` 之類的序列跨出預期目錄，後果是**路徑穿越**——存取到預期範圍外的檔案（讀、或在某些功能裡寫）。嚴重度取決於那個檔案操作的權限與範圍；這屬於「一旦分歧跨過信任邊界後能造成什麼」的概念判斷，具體利用鏈不是本課要教的。我們要的是：**認出這個機制，然後在檢查這一層把它堵死。**

## 進一步：偵測樣態就是列舉器的輸出

這一章最重要的轉念：上面 `sepenum.py` 列出的那些碼位，**就是你的偵測規則本身**。攻擊研究者用這張表找「哪個字元能 smuggle」，你用同一張表寫「哪個字元要掃掉」。把它做成一個檔名掃描器：

```python
# fnscan.py  —— 檔名危險字元掃描器（偵測）：綁目標環境的 code page
def separator_blacklist(cp):
    s = sources_for(cp)                       # 來自上面的列舉
    bad = {}
    for sep, srcs in s.items():
        for c in srcs:
            bad[chr(c)] = sep
    return bad                                # {會變分隔符的字元: 它會變成的分隔符}

def inspect_filename(name, cp):
    bad = separator_blacklist(cp)
    hits = [(i, c, f"U+{ord(c):04X}", bad[c]) for i, c in enumerate(name) if c in bad]
    return (len(hits) == 0), hits             # (是否安全, 命中清單)

for cp in (932, 1252, 950):
    ok, hits = inspect_filename("report\u00a5\uFF0F2024.txt", cp)
    print(f"CP{cp}: safe={ok} hits={hits}")
```

CP950 主機上的**真實輸出**：

```text
CP932: safe=False hits=[(6, '¥', 'U+00A5', '\\')]
CP1252: safe=False hits=[(7, '／', 'U+FF0F', '/')]
CP950: safe=True hits=[]
```

這三行是「偵測必須綁 code page」的鐵證，和 [Ch 6](./06-best-fit-mapping.md) 的結論一致但更具體：**同一個檔名 `report¥／2024.txt`，CP932 掃描器抓到 yen 會變 `\`、CP1252 掃描器抓到全形斜線會變 `/`、CP950 掃描器判它安全（因為那兩個字在 CP950 都走主字典、不變分隔符）。** 如果你的服務部署在 CP932 機器、卻拿 CP1252 的清單掃，你會放過 yen——而 yen 正是那台機器上真正會變分隔符的字元。偵測清單的 code page 必須等於目標執行環境的 ACP，否則就是假陰性。

## 偵測與修補

**偵測（兩道，互補）。**

1. **輸入掃描（黑名單，綁 ACP）**：用 `fnscan.py` 式的掃描，對目標環境的 code page 列舉出「會變分隔符的字元」，在接受檔名的入口就擋掉。這道的價值是「針對性」——它精準對應那台機器的 best-fit 表，不會漏也不會過度。缺點是它只擋分隔符；要擋全部 best-fit 危險字元，用 [Ch 6](./06-best-fit-mapping.md) 的完整清單。
2. **檔名白名單（正向，更穩）**：與其列舉「不准哪些字元」，不如規定「只准哪些字元」——例如檔名只允許 `[A-Za-z0-9._-]`（且 `.` 不得連續、不得開頭）。白名單天生對 best-fit 免疫，因為任何會 best-fit 成分隔符的字元本來就不在白名單裡，連「它會變成什麼」都不用查。**能用白名單就用白名單**，這是防 (a) 類混淆最省心的一招。

**修補（讓驗證和執行看到同一個值）。**

1. **轉換後再驗證**：如果非得接受較寬的字元集，就把「檢查分隔符/穿越」這道**移到 ANSI 轉換之後**，針對最終要送進檔案 API 的 bytes 做檢查。這直接消除 [Ch 1](./01-confusion-overview.md) 公式的錯位——驗證看到的就是執行生效的值。
2. **全程 wide + UTF-8 manifest**：根治法同 [Ch 5](./05-windows-ansi-unicode-acp.md)——用 `CreateFileW`/`_wfopen` 全程 wide，best-fit 根本不發生；或對被迫走 A 門的老程式宣告 UTF-8 manifest，讓轉換無損。
3. **UTF-8 manifest 的額外好處**：一旦 A 門的 ACP 是 UTF-8，所有「全形斜線/yen → 分隔符」的 best-fit 都消失（UTF-8 無損、不 best-fit），你的分隔符黑名單就不必再逐語系維護——這是把「per-code-page 偵測」降級成「不必偵測」的最乾淨路徑。

> 一個常見的錯誤修補：先 `normalize`（NFKC）再檢查。NFKC 會把全形斜線 `U+FF0F` 變成 `/`（[Ch 2](./02-encoding-normalization-history.md) 實測），這**反而幫 best-fit 把分隔符提早生出來**——若你 normalize 後忘了再檢查分隔符，等於自己把陶瓷刀磨成了金屬刀。正確順序永遠是「先把輸入收斂成最終形式（normalize 或轉換），再針對最終形式驗證」。

## 對比與取捨

| 防法 | 對 best-fit 免疫？ | 維護成本 | 備註 |
|---|---|---|---|
| 分隔符黑名單（綁 ACP）| 是，但只擋分隔符 | 高：每個部署語系要各列舉 | 針對性強，易漏其他 best-fit 字元 |
| 檔名白名單（`[A-Za-z0-9._-]`）| 是，全面 | 低：一套走天下 | 首選；代價是不接受非 ASCII 檔名 |
| 轉換後再驗證 | 是 | 中：要改驗證時機 | 治本但要動既有流程 |
| 全程 wide / UTF-8 manifest | 是，連根拔 | 低～中 | 最乾淨；manifest 不改 call site |
| 先 NFKC 再檢查（錯誤示範）| **否，反而更糟** | — | 把分隔符提早生出來，別用 |

取捨結論：**接受非 ASCII 檔名不是常見需求，所以白名單幾乎總是對的選擇**；真的需要國際化檔名時，走「轉換後驗證」或「全程 wide」，不要走黑名單（維護成本高且易漏）。唯一要避免的是「先 NFKC 再檢查」這種把轉換順序排錯的寫法。

## 踩雷集錦

1. **錯誤直覺：「在我的機器上全形斜線變不成 `/`，所以 filename smuggling 是假議題。」** 正確認識：你在 CP950。這招在 CP932（yen→`\`）、CP1252（全形斜線→`/`）成立。防禦要按**目標部署環境**的 code page 判斷，不是按你開發機的。跨國部署尤其要注意（[Ch 6](./06-best-fit-mapping.md) 進階）。

2. **錯誤直覺：「檢查了 `/` 和 `\` 就防住路徑穿越了。」** 正確認識：你檢查的是轉換前的字串。若檢查在 best-fit 之前，藏在全形字元/yen 裡的分隔符檢查看不到。要嘛把檢查移到轉換後，要嘛改白名單。

3. **錯誤直覺：「NFKC 正規化一下就乾淨了。」** 正確認識：NFKC 把全形斜線變成真 `/`——如果你 normalize 後沒再檢查，等於主動把分隔符生出來。normalize 不是消毒，驗證必須在它之後（[Ch 2](./02-encoding-normalization-history.md) 踩雷 1）。

4. **錯誤直覺：「yen 符號很罕見，不用管。」** 正確認識：在日文環境，yen 符號是日常字元（它就印在鍵盤上），使用者正常輸入就可能帶進來；而它在 CP932 best-fit 成 `\`。「罕見」是你的語系視角，不是目標環境的。

5. **錯誤直覺：「用一份全球通用的分隔符黑名單就好。」** 正確認識：best-fit 表 per-code-page，通用黑名單在某些語系漏（CP932 的 yen 不在 CP1252 清單裡）、在某些語系過度。要嘛按部署語系各列舉取聯集，要嘛直接白名單/UTF-8 manifest 讓問題消失。

## 進階：再往深一層

filename smuggling 的分隔符，只是「best-fit 生出的字元剛好是某個下游 parser 的 metacharacter」這個更一般模式的一個實例。同一個機制，換個下游 parser，就是另一類混淆：

```text
   best-fit 生出的 ASCII  →  下游把它當 metacharacter  →  後果類型
   ──────────────────────────────────────────────────────────────
   '/' '\'               →  檔案 API 的路徑分隔符        →  路徑穿越（本章）
   '"'                   →  命令列拆字的引號             →  argument injection（Ch 9）
   '-'                   →  getopt 的選項前綴            →  參數注入（Ch 10, CVE-2024-4577）
   '.'                   →  副檔名/路徑的點              →  副檔名混淆（Ch 35 相鄰）
```

認出這個模式，你就不會把 Part 1 的各章當成四個不相干的技巧——它們是**同一個機制（best-fit 生出 ASCII）配上不同的下游 parser**。防禦的共通點也因此浮現：**best-fit 生出的危險字元清單（[Ch 6](./06-best-fit-mapping.md)）是共用的偵測資產，差別只在你要按哪個下游 parser 挑哪些目標 ASCII。** 防 filename smuggling 挑 `/ \`，防 argument injection 挑 `" 空白`，防 CVE-2024-4577 挑 `-`——但列舉器只有一個。

另一個進階視角是「分隔符混淆不限於 best-fit」。NFKC 也會把全形斜線變 `/`（[Ch 2](./02-encoding-normalization-history.md)）、過長 UTF-8 編碼歷史上也能還原出 `/`（IIS 的 `%c0%af`）、URL decode 也能生出 `/`。這些都是「分隔符在某次轉換後才出現」的同一個骨架，只是轉換器不同（best-fit / NFKC / UTF-8 decoder / URL decoder）。[Ch 17](./17-path-normalization.md) 會在 web 路徑脈絡下把這些轉換器一起處理——你會發現防禦原則完全一樣：**把輸入收斂成最終形式後，才針對最終形式驗證分隔符與穿越序列。**

> 橫向對照：路徑穿越的偵測與修補，[`web_exploitation`](../web_exploitation/README.md) 的路徑穿越/LFI 章有完整的 web 層版本（URL decode、容器化路徑映射）；本章補的是「OS 編碼層（best-fit）也能生出分隔符」這個它較少強調的來源。兩邊的修補共識是「正規化到底、再驗證」。

## 動手練習

1. **對你的 ACP 跑 `sepenum.py`，確認 CP950 免疫。** 確認 `/` 和 `\` 的來源都是空集合。再把 `cp` 改成 932、1252，看 yen 和全形斜線現身。親手驗證「這招成不成立綁 code page」。

2. **寫一個檔名白名單函式並測它。** 實作 `def safe_filename(name)`：只允許 `[A-Za-z0-9._-]`、拒絕 `..`、拒絕開頭的 `.`。餵全形斜線版、yen 版、正常版的檔名，確認它一律擋掉非白名單字元——體會「白名單對 best-fit 天生免疫」。

3. **示範「NFKC 後忘了再檢查」的錯誤。** 寫兩版檔名檢查：(a) `check_sep(name)` 然後 `normalize(name)`；(b) `normalize(name)` 然後 `check_sep(name)`。用全形斜線版檔名各跑一次，確認 (a) 會放過、(b) 才擋得掉。這是把踩雷 3 做成可執行鐵證。

4. **（理論預期，可選）跨語系差分表。** 對 `/` `\` 兩個目標，列舉 CP932/CP949/CP1252 的來源字元，做成差分表。寫一句話：一個只在 CP1252 測過的檔名過濾，為什麼在 CP932 部署會漏掉 yen。（CP949 本機未跑，標理論預期。）

## 本章重點整理

- filename smuggling 的機制：best-fit 把某字元變成路徑分隔符（`/` `\`），而檔名檢查在轉換之前看不到它——[Ch 1](./01-confusion-overview.md) 公式「驗證卡在轉換之前」的檔案系統版。影響等級：路徑穿越（概念層）。
- 實測：**CP950 上這招不成立**（`/` `\` 來源皆空，全形斜線走主字典變 Big5）；CP932 的 yen `U+00A5`→`\`、CP1252 的全形斜線 `U+FF0F`→`/` 等成立（`WideCharToMultiByte` 參數佐證，端到端行為標理論預期）。
- 列舉器的輸出就是偵測樣態：攻擊用它找 smuggle 字元，防禦用它寫掃描黑名單——清單必須綁目標環境的 ACP。
- 偵測：輸入掃描（黑名單綁 ACP）＋檔名白名單（`[A-Za-z0-9._-]`，對 best-fit 全面免疫，首選）。
- 修補：轉換後再驗證、全程 wide（`CreateFileW`）、UTF-8 manifest；避免「先 NFKC 再檢查」（會把分隔符提早生出來）。
- 同一機制換下游 parser 就是別類混淆（`"`→argument injection、`-`→CVE-2024-4577）；列舉器是共用偵測資產，差別只在挑哪些目標 ASCII。

## 自我檢核

- [ ] 能解釋為什麼 filename smuggling 成不成立綁 code page，並說出 CP950 為何免疫。
- [ ] 能說出 CP932 的 yen、CP1252 的全形斜線各會變成哪個分隔符。
- [ ] 能畫出「檢查在轉換前、分隔符在轉換後生效」的資料流，標出轉換點與信任邊界。
- [ ] 能說明為什麼「先 NFKC 再檢查」反而危險。
- [ ] 能說出檔名白名單為何對 best-fit 天生免疫，以及它的代價。
- [ ] 能解釋偵測黑名單為何必須綁目標環境 ACP，舉出一個跨語系假陰性例子。

## 延伸閱讀

### 官方文件 / Spec

- **[Naming Files, Paths, and Namespaces（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)**
  - **讀哪裡**：保留字元、`/` 與 `\` 皆可當分隔符、`\\?\` 前綴那幾節——理解「最終路徑解析」這一端把哪些字元當分隔符。
  - **和本章的關聯**：它定義了 best-fit 生出的分隔符在執行端會被怎麼解讀。

### 部落格 / 研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：系統性示範 best-fit 生出分隔符與其他 metacharacter 的攻擊面；本章是它 filename 面向的防禦版拆解。
  - **讀哪裡**：講路徑/檔名相關 best-fit 的段落，對照本章 `sepenum.py` 的列舉結果。
  - **為什麼值得讀**：它讓你看到「同一個 best-fit 清單」如何對應到路徑、命令列等多個下游 parser。

- **[OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)**
  - **這篇說什麼**：路徑穿越的通用背景與防禦（白名單、正規化後驗證）。
  - **讀哪裡**：防禦建議那節——和本章的「白名單 + 轉換後驗證」共識一致。
  - **和本章的關聯**：補上「路徑穿越一般怎麼防」，本章補上「best-fit 這個較少被提的分隔符來源」。

分隔符講完，下一章換下游 parser：同一個 best-fit 機制，當它生出的是引號 `"`，就會破壞命令列的 escape，造成 argument injection。

→ [Ch 9 Argument injection：全形引號破壞 escape](./09-argument-injection.md)

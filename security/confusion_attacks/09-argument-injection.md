# Ch 9 — Argument injection：全形引號破壞 escape

> **目標**：搞懂 best-fit 把全形引號變成 ASCII `"` 之後、如何「解除」上游已經做好的 escape 的**機制**；用差分展示「驗證／引用器看到的字串」和「子行程最終的 argv」兩者分歧。影響等級用概念層帶過。收在：修補（`CreateProcessW` 正確引用、`wmain`/`_wgetenv`、全程 wide、UTF-8 manifest）＋偵測（審計「escape 之後接 ANSI 執行」的 pattern）。

> **環境**：Windows 11（ACP = 950）、Python 3.13（`ctypes` 呼叫 shell32 `CommandLineToArgvW`、kernel32 `WideCharToMultiByte`）。CP950 不成立的部分用 `WideCharToMultiByte(1252)` 佐證。

## 為什麼需要這個？

[Ch 7](./07-command-line-parsing.md) 建立了「父行程引用、子行程拆字，兩者必須互逆」的機制，並埋了一個伏筆：**escape 是在某個編碼層做的，如果 escape 在 Unicode 層做、之後又過 ANSI 轉換，best-fit 可能生出新的引號。** [Ch 8](./08-filename-smuggling.md) 看了 best-fit 生出分隔符的後果。這一章接上那個伏筆，看 best-fit 生出**引號**的後果——argument injection。

這是整個 Part 1 機制上最精巧的一環，也是最值得防禦者理解的一環。前面幾類混淆，驗證器至少「看到」了那個危險字元（只是沒認出它會變），而 argument injection 更狠：**上游的引用器盡責地把所有它看得到的 `"` 都 escape 了，但它 escape 之後、best-fit 之前，payload 裡的危險字元還是個全形引號——引用器根本沒理由 escape 一個當下還不是 `"` 的字元。等 best-fit 把它變成 `"`，那個新生的引號是「escape 之後才出現的」，沒有任何一步 escape 過它。** 這是 [Ch 1](./01-confusion-overview.md) 時間錯位（TOCTOU 式）最乾淨的例子：引用（防禦動作）在前、轉換（生出危險字元）在後。

搞懂這個機制，你才能寫出對的偵測規則（抓「escape 後接 ANSI 執行」的 code pattern）和對的修補（讓 escape 和執行都在同一個編碼層，或根本不經 best-fit）。本課防禦取向，所以我們**不**寫「注入某個開關去執行計算機」這種可運作的 payload——影響等級用概念層一句話說清，重點全放在機制、差分展示、偵測與修補。

## 先建立直覺

回到 [Ch 7](./07-command-line-parsing.md) 的快遞類比：父行程把含空格/引號的參數用引號包好（escape），子行程照引號拆箱。argument injection 是「有人在包裝完成後、拆箱開始前，偷偷在包裝紙上多畫了一道引號」：

```text
   ① 引用器包裝（在 Unicode 層）：
      要傳的參數值裡有個「全形引號 ＂」和一段文字
      引用器檢查：有沒有 ASCII 的 " 要 escape？沒有（＂ 不是 "）→ 原樣包好
      包好的樣子（引用器眼中）： "x＂ --flag"   ← 一個參數，＂ 只是普通字

   ② best-fit 偷畫（ANSI 轉換，CP1252）：
      ＂ (U+FF02) → " (0x2D 不是，是 0x22)  ← 包裝紙上憑空多了一道真引號
      現在的樣子：               "x" --flag"

   ③ 子行程拆箱（CommandLineToArgvW）：
      看到 "x" → 一個參數 x（引號在這結束了！）
      --flag → 另一個參數
      拆出： ['x', '--flag']   ← 本來是一個參數，被拆成兩個，--flag 跑出來了
```

直覺的要害：**引用器（防禦）在步驟①，best-fit（攻擊）在步驟②，拆箱（執行）在步驟③。防禦發生在危險字元出現之前，所以防不到它。** 這和 filename smuggling 的差別在於——那裡檢查的是「字串含不含分隔符」，這裡防禦的是「把引號 escape 掉」這個更主動的動作，但同樣敗在順序。

> 如果「時間錯位（TOCTOU 式）」這個詞還不熟，回看 [Ch 1](./01-confusion-overview.md) 進階節——argument injection 是它最乾淨的教科書例子：驗證/引用在轉換前，執行在轉換後。

## 核心概念：escape 防的是「當下看得到的引號」

先把「正確的 escape 在做什麼」講清楚，才看得出它為什麼被繞過。[Ch 7](./07-command-line-parsing.md) 實測過，一個參數值裡若含字面 `"`，引用器（如 `list2cmdline`）會把它 escape 成 `\"`，這樣子行程拆字時就知道「這個 `"` 是資料、不是結束引號」。關鍵在於——**引用器是對它「當下看到的字串」做 escape 的。** 它掃過參數值，找到 ASCII 的 `"`，escape 之；找不到就不 escape。

現在問題來了：如果參數值裡是**全形引號 `＂`（U+FF02）**而非 ASCII `"`，引用器會怎麼做？它掃過去，看到 `＂`——這不是 ASCII `"`（它是 U+FF02，一個 CJK 全形標點），所以引用器**不會** escape 它，原樣放進去。從引用器的角度這完全正確：`＂` 當下就是個普通字元，escape 它反而是錯的。

用差分把「引用器看到的」和「子行程最終拆出的」並排，看它們在哪一步分家。這支程式模擬完整流程：引用（naive escape）→ ANSI 轉換（best-fit）→ 子行程拆字（`CommandLineToArgvW`）：

```python
# arginj.py  —— 差分展示：引用器看到的 vs 子行程最終 argv
import ctypes
from ctypes import wintypes
shell32 = ctypes.windll.shell32; kernel32 = ctypes.windll.kernel32
shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
shell32.CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
def argv_w(cmdline):
    argc = ctypes.c_int(0)
    p = shell32.CommandLineToArgvW(cmdline, ctypes.byref(argc))
    out = [p[i] for i in range(argc.value)]; kernel32.LocalFree(p); return out
def wc(cp, u):                                    # 模擬 A 門的 ANSI 轉換（best-fit）
    n = kernel32.WideCharToMultiByte(cp,0,u,len(u),None,0,None,None)
    b = ctypes.create_string_buffer(n); kernel32.WideCharToMultiByte(cp,0,u,len(u),b,n,None,None)
    return b.raw
def escape_like_shellarg(arg):                    # naive 引用：包引號、escape ASCII "
    return '"' + arg.replace('"', '\\"') + '"'

payload = "x\uFF02 --flag"                         # 含全形引號 U+FF02 + 一個開關
quoted = escape_like_shellarg(payload)            # 引用器在 Unicode 層的輸出
print("引用器看到(wide):", repr(quoted))
print("  子行程拆這個view:", argv_w("c.exe " + quoted))
for cp in (1252, 950):                             # 模擬不同 ACP 的 A 門轉換
    bts = wc(cp, quoted)
    reinterpreted = bts.decode("cp"+str(cp), "replace")   # 子行程拿到的最終 wide
    print(f"CP{cp}: ANSI後bytes={bts!r}  子行程argv={argv_w('c.exe ' + reinterpreted)}")
```

CP950 主機上的**真實輸出**（以 `PYTHONIOENCODING=utf-8` 跑）：

```text
引用器看到(wide): '"x＂ --flag"'
  子行程拆這個view: ['c.exe', 'x＂ --flag']
CP1252: ANSI後bytes=b'"x" --flag"'  子行程argv=['c.exe', 'x', '--flag']
CP950: ANSI後bytes=b'"x\xa1\xa8 --flag"'  子行程argv=['c.exe', 'x” --flag']
```

這四行把 argument injection 的機制講到骨頭裡，逐行讀：

- **引用器看到 `'"x＂ --flag"'`**：它把整個 payload 包進一對引號，中間的 `＂` 它沒 escape（因為那不是 ASCII `"`）。從引用器視角，這是**一個**參數。
- **子行程拆引用器那個 view**：果然拆出一個參數 `'x＂ --flag'`——`＂` 是普通字、`--flag` 還在引號內、沒跑出來。**在沒有 best-fit 的世界裡，防禦成功，`--flag` 被安全地關在參數裡。**
- **CP1252 行（best-fit 成立）**：ANSI 轉換把 `＂` 變成真 `"`，bytes 成了 `b'"x" --flag"'`。子行程拆出 `['x', '--flag']`——**那個新生的 `"` 把引號提早關掉了，`--flag` 逃出來變成獨立參數。** 這就是 argument injection：一個本該是資料的開關，變成了子行程的命令列選項。
- **CP950 行（best-fit 不成立）**：`＂` 在 CP950 走主字典變成 Big5 的 `\xa1\xa8`（解回來是個全形右引號 `”`，不是 ASCII `"`），所以子行程拆出 `['x” --flag']`——**還是一個參數，`--flag` 沒逃出來，防禦意外地守住了。** 因為在 CP950 上那個全形引號根本變不成 ASCII `"`。

**結論（和前幾章一致）：這招的成敗綁 code page。** 本課在 CP950 上實測：全形引號 `＂`→`"` **不**成立（變 Big5），argument injection 在此不觸發；在 CP1252/CP932 成立（[Ch 5](./05-windows-ansi-unicode-acp.md)、[Ch 6](./06-best-fit-mapping.md) 列舉過全形引號在這些 code page best-fit 成 `"`）。上面 CP1252 那行就是用 `WideCharToMultiByte(1252)` 跑出的實測佐證，未改系統語系。

影響等級（概念層，不展開操作）：如果攻擊者能讓一個本該是資料的值逃逸成子行程的**命令列開關**，影響等級取決於那支子程式有哪些危險開關可被觸發——某些工具的開關能指定設定檔、輸出路徑、外部程式、或改變解析模式。**我們不示範觸發任何特定開關；要知道的是「一旦開關能被注入，影響等級可達到該工具最強開關的能力」，所以防禦目標是讓資料永遠無法逃逸成開關。** 具體是哪個開關、能做到什麼，屬於目標工具的屬性，不是本課要逐一武器化的對象。

## 底層機制：為什麼 escape 無能為力

把時間軸畫出來，就看得出 escape 為什麼結構性地防不到這個：

```text
   時間 →
   ①引用器 escape          ②best-fit 轉換          ③子行程拆字
   ──────────────          ──────────────          ──────────────
   掃描字串找 ASCII "       ＂(U+FF02) → "(0x22)     看到 " 當結束引號
   找到就 escape 成 \"      （憑空生出一個新的 "）    在新引號處切分
   ＂ 不是 " → 不動                                   --flag 逃逸

   引用器在①能 escape 的，只有①當下存在的 "。
   ②生出的那個 " 是①之後才出現的 —— ①沒有、也不可能 escape 它。
```

這就是為什麼「加強 escape」救不了：你把引用器寫得再完美，它也只能 escape「它執行當下看得到的引號」。best-fit 生出的引號在引用器執行**之後**才出現，不在它的視野裡。要修，只有兩條路——**要嘛讓 escape 和危險字元的出現發生在同一個時間點（同一編碼層），要嘛讓危險字元根本不出現（不走 best-fit）。** 前者實務上很難（你很難在「best-fit 之後」再 escape 一次，因為那時字串已經要進子行程了），所以真正的修補幾乎都走後者：全程 wide 或 UTF-8 manifest，讓 best-fit 這一步消失。

這也解釋了為什麼 argument injection 比 filename smuggling 更隱蔽：filename smuggling 的防禦（檢查分隔符）至少概念上可以「移到轉換後」；argument injection 的防禦（escape 引號）是個主動改寫動作，移到轉換後幾乎不可行，所以只能從「消除轉換」下手。

## 進一步：環境變數與其他「窄字串入口」

命令列不是唯一的注入面。[Ch 5](./05-windows-ansi-unicode-acp.md) 列過，每個「窄字串進程序外部」的邊界都是 best-fit 的舞台，環境變數是另一個常見的：

```text
   程式用 getenv("SOME_PATH")（窄）讀環境變數
        │  CRT 用 ACP 把 wide 的環境變數轉成 char*（best-fit 在此）
        ▼
   讀到的值可能已被 best-fit 改寫（例如含 best-fit 生出的分隔符或引號）
        │
   若這個值又被組進命令列、或當路徑用
        ▼
   同樣的 confusion
```

修補對應地是 `_wgetenv`（寬版）取代 `getenv`。這再次印證 [Ch 5](./05-windows-ansi-unicode-acp.md) 的總原則：**凡是窄字串入口，都有 best-fit；全程 wide 才根治。** `main`→`wmain`、`getenv`→`_wgetenv`、`CreateProcessA`→`CreateProcessW`——同一條修補線貫穿整個 Part 1。

另一個進階點：argument injection 可以用 [Ch 3](./03-parser-differential-theory.md) 的 `differ.py` 系統化偵測。把「引用器的輸出」和「經 best-fit 後子行程的 argv」做成差分的兩側，餵一批含 best-fit 候選字元的輸入，凡是「引用器認為一個參數、子行程拆成多個參數」的就是分歧——那就是 argument injection 的自動偵測。這正是 [練習 A](./practice-a-best-fit-enumerator.md) 加固測試的核心：**餵歧義輸入，看引用前後的參數個數是否分歧。**

## 偵測與修補

**偵測（code / 審計層）。** argument injection 在原始碼裡有一個很有特徵的 pattern，可以審計規則抓出來：

```text
   危險 pattern：「在高層做 escape / 引用，之後走 A 門（ANSI）執行」
     ① 呼叫了某種 escape/quote：escapeshellarg()、list2cmdline()、自寫的引號包裝
     ② 之後把結果交給走 A 門的執行：system()、CreateProcessA、popen（窄）、exec 家族（窄）
     ③ 且目標環境 ACP 有「會 best-fit 成 " 或空白」的字元（Ch 6 列舉）

   grep 近似規則（要人工確認資料流確實從①流到②）：
     escapeshellarg|list2cmdline|_quote.*\n?.*  →  (system|popen|CreateProcessA|WinExec)\b
     以及：任何「escape 後接窄字串 exec」的資料流
```

這個 pattern 的精髓是 [Ch 4](./04-attacker-mental-model.md) 的圖樣 A（時間錯位）：**信任動作（escape）在轉換（A 門）之前。** 審計時要追的就是「被 escape 的那個字串，有沒有在 escape 之後又過了一次 ANSI 轉換」。有，就是候選——因為 escape 保護不了轉換後才生出的引號。

特別點名一個常見的高危組合：**`escapeshellarg()` 後接 ANSI 執行**。PHP 的 `escapeshellarg` 在 Windows 上就是在做這件事，而 PHP-CGI 的執行路徑走的是 `char* argv`（A 門）——這正是 [Ch 10](./10-case-cve-2024-4577.md) CVE-2024-4577 的結構。審計 PHP/其他語言在 Windows 上呼叫外部程式的 code，看到「escapeshellarg/escapeshellcmd + 外部執行」就要查它是否全程 wide。

**修補（由根治到務實）。**

1. **全程 wide、傳陣列、不經 shell（根治）**：用 `CreateProcessW` + 明確的 `lpApplicationName` + 對齊 MSVC 規則的引用（[Ch 7](./07-command-line-parsing.md)），或用語言繫結的陣列介面（`subprocess.run([...])`）。沒有 A 門，best-fit 不發生，引號不會憑空出現。環境變數用 `_wgetenv`。
2. **UTF-8 manifest（務實，不改 call site）**：被迫維護走 A 門的老程式時，宣告 `activeCodePage = UTF-8`（[Ch 5](./05-windows-ansi-unicode-acp.md)），讓 A 門轉換無損、best-fit 消失。引用器 escape 的引號，不會再被憑空多生一個。
3. **輸入層擋掉 best-fit 候選字元（偵測兼緩解）**：用 [Ch 6](./06-best-fit-mapping.md) 的列舉器對目標 ACP 產生「會 best-fit 成 `"` 或空白」的清單，在入口拒絕這些字元。這是防禦縱深，不是根治（根治是消除轉換），但在無法立刻改 wide 時能把攻擊面先關小。
4. **不要把使用者輸入放到「會被當開關」的位置**：如果非得拼命令列，考慮用 `--` 分隔符明確終止選項解析（很多工具支援 `--` 之後一律當位置參數），讓逃逸出來的 `--flag` 也不被當選項。這是對「開關注入」這個後果的針對性緩解。

> 橫向對照：「escape 之後的轉換解除了 escape」這個骨架，在 web 也有對應——[`web_exploitation`](../web_exploitation/README.md) 的 SQL/命令注入章講的「在某層 escape、在另一層 decode」是同一回事（例如 escape 後又被一次 charset 轉換或 decode）。本章補的是「OS 編碼層（best-fit）」這個轉換器；防禦共識相同：**escape 和最終消費必須在同一個編碼層，中間不能再有轉換。**

## 對比與取捨

| 修補 | 是否根治 | 改動範圍 | 備註 |
|---|---|---|---|
| 全程 wide + 陣列介面 | 是 | 大（改 API、入口）| 最佳；環境變數用 `_wgetenv` |
| UTF-8 manifest | 是（對 best-fit）| 小（加 manifest）| 不改 call site；不解文法層 shell 注入 |
| 入口擋 best-fit 候選字元 | 否（緩解）| 中 | 防禦縱深，綁 ACP |
| `--` 終止選項解析 | 否（針對性緩解）| 小 | 只擋「開關注入」這個後果 |
| 加強 escape | **否（無效）** | — | best-fit 生的引號在 escape 後才出現，防不到 |

取捨結論：**「加強 escape」是直覺但無效的方向**（這是本章最想糾正的誤區）；真正有效的修補都在「消除轉換」（全程 wide / UTF-8 manifest），其餘是縱深緩解。能改 wide 就改 wide，不能就先上 UTF-8 manifest。

## 踩雷集錦

1. **錯誤直覺：「我用了 `escapeshellarg`，參數就安全了。」** 正確認識：`escapeshellarg` 在 Unicode 層 escape，若之後走 A 門（ANSI 執行），best-fit 可能生出它沒 escape 到的引號。escape 本身沒錯，錯在它之後還有一次轉換。要查「escape 後是否全程 wide」。

2. **錯誤直覺：「把 escape 寫得更嚴格就能防住。」** 正確認識：再嚴格的 escape 也只能處理它執行當下看得到的字元；best-fit 生出的引號在它之後才出現，結構上防不到。修補要從「消除轉換」下手，不是「加強 escape」。

3. **錯誤直覺：「全形引號在我機器上變不成 `"`，所以這不是問題。」** 正確認識：你在 CP950（實測不成立）。CP1252/CP932 成立。防禦按目標部署環境的 ACP 判斷。

4. **錯誤直覺：「argument injection 頂多是多個無害參數。」** 正確認識：影響等級取決於子程式有哪些開關可被觸發，某些開關能改變程式行為到相當嚴重的程度（概念層）。把它當「可達到該工具最強開關能力」的風險來評，不要輕描淡寫。

5. **錯誤直覺：「環境變數不算命令列，不受影響。」** 正確認識：`getenv`（窄）同樣經 ACP 轉換，best-fit 一樣發生。凡窄字串入口皆然，修補是 `_wgetenv`。

## 進階：再往深一層

argument injection 的「開關注入」後果，可以用一個防禦者友善的方式來評估影響等級，而不必真的去觸發開關：**盤點目標子程式的「危險開關清單」。** 很多 CLI 工具都有一類開關會「指定一個會被執行/讀取的外部資源」——設定檔路徑、輸出位置、外部 helper 程式、解析模式切換。防禦評估時，你列出目標工具這類開關有哪些、各自的能力上限，就得到「若 argument injection 成立，影響等級的天花板」。這是純防禦分析：**不觸發、只盤點**，產出的是「這個整合點的風險評級」與「該優先修哪個整合」。這比「我注入成功跑出計算機」對修補決策有用得多，也不需要寫任何武器化步驟。

另一個進階視角是「引用器與子行程拆字規則不一致」疊加 best-fit 的複合情形。[Ch 7](./07-command-line-parsing.md) 說過，若子行程不照 MSVC 規則拆字，字串層往返本就可能破；再疊上 best-fit，分歧面就有兩層（拆字規則不一致 × best-fit 改字元）。偵測這種複合情形，最可靠的是 [Ch 3](./03-parser-differential-theory.md) 的差分——直接比對「引用器的意圖（參數陣列）」和「子行程實際拆出的 argv」，不去逐一推理每層規則。[練習 A](./practice-a-best-fit-enumerator.md) 的加固測試就是這個思路的最小實作：給定一批歧義輸入，自動斷言「引用前後參數個數/內容不變」。

> 橫向對照：「盤點危險開關評影響等級」這種不觸發就評估的做法，和 [`code_auditing`](../code_auditing/README.md) 的「盤點 sink 的能力」同構——你不需要真的打穿，只需知道「這個 sink 若可達，最壞能到哪」。[Ch 38](./38-confusion-in-code-audit.md) 會把這套「評估而非觸發」的審計姿勢講成方法。

## 動手練習

1. **跑 `arginj.py`，確認 CP950 守住、CP1252 破。** 看引用器的 view 拆出一個參數、CP1252 拆出兩個、CP950 仍是一個。把 payload 的 `\uFF02` 換成全形空白 `\u3000`（在某些 code page best-fit 成空白），重跑觀察「空白注入」是否也能拆出額外參數。

2. **寫 argument injection 的差分偵測。** 用 [Ch 3](./03-parser-differential-theory.md) 的 `differential()` 架構，兩側是「引用器輸出拆字」與「經 CP1252 best-fit 後拆字」，餵一批含 best-fit 候選字元的參數，自動標出「參數個數分歧」的輸入。這就是 argument injection 的自動偵測器。

3. **寫一條審計規則並套到一段 code。** 針對「escape 後接 ANSI 執行」的 pattern 寫 grep 規則，套到一段呼叫外部程式的 code（自己寫或 GitHub 上找），判斷它是否全程 wide。重點是追「被 escape 的字串有沒有在 escape 後又過 ANSI 轉換」。

4. **盤點一個工具的危險開關（不觸發）。** 挑一個你熟的 CLI 工具，讀它的 `--help`，列出「會指定外部資源或改變解析模式」的開關，各寫一句它的能力上限。產出一句「若對這個工具發生 argument injection，影響等級天花板是 X」——純防禦評估，不執行任何注入。

## 本章重點整理

- argument injection 機制：引用器在 Unicode 層只 escape「當下看得到的 ASCII `"`」，best-fit 在 escape 之後把全形引號 `＂`(U+FF02) 變成真 `"`——那個新引號沒被任何一步 escape，於是子行程在它處切分，資料逃逸成獨立參數（開關）。
- 這是 [Ch 1](./01-confusion-overview.md) 時間錯位（TOCTOU）最乾淨的例子：防禦（escape）在前、轉換（生引號）在後，結構上防不到。
- 實測：CP950 上全形引號 `＂`→`"` **不**成立（變 Big5，`--flag` 守在參數內）；CP1252 成立（`b'"x" --flag"'`，拆出 `['x','--flag']`，`WideCharToMultiByte(1252)` 佐證）。
- 「加強 escape」無效（防不到轉換後才出現的引號）；有效修補都在消除轉換：全程 wide（`CreateProcessW`/`wmain`/`_wgetenv`）、UTF-8 manifest；縱深緩解是入口擋 best-fit 候選字元、用 `--` 終止選項解析。
- 偵測：審計「escape（escapeshellarg/list2cmdline）後接 A 門 ANSI 執行」的 pattern（圖樣 A 時間錯位）；或用 `differ.py` 比對「引用器意圖 vs 子行程 argv」自動抓參數個數分歧。
- 影響等級用「盤點目標工具的危險開關」概念評估，不觸發、只盤點，產出風險評級而非武器化步驟。

## 自我檢核

- [ ] 能解釋為什麼引用器 escape 不到 best-fit 生出的引號（時間錯位）。
- [ ] 能用差分說清「引用器看到一個參數、子行程拆成兩個」的分歧從哪一步產生。
- [ ] 能說明為什麼「加強 escape」是無效的修補方向。
- [ ] 能說出兩個根治修補（全程 wide、UTF-8 manifest）及其差別。
- [ ] 能寫出「escape 後接 ANSI 執行」的審計 pattern，並說明要追的資料流。
- [ ] 能用「盤點危險開關」的方式評估 argument injection 的影響等級，而不必觸發。

## 延伸閱讀

### 部落格 / 研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：系統性示範 best-fit 如何解除 escape、造成 argument injection；本章是它機制面的防禦版拆解。
  - **讀哪裡**：講 argument injection 與 `escapeshellarg` 的段落，對照本章的差分輸出與時間軸圖。
  - **為什麼值得讀**：它讓你看到「同一個 best-fit 清單」如何接到命令列拆字這個下游 parser。

- **[Everyone quotes command line arguments the wrong way](https://learn.microsoft.com/en-us/archive/blogs/twistylittlepassagesallalike/everyone-quotes-command-line-arguments-the-wrong-way)** — Daniel Colascione（微軟，2011）
  - **這篇說什麼**：引用/拆字規則的鉅細靡遺拆解；理解「正確的 escape 在做什麼」才看得出 best-fit 怎麼繞過它。
  - **讀哪裡**：引號與反斜線 escape 規則那段，對應本章「引用器只 escape 當下的 `"`」。

### 官方文件 / Spec

- **[_wgetenv, _wgetenv_s（Microsoft Learn）](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/getenv-wgetenv)**
  - **讀哪裡**：寬版與窄版的差別——本章環境變數修補 `getenv`→`_wgetenv` 的依據。
  - **和本章的關聯**：印證「凡窄字串入口皆有 best-fit，全程 wide 才根治」。

機制三章（分隔符、引號，加上下一章的選項前綴 `-`）講完，我們把它們收束到一個真實 CVE 的事後剖析——CVE-2024-4577，看 soft hyphen 的 `-` 如何在 PHP-CGI 上繞過一個 2012 年就修過的防禦，以及官方真正的修法與偵測脆弱設定的方法。

→ [Ch 10 案例重現：CVE-2024-4577（PHP-CGI）](./10-case-cve-2024-4577.md)

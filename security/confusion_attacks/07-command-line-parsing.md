# Ch 7 — 命令列解析：CreateProcess、CRT startup 與 argv

> **目標**：搞懂 Windows 和 Unix 在「程式怎麼拿到參數」上的根本差異——`CreateProcess` 傳的是**單一字串**、每個 exe 自己把它拆成 argv，拆字規則各憑本事；用 `ctypes` 實測 `CommandLineToArgvW` 與 Python `list2cmdline` 的拆字/引用規則；看懂「escape 在 Unicode 層做、轉換在其後發生」為什麼會讓 escape 失效（機制）。收在：為什麼「把參數當陣列傳、全程 wide」是天生安全的寫法。

> **環境**：Windows 11（ACP = 950）、Python 3.13（`ctypes` 呼叫 shell32 `CommandLineToArgvW`、`subprocess.list2cmdline`）。

## 為什麼需要這個？

[Ch 6](./06-best-fit-mapping.md) 給了你一份「哪些字元會憑空變成 `-` `/` `"`」的清單。但清單上的字元變成 `"` 之後會怎樣？要回答這個，你得先懂一件 Unix 背景的人最容易想錯的事：**Windows 傳參數的方式和 Unix 完全不同，而這個差異正是 best-fit 能造成 argument injection 的放大器。**

在 Unix，父行程用 `execve` 把參數當成一個**已經切好的陣列**（`char* argv[]`）交給子行程——「第一個參數」「第二個參數」的邊界在父行程這端就定死了，子行程直接收到切好的 array，沒有「重新拆字」這一步。Windows 不是這樣：`CreateProcess` 只接受**一整條命令列字串**，父行程把所有參數組成一條字串丟過去，**子行程自己負責把這條字串拆回 argv**。拆字規則不是 OS 定的，是各執行檔（的 CRT 或自己的 parser）定的。

這個「傳字串、各自拆」的設計，意味著命令列在抵達子行程 `main` 之前，至少經過兩次可能分歧的處理：父行程「組字串時的引用（quoting）」和子行程「拆字串時的解析」。只要這兩者對某個輸入的理解不一致，就有 [Ch 1](./01-confusion-overview.md) 的 confusion。而 best-fit（[Ch 5](./05-windows-ansi-unicode-acp.md)）在中間又插一腳：**父行程在 Unicode 層把危險字元 escape 好了，best-fit 卻在 escape 之後、拆字之前把它變回危險字元**——escape 等於白做。這一章把「傳字串、各自拆」的機制講透，下一章（[Ch 9](./09-argument-injection.md)）才接得上 escape 失效的完整圖像。

## 先建立直覺

用寄快遞來類比兩種傳參數的方式：

```text
   Unix execve：寄「已經分裝好的箱子」
   ┌─────┐ ┌─────┐ ┌─────┐
   │ arg0│ │ arg1│ │ arg2│   ← 每個參數一個箱子，邊界在寄件人這端就封好
   └─────┘ └─────┘ └─────┘      收件人直接拿到三個箱子，不用自己分

   Windows CreateProcess：寄「一大包，請收件人自己分裝」
   ┌───────────────────────────┐
   │ arg0 arg1 "arg 2 有空格"   │   ← 全部塞進一條字串
   └───────────────────────────┘      收件人（子 exe）照自己的規則剪開、分裝
                                       ↑ 分裝規則各憑本事，這裡就會分歧
```

Unix 的收件人不可能「分錯箱子」——箱子本來就分好了。Windows 的收件人要自己拿剪刀剪，而「空格在哪算分隔、引號怎麼算、反斜線怎麼算」這些剪裁規則，不同收件人（不同 exe）可能不一樣。更糟的是，寄件人為了讓「arg 2 有空格」不被剪成兩塊，會用引號把它包起來（這就是 escape/quoting）；但如果包好之後、剪開之前，有人（best-fit）偷偷把包裝紙上的某個字變成了引號，收件人就會在錯誤的地方下剪。

整個 Part 1 命令列這條線，就是在玩「寄件人包裝」和「收件人剪裁」之間的縫，而 best-fit 是那個偷改包裝紙的手。

> 如果你對 [Ch 5](./05-windows-ansi-unicode-acp.md) 的「`char* argv` 的 `main` 其實經過 ANSI 轉換」還沒內化，先回去確認——本章的「收件人剪裁」發生在那個轉換**之後**，順序是關鍵。

## 核心概念：CreateProcess 傳單一字串

Windows 建立行程的核心 API 是 `CreateProcessW`，它的命令列參數型別說明了一切：

```c
BOOL CreateProcessW(
  LPCWSTR               lpApplicationName,   // 可選：要執行的 exe
  LPWSTR                lpCommandLine,        // ← 單一字串！整條命令列就這一個參數
  ... );
```

`lpCommandLine` 是**一個** `LPWSTR`（一條寬字串），不是陣列。父行程要傳三個參數給子行程，得自己把它們組成 `L"child.exe arg1 \"arg with space\""` 這樣一條字串。OS 把這條字串原封不動塞進子行程的位址空間，子行程用 `GetCommandLineW` 拿回這同一條字串，然後——**自己拆**。

拆字發生在兩個可能的地方，取決於程式怎麼寫：

- **CRT 啟動碼**：如果程式是標準的 `main`/`wmain` 入口，微軟的 C runtime 啟動碼會先呼叫一套拆字邏輯，把 `GetCommandLineW` 的字串拆成 `argv[]` 再交給你的 `main`。這套邏輯有它自己的引號/反斜線規則。
- **程式自己呼叫 `CommandLineToArgvW`**：這是 shell32 提供的官方拆字函式，很多程式直接用它。它的規則和 CRT 的**大致**相同但歷史上有細微差異（尤其在連續引號、反斜線數量的邊角）。

這就埋下第一個分歧源：**「父行程組字串的引用規則」和「子行程拆字串的解析規則」是兩套獨立的實作，不保證互逆。** 如果父行程用 A 規則包、子行程用 B 規則拆，對某些含引號/反斜線/空格的參數，拆出來的 argv 就和父行程想傳的不一樣——這還沒算上 best-fit。

## 底層機制：CommandLineToArgvW 的拆字規則

要談分歧，先得精確知道至少一套拆字規則長怎樣。用 `ctypes` 直接呼叫 shell32 的 `CommandLineToArgvW`，餵各種刁鑽字串看它怎麼拆：

```python
# argv.py  —— 實測 CommandLineToArgvW 的拆字規則
import ctypes
from ctypes import wintypes
shell32 = ctypes.windll.shell32
kernel32 = ctypes.windll.kernel32
shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
shell32.CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]

def argv_w(cmdline):
    argc = ctypes.c_int(0)
    p = shell32.CommandLineToArgvW(cmdline, ctypes.byref(argc))
    out = [p[i] for i in range(argc.value)]
    kernel32.LocalFree(p)
    return out

for t in [r'prog.exe a "b c" d',
          r'prog.exe "a\"b" c',
          r'prog.exe a\\b c',
          r'prog.exe "a\\b" c',
          r'prog.exe "" x',
          r'prog.exe a"""b']:
    print(repr(t), "->", argv_w(t))
```

**真實輸出**：

```text
'prog.exe a "b c" d'   -> ['prog.exe', 'a', 'b c', 'd']
'prog.exe "a\\"b" c'   -> ['prog.exe', 'a"b', 'c']
'prog.exe a\\\\b c'    -> ['prog.exe', 'a\\\\b', 'c']
'prog.exe "a\\\\b" c'  -> ['prog.exe', 'a\\\\b', 'c']
'prog.exe "" x'        -> ['prog.exe', '', 'x']
'prog.exe a"""b'       -> ['prog.exe', 'a"b']
```

逐行讀懂這套規則（Python 的 `r'...'` 是原始字串，`\\` 就是一個反斜線、`\"` 是反斜線加引號）：

- `a "b c" d` → 引號把 `b c` 的空格保護起來，拆成 `a` / `b c` / `d`。這是引號最基本的功能：**在引號內，空格不是分隔符。**
- `"a\"b" c` → 引號內的 `\"` 是「跳脫的引號」，代表一個字面的 `"`，所以這個參數是 `a"b`。**反斜線可以 escape 引號。**
- `a\\b c` → 這裡的 `\\`（兩個反斜線）後面不接引號，就是兩個字面反斜線，參數是 `a\\b`。**反斜線只有在引號前面才有特殊意義。**
- `"a\\b" c` → 引號內的 `\\` 同樣是兩個字面反斜線。
- `"" x` → 一對空引號產生一個**空字串參數**。這個邊角很重要：空參數是存在的。
- `a"""b` → 連續三個引號的處理（開引號、引號內的跳脫引號、閉引號）拆出 `a"b`——這類「連續引號」正是 CRT 規則和 `CommandLineToArgvW` 歷史上曾經分歧的地方。

這套規則的精髓是：**`"` 和 `\` 是 metacharacter（有特殊意義的字元）**——`"` 切換「是否在引號內」，`\` 在引號前能跳脫引號。因此，一個參數值裡若含字面的 `"`，父行程**必須**把它 escape 成 `\"`，否則子行程會把它當成「結束引號」而在錯誤的地方切分。這個「必須 escape 的 `"`」就是 [Ch 9](./09-argument-injection.md) 攻擊的靶心。

## 進一步：父行程的引用——list2cmdline

既然子行程照上面的規則拆，父行程組字串時就必須用**互逆**的規則包，才能保證「我想傳的參數陣列」拆出來一模一樣。Python 的 `subprocess` 就內建了這套互逆引用，叫 `list2cmdline`——它把一個參數陣列組成一條「用 MSVC CRT 規則拆會還原」的命令列字串。實測它的引用規則，並把結果再餵回 `CommandLineToArgvW` 驗證往返：

```python
import subprocess
for args in [["prog.exe", "a b", "c"],
             ["prog.exe", 'a"b'],
             ["prog.exe", "a\\b"],
             ["prog.exe", 'a\\"b'],
             ["prog.exe", ""]]:
    cl = subprocess.list2cmdline(args)
    print(args, "=>", repr(cl), "=> 拆回", argv_w(cl))
```

**真實輸出**：

```text
['prog.exe', 'a b', 'c']  => 'prog.exe "a b" c'       => 拆回 ['prog.exe', 'a b', 'c']
['prog.exe', 'a"b']       => 'prog.exe a\\"b'         => 拆回 ['prog.exe', 'a"b']
['prog.exe', 'a\\b']      => 'prog.exe a\\b'          => 拆回 ['prog.exe', 'a\\b']
['prog.exe', 'a\\"b']     => 'prog.exe a\\\\\\"b'     => 拆回 ['prog.exe', 'a\\"b']
['prog.exe', '']          => 'prog.exe ""'            => 拆回 ['prog.exe', '']
```

這五行是「正確的引用」長什麼樣的範本，逐行看它做了什麼保護：

- `a b`（含空格）→ 被包進引號 `"a b"`，拆回 `a b`。空格被引號保護。
- `a"b`（含字面引號）→ 引號被 escape 成 `\"`，變成 `a\"b`，拆回 `a"b`。**字面引號被正確跳脫**，不會被誤認為結束引號。
- `a\b`（含反斜線，不接引號）→ 不需 escape，原樣 `a\b`。
- `a\"b`（反斜線接引號）→ 這是最微妙的：反斜線先被加倍（`\\`），引號再被跳脫（`\"`），於是 `\"` 變成 `\\\"`，整個是 `a\\\\\\"b`（三個反斜線 escape 成六個，加上 escape 的引號）。拆回 `a\"b`。這個「反斜線數量要加倍」的規則就是連續反斜線邊角會分歧的根源。
- 空字串 → `""`，拆回空字串。

關鍵結論：**`list2cmdline` 和 `CommandLineToArgvW` 在這些情況下往返一致（拆回 == 原陣列）**，因為它們刻意對齊同一套 MSVC CRT 規則。這是「正確」的樣子。問題出在兩個地方——(1) 當子行程用的拆字規則**不是** MSVC CRT 那套（例如某些 exe 自己寫 parser、或 cmd.exe 有完全不同的 metacharacter），往返就不保證成立；(2) 當 best-fit 在引用之後插進來改字元，下一章會展開。

### 為什麼「全程 wide 傳陣列」是安全寫法

上面的往返一致是「字串層」的互逆，它需要父子兩端的引用/拆字規則精確對齊——一旦某一端不照 MSVC 規則，就可能破。那有沒有不依賴這種脆弱對齊的寫法？有，而且這是本章要你記住的核心防禦原則：**把參數當陣列一路傳到底，不要經過「組成字串再拆回」這個環節。**

具體在 Windows 上，這有兩層意思：

```text
   脆弱寫法（字串層往返）：
     參數陣列 ──(父:引用)──▶ 命令列字串 ──(ANSI 轉換?)──▶ ──(子:拆字)──▶ argv
                            ↑ 這裡每一步都可能分歧，best-fit 還能插進中間那步

   安全寫法（全程 wide + API 層陣列語意）：
     ① 用 CreateProcessW（不碰 A 版），lpApplicationName 明確指定 exe，
        lpCommandLine 用你自己掌控的引用（或乾脆不讓使用者的值進到 metacharacter 位置）
     ② 更好：用提供「陣列介面」的高階 API / 語言繫結，讓它替你做「對齊 MSVC 規則的引用」，
        且全程 wchar_t*（例如各語言的 spawn(argv_list) 而非 spawn(shell_string)）
     ③ 絕不把使用者輸入拼進「會再被 shell 或 cmd.exe 解析」的字串
```

為什麼陣列語意天生安全？因為**陣列的邊界是在記憶體結構裡定死的，不是靠字元來標記的**。Unix 的 `execve(path, argv[])` 根本沒有「哪個字元是分隔符」的問題——`argv[1]` 就是 `argv[1]`，它裡面不管有多少空格、引號、反斜線，都不會「溢出」到 `argv[2]`，因為邊界不是用字元畫的。Windows 雖然底層一定要過字串，但只要你**全程 wide（走 W 門，沒有 best-fit 偷改字元）＋用一個正確對齊拆字規則的引用器（如 `list2cmdline` 之於 MSVC CRT）**，就能把「字串層往返」做到和陣列語意等價的可靠度。

反過來說，危險的寫法有兩個共同特徵，認得它們就認得風險：**(1) 走了 A 門（best-fit 能在引用後改字元）；(2) 把使用者的值拼進一個「下游會再解析」的字串（shell、cmd.exe、另一個 exe 的自訂 parser）。** 兩者只要有一個，字串層的互逆就可能被打破。[Ch 9](./09-argument-injection.md) 的 escape 失效，本質上就是「引用器以為自己在 wide 層把 `"` 都 escape 好了，best-fit 卻在其後憑空生出新的 `"`」——引用器根本沒機會 escape 一個它當下還看不到的引號。

## 對比與取捨

| 傳參數方式 | 邊界由誰定 | 會不會「拆錯」 | best-fit 能否介入 |
|---|---|---|---|
| Unix `execve(argv[])` | 父行程（記憶體結構）| 不會，邊界非字元 | 不適用（無 ANSI 轉換那層）|
| Windows `CreateProcessW` + 正確引用 + 全程 wide | 字串，但引用/拆字對齊 | 對齊時不會 | 不會（W 門無 best-fit）|
| Windows `CreateProcessA`（A 門）| 字串，且中間經 ANSI 轉換 | 可能（best-fit 改字元後拆錯）| **會** |
| 拼成字串丟給 cmd.exe / shell | 字串，且多一層 shell metacharacter | 很容易 | 會，且還疊加 shell 注入 |

取捨的結論和 [Ch 5](./05-windows-ansi-unicode-acp.md) 一致：**第二列（全程 wide + 正確引用 + 不經 shell）是目標，其餘都是待修的風險。** 唯一的「取捨」是當你被迫維護走 A 門的老程式——那時 UTF-8 manifest（[Ch 5](./05-windows-ansi-unicode-acp.md)）能把第三列降級回接近第二列的安全度，因為它讓 A 門的轉換變無損、best-fit 消失。但它不解決第四列的 shell 注入——那是文法層問題，和編碼無關。

## 踩雷集錦

1. **錯誤直覺：「Windows 傳參數跟 Unix 一樣是陣列。」** 正確認識：`CreateProcess` 只收單一字串，子行程自己拆。「參數陣列」是語言繫結替你做的抽象，底層一定過字串——這就是為什麼 Windows 有 argument injection 的放大空間而 Unix（直接 execve array）小得多。

2. **錯誤直覺：「只要我在字串裡把引號都 escape 了就安全。」** 正確認識：escape 是在**某個編碼層**做的。如果 escape 在 Unicode 層做、之後又過了 ANSI 轉換（A 門），best-fit 可能在 escape 之後生出新的引號——你 escape 的是舊的引號，新冒出來的那個沒被 escape。順序決定一切（[Ch 9](./09-argument-injection.md)）。

3. **錯誤直覺：「`CommandLineToArgvW` 和 CRT 拆字規則完全一樣，用哪個都行。」** 正確認識：它們大致相同但歷史上在連續引號、反斜線加倍的邊角有差異。更重要的是，**有些 exe 兩個都不用、自己寫 parser**（規則可能完全不同）。別假設「子行程一定照 MSVC 規則拆」——那正是跨程式往返會破的地方。

4. **錯誤直覺：「`lpApplicationName` 可以不填，讓系統從 `lpCommandLine` 猜要執行哪個 exe。」** 正確認識：不填 `lpApplicationName` 時，Windows 會用一套「空格分隔、逐段試」的規則從命令列猜 exe 路徑，這本身是另一個經典歧義（含空格的路徑如 `C:\Program Files\...` 可能被猜成 `C:\Program.exe`）。安全寫法是明確填 `lpApplicationName`，不要讓系統猜。

5. **錯誤直覺：「反正最後都拼成字串，那我直接用字串組命令列最省事。」** 正確認識：只要有「下游會再解析這個字串」這一步，你就把自己暴露在拆字分歧＋（若走 A 門）best-fit＋（若經 shell）shell 注入之下。省事的代價是把三種攻擊面一次打開。用語言繫結的陣列介面（`spawn(["exe", arg1, arg2])`）讓它替你做對齊的引用。

## 進階：再往深一層

命令列拆字的分歧不止「CRT vs CommandLineToArgvW」這一對。真實系統裡，一個使用者輸入可能連續經過好幾個「各有拆字規則」的層：

```text
   使用者輸入
     │
     ▼
   你的服務（高階語言，用 list2cmdline 式引用）     ← 規則 1
     │  組成命令列字串
     ▼
   cmd.exe（如果你透過 shell 執行）                  ← 規則 2（完全不同的 metacharacter：^ & | < > %）
     │  再解析一次
     ▼
   目標 exe 的 CRT / 自訂 parser                     ← 規則 3
     │  拆成 argv
     ▼
   目標 exe 的 main
```

每一層都是一個拆字 parser，每相鄰兩層之間都是一個 [Ch 3](./03-parser-differential-theory.md) 意義上的 parser differential 候選。`cmd.exe` 這一層尤其毒，因為它的 metacharacter（`^` `&` `|` `<` `>` `%`）和 CRT 的（`"` `\`）完全不同——一個在 CRT 層安全 escape 好的字串，進 cmd.exe 可能因為一個沒處理的 `&` 而變成兩條命令。這就是為什麼「用陣列介面、不經 shell」如此重要：**每少一層 parser，就少一個分歧面。** `cmd.exe` 的注入屬於比較偏「文法層」的 argument/command injection，和本課 (a) 類編碼混淆相鄰但不同；這裡點到為止，重點是認出「多層拆字 = 多個分歧面」這個結構。

另一個進階視角是把 `CommandLineToArgvW` 的拆字規則本身當成差分測試的對象。你可以用 [Ch 3](./03-parser-differential-theory.md) 的 `differ.py` 架構，讓「`CommandLineToArgvW`」「MSVC CRT 拆字（可用一個已知遵此規則的小 exe 印出 argv）」「某個目標 exe 的實際拆字」三方對同一條命令列各拆一次，掃出它們分歧的輸入。這把「命令列拆字」變成一個可系統化 fuzz 的 parser——[練習 A](./practice-a-best-fit-enumerator.md) 的加固測試就用到這個思路（餵歧義輸入看拆字是否分歧）。

> 橫向對照：命令列拆字的多層分歧，和 [`web_exploitation`](../web_exploitation/README.md) 的 HTTP 多層解析（CDN → proxy → app）是同一個骨架——「一份輸入連過多個各有規則的 parser」。那門課打的是請求邊界，這裡打的是 argv 邊界，但「每少一層 parser 就少一個分歧面」的防禦原則通用。

## 動手練習

1. **跑 `argv.py`，自己加三個刁鑽輸入。** 試 `prog.exe "a b\" c"`、`prog.exe \\\\"x`、`prog.exe a^b`（`^` 在 `CommandLineToArgvW` 層無特殊意義，但在 cmd.exe 層有——觀察差異）。跑之前先用本章規則預測，再對照。

2. **驗證 list2cmdline 往返。** 寫一個函式，隨機產生含空格/引號/反斜線的參數陣列，用 `list2cmdline` 引用後再用 `argv_w` 拆回，斷言拆回結果 == 原陣列。跑一千次，確認（在 MSVC 規則下）往返恆成立。這是「字串層互逆能做到可靠」的親手證明。

3. **找一個拆字不照 MSVC 的 exe。** 挑一個你手邊的工具，用含連續引號 `a"""b` 或連續反斜線的參數餵它（讓它印出收到的 argv），看它拆出來和 `CommandLineToArgvW` 一不一樣。體會「別假設子行程照 MSVC 規則」。

4. **把一段「拼字串呼叫」改成「傳陣列呼叫」。** 找一段 `os.system("tool " + user_input)` 式的 code（或自己寫一段），改成 `subprocess.run(["tool", user_input])`。說清楚改完之後，為什麼使用者輸入裡的空格/引號不再能「溢出」成額外參數。

## 本章重點整理

- Windows 的 `CreateProcess` 只傳**單一命令列字串**，子行程自己拆成 argv；Unix 的 `execve` 傳**已切好的陣列**，邊界非字元——這是 Windows 有較大 argument injection 空間的根本原因。
- 拆字發生在 CRT 啟動碼或 `CommandLineToArgvW`，`"` 和 `\` 是 metacharacter（`"` 切換引號狀態、`\` 在引號前跳脫引號）；含字面 `"` 的參數必須 escape 成 `\"`。
- 父行程的引用（如 `list2cmdline`）必須和子行程的拆字規則互逆才保證往返；實測 `list2cmdline` 與 `CommandLineToArgvW` 在 MSVC 規則下往返一致。
- 「全程 wide + 正確引用 + 不經 shell / 用陣列介面」是安全寫法：陣列邊界定在記憶體結構、不靠字元標記，best-fit（W 門沒有）與拆字分歧都無從介入。
- 危險寫法的兩個特徵：走 A 門（best-fit 能在引用後改字元）、把使用者值拼進下游會再解析的字串（shell/cmd.exe/自訂 parser）。每多一層 parser 就多一個分歧面。

## 自我檢核

- [ ] 能說清楚 Windows（傳字串、各自拆）和 Unix（傳陣列）在傳參數上的根本差異，及其安全含意。
- [ ] 能解釋 `"` 和 `\` 在 `CommandLineToArgvW` 拆字裡各自的作用。
- [ ] 能說明父行程引用與子行程拆字為什麼必須互逆，以及何時往返會破。
- [ ] 能解釋為什麼「全程 wide 傳陣列」比「拼字串」天生安全（邊界非字元）。
- [ ] 能指出危險命令列寫法的兩個特徵，並各給一個修補方向。
- [ ] 能說明為什麼「escape 在 Unicode 層、轉換在其後」會讓 escape 失效（連到下一章）。

## 延伸閱讀

### 官方文件 / Spec

- **[CreateProcessW（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)**
  - **讀哪裡**：`lpCommandLine` 與 `lpApplicationName` 的說明，特別是「不填 `lpApplicationName` 時如何從命令列猜 exe」那段——本章踩雷 4 的權威依據。
  - **和本章的關聯**：證明「傳單一字串、子行程自己拆」是 OS 層的設計，不是語言的選擇。

- **[Parsing C++ Command-Line Arguments（Microsoft Learn）](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments)**
  - **讀哪裡**：整頁——MSVC CRT 拆字的官方規則（引號、反斜線加倍、連續引號），本章 `argv.py` 實測結果的規則出處。
  - **和本章的關聯**：對照它你就能解釋每一行拆字輸出為什麼是那樣。

- **[CommandLineToArgvW（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-commandlinetoargvw)**
  - **讀哪裡**：它對引號與反斜線的規則說明；注意它和 CRT 規則的歷史差異。

### 部落格 / 研究

- **[Everyone quotes command line arguments the wrong way](https://learn.microsoft.com/en-us/archive/blogs/twistylittlepassagesallalike/everyone-quotes-command-line-arguments-the-wrong-way)** — Daniel Colascione（微軟，2011）
  - **這篇說什麼**：鉅細靡遺地拆解 Windows 命令列引用/拆字的規則與無數人踩的坑，本章「引用必須和拆字互逆」的經典長文。
  - **讀哪裡**：整篇值得讀；尤其反斜線加倍規則那段，對應本章 `list2cmdline` 的 `a\"b → a\\\"b`。
  - **為什麼值得讀**：它讓你徹底相信「字串層往返很脆弱，陣列語意才穩」。

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：示範 best-fit 如何在命令列層把 escape 解除；本章是它的機制前置，[Ch 9](./09-argument-injection.md) 接上完整圖像。
  - **讀哪裡**：講 argument injection 的段落，對照本章「引用後才被 best-fit 改字元」。

命令列的「傳字串、各自拆」機制已經清楚。接下來兩章把 best-fit 接到這個機制上：[Ch 8](./08-filename-smuggling.md) 看危險字元變成路徑分隔符（filename smuggling），[Ch 9](./09-argument-injection.md) 看它變成引號破壞 escape（argument injection）。

→ [Ch 8 Filename smuggling：全形斜線與 yen／won](./08-filename-smuggling.md)

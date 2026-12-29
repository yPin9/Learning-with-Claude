# Ch 5 — Windows 的 ANSI／Unicode 雙軌與 ACP

> **目標**：搞懂 Windows 內核其實全程講 UTF-16、而「A 系列（ANSI）」API 會在邊界上用 ACP（active code page，作用中代碼頁）把 Unicode 轉成多位元組——這個轉換點就是整個 Part 1 的舞台；學會在程式碼裡一眼認出危險的 A 系列呼叫（偵測），並知道為什麼改用 W 系列是根治（修補）。

> **環境**：Windows 11（ACP = 950 / CP950）、Python 3.13（MSC 64-bit，用 `ctypes` 直接呼叫 kernel32 與 shell32）。你的機器 ACP 可能不同，差異處會標明。

## 為什麼需要這個？

[Ch 0](./00-environment-setup.md) 你親手看過一次：送 `U+00AD`，程式收到 `-`。那時我們把它當成一個神奇的「轉換」帶過。這一章要回答那個被跳過的問題——**這個轉換到底發生在哪裡、由誰做、為什麼躲不掉。**

答案藏在一個多數人沒意識到的事實裡：**Windows 的內核從 Windows NT 以來就全程用 UTF-16 處理字串**。檔名、登錄機碼、視窗標題、命令列——核心看到的全都是寬字元（wide char，16-bit 的 `WCHAR`）。但 1990 年代初有海量的程式是用單位元組字串（`char*`）寫的，為了不逼它們全部重寫，微軟替幾乎每一支 Win32 API 都提供了兩個版本：一個吃寬字元的 `W`（wide）版，一個吃窄字元的 `A`（ANSI）版。`A` 版不是真的另一套實作——它多半只是個薄包裝，**先把你給的 `char*` 用 ACP 轉成 `WCHAR*`，再去呼叫 `W` 版**。

這個「薄包裝裡的一次轉換」就是 Part 1 所有漏洞的共同根。你如果不知道它在那，你會以為 `CreateProcessA("program.exe …")` 就是老老實實把你的字串交給系統；實際上你的字串在進核心之前，被一張你沒選、預設開啟、和系統語系綁死的 best-fit 表改寫過一次。這一章先把這條雙軌講到你能在任何一段 code 裡指出「轉換發生在這一行」，後面幾章才有地方可站。

## 先建立直覺

把進入 Windows 內核想成一棟大樓的兩道門：

```text
   你的字串想進入「內核大樓」（大樓裡只講 UTF-16）
        │
    ┌───┴────────────────────────────────┐
    ▼                                     ▼
 ┌──────────────┐                   ┌──────────────┐
 │  W 門（寬）  │                   │  A 門（窄）  │
 │  你已經講    │                   │  你講的是    │
 │  UTF-16      │                   │  char（ANSI）│
 │  → 直接進    │                   │  → 門口有個  │
 │              │                   │   翻譯員，用 │
 │              │                   │   ACP 這本   │
 │              │                   │   字典翻成   │
 │              │                   │   UTF-16     │
 └──────┬───────┘                   └──────┬───────┘
        │                                  │ （翻譯員遇到字典查不到的字，
        │                                  │   會「找個最像的」塞給你——best-fit）
        ▼                                  ▼
          大樓內部：一律 UTF-16
```

W 門沒有翻譯，你給什麼進去就是什麼。A 門一定要經過門口那個翻譯員，而翻譯員用的字典（ACP）是大樓管理員（系統語系）決定的、不是你選的；更要命的是，翻譯員的服務守則第一條是「**絕不讓客人吃閉門羹**」——查不到的字，他不會說「這個字我不會」，而是自作主張找一個長得最像的塞給你。那個「自作主張找最像的」就是 best-fit，就是 `U+00AD` 變成 `-` 的那一刻。

整個 Part 1 做的事，就是找「本來該走 W 門、卻走了 A 門」的程式，然後餵一個會讓翻譯員「找最像的」時剛好吐出危險字元（`-`、`/`、`"`）的輸入。

> 如果你對「轉換邊界」這個詞還沒感覺，回看 [Ch 1](./01-confusion-overview.md) 的「核心概念」一節——A 門門口那個翻譯員，就是 Ch 1 公式裡最典型的一個轉換邊界。

## 核心概念：A 系列、W 系列與那個 -A/-W 後綴

打開任何一份 Win32 API 文件，你會看到絕大多數吃字串的函式其實有三個名字。以「建立行程」為例：

```c
// 概念上只有一支 CreateProcess，實際編譯後連到哪個，由一個巨集決定
BOOL CreateProcessW(LPCWSTR ...);   // 吃 wchar_t*（UTF-16），真正的實作
BOOL CreateProcessA(LPCSTR  ...);   // 吃 char*（ANSI），薄包裝：先轉成 W 再呼叫 W 版
#ifdef UNICODE
  #define CreateProcess CreateProcessW
#else
  #define CreateProcess CreateProcessA   // 沒定義 UNICODE 時，裸名 = A 版！
#endif
```

這段 `#define` 是關鍵，也是最多人踩雷的地方：**你寫的 `CreateProcess`（沒後綴）到底連到 A 還是 W，取決於編譯時有沒有定義 `UNICODE` 巨集。** 很多舊專案、很多範例 code、很多「從 Stack Overflow 抄來的」片段都沒定義 `UNICODE`，於是裸名的 `CreateProcess` 悄悄連到了 `CreateProcessA`——那個會做 ANSI 轉換的版本。開發者以為自己呼叫的是「中性」的 API，實際上選了帶轉換的那一軌，而且是在編譯設定裡選的，看 call site 根本看不出來。

辨識的第一條規則因此是：**在原始碼裡，`xxxA` 後綴、或「沒定義 UNICODE 時的裸名」，就是走 A 門的訊號。** 相對地 `xxxW` 永遠是寬字元軌，沒有這個轉換。

### 為什麼連 `int main` 也脫不了身

你可能想：「我又沒呼叫 `CreateProcessA`，我只是寫 `int main(int argc, char** argv)`，這很乾淨吧？」不乾淨。`char** argv` 的 `char` 已經告訴你答案——這些參數是**窄字元**。真正的命令列在內核裡是 UTF-16（[Ch 7](./07-command-line-parsing.md) 會細講 `GetCommandLineW`），C runtime（CRT）的啟動代碼在把它交給你的 `main` 之前，先用 ACP 把它轉成了 `char*`。也就是說：

```text
   內核：命令列是 UTF-16（含 U+00AD）
        │
        ▼
   CRT 啟動碼：用 ACP 轉成 char*（best-fit！U+00AD → '-'）
        │
        ▼
   你的 int main(int argc, char** argv)  ← argv 裡已經是 '-' 了
```

所以「我用的是標準 C `main`、沒碰 Win32 API」不是免死金牌——CRT 替你走了 A 門。要走 W 門，你得用微軟的 `int wmain(int argc, wchar_t** argv)` 或 `GetCommandLineW`（[Ch 7](./07-command-line-parsing.md)、[Ch 9](./09-argument-injection.md)）。這一點是 CVE-2024-4577（[Ch 10](./10-case-cve-2024-4577.md)）成立的前提：PHP 走的就是這條 `char* argv` 的 ANSI 路。

## 底層機制：A 版包裝裡那一次 WideCharToMultiByte

把「A 版是薄包裝」這句話拆到底。`CreateProcessA` 的內部，概念上長這樣：

```text
   CreateProcessA(lpCommandLine = char* "prog …")
        │
        │  ① 用 ACP 把 char* 轉成 WCHAR*
        │     MultiByteToWideChar(CP_ACP, ...)     ← 進來的方向
        │
        ▼
   CreateProcessW(lpCommandLine = WCHAR* L"prog …")   ← 真正幹活的
```

反方向（核心把 UTF-16 交回給 A 版 API 的呼叫者，例如 `GetCommandLineA`）則是 `WideCharToMultiByte(CP_ACP, ...)`——這正是 [Ch 0](./00-environment-setup.md) 的 `bf_probe.py` 直接呼叫的那支。兩支函式是一對：`MultiByteToWideChar`（窄→寬，進核心）、`WideCharToMultiByte`（寬→窄，出核心）。Best-Fit 就發生在這兩支的轉換表裡，**預設開啟**，除非呼叫端明確傳 `WC_NO_BEST_FIT_CHARS`（出方向）或對應旗標。問題是 A 版 API 的薄包裝是微軟寫的，你的程式碼無從傳那個旗標進去——**只要走了 A 門，你就吃下 best-fit，沒有關掉的選項。**

用一支程式把「同一條命令列、A 版與 W 版讀到不同東西」當面演出來。這支 Python 在同一個行程裡，分別呼叫 kernel32 的 `GetCommandLineW`（寬，核心真相）和 `GetCommandLineA`（窄，經 best-fit）：

```python
# awdemo.py  —— 在 Windows 上跑：PYTHONIOENCODING=utf-8 py -3 awdemo.py "arg_<U+00AD>_end"
import ctypes
k = ctypes.windll.kernel32
k.GetCommandLineA.restype = ctypes.c_char_p
k.GetCommandLineW.restype = ctypes.c_wchar_p
print("ACP:", k.GetACP())
print("GetCommandLineW (wide, kernel truth):", repr(k.GetCommandLineW()))
print("GetCommandLineA (ANSI, via best-fit) :", repr(k.GetCommandLineA()))
```

把參數裡那個 `_<U+00AD>_` 用一個真的 soft hyphen（可用 shell 的 `$'\xc2\xad'` 送 UTF-8）帶進去，CP950 主機上的**真實輸出**：

```text
ACP: 950
GetCommandLineW (wide, kernel truth): 'C:\\...\\python.exe awdemo.py arg_\xad_end'
GetCommandLineA (ANSI, via best-fit) : b'C:\\...\\python.exe awdemo.py arg_-_end'
```

逐行讀懂這就讀懂了整章：

- 同一個行程、同一條命令列，兩支 API 讀出不同的字串。這不是兩個程式的差異，是**一支 API 的兩個門**。
- `GetCommandLineW` 看到的是核心真相：參數裡是 `\xad`（U+00AD，soft hyphen 原封不動）。
- `GetCommandLineA` 看到的是 best-fit 之後：同一個位置變成了 `-`（0x2D，ASCII 連字號）。
- 一個用 `GetCommandLineW`（或 `wmain`）的程式永遠看到 `U+00AD`；一個用 `GetCommandLineA`（或 `main`）的程式看到 `-`。**兩者對同一條命令列的理解，差在有沒有走那道轉換的門。** 這就是 [Ch 1](./01-confusion-overview.md) 公式裡「同一份輸入、兩種理解」在 OS API 層最乾淨的一次現形。

> 這支程式也是一個最小的差分測試器（[Ch 3](./03-parser-differential-theory.md) 的 `differ.py` 思路）：兩個 parser 是 `GetCommandLineA` 和 `GetCommandLineW`，payload 是帶 soft hyphen 的命令列，分歧就是那個 `\xad` vs `-`。

## 進一步：A 門並不是每個字都「翻得出危險字元」

這裡要立刻澆一盆冷水，否則你會在錯誤的機器上試錯誤的字元。A 門的翻譯員用的是**你這台機器的 ACP 字典**，不同語系字典不同。同一個輸入字元，在 CP950（繁中）吐出來的和在 CP1252（西歐）、CP932（日文）可能完全不同。我們用 `WideCharToMultiByte` 針對不同 code page 各轉一次（不改系統語系，只是把 code page 當參數傳），看同一批字元的命運：

```python
# cpcmp.py  —— 同一批字元，在不同 code page 的 best-fit 結果
import ctypes
from ctypes import wintypes
k = ctypes.windll.kernel32
def to_cp(cp, u):
    n = k.WideCharToMultiByte(cp, 0, u, len(u), None, 0, None, None)
    b = ctypes.create_string_buffer(n)
    k.WideCharToMultiByte(cp, 0, u, len(u), b, n, None, None)
    return b.raw
for label, ch in [("U+00AD soft hyphen","\u00ad"), ("U+FF0F fullwidth /","\uff0f"),
                  ("U+00A5 yen","\u00a5"),         ("U+FF02 fullwidth \"","\uff02")]:
    print(f"{label:22} 950={to_cp(950,ch)!r:14} 1252={to_cp(1252,ch)!r:8} 932={to_cp(932,ch)!r}")
```

CP950 主機上的**真實輸出**：

```text
U+00AD soft hyphen     950=b'-'          1252=b'\xad'   932=b'-'
U+FF0F fullwidth /     950=b'\xa1\xfe'   1252=b'/'      932=b'/'
U+00A5 yen             950=b'\xa2D'      1252=b'\xa5'   932=b'\\'
U+FF02 fullwidth "     950=b'\xa1\xa8'   1252=b'"'      932=b'"'
```

這張表是整個 Part 1 的「地形圖」，每一格都要讀懂：

- **soft hyphen → `-`**：在 CP950 與 CP932 成立（都 best-fit 成 `-`），在 CP1252 反而不動（`\xad` 本來就是 CP1252 裡的合法 soft hyphen，不需要 best-fit）。
- **全形斜線 U+FF0F → `/`**：在 CP1252、CP932 成立，但在**你這台 CP950 上不成立**——它變成 `b'\xa1\xfe'`，是一個 Big5 的雙位元組全形斜線字，不是 ASCII 的 `/`。這就是 [Ch 0](./00-environment-setup.md) 叫你別被「payload 在我機器上沒用」騙到的原因。
- **yen U+00A5 → `\`**：只在 CP932（日文）成立（日文 code page 把 yen 當 backslash 的歷史包袱）。CP950 變成 Big5 雙位元組、CP1252 保留成 `\xa5`。這是 [Ch 8](./08-filename-smuggling.md) filename smuggling 的核心字元之一。
- **全形引號 U+FF02 → `"`**：在 CP1252、CP932 成立，CP950 不成立（變 Big5）。這是 [Ch 9](./09-argument-injection.md) 破壞 escape 的核心字元。

結論寫死在你腦子裡：**「哪個字元會變成哪個危險 ASCII」是 ACP 的函數，不是常數。** 本課在 CP950 上實測 soft hyphen → `-`（成立）；全形斜線/yen/引號 → `/`/`\`/`"` 在 CP950 **不**成立，但可用 `WideCharToMultiByte(1252/932, …)` 跑出佐證（上表就是，無需改系統語系）。[Ch 6](./06-best-fit-mapping.md) 會把這張表自動化成一個能對任意 code page 列舉的工具。

## 對比與取捨

| 軸 | A 系列（ANSI） | W 系列（Wide / UTF-16） |
|---|---|---|
| 參數型別 | `char*`（多位元組）| `wchar_t*`（UTF-16）|
| 進／出核心 | 經 ACP 轉換（含 best-fit）| 直通，無轉換 |
| 能表達的字元 | 受 ACP 限制（CP950 外的字元會 best-fit 或遺失）| 全 Unicode |
| 安全性 | 自帶一個你關不掉的轉換邊界 | 沒有這個轉換邊界 |
| 何時還會遇到 | 舊程式、沒定義 `UNICODE` 的專案、`char* argv` 的 CRT 入口 | 現代正確寫法 |

取捨其實不存在——**在 2020 年代，新程式沒有任何理由走 A 門**。微軟官方的「Unicode 程式設計」指引也是這個立場。A 系列存在的唯一理由是相容三十年前的程式。你會遇到它，純粹因為「歷史沉積」：範例 code 沒定義 `UNICODE`、函式庫為了跨平台用 `char*`、或開發者根本不知道有這條岔路。這一欄的實務意義是：**看到 A 門不是「可以接受的選擇」，是「待修的技術債」。**

## 踩雷集錦

1. **錯誤直覺：「我用 `CreateProcess`（沒後綴），所以是中性的、沒有轉換。」** 正確認識：裸名在沒定義 `UNICODE` 時就是 `CreateProcessA`，照樣走 A 門。要確認，去看專案的編譯設定（Visual Studio 的「Character Set」、或 `#define UNICODE`）。call site 看不出來，要看建置設定——這是審計時最容易漏的一層。

2. **錯誤直覺：「`char* argv` 的 `main` 是純標準 C，和 Windows 的 ANSI 轉換無關。」** 正確認識：Windows 上的 CRT 啟動碼就是用 ACP 把 UTF-16 命令列轉成 `char*` 才交給 `main` 的。想避開，用 `wmain(int, wchar_t**)`。CVE-2024-4577 整個成立在這條路上（[Ch 10](./10-case-cve-2024-4577.md)）。

3. **錯誤直覺：「best-fit 是可以用旗標關掉的，所以 A 門也安全。」** 正確認識：`WC_NO_BEST_FIT_CHARS` 這個旗標是在**你自己呼叫** `WideCharToMultiByte` 時傳的；A 版 API 內部那次轉換的旗標是微軟寫死的，你的 call site 傳不進去。走了 A 門就吃下 best-fit，沒有選項。唯一的關法是不走 A 門。

4. **錯誤直覺：「payload 在我機器上變不出 `/`，表示全形斜線這招是假的。」** 正確認識：它是 ACP 相關的。全形斜線 → `/` 在 CP1252/CP932 成立、在你的 CP950 不成立（變 Big5 雙位元組）。先確認目標機器的 ACP，再查該字元在該 ACP 的映射（[Ch 6](./06-best-fit-mapping.md) 的列舉器）。別用自己的 code page 幫別人的機器下結論。

5. **錯誤直覺：「反正核心是 UTF-16，W 版也可能偷偷 best-fit。」** 正確認識：W 版直通核心，沒有 code page 轉換，也就沒有 best-fit 的舞台。W 版可能有別的問題（lone surrogate、路徑長度），但**沒有**「憑空生出 ASCII 字元」這一類。把輸入全程留在 UTF-16，就把 Part 1 這整類攻擊面關掉了。

## 進階：再往深一層

A/W 雙軌不是 Win32 獨有的二分，它在 C runtime、.NET、甚至腳本語言都有對應的「窄字串入口」。每一個都是同一個轉換邊界的化身：

- **CRT 層**：`main`/`fopen`/`system`（窄）對 `wmain`/`_wfopen`/`_wsystem`（寬）；`getenv` 對 `_wgetenv`。[Ch 9](./09-argument-injection.md) 會用到 `_wgetenv`。
- **.NET**：`Encoding.Default`（在舊版 .NET Framework 上是 ANSI code page）對 `Encoding.Unicode`；`Encoding.GetEncoding(0)` 拿到的就是 ACP 編碼器。
- **「字串進程序外部」的每個邊界**：寫檔名、設環境變數、組命令列、丟給子行程——只要那一步用的是窄字串 API，best-fit 就在那等著。

一個對審計很有用的進階視角是「**UTF-8 作為 ACP**」。Windows 10 1903 之後，程式可以在 manifest 裡宣告 `activeCodePage` = `UTF-8`，讓 A 版 API 的 ACP 變成 UTF-8（65001）而非 CP950。這在相容老 `char*` 程式碼時很有用，但要看清它的安全語意：**UTF-8 是無損、無 best-fit 的全 Unicode 編碼**，所以把 ACP 設成 UTF-8 等於讓 A 門的翻譯員拿到一本「什麼字都查得到、永遠不用找最像的」字典——best-fit 因此沒戲唱。這是 [Ch 9](./09-argument-injection.md)、[Ch 10](./10-case-cve-2024-4577.md) 會再提的一個真修補方向：如果你被迫維護走 A 門的老程式，UTF-8 manifest 是「不改 call site 就堵掉 best-fit」的務實選項。但它只堵 best-fit 那一層；文法層的歧義（[Ch 7](./07-command-line-parsing.md)）還在。

```text
   A 門 + ACP=CP950  → 翻譯員字典有缺字 → best-fit → 憑空生出 '-'
   A 門 + ACP=UTF-8  → 翻譯員字典全（無損）→ 不需要 best-fit → U+00AD 原樣保留
   W 門              → 根本沒有翻譯員      → U+00AD 原樣保留
```

後兩者都讓「驗證看到的」和「執行看到的」回到同一個值——這正是 [Ch 1](./01-confusion-overview.md) 公式要的「消除轉換邊界與信任邊界的錯位」。

## 偵測與修補：怎麼在程式碼裡抓到危險的 A 系列呼叫

這一章是防禦取向，收在能落地的偵測與修補。

**偵測（code / CI 層）。** A 門在原始碼裡有明確的字面特徵，可以寫成 grep / linter 規則掃出來：

```text
   抓「明確走 A 門」的呼叫（高信度）：
     \b(CreateProcess|ShellExecute|GetCommandLine|WinExec|LoadLibrary|
        GetEnvironmentVariable|SearchPath|CreateFile|MoveFile)A\b
   抓「可能走 A 門」的入口（要配合建置設定判讀）：
     \bint\s+main\s*\(\s*int\s+argc\s*,\s*char\s*\*\*          ← char* argv 入口
     \bchar\s*\*\s*argv\b
   抓建置設定（決定裸名連到哪一軌）：
     專案是否定義 UNICODE / _UNICODE；VS 的 Character Set 欄位
```

把前兩條做成 CI 的 grep gate（命中就讓 build 標黃、要求人工確認），把第三條做成「新專案必須定義 UNICODE」的建置政策。重點是：**偵測的對象不是某個壞字元，是『走了 A 門』這個結構特徵**——因為 Part 1 的所有 payload 都只是在利用這個結構。這呼應 [Ch 4](./04-attacker-mental-model.md) 的方法：先在圖上標出轉換點（這裡就是每一個 `xxxA` 呼叫），再看它下游有沒有信任決策。

**修補（由易到難）。**

1. **改用 W 系列、全程 wide。** `CreateProcessA` → `CreateProcessW`、`main` → `wmain`、`getenv` → `_wgetenv`。輸入從入口到「危險動作」全程保持 `wchar_t*`，中途不落地成 `char*`。這是根治：沒有 A 門，就沒有 best-fit。
2. **若無法全面改 W：在 manifest 宣告 `activeCodePage = UTF-8`。** 不改 call site 就把 A 門的轉換變成無損，堵掉 best-fit（但不堵文法歧義，見 [Ch 7](./07-command-line-parsing.md)）。
3. **邊界驗證放在轉換之後、針對最終生效的值。** 如果某處非得讀窄字串，那就在「轉換完成、拿到最終 bytes」之後才做白名單/黑名單檢查，而不是對轉換前的 Unicode 檢查（否則就是 [Ch 1](./01-confusion-overview.md) 公式裡「驗證卡在轉換之前」的洞）。

> 橫向對照：這種「掃原始碼找危險 API 呼叫」的讀碼法，[`code_auditing`](../code_auditing/README.md) 講得最系統；差別在那門課找的多是注入 sink，這裡找的是「會引入隱藏轉換的 A 系列 API」。[Ch 38](./38-confusion-in-code-audit.md) 會把兩者合起來。

## 動手練習

1. **跑 `awdemo.py`，確認你機器上的 A/W 分歧。** 用一個帶 soft hyphen 的參數跑，看 `GetCommandLineW` 是 `\xad`、`GetCommandLineA` 是 `-`。再把 soft hyphen 換成全形斜線 `\uff0f`，觀察在你的 CP950 上 A 版**不會**變成 `/`（而是 Big5 雙位元組）——親手驗證「ACP 相關」。

2. **跑 `cpcmp.py`，自己加兩個字元。** 加 `U+FF3C`（全形反斜線）和 `U+2044`（分數斜線），用 `WideCharToMultiByte(1252/932/950)` 各轉一次，填進表裡，說清楚哪個字元在哪個 code page 會變成危險分隔符。

3. **寫一條偵測規則並套到一段真 code。** 挑一個你手邊的 C/C++ 小專案（或 GitHub 上任一個），用上面的 grep 規則掃 `xxxA` 呼叫與 `char* argv` 入口，數出有幾個 A 門。再查它的建置設定有沒有定義 `UNICODE`——判斷那些裸名呼叫實際連到哪一軌。

4. **把一個走 A 門的最小程式改成走 W 門。** 寫一支讀 `argv[1]` 當檔名、用 `CreateFileA` 開檔的五行 C 程式；再改寫成 `wmain` + `CreateFileW`。對兩版各餵一個檔名裡含 soft hyphen 的參數，觀察 A 版開到的檔名和 W 版的差異。（只在你自己的目錄做。）

## 本章重點整理

- Windows 內核全程 UTF-16；A 系列（ANSI）API 是薄包裝，在邊界用 ACP 做 `MultiByteToWideChar`／`WideCharToMultiByte` 轉換，best-fit 預設開啟且呼叫端關不掉。
- 裸名 API（`CreateProcess`）在沒定義 `UNICODE` 時連到 A 版；`char* argv` 的 `main` 也經 CRT 的 ANSI 轉換——「用標準 C」不是免死金牌。
- 同一條命令列，`GetCommandLineW` 看到 `U+00AD`、`GetCommandLineA` 看到 `-`（CP950 實測），這就是 OS API 層的「一份輸入兩種理解」。
- 「哪個字變成哪個危險 ASCII」是 ACP 的函數：soft hyphen → `-` 在 CP950/932 成立、CP1252 不需要；全形斜線 → `/`、yen → `\`、全形引號 → `"` 在 CP950 **不**成立（變 Big5），可用 `WideCharToMultiByte(1252/932)` 佐證。
- 偵測：grep `xxxA` 呼叫、`char* argv` 入口與建置設定，把「走 A 門」當結構特徵抓出來。修補：改 W 系列全程 wide（根治）、或 UTF-8 manifest（堵 best-fit）、或把驗證移到轉換之後。

## 自我檢核

- [ ] 能解釋為什麼 Windows 要有 A/W 兩套 API，以及 A 版「其實是薄包裝」是什麼意思。
- [ ] 能說出裸名 `CreateProcess` 到底連到 A 還是 W 由什麼決定，以及在哪裡看得出來。
- [ ] 能解釋為什麼 `char* argv` 的 `main` 也會吃到 ANSI 轉換。
- [ ] 能說清楚 best-fit 發生在哪兩支函式裡、為什麼走 A 門的程式關不掉它。
- [ ] 能解釋為什麼「全形斜線變 `/`」在 CP950 不成立、在 CP1252 成立。
- [ ] 能寫出至少兩條偵測 A 系列呼叫的規則，並說出對應的修補方向。

## 延伸閱讀

### 官方文件 / Spec

- **[Conventions for Function Prototypes（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/intl/conventions-for-function-prototypes)**
  - **讀哪裡**：解釋 `-A`/`-W` 後綴與 `UNICODE` 巨集如何決定裸名連到哪一版——本章「核心概念」那段 `#define` 的權威出處。
  - **和本章的關聯**：直接佐證「裸名的歸屬由編譯設定決定」這個最容易漏的審計點。

- **[Use UTF-8 code pages in Windows apps（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/apps/design/globalizing/use-utf8-code-page)**
  - **讀哪裡**：manifest 的 `activeCodePage` 宣告與適用的 Windows 版本。
  - **和本章的關聯**：本章進階「UTF-8 作為 ACP」修補方向的操作依據；注意它只堵 best-fit，不堵文法歧義。

- **[WideCharToMultiByte（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)**
  - **讀哪裡**：`WC_NO_BEST_FIT_CHARS` 與 `lpUsedDefaultChar`——理解「A 版內部的轉換旗標你傳不進去」。

### 部落格 / 研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：把 A/W 雙軌與 best-fit 當成一整個系統級攻擊面；本章講的「A 門」就是它說的 hidden transformer。
  - **讀哪裡**：「The Root Cause」一節對 ANSI API 的描述，和本章的雙軌模型完全同構。
  - **為什麼值得讀**：Part 1 的主軸，後面每章都會回來引用它。

把雙軌與 ACP 的地形摸清之後，下一章我們把 best-fit 那張「翻譯員的字典」直接挖出來：它從哪裡來、怎麼用一個列舉器對任意 code page 自動掃出「所有會變成危險 ASCII 的字元」——那份清單本身就是你的偵測資產。

→ [Ch 6 Best-Fit 映射：怎麼產生、怎麼列舉](./06-best-fit-mapping.md)

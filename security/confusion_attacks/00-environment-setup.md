# Ch 0 — 環境搭建：Windows / WSL 雙邊與差分測試工具

> **目標**：把這門課要用的兩套環境架好——Windows 這側看編碼與桌面層的歧義，WSL + Docker 這側起 web 靶場——並親手讓同一個字元在兩個元件裡變成不同的東西，抓到你的第一個 confusion。

> **環境**：Windows 11（版本 10.0.26300，ACP = 950 / CP950）、Python 3.13（MSC 64-bit）、Node.js；WSL2 Ubuntu 22.04.3、Docker（`httpd:2.4` 可直接拉）。你的機器 ACP 可能不是 950，本章會教你查，差異處會標明。

## 為什麼需要這個？

多數漏洞課的 Ch 0 就是「裝工具」。這門課的 Ch 0 要先讓你相信一件反直覺的事：**你以為送出去的字串，和程式真正收到的字串，可以不一樣——而且中間沒有任何「攻擊」，只是一次編碼轉換。**

這件事沒親眼看過很難信。所以這一章不只是安裝清單，結尾你會用五行 Python 讓作業系統當著你的面，把一個你沒打的字元「變出來」。那一刻你就會懂整門課在講什麼。

## 先建立直覺

把這門課要找的東西想成「翻譯誤差」。一份文件經過兩個翻譯，兩人對同一句話理解不同，於是產生了原文沒有的意思。系統裡到處是這種翻譯：

```text
   你送的 bytes
        │
        ▼
 ┌──────────────┐   第一個元件照它的規則解讀
 │  元件 A      │   （例如：Web server 認為這是 PATH_INFO）
 │  (驗證/轉換) │
 └──────┬───────┘
        │  轉換後的 bytes（可能和原文不同！）
        ▼
 ┌──────────────┐   第二個元件照它的規則解讀
 │  元件 B      │   （例如：php-cgi 認為這是命令列參數）
 │  (真正執行)  │
 └──────────────┘

漏洞不在 A，也不在 B，而在「A 和 B 對同一份 bytes 的認知不一致」。
```

整門課就是在系統的各個角落找這個「認知不一致」：編碼層（Part 1）、Web server 欄位（Part 2）、路徑與 URL（Part 3）、XML/JSON（Part 4）、HTML（Part 5）、URL scheme 與桌面 app（Part 6）。

## 兩套環境的分工

```text
┌──────────── Windows 11（主機，ACP = 950）────────────┐
│                                                      │
│  Python 3.13 + Node.js                               │
│  跑：Best-Fit 編碼實驗、protocol handler、Electron   │
│  為什麼在這：Best-Fit 是 Win32 API 的行為，          │
│             只有在真的 Windows 上才看得到            │
│                                                      │
│   ┌──────────── WSL2（Ubuntu 22.04）───────────┐     │
│   │  Docker                                     │     │
│   │  跑：httpd / PHP-FPM / XML / sanitizer 靶場 │     │
│   │  為什麼在這：這些是 Linux 伺服器軟體        │     │
│   └─────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────┘
```

你九成時間在 Windows 的終端機和 WSL 之間切換。本課所有指令會標清楚該在哪一側跑：`PS>` 代表 Windows PowerShell，`$` 代表 WSL 內的 bash，`docker` 指令都在 WSL 跑。

## Windows 這側：查你的 ACP

ACP（Active Code Page，作用中代碼頁）決定了 Windows 的「A 系列」API 把 Unicode 轉成哪一種單位元組／多位元組編碼。它是 Part 1 的一切根源。

```powershell
PS> reg query "HKLM\SYSTEM\CurrentControlSet\Control\Nls\CodePage" /v ACP
    ACP    REG_SZ    950
```

作者這台是 **950**（CP950，繁體中文 Big5）。注意**不要**用 `chcp` 來看——`chcp` 顯示的是主控台的 OEM code page，和決定 API 轉換行為的 ACP 是兩回事：

```powershell
PS> chcp
作用中的字碼頁: 950        # 這台剛好一樣，但在很多英文系統上 chcp=437 而 ACP=1252，別被騙
```

> **為什麼這很重要**：Best-Fit 的每一個映射都和 ACP 綁死。同一個 payload，在 CP950（繁中）、CP932（日文）、CP1252（西歐）上結果可能完全不同。本課在 CP950 上實測；其他 code page 的行為會標成「理論預期，請以該語系驗證」。這不是免責，是這類漏洞的本質——它本來就是語系相關的。

## 第一個 confusion：讓 OS 變出一個字元

不需要編譯器，不需要目標程式。只要五行 Python，用 `ctypes` 直接呼叫 Windows 的 `WideCharToMultiByte`——這正是所有「A 系列」API 底層做的事。

```python
# bf_probe.py  （在 Windows 上用 py -3 跑）
import ctypes
from ctypes import wintypes
k = ctypes.windll.kernel32
CP_ACP = 0
WC_NO_BEST_FIT_CHARS = 0x00000400   # 這個 flag 要求「不准 best-fit」

def to_acp(u, flags):
    used = wintypes.BOOL(0)
    n = k.WideCharToMultiByte(CP_ACP, flags, u, len(u), None, 0, None, ctypes.byref(used))
    buf = ctypes.create_string_buffer(n)
    k.WideCharToMultiByte(CP_ACP, flags, u, len(u), buf, n, None, ctypes.byref(used))
    return buf.raw, bool(used.value)

print("ACP:", k.GetACP())
s = "\u00ad"                         # U+00AD，軟連字號（soft hyphen），你沒打過 '-'
print("best-fit   :", to_acp(s, 0))
print("no-best-fit:", to_acp(s, WC_NO_BEST_FIT_CHARS))
```

在這台 CP950 機器上的真實輸出：

```text
PS> py -3 bf_probe.py
ACP: 950
best-fit   : (b'-', False)
no-best-fit: (b'?', True)
```

看懂這三行，你就懂了整個 Part 1：

- 你給的是 **U+00AD**（軟連字號），一個你在鍵盤上根本打不出來、程式也多半沒防的字元。
- 開啟 best-fit（預設行為）：Windows 把它「好心」翻成 **`-`**（0x2D，ASCII 連字號）。你沒送 `-`，但程式收到了 `-`。
- 關掉 best-fit：它翻成 `?`，而且回報 `default_used=True`（用了替代字元）。

一個會檢查「開頭不是 `-`」的程式（例如 2012 年修過的 php-cgi），看到 U+00AD 覺得沒問題放行，等到真正解析命令列時，它已經變成 `-` 了。這就是 **CVE-2024-4577** 的核心，Ch 10 會完整重現。

> **動手改一下**：把 `s` 換成 `"\uff0f"`（全形斜線）再跑一次。在 CP950 你會看到它變成 `b'\xa1\xfe'`（一個 Big5 雙位元組字），**不是** `/`。但同樣的字在 CP1252 上會變成 `/`。這就是「為什麼 WorstFit 的某些 payload 在你的機器上沒用」——code page 不對。Ch 6 會教你怎麼針對任意 code page 列舉出所有這種映射。

## WSL 這側：起一個 web 靶場

Part 2 之後的實驗多半是 Linux 伺服器軟體。先確認 Docker 能動、能拉映像：

```bash
$ docker run --rm -d --name probe -p 8080:80 httpd:2.4
$ curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/
200
$ docker rm -f probe
```

拉得到 `httpd:2.4`、curl 回 200，Part 2 的靶場就能跑。各 Part 的靶場 `Dockerfile` 會在對應章節給出，你不用現在全裝。

> **WSL 小抄**：在 Windows 終端機要跑一段 WSL 腳本時，最穩的方式是把腳本寫成檔案再餵進去：`wsl -e bash -s < script.sh`。直接 `wsl -e bash -c "..."` 遇到引號和路徑轉換常出錯，Part 1 的 payload 又全是奇怪字元，別跟自己過不去。

## 本課的主工具：差分測試器（differential tester）

這門課反覆做同一件事：**拿同一份輸入，餵給兩個（或多個）parser，比對它們的理解是否一致**。我們從 Ch 3 開始用一個最小骨架，final 把它養成完整引擎。先認識它長怎樣：

```python
# differ.py — 最小差分測試骨架
def differential(payload, parsers):
    """parsers: {名稱: 函式}，函式把 payload 解析成一個可比較的結果"""
    results = {}
    for name, fn in parsers.items():
        try:
            results[name] = ("ok", fn(payload))
        except Exception as e:
            results[name] = ("err", type(e).__name__)
    distinct = set(results.values())
    return results, (len(distinct) > 1)   # True = 兩個 parser 看法不同 = 可疑

# 範例：兩個「取 host」的實作對同一個 URL 分歧嗎？
from urllib.parse import urlsplit
parsers = {
    "urllib": lambda u: urlsplit(u).hostname,
    "naive":  lambda u: u.split("/")[2].split("@")[-1].split(":")[0],
}
res, diff = differential("http://a.com\\@b.com/", parsers)
print(res, "=> 分歧!" if diff else "=> 一致")
```

這個骨架的哲學就是整門課的哲學：**分歧（diff=True）就是線索**。Part 3 用它比 URL parser，Part 4 比 XML/JSON，Part 5 比 sanitizer 和瀏覽器，final 把它們全接起來自動產出攻擊假設。

## 一次把工具裝齊（checklist）

Windows 側：

- [ ] Python 3.13（`py -3 --version`）
- [ ] Node.js（`node --version`）——Part 5、6 的 sanitizer / Electron 實驗要用
- [ ] 查好自己的 ACP，記下來

WSL 側：

- [ ] Docker 能跑、能拉 `httpd:2.4`
- [ ] `python3`、`pip`（差分工具與 XML/JSON library）
- [ ] 需要時再裝：`libxml2-utils`、各語言 runtime（對應章節會提示）

## 踩雷集錦

1. **用 `chcp` 當 ACP**：`chcp` 是主控台 OEM code page，決定 API 轉換的是登錄檔裡的 ACP。英文系統上兩者常不同（437 vs 1252），照 `chcp` 會誤判整個 Part 1。
2. **以為 Best-Fit 是「攻擊」**：它是 Windows 內建、預設開啟的正常功能，目的是讓舊程式在缺字時還能顯示近似字。沒有任何記憶體破壞，純粹是「轉換」造出了歧義。
3. **payload 在你機器上沒用就以為學錯了**：多半是 code page 不符。全形斜線在 CP1252 成立、在 CP950 不成立；soft hyphen 在 CP950/932/936 成立。先確認 ACP，再確認該字元在該 ACP 的映射（Ch 6 的列舉器）。
4. **在 WSL 裡找 Best-Fit**：WSL 是 Linux，沒有 Win32 ANSI API，Best-Fit 根本不存在於那一側。編碼實驗一定要在 Windows 的 Python/Node 上跑。
5. **直接 `wsl -e bash -c "長字串"`**：奇怪字元和路徑轉換會壞掉。用 `wsl -e bash -s < file.sh`。

## 進階：再往深一層

`WideCharToMultiByte` 不是唯一的轉換點。Windows 的 `MultiByteToWideChar`（反方向）、各 CRT 的 `mbstowcs`、.NET 的 `Encoding.GetEncoding(0)`、甚至檔案系統在處理 8.3 短檔名時，都各自有一套「容錯」。本課聚焦 ANSI API 這條最經典的線，但你學到的找法——「哪裡有轉換，哪裡就可能有歧義」——對這些全部適用。想先睹為快，可以用上面的 `bf_probe.py`，把 `CP_ACP` 換成 `932`、`1252`，不改系統語系就能預覽其他 code page 的映射。

## 本章重點整理

- 這門課找的是「兩個元件對同一份 bytes 認知不一致」，不是記憶體破壞。
- 環境分兩側：Windows（編碼、桌面）與 WSL + Docker（web 伺服器）。
- Best-Fit 讓你沒送的字元憑空出現；它是正常功能、預設開啟、和 ACP 綁死。
- 差分測試器是本課主工具：分歧就是線索。

## 自我檢核

- [ ] 能說出「confusion 類漏洞」和「記憶體破壞類漏洞」的本質差別
- [ ] 查得出自己機器的 ACP，也知道為什麼不能用 `chcp`
- [ ] 親手跑過 `bf_probe.py`，看到 U+00AD 變成 `-`
- [ ] 能解釋為什麼同一個 payload 在不同 code page 結果不同
- [ ] Docker 能起 `httpd:2.4` 靶

## 延伸閱讀

### 官方文件 / Spec

- **[WideCharToMultiByte（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)**
  - **讀哪裡**：`dwFlags` 一節，特別是 `WC_NO_BEST_FIT_CHARS` 與 `WC_ERR_INVALID_CHARS` 的說明；`lpUsedDefaultChar` 參數
  - **和本章的關聯**：本章 `bf_probe.py` 直接呼叫的就是這支；文件說明了 best-fit 什麼時候發生
- **[Code Page Identifiers（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers)**
  - **讀哪裡**：找到你自己 ACP 對應的語系；對照 932/936/949/950/1252
  - **注意**：這張表只告訴你「編號對應哪個語系」，實際映射要看 Unicode.org 的 WindowsBestFit 檔（Ch 6）

### 部落格 / 研究

- **[WorstFit: Unveiling Hidden Transformers in Windows ANSI](https://devco.re/blog/2025/01/09/worstfit-unveiling-hidden-transformers-in-windows-ansi/)** — Orange Tsai、splitline（DEVCORE，2025）
  - **這篇說什麼**：Best-Fit 作為一整個系統級攻擊面的完整論述，本課 Part 1 的主軸
  - **讀哪裡**：先讀開頭「The Root Cause」建立直覺即可，細節留到 Ch 5–10 對照著讀
  - **為什麼值得讀**：它就是這個主題的原始研究，後面每一章都會回來引用它

本章把環境和直覺都備好了。下一章我們把「一份輸入，兩種理解」這個模型講透，給它一套可以套到任何目標的分類法。

→ [Ch 1 總覽：一份輸入，兩種理解](./01-confusion-overview.md)

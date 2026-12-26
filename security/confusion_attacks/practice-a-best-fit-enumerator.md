# 練習 A — Best-Fit 列舉器與參數注入防護

> **目標**：把 Ch 5–10 學到的東西拼起來，做兩件防守方的事：(1) 寫一個 Best-Fit 列舉器，對任意 code page 產出「會 best-fit 成危險 ASCII 字元」的碼位清單（可直接當偵測黑名單）；(2) 加固一個故意脆弱的 CLI 包裝，並寫一個差分測試證明加固後不再有「檢查看到的 vs 執行看到的」分歧。

> **本練習定位**：防禦演練。你產出的是**偵測資產（黑名單）與加固程式**，不是注入 PoC。列舉器在 Windows 上用 `ctypes` 呼叫 `WideCharToMultiByte`，純查詢編碼映射，無攻擊性。

## 背景與動機

[Ch 10](./10-case-cve-2024-4577.md) 的教訓是：要防 Best-Fit 類漏洞，你得先知道「在我的 code page 下，哪些你鍵盤打不出來的字元會被偷偷轉成 `-`、`/`、`\`、`"`」。這份清單沒有現成的、而且**跟 code page 綁死**。所以防守第一步就是自己把它列舉出來——這正是列舉器的價值：它把「理論上有 best-fit」變成「我這台具體有這 72 個，其中 1 個會變 `-`」。

## 任務規格

### Part 1：列舉器 `bf_enum.py`

- **輸入**：一個 code page 編號（950/1252/932/…）。
- **輸出**：所有「非等價 best-fit 到單一 ASCII 字元」的 Unicode 碼位，依目標 ASCII 字元分組；並特別標出映射到危險字元集合 `- / \ " ' . ; & | <空白>` 的碼位。
- **定義**：對碼位 `c`，若「best-fit 轉換結果」是單一 ASCII 位元組 `b`（0x20–0x7E），且「加上 `WC_NO_BEST_FIT_CHARS` 的嚴格轉換結果」≠ `b`（代表這個 ASCII 是 best-fit 額外「變」出來的，而非該字元本來就等於 `b`），就記錄 `c → b`。
- **限制**：Windows 上跑（需要 Win32 API）；不改系統語系就能查任意 code page（把 cp 當參數傳給 API）。

### Part 2：加固脆弱包裝 `harden.py`

- 給定一個脆弱包裝：它在 Unicode 層對參數做「檢查／escape」，再透過會觸發 ANSI 轉換的路徑把參數交出去。
- 你要產出加固版，並寫一個 `test_divergence()`：對一組「歧義探針」（含列舉器找出的危險碼位），比對「檢查函式看到的」與「最終交出去的」是否一致。脆弱版應出現分歧，加固版應全部一致。

### 驗收標準

- 列舉器對 CP950 的輸出包含 `U+00AD → '-'`（CVE-2024-4577 類），且總數與危險子集統計正確。
- 列舉器對 CP1252 輸出明顯更多危險映射（印證語系差異）。
- 加固版通過 `test_divergence()`（零分歧），脆弱版至少一個分歧。

## 期望輸出範例

```
$ py -3 bf_enum.py 950
CP950: 72 non-equivalent best-fit -> ASCII mappings
  dangerous subset: {'-': 1, '|': 1, '/':0, '\\':0, '"':0, "'":0, '.':0, ';':0, '&':0, ' ':0}
  -> '-' : U+00AD

$ py -3 bf_enum.py 1252
CP1252: 400 non-equivalent best-fit -> ASCII mappings
  dangerous subset: {'-':16, '/':3, '\\':2, '"':6, "'":6, '.':1, ';':2, '&':1, '|':4, ' ':11}
  -> '-' : U+2010 U+2011 U+2012 U+2015 U+2212 ...
```

```
$ py -3 harden.py --self-test
[vuln ] probe U+00AD : check_sees='\xad' handed='-'  => DIVERGENCE
[fixed] probe U+00AD : rejected before use           => CONSISTENT
```

## 如果你卡住了

1. 列舉器的核心是「跑兩次轉換、比較結果」：一次預設（允許 best-fit）、一次加 `WC_NO_BEST_FIT_CHARS`。差異就是 best-fit「多做」的部分。回看 [Ch 0](./00-environment-setup.md) 的 `bf_probe.py`。
2. 「危險」不是絕對的，取決於下游怎麼用參數。先鎖定命令列場景的分隔／選項字元（`- / \ " ' 空白`）。
3. 加固不是「把這些字元 escape 掉」——而是**在轉換之後、使用之前**做驗證，或根本走不觸發 best-fit 的路徑（UTF-8 / wide API）。回看 [Ch 9](./09-argument-injection.md)。

## 實作步驟建議

### Step 1：包一層 `conv(cp, s, flags)`
用 `ctypes` 呼叫 `WideCharToMultiByte`，回傳 (bytes, used_default)。

### Step 2：掃碼位、記錄非等價映射
對 0x20–0xFFFF（跳過代理區），套用上面的「定義」。

### Step 3：分組與危險子集統計
依目標 ASCII 分組，計算危險字元集合的命中數。

### Step 4：脆弱包裝與加固版
脆弱版：Unicode 層檢查「開頭不是 `-`」就放行，之後經 ANSI 交出。加固版：轉換後再驗，或走 UTF-8/wide。

### Step 5：差分測試
用列舉器產出的危險碼位當探針，比對 check 看到的與 handed 出去的。

## 完整參考解答

**自己先做完再看。**

<details>
<summary>點開參考實作</summary>

### bf_enum.py

```python
#!/usr/bin/env python3
"""Best-Fit 列舉器（偵測資產）。在 Windows 上查任意 code page 的危險 best-fit 映射。
純編碼查詢，無攻擊性。"""
import sys, ctypes
from ctypes import wintypes

k = ctypes.windll.kernel32
WC_NO_BEST_FIT_CHARS = 0x00000400
DANGEROUS = ['-', '/', '\\', '"', "'", '.', ';', '&', '|', ' ']

def conv(cp, s, flags):
    used = wintypes.BOOL(0)
    n = k.WideCharToMultiByte(cp, flags, s, len(s), None, 0, None, ctypes.byref(used))
    if n == 0:
        return None, False
    buf = ctypes.create_string_buffer(n)
    k.WideCharToMultiByte(cp, flags, s, len(s), buf, n, None, ctypes.byref(used))
    return buf.raw[:n], bool(used.value)

def enumerate_bestfit(cp):
    hits = {}
    for cpn in range(0x20, 0x10000):
        if 0xD800 <= cpn <= 0xDFFF:
            continue
        u = chr(cpn)
        bf, _ = conv(cp, u, 0)
        nb, _ = conv(cp, u, WC_NO_BEST_FIT_CHARS)
        if bf and len(bf) == 1 and 0x20 <= bf[0] < 0x7f and nb != bf:
            hits.setdefault(chr(bf[0]), []).append(cpn)
    return hits

def main():
    cp = int(sys.argv[1]) if len(sys.argv) > 1 else k.GetACP()
    hits = enumerate_bestfit(cp)
    total = sum(len(v) for v in hits.values())
    sub = {c: len(hits.get(c, [])) for c in DANGEROUS}
    print(f"CP{cp}: {total} non-equivalent best-fit -> ASCII mappings")
    print(f"  dangerous subset: {sub}")
    for c in DANGEROUS:
        if hits.get(c):
            pts = ' '.join('U+%04X' % x for x in hits[c][:8])
            more = ' ...' if len(hits[c]) > 8 else ''
            print(f"  -> {c!r} : {pts}{more}")

if __name__ == "__main__":
    main()
```

**在本機（CP950）的真實輸出**：

```text
PS> py -3 bf_enum.py 950
CP950: 72 non-equivalent best-fit -> ASCII mappings
  dangerous subset: {'-': 1, '/': 0, '\\': 0, '"': 0, "'": 0, '.': 0, ';': 0, '&': 0, '|': 1, ' ': 0}
  -> '-' : U+00AD
  -> '|' : U+00A6

PS> py -3 bf_enum.py 1252
CP1252: 400 non-equivalent best-fit -> ASCII mappings
  dangerous subset: {'-': 16, '/': 3, '\\': 2, '"': 6, "'": 6, '.': 1, ';': 2, '&': 1, '|': 4, ' ': 11}
  -> '-' : U+2010 U+2011 U+2012 U+2015 U+2212 U+2500 U+252C U+2534 ...
```

> 這兩組數字（CP950=72、CP1252=400）是作者這台 ACP=950 機器實跑的結果。它量化了 [Ch 10](./10-case-cve-2024-4577.md) 的重點：**CP950 的攻擊面很窄（危險字元幾乎只有 U+00AD→`-`），CP1252/CP1250 才是全形引號、斜線的溫床**。這份清單就是你 WAF/輸入過濾的黑名單來源。

### harden.py

```python
#!/usr/bin/env python3
"""示範脆弱 CLI 包裝與加固版 + 差分測試。"""
import ctypes
from ctypes import wintypes
k = ctypes.windll.kernel32

def to_acp(s, flags=0):
    used = wintypes.BOOL(0)
    n = k.WideCharToMultiByte(0, flags, s, len(s), None, 0, None, ctypes.byref(used))
    buf = ctypes.create_string_buffer(n)
    k.WideCharToMultiByte(0, flags, s, len(s), buf, n, None, ctypes.byref(used))
    return buf.raw[:n]

# --- 脆弱版：在 Unicode 層檢查「開頭不是 -」，之後才經 ANSI 轉換交出 ---
def vuln_check(arg_unicode):
    return not arg_unicode.startswith('-')      # 檢查看到的是 Unicode

def vuln_hand_off(arg_unicode):
    return to_acp(arg_unicode)                   # 執行看到的是 ANSI 轉換後

# --- 加固版：轉換後再驗；或直接走 UTF-8（無 best-fit）---
def fixed_hand_off(arg_unicode):
    acp = to_acp(arg_unicode, 0x400)             # WC_NO_BEST_FIT_CHARS：不准 best-fit
    # 轉換後（最終會被解析的那份）再驗，且拒絕含替代字元/控制字元
    decoded_for_check = acp
    if decoded_for_check.startswith(b'-') or b'?' in decoded_for_check \
       or any(b < 0x20 for b in decoded_for_check):
        raise ValueError("rejected: ambiguous or option-like argument after conversion")
    return acp

def test_divergence():
    probes = ['\u00ad' + 's', 'normal', '\u00ad' + 'd=x']  # U+00AD 開頭 = CVE 類探針
    for p in probes:
        # 脆弱：檢查看到的 vs 交出去的
        chk = vuln_check(p)
        handed = vuln_hand_off(p)
        diverge = chk and handed.startswith(b'-')
        print(f"[vuln ] probe {p!r:12} check_passed={chk} handed={handed!r} "
              f"=> {'DIVERGENCE' if diverge else 'consistent'}")
        # 加固
        try:
            fixed_hand_off(p)
            print(f"[fixed] probe {p!r:12} => CONSISTENT (passed validation)")
        except ValueError as e:
            print(f"[fixed] probe {p!r:12} => rejected: {e}")

if __name__ == "__main__":
    test_divergence()
```

**預期輸出（本機 CP950）**：

```text
[vuln ] probe '\xads'       check_passed=True handed=b'-s'   => DIVERGENCE
[fixed] probe '\xads'       => rejected: rejected: ambiguous or option-like argument after conversion
[vuln ] probe 'normal'      check_passed=True handed=b'normal' => consistent
[fixed] probe 'normal'      => CONSISTENT (passed validation)
[vuln ] probe '\xadd=x'     check_passed=True handed=b'-d=x'  => DIVERGENCE
[fixed] probe '\xadd=x'     => rejected: ...
```

**解答說明**：
- 脆弱版重現了 [Ch 10](./10-case-cve-2024-4577.md) 的根因：`vuln_check` 在 Unicode 層看到 U+00AD（開頭不是 `-`）放行，`vuln_hand_off` 轉換後變 `b'-s'`——檢查與執行看到不同輸入。
- 加固的關鍵不是「把 `-` escape 掉」，而是**在最終會被解析的那份（ANSI 轉換後）上做驗證**，並用 `WC_NO_BEST_FIT_CHARS` 讓歧義字元變成可偵測的 `?`。更根本的做法是全程走 UTF-8/wide API，讓 best-fit 根本不發生。

</details>

## 測試用例

| 輸入 | 預期（脆弱版） | 預期（加固版） | 說明 |
|---|---|---|---|
| `U+00AD + "s"` | DIVERGENCE（handed=`-s`） | rejected | CVE-2024-4577 類探針 |
| `"normal"` | consistent | CONSISTENT | 正常輸入不受影響 |
| `U+00AD + "d=x"` | DIVERGENCE | rejected | 另一個選項形狀 |
| 列舉器 CP950 | 72 筆、危險子集 `-`:1 | — | 量化本機攻擊面 |
| 列舉器 CP1252 | 400 筆、危險子集多 | — | 印證語系差異 |

## 延伸挑戰（加分）

- 把列舉器輸出轉成一份 **WAF/輸入過濾黑名單**（各 code page 的危險碼位），做成可載入的 JSON。
- 加固版改寫成「全程 UTF-8」版本（設定 UTF-8 manifest 的說明 + 驗證 best-fit 不再發生）。
- 把 `test_divergence()` 包成 CI 測試：任何對包裝的改動若重新引入分歧就讓 build 失敗。

## 自我檢核

- [ ] 能寫出「跑兩次轉換、比較差異」來列舉 best-fit 的核心邏輯
- [ ] 能解釋為什麼 CP950 的危險面比 CP1252 小得多（用你自己跑的數字）
- [ ] 加固是「在轉換後驗證／走 UTF-8」而非「escape 掉 `-`」
- [ ] 能把差分測試變成防止回歸的 CI 檢查

Part 1 完成。你已經能把一個抽象的「編碼轉換歧義」變成具體的偵測清單與加固測試。下一個 Part 把鏡頭從單機編碼拉到 Web server 內部的欄位語意歧義。

→ [Ch 11 httpd 的 request_rec 與模組管線](./11-httpd-request-rec-pipeline.md)

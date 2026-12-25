# Ch 37 — JIT 漏洞：範圍分析錯誤如何變成越界存取

> **目標**：能解釋一個「差 1」的型別推導錯誤，為什麼會讓邊界檢查被正確地刪掉，進而變成越界讀取；並說得出引擎開發者用哪幾層防禦應對。

> **環境**：Python 3.10 跑玩具最佳化器；少量 Node 26.15.1（V8 14.6）指令用來觀察旗標與確認舊 bug 已修好。
> **範圍**：越界存取只在自寫的 Python 玩具記憶體上示範。兩個真實案例都已修補多年並有公開分析，這裡只談成因、修正與教訓，不討論現行引擎的利用方式。

## 為什麼需要這個？

[Ch 34](./34-miscompile-anatomy.md) 的 miscompile 讓程式算出錯的數字。同樣的錯誤放進瀏覽器的 JIT，性質就變了。

差別在誰提供程式碼。C 編譯器處理的是你自己的原始碼。JavaScript 引擎編譯的是**任何網頁送來的程式**，寫程式的人可以刻意湊出觸發 bug 的那一種寫法。最佳化器只要在某個角落推導錯誤，就等於有人會去站在那個角落。

V8 團隊在 2024 年的文章中統計，2021 到 2023 年間在外被抓到的 Chrome 攻擊，起點全是 renderer 的記憶體破壞漏洞，其中 60% 在 V8。文章也指出，歷史上被發現並利用的 V8 漏洞裡，大約一半與編譯器有關。

早期大家認為換成記憶體安全的語言就能解決。這對 JIT 不夠：就算編譯器用 Rust 寫，它**產生的機器碼**仍然可以越界。編譯器的邏輯錯了，語言幫不上忙。

## 先建立直覺：相信登記表的警衛

大樓只有 4 個房間，編號 0 到 3。走廊再過去是別人的公司。

```
   住戶登記表（範圍分析）          門口警衛（邊界檢查）
  「這個人的房號在 0~3 之間」       每次都看證件：房號 < 4 才放行

  管理員看了登記表：「一定在 0~3，那不用看證件了」  → 撤掉警衛

  登記表寫錯，那個人其實拿著 4 號  → 直接走進隔壁公司
```

管理員沒有做錯。依照登記表，撤掉警衛完全合理。錯的是登記表，而且登記表錯了的當下什麼事也沒發生，直到有人**依賴**它做決定。

這就是這類漏洞的結構：

```
錯誤的事實  ──>  正確的最佳化  ──>  缺少的檢查  ──>  越界存取
（分析階段）     （轉換階段）       （機器碼）        （執行期）
```

> 如果你對範圍分析與邊界檢查消除還不熟，先回看 [Ch 33](./33-range-analysis-bce.md)；guard 與 deopt 在 [Ch 30](./30-speculation-deopt.md)。

## 玩具 JIT

這個玩具語言的字串最多 4 個字元。程式做一件事：`arr[max(s.lastIndexOf(pat), 0)]`，陣列有 4 個元素。記憶體是一個 Python list，陣列後面緊接著另一個物件的資料。

```python
"""玩具 JIT：範圍分析 + 邊界檢查消除，跑在一塊用 list 模擬的記憶體上。"""
import random

MAX_LEN = 4                                 # 這個玩具語言的字串最多 4 個字元
INF = float("inf")


class Deopt(Exception):
    """一般檢查失敗：放棄這份機器碼，回直譯器重跑。"""


class Abort(Exception):
    """被判定為多餘的檢查竟然失敗：直接停機。"""


# ---- 記憶體：陣列物件後面緊接著別人的資料 --------------------------------
def fresh_memory():
    #      長度  四個元素           鄰居物件
    return [4, 10, 11, 12, 13, "SECRET-0", "SECRET-1", "SECRET-2"]


ARR_LEN = 4


# ---- IR：(op, 參數...)，第 i 條的結果是 vi；s、pat 是輸入字串 -------------
def tail(prog):
    """接上 arr[最後的結果]。檢查與讀取是兩條指令，所以檢查可以單獨被刪。"""
    n = len(prog)
    return prog + [("check_bounds", f"v{n - 1}"), ("load_elem", f"v{n}")]


BASIC = tail([("last_index", "s", "pat"),   # v0 = s.lastIndexOf(pat)
              ("max", "v0", 0)])            # v1 = max(v0, 0)，去掉 -1


ARITH = {
    "add": lambda a, b: a + b, "mul": lambda a, b: a * b,
    "max": max, "min": min, "shr": lambda a, b: a >> b,
}


# ---- 範圍分析：每個值推出 [lo, hi] ---------------------------------------
def infer(prog, fixed):
    r = {}
    get = lambda o: (o, o) if isinstance(o, int) else r[o]
    for i, (op, *xs) in enumerate(prog):
        if op == "last_index":
            # 錯誤的想法：最後一個字元的位置是長度減 1
            # 漏掉的情況：找空字串會在「結尾之後」命中，回傳長度本身
            r[f"v{i}"] = (-1, MAX_LEN if fixed else MAX_LEN - 1)
        elif op in ARITH:                   # 這些運算對每個參數都單調，
            (al, ah), (bl, bh) = get(xs[0]), get(xs[1])   # 看四個角就夠
            c = [ARITH[op](a, b) for a in (al, ah) for b in (bl, bh)]
            r[f"v{i}"] = (min(c), max(c))
        elif op == "check_bounds":          # 通過檢查的值一定在界內
            r[f"v{i}"] = (0, ARR_LEN - 1)
        else:
            r[f"v{i}"] = (-INF, INF)
    return r


# ---- 邊界檢查消除 --------------------------------------------------------
def bce(prog, r, policy):
    out = []
    for op, *xs in prog:
        if op == "check_bounds":
            lo, hi = r[xs[0]]
            if 0 <= lo and hi < ARR_LEN:    # 推導說一定在界內
                op = {"remove": "copy", "abort": "check_or_abort"}[policy]
        out.append((op, *xs))
    return out


# ---- 執行「機器碼」------------------------------------------------------
def execute(prog, s, pat, assert_types=None):
    mem, env = fresh_memory(), {"s": s, "pat": pat}
    val = lambda o: o if isinstance(o, int) else env[o]
    for i, (op, *xs) in enumerate(prog):
        a = [val(x) for x in xs]
        if op == "last_index":
            res = a[0].rfind(a[1])          # Python 的 rfind 語意相同
        elif op in ARITH:
            res = ARITH[op](*a)
        elif op == "copy":
            res = a[0]
        elif op in ("check_bounds", "check_or_abort"):
            if not 0 <= a[0] < mem[0]:
                raise (Deopt if op == "check_bounds" else Abort)
            res = a[0]
        elif op == "load_elem":
            # +1 跳過長度欄位；這裡不檢查，和真的 mov 指令一樣。
            # 超出模擬記憶體時回報當機，不讓 Python 的負索引繞回來
            addr = 1 + a[0]
            res = mem[addr] if 0 <= addr < len(mem) else "CRASH"
        if assert_types and op in ("last_index", *ARITH):
            lo, hi = assert_types[f"v{i}"]
            assert lo <= res <= hi, f"v{i} = {res}，推導卻是 [{lo}, {hi}]"
        env[f"v{i}"] = res
    return res


def outcome(prog, s, pat, assert_types=None):
    try:
        return execute(prog, s, pat, assert_types)
    except Deopt:
        return "undefined"                  # 直譯器對越界讀取的答案
    except Abort:
        return "ABORT"
    except AssertionError as e:
        return f"ASSERT {e}"


# ---- 隨機產生索引運算 ----------------------------------------------------
def random_prog(rng):
    prog = [("last_index", "s", "pat")]
    for _ in range(rng.randrange(1, 4)):
        op, c = rng.choice([("add", rng.randrange(-4, 5)), ("mul", rng.randrange(0, 4)),
                            ("max", 0), ("min", rng.randrange(0, 5)), ("shr", rng.randrange(0, 3))])
        prog.append((op, f"v{len(prog) - 1}", c))
    return tail(prog)


def fuzz(count, fixed, seed=1):
    rng, by_diff, by_assert, oob = random.Random(seed), 0, 0, 0
    for _ in range(count):
        prog = random_prog(rng)
        s = "".join(rng.choice("ab") for _ in range(rng.randrange(MAX_LEN + 1)))
        pat = "".join(rng.choice("ab") for _ in range(rng.randrange(3)))
        r = infer(prog, fixed)
        jit = bce(prog, r, "remove")
        got = outcome(jit, s, pat)
        by_diff += got != outcome(prog, s, pat)
        oob += isinstance(got, str) and got != "undefined"
        by_assert += str(outcome(jit, s, pat, r)).startswith("ASSERT")
    print(f"fixed={fixed}: {count} 次，差分抓到 {by_diff}（其中越界 {oob}），"
          f"範圍斷言抓到 {by_assert}")


if __name__ == "__main__":
    r = infer(BASIC, fixed=False)
    print("推導的範圍：", {k: r[k] for k in ("v0", "v1")})
    for s, pat in [("abca", "a"), ("abcd", "zz"), ("abcd", "")]:
        print(f"\ns={s!r} pat={pat!r}")
        print("  直譯器      ", outcome(BASIC, s, pat))
        print("  JIT 刪檢查  ", outcome(bce(BASIC, r, "remove"), s, pat))
        print("  JIT 停機檢查", outcome(bce(BASIC, r, "abort"), s, pat))
        print("  JIT+範圍斷言", outcome(bce(BASIC, r, "remove"), s, pat, r))

    # 差 1 可以被後面的運算放大
    amp = tail([("last_index", "s", "pat"), ("max", "v0", 0),
                ("shr", "v1", 2),           # 推導 [0,3]>>2 = 0，實際 4>>2 = 1
                ("mul", "v2", 6)])          # 推導 0，實際 6
    r = infer(amp, fixed=False)
    print("\n放大後推導：", r["v3"], " 讀到：", outcome(bce(amp, r, "remove"), "abcd", ""))
    r = infer(amp, fixed=True)
    print("修好後推導：", r["v3"], " 讀到：", outcome(bce(amp, r, "remove"), "abcd", ""), "\n")
    fuzz(100000, fixed=False)
    fuzz(100000, fixed=True)
```

### 執行結果

```
$ python3 toyjit.py
推導的範圍： {'v0': (-1, 3), 'v1': (0, 3)}

s='abca' pat='a'
  直譯器       13
  JIT 刪檢查   13
  JIT 停機檢查 13
  JIT+範圍斷言 13

s='abcd' pat='zz'
  直譯器       10
  JIT 刪檢查   10
  JIT 停機檢查 10
  JIT+範圍斷言 10

s='abcd' pat=''
  直譯器       undefined
  JIT 刪檢查   SECRET-0
  JIT 停機檢查 ABORT
  JIT+範圍斷言 ASSERT v0 = 4，推導卻是 [-1, 3]
```

前兩組輸入一切正常，單元測試大概就寫到這裡。第三組找的是**空字串**。空字串在每個位置都算命中，最後一次命中在字串結尾，索引等於長度 4：

```
$ node -p '"abcd".lastIndexOf("")'
4
```

寫規則的人想著「最後一個字元的索引是長度減 1」，漏了這個情況。推導出 `[0, 3]` 之後，`check_bounds` 被判定為多餘，換成單純的 `copy`。執行期的值是 4，讀到的是鄰居的 `SECRET-0`。

直譯器回答 `undefined`，這是語言規格要求的答案。兩邊不一致，所以這也是一個 miscompile。

### 差 1 會被放大

只多讀一格，聽起來不嚴重。但是推導錯誤會**跟著運算傳播**：

```
放大後推導： (0, 0)  讀到： SECRET-2
修好後推導： (0, 6)  讀到： undefined
```

這段程式多做了兩步：先右移 2，再乘 6。

| 步驟 | 分析認為 | 實際值 |
|---|---|---|
| `v1 = max(lastIndexOf, 0)` | 0 到 3 | 4 |
| `v2 = v1 >> 2` | 0 | 1 |
| `v3 = v2 * 6` | 0 | 6 |

右移讓「3 和 4 的差別」變成「0 和 1 的差別」。接著乘上任何數，分析都認為結果是 0，實際卻由寫程式的人決定。每一條傳播規則都是對的，錯的只有源頭。

所以評估這類 bug 時，**誤差的大小不重要，存不存在誤差才重要**。這也是引擎團隊把「看起來無害的型別推導錯誤」當成安全漏洞處理的原因。

## 底層機制：檢查為什麼可以單獨消失

在最佳化器的 IR 裡，`arr[i]` 不是一個動作，而是兩條指令：

```
   v2 = check_bounds v1        不在 [0, 長度) 就 deopt
   v3 = load_elem   v2         直接算位址、讀記憶體，什麼都不檢查
```

拆開有好處。檢查可以被提到迴圈外、和相同的檢查合併，或在證明多餘時刪除，這些都是 [Ch 33](./33-range-analysis-bce.md) 的最佳化。代價是 `load_elem` 本身沒有任何保護，它的安全完全寄託在「前面有人檢查過」。

`load_elem` 使用 `v2` 而不是 `v1`，用資料相依表達「檢查在前」。`bce` 把檢查換成 `copy` 後，這條相依仍在，IR 看起來完好無缺，不變量卻已經沒有人負責維護。

換句話說，**分析結果是安全邊界的一部分**。一條標註範圍的規則，和一段手寫的邊界檢查需要同樣謹慎的審查。

## 案例一：expm1 忘了負零（2018）

`Math.expm1(x)` 計算 e^x - 1。V8 的型別推導認為它回傳「一般數字或 NaN」。

JavaScript 的數字有兩個零。V8 的 `PlainNumber` 型別**不包含** `-0`，而 `Math.expm1(-0)` 依規格要回傳 `-0`。於是編譯器相信結果不可能是 `-0`，把 `Object.is(Math.expm1(x), -0)` 摺疊成 `false`。實際結果是 `true`。

一個布林值推導錯誤，經過前面說的放大步驟，就能變成錯誤的索引範圍。

修正只有一行（[commit 56f7dda](https://crrev.com/56f7dda67fdc9777719f71225494033f03aecc96)，2018 年 9 月，`operation-typer.cc`）：

```diff
 Type OperationTyper::NumberExpm1(Type type) {
   DCHECK(type.Is(Type::Number()));
-  return Type::Union(Type::PlainNumber(), Type::NaN(), zone());
+  return Type::Number();
 }
```

故事還沒完。同一個知識在程式碼裡寫了兩份：`operation-typer.cc` 處理已經特化的節點，`typer.cc` 處理對內建函式的呼叫。九月的修正只改了前者。後者到十一月才修好，同一個 bug 編號，提交標題是「[Fix Math.expm1 builtin typing](https://crrev.com/76df2c50d0e37ab0c42d0d05a637afe999fffc49)」。

在 Node 26 上確認舊問題已經不在：

```js
// 用 node --allow-natives-syntax v8.js 執行
function isMinusZero(x) { return Object.is(Math.expm1(x), -0); }
%PrepareFunctionForOptimization(isMinusZero);
isMinusZero(0); isMinusZero(1);
%OptimizeFunctionOnNextCall(isMinusZero);
console.log("expm1(-0) 是 -0：", isMinusZero(-0));
let i = -Infinity;
i += Infinity;
console.log("-Infinity + Infinity =", i);
console.log('"abcd".lastIndexOf("") =', "abcd".lastIndexOf(""), "，長度 =", "abcd".length);
```

```
$ node --allow-natives-syntax v8.js
expm1(-0) 是 -0： true
-Infinity + Infinity = NaN
"abcd".lastIndexOf("") = 4 ，長度 = 4
```

`%` 開頭的是 V8 的測試用內建函式，要加旗標才能用，作用是強制把函式最佳化。

**教訓**：修 bug 時要問「同樣的假設還寫在哪裡」。值域裡的怪東西（`-0`、`NaN`、無限大）要逐一列出來，不能靠直覺。

順帶一提，玩具的 `lastIndexOf` 錯誤也有真實版本。2017 年 9 月的 [commit b8f144e](https://crrev.com/b8f144ec4fd1cd808f0d883668f355498b56d7fa) 把 `indexOf` 與 `lastIndexOf` 的上界從 `String::kMaxLength - 1.0` 改成 `String::kMaxLength`，提交訊息寫的就是 off by one。

## 案例二：無限大的迴圈變數（2019–2020）

這個案例更值得讀，因為**修了三次**。

V8 有一個函式 `TypeInductionVariablePhi`，專門推導迴圈變數的範圍（[Ch 10](./10-loop-canonical-scev.md) 說過歸納變數）。對 `for (i = a; i < b; i += c)`，若 `c` 不為負，`i` 的下界就是 `a` 的下界，上界由 `b` 與 `c` 決定。

它只處理「整數型別」。但 V8 內部這個型別**包含正負無限大**。而整數型別對加法並不封閉：

```js
-Infinity + Infinity   // NaN，而 NaN 不屬於整數型別
```

因此下面的迴圈，分析認為 `i` 是某個整數範圍，第一圈之後它其實是 NaN：

```js
for (var i = -Infinity; i < 0; i += Infinity) { }
```

| 時間 | 修正 | 結果 |
|---|---|---|
| 2019-12 | 檢查「初始值 + 增量」會不會是 NaN（[b8b6075](https://chromium.googlesource.com/v8/v8/+/b8b6075021ade0969c6b8de9459cd34163f7dbe1)） | 不夠。增量在迴圈中改變時，後面幾圈才變成 NaN |
| 2020-02-13 | 只要增量可能是無限大就放棄（[a2e971c](https://chromium.googlesource.com/v8/v8/+/a2e971c56d1c46f7c71ccaf33057057308cc8484)） | 擋住了 NaN，但改動時引入另一個錯誤 |
| 2020-02-19 | 移除有問題的捷徑：增量為零也可能改變型別（[68099bf](https://chromium.googlesource.com/v8/v8/+/68099bffaca0b4cfa10eb0178606aa55fd85d8ef)） | 完成，並加入額外的驗證 |

第一個版本對應 CVE-2019-13764。Google Project Zero 後來分析一份在外取得的攻擊程式，認為有證據顯示它在修補前就被使用過；分析修正時，他們又找到第一版沒擋住的變形（提交編號 1051017）。

**教訓**有三個：

1. **修正反例，不等於修正規則**。第一版修正擋住了回報者的那段程式，沒有回到「這個型別對加法封閉嗎」這個問題。
2. **精確的分析比保守的分析危險**。最後的做法是遇到可疑情況就退回較寬的型別，犧牲一點速度。
3. **安全修正本身也需要 fuzzing**。第二版是在大家都盯著這個函式的情況下，不小心引入新錯誤的。

## 防禦：每一層都假設上一層會失敗

### 第一層：不刪檢查，改成停機

2019 年 2 月，V8 改變了 `CheckBounds` 的處理方式（[Ch 33](./33-range-analysis-bce.md) 的消除在這裡刻意不做到底）。推導認為多餘的檢查**仍然保留**，只是失敗時不走 deopt，而是直接讓程序停下來。

玩具裡的 `policy="abort"` 就是這個做法，第三組輸入得到 `ABORT`，沒有資料外洩。

為什麼不走原本的 deopt？Deopt 需要保存狀態、限制前後的最佳化。既然相信它不會發生，就用成本最低的停機指令。如果真的發生，那表示編譯器自己的推導錯了，這時任何「繼續執行」都不可信。

這個防禦把一整類漏洞從「記憶體破壞」降級成「分頁當掉」，但不是萬靈丹。公開分析指出，當時仍有一些索引比較不經過 `CheckBounds`，而是一般的 `NumberLessThan` 節點，照樣可能被摺疊掉。V8 後來也補上了那些位置。

在現在的 V8 可以看到相關旗標，預設開啟：

```
$ node --v8-options | grep -A1 turbo-typer-hardening
  --turbo-typer-hardening (extra bounds checks to protect against some known typer mismatch exploit techniques (best effort))
        type: bool  default: --turbo-typer-hardening
```

注意官方自己的用詞：some、best effort。

### 第二層：把推導變成執行期斷言

除錯版本可以在每個節點後面插入檢查：「值真的在推導的範圍內嗎？」V8 的旗標叫 `--assert-types`。玩具的 `assert_types` 參數做同一件事，效果可以量化。用 10 萬個隨機程式比較：

```
fixed=False: 100000 次，差分抓到 834（其中越界 834），範圍斷言抓到 6711
fixed=True: 100000 次，差分抓到 0（其中越界 0），範圍斷言抓到 0
```

同樣的輸入，斷言抓到的次數是差分測試的 8 倍。原因是差分測試要等到錯誤一路傳到最後、改變結果，才看得見。斷言在**錯誤事實出現的當下**就報告。

這個 8 倍只適用於這個玩具和這個產生器，不能套到 V8。方向則是通用的：檢查點離錯誤源頭越近，fuzzer 越容易找到它。

### 第三層：fuzzing

[Fuzzilli](https://github.com/googleprojectzero/fuzzilli) 是 Project Zero 開發的 JavaScript 引擎 fuzzer。它不直接改 JavaScript 文字，而是在一種中間語言 FuzzIL 上做變異，再轉成 JavaScript。這樣每個變異後的程式仍然語法正確、變數先定義再使用。

它靠覆蓋率引導：觸發到新程式路徑的輸入會留下來繼續變異。和 [Ch 35](./35-compiler-fuzzing.md) 的 Csmith 相比，一個從零產生，一個從有趣的樣本演化。

### 第四層：假設漏洞存在，限制損害

V8 sandbox 的前提是：V8 heap 裡的記憶體**一定會**有一天被破壞。所以它把 heap 關在一塊約 1 TB 的虛擬位址空間裡，heap 內不放原始指標：

```
     沒有 sandbox                         有 sandbox
  heap 物件 → 64 位元指標 → 任何位址     heap 物件 → 40 位元位移 → 只到得了 sandbox 內
                                                  → 表格編號   → 查表才得到外部位址
```

攻擊者改掉位移，還是逃不出這個區域；要影響程序的其他部分，需要另外找一個 sandbox 的漏洞。V8 團隊的量測是一般負載約 1% 或更低的成本。

這是建置時決定的功能，不是每個使用 V8 的程式都有。本課安裝的 Node 就沒有開：

```
$ node -p 'process.config.variables.v8_enable_sandbox'
0
```

## 對比與取捨

| 防禦 | 擋住什麼 | 成本 | 擋不住什麼 |
|---|---|---|---|
| 更仔細的推導規則 | 單一 bug | 人力 | 下一個 bug |
| 保留檢查、失敗停機 | 推導錯誤導致的越界 | 每次存取多一次比較 | 沒有走這條路的存取 |
| 型別斷言 + fuzzing | 發布前找出 bug | 只在測試時付出 | 沒被產生器碰到的組合 |
| Sandbox | 破壞擴散到整個程序 | 官方量測約 1% | heap 內部的資料被竄改、sandbox 本身的漏洞 |
| 關閉 JIT | 整類編譯器漏洞 | 計算密集的程式明顯變慢 | 直譯器、GC、執行期函式的漏洞 |

為什麼不乾脆永遠不刪檢查？以陣列存取來說，V8 現在大致就是這樣做。比較加上預測正確的分支通常很便宜。真正貴的是它阻擋其他最佳化，例如 [Ch 15](./15-loop-vectorization-vplan.md) 的向量化，所以引擎仍會努力把檢查移到迴圈外。

## 踩雷集錦

1. **「刪掉邊界檢查的那個 pass 有 bug」**：多數情況它完全正確。要往回找是誰提供了錯誤的事實。
2. **「只差 1、只是正負零，影響不大」**：經過位移和乘法，任何非零誤差都能變成任意大小。
3. **「用 Rust 寫編譯器就安全了」**：它保護編譯器自己，不保護編譯器產生的機器碼。
4. **「重現的程式不再當掉，就是修好了」**：案例二的第一版修正就是這樣。要修的是規則的前提。
5. **「有 sandbox，JIT 漏洞就不用急著修」**：sandbox 是最後一道牆，而且你的執行環境可能根本沒開。

## 進階：從這裡往哪裡走

如果你在自己的專案裡寫範圍分析，這四件事的投資報酬率最高：

- **規則與運算放在一起**。同一個運算的語意、範圍規則、測試不要散在三個檔案。案例一就是散開造成的。
- **對小型別窮舉**。把位寬縮到 4 位元，列舉所有輸入區間與所有值，檢查結果確實落在推導範圍內。這在幾秒內就能跑完。
- **用 z3 證明傳遞函式**。[Ch 36](./36-translation-validation.md) 的方法可以直接套用：假設輸入在區間內，請 solver 找一個跑出輸出區間的反例。
- **預設放棄**。不確定時回傳「任何值」。精確度可以之後慢慢加，錯誤的精確度會變成漏洞。

## 動手練習

1. 把 `toyjit.py` 的 `policy` 改成 `"abort"` 再跑 `fuzz`，統計有幾次 `ABORT`、幾次越界。先猜結果。
2. 在 `ARITH` 加入 `"and": lambda a, b: a & b`，沿用「看四個角」的推導方式。這條規則對嗎？找一個輸入證明你的答案。
3. 替 `and` 寫一條正確的範圍規則。提示：先只處理兩邊都非負的情況，其餘回傳最寬的範圍。

<details>
<summary>第 2 題的答案</summary>

不對。四個角只對單調運算有效，`and` 不是單調的。`x` 在 [0, 4]、遮罩是 2 時，兩端算出 `0 & 2 = 0` 與 `4 & 2 = 0`，推導成 [0, 0]。但 `2 & 2 = 2`。

即使 `last_index` 已經修好（`fixed=True`），程式 `max(lastIndexOf, 0) & 2` 配上 `s="aba"`、`pat="a"`，`assert_types` 仍會報告 `v2 = 2，推導卻是 [0, 0]`。再乘 3，刪掉檢查的版本會讀到 `SECRET-2`，直譯器則回答 `undefined`。

</details>

## 本章重點整理

- JIT 範圍漏洞的結構是：錯誤的事實，被正確的最佳化拿去刪掉必要的檢查。
- 誤差的大小不重要。傳播規則會把「差 1」變成攻擊者決定的距離。
- 值域的邊界（空字串、`-0`、`NaN`、無限大）是錯誤的主要來源。
- 有效的防禦是多層的：保留檢查、執行期斷言加 fuzzing、限制破壞範圍。每一層都假設前一層會失敗。

## 自我檢核

- [ ] 不看筆記，畫出從「推導錯誤」到「越界讀取」的四個階段，指出哪一個階段真的有錯。
- [ ] 為什麼右移再乘法能放大誤差？換成別的運算組合做得到嗎？
- [ ] 向同事解釋：為什麼失敗時選擇停機，而不是 deopt？
- [ ] 案例二為什麼要修三次？如果你是第一版的 reviewer，你會問什麼？
- [ ] 型別斷言為什麼比差分測試更早發現問題？它的代價是什麼？

## 延伸閱讀

### 技術文章

- **[In-the-Wild Series: Chrome Infinity Bug](https://googleprojectzero.blogspot.com/2021/01/in-wild-series-chrome-infinity-bug.html)** — Sergei Glazunov（Google Project Zero，2021）
  - **讀哪裡**：「Brief introduction to typer bugs」、「Induction variable analysis」，以及 Patch 1 到 3 三節。
  - **學到什麼**：案例二的完整始末，尤其是每一版修正為什麼不夠。
  - **前提**：Ch 10 的歸納變數、Ch 33 的範圍分析。
- **[Circumventing Chrome's hardening of typer bugs](https://doar-e.github.io/blog/2019/05/09/circumventing-chromes-hardening-of-typer-bugs/)** — Jeremy Fetiveau（Diary of a reverse-engineer，2019）
  - **讀哪裡**：前半「Introduction of aborting bound checks」，看停機檢查加在哪個階段。
  - **學到什麼**：單一緩解措施為什麼不足，防禦要涵蓋所有等價的檢查形式。文中針對的是 2019 年的舊版 V8。
- **[The V8 Sandbox](https://v8.dev/blog/sandbox)** — Samuel Groß（V8 Blog，2024）
  - **讀哪裡**：「Motivation」說明為什麼記憶體安全語言與硬體標記都不夠；「Performance」與「Testing」說明成本與驗證方式。
  - **為什麼值得讀**：作者是設計者，本章的統計數字出自這篇。

### 原始碼與工具

- **[Fuzzilli](https://github.com/googleprojectzero/fuzzilli)** — Google Project Zero
  - **讀哪裡**：README 的「Concept」與 `Docs/HowFuzzilliWorks.md`。
  - **學到什麼**：為什麼要設計中間語言再變異，而不是直接改原始碼。

### 論文

- **[FUZZILLI: Fuzzing for JavaScript JIT Compiler Vulnerabilities](https://www.ndss-symposium.org/ndss-paper/fuzzilli-fuzzing-for-javascript-jit-compiler-vulnerabilities/)** — Groß 等，NDSS（2023）
  - **核心貢獻**：說明 JIT 漏洞的特性，以及針對 JIT 觸發條件設計的變異策略。
  - **讀哪裡**：背景與 FuzzIL 設計兩節；評估可以略讀。

這一章的問題是編譯器推導錯誤。下一章更棘手：編譯器推導完全正確，程式的安全性還是被最佳化掉了。

→ [Ch 38 — 最佳化破壞安全性：消失的 memset、constant-time、Spectre](./38-optimization-vs-security.md)

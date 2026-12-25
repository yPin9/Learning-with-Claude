# Ch 16 — SLP 向量化

> **目標**：看到一段沒有迴圈的重複運算時，能預測編譯器會不會把它合併成向量指令，並用 remark 和成本數字說明為什麼。

> **環境**：LLVM/clang 23.1.8，WSL2 Ubuntu 22.04，Ryzen 7 5700G（AVX2）。指令都先執行過 `source ~/advopt/env.sh`。除錯輸出用 [Ch 15](./15-loop-vectorization-vplan.md) 編的 `opt-vplan`，沒編也能跟著讀。

## 為什麼需要這個？

[Ch 15](./15-loop-vectorization-vplan.md) 的向量化器把「同一條敘述的相鄰迭代」合在一起。沒有迴圈，它就無事可做。但下面這種程式碼到處都是：

```c
r[0] = a[0] + b[0];
r[1] = a[1] + b[1];
r[2] = a[2] + b[2];
r[3] = a[3] + b[3];
```

圖形、音訊、密碼學與影像程式常把小向量的四個分量攤開來寫。平行度明明就在那裡，只是排成直的，不是排成圈。

2000 年，MIT 的 Larsen 和 Amarasinghe 把這種平行度命名為 **SLP（superword level parallelism，超字組平行度）**：把幾個同構的純量運算，包進一個寬暫存器裡同時執行。他們的演算法從相鄰的記憶體存取開始找。LLVM 的 `SLPVectorizer` 是後來的變體，原始碼檔頭寫明靈感來自 GCC 的「Loop-Aware SLP」。

## 先建立直覺

想像收拾四份一模一樣的外帶：每份都是「拿盒子、裝飯、放菜、蓋蓋子」。有經驗的人會一次拿四個盒子，每一步對四份一起做。

SLP 向量化器也這樣找工作，但它是**從成品往回看**：先看到四個相鄰的盒子要出貨，再問「它們的上一步是不是同一種動作？」一路問到原料。

```
 store r[0]   store r[1]   store r[2]   store r[3]     ← 種子（seed）
     │            │            │            │
   fadd         fadd         fadd         fadd          ← 同一種運算，合併
   ╱  ╲         ╱  ╲         ╱  ╲         ╱  ╲
 a[0] b[0]    a[1] b[1]    a[2] b[2]    a[3] b[3]       ← 位址相鄰，合併
```

每一橫排叫一個 **bundle（束）**，bundle 裡的每個位置叫一條 **lane（通道）**。整棵結構叫 SLP tree。

外帶的比喻在一個地方會失準：如果四份的原料放在四個不同的櫃子，光是把原料湊齊就要花時間。編譯器要把這筆「湊齊」的費用也算進去，這是本章後半的主題。

## 成功的例子

存成 `slp.c`，先看兩個：

```c
void add4(float *restrict r, const float *a, const float *b) {
    r[0] = a[0] + b[0];
    r[1] = a[1] + b[1];
    r[2] = a[2] + b[2];
    r[3] = a[3] + b[3];
}

void addsub4(float *restrict r, const float *a, const float *b) {
    r[0] = a[0] - b[0];
    r[1] = a[1] + b[1];
    r[2] = a[2] - b[2];
    r[3] = a[3] + b[3];
}
```

```bash
clang -O2 -march=znver3 -S slp.c -Rpass=slp-vectorizer -Rpass-missed=slp-vectorizer
```

```
remark: Stores SLP vectorized with cost -12 and with tree size 4
```

兩個函式各得到一則相同的訊息。組語：

```asm
add4:
	vmovups	(%rsi), %xmm0
	vaddps	(%rdx), %xmm0, %xmm0
	vmovups	%xmm0, (%rdi)
	retq
addsub4:
	vmovups	(%rsi), %xmm0
	vaddsubps	(%rdx), %xmm0, %xmm0
	vmovups	%xmm0, (%rdi)
	retq
```

`addsub4` 的四條 lane 不是同一種運算，一減一加交錯。SLP 允許一個 bundle 混用兩種 opcode（alternate opcode）：兩種都算，再用 shuffle 挑出需要的 lane。x86 剛好有 `addsubps` 可以一次做完，成本模型認得它，所以沒有額外費用。

## 底層機制：從種子到向量

```
 1. 收集種子     同一個基本區塊裡，位址相鄰的 store；沒有 store 就找 reduction 的根
        │
 2. 往上長樹     對 bundle 的每個運算元，組成下一個 bundle
        │          ├ 同一種指令、可以一起排程 → Vectorize，繼續往上
        │          └ 湊不起來                 → Gather，這條枝到此為止
 3. 算總成本     每個節點「向量成本 − 純量成本」加總，再加上 extract 的費用
        │
 4. 總成本 < 0  → 改寫；否則 → 放棄，換短一點的種子或下一組
```

### 種子

`runImpl` 逐一走訪基本區塊，依序嘗試三類起點：相鄰的 store、reduction 與 phi 等可以當根的指令，以及 GEP 的索引計算。

Store 是最好的種子，因為它同時告訴編譯器「這些值要放在一起」和「放的順序」。

### 長樹

往上走一步時，要檢查這一束是否：

- 是同一種指令（或兩種交錯），型別相同；
- 彼此沒有相依，可以挪到同一個位置一起執行。原始碼稱為「schedule 這個 bundle」；
- 如果是 load，位址要相鄰，順序顛倒則需要 shuffle。

加法和乘法有交換律。`a[0]+b[0]` 和 `b[1]+a[1]` 的左右不一致，SLP 會往上多看幾層，把左右換到最合適的位置。

### 算成本

用 `opt-vplan` 印出 `add4` 的計算過程（`llvm-extract -func=add4` 先取出單一函式）：

```bash
LVDEBUG=SLP ~/advopt/opt-vplan/opt-vplan -passes='default<O2>' -disable-output add4.ll
```

```
SLP: Calculating cost for tree of size 4.
SLP: Adding cost -3 for bundle Idx: 0, n=4 [  store float %6, ptr %0, ...
SLP: Adding cost -3 for bundle Idx: 1, n=4 [  %6 = fadd float %4, %5, ...
SLP: Adding cost -3 for bundle Idx: 2, n=4 [  %4 = load float, ptr %1, ...
SLP: Adding cost -3 for bundle Idx: 3, n=4 [  %5 = load float, ptr %2, ...
SLP: Extract Cost = 0.
SLP: Total Cost = -12.
```

每一束原本 4 條純量指令，換成 1 條向量指令，省 3 分。四束共省 12 分，這就是 remark 裡的 `cost -12`。負數代表變便宜。

### Gather：湊齊原料的費用

四個來源互不相干時：

```c
void gather4(float *restrict r, const float *a, const float *b,
             const float *c, const float *d) {
    r[0] = a[0] + 1.0f;
    r[1] = b[7] + 2.0f;
    r[2] = c[3] + 3.0f;
    r[3] = d[9] + 4.0f;
}
```

```
SLP: Adding cost -3 for bundle Idx: 0, n=4 [  store ...
SLP: Adding cost -3 for bundle Idx: 1, n=4 [  %7 = fadd ...
SLP: Adding cost 3 for bundle Idx: 2, n=4 [  %6 = load ...
SLP: Adding cost 0 for bundle Idx: 3, n=4 [float 1.000000e+00, ...
SLP: Total Cost = -3.
```

第 2 束的四個 load 不相鄰，變成 **gather 節點**：四個值還是各自載入，再一個一個塞進向量，花 3 分。第 3 束是常數，可以整組放在唯讀資料區，所以不用錢。總分仍是負的，於是照做：

```asm
	vmovss	(%rsi), %xmm0
	vinsertps	$16, 28(%rdx), %xmm0, %xmm0
	vinsertps	$32, 12(%rcx), %xmm0, %xmm0
	vinsertps	$48, 36(%r8), %xmm0, %xmm0
	vaddps	.LCPI4_0(%rip), %xmm0, %xmm0
	vmovups	%xmm0, (%rdi)
```

注意這裡的 gather 是 SLP 的術語，意思是「把散落的純量收集成向量」，不是 AVX2 的 `vgatherdps` 指令。

如果只是順序不對，費用低得多。把載入順序寫成 `a[3], a[2], a[1], a[0]`，SLP 會整組載入再倒轉，總成本 -11，只比 `add4` 多 1 分：

```asm
	vpermilps	$27, (%rsi), %xmm0      # xmm0 = mem[3,2,1,0]
```

### Extract：結果還有別人要用

```c
float leak4(float *restrict r, const float *a, const float *b) {
    float t0 = a[0] * b[0], t1 = a[1] * b[1];
    float t2 = a[2] * b[2], t3 = a[3] * b[3];
    r[0] = t0; r[1] = t1; r[2] = t2; r[3] = t3;
    return t2;                 /* t2 在樹的外面還有使用者 */
}
```

```
SLP: Extract Cost = 1.
SLP: Total Cost = -11.
```

`t2` 現在住在向量的第 2 條 lane，要回傳就得取出來。這裡只多 1 分，無傷大雅。但如果每個中間值都有外部使用者，extract 費用就會吃掉全部收益。

## 失敗的例子

### 失敗一：可能重疊

拿掉 `add4` 的 `restrict`：

```c
void add4_alias(float *r, const float *a, const float *b) { /* 內容相同 */ }
```

```
remark: Cannot SLP vectorize list: vectorization was impossible with available vectorization factors
```

組語退回 4 組純量的載入、加法、寫入。原因是 `r[0]` 可能就是 `a[1]`。合併之後，四個 load 會排在四個 store 之前，讀到的值就不同了。

迴圈向量化器遇到同樣的問題會產生 runtime check。SLP 在 23.1.8 沒有這個機制，原始碼裡找不到相關的程式。原因不難理解：迴圈可以把一次檢查的費用攤在很多圈上，四條敘述攤不掉。

所以 **`restrict` 對 SLP 比對迴圈向量化更關鍵**。不想給承諾的話，也可以改寫成「先全部讀完，再全部寫」：

```c
void add4_load_first(float *r, const float *a, const float *b) {
    float t0 = a[0] + b[0], t1 = a[1] + b[1];
    float t2 = a[2] + b[2], t3 = a[3] + b[3];
    r[0] = t0; r[1] = t1; r[2] = t2; r[3] = t3;
}
```

它編出來的組語和 `add4` 一模一樣，而且不需要任何保證。原理是把順序問題在原始碼裡先解決掉。代價是語意變了：重疊時，這一版和原版的結果不同。你得確認呼叫端要的是哪一種。

### 失敗二：每條 lane 做不同的事

```c
void mixed(int32_t *restrict r, const int32_t *a, int32_t k) {
    r[0] = a[0] + k;
    r[1] = a[5] * k;
    r[2] = a[9] >> 3;
    r[3] = a[2] / 7;
}
```

這個函式沒有任何 remark。從除錯輸出可以看到它試過兩兩一組，其中 `add` 配 `mul` 的一組：

```
SLP: Adding cost -1 for bundle Idx: 0, n=2 [  store i32 %5, ...
SLP: Adding cost 2 for bundle Idx: 1, n=2 [  %5 = add nsw i32 %4, %2, ..].
SLP: Adding cost 2 for bundle Idx: 2, n=2 [  %4 = load i32, ...
SLP: Adding cost 2 for bundle Idx: 3, n=2 [i32 %2, ..].
```

唯一省錢的是 store。兩種運算各算一次再挑選要 2 分，不相鄰的 load 要 2 分，把 `k` 複製成向量再 2 分。加起來是正的，放棄。

**沒有 remark 也是一種結果**。不是每個失敗都會留下紀錄。

### 失敗三：剛好打平

複數乘法回傳兩個 `double`：

```c
struct cplx { double re, im; };
struct cplx cmul(struct cplx x, struct cplx y) {
    struct cplx z = { x.re * y.re - x.im * y.im, x.re * y.im + x.im * y.re };
    return z;
}
```

```
remark: List vectorization was possible but not beneficial with cost 0 >= 0
```

合法，但省下的和 shuffle 花掉的剛好相等。規則是總成本必須**小於** 0 才動手。`-mllvm -slp-threshold=N` 可以調整門檻，適合實驗，不適合放進正式的建置設定：那會影響整個編譯單元。

## Reduction：沒有 store 的種子

內積的結果只有一個數，沒有四個相鄰的 store 可以當種子。SLP 會改從那一串加法的根開始：

```c
int32_t dot8(const int16_t *a, const int16_t *b) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3]
         + a[4]*b[4] + a[5]*b[5] + a[6]*b[6] + a[7]*b[7];
}
```

```
remark: Vectorized horizontal reduction with cost -16 and with tree size 5
```

```asm
	vmovdqu	(%rsi), %xmm0
	vpmaddwd	(%rdi), %xmm0, %xmm0        # 8 個乘法，相鄰兩兩相加
	vpshufd	$238, %xmm0, %xmm1
	vpaddd	%xmm1, %xmm0, %xmm0          # 4 個變 2 個
	vpshufd	$85, %xmm0, %xmm1
	vpaddd	%xmm1, %xmm0, %xmm0          # 2 個變 1 個
	vmovd	%xmm0, %eax
```

8 個乘法和 7 個加法變成 7 條指令。最後「對折、相加」的動作叫水平加總（horizontal reduction）。

換成 `float` 呢？

```c
float fdot4(const float *a, const float *b) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3];
}
```

失敗。第一個原因和 [Ch 15](./15-loop-vectorization-vplan.md) 相同：對折相加改變了加法順序。那就加上 `#pragma clang fp reassociate(on)`。結果**還是失敗**，組語仍是一串 `vfmadd`。

第二個原因藏在 FMA。clang 預設允許把 `a*b + c` 縮成一個 `llvm.fmuladd`，而且在前端就先縮了。等 SLP 上場時，「一串加法」已經變成「一串乘加」，它認不出這是可以對折的 reduction。把縮寫也關掉：

```c
float dot4(const float *a, const float *b) {
#pragma clang fp reassociate(on) contract(off)
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3];
}
```

```
remark: Vectorized horizontal reduction with cost -6 and with tree size 3
```

```asm
	vmovups	(%rdi), %xmm0
	vmulps	(%rsi), %xmm0, %xmm0
	vshufpd	$1, %xmm0, %xmm0, %xmm1
	vaddps	%xmm1, %xmm0, %xmm0
	vmovshdup	%xmm0, %xmm1
	vaddss	%xmm1, %xmm0, %xmm0
```

一個本來有益的最佳化，把另一個最佳化需要的形狀弄不見了。這種衝突在 [Ch 23 — Phase ordering](./23-phase-ordering.md) 會變成主題。

## 和迴圈向量化怎麼分工

管線裡的順序是：先迴圈向量化，再做一些清理，然後 SLP。兩者看的方向不同：

```
              lane 0   lane 1   lane 2   lane 3
 迭代 i        S1       S2       S3       S4      ← SLP 橫著合併
 迭代 i+1      S1       S2       S3       S4
 迭代 i+2      S1       S2       S3       S4
               ↑
               迴圈向量化直著合併同一條敘述
```

直的走不通時，橫的可能走得通。像素濾波器就是典型例子：

```c
struct rgba { float c[4]; };
void iir(struct rgba *restrict out, const struct rgba *in, int n, float k) {
    struct rgba s = {{0, 0, 0, 0}};
    for (int i = 0; i < n; i++) {
        s.c[0] = s.c[0] * k + in[i].c[0];
        s.c[1] = s.c[1] * k + in[i].c[1];
        s.c[2] = s.c[2] * k + in[i].c[2];
        s.c[3] = s.c[3] * k + in[i].c[3];
        out[i] = s;
    }
}
```

每一圈都用到上一圈的 `s`，距離是 1，迴圈向量化器放棄：

```
remark: loop not vectorized: value that could not be identified as reduction is used outside the loop
```

但同一圈內的四個色版互不相干，SLP 接手：

```
remark: Stores SLP vectorized with cost -17 and with tree size 7
```

迴圈核心變成一條 `vfmadd213ps` 加一條寫入。用 `-fno-slp-vectorize` 編出對照組，512 個像素、資料在 L1 內，9 次取最小：

| 版本 | ns / 像素 |
|---|---|
| `-fno-slp-vectorize` | 1.45 |
| 預設 | 0.89 |

只快 1.6 倍，不是四倍；而整個測試程式的指令數少了 3.6 倍。因為每圈仍要等上一圈的 `vfmadd` 完成，這條相依鏈沒有變短。純量版的四條鏈本來就能在 CPU 裡並行，SLP 省下的是指令數與執行單元。

反過來，次數很少的迴圈會先被完全展開，於是變成 SLP 的工作：

```c
for (int i = 0; i < 4; i++)
    r[i] = a[i] + b[i];
```

```
remark: completely unrolled loop with 4 iterations [-Rpass=loop-unroll]
```

最後的組語和手寫四行的 `add4` 完全相同。所以**不必為了 SLP 手動展開小迴圈**，寫成迴圈比較好讀，結果一樣。

## 對比與取捨

| | 迴圈向量化 | SLP |
|---|---|---|
| 平行度來源 | 相鄰迭代的同一條敘述 | 同一段直線碼的相似敘述 |
| 起點 | 迴圈與歸納變數 | 相鄰 store、reduction 的根 |
| 別名不明時 | 產生 runtime check | 放棄 |
| 資料不相鄰時 | gather/scatter、shuffle | 逐個插入，算進成本 |
| 收益規模 | 隨迭代數增加 | 每次執行固定一小筆 |
| 典型程式 | 大陣列 | 小向量、結構欄位、展開後的核心 |

為什麼不用一個演算法統一處理？兩者需要的資訊差很多：迴圈向量化要推理「所有迭代」，SLP 只看眼前的指令。LLVM 的 VPlan 設計文件把納入 SLP 列為長期方向，但在 23.1.8 仍是兩個 pass。

## 踩雷集錦

1. **「四行對齊的程式碼一定會合併」**：可能重疊就不行。先檢查指標有沒有 `restrict`，再看其他原因。
2. **「有 `-ffast-math` 或 reassociate 就能向量化內積」**：本章的 `fdot4` 證明不夠，提早形成的 `fmuladd` 也會擋路。
3. **「SLP 的 gather 就是 `vgather` 指令」**：不是，它代表逐一插入。看到 cost 裡有正數，通常就是它。
4. **「remark 說 vectorized 就變快」**：成本模型看不到相依鏈和 cache。`iir` 的指令少了 3.6 倍，時間只快 1.6 倍。
5. **「沒有 remark 代表沒有嘗試」**：`mixed` 試過多種組合都不划算，只是沒有回報。

## 進階：再往深一層

**重新排列資料來幫 SLP**。如果你的結構是 `{x, y, z, w}`，SLP 很容易成功；如果是 `{x, id, y, flag, z}`，欄位不相鄰，它就要付 gather 的費用。把一起用的欄位放在一起，同時改善 cache 與 SLP，這是 [Ch 17](./17-cache-data-layout.md) 的主題。

**逆向時的線索**。原始碼寫了四個獨立的賦值，binary 裡可能只有一條 `movups`。反編譯器常把它顯示成一次 16 bytes 的複製，欄位邊界就看不見了。結構初始化尤其明顯：四個 `int` 欄位設成常數，會變成從唯讀區載入一塊 16 bytes 的資料。遇到這種寫入，記得檢查常數區的內容，把欄位還原回來。

**搜尋的極限**。SLP 是貪婪演算法：從種子一路往上，不回頭比較其他分組方式。`-mllvm -slp-recursion-max-depth`（預設 12）和 `-slp-schedule-budget` 這類旗標限制了它花的時間。找最佳分組的研究很多，但編譯時間是硬限制。

## 動手練習

1. 把 `gather4` 的常數 `1.0f` 到 `4.0f` 換成四個 `float` 參數。先算出新的總成本，再用 remark 驗證。
2. 把 `leak4` 改成回傳 `t0 + t1 + t2 + t3`。猜 Extract Cost 會變成多少？還會向量化嗎？
3. 寫 `r[i] = a[i] + b[i]` 共 3 行、5 行、8 行三種版本，看組語用了多寬的暫存器、剩下的怎麼處理。
4. 對 `iir` 加上 `-Rpass-analysis=loop-vectorize`，讀懂訊息後，說明改哪裡能讓迴圈向量化成立（提示：交換「像素」與「色版」誰在內層有用嗎？）。

## 本章重點整理

- SLP 從相鄰的 store 或 reduction 的根出發，沿著運算元往上長樹，合併同構的純量指令。
- 總成本 = 各節點省下的 + gather 的費用 + extract 的費用，小於 0 才改寫。
- SLP 不產生 runtime check，所以別名不明是最常見的失敗原因。
- 迴圈向量化先做，SLP 後做；它們處理的是兩個方向的平行度，互相補位。

## 自我檢核

- [ ] 不看圖，畫出 `r[0..3] = a[0..3] * b[0..3] + c[0..3]` 的 SLP tree，並估算總成本
- [ ] 為什麼 SLP 遇到別名不明就放棄，迴圈向量化器卻不會？
- [ ] 用自己的話解釋：FMA 為什麼會妨礙浮點內積的 SLP？
- [ ] 同事手動把 4 次的小迴圈展開「幫編譯器」，你怎麼回應？
- [ ] 想一個你見過的結構，哪些欄位一起使用卻不相鄰？

## 延伸閱讀

### 論文

- **[Exploiting Superword Level Parallelism with Multimedia Instruction Sets](https://commit.csail.mit.edu/papers/2000/SLP-PLDI-2000.pdf)** — Larsen、Amarasinghe，PLDI（2000）
  - **核心貢獻**：提出 SLP 的概念與第一個完整演算法，證明不靠迴圈相依性分析也能大量取得 SIMD 平行度
  - **讀哪裡**：2.1 節的定義、3.4 到 3.7 節的演算法（找相鄰存取、擴充、合併、排程）；第 6 節談硬體支援可以跳過
  - **和本章的關聯**：LLVM 是由下往上長樹，這篇是由種子雙向擴充。比較兩者，會更清楚種子的角色
  - **前提知識**：def-use 關係與基本區塊（[Ch 4](./04-cfg-dominance-ssa.md)）

### 官方文件

- **[Auto-Vectorization in LLVM — The SLP Vectorizer](https://llvm.org/docs/Vectorizers.html)**
  - **讀哪裡**：「The SLP Vectorizer」一節，以及緊接著的「The Sandbox Vectorizer」
  - **能學到什麼**：官方的範例與開關，並知道 LLVM 正在實驗另一套 SLP 架構
  - **前提知識**：讀過本章即可

### 原始碼

- **[SLPVectorizer.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Transforms/Vectorize/SLPVectorizer.cpp)**
  - **讀哪裡**：檔案有三萬多行，從 `SLPVectorizerPass::runImpl` 開始，再看 `enum EntryState` 的註解
  - **能學到什麼**：一個樹節點有哪些狀態，種子的嘗試順序
  - **前提知識**：[Ch 9](./09-first-llvm-pass.md) 的 pass 結構

兩種向量化都假設資料已經在手邊。真實程式的時間，常常花在等資料從記憶體過來。

→ [Ch 17 — Cache、資料佈局與 prefetch](./17-cache-data-layout.md)

# 練習 A — 物件 introspection：用 d8 拆解 V8 物件

> **目標**：把 Ch 0–8 學到的物件模型（值表示、Map、轉移、elements kind、ArrayBuffer、GC）全部串成一套**可重用的 introspection 工具**。完成後你能：拿到任何 JS 值就說出它的記憶體表示、親手在 gdb 裡算出物件各欄位、並預測 elements kind / Map 的轉移。這是做後面所有原語（Part 4）之前的手感基本功。

## 背景與動機

真實的 V8 利用開發，第一件事永遠是 **introspection**：在動手改任何東西之前，你得先能**看懂**記憶體裡躺著什麼。職業研究者打開一個新目標，會先寫一組小工具把「JS 值 ↔ 記憶體位元組」的對照建立起來，確認自己對這個 build 的佈局假設正確（版本、是否開 pointer compression、是否開 sandbox 都會改變佈局）。

這個練習不要求你找 bug、不要求任何利用。它要求你做到一件事：**對你自己 build 的 d8，建立一套能把物件拆到骨頭的工具與筆記。** 做過一遍，Part 2 之後的 bug 你才看得懂它到底破壞了哪個欄位。

> **環境提醒**：本練習假設你已照 [Ch 0](./00-environment-setup.md) build 好 debug `d8`（`v8_enable_object_print=true`、關 sandbox 便於 learning），並載入 `tools/gdbinit` 取得 `job` 指令。以下所有 gdb 輸出格式為**示意**，實際位址每次不同；本寫作環境未實跑 d8，請以你機器上的輸出為準。

## 任務規格

做出兩個交付物：

**交付物一：`introspect.js`** — 一個純 JS 的工具檔，提供：

- `d2u(d)` / `u2d(u)`：double ↔ 64-bit 位元互轉（Ch 3）。
- `hex(x)`：把數字印成固定寬度十六進位字串。
- `describe(v)`：對任一 JS 值，印出你**從語言層面能判斷的**表示資訊——它是不是 Smi（整數且在 ±2³⁰ 內）、是不是會變 HeapNumber（超範圍或非整數）、若是陣列印出目前「推測的 elements kind」（靠你自己的邏輯推，不靠 natives）。
- `kindProbe(arr)`：對一個陣列做一連串操作（塞 double、戳洞、塞物件），每步用 `%DebugPrint` 印出，讓你**對照驗證**你 `describe` 的推測對不對。

**交付物二：`LAYOUT.md`** — 一份你**親手在 gdb 裡量出來**的筆記，對你的 build 記錄：

- 一個普通物件 `{x:1, y:2}` 的完整欄位 dump（Map / properties / elements / in-object 各在哪個 offset、值是什麼）。
- 一個 `PACKED_DOUBLE_ELEMENTS` 陣列 `[1.1, 2.2]` 的 elements backing store dump，並驗證 `1.1` 的 raw bits == `d2u(1.1)`。
- 一個 `JSArrayBuffer` + `Float64Array` 的欄位 dump，標出 backing store 的位址在 cage 內還是 cage 外。

限制：

- `introspect.js` 的 `describe` **不准用 `%DebugPrint` 或任何 natives syntax** 做判斷（那是 `kindProbe` 用來「對答案」的）。`describe` 必須只靠 ECMAScript 可觀察的行為推理。
- `LAYOUT.md` 的每個 offset **必須是你實測量出來的**，不准抄別人 writeup 的硬編 offset（版本不同會錯）。量不出來的就寫「未能驗證」。

## 期望輸出範例

`describe` 的預期行為（數值為示意）：

```
> describe(3)
Smi   value=3            （整數，|v|<2^30，LSB tag=0，gdb 槽會是 0x6）
> describe(2**40)
HeapNumber            （超過 Smi 範圍 → heap 上的 double）
> describe(1.5)
HeapNumber            （非整數 → double）
> describe([1,2,3])
JSArray  guess=PACKED_SMI_ELEMENTS   len=3
> describe([1,2.5,3])
JSArray  guess=PACKED_DOUBLE_ELEMENTS len=3  （字面量含 double）
```

`kindProbe` 的預期（對照用，示意）：

```
> kindProbe([1,2,3])
step0 init      : PACKED_SMI_ELEMENTS
step1 a[0]=1.5  : PACKED_DOUBLE_ELEMENTS
step2 a[10]=7   : HOLEY_DOUBLE_ELEMENTS
step3 a[1]={}   : HOLEY_ELEMENTS
step4 a[1]=1    : HOLEY_ELEMENTS   ← 單向！沒有滑回去
```

## 如果你卡住了

1. **`describe` 的 Smi 判斷**：Smi 條件是「整數 **且** 落在 31-bit 有號範圍」。用 `Number.isInteger(v)` 配合範圍比較；邊界是 ±2³⁰ 附近（想清楚 31-bit 有號的上下界各是多少，別直接寫 2³¹）。
2. **推測 elements kind**：你無法從純 JS 直接讀 kind，但可以**追蹤**——記住晶格單向，從字面量內容定初始 kind，再根據之後的操作「只升不降」地更新你的推測。`kindProbe` 就是用來驗證你的追蹤邏輯對不對。
3. **gdb 裡 offset 全錯位**：十之八九是忘了減 tag（HeapObject 要 `-1`）或忘了 pointer compression（看到的是壓縮值，高位是 cage base）。回 [Ch 3](./03-value-representation.md) 的「算 offset 忘了減 tag」踩雷。
4. **分不清 backing store 在不在 cage**：比較 backing store 位址的高 32 位和物件位址的高 32 位（cage base）。相同 → cage 內（一般陣列 elements）；不同／是個看起來不像壓縮值的完整 64-bit → cage 外（ArrayBuffer backing store）。
5. **物件 dump 時位址一直變**：你在 `%DebugPrint` 和實際 `x/` 之間可能跑了 GC。用 `%DebugPrint` 後立刻 `%SystemBreak()` 進 gdb，不要在中間做會配置記憶體的事。

## 實作步驟建議

### Step 1：`d2u`/`u2d`/`hex` 基礎工具
用 `ArrayBuffer(8)` + `Float64Array` + `BigUint64Array` 共享做轉換（Ch 3、Ch 7）。先確認 `d2u(1.1)` 印出 `0x3ff199999999999a`。

### Step 2：`describe` 的值分類
處理 Smi / HeapNumber / 各種 HeapObject（陣列、物件、字串、函式）。數字走 Smi-範圍判斷；陣列另外推測 elements kind。

### Step 3：`describe` 的 elements-kind 追蹤邏輯
從字面量內容定初始 kind，寫一個「只升不降」的更新函式，供後續手動呼叫（或在 `kindProbe` 裡用）。

### Step 4：`kindProbe` 對照驗證
對同一陣列跑 init → 塞 double → 戳洞 → 塞物件 → 塞回整數五步，每步 `%DebugPrint`，把你推測的 kind 和 V8 實際印的 kind 並排，確認一致（尤其最後一步的「不回退」）。

### Step 5：`LAYOUT.md` 的 gdb 實測
對 `{x:1,y:2}`、`[1.1,2.2]`、`ArrayBuffer+Float64Array` 三個目標，`%DebugPrint` + `%SystemBreak()` 進 gdb，用 `job`（吃 tag）和 `x/Ngx`（記得減 tag）量每個欄位，寫進筆記。每個 offset 標上「實測」或「未能驗證」。

## 完整參考解答

**寫完再看！** 尤其 `describe` 的 kind 追蹤邏輯，自己先推一遍才有收穫。

<details>
<summary>點開參考實作（introspect.js）</summary>

```js
// introspect.js  —  d8 --allow-natives-syntax introspect.js
// 純 introspection 工具；describe() 不依賴 natives，kindProbe() 用 natives 對答案。

// ---- Step 1：double ↔ bits ----
const _buf = new ArrayBuffer(8);
const _f64 = new Float64Array(_buf);
const _u64 = new BigUint64Array(_buf);
function d2u(d) { _f64[0] = d; return _u64[0]; }        // double → u64
function u2d(u) { _u64[0] = BigInt(u); return _f64[0]; } // u64 → double
function hex(x) {
  let b = (typeof x === 'bigint') ? x : BigInt(x);
  return '0x' + b.toString(16).padStart(16, '0');
}

// ---- Smi 範圍：31-bit 有號 ----
const SMI_MAX = (1 << 30) - 1;   // 1073741823
const SMI_MIN = -(1 << 30);      // -1073741824
function isSmi(v) {
  // Smi 條件：整數、非 -0（-0 要 double 才能表示）、落在 31-bit 有號範圍
  return Number.isInteger(v) && !Object.is(v, -0)
      && v >= SMI_MIN && v <= SMI_MAX;
}

// ---- Step 3：elements kind 追蹤（只升不降的晶格）----
// 用序號表示晶格高度，數字越大越一般。
const KIND = {
  PACKED_SMI: 0, HOLEY_SMI: 1,
  PACKED_DOUBLE: 2, HOLEY_DOUBLE: 3,
  PACKED: 4, HOLEY: 5,
};
const KIND_NAME = Object.fromEntries(Object.entries(KIND).map(([k,v])=>[v,k+'_ELEMENTS']));

function initKindFromLiteral(arr) {
  let k = KIND.PACKED_SMI;
  for (const el of arr) k = raise(k, kindForValue(el));
  return k;
}
// 塞一個值會把 kind 抬到至少這個高度（不含 holey 維度，holey 另外加）
function kindForValue(v) {
  if (typeof v === 'number') {
    if (Number.isInteger(v) && !Object.is(v, -0) && v >= SMI_MIN && v <= SMI_MAX)
      return KIND.PACKED_SMI;
    return KIND.PACKED_DOUBLE;   // 非整數 / -0 / 超範圍 → double
  }
  return KIND.PACKED;            // 物件 / 字串 / undefined 等 → 最一般
}
function holeyOf(k) {           // 把 packed 等級轉成對應 holey 等級
  if (k <= KIND.PACKED_SMI) return KIND.HOLEY_SMI;
  if (k <= KIND.PACKED_DOUBLE) return KIND.HOLEY_DOUBLE;
  return KIND.HOLEY;
}
function raise(cur, to) { return Math.max(cur, to); }  // 單向：只取更高

// ---- Step 2：describe ----
function describe(v) {
  const t = typeof v;
  if (t === 'number') {
    if (isSmi(v)) return `Smi   value=${v}   （LSB tag=0，gdb 槽 = ${hex((v<<1)>>>0)}）`;
    return `HeapNumber   value=${v}   （非 Smi：非整數或超 ±2^30 或 -0）`;
  }
  if (t === 'boolean' || v === null || v === undefined) return `oddball: ${String(v)}`;
  if (t === 'string') return `String   len=${v.length}`;
  if (t === 'function') return `JSFunction`;
  if (Array.isArray(v)) {
    const k = initKindFromLiteral(v);
    return `JSArray  guess=${KIND_NAME[k]}  len=${v.length}`;
  }
  if (v instanceof ArrayBuffer) return `JSArrayBuffer  byteLength=${v.byteLength}`;
  if (ArrayBuffer.isView(v))
    return `TypedArray/DataView  len=${v.length ?? v.byteLength}  offset=${v.byteOffset}`;
  return `JSObject  keys=[${Object.keys(v).join(',')}]`;
}

// ---- Step 4：kindProbe（用 natives 對答案）----
function kindProbe(seed) {
  let a = seed.slice();
  const show = (tag) => { print(`${tag}`); %DebugPrint(a); };
  show('step0 init     ');
  a[0] = 1.5;          show('step1 a[0]=1.5 ');   // → PACKED_DOUBLE
  a[a.length + 5] = 7; show('step2 戳洞      ');   // → HOLEY_DOUBLE
  a[1] = {};           show('step3 a[1]={}  ');   // → HOLEY (最一般)
  a[1] = 1;            show('step4 a[1]=1   ');   // → 仍 HOLEY（單向）
}

// ---- demo ----
print(describe(3));
print(describe(2 ** 40));
print(describe(1.5));
print(describe([1, 2, 3]));
print(describe([1, 2.5, 3]));
kindProbe([1, 2, 3]);
```

**解答說明**：
- `isSmi` 的範圍用 `(1<<30)-1` 與 `-(1<<30)`，並排除 `-0`（`-0` 不是 Smi，會逼陣列升 double——Ch 6）。
- kind 追蹤用「晶格高度 = 數字」+ `Math.max` 體現**單向**：任何操作只會抬高，`raise` 永不降。這把 Ch 6 的「滑梯」變成可計算的邏輯。
- `describe` 的陣列推測只處理字面量初始 kind；完整追蹤後續操作要配 `raise`/`holeyOf` 自行串（延伸挑戰）。
- `kindProbe` 的 `%DebugPrint` 是「對答案」：你 `describe`/追蹤推的 kind 要和它印的一致，尤其 step4 不回退。

</details>

<details>
<summary>點開 LAYOUT.md 的骨架（填入你實測的值）</summary>

```markdown
# 我的 d8 佈局筆記（build: <git tag>, pointer compression: on, sandbox: off）

## 1. 普通物件 {x:1, y:2}
%DebugPrint 位址: 0x........（tag=1）→ 真實起點 0x........（-1）
offset 0  : Map        = 0x........   instance_type = JS_OBJECT_TYPE  [實測]
offset +4 : properties = 0x........   （空 → empty_fixed_array?）     [實測]
offset +8 : elements   = 0x........   （空）                          [實測]
offset +12: in-obj [0] = 0x02  → Smi 1  （x）                         [實測]
offset +16: in-obj [1] = 0x04  → Smi 2  （y）                         [實測]

## 2. [1.1, 2.2]（PACKED_DOUBLE_ELEMENTS）
elements(FixedDoubleArray) 真實起點 0x........
+? len = 2
+? [0] raw = 0x3ff199999999999a  ← 驗證 == d2u(1.1)? [是/否，實測]
+? [1] raw = 0x400199999999999a  ← == d2u(2.2)?       [是/否，實測]

## 3. ArrayBuffer(16) + Float64Array
JSArrayBuffer @ 0x........
  byte_length   = 16
  backing_store = 0x................  ← 高32位 vs cage base: [相同/不同]
  結論: backing store 在 cage [內/外]   [實測]
Float64Array view @ 0x........
  buffer          = 0x........ → 上面的 JSArrayBuffer
  byte_offset     = 0
  length          = 2
  external_pointer= 0x................  ← 是否等於 backing_store? [實測]
```

</details>

## 測試用例

對照 `describe` 應有的判斷（在你的 d8 上用 `kindProbe` / `%DebugPrint` 驗證）：

| 輸入 | describe 預期 | 要驗證的重點 |
|---|---|---|
| `0`、`1073741823` | Smi | Smi 上界剛好在界內 |
| `1073741824`（2³⁰） | HeapNumber | 剛好超出 Smi 上界 |
| `-0` | HeapNumber | `-0` 非 Smi（會害陣列升 double） |
| `[1,2,3]` | PACKED_SMI | 全小整數字面量 |
| `[1,2,3]` 後 `a.push(-0)` | 應升 PACKED_DOUBLE | -0 觸發升級 |
| `[1,,3]` | HOLEY_SMI | 字面量帶洞 |
| `[1.5,{}]` | PACKED（最一般） | 混型別字面量直接到頂 |

## 延伸挑戰（加分）

- **完整 kind 狀態機**：把 `describe` 擴成能接受「一連串操作」並追蹤整條 kind 演化（含 holey 維度），輸出和 `kindProbe` 完全一致。
- **Map 身分比較**：寫 `sameShape(a, b)`，用你量到的 Map 位址（或 `%HaveSameMap`）驗證 Ch 5 的「同序共享、反序分家」。做出 `a.x=1;a.y=2` 與 `b.y=2;b.x=1` 的 Map 不同。
- **GC 搬移觀察器**：寫一段「記錄位址 → 逼多輪 GC → 再記錄」的腳本，量化「同一物件晉升前後位址變化」，驗證 Ch 8。
- **cage 偵測器**：只靠 JS（不靠 gdb），用一個大 `ArrayBuffer` 的 backing store 和一個一般陣列 elements，推理並印出你對「哪個在 cage 內」的判斷依據。

## 自我檢核

- [ ] 拿到任一 JS 值，我能不靠工具說出它是 Smi 還是 HeapObject、在 gdb 裡會長怎樣。
- [ ] 我能解釋自己的 `describe` 為什麼用那個 Smi 範圍、為什麼 `-0` 要特別處理。
- [ ] 我的 `kindProbe` 輸出和我的推測一致，尤其「kind 不回退」這一步我親眼驗證過。
- [ ] 我的 `LAYOUT.md` 每個 offset 都是我自己量的，而且我能解釋每個欄位是什麼。
- [ ] 我能分辨一塊記憶體在 cage 內還是 cage 外，並說出判斷依據。

把「看懂記憶體」這件事練成肌肉記憶後，Part 2 就要開始看這些結構**在哪裡被打破**——從型別混淆這個 V8 最核心的 bug class 開始。

→ [Ch 9 型別混淆入門：當 V8 戴錯眼鏡](./09-type-confusion-intro.md)

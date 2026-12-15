// 反例：Post 寫成 false。擋下所有錯誤實作，也擋下所有正確實作——放行項目（K3、K4）存在的理由。
// check.sh 會把這個檔案翻成 Python，在具體輸入上直接執行 Pre/Post，所以：
//   - Pre、Post 要寫成 predicate（不要加 ghost），量詞要有界（0 <= i < |w| 這種）
//   - Sum 是鎖住的，不要改；Pre 原則上也不用改
//
// 意圖（tabsplit allocate.py 的 docstring 三條，加上我們在 Ch 26、Ch 27 補的兩條）：
//   1. 分出去的總和剛好等於 total
//   2. 權重相同的人最多差 1 個最小單位
//   3. total 可以是負的（退款），1、2 照樣成立
//   4. 權重 0 的人拿 0
//   5. 按比例：每人拿到的介於自己精確份額 total * w[k] / Sum(w) 的 floor 與 ceil 之間

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

predicate Pre(total: int, w: seq<int>)
{
  |w| > 0 && (forall k :: 0 <= k < |w| ==> w[k] >= 0) && Sum(w) > 0
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
{
  false
  // TODO：把上面的意圖 1–5 寫成條款，用 && 接起來
}

// 練習 D 參考解答：規格。五條意圖各一個 predicate，Post 把它們接起來。
// 全部是非 ghost 的 predicate、量詞有界，check.sh 才能把它們編譯成 Python 在具體輸入上執行。

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

predicate Pre(total: int, w: seq<int>)
{
  |w| > 0 && (forall k :: 0 <= k < |w| ==> w[k] >= 0) && Sum(w) > 0
}

// 2. 權重相同的人最多差 1（i、j 都跑遍所有人，不是只比相鄰的人）
predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

// 4. 權重 0 的人拿 0
predicate ZeroGetsZero(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0
}

// 5. quota：floor(total*w[k]/S) <= a[k] <= ceil(total*w[k]/S)，S = Sum(w)。
//    乘開成 S*a[k] - S < total*w[k] < S*a[k] + S，避開除法與 floor/ceil 函式；兩邊都是嚴格不等式，
//    份額剛好是整數時只剩一個答案（寫成 <= 會多放過「精確份額 ± 1」）。
predicate Quota(total: int, w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall k :: 0 <= k < |w| ==> Sum(w) * a[k] - Sum(w) < total * w[k] < Sum(w) * a[k] + Sum(w)
}

// 1. 總和不變；3. total 是負數時同樣成立（Pre 沒有限制 total 的正負）
predicate Post(total: int, w: seq<int>, a: seq<int>)
{
  && |a| == |w|
  && Sum(a) == total
  && Fair(w, a)
  && ZeroGetsZero(w, a)
  && Quota(total, w, a)
}

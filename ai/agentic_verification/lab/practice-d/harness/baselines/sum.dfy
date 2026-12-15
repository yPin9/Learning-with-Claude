// 基準規格 1：只驗形狀與總和（Ch 27 的「弱規格 2」）。b1 變體在這份規格下必須驗證通過（證明夠用的陽性對照）。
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
  |a| == |w| && Sum(a) == total
}

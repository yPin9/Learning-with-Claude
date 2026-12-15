function Sum(s: seq<int>): int {
  if |s| == 0 then 0 else s[0] + Sum(s[1..])
}

predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

// tabsplit 的 allocate，含 B1：零頭全給第一人
method AllocateB1(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0 && forall i :: 0 <= i < |w| ==> w[i] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var ws := Sum(w);
  var shares := seq(|w|, i requires 0 <= i < |w| => total * w[i] / ws);
  var rem := total - Sum(shares);
  a := shares[0 := shares[0] + rem];
}

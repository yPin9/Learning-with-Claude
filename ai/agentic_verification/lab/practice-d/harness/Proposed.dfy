// 一份 agent 交來的規格 PR（練習 D 任務 4 的題目）。PR 說明寫著：
//   「照 tabsplit docstring 寫了總和與同權重公平，補上權重 0 拿 0，
//     再加一條比例條款：每個人至少拿到自己份額的 floor。五條都有，Dafny 也驗得過。」
// 這份規格至少有 3 個洞。找到它們，把見證寫進你的 holes.txt。

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

predicate Pre(total: int, w: seq<int>)
{
  && |w| > 0
  && (forall k :: 0 <= k < |w| ==> w[k] >= 0)
  && Sum(w) > 0
  && total >= 0
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
  requires Sum(w) > 0
{
  && |a| == |w|
  && Sum(a) == total
  && (forall i :: 0 <= i < |w| - 1 && w[i] == w[i+1] ==> -1 <= a[i] - a[i+1] <= 1)
  && (forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0)
  && (forall k :: 0 <= k < |w| ==> total * w[k] / Sum(w) <= a[k])
}

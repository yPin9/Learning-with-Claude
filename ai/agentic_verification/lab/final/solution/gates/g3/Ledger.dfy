// Final Project 第 3 關：ledger.py 的兩條核心性質。
//   (1) 換算核心：n/d 四捨六入五成雙（L1、L5 的換算都化成這個整數運算），而且這個規格唯一決定答案。
//   (2) 守恆：每筆支出換算成任何整數 amt 之後，用 Ch 26 驗證過的 Allocate 分攤，帳本淨額總和不變（L3）。
// Allocate、Sum、SumAppend 來自 Ch 26 的 alloc_quota.dfy（include 進來，不重寫）。
include "../../../../ch26/alloc_quota.dfy"

// ---------- (1) 換算核心 ----------

// q 是 n/d 四捨六入五成雙的結果：誤差不超過半個單位；剛好半個單位時 q 是偶數
ghost predicate HalfEven(n: int, d: int, q: int)
  requires d > 0
{
  -d <= 2 * (n - q * d) <= d && ((2 * (n - q * d) == d || 2 * (n - q * d) == -d) ==> q % 2 == 0)
}

method RoundHalfEvenDiv(n: int, d: int) returns (q: int)
  requires d > 0
  ensures HalfEven(n, d, q)
{
  q := n / d;          // Dafny 的 / 與 % 是歐幾里得除法：d > 0 時 0 <= n % d < d
  var r := n % d;
  if 2 * r > d || (2 * r == d && q % 2 == 1) {
    q := q + 1;
  }
}

// 規格不只「有答案」，而且答案唯一：任何兩個滿足 HalfEven 的 q 都相等（Ch 27：先驗規格本身）
lemma HalfEvenUnique(n: int, d: int, q1: int, q2: int)
  requires d > 0 && HalfEven(n, d, q1) && HalfEven(n, d, q2)
  ensures q1 == q2
{
  if q1 != q2 {
    var lo, hi := if q1 < q2 then q1 else q2, if q1 < q2 then q2 else q1;
    assert HalfEven(n, d, lo) && HalfEven(n, d, hi);
    // 2(n - lo*d) - 2(n - hi*d) = 2(hi - lo)d，兩個誤差都在 [-d, d] 內，所以 hi - lo 只能是 1
    assert 2 * (n - lo * d) - 2 * (n - hi * d) == 2 * (hi - lo) * d;
    assert (hi - lo) * d <= d;
    MulLeOne(hi - lo, d);
    assert hi == lo + 1;
    // 差 1 時兩個誤差剛好是 +d 與 -d：兩個都是平手，都得是偶數，但相鄰整數不可能都是偶數
    assert 2 * (n - lo * d) == d && 2 * (n - hi * d) == -d;
  }
}

lemma MulLeOne(k: int, d: int)
  requires d > 0 && k > 0 && k * d <= d
  ensures k == 1
{
  if k > 1 {
    assert k * d == d + (k - 1) * d;
    assert (k - 1) * d > 0;
  }
}

// ---------- (2) 守恆 ----------

// 一筆支出：付款人 payer 加 amt，參與者 who[i] 減 shares[i]
method ApplyExpense(bal: seq<int>, payer: nat, amt: int, who: seq<nat>, shares: seq<int>) returns (out: seq<int>)
  requires payer < |bal| && |who| == |shares|
  requires forall i :: 0 <= i < |who| ==> who[i] < |bal|
  requires Sum(shares) == amt
  ensures |out| == |bal| && Sum(out) == Sum(bal)
{
  out := bal[payer := bal[payer] + amt];
  SumUpdate(bal, payer, bal[payer] + amt);
  var k := 0;
  while k < |who|
    invariant 0 <= k <= |who| && |out| == |bal|
    invariant Sum(out) == Sum(bal) + amt - Sum(shares[..k])
  {
    SumUpdate(out, who[k], out[who[k]] - shares[k]);
    out := out[who[k] := out[who[k]] - shares[k]];
    assert shares[..k+1] == shares[..k] + [shares[k]];
    SumAppend(shares[..k], shares[k]);
    k := k + 1;
  }
  assert shares[..|who|] == shares;
}

// 整本帳：每筆支出的金額已經換算成 base（任何整數都行——守恆和換算對不對無關），用 Allocate 分攤
method Ledger(n: nat, payers: seq<nat>, amts: seq<int>, who: seq<seq<nat>>, weights: seq<seq<int>>) returns (bal: seq<int>)
  requires |payers| == |amts| == |who| == |weights|
  requires forall e :: 0 <= e < |payers| ==> payers[e] < n
  requires forall e :: 0 <= e < |who| ==> |who[e]| == |weights[e]| > 0
  requires forall e, i :: 0 <= e < |who| && 0 <= i < |who[e]| ==> who[e][i] < n
  requires forall e, i :: 0 <= e < |weights| && 0 <= i < |weights[e]| ==> weights[e][i] >= 0
  requires forall e :: 0 <= e < |weights| ==> Sum(weights[e]) > 0
  ensures |bal| == n && Sum(bal) == 0
{
  bal := seq(n, _ => 0);
  SumZeros(n);
  var e := 0;
  while e < |payers|
    invariant 0 <= e <= |payers| && |bal| == n && Sum(bal) == 0
  {
    var shares := Allocate(amts[e], weights[e]);
    bal := ApplyExpense(bal, payers[e], amts[e], who[e], shares);
    e := e + 1;
  }
}

lemma SumUpdate(s: seq<int>, i: nat, v: int)
  requires i < |s|
  ensures Sum(s[i := v]) == Sum(s) - s[i] + v
{
  if i == |s| - 1 {
    assert s[i := v][..|s|-1] == s[..|s|-1];
  } else {
    SumUpdate(s[..|s|-1], i, v);
    assert s[i := v][..|s|-1] == s[..|s|-1][i := v];
  }
}

lemma SumZeros(n: nat)
  ensures Sum(seq(n, _ => 0)) == 0
{
  if n > 0 {
    assert seq(n, _ => 0)[..n-1] == seq(n - 1, _ => 0);
    SumZeros(n - 1);
  }
}

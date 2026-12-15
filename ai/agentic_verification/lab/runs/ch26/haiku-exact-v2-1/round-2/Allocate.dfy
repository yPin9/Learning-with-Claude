   ghost predicate Fair(w: seq<int>, a: seq<int>)
     requires |w| == |a|
   {
     forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1 && a[j] - a[i] <= 1
   }
   
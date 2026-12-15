------------------------------ MODULE Settle ------------------------------
(* tabsplit/settle.py 迴圈的翻譯。初始狀態 = 所有「由大到小排好、總和相等」的 *)
(* 債務人與債權人金額序列（長度 1..N、金額 1..Max）。不是 Python 本身。    *)
EXTENDS Naturals, Sequences
CONSTANTS N, Max, Fixed   \* Fixed = TRUE：雙方同時歸零時兩邊都前進（修正版）
VARIABLES deb, cred, i, j, out

Sum(s) == LET F[k \in 0..Len(s)] == IF k = 0 THEN 0 ELSE F[k-1] + s[k] IN F[Len(s)]
Desc(s) == \A k \in 1..Len(s)-1 : s[k] >= s[k+1]
Lists == UNION {[1..n -> 1..Max] : n \in 1..N}

Init == /\ deb \in {s \in Lists : Desc(s)}
        /\ cred \in {s \in Lists : Desc(s) /\ Sum(s) = Sum(deb)}
        /\ i = 1 /\ j = 1 /\ out = <<>>

Step == /\ i <= Len(deb) /\ j <= Len(cred)
        /\ LET amt == IF deb[i] < cred[j] THEN deb[i] ELSE cred[j]
               d2  == [deb EXCEPT ![i] = @ - amt]
               c2  == [cred EXCEPT ![j] = @ - amt]
           IN /\ out' = Append(out, amt)
              /\ deb' = d2 /\ cred' = c2
              /\ IF Fixed
                   THEN /\ i' = IF d2[i] = 0 THEN i + 1 ELSE i
                        /\ j' = IF c2[j] = 0 THEN j + 1 ELSE j
                   ELSE /\ i' = IF d2[i] = 0 THEN i + 1 ELSE i          \* 照抄 settle.py 的
                        /\ j' = IF d2[i] # 0 /\ c2[j] = 0 THEN j + 1 ELSE j  \* if / elif

Done == ~(i <= Len(deb) /\ j <= Len(cred)) /\ UNCHANGED <<deb, cred, i, j, out>>
Spec == Init /\ [][Step \/ Done]_<<deb, cred, i, j, out>>

Positive == \A k \in 1..Len(out) : out[k] > 0                 \* 規格 2：每筆 > 0
=============================================================================

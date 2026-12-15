------------------------------- MODULE Ledger -------------------------------
(* 記帳服務寫入流程（見 DESIGN.md v2）的 TLA+ 模型。
   簡化：balances 省略（由 applied 唯一決定，不影響 R1/R2）；
   網路延遲以「請求/回覆可被任意延後，且 worker 的 30ms timeout 可在任何時點觸發」表示；
   store 的 get/cas 各自原子執行。 *)
EXTENDS Naturals, Sequences

CONSTANTS
    Exp,        \* expense id 集合，例如 {e1, e2}：每個值 = 一支手機送出的一筆花費
    Workers,    \* API worker 集合，例如 {w1, w2}
    MaxRetry    \* 衝突後最多重新讀取的次數（DESIGN 為 20）

VARIABLES
    sVer,       \* store：version
    sApp,       \* store：applied（expense id 序列，只會在尾端追加）
    phone,      \* [Exp -> {"idle","sent","ok","fail"}]  手機端收到的結果
    wk,         \* [Exp -> Workers ∪ {"none"}]           負載平衡器分配到的 worker
    wst,        \* [Exp -> {"none","toGet","toCas","casDone","replied"}]  worker 處理階段
    cver,       \* [Exp -> Nat]        worker 讀到的 version
    cnew,       \* [Exp -> Seq(Exp)]   worker 算出、準備 cas 的新 applied
    res,        \* [Exp -> {"none","ok","conflict"}]     store 對 cas 的回覆（worker 尚未必收到）
    retries     \* [Exp -> Nat]        已重新讀取的次數

vars == <<sVer, sApp, phone, wk, wst, cver, cnew, res, retries>>

Init ==
    /\ sVer = 0
    /\ sApp = <<>>
    /\ phone = [e \in Exp |-> "idle"]
    /\ wk = [e \in Exp |-> "none"]
    /\ wst = [e \in Exp |-> "none"]
    /\ cver = [e \in Exp |-> 0]
    /\ cnew = [e \in Exp |-> <<>>]
    /\ res = [e \in Exp |-> "none"]
    /\ retries = [e \in Exp |-> 0]

\* 手機送出 record(e)，負載平衡器隨機交給某台 worker。
Arrive(e) ==
    /\ phone[e] = "idle"
    /\ \E w \in Workers : wk' = [wk EXCEPT ![e] = w]
    /\ phone' = [phone EXCEPT ![e] = "sent"]
    /\ wst' = [wst EXCEPT ![e] = "toGet"]
    /\ UNCHANGED <<sVer, sApp, cver, cnew, res, retries>>

\* worker 呼叫 get()，並據此算出新的 applied（尾端加上 e）。
\* 只有在手機仍在等待時才會發出（timeout 之後不再做新的 store 呼叫）。
Get(e) ==
    /\ wst[e] = "toGet"
    /\ phone[e] = "sent"
    /\ cver' = [cver EXCEPT ![e] = sVer]
    /\ cnew' = [cnew EXCEPT ![e] = Append(sApp, e)]
    /\ wst' = [wst EXCEPT ![e] = "toCas"]
    /\ UNCHANGED <<sVer, sApp, phone, wk, res, retries>>

\* store 執行 cas(cver[e], cnew[e])。即使 worker 已 timeout，已送出的 cas 仍可能被執行。
CasExec(e) ==
    /\ wst[e] = "toCas"
    /\ IF cver[e] = sVer
       THEN /\ sVer' = sVer + 1
            /\ sApp' = cnew[e]
            /\ res' = [res EXCEPT ![e] = "ok"]
       ELSE /\ sVer' = sVer
            /\ sApp' = sApp
            /\ res' = [res EXCEPT ![e] = "conflict"]
    /\ wst' = [wst EXCEPT ![e] = "casDone"]
    /\ UNCHANGED <<phone, wk, cver, cnew, retries>>

\* worker 收到 cas 的回覆（只在手機仍在等待時處理）。
Recv(e) ==
    /\ wst[e] = "casDone"
    /\ phone[e] = "sent"
    /\ \/ /\ res[e] = "ok"
          /\ phone' = [phone EXCEPT ![e] = "ok"]
          /\ wst' = [wst EXCEPT ![e] = "replied"]
          /\ retries' = retries
       \/ /\ res[e] = "conflict"
          /\ retries[e] < MaxRetry
          /\ wst' = [wst EXCEPT ![e] = "toGet"]
          /\ retries' = [retries EXCEPT ![e] = @ + 1]
          /\ phone' = phone
       \/ /\ res[e] = "conflict"
          /\ retries[e] >= MaxRetry
          /\ phone' = [phone EXCEPT ![e] = "fail"]
          /\ wst' = [wst EXCEPT ![e] = "replied"]
          /\ retries' = retries
    /\ UNCHANGED <<sVer, sApp, wk, cver, cnew, res>>

\* 30ms timeout：worker 回覆手機失敗。注意這不會取消已送出的 cas（見 CasExec）。
Timeout(e) ==
    /\ phone[e] = "sent"
    /\ phone' = [phone EXCEPT ![e] = "fail"]
    /\ UNCHANGED <<sVer, sApp, wk, wst, cver, cnew, res, retries>>

Next == \E e \in Exp : Arrive(e) \/ Get(e) \/ CasExec(e) \/ Recv(e) \/ Timeout(e)

Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ sVer \in Nat
    /\ sApp \in Seq(Exp)
    /\ phone \in [Exp -> {"idle", "sent", "ok", "fail"}]
    /\ wk \in [Exp -> Workers \cup {"none"}]
    /\ wst \in [Exp -> {"none", "toGet", "toCas", "casDone", "replied"}]
    /\ cver \in [Exp -> Nat]
    /\ cnew \in [Exp -> Seq(Exp)]
    /\ res \in [Exp -> {"none", "ok", "conflict"}]
    /\ retries \in [Exp -> 0..MaxRetry]

\* R1：每一筆 expense id 在 applied 裡最多出現一次。
R1 == \A i, j \in 1..Len(sApp) : sApp[i] = sApp[j] => i = j

\* R2：手機收到 ok 的 expense，它的 id 一定在 applied 裡。
R2 == \A e \in Exp : phone[e] = "ok" => \E i \in 1..Len(sApp) : sApp[i] = e

=============================================================================

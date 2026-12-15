---------------------------- MODULE Ledger ----------------------------
\* 對應 DESIGN.md 第 2–4 節：手機 -> 負載平衡器 -> 兩台無狀態 worker -> 單一 store。
\* 網路可能延遲、重排、遺失訊息；worker 有 30ms 逾時（以非確定性動作 Timeout 表示）。
\* 檢查第 4 節的 R1、R2。

EXTENDS Naturals, Integers, Sequences

CONSTANTS
    Expenses,       \* expense id 集合，例如 {"e1","e2"}（每支手機一筆）
    Workers,        \* API worker 集合，例如 {"w1","w2"}
    MaxAttempts,    \* 衝突後最多重試次數（設計為 20）
    MaxSends,       \* 手機對同一 id 的最多送出次數（只在 PhoneRetries = TRUE 時有作用）
    PhoneRetries    \* FALSE = 設計文件原樣（手機不重送同一 id）

NONE == "none"      \* 哨兵值，不得是 expense id

ASSUME /\ NONE \notin Expenses
       /\ MaxAttempts \in Nat
       /\ MaxSends \in Nat
       /\ PhoneRetries \in BOOLEAN

VARIABLES
    version, total, app,            \* store：版本、餘額（抽象為單一整數）、applied 序列
    phoneState, sends, reqs,        \* 手機狀態、送出次數、負載平衡器中待分派的請求
    wState, wExp, wAtt, wCall,      \* worker：階段、處理中的 expense、衝突次數、目前 call id
    wSnapVer, wNewTotal, wNewApp,   \* worker 讀到的版本與重算結果
    casMsgs, casRes, toPhone        \* 網路中的訊息（worker -> store、store -> worker、worker -> 手機）

storeVars   == <<version, total, app>>
phoneVars   == <<phoneState, sends>>
lbVars      == <<reqs>>
workerVars  == <<wState, wExp, wAtt, wCall, wSnapVer, wNewTotal, wNewApp>>
netVars     == <<casMsgs, casRes, toPhone>>
vars        == <<storeVars, phoneVars, lbVars, workerVars, netVars>>

----------------------------------------------------------------------------

Init ==
    /\ version = 0
    /\ total = 0
    /\ app = <<>>
    /\ phoneState = [e \in Expenses |-> "idle"]
    /\ sends = [e \in Expenses |-> 0]
    /\ reqs = {}
    /\ wState = [w \in Workers |-> "idle"]
    /\ wExp = [w \in Workers |-> NONE]
    /\ wAtt = [w \in Workers |-> 0]
    /\ wCall = [w \in Workers |-> 0]
    /\ wSnapVer = [w \in Workers |-> 0]
    /\ wNewTotal = [w \in Workers |-> 0]
    /\ wNewApp = [w \in Workers |-> <<>>]
    /\ casMsgs = {}
    /\ casRes = {}
    /\ toPhone = {}

----------------------------------------------------------------------------
\* 手機

\* 步驟 1：手機送出 record(expense)。PhoneRetries 為 TRUE 時，收到 fail 後可重送同一 id。
PhoneSend(e) ==
    /\ (phoneState[e] = "idle") \/ (PhoneRetries /\ phoneState[e] = "fail")
    /\ sends[e] < MaxSends
    /\ phoneState' = [phoneState EXCEPT ![e] = "waiting"]
    /\ sends' = [sends EXCEPT ![e] = @ + 1]
    /\ reqs' = reqs \cup {e}
    /\ UNCHANGED <<storeVars, workerVars, netVars>>

\* 步驟 5：手機收到回覆（ok 或 fail）。
PhoneRecv(m) ==
    /\ m \in toPhone
    /\ toPhone' = toPhone \ {m}
    /\ phoneState' = [phoneState EXCEPT ![m.e] = m.res]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, workerVars, casMsgs, casRes>>

----------------------------------------------------------------------------
\* 網路損失

\* 負載平衡器丟掉手機的請求
LoseReq(e) ==
    /\ e \in reqs
    /\ reqs' = reqs \ {e}
    /\ UNCHANGED <<storeVars, phoneVars, workerVars, netVars>>

\* 丟掉 worker 發給 store 的 cas
LoseCas(m) ==
    /\ m \in casMsgs
    /\ casMsgs' = casMsgs \ {m}
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, workerVars, casRes, toPhone>>

\* 丟掉 worker 回給手機的回覆
LoseReply(m) ==
    /\ m \in toPhone
    /\ toPhone' = toPhone \ {m}
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, workerVars, casMsgs, casRes>>

----------------------------------------------------------------------------
\* worker（無狀態：每個請求都是獨立處理，狀態只為單一請求服務）

\* 負載平衡器隨機把請求分給某台 idle worker
Assign(w, e) ==
    /\ wState[w] = "idle"
    /\ e \in reqs
    /\ reqs' = reqs \ {e}
    /\ wState' = [wState EXCEPT ![w] = "read"]
    /\ wExp' = [wExp EXCEPT ![w] = e]
    /\ wAtt' = [wAtt EXCEPT ![w] = 0]
    /\ UNCHANGED <<storeVars, phoneVars, wCall, wSnapVer, wNewTotal, wNewApp, netVars>>

\* 步驟 2：呼叫 get()，並算出新帳本（餘額 +1 為抽象；applied 尾端加上 expense id，
\* 設計沒有檢查 id 是否已存在，這裡照實建模）
Get(w) ==
    /\ wState[w] = "read"
    /\ wSnapVer' = [wSnapVer EXCEPT ![w] = version]
    /\ wNewTotal' = [wNewTotal EXCEPT ![w] = total + 1]
    /\ wNewApp' = [wNewApp EXCEPT ![w] = Append(app, wExp[w])]
    /\ wState' = [wState EXCEPT ![w] = "write"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wAtt, wCall, netVars>>

\* 步驟 3：送出 cas(讀到的 version, 新帳本)，每次呼叫有唯一的 call id
Cas(w) ==
    /\ wState[w] = "write"
    /\ casMsgs' = casMsgs \cup {[w |-> w, id |-> wCall[w] + 1, ver |-> wSnapVer[w],
                                 total |-> wNewTotal[w], app |-> wNewApp[w]]}
    /\ wCall' = [wCall EXCEPT ![w] = @ + 1]
    /\ wState' = [wState EXCEPT ![w] = "wait"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wAtt, wSnapVer, wNewTotal, wNewApp, casRes, toPhone>>

\* 步驟 4：30ms 逾時（store 太慢或回覆遺失）。worker 回手機 fail。
\* 注意：逾時時 cas 可能已在 store 執行成功（或之後才延遲執行），這正是要檢查的情況。
Timeout(w) ==
    /\ wState[w] \in {"read", "wait"}
    /\ toPhone' = toPhone \cup {[e |-> wExp[w], res |-> "fail"]}
    /\ wState' = [wState EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wAtt, wCall, wSnapVer, wNewTotal, wNewApp, casMsgs, casRes>>

\* 步驟 3 成功：回手機 ok
RecvOk(w) ==
    /\ wState[w] = "wait"
    /\ [w |-> w, id |-> wCall[w], res |-> "ok"] \in casRes
    /\ casRes' = casRes \ {[w |-> w, id |-> wCall[w], res |-> "ok"]}
    /\ toPhone' = toPhone \cup {[e |-> wExp[w], res |-> "ok"]}
    /\ wState' = [wState EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wAtt, wCall, wSnapVer, wNewTotal, wNewApp, casMsgs>>

\* 步驟 3 conflict，且尚未超過重試上限：回到步驟 2
RecvConflictRetry(w) ==
    /\ wState[w] = "wait"
    /\ [w |-> w, id |-> wCall[w], res |-> "conflict"] \in casRes
    /\ wAtt[w] < MaxAttempts
    /\ casRes' = casRes \ {[w |-> w, id |-> wCall[w], res |-> "conflict"]}
    /\ wAtt' = [wAtt EXCEPT ![w] = @ + 1]
    /\ wState' = [wState EXCEPT ![w] = "read"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wCall, wSnapVer, wNewTotal, wNewApp, casMsgs, toPhone>>

\* 步驟 3 conflict，超過重試上限：回手機 fail
RecvConflictGiveUp(w) ==
    /\ wState[w] = "wait"
    /\ [w |-> w, id |-> wCall[w], res |-> "conflict"] \in casRes
    /\ wAtt[w] >= MaxAttempts
    /\ casRes' = casRes \ {[w |-> w, id |-> wCall[w], res |-> "conflict"]}
    /\ toPhone' = toPhone \cup {[e |-> wExp[w], res |-> "fail"]}
    /\ wState' = [wState EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<storeVars, phoneVars, lbVars, wExp, wAtt, wCall, wSnapVer, wNewTotal, wNewApp, casMsgs>>

----------------------------------------------------------------------------
\* store：每個呼叫原子執行。cas 的結果放回 casRes，由發出呼叫的 worker 以 call id 接收。

ExecCas(m) ==
    /\ m \in casMsgs
    /\ casMsgs' = casMsgs \ {m}
    /\ IF m.ver = version
       THEN /\ version' = version + 1
            /\ total' = m.total
            /\ app' = m.app
            /\ casRes' = casRes \cup {[w |-> m.w, id |-> m.id, res |-> "ok"]}
       ELSE /\ UNCHANGED storeVars
            /\ casRes' = casRes \cup {[w |-> m.w, id |-> m.id, res |-> "conflict"]}
    /\ UNCHANGED <<phoneVars, lbVars, workerVars, toPhone>>

----------------------------------------------------------------------------

Next ==
    \/ \E e \in Expenses : PhoneSend(e)
    \/ \E m \in toPhone : PhoneRecv(m)
    \/ \E e \in Expenses : LoseReq(e)
    \/ \E w \in Workers, e \in Expenses : Assign(w, e)
    \/ \E w \in Workers : Get(w)
    \/ \E w \in Workers : Cas(w)
    \/ \E w \in Workers : Timeout(w)
    \/ \E w \in Workers : RecvOk(w)
    \/ \E w \in Workers : RecvConflictRetry(w)
    \/ \E w \in Workers : RecvConflictGiveUp(w)
    \/ \E m \in casMsgs : ExecCas(m)
    \/ \E m \in casMsgs : LoseCas(m)
    \/ \E m \in toPhone : LoseReply(m)

Spec == Init /\ [][Next]_vars

----------------------------------------------------------------------------
\* 型別不變式與第 4 節的正確性要求

TypeOK ==
    /\ version \in Nat
    /\ total \in Int
    /\ app \in Seq(Expenses)
    /\ phoneState \in [Expenses -> {"idle", "waiting", "ok", "fail"}]
    /\ sends \in [Expenses -> 0..MaxSends]
    /\ reqs \subseteq Expenses
    /\ wState \in [Workers -> {"idle", "read", "write", "wait"}]
    /\ wExp \in [Workers -> Expenses \cup {NONE}]
    /\ wAtt \in [Workers -> 0..MaxAttempts]
    /\ wCall \in [Workers -> Nat]
    /\ wSnapVer \in [Workers -> Nat]
    /\ wNewTotal \in [Workers -> Int]
    /\ wNewApp \in [Workers -> Seq(Expenses)]
    /\ (\A m \in casMsgs : m.w \in Workers /\ m.id \in Nat /\ m.ver \in Nat
                           /\ m.total \in Int /\ m.app \in Seq(Expenses))
    /\ (\A r \in casRes : r.w \in Workers /\ r.id \in Nat /\ r.res \in {"ok", "conflict"})
    /\ (\A m \in toPhone : m.e \in Expenses /\ m.res \in {"ok", "fail"})

\* R1：每一筆 expense id 在 applied 裡最多出現一次
R1 == \A i, j \in 1..Len(app) : (app[i] = app[j]) => (i = j)

\* R2：手機收到 ok 的 expense，它的 id 一定在 applied 裡
R2 == \A e \in Expenses : (phoneState[e] = "ok") => (\E i \in 1..Len(app) : app[i] = e)

============================================================================

---------------------------- MODULE Ledger ----------------------------
(*
  記帳服務寫入流程（DESIGN.md v2）的 TLA+ 模型。

  對應關係：
    - 手機 Phones：每支手機送一筆 expense，expense id 即手機本身。
      逾時（100ms + 20ms）後重送同一個 id，直到收到 ok。
    - 負載平衡器：請求放進 net，任一閒置 worker 都可能取走（隨機分配）。
    - worker：無狀態，一次處理一個請求；對 store 發 get / cas。
      30ms 逾時以非確定性的 WorkerTimeout 表示。
    - store：單節點，get / cas 在 store 端原子執行。
    - 網路：在途訊息集合，可延遲、重排（集合無順序）、遺失（Lose）。
*)
EXTENDS Naturals, Sequences

CONSTANTS
  Phones,        \* 手機集合；每支手機恰好一筆 expense，id 即手機
  Workers,       \* API worker 集合
  MaxSends,      \* 每支手機最多送出幾次請求（有界化狀態空間）
  MaxConflicts   \* 每次寫入遇到 conflict 最多重試幾次（設計值為 20）

ASSUME MaxSends \in Nat /\ MaxConflicts \in Nat

NONE == "none"

Idle == [mode |-> "idle", id |-> NONE, tag |-> 0, n |-> 0]

VARIABLES
  phone,   \* [Phones -> {"waiting", "done"}]
  sends,   \* [Phones -> Nat]            手機已送出的請求數
  wk,      \* [Workers -> record]        worker 目前處理狀態
  opn,     \* [Workers -> Nat]           worker 已發出的 store 呼叫數（作為 RPC tag）
  store,   \* [ver, bal, app]            store 上的帳本
  net      \* 在途訊息集合

vars == <<phone, sends, wk, opn, store, net>>

-----------------------------------------------------------------------------

Init ==
  /\ phone = [p \in Phones |-> "waiting"]
  /\ sends = [p \in Phones |-> 1]
  /\ wk    = [w \in Workers |-> Idle]
  /\ opn   = [w \in Workers |-> 0]
  /\ store = [ver |-> 0, bal |-> [p \in Phones |-> 0], app |-> <<>>]
  /\ net   = {[type |-> "req", id |-> p, k |-> 1] : p \in Phones}

-----------------------------------------------------------------------------
(* 手機 *)

\* 100ms 沒收到 ok（或收到 fail）後，20ms 重送同一個 id。
PhoneResend(p) ==
  /\ phone[p] = "waiting"
  /\ sends[p] < MaxSends
  /\ sends' = [sends EXCEPT ![p] = @ + 1]
  /\ net' = net \cup {[type |-> "req", id |-> p, k |-> sends[p] + 1]}
  /\ UNCHANGED <<phone, wk, opn, store>>

PhoneRecvOk(p) ==
  /\ \E m \in net : (m.type = "ok" /\ m.id = p /\ net' = net \ {m})
  /\ phone' = [phone EXCEPT ![p] = "done"]
  /\ UNCHANGED <<sends, wk, opn, store>>

PhoneRecvFail(p) ==
  /\ \E m \in net : (m.type = "fail" /\ m.id = p /\ net' = net \ {m})
  /\ UNCHANGED <<phone, sends, wk, opn, store>>

-----------------------------------------------------------------------------
(* worker *)

\* 閒置 worker 取走一個 req，發出 get。
Take(w) ==
  /\ wk[w].mode = "idle"
  /\ \E m \in net : (
        /\ m.type = "req"
        /\ net' = (net \ {m}) \cup {[type |-> "get", w |-> w, tag |-> opn[w] + 1]}
        /\ wk' = [wk EXCEPT ![w] = [mode |-> "getting", id |-> m.id,
                                    tag |-> opn[w] + 1, n |-> 0]]
        /\ opn' = [opn EXCEPT ![w] = @ + 1])
  /\ UNCHANGED <<phone, sends, store>>

\* 收到 get 的回覆：照設計步驟 2，把 expense id 加到 applied 尾端。
\* 注意：這裡沒有檢查 id 是否已經在 applied 裡（與 DESIGN.md 一致）。
WorkerGotRep(w) ==
  /\ wk[w].mode = "getting"
  /\ \E m \in net : (
        /\ m.type = "getrep" /\ m.w = w /\ m.tag = wk[w].tag
        /\ net' = (net \ {m}) \cup {[type |-> "cas", w |-> w, tag |-> opn[w] + 1,
                                     exp |-> m.ver,
                                     bal |-> [m.bal EXCEPT ![wk[w].id] = @ + 1],
                                     app |-> Append(m.app, wk[w].id)]})
  /\ wk' = [wk EXCEPT ![w] = [mode |-> "casing", id |-> wk[w].id,
                              tag |-> opn[w] + 1, n |-> wk[w].n]]
  /\ opn' = [opn EXCEPT ![w] = @ + 1]
  /\ UNCHANGED <<phone, sends, store>>

\* cas 成功：回覆手機 ok。
WorkerGotCasOK(w) ==
  /\ wk[w].mode = "casing"
  /\ \E m \in net : (
        /\ m.type = "casok" /\ m.w = w /\ m.tag = wk[w].tag
        /\ net' = (net \ {m}) \cup {[type |-> "ok", id |-> wk[w].id]})
  /\ wk' = [wk EXCEPT ![w] = Idle]
  /\ UNCHANGED <<phone, sends, opn, store>>

\* conflict 且未超過重試上限：重新 get。
WorkerGotConflictRetry(w) ==
  /\ wk[w].mode = "casing"
  /\ wk[w].n < MaxConflicts
  /\ \E m \in net : (
        /\ m.type = "casconf" /\ m.w = w /\ m.tag = wk[w].tag
        /\ net' = (net \ {m}) \cup {[type |-> "get", w |-> w, tag |-> opn[w] + 1]})
  /\ wk' = [wk EXCEPT ![w] = [mode |-> "getting", id |-> wk[w].id,
                              tag |-> opn[w] + 1, n |-> wk[w].n + 1]]
  /\ opn' = [opn EXCEPT ![w] = @ + 1]
  /\ UNCHANGED <<phone, sends, store>>

\* conflict 且超過重試上限：回覆手機 fail。
WorkerGotConflictFail(w) ==
  /\ wk[w].mode = "casing"
  /\ wk[w].n >= MaxConflicts
  /\ \E m \in net : (
        /\ m.type = "casconf" /\ m.w = w /\ m.tag = wk[w].tag
        /\ net' = (net \ {m}) \cup {[type |-> "fail", id |-> wk[w].id]})
  /\ wk' = [wk EXCEPT ![w] = Idle]
  /\ UNCHANGED <<phone, sends, opn, store>>

\* 等 store 回覆超過 30ms：回覆手機 fail。
\* 注意：store 上的 cas 可能之後才生效（訊息仍在 net 裡），手機卻已收到 fail。
WorkerTimeout(w) ==
  /\ wk[w].mode \in {"getting", "casing"}
  /\ net' = net \cup {[type |-> "fail", id |-> wk[w].id]}
  /\ wk' = [wk EXCEPT ![w] = Idle]
  /\ UNCHANGED <<phone, sends, opn, store>>

-----------------------------------------------------------------------------
(* store *)

StoreGet ==
  /\ \E m \in net : (
        /\ m.type = "get"
        /\ net' = (net \ {m}) \cup {[type |-> "getrep", w |-> m.w, tag |-> m.tag,
                                     ver |-> store.ver, bal |-> store.bal,
                                     app |-> store.app]})
  /\ UNCHANGED <<phone, sends, wk, opn, store>>

StoreCasOK ==
  /\ \E m \in net : (
        /\ m.type = "cas"
        /\ m.exp = store.ver
        /\ net' = (net \ {m}) \cup {[type |-> "casok", w |-> m.w, tag |-> m.tag]}
        /\ store' = [ver |-> store.ver + 1, bal |-> m.bal, app |-> m.app])
  /\ UNCHANGED <<phone, sends, wk, opn>>

StoreCasConflict ==
  /\ \E m \in net : (
        /\ m.type = "cas"
        /\ m.exp # store.ver
        /\ net' = (net \ {m}) \cup {[type |-> "casconf", w |-> m.w, tag |-> m.tag]})
  /\ UNCHANGED <<phone, sends, wk, opn, store>>

-----------------------------------------------------------------------------
(* 網路遺失訊息 *)

Lose ==
  /\ \E m \in net : net' = net \ {m}
  /\ UNCHANGED <<phone, sends, wk, opn, store>>

-----------------------------------------------------------------------------

Next ==
  \/ (\E p \in Phones : (PhoneResend(p) \/ PhoneRecvOk(p) \/ PhoneRecvFail(p)))
  \/ (\E w \in Workers : (Take(w) \/ WorkerGotRep(w) \/ WorkerGotCasOK(w)
                          \/ WorkerGotConflictRetry(w) \/ WorkerGotConflictFail(w)
                          \/ WorkerTimeout(w)))
  \/ StoreGet
  \/ StoreCasOK
  \/ StoreCasConflict
  \/ Lose

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* 第 4 節正確性要求 *)

\* R1：每一筆 expense id 在 applied 裡最多出現一次。
R1 == \A i, j \in 1..Len(store.app) : (store.app[i] = store.app[j] => i = j)

\* R2：手機收到 ok 的 expense，它的 id 一定在 applied 裡。
R2 == \A p \in Phones :
        (phone[p] = "done" => (\E i \in 1..Len(store.app) : store.app[i] = p))

=============================================================================

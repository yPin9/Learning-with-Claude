-------------------------------- MODULE Ledger --------------------------------
(***************************************************************************)
(* 記帳服務寫入流程（DESIGN.md v2）的 TLA+ 模型。                           *)
(* - 每支手機只記一筆 expense，expense id 直接用手機本身代表。                *)
(* - balances 不建模（R1/R2 只涉及 applied），帳本 = (version, applied)。     *)
(* - 網路以「集合」表示：訊息可任意延遲、重排，Lose* 動作表示遺失。          *)
(* - 逾時（worker 30ms、手機 100ms）以非決定性動作表示，可在任何時刻發生。    *)
(***************************************************************************)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS
    Phones,     \* 手機集合；每支手機一筆 expense，id 即手機本身
    Workers,    \* API worker 集合
    MaxTries,   \* cas conflict 後最多重試幾次（設計中為 20）
    MaxSends,   \* 每支手機最多送出幾次 record（讓狀態空間有限）
    NoId        \* 「沒有在處理任何 expense」的標記（model value）

VARIABLES
    version, applied,          \* store：帳本
    phone, sends,              \* 手機：phone[p] \in {"waiting","done"}、已送出次數
    net,                       \* 手機 <-> worker 網路：[type, id] 的集合
    wpc, wid, wver, wap, wtries, \* worker 區域狀態
    storeReq, storeResp        \* worker <-> store 網路

vars == <<version, applied, phone, sends, net,
          wpc, wid, wver, wap, wtries, storeReq, storeResp>>

Range(s) == { s[i] : i \in DOMAIN s }

-----------------------------------------------------------------------------
TypeOK ==
    /\ version \in Nat
    /\ applied \in Seq(Phones)
    /\ phone \in [Phones -> {"waiting", "done"}]
    /\ sends \in [Phones -> 0..MaxSends]
    /\ net \subseteq [type : {"record", "ok", "fail"}, id : Phones]
    /\ wpc \in [Workers -> {"idle", "get", "cas", "await"}]
    /\ wid \in [Workers -> Phones \cup {NoId}]
    /\ wver \in [Workers -> Nat]
    /\ wtries \in [Workers -> 0..MaxTries]

Init ==
    /\ version = 0
    /\ applied = << >>
    /\ phone = [p \in Phones |-> "waiting"]
    /\ sends = [p \in Phones |-> 0]
    /\ net = {}
    /\ wpc = [w \in Workers |-> "idle"]
    /\ wid = [w \in Workers |-> NoId]
    /\ wver = [w \in Workers |-> 0]
    /\ wap = [w \in Workers |-> << >>]
    /\ wtries = [w \in Workers |-> 0]
    /\ storeReq = {}
    /\ storeResp = {}

-----------------------------------------------------------------------------
(* 手機 *)

\* 第一次送出，或逾時（含收到失敗）後重送同一個 id；逾時可在任何時刻發生。
PhoneSend(p) ==
    /\ phone[p] = "waiting"
    /\ sends[p] < MaxSends
    /\ net' = net \cup {[type |-> "record", id |-> p]}
    /\ sends' = [sends EXCEPT ![p] = @ + 1]
    /\ UNCHANGED <<version, applied, phone, wpc, wid, wver, wap, wtries,
                   storeReq, storeResp>>

PhoneRecvOk(p) ==
    /\ [type |-> "ok", id |-> p] \in net
    /\ net' = net \ {[type |-> "ok", id |-> p]}
    /\ phone' = [phone EXCEPT ![p] = "done"]
    /\ UNCHANGED <<version, applied, sends, wpc, wid, wver, wap, wtries,
                   storeReq, storeResp>>

\* 收到失敗：手機只是等逾時後重送（由 PhoneSend 涵蓋）。
PhoneRecvFail(p) ==
    /\ [type |-> "fail", id |-> p] \in net
    /\ net' = net \ {[type |-> "fail", id |-> p]}
    /\ UNCHANGED <<version, applied, phone, sends, wpc, wid, wver, wap, wtries,
                   storeReq, storeResp>>

-----------------------------------------------------------------------------
(* worker *)

\* 負載平衡器把 record 分給任一台閒置 worker（非決定性 = 隨機）。
WorkerRecv(w) ==
    /\ wpc[w] = "idle"
    /\ \E m \in net :
         /\ m.type = "record"
         /\ net' = net \ {m}
         /\ wid' = [wid EXCEPT ![w] = m.id]
    /\ wtries' = [wtries EXCEPT ![w] = 0]
    /\ wpc' = [wpc EXCEPT ![w] = "get"]
    /\ UNCHANGED <<version, applied, phone, sends, wver, wap,
                   storeReq, storeResp>>

\* 步驟 2：get() 在 store 端原子執行；把 id 加到 applied 尾端算出新帳本。
WorkerGet(w) ==
    /\ wpc[w] = "get"
    /\ wver' = [wver EXCEPT ![w] = version]
    /\ wap' = [wap EXCEPT ![w] = Append(applied, wid[w])]
    /\ wpc' = [wpc EXCEPT ![w] = "cas"]
    /\ UNCHANGED <<version, applied, phone, sends, net, wid, wtries,
                   storeReq, storeResp>>

\* 步驟 3：送出 cas 請求（可能延遲到 worker 逾時之後才抵達 store）。
WorkerSendCas(w) ==
    /\ wpc[w] = "cas"
    /\ storeReq' = storeReq \cup
         {[w |-> w, id |-> wid[w], ver |-> wver[w], ap |-> wap[w]]}
    /\ wpc' = [wpc EXCEPT ![w] = "await"]
    /\ UNCHANGED <<version, applied, phone, sends, net, wid, wver, wap,
                   wtries, storeResp>>

\* store 原子地處理一個 cas 請求。
StoreCas ==
    \E r \in storeReq :
       /\ storeReq' = storeReq \ {r}
       /\ IF version = r.ver
            THEN /\ applied' = r.ap
                 /\ version' = version + 1
                 /\ storeResp' = storeResp \cup
                      {[w |-> r.w, id |-> r.id, ver |-> r.ver, ok |-> TRUE]}
            ELSE /\ UNCHANGED <<applied, version>>
                 /\ storeResp' = storeResp \cup
                      {[w |-> r.w, id |-> r.id, ver |-> r.ver, ok |-> FALSE]}
       /\ UNCHANGED <<phone, sends, net, wpc, wid, wver, wap, wtries>>

WorkerRecvCas(w) ==
    /\ wpc[w] = "await"
    /\ \E r \in storeResp :
         /\ r.w = w /\ r.id = wid[w] /\ r.ver = wver[w]
         /\ storeResp' = storeResp \ {r}
         /\ IF r.ok
              THEN /\ net' = net \cup {[type |-> "ok", id |-> wid[w]]}
                   /\ wpc' = [wpc EXCEPT ![w] = "idle"]
                   /\ UNCHANGED wtries
              ELSE IF wtries[w] < MaxTries
                     THEN /\ wtries' = [wtries EXCEPT ![w] = @ + 1]
                          /\ wpc' = [wpc EXCEPT ![w] = "get"]
                          /\ UNCHANGED net
                     ELSE /\ net' = net \cup {[type |-> "fail", id |-> wid[w]]}
                          /\ wpc' = [wpc EXCEPT ![w] = "idle"]
                          /\ UNCHANGED wtries
    /\ UNCHANGED <<version, applied, phone, sends, wid, wver, wap, storeReq>>

\* 步驟 4：呼叫 store 逾時，回覆手機失敗；在途的 cas 請求不會被撤回。
WorkerTimeout(w) ==
    /\ wpc[w] = "await"
    /\ net' = net \cup {[type |-> "fail", id |-> wid[w]]}
    /\ wpc' = [wpc EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<version, applied, phone, sends, wid, wver, wap, wtries,
                   storeReq, storeResp>>

-----------------------------------------------------------------------------
(* 網路遺失訊息 *)

LoseNet ==
    /\ \E m \in net : net' = net \ {m}
    /\ UNCHANGED <<version, applied, phone, sends, wpc, wid, wver, wap, wtries,
                   storeReq, storeResp>>

LoseStoreReq ==
    /\ \E r \in storeReq : storeReq' = storeReq \ {r}
    /\ UNCHANGED <<version, applied, phone, sends, net, wpc, wid, wver, wap,
                   wtries, storeResp>>

LoseStoreResp ==
    /\ \E r \in storeResp : storeResp' = storeResp \ {r}
    /\ UNCHANGED <<version, applied, phone, sends, net, wpc, wid, wver, wap,
                   wtries, storeReq>>

-----------------------------------------------------------------------------
Next ==
    \/ \E p \in Phones : PhoneSend(p) \/ PhoneRecvOk(p) \/ PhoneRecvFail(p)
    \/ \E w \in Workers : \/ WorkerRecv(w) \/ WorkerGet(w) \/ WorkerSendCas(w)
                          \/ WorkerRecvCas(w) \/ WorkerTimeout(w)
    \/ StoreCas
    \/ LoseNet \/ LoseStoreReq \/ LoseStoreResp

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* 第 4 節的正確性要求 *)

\* R1：每一筆 expense id 在 applied 裡最多出現一次。
R1 == \A i, j \in DOMAIN applied : i # j => applied[i] # applied[j]

\* R2：手機收到 ok 的 expense，它的 id 一定在 applied 裡。
R2 == \A p \in Phones : phone[p] = "done" => p \in Range(applied)

=============================================================================

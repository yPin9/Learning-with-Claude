---- MODULE Ledger ----
\* 依 DESIGN.md（v2）建模：手機、負載平衡器、兩台無狀態 worker、單一 store。
\* 目標：檢查第 4 節 R1、R2。
EXTENDS Naturals, Sequences

CONSTANTS
  Expenses,   \* 每支手機一筆花費，每個元素即該筆的 expense id
  Workers,    \* API worker 集合
  MaxSends,   \* 每支手機最多送出幾次請求（取代「直到收到 ok 為止」的無限重送）
  MaxCas      \* 每個請求最多 cas 嘗試次數（設計為 20，模型縮小）

VARIABLES
  ver,      \* store：整數版本
  applied,  \* store：已記入的 expense id 序列（尾端加入）
  sent,     \* [Expenses -> Nat]：手機已送出的次數
  okRecv,   \* [Expenses -> BOOLEAN]：手機是否已收到 ok
  net,      \* 網路上尚未送達的訊息集合（可延遲、重排、遺失）
  jobs      \* 各 worker 上進行中的請求；每筆為 [e, k, w, ph, tries]

vars == <<ver, applied, sent, okRecv, net, jobs>>

\* 請求以 (e, k) 識別：e 為 expense id，k 為該手機第幾次送出。
\* 每個 (e, k) 至多產生一個 job，因為 req 訊息只會被送達一次。
\* 一個 job 同時最多只有一個未回覆的 store 呼叫，ph 表示正在等哪一種回覆。
Waiting(e, k, ph) == \E j \in jobs : j.e = e /\ j.k = k /\ j.ph = ph

TypeOK ==
  /\ ver \in Nat
  /\ applied \in Seq(Expenses)
  /\ sent \in [Expenses -> 0..MaxSends]
  /\ okRecv \in [Expenses -> BOOLEAN]

Init ==
  /\ ver = 0
  /\ applied = << >>
  /\ sent = [e \in Expenses |-> 0]
  /\ okRecv = [e \in Expenses |-> FALSE]
  /\ net = {}
  /\ jobs = {}

\* ---------- 手機（步驟 1、5）----------

\* 第一次送出或逾時後重送（同一個 e，新的 k）。逾時以非決定性表示，不限時間。
PhoneSend(e) ==
  /\ ~okRecv[e]
  /\ sent[e] < MaxSends
  /\ sent' = [sent EXCEPT ![e] = @ + 1]
  /\ net' = net \cup {[t |-> "req", e |-> e, k |-> sent[e] + 1]}
  /\ UNCHANGED <<ver, applied, okRecv, jobs>>

\* 手機收到回覆。只有 ok 會讓手機停止重送；fail 只被消耗掉。
PhoneRecv ==
  \E m \in net :
    /\ m.t = "rep"
    /\ okRecv' = [okRecv EXCEPT ![m.e] = @ \/ (m.res = "ok")]
    /\ net' = net \ {m}
    /\ UNCHANGED <<ver, applied, sent, jobs>>

\* ---------- 負載平衡器與 worker（步驟 2、3、4）----------

\* 負載平衡器把請求隨機交給某台 worker，worker 開始呼叫 get()。
LBDeliver ==
  \E m \in net, w \in Workers :
    /\ m.t = "req"
    /\ jobs' = jobs \cup {[e |-> m.e, k |-> m.k, w |-> w, ph |-> "waitget", tries |-> 1]}
    /\ net' = (net \ {m}) \cup {[t |-> "getq", e |-> m.e, k |-> m.k]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* worker 收到 get() 的回覆後，依讀到的帳本算新值（id 直接加到尾端，
\* 設計文件未要求先檢查是否已存在），然後呼叫 cas(讀到的 version, 新帳本)。
WorkerGotGet ==
  \E m \in net, j \in jobs :
    /\ m.t = "getr"
    /\ j.e = m.e
    /\ j.k = m.k
    /\ j.ph = "waitget"
    /\ jobs' = (jobs \ {j}) \cup {[j EXCEPT !.ph = "waitcas"]}
    /\ net' = (net \ {m}) \cup
              {[t |-> "casq", e |-> m.e, k |-> m.k,
                ev |-> m.ver, nv |-> Append(m.app, m.e)]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* store 的 get()：原子地回傳目前的 (version, applied)。
StoreGet ==
  \E m \in net :
    /\ m.t = "getq"
    /\ net' = (net \ {m}) \cup
              {[t |-> "getr", e |-> m.e, k |-> m.k, ver |-> ver, app |-> applied]}
    /\ UNCHANGED <<ver, applied, sent, okRecv, jobs>>

\* store 的 cas()：版本相符則換帳本、版本加 1。
StoreCasOk ==
  \E m \in net :
    /\ m.t = "casq"
    /\ m.ev = ver
    /\ ver' = ver + 1
    /\ applied' = m.nv
    /\ net' = (net \ {m}) \cup {[t |-> "casr", e |-> m.e, k |-> m.k, ok |-> TRUE]}
    /\ UNCHANGED <<sent, okRecv, jobs>>

\* store 的 cas()：版本不符，什麼都不做，回傳 conflict。
StoreCasConflict ==
  \E m \in net :
    /\ m.t = "casq"
    /\ m.ev # ver
    /\ net' = (net \ {m}) \cup {[t |-> "casr", e |-> m.e, k |-> m.k, ok |-> FALSE]}
    /\ UNCHANGED <<ver, applied, sent, okRecv, jobs>>

\* cas 成功：回覆手機 ok。
WorkerGotCasOk ==
  \E m \in net, j \in jobs :
    /\ m.t = "casr" /\ m.ok
    /\ j.e = m.e /\ j.k = m.k /\ j.ph = "waitcas"
    /\ jobs' = jobs \ {j}
    /\ net' = (net \ {m}) \cup {[t |-> "rep", e |-> m.e, res |-> "ok"]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* cas conflict 且尚未達上限：重新 get、重算。
WorkerRetry ==
  \E m \in net, j \in jobs :
    /\ m.t = "casr" /\ ~m.ok
    /\ j.e = m.e /\ j.k = m.k /\ j.ph = "waitcas"
    /\ j.tries < MaxCas
    /\ jobs' = (jobs \ {j}) \cup {[j EXCEPT !.ph = "waitget", !.tries = @ + 1]}
    /\ net' = (net \ {m}) \cup {[t |-> "getq", e |-> m.e, k |-> m.k]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* cas conflict 且已達上限：回覆手機失敗。
WorkerGiveUpCas ==
  \E m \in net, j \in jobs :
    /\ m.t = "casr" /\ ~m.ok
    /\ j.e = m.e /\ j.k = m.k /\ j.ph = "waitcas"
    /\ j.tries >= MaxCas
    /\ jobs' = jobs \ {j}
    /\ net' = (net \ {m}) \cup {[t |-> "rep", e |-> m.e, res |-> "fail"]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* worker 等 store 超過 30ms：回覆手機失敗、放棄此 job。
\* 注意：已送出的 getq / casq 仍在網路上，store 之後仍會處理它們，
\* 因此一個「已失敗」的請求其實可能已經寫入帳本。
Timeout ==
  \E j \in jobs :
    /\ jobs' = jobs \ {j}
    /\ net' = net \cup {[t |-> "rep", e |-> j.e, res |-> "fail"]}
    /\ UNCHANGED <<ver, applied, sent, okRecv>>

\* 對應的 job 已放棄（逾時）時，遲到的 store 回覆直接丟棄。
Orphan ==
  \E m \in net :
    /\ m.t \in {"getr", "casr"}
    /\ ~Waiting(m.e, m.k, (IF m.t = "getr" THEN "waitget" ELSE "waitcas"))
    /\ net' = net \ {m}
    /\ UNCHANGED <<ver, applied, sent, okRecv, jobs>>

\* ---------- 規格 ----------

Next ==
  \/ \E e \in Expenses : PhoneSend(e)
  \/ PhoneRecv
  \/ LBDeliver
  \/ StoreGet
  \/ StoreCasOk
  \/ StoreCasConflict
  \/ WorkerGotGet
  \/ WorkerGotCasOk
  \/ WorkerRetry
  \/ WorkerGiveUpCas
  \/ Timeout
  \/ Orphan

Spec == Init /\ [][Next]_vars

\* ---------- 第 4 節正確性要求 ----------

\* R1：每一筆 expense id 在 applied 裡最多出現一次。
R1 == \A i, j \in DOMAIN applied : applied[i] = applied[j] => i = j

\* R2：手機收到 ok 的 expense，其 id 一定在 applied 裡。
R2 == \A e \in Expenses :
        okRecv[e] => \E i \in DOMAIN applied : applied[i] = e

====

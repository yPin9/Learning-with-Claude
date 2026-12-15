---------------------------- MODULE Ledger ----------------------------
\* 對應 DESIGN.md v2 的寫入流程。檢查 §4 的 R1、R2。
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS
  Expenses,     \* 每支手機一筆花費；id 同時當作付款人，金額固定為 1（權重省略）
  Workers,      \* 無狀態 API worker（兩台）
  MaxRetries,   \* 衝突後最多重試次數（設計為 20）
  Resubmit,     \* FALSE：手機只送一次（設計如此）；TRUE：失敗後可用同一 id 重送（探討用）
  Correlated    \* TRUE：store 的回覆一定能對應到發出它的那次 cas（RPC 的一般語意）

VARIABLES
  version,      \* store：整數版本
  balances,     \* store：[Expenses -> Nat]
  applied,      \* store：已記入的 expense id 序列（尾端加入）
  phone,        \* [Expenses -> {"idle", "waiting", "ok", "fail"}]
  submits,      \* [Expenses -> Nat]：手機已送出次數
  reqs,         \* 已送出、尚未投遞到 worker 的請求（集合）
  job,          \* [Workers -> NoJob 或 [e, tag, retries]]：worker 正在處理的請求
  cas,          \* 網路中、尚未被 store 處理的 cas 訊息
  replies,      \* 網路中、尚未送回 worker 的 cas 回覆
  tagCtr        \* 全域計數器，給每次 cas 一個唯一 tag

vars == <<version, balances, applied, phone, submits, reqs, job, cas, replies, tagCtr>>
storeVars == <<version, balances, applied>>

NoJob == "none"
MaxSubmits == IF Resubmit THEN 2 ELSE 1

\* worker 的 get() 與 cas 準備：以目前 store 狀態為快照（get 在 store 端原子）
NewCas(w, e) ==
  [tag |-> tagCtr + 1,
   w |-> w,
   e |-> e,
   expVer |-> version,
   newBal |-> [balances EXCEPT ![e] = @ + 1],
   newApp |-> Append(applied, e)]

\* ---- 手機與網路 ----

Submit(e) ==
  /\ phone[e] \in {"idle", "fail"}
  /\ submits[e] < MaxSubmits
  /\ phone' = [phone EXCEPT ![e] = "waiting"]
  /\ submits' = [submits EXCEPT ![e] = @ + 1]
  /\ reqs' = reqs \cup {e}
  /\ UNCHANGED <<storeVars, job, cas, replies, tagCtr>>

\* 請求在網路上遺失（手機之後一直等待）
LoseReq(e) ==
  /\ e \in reqs
  /\ reqs' = reqs \ {e}
  /\ UNCHANGED <<storeVars, phone, submits, job, cas, replies, tagCtr>>

\* 負載平衡器把請求交給一台閒置的 worker（worker 讀 store 並送出第一個 cas）
Accept(w, e) ==
  /\ e \in reqs
  /\ job[w] = NoJob
  /\ reqs' = reqs \ {e}
  /\ cas' = cas \cup {NewCas(w, e)}
  /\ job' = [job EXCEPT ![w] = [e |-> e, tag |-> tagCtr + 1, retries |-> 0]]
  /\ tagCtr' = tagCtr + 1
  /\ UNCHANGED <<storeVars, phone, submits, replies>>

\* ---- store ----

\* store 處理一則 cas：版本相符就寫入，否則回 conflict（兩種都會產生回覆）
ProcessCas(m) ==
  /\ m \in cas
  /\ cas' = cas \ {m}
  /\ IF m.expVer = version
     THEN /\ version' = version + 1
          /\ balances' = m.newBal
          /\ applied' = m.newApp
          /\ replies' = replies \cup {[tag |-> m.tag, w |-> m.w, e |-> m.e, result |-> "ok"]}
     ELSE /\ UNCHANGED storeVars
          /\ replies' = replies \cup {[tag |-> m.tag, w |-> m.w, e |-> m.e, result |-> "conflict"]}
  /\ UNCHANGED <<phone, submits, reqs, job, tagCtr>>

\* ---- worker ----

\* worker 收到回覆（若 Correlated，只接受與目前 cas 相符的回覆）
Recv(r) ==
  /\ r \in replies
  /\ job[r.w] # NoJob
  /\ (~Correlated \/ job[r.w].tag = r.tag)
  /\ replies' = replies \ {r}
  /\ LET j == job[r.w] IN
     IF r.result = "ok"
     THEN /\ phone' = [phone EXCEPT ![j.e] = "ok"]
          /\ job' = [job EXCEPT ![r.w] = NoJob]
          /\ UNCHANGED <<storeVars, submits, reqs, cas, tagCtr>>
     ELSE IF j.retries < MaxRetries
          THEN /\ cas' = cas \cup {NewCas(r.w, j.e)}
               /\ job' = [job EXCEPT ![r.w] = [e |-> j.e, tag |-> tagCtr + 1, retries |-> j.retries + 1]]
               /\ tagCtr' = tagCtr + 1
               /\ UNCHANGED <<storeVars, phone, submits, reqs>>
          ELSE /\ phone' = [phone EXCEPT ![j.e] = "fail"]
               /\ job' = [job EXCEPT ![r.w] = NoJob]
               /\ UNCHANGED <<storeVars, submits, reqs, cas, tagCtr>>

\* 30ms 逾時：回覆手機失敗（之後才到的 store 回覆會被忽略，但 cas 可能已生效）
Timeout(w) ==
  /\ job[w] # NoJob
  /\ phone' = [phone EXCEPT ![job[w].e] = "fail"]
  /\ job' = [job EXCEPT ![w] = NoJob]
  /\ UNCHANGED <<storeVars, submits, reqs, cas, replies, tagCtr>>

\* ---- 規格 ----

Init ==
  /\ version = 0
  /\ balances = [e \in Expenses |-> 0]
  /\ applied = <<>>
  /\ phone = [e \in Expenses |-> "idle"]
  /\ submits = [e \in Expenses |-> 0]
  /\ reqs = {}
  /\ job = [w \in Workers |-> NoJob]
  /\ cas = {}
  /\ replies = {}
  /\ tagCtr = 0

Next ==
  \/ \E e \in Expenses : Submit(e) \/ LoseReq(e) \/ \E w \in Workers : Accept(w, e)
  \/ \E w \in Workers : Timeout(w)
  \/ \E r \in replies : Recv(r)
  \/ \E m \in cas : ProcessCas(m)

Spec == Init /\ [][Next]_vars

\* ---- 型別與不變式 ----

TypeOK ==
  /\ version \in Nat
  /\ balances \in [Expenses -> Nat]
  /\ applied \in Seq(Expenses)
  /\ phone \in [Expenses -> {"idle", "waiting", "ok", "fail"}]
  /\ submits \in [Expenses -> 0..MaxSubmits]
  /\ reqs \subseteq Expenses

\* R1：每一筆 expense id 在 applied 裡最多出現一次
R1 ==
  \A e \in Expenses :
    Cardinality({i \in 1..Len(applied) : applied[i] = e}) <= 1

\* R2：手機收到 ok 的 expense，其 id 一定在 applied 裡
R2 ==
  \A e \in Expenses :
    phone[e] = "ok" => \E i \in 1..Len(applied) : applied[i] = e

=============================================================================

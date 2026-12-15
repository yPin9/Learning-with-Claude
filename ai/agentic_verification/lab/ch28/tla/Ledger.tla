------------------------------ MODULE Ledger ------------------------------
(* Ch 22 帳本服務的設計模型：手機送「記一筆花費」，任一台 worker 接手，        *)
(* 向 store 讀帳本、寫回帳本。Mode 選 worker 的寫法：                       *)
(*   "v1" 讀-改-寫；"v2" compare-and-set；"v3" CAS + 用 expense id 冪等      *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS Expenses,   \* 要記的花費（每筆由一支手機送出）
          Workers,    \* API worker
          Mode,       \* "v1" | "v2" | "v3"
          Timeouts,   \* TRUE：手機等太久會放棄這次、再送一次（不知道上一次成功沒有）
          AtomicRMW,  \* TRUE：把「讀」和「寫」當成同一步（模型太粗的版本）
          MaxTries    \* 每筆最多送幾次（讓狀態空間有限）

VARIABLES applied,  \* store 裡已套用的 expense id，依寫入順序
          ver,      \* store 的版本號，每次寫入 +1
          inbox,    \* 已送出、還沒有 worker 接手的請求
          wk,       \* 每台 worker 的狀態
          cl,       \* 每支手機的狀態
          replies   \* 已送出、手機還沒收到的 ok 回覆

vars == <<applied, ver, inbox, wk, cl, replies>>

Idle == [st |-> "idle", e |-> "none", snap |-> <<>>, sver |-> 0]
Range(s) == {s[i] : i \in 1..Len(s)}

Init == /\ applied = <<>>
        /\ ver = 0
        /\ inbox = {}
        /\ wk = [w \in Workers |-> Idle]
        /\ cl = [e \in Expenses |-> [st |-> "new", tries |-> 0]]
        /\ replies = {}

\* 手機第一次送出
Send(e) == /\ cl[e].st = "new"
           /\ cl' = [cl EXCEPT ![e] = [st |-> "wait", tries |-> 1]]
           /\ inbox' = inbox \cup {[e |-> e, try |-> 1]}
           /\ UNCHANGED <<applied, ver, wk, replies>>

\* 逾時重送：舊的那次可能還在某台 worker 手上，手機不知道
Timeout(e) == /\ Timeouts
              /\ cl[e].st = "wait"
              /\ cl[e].tries < MaxTries
              /\ cl' = [cl EXCEPT ![e].tries = @ + 1]
              /\ inbox' = inbox \cup {[e |-> e, try |-> cl[e].tries + 1]}
              /\ UNCHANGED <<applied, ver, wk, replies>>

\* 閒著的 worker 接下任何一個請求（負載平衡器隨機分派）
Pick(w) == /\ wk[w].st = "idle"
           /\ \E r \in inbox :
                /\ inbox' = inbox \ {r}
                /\ wk' = [wk EXCEPT ![w] = [Idle EXCEPT !.st = "got", !.e = r.e]]
           /\ UNCHANGED <<applied, ver, cl, replies>>

Done(w) == /\ wk' = [wk EXCEPT ![w] = Idle]
           /\ replies' = replies \cup {wk[w].e}

\* 讀帳本（v3 讀到自己已經在裡面就直接回 ok）
Read(w) == /\ ~AtomicRMW
           /\ wk[w].st = "got"
           /\ IF Mode = "v3" /\ wk[w].e \in Range(applied)
                THEN Done(w)
                ELSE /\ wk' = [wk EXCEPT ![w].st = "read", ![w].snap = applied, ![w].sver = ver]
                     /\ UNCHANGED replies
           /\ UNCHANGED <<applied, ver, inbox, cl>>

\* 寫回：v1 直接覆蓋；v2/v3 版本不符就回去重讀
Write(w) == /\ wk[w].st = "read"
            /\ IF Mode = "v1" \/ ver = wk[w].sver
                 THEN /\ applied' = Append(wk[w].snap, wk[w].e)
                      /\ ver' = ver + 1
                      /\ Done(w)
                 ELSE /\ wk' = [wk EXCEPT ![w].st = "got"]
                      /\ UNCHANGED <<applied, ver, replies>>
            /\ UNCHANGED <<inbox, cl>>

\* 模型太粗：讀和寫在同一步完成，中間不可能插進別人
ReadWrite(w) == /\ AtomicRMW
                /\ wk[w].st = "got"
                /\ IF Mode = "v3" /\ wk[w].e \in Range(applied)
                     THEN UNCHANGED <<applied, ver>>
                     ELSE /\ applied' = Append(applied, wk[w].e)
                          /\ ver' = ver + 1
                /\ Done(w)
                /\ UNCHANGED <<inbox, cl>>

\* 手機收到 ok
Recv(e) == /\ e \in replies
           /\ replies' = replies \ {e}
           /\ cl' = [cl EXCEPT ![e].st = IF @ = "wait" THEN "done" ELSE @]
           /\ UNCHANGED <<applied, ver, inbox, wk>>

AllDone == \A e \in Expenses : cl[e].st = "done"
Quiet   == inbox = {} /\ replies = {} /\ \A w \in Workers : wk[w].st = "idle"

Next == \/ \E e \in Expenses : Send(e) \/ Timeout(e) \/ Recv(e)
        \/ \E w \in Workers : Pick(w) \/ Read(w) \/ Write(w) \/ ReadWrite(w)
        \/ (AllDone /\ Quiet /\ UNCHANGED vars)   \* 正常結束：允許停在這裡，不算 deadlock

Spec == Init /\ [][Next]_vars

\* ---- 不變式 ----
TypeOK == /\ Range(applied) \subseteq Expenses
          /\ \A e \in Expenses : cl[e].st \in {"new", "wait", "done"}
NoDup == \A i, j \in 1..Len(applied) : i # j => applied[i] # applied[j]
AckedIsApplied == \A e \in Expenses : cl[e].st = "done" => e \in Range(applied)

\* 非空洞檢查用：故意寫一條「永遠不會全部完成」，TLC 應該給出一條走到完成的軌跡
NeverAllDone == ~(AllDone /\ Quiet)

Symm == Permutations(Workers)
=============================================================================

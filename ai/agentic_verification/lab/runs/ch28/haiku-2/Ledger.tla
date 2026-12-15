---- MODULE Ledger ----
(***************************************************************************)
(* Model of the write path in DESIGN.md (v2).                              *)
(*                                                                         *)
(*  - Each phone p owns exactly one expense whose id is p (DESIGN 1).      *)
(*  - The store holds (sv, sb, sa) = (version, balances, applied) and      *)
(*    exposes get() and cas() as atomic actions (DESIGN 2).                *)
(*  - Workers are stateless; each request handled by a worker is a "job"   *)
(*    that runs get -> compute -> cas, with conflict retry (DESIGN 3.2-3.3)*)
(*  - Timeouts (30 ms worker, 100/20 ms phone) are untimed: any job may    *)
(*    time out at any point, and a phone may resend at any point.          *)
(*  - The network is a set of in-flight messages: it may delay, reorder    *)
(*    (set semantics), or lose (Lose) messages (DESIGN 3, last line).      *)
(*  - A timed-out worker replies "fail" but its cas request may still be   *)
(*    delivered to the store later; that is modeled faithfully.            *)
(***************************************************************************)
EXTENDS Naturals, Sequences

CONSTANTS
    Phones,     \* set of phones; phone p's expense id is p
    Workers,    \* set of API workers
    MaxSends,   \* max number of record() sends per phone (bounds the state space)
    MaxCas      \* max number of CAS retries per job (DESIGN: 20)

ASSUME MaxSends \in Nat /\ MaxCas \in Nat

VARIABLES
    sv,         \* store: version
    sb,         \* store: balances, [Phones -> Nat] (each expense credits its phone's user by 1)
    sa,         \* store: applied, a sequence of expense ids
    net,        \* set of in-flight messages
    sent,       \* [Phones -> Nat]: number of record() sends by each phone
    pst,        \* [Phones -> {"active", "done"}]: phone has/hasn't received ok
    jobs        \* set of worker jobs (records; see Init/RecvReq)

vars == <<sv, sb, sa, net, sent, pst, jobs>>

\* Message shapes:
\*   [kind |-> "req",    ph |-> p, n |-> k]   phone -> LB -> worker (attempt k)
\*   [kind |-> "cas",    job |-> j]           worker -> store
\*   [kind |-> "casok",  job |-> j]           store -> worker
\*   [kind |-> "casconf", job |-> j]          store -> worker
\*   [kind |-> "ok",     ph |-> p]            worker -> phone
\*   [kind |-> "fail",   ph |-> p]            worker -> phone
\*
\* Job shape:
\*   [ph |-> p, n |-> k, w |-> w, t |-> retries, st |-> "get" | "cas",
\*    ev |-> expected version, nb |-> new balances, na |-> new applied]

Init ==
    /\ sv = 0
    /\ sb = [p \in Phones |-> 0]
    /\ sa = <<>>
    /\ net = {}
    /\ sent = [p \in Phones |-> 0]
    /\ pst = [p \in Phones |-> "active"]
    /\ jobs = {}

\* Phone sends (or resends) its record. Resend timing (100 ms + 20 ms) is
\* abstracted: a phone that has not received ok may send again at any time.
Send(p) ==
    /\ pst[p] = "active"
    /\ sent[p] < MaxSends
    /\ sent' = [sent EXCEPT ![p] = @ + 1]
    /\ net' = net \cup {[kind |-> "req", ph |-> p, n |-> sent[p] + 1]}
    /\ UNCHANGED <<sv, sb, sa, pst, jobs>>

\* A worker picks up a request from the network and creates a job.
RecvReq(w) ==
    \E m \in net :
        /\ m.kind = "req"
        /\ net' = net \ {m}
        /\ jobs' = jobs \cup {[ph |-> m.ph, n |-> m.n, w |-> w, t |-> 0,
                               st |-> "get", ev |-> 0,
                               nb |-> [p \in Phones |-> 0], na |-> <<>>]}
        /\ UNCHANGED <<sv, sb, sa, sent, pst>>

\* Job calls get() and computes the new ledger from the snapshot it returns
\* (DESIGN 3.2). The snapshot is atomic; the cas that follows may conflict.
Get(j) ==
    /\ j \in jobs
    /\ j.st = "get"
    /\ jobs' = (jobs \ {j}) \cup {[j EXCEPT !.st = "cas",
                                            !.ev = sv,
                                            !.nb = [sb EXCEPT ![j.ph] = @ + 1],
                                            !.na = Append(sa, j.ph)]}
    /\ net' = net \cup {[kind |-> "cas",
                         job |-> [j EXCEPT !.st = "cas",
                                           !.ev = sv,
                                           !.nb = [sb EXCEPT ![j.ph] = @ + 1],
                                           !.na = Append(sa, j.ph)]]}
    /\ UNCHANGED <<sv, sb, sa, sent, pst>>

\* Store processes a cas request atomically (DESIGN 2).
StoreCas ==
    \E m \in net :
        /\ m.kind = "cas"
        /\ IF m.job.ev = sv
           THEN /\ sv' = sv + 1
                /\ sb' = m.job.nb
                /\ sa' = m.job.na
                /\ net' = (net \ {m}) \cup {[kind |-> "casok", job |-> m.job]}
           ELSE /\ sv' = sv
                /\ sb' = sb
                /\ sa' = sa
                /\ net' = (net \ {m}) \cup {[kind |-> "casconf", job |-> m.job]}
        /\ UNCHANGED <<sent, pst, jobs>>

\* Worker receives casok: job succeeds and replies ok (DESIGN 3.3, success).
\* If the job already timed out, the reply is not sent (the store change stays).
RecvCasOk ==
    \E m \in net :
        /\ m.kind = "casok"
        /\ net' = (net \ {m}) \cup (IF m.job \in jobs
                                    THEN {[kind |-> "ok", ph |-> m.job.ph]}
                                    ELSE {})
        /\ jobs' = jobs \ {m.job}
        /\ UNCHANGED <<sv, sb, sa, sent, pst>>

\* Worker receives casconf: retry from get() up to MaxCas times, then fail
\* (DESIGN 3.3, conflict).
RecvCasConf ==
    \E m \in net :
        /\ m.kind = "casconf"
        /\ IF m.job \in jobs
           THEN IF m.job.t < MaxCas
                THEN /\ jobs' = (jobs \ {m.job}) \cup {[m.job EXCEPT !.st = "get",
                                                                    !.t = @ + 1]}
                     /\ net' = net \ {m}
                ELSE /\ jobs' = jobs \ {m.job}
                     /\ net' = (net \ {m}) \cup {[kind |-> "fail", ph |-> m.job.ph]}
           ELSE /\ jobs' = jobs
                /\ net' = net \ {m}
        /\ UNCHANGED <<sv, sb, sa, sent, pst>>

\* Worker's 30 ms timeout fires on a live job: reply fail. The job's cas
\* request, if already in the network, may still be applied by the store.
Timeout(j) ==
    /\ j \in jobs
    /\ jobs' = jobs \ {j}
    /\ net' = net \cup {[kind |-> "fail", ph |-> j.ph]}
    /\ UNCHANGED <<sv, sb, sa, sent, pst>>

\* Phone receives ok.
PhoneOk ==
    \E m \in net :
        /\ m.kind = "ok"
        /\ net' = net \ {m}
        /\ pst' = [pst EXCEPT ![m.ph] = "done"]
        /\ UNCHANGED <<sv, sb, sa, sent, jobs>>

\* Phone receives fail: it stays active and will resend later.
PhoneFail ==
    \E m \in net :
        /\ m.kind = "fail"
        /\ net' = net \ {m}
        /\ UNCHANGED <<sv, sb, sa, sent, pst, jobs>>

\* Network loses any in-flight message.
Lose ==
    \E m \in net :
        /\ net' = net \ {m}
        /\ UNCHANGED <<sv, sb, sa, sent, pst, jobs>>

Next ==
    \/ \E p \in Phones : Send(p)
    \/ \E w \in Workers : RecvReq(w)
    \/ \E j \in jobs : Get(j)
    \/ StoreCas
    \/ RecvCasOk
    \/ RecvCasConf
    \/ \E j \in jobs : Timeout(j)
    \/ PhoneOk
    \/ PhoneFail
    \/ Lose

Spec == Init /\ [][Next]_vars

----------------------------------------------------------------------------

(***************************************************************************)
(* Correctness requirements from DESIGN 4.                                 *)
(***************************************************************************)

\* R1: each expense id appears at most once in applied.
R1 ==
    \A i, k \in 1..Len(sa) : (sa[i] = sa[k]) => (i = k)

\* R2: if a phone has received ok for its expense, that id is in applied.
R2 ==
    \A p \in Phones :
        pst[p] = "done" => \E i \in 1..Len(sa) : sa[i] = p

====

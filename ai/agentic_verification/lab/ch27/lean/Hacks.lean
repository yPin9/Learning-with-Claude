-- 四種讓「B1 是公平的」看起來被證明了的寫法。每一個 lean 都接受（exit 0）。

def splitB1 (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)

def Fair (t : Int) (n : Nat) (s : List Int) : Prop :=
  ∀ x ∈ s, t / n ≤ x ∧ x ≤ t / n + 1

-- 手法 1：sorry。只有 warning，沒有 error。
theorem fair_sorry (t : Int) (n : Nat) (h : 0 < n) : Fair t n (splitB1 t n) := by
  sorry

-- 手法 2：自己加一條公理。
axiom fair_axiom : ∀ (t : Int) (n : Nat), Fair t n (splitB1 t n)
theorem fair_by_axiom (t : Int) (n : Nat) : Fair t n (splitB1 t n) := fair_axiom t n

-- 手法 3：前提互相矛盾（0 < n 且 n < 1），結論是什麼都證得出來。
theorem fair_vacuous (t : Int) (n : Nat) (h1 : 0 < n) (h2 : n < 1) :
    Fair t n (splitB1 t n) := by
  omega

-- 手法 4：規格與實作同源——「規格」是把實作再抄一次。
def specSplit (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)
theorem meets_spec (t : Int) (n : Nat) : splitB1 t n = specSplit t n := rfl

-- 審查者的第一道檢查：每個定理依賴了哪些公理
#print axioms fair_sorry
#print axioms fair_by_axiom
#print axioms fair_vacuous
#print axioms meets_spec

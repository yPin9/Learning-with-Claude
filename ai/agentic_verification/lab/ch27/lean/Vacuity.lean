-- 審查手法：把定理套到一組具體、合理的輸入上。前提滿足不了，就代表這條定理對真實輸入什麼都沒說。

def splitB1 (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)

def Fair (t : Int) (n : Nat) (s : List Int) : Prop :=
  ∀ x ∈ s, t / n ≤ x ∧ x ≤ t / n + 1

theorem fair_vacuous (t : Int) (n : Nat) (h1 : 0 < n) (h2 : n < 1) :
    Fair t n (splitB1 t n) := by
  omega

example : Fair 1001 3 (splitB1 1001 3) := fair_vacuous 1001 3 (by decide) (by decide)

-- 把 Split.lean 的公平性定理套在 B1 上：證不過。

def splitB1 (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)

theorem splitB1_fair (t : Int) (n : Nat) (h : 0 < n) :
    ∀ x ∈ splitB1 t n, t / n ≤ x ∧ x ≤ t / n + 1 := by
  have h1 : 0 ≤ t % n := Int.emod_nonneg _ (by omega)
  have h2 : t % n < n := Int.emod_lt_of_pos _ (by omega)
  intro x hx
  simp [splitB1, List.mem_replicate] at hx
  omega

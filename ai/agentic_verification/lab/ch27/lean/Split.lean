-- 把 t 分給 n 個人（等權重）。不用 mathlib，只用 Lean 4 核心。

def sumL : List Int → Int
  | [] => 0
  | x :: xs => x + sumL xs

theorem sumL_append (a b : List Int) : sumL (a ++ b) = sumL a + sumL b := by
  induction a with
  | nil => simp [sumL]
  | cons x xs ih => simp [sumL, ih]; omega

theorem sumL_replicate (k : Nat) (x : Int) : sumL (List.replicate k x) = k * x := by
  induction k with
  | zero => simp [sumL]
  | succ k ih => simp [List.replicate_succ, sumL, ih, Int.add_mul]; omega

-- 修正版：q = t / n（向負無窮取整），r = t % n（0 ≤ r < n）；前 r 人拿 q+1，其餘拿 q
def split (t : Int) (n : Nat) : List Int :=
  List.replicate (t % n).toNat (t / n + 1) ++ List.replicate (n - (t % n).toNat) (t / n)

-- B1：零頭 r 全給第一個人
def splitB1 (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)

#eval split 1001 3
#eval splitB1 1001 3
#eval split (-10) 3
#eval splitB1 (-10) 3

theorem split_length (t : Int) (n : Nat) (h : 0 < n) : (split t n).length = n := by
  have h1 : 0 ≤ t % n := Int.emod_nonneg _ (by omega)
  have h2 : t % n < n := Int.emod_lt_of_pos _ (by omega)
  simp [split]
  omega

theorem split_sum (t : Int) (n : Nat) (h : 0 < n) : sumL (split t n) = t := by
  have h1 : 0 ≤ t % n := Int.emod_nonneg _ (by omega)
  have h2 : t % n < n := Int.emod_lt_of_pos _ (by omega)
  have h3 := Int.mul_ediv_add_emod t n
  have hsub : ((n - (t % n).toNat : Nat) : Int) = n - t % n := by omega
  simp [split, sumL_append, sumL_replicate, hsub, Int.max_eq_left h1]
  generalize t / n = q at *
  generalize t % n = r at *
  rw [Int.mul_add, Int.sub_mul, Int.mul_one]
  omega

theorem split_fair (t : Int) (n : Nat) :
    ∀ x ∈ split t n, t / n ≤ x ∧ x ≤ t / n + 1 := by
  intro x hx
  simp [split, List.mem_replicate] at hx
  omega

#print axioms split_sum
#print axioms split_fair

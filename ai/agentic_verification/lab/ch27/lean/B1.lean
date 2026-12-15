-- B1 版：零頭全給第一個人。弱規格證得過，具體反例用 decide 驗。

def sumL : List Int → Int
  | [] => 0
  | x :: xs => x + sumL xs

theorem sumL_replicate (k : Nat) (x : Int) : sumL (List.replicate k x) = k * x := by
  induction k with
  | zero => simp [sumL]
  | succ k ih => simp [List.replicate_succ, sumL, ih, Int.add_mul]; omega

def splitB1 (t : Int) (n : Nat) : List Int :=
  (t / n + t % n) :: List.replicate (n - 1) (t / n)

-- 弱規格 1：長度對
theorem splitB1_length (t : Int) (n : Nat) (h : 0 < n) : (splitB1 t n).length = n := by
  simp [splitB1]
  omega

-- 弱規格 2：總和對
theorem splitB1_sum (t : Int) (n : Nat) (h : 0 < n) : sumL (splitB1 t n) = t := by
  have h3 := Int.mul_ediv_add_emod t n
  have hc : ((n - 1 : Nat) : Int) = n - 1 := by omega
  simp [splitB1, sumL, sumL_replicate, hc]
  generalize t / n = q at *
  generalize t % n = r at *
  rw [Int.sub_mul, Int.one_mul]
  omega

-- 具體反例：1001 分 3 人時，有人拿到 335，超出 [333, 334]
theorem splitB1_unfair :
    ¬ (∀ x ∈ splitB1 1001 3, (1001 : Int) / 3 ≤ x ∧ x ≤ (1001 : Int) / 3 + 1) := by
  decide

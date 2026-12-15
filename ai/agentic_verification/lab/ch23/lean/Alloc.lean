-- 三個人、權重相同時的修正版 allocate：先平分，零頭 r（0 ≤ r < 3）從第一人開始各 +1
def split3 (t : Int) : Int × Int × Int :=
  (t / 3 + (if 0 < t % 3 then 1 else 0), t / 3 + (if 1 < t % 3 then 1 else 0), t / 3)

#eval split3 1001
#eval split3 (-10)

theorem split3_sum (t : Int) :
    (split3 t).1 + (split3 t).2.1 + (split3 t).2.2 = t := by
  simp only [split3]
  split <;> split <;> omega

theorem split3_fair (t : Int) :
    (split3 t).1 - (split3 t).2.2 ≤ 1 ∧ (split3 t).2.2 ≤ (split3 t).2.1
      ∧ (split3 t).2.1 ≤ (split3 t).1 := by
  simp only [split3]
  split <;> split <;> omega

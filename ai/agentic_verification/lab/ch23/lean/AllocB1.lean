-- B1：零頭 t % 3 全給第一人
def split3B1 (t : Int) : Int × Int × Int := (t / 3 + t % 3, t / 3, t / 3)

#eval split3B1 (-1)

theorem split3B1_sum (t : Int) :
    (split3B1 t).1 + (split3B1 t).2.1 + (split3B1 t).2.2 = t := by
  simp only [split3B1]
  omega

theorem split3B1_fair (t : Int) : (split3B1 t).1 - (split3B1 t).2.2 ≤ 1 := by
  simp only [split3B1]
  omega

-- 證明「不公平」本身：在 t = -1 時，第一人和第三人差 2
theorem split3B1_unfair : ¬ ((split3B1 (-1)).1 - (split3B1 (-1)).2.2 ≤ 1) := by
  decide

#print axioms split3B1_sum
#print axioms split3B1_unfair

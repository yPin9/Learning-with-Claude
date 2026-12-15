; Ch 24：tabsplit 原版 allocate（B1）在 3 個「同權重」的人上的公平性，SMT-LIB 2 手寫版
(set-logic QF_NIA)                      ; 無量詞、非線性整數算術（total * w 是兩個變數相乘）
(declare-const total Int)
(declare-const w Int)                   ; 三人同權重，所以只要一個 w
(assert (> w 0))
(define-fun s () Int (div (* total w) (* 3 w)))      ; 每人先拿 floor(total*w / wsum)
(define-fun r () Int (- total (* 3 s)))              ; 零頭
(define-fun first () Int (+ s r))                    ; B1：零頭全給第一人
(assert (> (- first s) 1))              ; 否定規格 2：第一人和第二人差超過 1
(check-sat)
(get-value (total w first s))

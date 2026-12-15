/* Ch 25：用 CBMC 直接驗 C。split() 把 total 平分給 n 人，零頭從第一人開始每人 +1。
 * 預設編譯是有 bug 的版本：迴圈條件寫成 <=（多寫一格），負數 total 的零頭沒處理。
 * cbmc -DFIXED 會編譯修正版。 */
#include <stdint.h>
#include <stdlib.h>

#define MAXN 4

void split(int32_t total, int32_t n, int32_t *out) {
    int32_t base = total / n;   /* C 的 / 向零取整 */
    int32_t rem = total % n;    /* 所以 total < 0 時 rem <= 0 */
#ifndef FIXED
    for (int32_t i = 0; i <= n; i++) {          /* bug 1：應該是 i < n */
        out[i] = base + (i < rem ? 1 : 0);      /* bug 2：rem < 0 時一個都不補 */
    }
#else
    if (rem < 0) { base -= 1; rem += n; }       /* 改成向下取整，rem 落在 [0, n) */
    for (int32_t i = 0; i < n; i++) {
        out[i] = base + (i < rem ? 1 : 0);
    }
#endif
}

/* 驗證 harness：沒有初始值的區域變數在 CBMC 裡是「任意值」（nondet） */
void harness_array(void) {
    int32_t total, n;
    __CPROVER_assume(1 <= n && n <= MAXN);
    int32_t out[MAXN + 1];          /* 多開一格，讓 bug 1 不越界，好看到 bug 2 */
    split(total, n, out);
    int64_t sum = 0;
    for (int32_t i = 0; i < n; i++) {
        sum += out[i];
        __CPROVER_assert(out[i] - out[0] <= 1 && out[0] - out[i] <= 1, "fair");
    }
    __CPROVER_assert(sum == total, "sum preserved");
}

void harness_heap(void) {
    int32_t total, n;
    __CPROVER_assume(1 <= n && n <= MAXN);
    int32_t *out = malloc(sizeof(int32_t) * n);   /* 剛好 n 格 */
    if (out == NULL) return;
    split(total, n, out);
    free(out);
}

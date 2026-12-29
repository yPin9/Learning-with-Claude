# Ch 43 — 並行漏洞

> **目標**：能在程式碼裡認出四種並行漏洞（TOCTOU、double fetch、race 造成的 use-after-free、refcount race），說明攻擊者如何利用時間差，並寫出經得起推敲的修補。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4、glibc 2.35、kernel 6.18。所有示範都只針對**自己寫的程式**，在自己的目錄與帳號下執行。歷史 CVE 只講成因與修補，不附攻擊程式。

## 為什麼需要這個？

前面的章節把 race 當成 bug：機率很低、偶爾算錯。安全領域的看法不同，因為**攻擊者會主動製造時機**。

一百萬次才發生一次的事，對能一秒嘗試十萬次的人來說是十秒。他還能讓系統變忙、選擇時間點、同時開很多條 thread。所以評估這類 bug 時，不能用「自然發生的機率」，要問「能不能一直重試」和「贏一次會得到什麼」。

這類漏洞也特別容易通過審查。每一行單獨看都對：有檢查權限、有檢查長度、有檢查物件存在。錯的是**行與行之間**。

## 先建立直覺

你在門口驗票，票沒問題，轉身去開門。這一瞬間，持票人換成了另一個人。你驗過的是甲，放進去的是乙。

```text
          檢查 (check)            使用 (use)
你    ──────●──────────────────────●──────▶ 時間
            │◀──── race window ───▶│
攻擊者 ─────────────── 換掉 ───────────────▶
```

這就是 **TOCTOU**（time-of-check to time-of-use）。本章四種漏洞都是這個形狀，差別在於「被換掉的東西」：

| 類型 | 檢查的是 | 使用時被換掉的是 |
|---|---|---|
| 檔案 TOCTOU | 路徑指到的檔案 | 路徑的指向 |
| Double fetch | 共享記憶體裡的值 | 同一位址的內容 |
| Race UAF | 物件存在 | 物件的生命週期 |
| Refcount race | 還有人持有引用 | 計數歸零的時刻 |

動作做快一點**不是**修補，只是讓窗口變小。修補是讓「驗的」和「放進去的」必定是同一個。

> 這些都是 [Ch 4](./04-race-condition.md) 說的 race condition，但不一定是 data race。檔案系統的 TOCTOU 沒有任何共享記憶體，**TSan 完全看不到**。

## 漏洞一：檔案系統的 TOCTOU

情境：一個權限較高的程式要讀使用者放在 `inbox/` 的檔案。它怕使用者放 symlink（符號連結，指向另一個路徑的檔案）騙它讀機密檔，所以先檢查。

示範程式用一條 thread 扮演對手，不斷把 `note` 在普通檔案與 symlink 之間切換。`secret.txt` 是程式自己建立的假機密。

```c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static atomic_int stop;

/* 有洞：lstat 檢查的是「那一刻的名字」，open 用的是「後來的名字」 */
static int open_checked(const char *path) {
    struct stat st;
    if (lstat(path, &st) != 0 || !S_ISREG(st.st_mode)) return -1;
    return open(path, O_RDONLY | O_CLOEXEC);
}
/* 修補：先開再檢查，檢查對象是已經拿在手上的 fd */
static int open_fixed(const char *path) {
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    if (fd < 0) return -1;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode)) { close(fd); return -1; }
    return fd;
}
/* 另一條 thread 不斷把 inbox/note 在「一般檔案」與「symlink」之間切換 */
static void *swapper(void *arg) {
    (void)arg;
    while (!atomic_load(&stop)) {
        int fd = open("inbox/tmp", O_CREAT | O_WRONLY | O_TRUNC, 0600);
        if (fd < 0 || write(fd, "public", 6) != 6) { perror("tmp"); exit(1); }
        close(fd);
        rename("inbox/tmp", "inbox/note");
        if (symlink("../secret.txt", "inbox/tmp") != 0) { perror("symlink"); exit(1); }
        rename("inbox/tmp", "inbox/note");
    }
    return NULL;
}
int main(int argc, char **argv) {
    int (*fn)(const char *) = argc > 1 && !strcmp(argv[1], "fixed") ? open_fixed : open_checked;
    enum { TRIES = 200000 };
    pthread_t t;
    int leaked = 0, okay = 0, refused = 0;
    char b[16];
    mkdir("inbox", 0700);
    unlink("inbox/tmp");
    int s = open("secret.txt", O_CREAT | O_WRONLY | O_TRUNC, 0600);
    if (s < 0 || write(s, "SECRET", 6) != 6) return 1;
    close(s);
    pthread_create(&t, NULL, swapper, NULL);
    for (int i = 0; i < TRIES; i++) {
        int fd = fn("inbox/note");
        if (fd < 0) { refused++; continue; }
        ssize_t n = read(fd, b, sizeof b);
        close(fd);
        if (n == 6 && !memcmp(b, "SECRET", 6)) leaked++; else okay++;
    }
    atomic_store(&stop, 1);
    pthread_join(t, NULL);
    printf("tries=%d ok=%d refused=%d LEAKED=%d\n", TRIES, okay, refused, leaked);
}
```

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread toctou.c -o toctou
timeout 20 ./toctou; timeout 20 ./toctou fixed
```

各取一次結果（你的數字會不同）：

```text
tries=200000 ok=2997 refused=196867 LEAKED=136
tries=200000 ok=10713 refused=189287 LEAKED=0
```

有洞的版本跑三次，外洩 136、111、154 次；修補版三次都是 0。**檢查的內容完全正確，還是漏了**。

### 底層機制：路徑不是檔案

路徑是一個名字，每次系統呼叫都會**重新解析**：

```text
lstat("inbox/note")                       open("inbox/note")
   │ 走目錄：inbox → note                    │ 再走一次：inbox → note
   ▼                                         ▼
 inode 100（普通檔案）✔        rename()      inode 200（symlink）→ secret.txt
                          ◀── 名字改指向 ──
```

inode 是檔案系統裡代表檔案本體的物件；目錄是一張「名字到 inode」的表。`rename` 原子地換掉表中的一格。兩次查表之間沒有鎖，你也不能要求整個系統在你檢查期間不准改檔名。

**File descriptor 則綁定在已開啟的檔案上**，之後名字怎麼換都不影響它。所以原則是：

> **先取得物件，再檢查手上這個物件。** 用 `open` 加 `fstat(fd)`，不要用 `stat(path)` 加 `open(path)`。

`open_fixed` 的每個旗標都有理由：

- `O_NOFOLLOW`：最後一段是 symlink 就失敗，錯誤碼是 `ELOOP`。
- `O_NONBLOCK`：對手若放的是 FIFO（具名管線），`open` 會卡住等另一端；加了就不會。
- `O_CLOEXEC`：避免之後 `exec` 時把 fd 洩漏給子行程。
- `fstat` 與 `S_ISREG`：檢查對象是 fd，沒有第二次路徑解析。

`access()` 加 `open()` 是同一種錯誤的經典版本：set-user-ID 程式用 `access` 問「真正的使用者能不能讀」，再用較高的權限 `open`。正確做法是先放棄多餘的權限再直接 `open`，讓 kernel 在同一個操作裡檢查並開啟。

### `O_NOFOLLOW` 只管最後一段

如果中間的**目錄**是 symlink 呢？

```c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/openat2.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
static void try(const char *what, int fd) {
    if (fd >= 0) { printf("%-28s opened\n", what); close(fd); }
    else printf("%-28s %s\n", what, strerror(errno));
}
static int in_dir(int dir, const char *p) {
    struct open_how how = { .flags = O_RDONLY | O_CLOEXEC,
                            .resolve = RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS };
    return syscall(SYS_openat2, dir, p, &how, sizeof how);   /* glibc 2.35 沒有包裝函式 */
}
int main(void) {
    mkdir("root", 0700); mkdir("root/sub", 0700); mkdir("outside", 0700);
    close(open("root/sub/f", O_CREAT | O_WRONLY, 0600));
    close(open("outside/f", O_CREAT | O_WRONLY, 0600));
    unlink("root/link"); if (symlink("../outside", "root/link")) return 1;
    int dir = open("root", O_PATH | O_DIRECTORY | O_CLOEXEC);
    try("O_NOFOLLOW link/f", openat(dir, "link/f", O_RDONLY | O_NOFOLLOW));
    try("openat2 link/f", in_dir(dir, "link/f"));
    try("openat2 ../outside/f", in_dir(dir, "../outside/f"));
    try("openat2 sub/f", in_dir(dir, "sub/f"));
}
```

```text
O_NOFOLLOW link/f            opened
openat2 link/f               Too many levels of symbolic links
openat2 ../outside/f         Invalid cross-device link
openat2 sub/f                opened
```

第一行就是常見的誤會：`link/f` 照樣被打開，因為 symlink 在中間。`openat2`（Linux 5.6 起）把限制交給 kernel，在**同一次解析過程中**執行：

- `RESOLVE_NO_SYMLINKS`：任何一段都不准是 symlink，否則回 `ELOOP`。
- `RESOLVE_BENEATH`：不准離開起始目錄，否則回 `EXDEV`。
- 路徑含 `..` 而 kernel 無法確認沒有逃出去時，可能回 `EAGAIN`，可以重試。

不能用 `openat2` 時，用 `openat(dirfd, …, O_NOFOLLOW)` 一段一段往下走。另一個有效的辦法是**不要共用目錄**：對手沒有寫入權限，就換不了名字。

## 漏洞二：Double fetch

**信任邊界**是「一邊不能相信另一邊」的分界，例如 kernel 與使用者程式、兩個行程之間的共享記憶體。Double fetch 指高權限的一方，從對方**仍然能改**的記憶體讀了兩次同一個值：第一次檢查，第二次使用。

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

enum { CAP = 16, MAXMSG = 64, TRIES = 5000000 };
struct msg { _Atomic unsigned len; char data[MAXMSG]; };   /* 模擬兩個信任域共享的記憶體 */
static struct msg shared;
static atomic_int stop;

static void *flipper(void *a) {                /* 不受信任的一方：不停改長度 */
    (void)a;
    while (!atomic_load(&stop)) { atomic_store(&shared.len, 8); atomic_store(&shared.len, 64); }
    return NULL;
}
/* 回傳實際「打算」複製的長度；為了安全示範，這裡只回報，不真的溢位 */
static unsigned handle_bad(void) {
    if (atomic_load_explicit(&shared.len, memory_order_relaxed) > CAP) return 0;   /* fetch 1：檢查 */
    return atomic_load_explicit(&shared.len, memory_order_relaxed);                /* fetch 2：使用 */
}
static unsigned handle_good(void) {
    unsigned n = atomic_load_explicit(&shared.len, memory_order_relaxed);          /* 只讀一次 */
    return n > CAP ? 0 : n;
}
static void run(const char *name, unsigned (*f)(void)) {
    long ok = 0, rejected = 0, over = 0;
    for (int i = 0; i < TRIES; i++) {
        unsigned n = f();
        if (n == 0) rejected++; else if (n > CAP) over++; else ok++;
    }
    printf("%-4s ok=%ld rejected=%ld OVERFLOW=%ld\n", name, ok, rejected, over);
}
int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, flipper, NULL);
    run("bad", handle_bad); run("good", handle_good);
    atomic_store(&stop, 1);
    pthread_join(t, NULL);
}
```

```text
bad  ok=1478713 rejected=3467970 OVERFLOW=53317
good ok=1352837 rejected=3647163 OVERFLOW=0
```

500 萬次裡有五萬多次，通過了「不超過 16」的檢查，手上卻拿著 64。真實程式接著就會把 64 bytes 複製到 16 bytes 的 buffer。示範只回報長度，不真的溢位。

程式用 atomic，是為了讓示範本身沒有 data race。**atomic 沒有修好這個漏洞**：每次讀取都是原子的，但兩次讀取是兩件事。修補是**只讀一次，存進私有變數，檢查與使用都用那份複本**。

用一般變數讀共享記憶體則多一層風險：讀幾次由編譯器決定。我們把 `len` 改成一般的 `unsigned`，gcc 11 `-O2` 剛好把兩次讀取合併成一次，漏洞「消失」了；換個版本或旗標就可能回來，反方向（寫一次、讀兩次）也是允許的。所以 kernel 用 `READ_ONCE()` 或 `copy_from_user()` 明確取一份快照。

這類漏洞能被系統性地找出來。2013 年 Jurczyk 與 Coldwind 的 Bochspwn 研究在 CPU 模擬器上記錄 kernel 的記憶體存取，找「短時間內對同一個使用者位址讀了兩次」的模式，在 Windows kernel 找到一批漏洞。

## 漏洞三與四：生命週期的 race

**Use-after-free（UAF）**是記憶體已經釋放，還有人用舊指標存取它。多執行緒版本發生在「我拿到指標」和「我開始用」之間，別人把它釋放了。

常見的對策是 **reference count（引用計數，refcount）**：物件記錄有幾個人在用，最後一個放手的人負責釋放。但如果取得引用的方式不對，計數自己也會有 race。看 `get()`：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

struct obj { atomic_int ref; int payload; };
static _Atomic(struct obj *) slot;                 /* 全域表格，只有一格 */
static pthread_mutex_t table = PTHREAD_MUTEX_INITIALIZER;
static int fixed;

static void put(struct obj *o) {
    if (atomic_fetch_sub(&o->ref, 1) == 1) free(o);
}
static struct obj *get(void) {
    if (fixed) pthread_mutex_lock(&table);
    struct obj *o = atomic_load(&slot);            /* (1) 拿到指標 */
    if (o) atomic_fetch_add(&o->ref, 1);           /* (2) 增加計數：o 可能已在 (1)(2) 之間被釋放 */
    if (fixed) pthread_mutex_unlock(&table);
    return o;
}
static void replace(int v) {
    struct obj *n = malloc(sizeof *n), *old;
    if (!n) abort();
    atomic_init(&n->ref, 1); n->payload = v;       /* 1 = 表格自己持有的那份引用 */
    if (fixed) pthread_mutex_lock(&table);
    old = atomic_exchange(&slot, n);
    if (fixed) pthread_mutex_unlock(&table);
    if (old) put(old);
}
static void *reader(void *a) {
    long sum = 0;
    (void)a;
    for (int i = 0; i < 300000; i++) {
        struct obj *o = get();
        if (o) { sum += o->payload; put(o); }
    }
    return (void *)sum;
}
int main(int argc, char **argv) {
    (void)argv;
    fixed = argc > 1;
    pthread_t t[3];
    replace(0);
    for (int i = 0; i < 3; i++) pthread_create(&t[i], NULL, reader, NULL);
    for (int i = 1; i < 300000; i++) replace(i);
    for (int i = 0; i < 3; i++) pthread_join(t[i], NULL);
    put(atomic_exchange(&slot, NULL));
    puts("done");
}
```

計數的加減全是 atomic，看起來沒問題。用 ASan 跑：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=address ref.c -o ref_asan
timeout 60 ./ref_asan        # 有洞
timeout 60 ./ref_asan fixed  # 修補
```

```text
==918826==ERROR: AddressSanitizer: attempting double-free on 0x502000000390 in thread T1:
    #1 0x5b0dc1c526fe in put ref.c:12
    #2 0x5b0dc1c526fe in reader ref.c:35
freed by thread T0 here:
    #1 0x5b0dc1c52391 in main ref.c:45
```

（節錄。）跑六次，六次都失敗；修補版印出 `done`。不加 ASan 時，glibc 自己也發現 heap 壞掉：`free(): unaligned chunk detected in tcache 2`。

交錯過程：

```text
reader: get()                         main: replace()
(1) o = slot（ref = 1）
                                      slot 換成新物件
                                      put(舊)：ref 1 → 0，free(o)
(2) ref++ 寫進已釋放的記憶體  ← UAF
    讀 payload、put() 再把它 free 一次  ← double free
```

`fetch_add` 保證「加一」是原子的，**不保證加的對象還活著**。規則是：

> 只有在**確定計數不會同時歸零**的前提下，才能增加它。

讓前提成立有三種做法：

1. **查表和加計數放在同一把鎖裡**（本例的修補）。表格自己持有一份引用，而移除一定要拿同一把鎖，所以只要在鎖內看到它還在表裡，計數就至少是 1。
2. **`inc_not_zero`**：用 CAS 迴圈（[Ch 26](./26-atomics-cas.md)），看到 0 就放棄。但讀計數本身就要碰物件，所以必須另外保證記憶體還沒還回去，通常搭配 RCU。單獨使用沒有效果：我們把它換進 `ref.c`，ASan 仍然報 heap-use-after-free。
3. **延後回收**：hazard pointer、epoch、RCU，見 [Ch 39](./39-memory-reclamation.md)。

記憶體順序也有要求：放手的人對物件的寫入，必須在釋放之前被最後一個人看見。Linux 的 `refcount_dec_and_test()` 提供 release，成功歸零時再加上 acquire；`refcount_inc()` 則不提供順序保證。對應的 C/C++ 寫法見 [Ch 28](./28-memory-orders.md)。

### 為什麼 UAF 是安全問題，不只是當機

釋放的記憶體會被重新配置出去。如果攻擊者能讓自己的資料剛好填進那個位置，舊指標就會把那些內容當成原本的物件：假的權限欄位、假的函式指標。本課只到「能觸發、能偵測、能修補」；kernel 裡的後續發展見 [kernel_pwn Ch 18](../../security/kernel_pwn/18-uaf-double-free.md)，race 的部分見 [kernel_pwn Ch 40](../../security/kernel_pwn/40-race-conditions.md)。

## 案例一：Dirty COW（CVE-2016-5195）

**Copy-on-write（COW）**：把檔案以私有方式映射進記憶體時，大家先共用同一份唯讀 page（kernel 管理記憶體的單位）；有人要寫，kernel 才複製一份給他。所以寫入私有映射，永遠不該影響原本的檔案。Dirty COW 打破了這個保證，讓一般使用者能改到只有讀取權限的檔案。CVE 紀錄的影響範圍是 4.8.3 之前的 2.x 到 4.x。

kernel 代替行程存取記憶體時會走 `__get_user_pages()`，它是一個**重試迴圈**：查 page table（虛擬位址到實體 page 的對照表），不合要求就補上，再查一次。舊版的問題在於如何記住「已經複製過了」：

```text
Thread A（透過 kernel 強制寫入唯讀的私有映射）   Thread B
1. 查表，要求「可寫」→ 不符
2. 處理 fault：複製出私有 page
3. 把「要寫」旗標 FOLL_WRITE 清掉
   （想法：都複製好了，下次查到就放行）
                                              4. madvise(MADV_DONTNEED)
                                                 私有複本被丟棄
5. 重試：表是空的，但「要寫」已被清掉
   → 當成讀取處理 → 拿到原始檔案的 page
6. 寫進去                                       ← 原始檔案被改
```

第 3 步是核心錯誤：用「拿掉寫入意圖」來表示「已複製」，並假設那份複本會一直在。**檢查的結論（已複製）在使用前失效了**，正是 TOCTOU。

修補是 commit `19be0eaffa3a`，節錄：

```diff
+static inline bool can_follow_write_pte(pte_t pte, unsigned int flags)
+{
+	return pte_write(pte) ||
+		((flags & FOLL_FORCE) && (flags & FOLL_COW) && pte_dirty(pte));
+}
...
 	if ((ret & VM_FAULT_WRITE) && !(vma->vm_flags & VM_WRITE))
-		*flags &= ~FOLL_WRITE;
+	        *flags |= FOLL_COW;
```

- 寫入意圖不再被清掉，改用新旗標 `FOLL_COW` 記錄「複製過」。
- 光有旗標還不夠，每次都要用**目前的** page table 項目驗證：它必須是 dirty（被寫過）。複本被丟掉，條件就不成立，會重新複製。

這個修補沒有加鎖，而是**不再相信舊結論，在使用的當下重新驗證**。commit 訊息還有一段值得記住的歷史：Torvalds 說這是個古老的 bug，他十一年前試著修過一次，後來因為 s390 的問題被撤回；而記憶體管理變得更可擴展之後，當年純屬理論的 race 變得比較容易觸發。**「理論上才會發生」是有保存期限的。**

## 案例二：runc 的 symlink-exchange（CVE-2021-30465）

runc 是 Docker 與 Kubernetes 底層用來啟動容器的工具。它要把 volume 掛載到容器內的某個路徑，而容器內容可能由不受信任的人控制，所以先確認路徑沒有跑出容器：

```text
檢查：SecureJoin(rootfs, dest)   解析所有 symlink，確認結果在 rootfs 內
         │  ◀── 共用同一個 volume 的另一個容器，把目錄換成 symlink
使用：mount(source, 路徑字串)      再解析一次，跑到容器外
```

`SecureJoin` 回傳的是**字串**，它的保證只在路徑元件之後不被替換時才成立。這和我們的 `toctou.c` 是同一個錯誤，後果卻可能是把主機的檔案系統掛進容器。

修補（1.0.0-rc95）的方向也和本章一致：先開啟目標取得 fd，用 `readlink("/proc/self/fd/N")` 驗證它**實際**在哪裡，再透過這個 procfs 路徑掛載。之後名字怎麼換，掛載對象都是手上的 fd。

兩個案例得到同一句話：**不要傳遞「檢查過的名字」，要傳遞「檢查過的物件」；做不到，就在使用時重新驗證。**

## 對比與取捨

| 修補策略 | 原理 | 代價 | 適用 |
|---|---|---|---|
| 綁定物件（fd、快照） | 檢查與使用的是同一個東西 | 要改介面 | 檔案、共享記憶體，**優先考慮** |
| 原子的檢查加使用 | 交給 kernel 或一個 CAS 完成 | 要有對應的 API | `O_CREAT\|O_EXCL`、`openat2` |
| 加鎖 | 窗口內不准別人改 | 效能；所有寫入者都要配合 | 自己行程內的資料 |
| 使用時重新驗證 | 失效就重來 | 要能重試 | Dirty COW 的修補 |
| 縮小窗口、加延遲 | 降低機率 | **沒有修好** | 不要使用 |

「加鎖」對檔案系統的 TOCTOU 無效，因為攻擊者不會遵守你的鎖。

### 偵測工具各自看得到什麼

| 工具 | 檔案 TOCTOU | Double fetch | Race UAF |
|---|---|---|---|
| TSan | 看不到 | 一般變數會報 data race；用 atomic 就看不到 | 看得到，但要執行到 |
| ASan | 看不到 | 真的溢位才看得到 | 真的踩到才看得到 |
| 壓力測試加結果檢查 | 有效 | 有效 | 搭配 ASan 有效 |
| 人工審查 | **主力** | **主力** | 有效 |

用 gcc 11 的 TSan 跑 `ref.c` 時，我們得到的是 TSan 自己在 `fetch_add` 裡 SEGV，推測是它要讀的同步狀態已隨物件釋放。這種情況換 ASan 看，報告清楚得多。

## 踩雷集錦

1. **「窗口只有幾奈秒，打不中」**：攻擊者可以重試，也可以拉長窗口。[kernel_pwn Ch 41](../../security/kernel_pwn/41-widening-race-window.md) 整章都在講這件事。
2. **「變數改成 atomic 就安全」**：atomic 讓單一操作不可分割，不會把兩個操作黏在一起。`dfetch.c` 與 `ref.c` 都全用 atomic。
3. **「TSan 沒報告，所以沒有 race」**：檔案 TOCTOU 不是 data race，不在 TSan 的能力範圍。
4. **「檢查兩次更保險」**：第二次檢查到使用之間，仍然有窗口。
5. **「`O_NOFOLLOW` 擋掉所有 symlink」**：只擋最後一段。
6. **暫存檔先檢查不存在再建立**：中間可以被人放 symlink。用 `mkstemp()`，它一次完成「必須不存在」與「建立」。

## 進階：再往深一層

**審查時的固定問題。** 看到任何「先判斷、再動作」，依序問：

1. 這個判斷依據的狀態，誰能改？
2. 判斷完到動作完成之間，有什麼保證它不變？
3. 如果答案是「沒有」，對方贏一次能得到什麼？

優先看這些地方：`stat`／`access` 後接 `open`、放掉鎖又重新拿鎖、回傳裸指標的 `find_xxx()`、錯誤處理路徑上的 `put`。

**Refcount 溢位。** 另一種計數漏洞是少放一次引用，反覆觸發後讓計數繞回 0。CVE-2016-0728（keyring）就是錯誤路徑漏了遞減。Linux 後來的 `refcount_t` 採飽和設計：到達異常值就固定住並警告，寧可漏記憶體也不提早釋放。

**系統層的緩解。** Linux 的 `fs.protected_symlinks`（本機為 1）限制在所有人可寫且有 sticky bit 的目錄（例如 `/tmp`）中跟隨別人的 symlink。它只涵蓋這種目錄，不能取代正確的程式。

## 動手練習

1. 在 `open_checked` 的 `lstat` 與 `open` 之間加 `usleep(100)`，外洩次數怎麼變？這示範了「窗口可以被拉長」。
2. 把 `open_fixed` 的 `O_NOFOLLOW` 拿掉，只留 `fstat`。先預測再跑。我們得到的外洩次數是 170882，比原本有洞的版本多得多。為什麼？（提示：`fstat` 看到的是 symlink 還是目標？）
3. 在 `ref.c` 用 CAS 寫 `inc_not_zero`，但不加鎖。用 ASan 跑，解釋為什麼仍然會失敗。
4. 把 `dfetch.c` 的 `len` 改成一般的 `unsigned`，以 `objdump -d` 看 `handle_bad` 讀了幾次記憶體，再換 `-O0` 比較。

## 本章重點整理

- 並行漏洞的共同形狀：檢查的結論在使用時已經失效。
- 路徑是名字，fd 才是物件；先開再查，不要先查再開。
- 跨信任邊界的資料只讀一次，之後只用私有複本。
- 增加引用計數之前，必須先保證它不會同時歸零。
- 縮小窗口不是修補；TSan 沒有警告也不是證據。

## 自我檢核

- [ ] 不看筆記，畫出 Dirty COW 兩條 thread 的交錯，並指出哪一步的假設失效
- [ ] 同事把 `stat` 加 `open` 改成「檢查兩次」，你如何說服他這沒有修好？
- [ ] 說明為什麼全部使用 atomic 的 refcount 仍可能 UAF
- [ ] 給你一個回傳裸指標的 `find_user()`，你會問哪些問題？
- [ ] 說出一個 TSan 抓不到的 race，並提出你會怎麼測

## 延伸閱讀

### 論文

- **[Fixing Races for Fun and Profit: How to Use access(2)](https://www.usenix.org/legacy/event/sec04/tech/dean.html)** — Dean、Hu，USENIX Security 2004
  - **核心貢獻**：分析 `access`／`open` 的 race，並提出降低攻擊成功率的防禦
  - **讀哪裡**：問題定義與防禦的論證。讀的時候想一想：這是修好了，還是降低機率？
- **[Portably Solving File TOCTTOU Races with Hardness Amplification](https://www.usenix.org/legacy/event/fast08/tech/full_papers/tsafrir/tsafrir.pdf)** — Tsafrir 等人，FAST 2008
  - **和本章的關聯**：在使用者空間逐段解析路徑，可以當成「沒有 `openat2` 時怎麼辦」的參考
- **[Identifying and Exploiting Windows Kernel Race Conditions via Memory Access Patterns](https://research.google/pubs/pub42189/)** — Jurczyk、Coldwind（2013）
  - **讀哪裡**：double fetch 的定義與 Bochspwn 的偵測方法；利用技巧的部分可跳過
- **[How Double-Fetch Situations turn into Double-Fetch Vulnerabilities](https://www.usenix.org/conference/usenixsecurity17/technical-sessions/presentation/wang-pengfei)** — Wang 等人，USENIX Security 2017
  - **學到什麼**：double fetch 在 kernel 中常見的樣貌，以及用靜態分析找它們的方法

### CVE 一手資料

- **[Dirty COW 修補 commit](https://github.com/torvalds/linux/commit/19be0eaffa3ac7d8eb6784ad9bdbc7d67ed8e619)**
  - **讀哪裡**：commit 訊息全文與 `mm/gup.c` 的 diff，改動只有十幾行
- **[runc 修補 commit](https://github.com/opencontainers/runc/commit/0ca91f44f1664da834bc61115a849b56d22f595f)** 與 **[公告](https://www.openwall.com/lists/oss-security/2021/05/19/2)**
  - **讀哪裡**：commit 訊息的前四段，說明威脅模型與為何選擇 `/proc/self/fd`

### 官方文件

- **[openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html)**：讀 `resolve` 各旗標與 `EAGAIN` 的說明，不需要其他前提
- **[refcount_t API compared to atomic_t](https://www.kernel.org/doc/html/latest/core-api/refcount-vs-atomic.html)**：讀 case 3 與 case 7，對照本章的順序要求。先懂 Ch 28 再看
- **[CWE-367](https://cwe.mitre.org/data/definitions/367.html)**：TOCTOU 的正式分類與範例，寫報告時引用

下一章把整門課濃縮成面試題，這些審查問題也會再出現一次。

→ [Ch 44 面試題型總整理](./44-interview-patterns.md)

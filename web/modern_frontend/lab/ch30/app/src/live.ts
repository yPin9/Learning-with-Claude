// 即時通知：同一個瀏覽器的所有分頁共用一條連線。沒有匯入 React。
const EVENTS = "/api/events", NAME = "board-live";
const GAP = 500; // 合併的間隔，要比一次重抓久，否則每次重抓都會被下一次取消

/** 訂閱「資料可能變了」。回傳停止的函式。通知裡沒有資料，收到的人自己去重抓。 */
export function subscribe(notify: () => void): () => void {
  const over = new AbortController(), channel = new BroadcastChannel(NAME);
  const soon = merged(notify, GAP);
  let missed = false;
  const tell = () => { if (document.hidden) missed = true; else soon(); }; // 沒人在看就先記著
  const changed = () => { channel.postMessage(""); tell(); }; // 頻道不會送回給自己
  channel.onmessage = tell;

  // 拿到鎖的分頁負責連線，其他分頁排隊。它關掉時瀏覽器會放開鎖，下一個自動接手。
  let shift: AbortController;
  const join = () => {
    shift = new AbortController();
    const { signal } = shift;
    navigator.locks.request(NAME, { signal }, () => connect(changed, signal))
      .catch((e: unknown) => { if (!signal.aborted) throw e; }); // 排隊途中離開，不算錯誤
  };
  join();
  const on = (type: string, run: () => void) => document.addEventListener(type, run, { signal: over.signal });
  on("visibilitychange", () => { if (!document.hidden && missed) { missed = false; soon(); } });
  on("freeze", () => shift.abort()); // 瀏覽器要凍結背景分頁：先交班，不然大家都等一個不會動的人
  on("resume", () => { join(); tell(); });
  return () => { over.abort(); shift.abort(); channel.close(); };
}

/** 連著，直到 signal 取消。斷了自己重連；每次連上都通知一次，因為連上之前的變動沒有人告訴我們。 */
function connect(changed: () => void, signal: AbortSignal): Promise<void> {
  return new Promise((done) => {
    let source: EventSource, timer: ReturnType<typeof setTimeout> | undefined, tries = 0;
    const open = () => {
      source = new EventSource(EVENTS);
      source.onopen = () => { tries = 0; changed(); };
      source.addEventListener("change", changed);
      source.onerror = () => { source.close(); timer = setTimeout(open, delay(tries++)); };
    };
    signal.addEventListener("abort", () => { source.close(); clearTimeout(timer); done(); }, { once: true });
    open();
  });
}

/** 第 n 次重連前等多久：1、2、4…秒，最多 30 秒，再隨機打散成一半到全部。 */
export const delay = (tries: number, random = Math.random) => Math.min(30_000, 1000 * 2 ** tries) * (0.5 + random() / 2);

/** 第一次馬上做；之後 gap 毫秒內再來的，合併成最後一次。 */
export function merged(run: () => void, gap: number): () => void {
  let waiting = false, again = false;
  return function go() {
    if (waiting) { again = true; return; }
    waiting = true;
    run();
    setTimeout(() => { waiting = false; if (again) { again = false; go(); } }, gap);
  };
}

// 迷你版查詢快取。只管「後端資料的副本」：誰要、多新、該不該重抓。沒有匯入 React。
export type Key = readonly (string | number)[];
/** 四種狀態沿用 Ch 7。data 只在有資料時存在；refreshing 是有舊資料、正在換新的。 */
export type Entry<T> =
  | { status: "loading" }
  | { status: "ready"; data: T; at: number }
  | { status: "refreshing"; data: T; at: number }
  | { status: "failed"; error: unknown };
type Query<T> = {
  key: Key;
  entry: Entry<T>;
  fetcher: ((signal: AbortSignal) => Promise<T>) | null;
  running: AbortController | null;
  stale: boolean; // 被宣告失效，不管放了多久
  readers: Set<() => void>;
  bin: ReturnType<typeof setTimeout> | undefined;
};
const LOADING = { status: "loading" } as const; // 固定同一個物件，getSnapshot 才不會每次都不同
const id = (key: Key) => JSON.stringify(key);
const startsWith = (key: Key, prefix: Key) => prefix.every((part, i) => part === key[i]);

export function createCache({ keep = 300_000 }: { keep?: number } = {}) {
  const queries = new Map<string, Query<unknown>>();

  function find<T>(key: Key): Query<T> {
    let q = queries.get(id(key));
    if (!q) queries.set(id(key), (q = { key, entry: LOADING, fetcher: null, running: null, stale: false, readers: new Set(), bin: undefined }));
    return q as Query<T>; // 同一個 key 永遠是同一種資料，這是使用快取的人要遵守的約定
  }
  function put<T>(q: Query<T>, entry: Entry<T>) {
    q.entry = entry;
    for (const tell of q.readers) tell();
  }

  /** 真的去抓。已經有人在抓就不再抓：三個元件要同一份，只送一個請求。 */
  async function run<T>(q: Query<T>, restart = false): Promise<void> {
    if (!q.fetcher) return;
    if (q.running) { if (!restart) return; q.running.abort(); }
    const mine = (q.running = new AbortController()), old = q.entry;
    if (old.status === "ready") put(q, { ...old, status: "refreshing" });
    else if (old.status === "failed") put(q, LOADING);
    try {
      const data = await q.fetcher(mine.signal);
      if (mine.signal.aborted) return; // Ch 25：過期的回應不採用
      q.stale = false;
      put(q, { status: "ready", data, at: Date.now() });
    } catch (error) {
      if (mine.signal.aborted) return;
      // 重抓失敗時，舊資料還在就留著，下次再試
      const now = q.entry;
      put(q, now.status === "refreshing" ? { ...now, status: "ready" } : { status: "failed", error });
    }
    if (q.running === mine) q.running = null;
  }
  const expired = <T>(q: Query<T>, staleTime: number) => q.stale || !("data" in q.entry) || Date.now() - q.entry.at >= staleTime;

  return {
    read: <T>(key: Key): Entry<T> => find<T>(key).entry,
    /** 登記「我要這份資料」。回傳退訂；最後一個人離開後再留 keep 毫秒。 */
    watch<T>(key: Key, fetcher: (signal: AbortSignal) => Promise<T>, staleTime: number, tell: () => void): () => void {
      const q = find<T>(key);
      clearTimeout(q.bin);
      q.fetcher = fetcher;
      q.readers.add(tell);
      if (expired(q, staleTime)) void run(q);
      return () => {
        q.readers.delete(tell);
        if (q.readers.size > 0) return;
        if (q.running) { q.running.abort(); q.running = null; if (q.entry.status === "refreshing") q.entry = { ...q.entry, status: "ready" }; }
        q.bin = setTimeout(() => queries.delete(id(q.key)), keep);
      };
    },
    /** 宣告這一類資料過期。有人在看的馬上重抓，沒人看的下次要用時再抓。 */
    async invalidate(prefix: Key): Promise<void> {
      const hit = [...queries.values()].filter((q) => startsWith(q.key, prefix));
      for (const q of hit) q.stale = true;
      await Promise.all(hit.filter((q) => q.readers.size > 0).map((q) => run(q, true)));
    },
    size: () => queries.size,
  };
}
export type Cache = ReturnType<typeof createCache>;

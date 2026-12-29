/** 包住一個會被連續呼叫的非同步函式：只有最後一次的結果是 fresh，其餘都是 stale。不依賴 React。 */
export type Outcome<R> = { is: "fresh"; value: R } | { is: "stale" };

export function latest<A extends unknown[], R>(fn: (signal: AbortSignal, ...args: A) => Promise<R>): (...args: A) => Promise<Outcome<R>> {
  let last: AbortController | undefined;
  return async (...args) => {
    last?.abort();
    const mine = (last = new AbortController());
    try {
      const value = await fn(mine.signal, ...args);
      return mine.signal.aborted ? { is: "stale" } : { is: "fresh", value };
    } catch (e) {
      if (mine.signal.aborted) return { is: "stale" };
      throw e;
    }
  };
}

import { useCallback, useSyncExternalStore } from "react";
import { createCache, type Entry, type Key } from "./cache.ts";

export const cache = createCache();

export function useQuery<T>(key: Key, fetcher: (signal: AbortSignal) => Promise<T>, staleTime = 0): Entry<T> {
  const id = JSON.stringify(key); // 陣列每次渲染都是新的，字串才比得出「沒變」
  // oxlint 會提醒少列了 key 與 fetcher：它們由 id 決定，id 沒變就是同一個查詢。
  const subscribe = useCallback((tell: () => void) => cache.watch(key, fetcher, staleTime, tell), [id, staleTime]);
  return useSyncExternalStore(subscribe, () => cache.read<T>(key));
}

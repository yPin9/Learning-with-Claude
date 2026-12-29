// 同一個介面，底下換成 Zustand。其他檔案一行都不用改。
import { useStore as useZustand } from "zustand";
import { createStore as create, type StoreApi } from "zustand/vanilla";

export type Store<T> = { get: () => T; set: (change: Partial<T>) => void; subscribe: StoreApi<T>["subscribe"]; api: StoreApi<T> };

export function createStore<T extends object>(initial: T): Store<T> {
  const api = create<T>(() => initial);
  return { get: api.getState, set: (change) => api.setState(change), subscribe: api.subscribe, api };
}
export const useStore = <T, S>(store: Store<T>, selector: (state: T) => S): S => useZustand(store.api, selector);

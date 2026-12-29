// 自己寫的外部 store：state 住在 React 外面，元件只訂閱自己要的那一小塊。
import { useSyncExternalStore } from "react";

export type Store<T> = { get: () => T; set: (change: Partial<T>) => void; subscribe: (fn: () => void) => () => void };

export function createStore<T extends object>(initial: T): Store<T> {
  let state = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => state,
    set(change) {
      state = { ...state, ...change }; // 不可變更新：舊的那份留著，正在渲染的元件還可能在讀它
      for (const fn of listeners) fn();
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => { listeners.delete(fn); };
    },
  };
}

/** selector 挑出要的那一小塊；挑出來的值沒變（Object.is），元件就不重跑。 */
export function useStore<T, S>(store: Store<T>, selector: (state: T) => S): S {
  return useSyncExternalStore(store.subscribe, () => selector(store.get()));
}

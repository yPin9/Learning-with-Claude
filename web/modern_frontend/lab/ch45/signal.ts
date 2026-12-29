// 40 行的 signal：讀的時候登記，寫的時候只叫醒登記過的人。
type Runner = { run: () => void; sources: Set<Set<Runner>> };
let active: Runner | undefined; // 現在是誰在執行；讀 signal 的人就記到它頭上

export type Signal<T> = { get: () => T; set: (next: T) => void };

export function signal<T>(value: T): Signal<T> {
  const readers = new Set<Runner>();
  return {
    get() {
      if (active) { readers.add(active); active.sources.add(readers); }
      return value;
    },
    set(next) {
      if (Object.is(value, next)) return;
      value = next;
      for (const r of [...readers]) execute(r); // 先複製：執行時會重新登記，邊走邊改會沒完沒了
    },
  };
}

function execute(r: Runner): void {
  for (const s of r.sources) s.delete(r); // 上次讀過的先取消，這次讀到什麼才算什麼
  r.sources.clear();
  const before = active;
  active = r;
  try { r.run(); } finally { active = before; }
}

export function effect(run: () => void): void {
  execute({ run, sources: new Set() });
}

export function computed<T>(calc: () => T): () => T {
  const out = signal<T | undefined>(undefined);
  effect(() => out.set(calc()));
  return () => out.get() as T; // effect 建立時已經先算過一次，不會是 undefined
}

/** 給「很多人問同一題：選到的是不是我？」用：每個 key 一個 signal，只叫醒答案變了的那兩個。 */
export function selector<K>(source: () => K): (key: K) => boolean {
  const flags = new Map<K, Signal<boolean>>();
  let last: K;
  effect(() => { const next = source(); flags.get(last)?.set(false); last = next; flags.get(next)?.set(true); });
  return (key) => {
    let s = flags.get(key);
    if (!s) flags.set(key, (s = signal(Object.is(key, last))));
    return s.get();
  };
}

// 起點：就是 Ch 14 的迷你 React，最後面多了五個還沒寫的函式。
import type { ReactNode } from "react"; // 只借型別，打包後不會有 react

const ELEMENT = Symbol.for("mini.element");
export const Fragment = Symbol.for("mini.fragment");

export type Element = { $$typeof: symbol; type: string | symbol | Component; key: string | null; props: Props };
export type Child = Element | ReactNode | Child[];
export type Props = { children?: Child; [name: string]: unknown };
export type Component = (props: Props) => Child;

export function jsx(type: Element["type"], props: Props, key?: unknown): Element {
  return { $$typeof: ELEMENT, type, key: key === undefined ? null : String(key), props };
}

export function isElement(value: unknown): value is Element {
  return typeof value === "object" && value !== null && (value as Element).$$typeof === ELEMENT;
}

/** 一個節點，也是一份工作。用三個指標互相連著，手上有任何一個就知道接下來該做誰。 */
type Fiber = {
  type: Element["type"];
  key: string | null;
  index: number;
  props: Props;
  dom: HTMLElement | Text | null;
  parent: Fiber | null;
  child: Fiber | null; // 第一個子節點
  sibling: Fiber | null; // 下一個兄弟
  old: Fiber | null; // 畫面上那一份裡對應的節點；提交後歸零
  move: boolean;
  gone: Fiber[];
  hooks: Hook[]; // 照呼叫順序排
};
type Hook = { state: unknown; queue: unknown[]; set?: (next: unknown) => void; effect?: Effect }; // queue 由新舊兩份共用
type Effect = { run: () => unknown; deps: readonly unknown[] | undefined; due: boolean; cleanup: unknown };
type Root = {
  container: HTMLElement;
  slice: number; // 一次最多連續做幾毫秒
  node: Child;
  tree: Fiber | null; // 畫面上這一份
  draft: Fiber | null; // 正在打的草稿
  next: Fiber | null; // 草稿裡下一個要做的節點
  running: boolean;
  waiting: boolean; // 已經排了下一輪
};
const TEXT = "#text";

function makeFiber({ type, key, props }: Element, index: number, parent: Fiber | null, old: Fiber | null): Fiber {
  return { type, key, index, props, dom: old?.dom ?? null, parent, child: null, sibling: null, old, move: false, gone: [], hooks: [] };
}

function kids(fiber: Fiber | null): Fiber[] {
  const all: Fiber[] = [];
  for (let k = fiber?.child ?? null; k; k = k.sibling) all.push(k);
  return all;
}

/** 把各種可以放進 JSX 的東西統一成元素；不用畫的回傳 null。 */
function normalize(child: Child): Element | null {
  if (child === null || child === undefined || typeof child === "boolean") return null;
  if (typeof child === "string" || typeof child === "number") return jsx(TEXT, { children: String(child) });
  if (Array.isArray(child)) return jsx(Fragment, { children: child });
  if (isElement(child)) return child;
  throw new Error(`普通物件不能放進畫面（鍵：${Object.keys(child).join("、")}）`);
}

// ── 排程：有更新就從頭打一份草稿，每做完一個節點看一次時間。
function schedule(root: Root): void {
  if (current) throw new Error("渲染途中不能更新 state");
  root.draft = root.next = makeFiber(jsx(Fragment, { children: root.node }), 0, null, root.tree); // 蓋到一半的舊草稿直接丟掉
  if (!root.running) work(root);
}

function work(root: Root): void {
  root.running = true;
  const deadline = performance.now() + root.slice;
  try {
    do {
      root.next = step(root.next!, root); // 進來時一定有工作：schedule 剛放的，或迴圈條件確認過
      if (!root.next) commitRoot(root); // effect 可能又更新 state，那就接著做下一份
    } while (root.next && performance.now() < deadline);
  } catch (error) {
    root.next = null; // 草稿作廢，畫面停在上一份
    throw error;
  } finally { root.running = false; }
  if (root.next && !root.waiting) {
    root.waiting = true;
    later(() => { root.waiting = false; if (root.next) work(root); });
  }
}

/** 排一個新任務。不用 setTimeout，因為巢狀幾層之後每次至少等 4 毫秒（Ch 3）。 */
function later(run: () => void): void {
  const { port1, port2 } = new MessageChannel();
  port1.onmessage = () => { port1.close(); run(); };
  port2.postMessage(null);
}

// ── 第一段：渲染。一次只做一個節點，回傳下一個：先往下，沒有就往右，再沒有就往上找叔叔。
function step(fiber: Fiber, root: Root): Fiber | null {
  if (typeof fiber.type === "function") reconcile(fiber, callComponent(fiber, fiber.type, root));
  else if (fiber.type !== TEXT) reconcile(fiber, fiber.props.children);
  if (fiber.child) return fiber.child;
  let at: Fiber | null = fiber;
  while (at && !at.sibling) at = at.parent;
  return at?.sibling ?? null;
}

function reconcile(parent: Fiber, children: Child): void {
  const rest = new Map(kids(parent.old).map((o) => [o.key ?? o.index, o]));
  let last = 0, previous: Fiber | null = null;
  (Array.isArray(children) ? children : [children]).forEach((child: Child, index: number) => {
    const element = normalize(child);
    if (!element) return;
    const slot = element.key ?? index, found = rest.get(slot);
    const old = found?.type === element.type ? found : null;
    if (old) rest.delete(slot);
    const kid = makeFiber(element, index, parent, old); // 只建立節點，子孫留到輪到它的時候
    if (old && old.index >= last) last = old.index; else kid.move = true;
    if (previous) previous.sibling = kid; else parent.child = kid;
    previous = kid;
  });
  parent.gone = [...rest.values()];
}

// ── hooks：元件執行時，第幾次呼叫就用第幾格。
let current: { fiber: Fiber; root: Root; cursor: number } | null = null;

function callComponent(fiber: Fiber, type: Component, root: Root): Child {
  current = { fiber, root, cursor: 0 };
  try { return type(fiber.props); } finally { current = null; }
}

/** 所有 hook 都從這裡拿格子。舊節點有就抄一份，沒有就新開。 */
function slot(first: () => unknown): Hook {
  if (!current) throw new Error("hook 只能在元件執行時呼叫");
  const old = current.fiber.old?.hooks[current.cursor++];
  const hook: Hook = old ? { ...old } : { state: first(), queue: [] };
  current.fiber.hooks.push(hook);
  return hook;
}

export type Update<T> = T | ((previous: T) => T);
export function useState<T>(initial: T | (() => T)): [T, (next: Update<T>) => void] {
  const hook = slot(() => (typeof initial === "function" ? (initial as () => T)() : initial));
  for (const next of hook.queue) hook.state = typeof next === "function" ? next(hook.state) : next; // 照順序套用
  const { root } = current!, { queue } = hook; // slot 已確認 current 存在
  hook.set ??= (next) => { queue.push(next); schedule(root); }; // 同一格永遠是同一個函式
  return [hook.state as T, hook.set as (next: Update<T>) => void]; // 這一格只有這個 useState 會寫入
}

export function useRef<T>(initial: T): { current: T } {
  return useState(() => ({ current: initial }))[0];
}

export function useEffect(run: () => unknown, deps?: readonly unknown[]): void {
  const hook = slot(() => null), before = hook.effect?.deps;
  const same = before && deps?.every((d, i) => Object.is(d, before[i]));
  hook.effect = { run, deps, due: !same, cleanup: hook.effect?.cleanup }; // 這裡只登記，提交後才執行
}

// ── 第二段：提交。一口氣做完，不會停在中間。
function commitRoot(root: Root): void {
  const draft = root.draft!; // work 只在草稿做完時呼叫這裡
  commit(draft, root.container, null, false);
  root.tree = draft; // 草稿轉正
  const due: Effect[] = [], cleanups: unknown[] = [];
  settle(draft, due, cleanups);
  for (const f of cleanups) if (typeof f === "function") f(); // 全部清理完，才開始新的
  for (const e of due) e.cleanup = e.run();
}

function commit(fiber: Fiber, parent: Node, before: Node | null, moving: boolean): Node | null {
  const move = moving || fiber.move, { type, props } = fiber;
  fiber.gone.forEach(remove);
  if (typeof type !== "string") return commitKids(fiber, parent, before, move);
  if (type === TEXT) {
    fiber.dom ??= document.createTextNode("");
    if (fiber.dom.nodeValue !== props.children) fiber.dom.nodeValue = props.children as string; // normalize 保證是字串
  } else {
    const dom = (fiber.dom ??= document.createElement(type)) as HTMLElement; // 型別相同才沿用，不會是 Text
    const prev = fiber.old?.props ?? {};
    commitKids(fiber, dom, null, false);
    for (const name of Object.keys({ ...prev, ...props })) setProp(dom, name, props[name], prev[name]);
  }
  if (move) parent.insertBefore(fiber.dom, before);
  return fiber.dom;
}

function commitKids(fiber: Fiber, parent: Node, before: Node | null, moving: boolean): Node | null {
  for (const kid of kids(fiber).toReversed()) before = commit(kid, parent, before, moving);
  return before;
}

function remove(fiber: Fiber): void {
  if (fiber.dom) fiber.dom.remove(); else kids(fiber).forEach(remove);
}

/** 由左往右、子先父後，收集要執行的 effect，順便把這一輪的記號清掉。 */
function settle(fiber: Fiber, due: Effect[], cleanups: unknown[]): void {
  fiber.gone.forEach((g) => unmount(g, cleanups));
  kids(fiber).forEach((k) => settle(k, due, cleanups));
  for (const hook of fiber.hooks) {
    hook.queue.length = 0; // 這些更新已經算進 state 了
    if (!hook.effect?.due) continue;
    hook.effect.due = false;
    cleanups.push(hook.effect.cleanup);
    due.push(hook.effect);
  }
  fiber.old = null; fiber.gone = []; fiber.move = false;
}

function unmount(fiber: Fiber, cleanups: unknown[]): void {
  for (const hook of fiber.hooks) cleanups.push(hook.effect?.cleanup);
  kids(fiber).forEach((k) => unmount(k, cleanups));
}

function setProp(dom: HTMLElement, name: string, value: unknown, old: unknown): void {
  if (name === "children") return;
  if (name === "value" || name === "checked") { // 使用者會改它，所以和 DOM 目前的值比，不和上次的 props 比
    const input = dom as HTMLInputElement;
    if (value !== undefined && input[name] !== value) input[name as "value"] = value as string;
    return;
  }
  if (Object.is(value, old)) return;
  if (/^on[A-Z]/.test(name)) { // onClick → click
    const event = name === "onChange" && dom.matches("input, textarea") ? "input" : name.slice(2).toLowerCase(); // 照 React 的習慣
    if (typeof old === "function") dom.removeEventListener(event, old as EventListener);
    if (typeof value === "function") dom.addEventListener(event, value as EventListener);
  } else if (name === "style") {
    const empty = Object.fromEntries(Object.keys(old ?? {}).map((k) => [k, ""])); // 這次沒寫的要清掉
    Object.assign(dom.style, empty, value);
  } else {
    const attribute = name === "className" ? "class" : name === "htmlFor" ? "for" : name;
    const spelled = /^(aria|data)-/.test(name); // aria-hidden="false" 有意義，要照寫
    if (value === null || value === undefined || (value === false && !spelled)) dom.removeAttribute(attribute);
    else dom.setAttribute(attribute, value === true && !spelled ? "" : String(value));
  }
}

export function createRoot(container: HTMLElement, { slice = 5 } = {}) {
  const root: Root = { container, slice, node: null, tree: null, draft: null, next: null, running: false, waiting: false };
  return { render(node: Child): void { root.node = node; schedule(root); } };
}

// ── 你要寫的部分。簽名可以照用，也可以自己改，檢查器只看行為。
export type Context<T> = Component & { initial: T };

export function createContext<T>(_initial: T): Context<T> { throw new Error("還沒寫：createContext"); }
export function useContext<T>(_context: Context<T>): T { throw new Error("還沒寫：useContext"); }
export function memo(_component: Component): Component { throw new Error("還沒寫：memo"); }
export function useMemo<T>(_make: () => T, _deps: readonly unknown[]): T { throw new Error("還沒寫：useMemo"); }
export function useCallback<F>(_fn: F, _deps: readonly unknown[]): F { throw new Error("還沒寫：useCallback"); }

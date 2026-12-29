// 迷你 React 第二版：留著上一次的樹，和新的比對，只動有差異的 DOM。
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

/** 元素每次渲染都是新的；節點記的是「上次畫了什麼、對應哪個 DOM」，會被下一次拿來比。 */
type Instance = {
  type: Element["type"];
  key: string | null;
  index: number; // 在兄弟之間的位置，空的 {false} 也佔一格
  props: Props;
  dom: HTMLElement | Text | null; // 元件與 Fragment 沒有自己的 DOM
  kids: Instance[];
  old: Instance | null; // 沿用自哪一個舊節點；null 代表新建
  move: boolean; // 提交時要插入或搬動
  gone: Instance[]; // 提交時要移除的舊子節點
};
const TEXT = "#text";

/** 把各種可以放進 JSX 的東西統一成元素；不用畫的回傳 null。 */
function normalize(child: Child): Element | null {
  if (child === null || child === undefined || typeof child === "boolean") return null;
  if (typeof child === "string" || typeof child === "number") return jsx(TEXT, { children: String(child) });
  if (Array.isArray(child)) return jsx(Fragment, { children: child });
  if (isElement(child)) return child;
  throw new Error(`普通物件不能放進畫面（鍵：${Object.keys(child).join("、")}）`);
}

// ── 第一段：渲染。呼叫元件、比對、記下要做的事。完全不碰 DOM。
function build({ type, key, props }: Element, index: number, old: Instance | null): Instance {
  const inst: Instance = { type, key, index, props, dom: old?.dom ?? null, kids: [], old, move: false, gone: [] };
  if (type !== TEXT) reconcile(inst, old?.kids ?? [], typeof type === "function" ? type(props) : props.children);
  return inst;
}

function reconcile(parent: Instance, olds: Instance[], children: Child): void {
  const rest = new Map(olds.map((o) => [o.key ?? o.index, o])); // 有 key 用 key 找，沒有就用位置找
  let last = 0; // 沿用的節點裡，舊位置最靠右的那個
  (Array.isArray(children) ? children : [children]).forEach((child: Child, index: number) => {
    const element = normalize(child);
    if (!element) return;
    const slot = element.key ?? index, found = rest.get(slot);
    const old = found?.type === element.type ? found : null; // 型別不同就不沿用，整棵重來
    if (old) rest.delete(slot);
    const kid = build(element, index, old);
    if (old && old.index >= last) last = old.index; else kid.move = true; // 舊位置在左邊的才要搬
    parent.kids.push(kid);
  });
  parent.gone = [...rest.values()];
}

// ── 第二段：提交。照記下的事修改 DOM。由右往左走，右邊的兄弟已經就位，可以當插入的定位點。
function commit(inst: Instance, parent: Node, before: Node | null, moving: boolean): Node | null {
  const move = moving || inst.move, { type, props, old } = inst;
  inst.gone.forEach(remove);
  inst.old = null; // 比完就放掉，不然每一代都抓著上一代
  if (typeof type !== "string") return commitKids(inst, parent, before, move); // 沒有自己的 DOM，子節點直接放進 parent
  if (type === TEXT) {
    inst.dom ??= document.createTextNode("");
    if (inst.dom.nodeValue !== props.children) inst.dom.nodeValue = props.children as string; // normalize 保證是字串
  } else {
    const dom = (inst.dom ??= document.createElement(type)) as HTMLElement; // 型別相同才沿用，不會是 Text
    const prev = old?.props ?? {};
    commitKids(inst, dom, null, false);
    for (const name of Object.keys({ ...prev, ...props })) setProp(dom, name, props[name], prev[name]);
  }
  if (move) parent.insertBefore(inst.dom, before);
  return inst.dom;
}

function commitKids(inst: Instance, parent: Node, before: Node | null, moving: boolean): Node | null {
  for (const kid of inst.kids.toReversed()) before = commit(kid, parent, before, moving);
  return before;
}

function remove(inst: Instance): void {
  if (inst.dom) inst.dom.remove(); else inst.kids.forEach(remove);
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
    const event = name.slice(2).toLowerCase();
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

export function createRoot(container: HTMLElement) {
  let tree: Instance | null = null;
  return {
    render(node: Child): void {
      const next = build(jsx(Fragment, { children: node }), 0, tree);
      commit(next, container, null, false);
      tree = next;
    },
  };
}

// 迷你 React 第一版：把元素樹變成 DOM。還不會更新，每次 render 都整棵重建。
import type { ReactNode } from "react"; // 只借型別，打包後不會有 react

const ELEMENT = Symbol.for("mini.element");
export const Fragment = Symbol.for("mini.fragment");

export type Element = { $$typeof: symbol; type: string | symbol | Component; key: string | null; props: Props };
export type Child = Element | ReactNode | Child[];
export type Props = { children?: Child; [name: string]: unknown };
export type Component = (props: Props) => Child;

/** JSX 轉換後呼叫的函式。只做一件事：把參數收進一個物件。 */
export function jsx(type: Element["type"], props: Props, key?: unknown): Element {
  return { $$typeof: ELEMENT, type, key: key === undefined ? null : String(key), props };
}

/** 資料裡混進來的普通物件不能當元素；Symbol 進不了 JSON，所以拿它當印章。 */
export function isElement(value: unknown): value is Element {
  return typeof value === "object" && value !== null && (value as Element).$$typeof === ELEMENT;
}

function mount(node: Child, parent: Node): void {
  if (node === null || node === undefined || typeof node === "boolean") return; // {條件 && <A />} 靠這行
  if (typeof node === "string" || typeof node === "number") return void parent.appendChild(document.createTextNode(String(node)));
  if (Array.isArray(node)) return node.forEach((child: Child) => mount(child, parent));
  if (!isElement(node)) throw new Error(`普通物件不能放進畫面（鍵：${Object.keys(node).join("、")}）`);

  const { type, props } = node;
  if (typeof type === "function") return mount(type(props), parent); // 元件：呼叫它，繼續處理它回傳的東西
  if (typeof type === "symbol") return mount(props.children, parent); // Fragment：沒有自己的 DOM

  const dom = document.createElement(type);
  mount(props.children, dom);
  for (const [name, value] of Object.entries(props)) setProp(dom, name, value); // 放在子節點之後：<select value> 要先有 <option>
  parent.appendChild(dom); // 子孫都接好才掛上去，頁面只動一次
}

function setProp(dom: HTMLElement, name: string, value: unknown): void {
  if (name === "children") return;
  if (/^on[A-Z]/.test(name)) { // onClick → click
    if (typeof value === "function") dom.addEventListener(name.slice(2).toLowerCase(), value as EventListener);
  } else if (name === "style") {
    Object.assign(dom.style, value);
  } else if (name === "value" || name === "checked") {
    (dom as HTMLInputElement)[name as "value"] = value as string; // 目前的內容是 property；同名的 attribute 只是初始值
  } else if (value !== null && value !== undefined && (value !== false || /^(aria|data)-/.test(name))) {
    const attribute = name === "className" ? "class" : name === "htmlFor" ? "for" : name;
    dom.setAttribute(attribute, value === true && !/^(aria|data)-/.test(name) ? "" : String(value));
  }
}

export function createRoot(container: HTMLElement) {
  return {
    render(node: Child): void {
      const next = document.createDocumentFragment();
      mount(node, next);
      container.replaceChildren(next);
    },
  };
}

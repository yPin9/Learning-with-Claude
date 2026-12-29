// 編譯器會自動加上 import { jsx, jsxs, Fragment } from "/mini/jsx-runtime"。jsxs 用在有多個子節點時，這裡做法相同。
export { Fragment, jsx, jsx as jsxs } from "./react.ts";
export type { JSX } from "react"; // 標籤與屬性的型別借 React 的

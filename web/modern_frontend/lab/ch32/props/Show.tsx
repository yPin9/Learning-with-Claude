"use client";
import { createContext, use, type ReactNode } from "react";

export const Theme = createContext("淺色");
export const ReadTheme = () => <p id="got">讀到「{use(Theme)}」</p>;

/** 收到什麼就說什麼。 */
export function Show({ value }: { value: unknown }) {
  const v = value instanceof Promise ? use(value) : value;
  const name = v === null || v === undefined ? String(v)
    : typeof v !== "object" ? `${typeof v} ${String(v)}`
    : Array.isArray(v) ? `陣列，${v.length} 項`
    : v instanceof Map || v instanceof Set ? `${v.constructor.name}，${v.size} 項`
    : v instanceof Date ? `Date，${v.getUTCFullYear()} 年`
    : "$$typeof" in v ? "一個元素："
    : `${v.constructor.name}，鍵：${Object.keys(v).join("、")}`;
  return <p id="got">{value instanceof Promise ? "Promise，結果是 " : ""}{name}{typeof v === "object" && v && "$$typeof" in v ? (v as ReactNode) : null}</p>;
}

// 40 行的執行期 CSS-in-JS：把樣式物件變成 class 名稱，第一次看到時才插入規則。
import { useInsertionEffect } from "react";

type Style = Record<string, string | number>;
const sheet = document.head.appendChild(document.createElement("style")).sheet!; // 剛放進文件的 <style> 一定有 sheet
const inserted = new Set<string>();

const kebab = (name: string) => name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
const serialize = (style: Style) => Object.entries(style).map(([k, v]) => `${kebab(k)}:${v}`).join(";");

/** 內容相同就得到相同的名字，所以同樣的樣式只會插入一次。 */
function hash(text: string): string {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = (h * 33) ^ text.charCodeAt(i);
  return `c${(h >>> 0).toString(36)}`;
}

function insert(name: string, body: string): void {
  if (inserted.has(name)) return;
  inserted.add(name);
  sheet.insertRule(`.${name}{${body}}`, sheet.cssRules.length);
}

/** 早期的做法：渲染到這個元件，就立刻插入。 */
export function cssNow(style: Style): string {
  const body = serialize(style), name = hash(body);
  insert(name, body);
  return name;
}

/** React 給函式庫作者的做法：渲染時只算名字，提交時才一起插入。 */
export function useCss(style: Style): string {
  const body = serialize(style), name = hash(body);
  useInsertionEffect(() => insert(name, body));
  return name;
}

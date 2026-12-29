// 多型元件：<Box as="a" href="…">。型別要跟著 as 走。
import type { ComponentPropsWithRef, ElementType, ReactNode } from "react";

type BoxProps<E extends ElementType> = { as?: E; children?: ReactNode } & Omit<ComponentPropsWithRef<E>, "as" | "children">;
export function Box<E extends ElementType = "div">({ as, ...rest }: BoxProps<E>) {
  const Tag: ElementType = as ?? "div";
  return <Tag {...rest} />;
}
export const uses = [
  <Box as="a" href="/rooms">會議室</Box>,
  <Box as="button" onClick={(e) => e.currentTarget.form}>送出</Box>,
  <Box as="button" href="/rooms">送出</Box>, // 錯 TS2322
  <Box as={Math.random() > 0.5 ? "a" : "button"} href="/rooms">不一定</Box>, // 錯 TS2322
];
/** 元件內部的代價：標籤是變數，ElementType 什麼 props 都收，這裡寫錯不會有人告訴你。 */
export const Inside = ({ as: Tag }: { as: ElementType }) => <Tag hreff={3} onclick="save()" />;

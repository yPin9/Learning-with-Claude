// 用錯的寫法應該編不過。跑法：node ch06/lens.ts ch20 usage
import { useRef } from "react";
import type { Equal, Expect } from "../ch08/equal.ts";
import { Button, type ButtonProps } from "./src/Button.tsx";
import { Dialog, type Dismiss } from "./src/Dialog.tsx";

const close = () => {};
export function Right() {
  const ref = useRef<HTMLButtonElement>(null);
  return (
    <Dialog title="取消週會？" size="wide" dismiss="anywhere" onClose={close}>
      <Button ref={ref} tone="danger" onClick={(e) => e.currentTarget.blur()}>取消預約</Button>
      <Button icon="✕" label="關閉" />
    </Dialog>
  );
}
export const wrong = [
  <Button icon="✕" />, // 錯 TS2322
  <Button icon="✕" label="關閉">關閉</Button>, // 錯 TS2322
  <Button tone="super">送出</Button>, // 錯 TS2322
  <Dialog onClose={close}>內容</Dialog>, // 錯 TS2741
  <Dialog title="取消週會？" size="wide" fullscreen onClose={close}>內容</Dialog>, // 錯 TS2322
];
export type Checks = [
  Expect<Equal<Dismiss, "anywhere" | "esc" | "buttons">>,
  Expect<Equal<Extract<ButtonProps, { icon: unknown }>["label"], string>>,
];

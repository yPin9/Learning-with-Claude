import { useState } from "react";

type Options<T> = { value?: T | undefined; defaultValue: T; onChange?: ((next: T) => void) | undefined };

/** 外面給了 value 就聽外面的；沒給就自己記。兩種情況都會通知 onChange。 */
export function useControllable<T>({ value, defaultValue, onChange }: Options<T>): [T, (next: T) => void] {
  const [own, setOwn] = useState(defaultValue);
  const controlled = value !== undefined;
  function set(next: T) {
    if (!controlled) setOwn(next);
    onChange?.(next);
  }
  return [controlled ? value : own, set];
}

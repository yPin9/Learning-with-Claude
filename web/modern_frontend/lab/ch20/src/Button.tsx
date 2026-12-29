import type { ComponentPropsWithRef, MouseEvent, ReactNode } from "react";

type Native = Omit<ComponentPropsWithRef<"button">, "children" | "aria-label">;
/** 有字的按鈕不用另外取名；只有圖示的按鈕一定要給 label。兩種擇一。 */
type Content = { children: ReactNode; icon?: never; label?: never } | { icon: ReactNode; label: string; children?: never };
export type ButtonProps = Native & Content & { tone?: "normal" | "danger" };

export function Button({ children, icon, label, tone = "normal", className, onClick, ...rest }: ButtonProps) {
  function click(e: MouseEvent<HTMLButtonElement>) {
    if (rest["aria-disabled"] === true || rest["aria-disabled"] === "true") return e.preventDefault();
    onClick?.(e);
  }
  // type 放在 rest 前面：外面可以改成 submit。onClick 放在後面：外面不能繞過 aria-disabled 的檢查。
  return <button type="button" {...rest} aria-label={label} className={["button", tone, className].filter(Boolean).join(" ")} onClick={click}>{icon ?? children}</button>;
}

import type { ComponentProps } from "react";
import css from "./button.module.css";

export function Button({ className = "", ...rest }: ComponentProps<"button">) {
  return <button type="button" className={`${css.button} ${className}`} {...rest} />;
}

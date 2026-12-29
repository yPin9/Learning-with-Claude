import type { ComponentProps } from "react";
import "./button.css";

export function Button({ className = "", ...rest }: ComponentProps<"button">) {
  return <button type="button" className={`button ${className}`} {...rest} />;
}

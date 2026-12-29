import { createContext, useContext, type ReactNode } from "react";

export const Go = createContext((_to: string) => {});

export function Link({ to, children }: { to: string; stay?: boolean; children: ReactNode }) {
  const go = useContext(Go);
  return <a href={to} onClick={(e) => { e.preventDefault(); go(to); }}>{children}</a>;
}
export function BookForm({ room }: { room: string; date: string }) {
  return <form><label>訂 {room}，主旨 <input id="title" name="title" /></label></form>;
}

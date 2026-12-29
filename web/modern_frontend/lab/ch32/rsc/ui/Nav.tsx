"use client";
import { startTransition, type MouseEvent } from "react";
import { addDays } from "../../shared/domain.ts";
import { refresh } from "../actions.ts";

export function Nav({ date }: { date: string }) {
  const go = (e: MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    history.pushState(null, "", e.currentTarget.href);
    startTransition(async () => { await refresh(); });
  };
  return <a id="next" href={`?date=${addDays(date, 1)}`} onClick={go}>後一天</a>;
}

// 兩個檢視來回切換：條件渲染會丟掉狀態，<Activity> 留著狀態、停掉 effect。
import { Activity, useEffect, useState } from "react";
import { note } from "./log.ts";

const keep = new URLSearchParams(location.search).get("how") === "activity";
function Filters() {
  const [n, setN] = useState(0);
  useEffect(() => { note("訂閱"); return () => note("退訂"); }, []);
  return <section id="filters"><input placeholder="備註" /><button type="button" onClick={() => setN(n + 1)}>加一</button><output>{n}</output></section>;
}
export function Views() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button type="button" onClick={() => setOpen(!open)}>切換</button>
      {keep ? <Activity mode={open ? "visible" : "hidden"}><Filters /></Activity> : open && <Filters />}
    </>
  );
}

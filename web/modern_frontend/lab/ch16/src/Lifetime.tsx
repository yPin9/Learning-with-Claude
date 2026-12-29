// 同一句備註放在五個地方，看它活到什麼時候。
import { useState } from "react";

const read = () => new URLSearchParams(location.search).get("note") ?? "";

function Row({ up, setUp, url, setUrl, disk, setDisk }: Record<"up" | "url" | "disk", string> & Record<"setUp" | "setUrl" | "setDisk", (v: string) => void>) {
  const [own, setOwn] = useState("");
  return (
    <>
      <input id="dom" />
      <input id="own" value={own} onChange={(e) => setOwn(e.target.value)} />
      <input id="up" value={up} onChange={(e) => setUp(e.target.value)} />
      <input id="url" value={url} onChange={(e) => setUrl(e.target.value)} />
      <input id="disk" value={disk} onChange={(e) => setDisk(e.target.value)} />
    </>
  );
}

export function Lifetime() {
  const [open, setOpen] = useState(true), [, redraw] = useState(0), [up, setUp] = useState("");
  const [url, setUrlState] = useState(read), [disk, setDiskState] = useState(() => localStorage.getItem("note") ?? "");
  const setUrl = (v: string) => { setUrlState(v); history.replaceState(null, "", `?note=${encodeURIComponent(v)}`); };
  const setDisk = (v: string) => { setDiskState(v); localStorage.setItem("note", v); };
  return (
    <>
      <button type="button" onClick={() => redraw((n) => n + 1)}>重畫</button>
      <button type="button" onClick={() => setOpen(!open)}>收合</button>
      {open && <Row {...{ up, setUp, url, setUrl, disk, setDisk }} />}
    </>
  );
}

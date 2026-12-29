// 另一種正確的寫法，用來確認檢查器不會把「和解答不一樣」當成錯。
// 差別：useReducer、清單一直在頁面上只是藏起來、到底就停住、朗讀延後 100 毫秒、用旗標記組字、自己處理受控。
import { useEffect, useId, useReducer, useRef, useState, type KeyboardEvent } from "react";

export type Texts = { toggle: string; count: (n: number) => string };
type Base<T> = {
  label: string; items: readonly T[]; texts: Texts;
  keyOf: (item: T) => string; labelOf: (item: T) => string; detailOf?: (item: T) => string; searchOf?: (item: T) => string;
};
type Outside<T> = { value: T | null; onChange: (item: T | null) => void; defaultValue?: undefined };
type Inside<T> = { value?: undefined; onChange?: (item: T | null) => void; defaultValue?: T | null };

type State = { mode: "closed" | "open"; draft: { text: string; query: string } | null; at: string };
type Action = { do: "open" } | { do: "close" } | { do: "rest" } | { do: "at"; key: string } | { do: "draft"; text: string; query?: string };
const REST: State = { mode: "closed", draft: null, at: "" };
function reduce(s: State, a: Action): State {
  switch (a.do) {
    case "open": return { ...s, mode: "open" };
    case "close": return { ...s, mode: "closed", at: "" };
    case "rest": return REST;
    case "at": return { ...s, mode: "open", at: a.key };
    case "draft": return a.query === undefined ? { ...s, at: "", draft: { text: a.text, query: s.draft?.query ?? "" } } : { mode: "open", at: "", draft: { text: a.text, query: a.query } };
  }
}
const same = (a: string, b: string): boolean => plain(a) === plain(b);
const plain = (s: string): string => s.normalize("NFKC").toLowerCase().trim();

export function Picker<T>(p: Base<T> & (Outside<T> | Inside<T>)) {
  const [mine, setMine] = useState<T | null>(p.defaultValue ?? null), value = p.value === undefined ? mine : p.value;
  const [s, send] = useReducer(reduce, REST), base = useId(), box = useRef<HTMLInputElement>(null), composing = useRef(false), moved = useRef(false);
  const words = p.searchOf ?? p.labelOf, query = s.draft?.query ?? "";
  const shown = p.items.filter((x) => plain(words(x)).includes(plain(query)));
  const open = s.mode === "open" && shown.length > 0, index = open ? shown.findIndex((x) => p.keyOf(x) === s.at) : -1;
  const text = s.draft?.text ?? (value === null ? "" : p.labelOf(value)), message = s.mode === "open" ? p.texts.count(shown.length) : "";
  const [spoken, speak] = useState("");
  useEffect(() => { const t = setTimeout(() => speak(message), 100); return () => clearTimeout(t); }, [message]);
  useEffect(() => { document.getElementById(`${base}o${index}`)?.scrollIntoView({ block: "nearest" }); }, [base, index]);
  useEffect(() => { if (moved.current) { moved.current = false; box.current?.setSelectionRange(text.length, text.length); } }); // 剛選好，游標放到字尾

  const report = (item: T | null) => { if (p.value === undefined) setMine(item); p.onChange?.(item); };
  const take = (item: T) => { moved.current = true; send({ do: "rest" }); report(item); };
  function leave() {
    const draft = s.draft?.text;
    send({ do: "rest" });
    if (draft === undefined) return;
    const hits = p.items.filter((x) => same(p.labelOf(x), draft)), hit = hits[0];
    if (plain(draft) === "") { if (value !== null) report(null); return; }
    if (hits.length === 1 && hit !== undefined && (value === null || p.keyOf(value) !== p.keyOf(hit))) report(hit);
  }
  function key(e: KeyboardEvent) {
    if (composing.current || e.keyCode === 229) return;
    const now = shown[index], stop = () => e.preventDefault(), go = (i: number) => { const x = shown[Math.max(0, Math.min(shown.length - 1, i))]; stop(); if (x !== undefined) send({ do: "at", key: p.keyOf(x) }); else send({ do: "open" }); };
    if (e.key === "ArrowDown") { if (e.altKey) { stop(); send({ do: "open" }); } else go(index + 1); }
    else if (e.key === "ArrowUp") { if (e.altKey) { stop(); send({ do: "close" }); } else go(index < 0 ? shown.length - 1 : index - 1); }
    else if (e.key === "Tab") { if (now !== undefined) take(now); }
    else if (e.key === "Enter") { if (now !== undefined) { stop(); take(now); } else if (open) { stop(); send({ do: "close" }); } else if (s.draft) { stop(); leave(); } }
    else if (e.key === "Escape") { if (open) { stop(); send({ do: "close" }); } }
    else if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key) && now !== undefined) send({ do: "at", key: "" });
  }
  return (
    <section className="picker">
      <label htmlFor={`${base}i`}>{p.label}</label>
      <button type="button" className="toggle" tabIndex={-1} aria-label={p.texts.toggle} onMouseDown={(e) => { e.preventDefault(); box.current?.focus(); send({ do: open ? "close" : "open" }); }}>▾</button>
      <input ref={box} id={`${base}i`} role="combobox" autoComplete="off" aria-autocomplete="list" aria-controls={`${base}l`} aria-expanded={open} aria-activedescendant={index < 0 ? "" : `${base}o${index}`}
        value={text} onKeyDown={key} onBlur={leave}
        onCompositionStart={() => { composing.current = true; }}
        onCompositionEnd={(e) => { composing.current = false; send({ do: "draft", text: e.currentTarget.value, query: e.currentTarget.value }); }}
        onInput={(e) => send({ do: "draft", text: e.currentTarget.value, ...(composing.current ? {} : { query: e.currentTarget.value }) })} onChange={() => {}} />
      <p className="count" role="status">{spoken}</p>
      <div id={`${base}l`} role="listbox" aria-label={p.label} hidden={!open}>
        {shown.map((x, i) => (
          <div key={p.keyOf(x)} id={`${base}o${i}`} role="option" aria-selected={i === index} onMouseDown={(e) => { e.preventDefault(); take(x); }}>
            <span>{p.labelOf(x)}</span> {p.detailOf ? <small>{p.detailOf(x)}</small> : null}
          </div>
        ))}
      </div>
    </section>
  );
}

// 可搜尋的單選選單。鍵盤行為對照 WAI-ARIA APG 的 combobox 樣式（可輸入、清單自動完成、手動選取）。
import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { flushSync } from "react-dom";
import { useControllable } from "../../ch20/src/useControllable.ts";

/** 元件自己不寫任何一句話，全部由外面給。 */
export type Texts = { toggle: string; count: (n: number) => string };

/** 受控與不受控二選一，混著寫編不過。沒有選是 null。 */
type Control<T> =
  | { value: T | null; onChange: (item: T | null) => void; defaultValue?: never }
  | { value?: never; onChange?: (item: T | null) => void; defaultValue?: T | null };

export type PickerProps<T> = Control<T> & {
  label: string;
  items: readonly T[];
  keyOf: (item: T) => string;
  labelOf: (item: T) => string; // 選了之後寫進輸入框的字
  detailOf?: (item: T) => string; // 清單裡的補充說明
  searchOf?: (item: T) => string; // 拿來比對的字，沒給就用 labelOf
  texts: Texts;
};

/** 全形轉半形、不分大小寫。「Ｔｏｋｙｏ」和「tokyo」要找得到同一間。 */
const fold = (s: string): string => s.normalize("NFKC").trim().toLowerCase();

export function Picker<T>({ label, items, keyOf, labelOf, detailOf, searchOf = labelOf, texts, value: given, defaultValue = null, onChange }: PickerProps<T>) {
  const [value, setValue] = useControllable<T | null>({ value: given, defaultValue, onChange });
  const [typed, setTyped] = useState<string | null>(null); // null＝沒有在編輯，輸入框顯示目前的值
  const [query, setQuery] = useState(""); // 已經確定的字；組字到一半的不算
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState<string | null>(null); // 停在哪一項。存 key，清單變了也不會指錯

  const id = useId(), input = useRef<HTMLInputElement>(null), list = useRef<HTMLUListElement>(null);
  const idOf = (item: T): string => `${id}-${encodeURIComponent(keyOf(item))}`;
  const text = typed ?? (value === null ? "" : labelOf(value));
  const shown = query === "" ? items : items.filter((x) => fold(searchOf(x)).includes(query));
  const expanded = open && shown.length > 0;
  const active = expanded ? shown.find((x) => keyOf(x) === at) : undefined;
  const activeId = active === undefined ? undefined : idOf(active);

  // 真正的焦點一直在輸入框，瀏覽器不會幫忙捲動清單。
  useLayoutEffect(() => {
    if (activeId) list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [activeId]);

  function search(raw: string) { setQuery(fold(raw)); setOpen(true); setAt(null); }
  function close() { setOpen(false); setAt(null); }

  function choose(item: T) {
    flushSync(() => { close(); setTyped(null); setQuery(""); setValue(item); }); // 先讓新的字進到 DOM，才能放游標
    const el = input.current;
    el?.setSelectionRange(el.value.length, el.value.length);
  }

  /** 使用者要走了，把打到一半的字定下來：清空＝不選、剛好是某一項的名稱＝選它、其他＝回到原本的值。 */
  function settle() {
    close(); setQuery(""); setTyped(null);
    if (typed === null) return;
    const want = fold(typed), same = items.filter((x) => fold(labelOf(x)) === want), only = same[0];
    if (want === "") { if (value !== null) setValue(null); }
    else if (same.length === 1 && only !== undefined && (value === null || keyOf(only) !== keyOf(value))) setValue(only);
  }

  function move(step: 1 | -1) {
    setOpen(true);
    const from = active === undefined ? -1 : shown.indexOf(active);
    const to = from < 0 ? (step === 1 ? 0 : shown.length - 1) : (from + step + shown.length) % shown.length;
    const next = shown[to];
    setAt(next === undefined ? null : keyOf(next));
  }

  function pressed(e: KeyboardEvent<HTMLInputElement>) {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return; // 輸入法正在用這個鍵；229 是給 Safari 的
    if (e.key === "Tab") { if (active !== undefined) choose(active); return; } // 不攔，焦點照常往下走
    if (e.altKey && e.key === "ArrowDown") { e.preventDefault(); setOpen(true); return; }
    if (e.altKey && e.key === "ArrowUp") { e.preventDefault(); close(); return; }
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    switch (e.key) {
      case "ArrowDown": e.preventDefault(); move(1); break;
      case "ArrowUp": e.preventDefault(); move(-1); break;
      case "Enter":
        if (active !== undefined) { e.preventDefault(); choose(active); }
        else if (expanded) { e.preventDefault(); close(); }
        else if (typed !== null) { e.preventDefault(); settle(); } // 字還沒定案，不能讓表單拿舊的值送出去
        break;
      case "Escape":
        if (expanded) { e.preventDefault(); close(); } // 只收清單，不要連外面的對話框一起關
        break;
      case "ArrowLeft": case "ArrowRight": case "Home": case "End":
        setAt(null); // 這些鍵屬於文字，游標由瀏覽器移動
        break;
    }
  }

  return (
    <div className="picker">
      <label id={`${id}-label`} htmlFor={id}>{label}</label>
      <input
        ref={input} id={id} type="text" role="combobox" autoComplete="off" spellCheck={false}
        aria-autocomplete="list" aria-expanded={expanded} aria-controls={expanded ? `${id}-list` : undefined} aria-activedescendant={activeId}
        value={text}
        onChange={(e) => {
          setTyped(e.target.value); // 組字中也要跟著更新，否則 React 會把字改回去
          if (!(e.nativeEvent as InputEvent).isComposing) search(e.target.value); // 文字框的 change 來自 input 事件
        }}
        onCompositionEnd={(e) => search(e.currentTarget.value)} // 組完之後不會再有 input 事件，要自己補一次
        onKeyDown={pressed} onClick={() => setOpen(true)} onBlur={settle}
      />
      <button type="button" className="toggle" tabIndex={-1} aria-label={texts.toggle} aria-expanded={expanded}
        onMouseDown={(e) => e.preventDefault()} onClick={() => { input.current?.focus(); if (expanded) close(); else setOpen(true); }}>▾</button>
      <output className="count">{open ? texts.count(shown.length) : ""}</output>
      {expanded && (
        <ul ref={list} id={`${id}-list`} role="listbox" aria-labelledby={`${id}-label`} onMouseDown={(e) => e.preventDefault()}>
          {shown.map((x) => (
            <li key={keyOf(x)} id={idOf(x)} role="option" aria-selected={x === active} onClick={() => choose(x)}>
              {labelOf(x)}{detailOf && <> <small>{detailOf(x)}</small></>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

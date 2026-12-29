// 「是不是同一個」的五種寫法。每格都有一個輸入框，按「切換」之後看打過的字還在不在。
import type { ReactNode } from "react"; // 只借型別
import { createRoot } from "../mini/react.ts";

const Field = ({ label }: { label: string }) => <label>{label} <input /></label>;

const SCENES: Record<string, (on: boolean) => ReactNode> = {
  "同位置、同型別、不同 props": (on) => (on ? <Field label="Taipei 的備註" /> : <Field label="Tokyo 的備註" />),
  "同上，但各給一個 key": (on) => (on ? <Field key="taipei" label="Taipei 的備註" /> : <Field key="tokyo" label="Tokyo 的備註" />),
  "外層標籤換掉": (on) => (on ? <div><Field label="備註" /></div> : <section><Field label="備註" /></section>),
  "前面多一個 {on && …}": (on) => <div>{on && <b>忙碌中</b>}<Field label="備註" /></div>,
  "元件定義在渲染裡": () => {
    const Inner = () => <Field label="備註" />;
    return <Inner />;
  },
};

export function showIdentity(container: HTMLElement): void {
  const root = createRoot(container);
  function draw(on: boolean): void {
    root.render(
      <>
        <button type="button" onClick={() => draw(!on)}>切換</button>
        {Object.entries(SCENES).map(([name, scene]) => <article key={name} data-scene={name}>{scene(on)}</article>)}
      </>,
    );
  }
  draw(true);
}

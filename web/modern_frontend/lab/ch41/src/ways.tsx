// 把一段別人給的字串放進畫面的各種寫法。前兩種 React 會處理，其餘都是你自己負責。
import { useEffect, useRef } from "react";

export const WAYS = {
  text: ({ value }: { value: string }) => <p>{value}</p>,
  attribute: ({ value }: { value: string }) => <p title={value}>主旨</p>,
  link: ({ value }: { value: string }) => <a id="link" href={value}>會議連結</a>,
  html: ({ value }: { value: string }) => <p dangerouslySetInnerHTML={{ __html: value }} />,
  frame: ({ value }: { value: string }) => <iframe title="預覽" srcDoc={value} />,
  ref: function ByRef({ value }: { value: string }) {
    const el = useRef<HTMLParagraphElement>(null);
    useEffect(() => { el.current!.innerHTML = value; }, [value]); // 繞過 React 直接碰 DOM
    return <p ref={el} />;
  },
  goto: ({ value }: { value: string }) => <button id="link" onClick={() => { location.href = value; }}>開啟連結</button>,
  script: function ByScript({ value }: { value: string }) {
    useEffect(() => { // 依設定載入外掛的常見寫法
      const s = document.createElement("script");
      s.src = value;
      document.body.append(s);
    }, [value]);
    return null;
  },
  evaluate: ({ value }: { value: string }) => <p>{String(new Function(value)())}</p>,
};
export type Way = keyof typeof WAYS;

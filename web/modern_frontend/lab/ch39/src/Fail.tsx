// 父元件每秒重跑，哪些 memo 過的孩子能跳過？每個孩子只差在收到什麼。
import { createContext, memo, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

const Unit = createContext("分");
type Props = { id: string; value?: unknown; onPick?: () => void; children?: ReactNode };
/** 計數由打包時的外掛加在函式第一行，見 compiler.ts。 */
const Child = memo(function Child({ id, children }: Props) {
  return <li>{id}{children}</li>;
});
const Reader = memo(function Reader({ id }: Props) {
  return <li>{id}{useContext(Unit)}</li>;
});
const list = [1, 2, 3];

export function Parent() {
  const [n, setN] = useState(0);
  const options = { unit: "分" }; // 每次都是新物件
  const cached = useMemo(() => list.map((x) => x * 2), [options]); // 依賴每次都變，等於沒有 useMemo
  const pick = useCallback(() => {}, []);
  return (
    <Unit value={n % 2 ? "分" : "秒"}>
      <button type="button" id="again" onClick={() => setN(n + 1)}>再來一次</button>
      <ul>
        <Child id="數字與字串" value={3} />
        <Child id="useCallback" onPick={pick} />
        <Child id="物件字面值" value={{ unit: "分" }} />
        <Child id="箭頭函式" onPick={() => {}} />
        <Child id="children"><b>粗體</b></Child>
        <Child id="useMemo 依賴新物件" value={cached} />
        <Reader id="讀 context" />
      </ul>
    </Unit>
  );
}

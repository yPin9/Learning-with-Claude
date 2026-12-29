// 改寫後：必須有的（名稱、離開的路）做成 prop 或直接內建，其餘交給 children。
import { useEffect, useId, useRef, type ReactNode } from "react";

/** 怎麼離開：點哪裡都行、要按 Esc 或按鈕、只能按按鈕。三選一，沒有互相矛盾的組合。 */
export type Dismiss = "anywhere" | "esc" | "buttons";
const CLOSED_BY = { anywhere: "any", esc: "closerequest", buttons: "none" } as const satisfies Record<Dismiss, string>;

type Props = {
  title: string;
  onClose: () => void;
  size?: "normal" | "wide" | "full";
  dismiss?: Dismiss;
  children: ReactNode;
};

/** 掛上就打開，拿掉就關閉：開著與否由外面的 state 決定，只有一個來源。 */
export function Dialog({ title, onClose, size = "normal", dismiss = "esc", children }: Props) {
  const ref = useRef<HTMLDialogElement>(null), id = useId();
  useEffect(() => { // 外部系統：瀏覽器的最上層（top layer）與焦點
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog ref={ref} className={`dialog ${size}`} aria-labelledby={id} closedby={CLOSED_BY[dismiss]} onClose={(e) => { if (!e.currentTarget.open) onClose(); }}>
      <header>
        <h2 id={id}>{title}</h2>
        <button type="button" aria-label="關閉" onClick={() => ref.current?.close()}>✕</button>
      </header>
      {children}
    </dialog>
  );
}

export const DialogActions = ({ children }: { children: ReactNode }) => <footer>{children}</footer>;

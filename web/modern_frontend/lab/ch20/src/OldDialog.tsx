// 用開關堆出來的對話框。每一個開關加進來的時候都有道理。
import type { ReactNode } from "react";

export type Flags = {
  open: boolean; danger: boolean; wide: boolean; fullscreen: boolean; loading: boolean; scrollable: boolean;
  showHeader: boolean; showTitle: boolean; showCloseButton: boolean;
  showFooter: boolean; showCancel: boolean; showConfirm: boolean;
  closeOnEsc: boolean; closeOnBackdrop: boolean;
};
type Props = Flags & { title: string; confirmLabel: string; onClose: () => void; onConfirm: () => void; children: ReactNode };

export function OldDialog(p: Props) {
  if (!p.open) return null;
  const size = p.fullscreen ? "full" : p.wide ? "wide" : "normal";
  return (
    <dialog
      open className={`dialog ${size} ${p.scrollable && !p.fullscreen ? "scroll" : ""}`} onClose={p.onClose}
      aria-labelledby={p.showHeader && p.showTitle ? "dialog-title" : undefined}
      closedby={p.closeOnEsc ? (p.closeOnBackdrop ? "any" : "closerequest") : "none"}
    >
      {p.showHeader && (
        <header>
          {p.showTitle && <h2 id="dialog-title">{p.title}</h2>}
          {p.showCloseButton && <button type="button" onClick={p.onClose} aria-label="關閉">✕</button>}
        </header>
      )}
      {p.children}
      {p.showFooter && (
        <footer>
          {p.showCancel && <button type="button" onClick={p.onClose}>保留</button>}
          {p.showConfirm && <button type="button" className={p.danger ? "danger" : ""} disabled={p.loading} onClick={p.onConfirm}>{p.confirmLabel}</button>}
        </footer>
      )}
    </dialog>
  );
}

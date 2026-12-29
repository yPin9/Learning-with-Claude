// 只給 combos.ts 用：在 Node 裡把兩版對話框畫成 HTML 字串。
import { renderToStaticMarkup } from "react-dom/server";
import { Dialog, DialogActions, type Dismiss } from "./Dialog.tsx";
import { OldDialog, type Flags } from "./OldDialog.tsx";

const nothing = () => {};
export const oldHtml = (flags: Flags) => renderToStaticMarkup(<OldDialog {...flags} title="取消週會？" confirmLabel="取消預約" onClose={nothing} onConfirm={nothing}>內容</OldDialog>);
export const newHtml = (size: "normal" | "wide" | "full", dismiss: Dismiss) => renderToStaticMarkup(
  <Dialog title="取消週會？" size={size} dismiss={dismiss} onClose={nothing}>內容<DialogActions><button type="button">保留</button></DialogActions></Dialog>,
);

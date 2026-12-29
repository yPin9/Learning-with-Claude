// 疊上這個目錄，同一份頁面就改用真的 React。
import { createRoot as create } from "react-dom/client";
export { useEffect, useRef, useState } from "react";
export const createRoot = (container: HTMLElement, _options?: { slice?: number }) => create(container); // 真 React 沒有 slice 這個選項

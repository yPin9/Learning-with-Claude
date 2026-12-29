// 量測用：在渲染裡計數是例外，正式程式不要這樣做。
declare global { var renders: number; }
globalThis.renders = 0;
export const count = () => { globalThis.renders++; };
export const reset = () => { globalThis.renders = 0; };

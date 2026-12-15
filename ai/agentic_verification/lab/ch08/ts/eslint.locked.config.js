// 在 eslint.config.js 之上再鎖一層：程式碼裡的 eslint-disable 註解一律無效
import base from "./eslint.config.js";

export default [
  ...base,
  { linterOptions: { noInlineConfig: true } },
];

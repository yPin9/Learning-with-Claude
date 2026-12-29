// 由鬆到緊的五份政策。n 是這次回應的 nonce。
const REST = "object-src 'none'; base-uri 'none'";
export const POLICIES: [name: string, csp: ((n: string) => string) | null][] = [
  ["沒有 CSP", null],
  ["'self' 'unsafe-inline'", () => `script-src 'self' 'unsafe-inline'; ${REST}`],
  ["'self'", () => `script-src 'self'; ${REST}`],
  ["nonce＋strict-dynamic", (n) => `script-src 'nonce-${n}' 'strict-dynamic'; ${REST}`],
  ["再加 Trusted Types", (n) => `script-src 'nonce-${n}' 'strict-dynamic'; ${REST}; require-trusted-types-for 'script'`],
];

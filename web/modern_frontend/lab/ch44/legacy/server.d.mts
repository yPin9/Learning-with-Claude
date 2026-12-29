// server.mjs 是從 ux_leadership 複製來的，一行都沒有改；這裡只補上型別。
export function start(opts?: { port?: number; publicDir?: string; latency?: number }): Promise<{ url: string; close: () => Promise<void> }>;

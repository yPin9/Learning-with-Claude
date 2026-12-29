// 另一種做法：頁面由伺服器送出，政策用每次回應都不同的 nonce，並且開了 React Compiler。
import { stampHtml } from "../../ch34/plugins.ts";
import { compiler } from "../../ch39/compiler.ts";
import { takeMaps } from "../../ch42/receive.ts";
import { buildApp } from "../../tools/build.ts";
import type { MakeRelease } from "../contract.ts";

export const release: MakeRelease = async ({ root, plugins = [] }) => {
  const built = await buildApp({ root, plugins: [...plugins, compiler(), stampHtml("alt-7")], config: { html: { cspNonce: "__NONCE__" }, build: { sourcemap: "hidden" } } });
  return {
    dir: built.dir, version: "alt-7", maps: takeMaps(built.dir), cleanup: built.cleanup,
    csp: (nonce) => `script-src 'nonce-${nonce}' 'strict-dynamic'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'`,
  };
};

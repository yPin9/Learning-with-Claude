/** 和 .dependency-cruiser.cjs 相同，只把 tsPreCompilationDeps 改回預設的 false。 */
module.exports = {
  forbidden: [
    {
      name: "domain-not-to-infra",
      comment:
        "domain 不可 import infra。需要副作用（寫檔、記 log）時，" +
        "在 domain 定義介面或回傳資料，由 app 層呼叫 infra。",
      severity: "error",
      from: { path: "(^|/)domain/" },
      to: { path: "(^|/)infra/" },
    },
    {
      name: "domain-no-node-io",
      severity: "error",
      from: { path: "(^|/)domain/" },
      to: { dependencyTypes: ["core"] },   // core = Node 內建模組，如 fs、http
    },
    { name: "no-circular", severity: "error", from: {}, to: { circular: true } },
    { name: "not-to-unresolvable", severity: "error", from: {}, to: { couldNotResolve: true } },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: false,
  },
};

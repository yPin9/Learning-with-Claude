// 正確寫法：dependency-cruiser 的 group matching 用 $1
module.exports = { forbidden: [{ name: "no-cross-context", severity: "error",
  from: { path: "^contexts/([^/]+)/" },
  to: { path: "^contexts/([^/]+)/", pathNot: "^contexts/$1/" } }] };

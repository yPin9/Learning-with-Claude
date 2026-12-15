// 錯誤寫法：用正規表示式的反向參照 \1
module.exports = { forbidden: [{ name: "no-cross-context", severity: "error",
  from: { path: "^contexts/([^/]+)/" },
  to: { path: "^contexts/([^/]+)/", pathNot: "^contexts/\\1/" } }] };

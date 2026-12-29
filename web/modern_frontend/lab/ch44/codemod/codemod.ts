// 把 react-router-dom 的匯入改成 v8 的寫法。只改確定的，不確定的列出來給人看。
import { parseSync, Visitor, type ESTree } from "vite";

const OLD = "react-router-dom";
const DOM = new Set(["RouterProvider", "HydratedRouter"]); // 官方指南：這兩個從 react-router/dom，其餘從 react-router
export type Result = { code: string; changed: number; manual: string[] };

export function migrate(file: string, code: string): Result {
  const { program, errors } = parseSync(file, code);
  if (errors.length) return { code, changed: 0, manual: [`${file}: 解析失敗，沒有動它`] };
  const edits: { start: number; end: number; text: string }[] = [], manual: string[] = [], handled = new Set<number>();
  const line = (at: number) => code.slice(0, at).split("\n").length;
  const visit = (node: ESTree.ImportDeclaration | ESTree.ExportNamedDeclaration) => {
    if (node.source?.value !== OLD) return;
    const list = node.specifiers, source = node.source, quote = code[source.start]!;
    handled.add(source.start);
    if (list.some((s) => s.type === "ImportDefaultSpecifier" || s.type === "ImportNamespaceSpecifier")) return void manual.push(`${file}:${line(node.start)} 整包匯入，要看用到哪些名稱`);
    const outside = (s: (typeof list)[number]) => { const n = s.type === "ImportSpecifier" ? s.imported : (s as ESTree.ExportSpecifier).local; return n.type === "Literal" ? n.value : n.name; };
    const dom = list.filter((s) => DOM.has(outside(s)));
    const to = dom.length === list.length && dom.length ? "react-router/dom" : "react-router";
    edits.push({ start: source.start, end: source.end, text: quote + to + quote }); // 只換引號裡的字，其餘格式與註解原封不動
    if (!dom.length || dom.length === list.length) return;
    // 兩種混在一起：留下其餘的，另外補一行
    const word = node.type === "ImportDeclaration" ? "import" : "export", rest = list.filter((s) => !dom.includes(s));
    const text = (s: (typeof list)[number]) => code.slice(s.start, s.end), end = code[node.end - 1] === ";" ? ";" : "";
    edits.push({ start: list[0]!.start, end: list.at(-1)!.end, text: rest.map(text).join(", ") });
    edits.push({ start: node.end, end: node.end, text: `\n${word} { ${dom.map(text).join(", ")} } from ${quote}react-router/dom${quote}${end}` });
  };
  const strings: ESTree.StringLiteral[] = [];
  new Visitor({ ImportDeclaration: visit, ExportNamedDeclaration: visit, Literal: (n) => { if (n.value === OLD) strings.push(n as ESTree.StringLiteral); } }).visit(program);
  for (const s of strings) if (!handled.has(s.start)) manual.push(`${file}:${line(s.start)} 不是靜態匯入，要人看：${code.split("\n")[line(s.start) - 1]!.trim()}`);
  let out = code;
  for (const e of edits.toSorted((a, b) => b.start - a.start || b.end - a.end)) out = out.slice(0, e.start) + e.text + out.slice(e.end);
  return { code: out, changed: edits.length ? 1 : 0, manual };
}

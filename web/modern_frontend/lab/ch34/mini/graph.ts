// 第一步：從入口檔開始把依賴圖走完。每個檔案剝掉型別、解析成語法樹，記下「哪個位置用了哪個名字」。
import fs from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import path from "node:path";
import { parseSync, Visitor, type ESTree } from "vite";

process.removeAllListeners("warning"); // stripTypeScriptTypes 仍是實驗性 API，每次都會印警告

export type Edit = { start: number; end: number; text: string };
/** 一個不是區域變數的名字被用到的位置。call：正在被呼叫；short：寫成 { name } 的縮寫。 */
export type Ref = { name: string; start: number; end: number; call: boolean; short: boolean };
export type Module = {
  id: string;
  code: string;
  deps: string[];
  imports: Map<string, { from: string; name: string }>; // 本地名字 → 誰的哪個匯出
  exports: Set<string>;
  top: Set<string>; // 在最外層宣告的名字
  inner: Set<string>; // 函式與區塊裡宣告的名字
  refs: Ref[];
  cuts: Edit[]; // 輸出時要拿掉的：import 整句、export 這個字
};

const no = (id: string, what: string): never => { throw new Error(`${id}：迷你版不支援${what}`); };

/** 解構也算：const { a, b: [c] } 宣告了 a 和 c。 */
function names(p: ESTree.ParamPattern | ESTree.BindingRestElement | null): string[] {
  switch (p?.type) {
    case "Identifier": return [p.name];
    case "ObjectPattern": return p.properties.flatMap((x) => names(x.type === "Property" ? x.value : x));
    case "ArrayPattern": return p.elements.flatMap(names);
    case "AssignmentPattern": return names(p.left);
    case "RestElement": return names(p.argument);
    default: return [];
  }
}
function declared(list: readonly ESTree.Node[]): string[] {
  return list.flatMap((s) => {
    const d = s.type === "ExportNamedDeclaration" && s.declaration ? s.declaration : s;
    if (d.type === "VariableDeclaration") return d.declarations.flatMap((x) => names(x.id));
    return (d.type === "FunctionDeclaration" || d.type === "ClassDeclaration") && d.id ? [d.id.name] : [];
  });
}

function read(id: string, source: string): Module {
  const code = id.endsWith(".ts") ? stripTypeScriptTypes(source) : source; // 型別換成空白，其餘位置不變
  const { program, errors } = parseSync(id, code);
  if (errors[0]) throw new Error(`${id}：${errors[0].message}`);
  const m: Module = { id, code, deps: [], imports: new Map(), exports: new Set(), top: new Set(declared(program.body)), inner: new Set(), refs: [], cuts: [] };
  const skip = new Set<unknown>(), calls = new Set<unknown>(), shorts = new Set<unknown>();

  for (const s of program.body) {
    if (s.type === "ImportDeclaration") {
      if (!s.source.value.startsWith(".")) no(id, `套件 ${s.source.value}`);
      const from = path.posix.join(path.posix.dirname(id), s.source.value);
      m.deps.push(from);
      for (const x of s.specifiers) {
        if (x.type !== "ImportSpecifier" || x.imported.type !== "Identifier") return no(id, " default 與 * 匯入");
        m.imports.set(x.local.name, { from, name: x.imported.name });
        skip.add(x.local).add(x.imported);
      }
      m.cuts.push({ start: s.start, end: s.end, text: "" });
    } else if (s.type === "ExportNamedDeclaration" && s.declaration) {
      for (const n of declared([s])) m.exports.add(n);
      m.cuts.push({ start: s.start, end: s.declaration.start, text: "" });
    } else if (s.type.startsWith("Export")) no(id, `這種匯出：${code.slice(s.start, s.end)}`);
  }

  // 走訪語法樹。scopes 是目前所在的每一層各宣告了哪些名字；找得到就是區域變數，不必理會。
  const scopes: string[][] = [];
  const enter = (list: string[]) => { scopes.push(list); for (const n of list) m.inner.add(n); };
  const exit = () => { scopes.pop(); };
  const record = (n: { name: string; start: number; end: number }) => {
    if (!scopes.some((s) => s.includes(n.name))) m.refs.push({ name: n.name, start: n.start, end: n.end, call: calls.has(n), short: shorts.has(n) });
  };
  const fn = (n: ESTree.Function | ESTree.ArrowFunctionExpression) => {
    if (n.id) { if (n.type === "FunctionDeclaration") record(n.id); skip.add(n.id); }
    enter(n.params.flatMap(names));
  };
  const loop = (d: ESTree.Node | null) => enter(d ? declared([d]) : []);
  new Visitor({
    Identifier(n) { if (!skip.has(n)) record(n); },
    CallExpression(n) { calls.add(n.callee); },
    MemberExpression(n) { if (!n.computed) skip.add(n.property); },
    Property(n) { if (!n.computed) skip.add(n.key); if (n.shorthand) shorts.add(n.value); },
    MethodDefinition(n) { if (!n.computed) skip.add(n.key); },
    PropertyDefinition(n) { if (!n.computed) skip.add(n.key); },
    ImportExpression() { no(id, " import()"); },
    FunctionDeclaration: fn, "FunctionDeclaration:exit": exit,
    FunctionExpression: fn, "FunctionExpression:exit": exit,
    ArrowFunctionExpression: fn, "ArrowFunctionExpression:exit": exit,
    BlockStatement(n) { enter(declared(n.body)); }, "BlockStatement:exit": exit,
    ForStatement(n) { loop(n.init); }, "ForStatement:exit": exit,
    ForOfStatement(n) { loop(n.left); }, "ForOfStatement:exit": exit,
    CatchClause(n) { enter(names(n.param)); }, "CatchClause:exit": exit,
  }).visit(program);
  return m;
}

/** 回傳全部模組，順序就是執行順序：底層先、入口最後。正在處理的不再走進去，所以循環不會卡住。 */
export function graph(root: string, entry: string): Module[] {
  const order: Module[] = [], seen = new Set<string>();
  const visit = (id: string): void => {
    if (seen.has(id)) return;
    seen.add(id);
    const file = path.join(root, id);
    if (!fs.existsSync(file)) throw new Error(`找不到 ${id}`);
    const m = read(id, fs.readFileSync(file, "utf8"));
    m.deps.forEach(visit);
    order.push(m);
  };
  visit(entry);
  return order;
}

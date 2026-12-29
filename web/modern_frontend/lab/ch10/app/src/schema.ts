// 迷你 schema 庫：收 unknown，成功給一份有型別的新資料，失敗列出每一處問題。
export type Issue = { path: string; message: string };
export type Result<T> = { ok: true; data: T } | { ok: false; issues: Issue[] };
export type Schema<T> = (input: unknown, path?: string) => Result<T>;
export type Infer<S> = S extends Schema<infer T> ? T : never;

const good = <T>(data: T): Result<T> => ({ ok: true, data });
const bad = (path: string, message: string): Result<never> => ({ ok: false, issues: [{ path, message }] });
const kind = (v: unknown): string => (v === null ? "null" : Array.isArray(v) ? "陣列" : typeof v);
const expected = (want: string, path: string, got: unknown) => bad(path, `要 ${want}，收到 ${kind(got)}`);

export const string: Schema<string> = (v, path = "") => (typeof v === "string" ? good(v) : expected("string", path, v));
export const number: Schema<number> = (v, path = "") => (typeof v === "number" && Number.isFinite(v) ? good(v) : expected("number", path, v));
export const unknown: Schema<unknown> = (v) => good(v); // 先收下，留給後面逐筆檢查
export const nullable = <T>(inner: Schema<T>): Schema<T | null> => (v, path) => (v === null ? good(null) : inner(v, path));
export const optional = <T>(inner: Schema<T>): Schema<T | undefined> => (v, path) => (v === undefined ? good(undefined) : inner(v, path));

/** 形狀對了之後，再加一條規則。 */
export const refine = <T>(inner: Schema<T>, test: (v: T) => boolean, message: string): Schema<T> => (v, path = "") => {
  const r = inner(v, path);
  return !r.ok || test(r.data) ? r : bad(path, message);
};

export const array = <T>(item: Schema<T>): Schema<T[]> => (v, path = "") => {
  if (!Array.isArray(v)) return expected("陣列", path, v);
  const data: T[] = [], issues: Issue[] = [];
  v.forEach((x: unknown, i) => {
    const r = item(x, `${path}[${i}]`);
    if (r.ok) data.push(r.data); else issues.push(...r.issues);
  });
  return issues.length ? { ok: false, issues } : good(data);
};

export const object = <S extends Record<string, Schema<unknown>>>(shape: S): Schema<{ [K in keyof S]: Infer<S[K]> }> => (v, path = "") => {
  if (typeof v !== "object" || v === null || Array.isArray(v)) return expected("物件", path, v);
  const source = v as Record<string, unknown>; // 上一行確認過是物件；欄位的值仍然是 unknown
  const data: Record<string, unknown> = {}, issues: Issue[] = [];
  for (const [key, field] of Object.entries(shape)) {
    const r = field(source[key], path ? `${path}.${key}` : key);
    if (r.ok) data[key] = r.data; else issues.push(...r.issues);
  }
  // 每個欄位都由對應的 schema 檢查過才會走到這裡；迴圈的進度編譯器跟不上，所以用斷言。
  return issues.length ? { ok: false, issues } : good(data as { [K in keyof S]: Infer<S[K]> });
};

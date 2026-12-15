// 動態 import，路徑在執行時才拼出來。
export async function persist2(id: number, cents: number): Promise<void> {
  const layer = "infra";
  const db = await import(`../${layer}/db.ts`);
  db.save({ id, cents });
}

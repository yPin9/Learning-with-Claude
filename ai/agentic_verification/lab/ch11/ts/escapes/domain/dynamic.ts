// 動態 import，路徑是字串常值。
export async function persist(id: number, cents: number): Promise<void> {
  const db = await import("../infra/db.ts");
  db.save({ id, cents });
}

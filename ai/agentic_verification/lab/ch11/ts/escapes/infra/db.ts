export type Row = { id: number; cents: number };
export function save(row: Row): void {
  console.log("saved", row);
}

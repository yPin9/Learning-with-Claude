// app：組裝 domain 與 infra 的地方，兩邊都可以 import。
import { allocate } from "../domain/allocate.ts";
import { cents } from "../domain/money.ts";

console.log(allocate(cents(1001), ["alice", "bob", "carol"]).map((s) => s.amount));

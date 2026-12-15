// app：由組裝層決定「算完之後要記錄」。
import { allocate } from "../domain/allocate.ts";
import { cents } from "../domain/money.ts";
import { audit } from "../infra/audit.ts";

const shares = allocate(cents(1001), ["alice", "bob", "carol"]);
audit(shares);
console.log(shares.map((s) => s.amount));

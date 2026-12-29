// signal 這一派自己的規則：在哪裡讀，決定了會不會更新。
import { computed, effect, signal } from "./signal.ts";

const query = signal("to");
const seen: string[] = [];
const copied = query.get(); // 在 effect 外面讀：只是一個字串
effect(() => { seen.push(`讀 signal：${query.get()}，讀複本：${copied}`); });
query.set("tokyo");
console.log(seen.join(" → "));

const date = signal("12-02"), live = signal(true), runs: string[] = [];
effect(() => { runs.push(live.get() ? `即時 ${date.get()}` : "暫停"); });
live.set(false);
date.set("12-03"); // 上一次執行沒有讀到 date，所以不會被叫醒
live.set(true);
console.log(runs.join(" → "));

const count = signal(1), double = computed(() => count.get() * 2), log: string[] = [];
effect(() => { log.push(`${count.get()} 的兩倍是 ${double()}`); });
count.set(5);
console.log(log.join(" → "));

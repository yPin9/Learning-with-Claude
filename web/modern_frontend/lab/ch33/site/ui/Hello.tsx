"use client";
import type { User } from "../db.ts"; // 只匯入型別，打包後不存在

export function Hello({ user }: { user: User }) {
  return <p id="hello">你好，{user.name}</p>;
}

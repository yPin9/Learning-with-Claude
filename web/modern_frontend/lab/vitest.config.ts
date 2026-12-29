import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// 用法：npx vitest run ch36（只跑路徑含 ch36 的測試）
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@app": path.resolve(import.meta.dirname, "app/src"), "@shared": path.resolve(import.meta.dirname, "shared") } },
  test: { include: ["**/*.test.{ts,tsx}"], exclude: ["**/node_modules/**", "answers/**"], environment: "jsdom", passWithNoTests: false },
});

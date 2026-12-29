import base from "./playwright.config.ts";

const rules = [{ count: 0 }, { count: 2, condition: /net::ERR_CONNECTION|Target crashed/ }];
export default {
  ...base,
  testMatch: "extra/**/*.spec.ts",
  expect: { timeout: 1_000 },
  retries: process.env.RETRY === "rules" ? rules : Number(process.env.RETRY ?? 0),
  snapshotPathTemplate: `${process.env.SHOTS ?? "test-results/shots"}/{arg}-{platform}{ext}`,
};

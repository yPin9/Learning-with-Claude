import base from "./playwright.config.ts";

export default { ...base, testMatch: "flaky/**/*.spec.ts", expect: { timeout: 1_000 } };

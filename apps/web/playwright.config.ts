import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: process.env.WEB_URL ?? "http://127.0.0.1:3000",
    reducedMotion: "reduce",
    browserName: "chromium",
  },
  timeout: 45000,
});

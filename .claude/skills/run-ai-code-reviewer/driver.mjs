#!/usr/bin/env node
// Headless Playwright driver for AI Code Reviewer (Next.js :3000 + FastAPI :8000).
//
//   node driver.mjs flow            register via UI -> dashboard -> submit review -> wait for score
//   node driver.mjs shot <route>    log in (API-created user), screenshot any route, e.g. /dashboard
//
// Env: FRONTEND (default http://localhost:3000), API (default http://localhost:8000),
//      LANGUAGE (dashboard select value, default javascript),
//      OUT (screenshot dir, default ./shots next to this file),
//      REVIEW_TIMEOUT_MS (default 280000; first real-LLM review loads the model, ~60s).
// Prints one JSON line per step; exits non-zero on failure (with an error screenshot).

import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const FRONTEND = process.env.FRONTEND ?? "http://localhost:3000";
const API = process.env.API ?? "http://localhost:8000";
const OUT = process.env.OUT ?? join(dirname(fileURLToPath(import.meta.url)), "shots");
const REVIEW_TIMEOUT = Number(process.env.REVIEW_TIMEOUT_MS ?? 280000);
const LANGUAGE = process.env.LANGUAGE ?? "javascript"; // one of LANGUAGES in dashboard/page.tsx
mkdirSync(OUT, { recursive: true });

const SAMPLE_CODE = `const AWS = require("aws-sdk");
const API_KEY = "sk-live-1234567890";
async function getUser(id) {
  const res = await fetch("http://api.example.com/users/" + id);
  return res.json();
}`;

const log = (o) => console.log(JSON.stringify(o));
const user = () => {
  const u = `drv_${Date.now().toString(36)}`;
  return { email: `${u}@example.com`, username: u, password: "password123" };
};

async function ss(page, name) {
  const path = join(OUT, `${name}.png`);
  await page.screenshot({ path, fullPage: true });
  log({ screenshot: path });
}

async function flow(page) {
  const u = user();
  await page.goto(`${FRONTEND}/register`);
  await page.fill("#email", u.email);
  await page.fill("#username", u.username);
  await page.fill("#password", u.password);
  await ss(page, "01-register");
  await page.click('button[type="submit"]');
  await page.waitForURL("**/dashboard");
  // The form is hidden (and lazy-loaded) until "New review" is clicked
  await page.getByRole("button", { name: "New review" }).click();
  await page.getByText("Submit code for review").waitFor();
  log({ step: "registered", username: u.username });
  await ss(page, "02-dashboard");

  await page.fill("#project_name", "driver-smoke");
  // Language is a Base UI Select (not a native <select>): open the combobox, click the option.
  await page.locator('[data-slot="select-trigger"]').click();
  await page.getByRole("listbox").getByRole("option", { name: LANGUAGE, exact: true }).click();
  await page.fill("#file_path", "src/client.js");
  await page.fill("#code_content", SAMPLE_CODE);
  await page.getByRole("button", { name: "Run AI review" }).click();
  const t0 = Date.now();
  // Result card shows a "Score N/100" badge once the review returns.
  const score = page.getByText(/Score \d+\/100/).first();
  await score.waitFor({ timeout: REVIEW_TIMEOUT });
  log({ step: "reviewed", seconds: (Date.now() - t0) / 1000, badge: await score.textContent() });
  await ss(page, "03-review-result");
}

async function shot(page, route) {
  const u = user();
  const reg = await fetch(`${API}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(u),
  });
  if (!reg.ok) throw new Error(`register failed: ${reg.status} ${await reg.text()}`);
  const { access_token } = await reg.json();
  // Token lives in localStorage under "acr_token" (frontend/src/lib/api.ts).
  await page.goto(`${FRONTEND}/login`);
  await page.evaluate((t) => localStorage.setItem("acr_token", t), access_token);
  await page.goto(`${FRONTEND}${route}`);
  await page.waitForLoadState("networkidle");
  await ss(page, `shot${route.replace(/\W+/g, "_") || "_root"}`);
}

const [cmd, arg] = process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
page.on("pageerror", (e) => log({ pageerror: e.message }));
try {
  if (cmd === "flow") await flow(page);
  else if (cmd === "shot") await shot(page, arg ?? "/");
  else throw new Error("usage: node driver.mjs flow | shot <route>");
  log({ ok: true });
} catch (e) {
  log({ ok: false, error: e.message });
  await ss(page, "error").catch(() => {});
  process.exitCode = 1;
} finally {
  await browser.close();
}

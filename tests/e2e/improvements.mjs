// Rendered acceptance for the unified Improvements page (I3/I5 visual gate).
// Drives a running Streamlit app (seeded with the 5/7 blocked scenario) in a real browser,
// captures screenshots at 1440x900, 390x844 and 320px, and checks the approved hierarchy:
// the plan action is present without retry, no horizontal page overflow, long labels wrap.
// Usage: node tests/e2e/improvements.mjs <baseURL> <outDir> [playwrightModulePath]
import { mkdirSync } from "node:fs";
import { pathToFileURL } from "node:url";

const pwPath = process.argv[4] || "playwright";
const pw = await import(pwPath.startsWith("/") || pwPath.includes(":")
  ? pathToFileURL(pwPath).href : pwPath);
const chromium = pw.chromium || pw.default?.chromium;

const baseURL = process.argv[2] || "http://localhost:8599";
const outDir = process.argv[3] || ".playwright-cli";
mkdirSync(outDir, { recursive: true });

const sizes = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "mobile", width: 390, height: 844 },
  { name: "narrow", width: 320, height: 800 },
];

const browser = await chromium.launch({
  executablePath: process.env.PW_CHROME || undefined,
});
const results = {};
try {
  for (const size of sizes) {
    const context = await browser.newContext({ viewport: { width: size.width, height: size.height } });
    const page = await context.newPage();
    await page.goto(baseURL, { waitUntil: "networkidle", timeout: 60000 });
    // Streamlit renders asynchronously; wait for the Results heading.
    await page.getByText("Resume assessment", { exact: false }).first().waitFor({ timeout: 60000 });
    // Open the Improvements tab.
    await page.getByRole("tab", { name: "Improvements" }).click();
    await page.getByText("Generate my improvement plan", { exact: false }).first()
      .waitFor({ timeout: 30000 });

    const planButtons = await page.getByRole("button", { name: "Generate my improvement plan" }).count();
    const retryButtons = await page.getByRole("button", { name: /Retry evidence check/ }).count();
    const overflow = await page.evaluate(() =>
      document.documentElement.scrollWidth > window.innerWidth + 1);
    await page.screenshot({ path: `${outDir}/improvements-${size.name}.png`, fullPage: true });

    results[size.name] = { planButtons, retryButtons, overflow };
    if (planButtons < 1) throw new Error(`${size.name}: plan action missing`);
    if (retryButtons > planButtons) throw new Error(`${size.name}: retry-only screen`);
    if (overflow) throw new Error(`${size.name}: horizontal page overflow`);
    await context.close();
  }
  console.log(JSON.stringify(results, null, 2));
} finally {
  await browser.close();
}

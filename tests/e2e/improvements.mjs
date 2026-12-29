// Drive the real Streamlit app started with seed_improvements.py -- --serve-shared.
// Usage: node tests/e2e/improvements.mjs <baseURL> <outDir> [playwrightModulePath]
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [baseURL = "http://localhost:8599", outDir = ".playwright-cli", pwPath = "playwright"] = process.argv.slice(2);
const pw = await import(pwPath.startsWith("/") || pwPath.includes(":") ? pathToFileURL(pwPath).href : pwPath);
const chromium = pw.chromium || pw.default?.chromium;
const browser = await chromium.launch({ executablePath: process.env.PW_CHROME || undefined });
mkdirSync(outDir, { recursive: true });

const sizes = [["desktop", 1440, 900], ["mobile", 390, 844], ["narrow", 320, 800]];
const pages = [];
const score = page => page.getByTestId("stMetricValue").first();
const tab = page => page.getByRole("tab", { name: "Improvements", exact: true });
const action = (page, name) => page.getByRole("button", { name, exact: true });
const evidence = page => page.getByText("Sources and evidence details", { exact: true });
const title = "Build a weather data audit on Linux";

async function capture(page, name, stage, target) {
  if (target) {
    await target.evaluate(element => {
      element.scrollIntoView({ block: "start" });
      document.querySelector('[data-testid="stMain"]').scrollBy(0, -70);
    });
  }
  await page.screenshot({ path: join(outDir, `after-${stage}-${name}.png`), animations: "disabled" });
}

try {
  for (const [name, width, height] of sizes) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(baseURL);
    await tab(page).click({ timeout: 30_000 });
    await evidence(page).waitFor();
    const generate = action(page, "Generate my improvement plan");
    await generate.first().waitFor();
    assert.equal(await generate.count(), 1, name);
    assert.equal(await page.getByRole("heading", { name: "3 requirements to improve" }).count(), 1, name);
    assert.equal(await page.getByText(/Live planning uses AI credits/).count(), 1, name);
    pages.push({ page, name, original: await score(page).innerText() });
    await capture(page, name, "ungenerated");
    if (name !== "desktop") await capture(page, name, "requirements", page.getByText("3 requirements to improve"));
  }

  const generate = action(pages[0].page, "Generate my improvement plan");
  await generate.focus();
  await generate.press("Enter");

  for (const { page, name, original } of pages) {
    if (name !== "desktop") {
      await page.reload();
      await tab(page).click({ timeout: 30_000 });
    }
    const project = page.getByRole("heading", { name: title, exact: true });
    await project.waitFor();
    await evidence(page).waitFor();
    assert.equal(await project.count(), 1, name);
    const regenerate = action(page, "Regenerate plan");
    await regenerate.first().waitFor();
    assert.equal(await regenerate.count(), 1, name);
    assert.equal(await page.getByText("Plan details", { exact: true }).count(), 1, name);
    assert.equal(await page.getByText(/Live planning uses AI credits/).count(), 1, name);
    assert.equal(await score(page).innerText(), original, name);
    const overflow = await page.getByTestId("stMain").evaluate(main =>
      Math.max(document.documentElement.scrollWidth - innerWidth, main.scrollWidth - main.clientWidth));
    assert.ok(overflow <= 1, `${name} overflow ${overflow}px`);
    await capture(page, name, "project", project);
    await page.getByText("Plan details", { exact: true }).click();
    assert.equal(await page.getByText("No supporting links were verified.").isVisible(), true, name);
    await evidence(page).click();
    assert.equal(await page.getByText("The evidence check did not finish.", { exact: true }).count(), 1, name);
    assert.equal(await page.getByRole("button", { name: /Retry evidence check/ }).count(), 3, name);
    await capture(page, name, "details", page.getByText("Limitations", { exact: true }));
    await capture(page, name, "evidence", page.getByText("Incomplete evidence checks", { exact: true }));

    await page.getByRole("tab", { name: "Assessment", exact: true }).click();
    await tab(page).click();
    await page.reload();
    await tab(page).click();
    await project.waitFor();
    console.log(`${name}: one project, one regeneration action, three targeted retries, ${original}, ${overflow}px overflow`);
  }
  const requests = readFileSync(join(process.env.PROOFCV_DATA_DIR, "planner-calls.txt"), "utf8").trim().split(/\r?\n/);
  assert.deepEqual(requests, ["linux,sqlite,testing"]);
  console.log("One mocked planner dispatch across all tabs and reloads.");
} finally {
  await browser.close();
}

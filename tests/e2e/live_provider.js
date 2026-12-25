async page => {
  const button = name => page.getByRole("button", { name, exact: true });
  const paid = page.getByRole("checkbox", { name: /Approve this synthetic check/ });
  const consentLabel = page.getByText("Approve this synthetic check up to an estimated US$0.25", { exact: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByText("Live model · Not tested", { exact: true }).click();
  await page.getByText("gpt-6.1-terra", { exact: true }).waitFor();
  if (await button("Test live model").isEnabled()) throw new Error("Paid model check is available without consent");
  await paid.focus();
  await paid.press("Space");
  await button("Test live model").click({ trial: true });
  await paid.press("Space");
  await button("Test live model").and(page.locator("button:disabled")).waitFor();

  if (!(await page.getByText("Paste text", { exact: true }).isVisible()))
    await page.getByText("Replace master resume", { exact: true }).click();
  await page.getByText("Paste text", { exact: true }).click();
  await page.getByRole("textbox", { name: "Master resume text" }).fill("Synthetic Applicant\nUsed Python for class.");
  const input = page.getByRole("textbox", { name: "Job description or public URL" });
  await input.fill("Requirements\n- Python");
  await input.press("Tab");
  await button("Analyse application").click();
  await page.getByText("1 criterion found", { exact: false }).waitFor();
  await button("Save reviewed requirements").click();
  if (await button("Confirm and investigate").isEnabled()) throw new Error("Unqualified official provider can investigate");
  if (!(await consentLabel.isVisible())) await page.getByText("Live model · Not tested", { exact: true }).click();
  await consentLabel.waitFor();
  if (await paid.isChecked()) throw new Error("Paid consent carried across views");
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.locator("section[data-testid='stMain']").evaluate(el => el.scrollTo(0, 0));
    if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth))
      throw new Error("Page overflows at " + width);
    await page.screenshot({ path: ".playwright-cli/proofcv-r5-" + width + ".png" });
  }
  return { consentRequired: true, localReviewSaved: true, unqualifiedRunBlocked: true, widths: [1440, 390] };
}

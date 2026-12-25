async page => {
  const button = name => page.getByRole("button", { name, exact: true });
  const visible = text => page.getByText(text, { exact: false }).first().waitFor();
  const input = page.getByRole("textbox", { name: "Job description or public URL" });
  const capture = async name => {
    await page.locator("section[data-testid='stMain']").evaluate(el => el.scrollTo(0, 0));
    if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth))
      throw new Error("Layout overflows the viewport");
    await page.screenshot({ path: ".playwright-cli/proofcv-r4-" + name + ".png", fullPage: true });
  };
  const stage = name => page.getByRole("radiogroup", { name: "Workflow step" }).getByText(name, { exact: true });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("heading", { name: "Master resume", exact: true }).waitFor();
  if (!(await page.getByText("Paste text", { exact: true }).isVisible()))
    await page.getByText("Replace master resume", { exact: true }).click();
  await page.getByText("Paste text", { exact: true }).click();
  await page.getByRole("textbox", { name: "Master resume text" }).fill("Synthetic Applicant\nBuilt an inventory app.");
  await input.fill("Experience with community workshop records is valuable.");
  await input.press("Tab");
  await button("Analyse application").click();
  await visible("Your posting is saved");
  if (await button("Confirm and investigate").isEnabled()) throw new Error("Investigation enabled without criteria");
  await button("Re-extract from saved posting").click();
  await visible("Re-extraction found no classified criteria");
  await page.reload();
  await button("Open saved analysis").click();
  await visible("Experience with community workshop records is valuable.");
  await button("Add criterion").click();
  await visible("1 criterion found");
  await button("Save reviewed requirements").click();
  if (await button("Confirm and investigate").isEnabled()) throw new Error("Unqualified live action enabled");

  await stage("Inputs").click();
  const responsibilities = Array.from({ length: 6 }, (_, i) => "Workstream " + (i + 1) + ": Prepare materials for class.");
  responsibilities[0] = "Workstream 1: Prepare\n  materials for class.";
  const required = Array.from({ length: 9 }, (_, i) => "Work with spreadsheet workflow " + (i + 1) + ".");
  const posting = ["Key Responsibilities", ...responsibilities, "", "Requirements",
                   "Diploma or degree in education.", ...required, "Portuguese will be an advantage."].join("\n");
  await input.fill(posting);
  await input.press("Tab");
  await button("Analyse application").click();
  await visible("17 criteria found");
  await visible("6 duties");
  await visible("10 required");
  await visible("1 preferred");
  await button("Save reviewed requirements").focus();
  if (!(await button("Save reviewed requirements").evaluate(el => el === document.activeElement)))
    throw new Error("Offline save is not keyboard focusable");
  await button("Save reviewed requirements").press("Enter");
  await capture("requirements-desktop");
  await page.setViewportSize({ width: 390, height: 844 });
  await capture("requirements-mobile");
  if (await button("Confirm and investigate").isEnabled()) throw new Error("Random free route enabled");
  return { savedZeroRowReopened: true, classifiedWithoutRepaste: true, localCount: 17, viewportWidths: [1440, 390] };
}

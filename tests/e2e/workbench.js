async page => {
  const button = label => page.getByRole("button").filter({ hasText: label }).first();
  const stage = label => page.getByRole("radiogroup", { name: "Workflow step" }).getByText(label, { exact: true });
  const visible = text => page.getByText(text, { exact: false }).first().waitFor();
  const screenshot = async name => {
    await page.locator("section[data-testid='stMain']").evaluate(el => el.scrollTo(0, 0));
    await page.screenshot({ path: ".playwright-cli/proofcv-" + name + ".png", fullPage: true });
  };

  await page.setViewportSize({ width: 1440, height: 900 });
  await stage("Profile").click();
  await page.getByRole("textbox", { name: "Full name" }).fill("Browser Fixture");
  await page.getByRole("textbox", { name: "Full name" }).press("Tab");
  if (await page.getByRole("textbox", { name: "Contact line" }).evaluate(el => el !== document.activeElement))
    throw new Error("Keyboard focus did not move to Contact line");
  await page.getByRole("textbox", { name: "Contact line" }).fill("browser@example.test");
  await page.getByRole("textbox", { name: "Public profile links (comma separated)" }).fill("https://example.test/");
  await page.getByRole("textbox", { name: "Master resume text" }).fill(
    "Built a Python experiment runner.\nDegree coursework includes data structures."
  );
  await screenshot("profile-desktop");
  await button("Save profile and continue").click();
  await page.getByRole("textbox", { name: "Job description" }).fill("Required: Python or C++\nPreferred: MCP");
  const postingUrl = "https://example.test/jobs?jobId=100&type=standard";
  const postingField = page.getByRole("textbox", { name: "Posting URL (optional)" });
  await postingField.fill(postingUrl);
  await button("Extract requirements").click();
  await button("Confirm and investigate").click();
  await visible("Candidate fit");
  if (await postingField.inputValue() !== postingUrl) throw new Error("Posting URL was not retained");
  await visible("66.7%");
  await visible("Built a Python experiment runner.");
  await screenshot("analyse-desktop");
  await button("Generate resume").click();
  await visible("Claim evidence");
  if (await button("Approve verified draft").isEnabled()) throw new Error("Approval enabled before candidate confirmation");
  await page.getByText("Line 1 · Supported · Confirmation needed", { exact: true }).click();
  await page.getByRole("textbox", { name: "Edit line 1" }).fill("Built a Python runner for 10,000 users.");
  await button("Recheck line 1").click();
  await visible("Line 1 · Rejected");
  await button("Remove line 1").click();
  await page.getByText("Line 1 · Supported · Confirmation needed", { exact: true }).click();
  await button("Confirm line 1").click();
  await button("Approve verified draft").click();
  await visible("Draft approved");
  await button("Prepare downloads").click();
  await button("Download DOCX").waitFor({ timeout: 45000 });
  const download = page.waitForEvent("download");
  await button("Download DOCX").click();
  if (!(await download).suggestedFilename().endsWith(".docx")) throw new Error("Wrong DOCX download");
  const pdf = button("Download PDF");
  if (await pdf.isVisible()) {
    const download = page.waitForEvent("download");
    await pdf.click();
    await (await download).saveAs(".playwright-cli/proofcv-resume.pdf");
  } else {
    await visible("PDF conversion unavailable");
  }
  await screenshot("review-desktop");
  for (const width of [390, 720]) {
    await page.setViewportSize({ width, height: 844 });
    for (const label of ["Review & export", "Analyse", "Profile"]) {
      await stage(label).click();
      await page.getByRole("heading", { name: label, exact: true }).waitFor();
      if (label === "Profile") await page.getByRole("textbox", { name: "Full name" }).waitFor();
      if (label === "Analyse") await page.getByRole("textbox", { name: "Job description" }).waitFor();
      if (label === "Review & export") await visible("Claim evidence");
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      if (overflow) throw new Error(label + " overflows at " + width + "px");
      if (width === 390) await screenshot(label.toLowerCase().split(" ")[0] + "-mobile");
    }
  }
  return { confirmed: true, editRejected: true, docxDownloaded: true, phoneWidth: 390, reflowWidth: 720 };
}

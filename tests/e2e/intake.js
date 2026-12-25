async page => {
  const click = label => page.getByText(label, { exact: true }).click();
  const visible = text => page.getByText(text, { exact: false }).first().waitFor();
  const upload = (label, name, content) => page.getByRole("region", { name: label })
    .locator("input[type=file]").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(content) });

  await page.setViewportSize({ width: 1440, height: 900 });
  await visible("Master resume");
  await upload("Upload master resume", "synthetic-master.txt", "Synthetic Applicant\nUsed SQL for a class project.");
  await click("Import master resume");
  await visible("synthetic-master.txt");

  await click("Additional evidence");
  await page.getByRole("textbox", { name: "Portfolio URL or text" }).fill("https://127.0.0.1/private");
  await click("Add evidence");
  await visible("Use a public HTTPS link");
  await visible("synthetic-master.txt");

  await page.getByRole("radiogroup", { name: "Job input" }).getByText("Upload file").click();
  await upload("Upload job posting", "synthetic-posting.txt", "Requirements\n- SQL.");
  await click("Analyse application");
  await visible("Requirements to confirm");
  await page.reload();
  await visible("Open saved analysis");
  await visible("synthetic-master.txt");
  await visible("Use a public HTTPS link");
  const current = page.getByRole("textbox", { name: "Job description or public URL" });
  if ((await current.inputValue()) !== "") throw new Error("New application did not start with a blank posting");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("section[data-testid='stMain']").evaluate(el => el.scrollTo(0, 0));
  if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth))
    throw new Error("Intake page flows outside the viewport");
  await page.screenshot({ path: ".playwright-cli/proofcv-returning-mobile.png", fullPage: true });
  return { uploads: true, optionalFailurePreserved: true, savedResumeReused: true, blankNextJob: true };
}

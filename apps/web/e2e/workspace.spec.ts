import { expect, test } from "@playwright/test";

test("uploads a purchase order and exposes evidence gaps on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/lab");
  await page.getByRole("button", { name: "Upload" }).click();
  const reference = `PO-BROWSER-${Date.now()}`;
  await page.getByLabel("Purchase reference").fill(reference);
  await page.getByLabel("Supplier").fill("Atlas Supply");
  await page.getByLabel("Amount (USD)").fill("9.99");
  await page.getByLabel("Supporting documents").setInputFiles({
    name: "browser-order.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        kind: "purchase_order",
        reference,
        issued_on: new Date().toISOString().slice(0, 10),
        vendor: "Atlas Supply",
        amount_minor: 999,
        currency: "USD",
      }),
    ),
  });
  await page.getByRole("button", { name: "Evaluate purchase" }).click();
  await expect(
    page
      .getByRole("complementary", { name: "Decision inspector" })
      .getByText("A matching finance approval is required."),
  ).toBeVisible();
  await page.getByRole("button", { name: "missing", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "missing", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("reviews synthetic conflicting evidence and verifies the ledger", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "paper trail",
  );
  await page.getByRole("link", { name: "Open Decision Lab" }).click();
  await page.getByLabel("Scenario").selectOption("conflict");
  await page.getByRole("button", { name: "Run scenario" }).click();
  await expect(
    page.getByRole("complementary", { name: "Decision inspector" }),
  ).toBeVisible();
  await expect(
    page.getByText("Conflicting evidence", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Routed to review.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Evidence reliability", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Browse nodes" }).click();
  await page
    .getByRole("button", { name: "quotation.json", exact: true })
    .click();
  await expect(page.getByText("JSON root $", { exact: false })).toBeVisible();
  await page.getByText("Record reviewed outcome", { exact: true }).click();
  await page.getByLabel("Observed disposition").selectOption("BLOCK");
  await page.getByLabel("Reviewer", { exact: true }).fill("Synthetic reviewer");
  await page.getByLabel("Verification reference").fill("browser-test/review");
  await page
    .getByRole("checkbox", { name: "I verified this synthetic outcome." })
    .check();
  await page
    .getByRole("button", { name: "Record outcome", exact: true })
    .click();
  await expect(
    page.getByText("Outcome recorded", { exact: true }),
  ).toBeVisible();
  const attribution = page.getByRole("region", { name: "Error attribution" });
  await expect(attribution).toContainText("The sealed receipt says REVIEW.");
  await expect(attribution).toContainText("The reviewer reported BLOCK.");
  await expect(attribution).toContainText(
    "The cause of the disagreement remains undetermined.",
  );
  const quotation = attribution.getByRole("button", {
    name: "Inspect quotation.json evidence",
  });
  await quotation.first().click();
  const source = page.getByRole("region", { name: "Source evidence" });
  await expect(source).toBeFocused();
  await expect(source).toContainText("JSON root $");
  await page.getByRole("link", { name: "Review queue" }).click();
  await expect(
    page.getByRole("heading", { name: "Review queue" }),
  ).toBeVisible();
  await expect(page.getByRole("table")).toBeVisible();
  await page.getByRole("link", { name: "Audit ledger" }).click();
  await page.getByRole("button", { name: "Verify ledger" }).click();
  await expect(page.getByText("Chain verification passed")).toBeVisible();
  await page.getByRole("link", { name: "TrustBench" }).click();
  await expect(
    page.getByRole("heading", { name: "VeriChain TrustBench" }),
  ).toBeVisible();
  await expect(page.getByText("0/164 unsafe approvals")).toBeVisible();
  await expect(page.getByText("Altered ledger record detected")).toBeVisible();
  await expect(page.getByText("AVeriTeC development split")).toBeVisible();
  await expect(
    page
      .getByRole("table", { name: "Claim verification and review workload" })
      .getByRole("cell", { name: "Multi-passage evidence gate" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Overview" }).click();
  await expect(
    page.getByRole("heading", { name: "Decision overview" }),
  ).toBeVisible();
});

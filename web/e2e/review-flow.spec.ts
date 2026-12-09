import { expect, test } from "@playwright/test";

test("dividend notice: agent pauses for approval, reviewer approves, draft appears", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Cash dividend" }).click();
  await page.getByRole("button", { name: "Run agent" }).click();

  await expect(page.getByTestId("status")).toHaveText("Awaiting approval");
  await expect(page.getByTestId("summary")).toContainText("5 holders");
  await expect(page.getByTestId("communication")).toHaveCount(0);

  await page.getByLabel("Reviewer name").fill("E2E reviewer");
  await page.getByRole("button", { name: "Approve" }).click();

  await expect(page.getByTestId("status")).toHaveText("Approved");
  await expect(page.getByTestId("communication")).toContainText("Maple Leaf Rail Corp.");
});

test("reviewer can reject a split", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "3-for-2 split" }).click();
  await page.getByRole("button", { name: "Run agent" }).click();
  await page.getByLabel("Reviewer name").fill("E2E reviewer");
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByTestId("status")).toHaveText("Rejected");
  await expect(page.getByTestId("communication")).toHaveCount(0);
});

test("unknown ticker goes to manual review with no approve button", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Unknown ticker" }).click();
  await page.getByRole("button", { name: "Run agent" }).click();
  await expect(page.getByTestId("status")).toHaveText("Needs manual review");
  await expect(page.getByRole("alert")).toContainText("BORE is not in the registry");
  await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
});

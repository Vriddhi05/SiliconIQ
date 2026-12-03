import { test, expect } from "@playwright/test";
import fs from "node:fs/promises";
import path from "node:path";

const pages = [
  ["Fleet overview", "/"], ["Asset inventory", "/assets"], ["Diagnostic workspace", "/diagnostics"],
  ["Degradation intelligence", "/degradation"], ["RUL laboratory", "/rul"], ["Residual valuation", "/valuation"],
  ["Lifecycle decisions", "/lifecycle"], ["Sustainability analysis", "/sustainability"], ["Asset passports", "/passports"],
  ["Scenario laboratory", "/scenarios"], ["Audit & evidence", "/evidence"], ["System & methodology", "/docs"],
] as const;

test("every workspace loads at desktop and mobile widths with no page overflow", async ({ page }, testInfo) => {
  const shots = path.resolve(process.cwd(), "../docs/screenshots");
  await fs.mkdir(shots, { recursive: true });
  for (const [title, route] of pages) {
    await page.goto(route);
    await expect(page.locator("h1")).toHaveText(title);
    await page.locator(".skeleton").waitFor({ state: "detached" });
    const dimensions = await page.evaluate(() => ({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth }));
    expect(dimensions.page, `${route} overflowed at ${dimensions.viewport}px`).toBeLessThanOrEqual(dimensions.viewport + 1);
    const file = `${route === "/" ? "fleet-overview" : route.slice(1)}-${testInfo.project.name.toLowerCase().replaceAll(" ", "-")}.png`;
    await page.screenshot({ path: path.join(shots, file), fullPage: true, animations: "disabled" });
  }
});

test("fleet filtering changes visible assets and diagnostic inspection follows the selected asset", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("GPU-0001", { exact: false }).first()).toBeVisible();
  await page.getByRole("textbox", { name: "Search assets" }).fill("GPU-0002");
  await expect(page.getByText("GPU-0002", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("GPU-0001", { exact: false })).toHaveCount(0);
  await page.getByRole("button", { name: /GPU-0002/ }).first().click();
  await expect(page).toHaveURL(/diagnostics\?asset=GPU-0002/);
  await expect(page.getByText("Health contribution")).toBeVisible();
  await expect(page.getByText("Evidence completeness")).toBeVisible();
});

test("valuation and lifecycle assumptions recalculate, scenario run exports executed results", async ({ page }) => {
  await page.goto("/valuation?asset=GPU-0001");
  await expect(page.getByText("Residual value range")).toBeVisible();
  await page.locator("#depr").fill("0.3");
  await page.getByRole("button", { name: "Recalculate" }).click();
  await expect(page.getByText("Saved. The result below came from the API.")).toBeVisible();

  await page.goto("/lifecycle?asset=GPU-0001");
  await page.getByRole("button", { name: "Recompute" }).click();
  await expect(page.getByText("Ranked alternatives")).toBeVisible();

  await page.goto("/scenarios?asset=GPU-0001");
  await page.locator('input[type="range"]').nth(1).fill("0.8");
  await page.getByRole("button", { name: "Run scenario" }).click();
  await expect(page.getByText(/Experiment .* seed 42/)).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export experiment" }).click();
  expect((await download).suggestedFilename()).toBe("siliconiq-scenario.json");
});

test("passport verifies its Ed25519 signature and rejects edited evidence", async ({ page }) => {
  await page.goto("/passports?asset=GPU-0001");
  await page.getByRole("button", { name: "Generate passport" }).click();
  const input = page.locator("textarea");
  await expect(input).not.toHaveValue("");
  await page.getByRole("button", { name: "Verify signature" }).click();
  await expect(page.getByText("Signature and evidence verified")).toBeVisible();
  const passport = JSON.parse(await input.inputValue());
  passport.evidence.model = `${passport.evidence.model} edited`;
  await input.fill(JSON.stringify(passport, null, 2));
  await page.getByRole("button", { name: "Verify signature" }).click();
  await expect(page.getByText(/Verification failed/)).toBeVisible();
});

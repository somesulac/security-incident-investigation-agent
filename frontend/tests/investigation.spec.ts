import { expect, test } from '@playwright/test';
import path from 'node:path';

// These tests use a running API + PostgreSQL + worker. Enable the fake backend
// provider explicitly; the browser always makes real HTTP requests, no API mocks.
const fixture = (name: string) => path.resolve('../backend/fixtures', name);

test('intake, cited source, clarification, additional evidence, rerun and history', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.stack || error.message));
  await page.goto('/incidents/new');
  await expect(page.getByRole('heading', { name: 'What needs investigating?' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Investigate', exact: true })).toBeDisabled();
  await page.getByLabel('Alert or concern').fill('Review customer database access by analyst_07');
  await page.getByLabel('Upload evidence files').setInputFiles(fixture('routine.csv'));
  await expect(page.getByText('routine.csv', { exact: true })).toBeVisible();
  await page.screenshot({ path: '../.ui-intake.png', fullPage: true });
  await page.getByRole('button', { name: 'Investigate', exact: true }).click();
  await expect(page).toHaveURL(/\/incidents\/[a-f0-9-]+\?run=/);
  await expect(page.getByText('Review needed', { exact: true })).toBeVisible({ timeout: 45000 });
  await expect(page.getByText(/Test provider enabled/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Observed activity in supplied evidence' })).toBeVisible();
  await page.getByRole('button', { name: 'Calculated from evidence' }).last().click();
  await expect(page.getByText('Activity calculation', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'routine.csv', exact: true }).click();
  await expect(page.locator('.event-preview').first()).toContainText('analyst_07');
  await expect(page.locator('.event-preview').first()).toContainText('row:1');
  const conversation = page.getByRole('region', { name: 'Investigation conversation' });
  await expect(conversation.getByRole('heading', { name: 'Ask the investigation' })).toBeVisible();
  await conversation.getByLabel('Your question').fill('Is this activity unusual?');
  await conversation.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(conversation.locator('.assistant-message').first()).toContainText('Test-provider reply: this run contains 3 usable events', { timeout: 45000 });
  await conversation.getByLabel('Your question').fill('What evidence is missing?');
  await conversation.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(conversation.locator('.assistant-message')).toHaveCount(2);
  await expect(conversation.locator('.assistant-message').last()).toContainText('1 prior turns included', { timeout: 45000 });
  await conversation.getByRole('button', { name: 'Calculated from evidence' }).last().click();
  await expect(page.getByText('Activity calculation', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'routine.csv', exact: true }).click();
  await page.screenshot({ path: '../.ui-conversation.png', fullPage: true });
  await page.screenshot({ path: '../.ui-review.png', fullPage: true });
  const firstRun = await page.getByLabel('Run history').inputValue();
  const url = page.url();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Observed activity in supplied evidence' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Investigation conversation' }).locator('.assistant-message')).toHaveCount(2);
  await page.getByRole('button', { name: 'Expected', exact: true }).click();
  await page.getByLabel('Additional context').fill('Routine approved reporting access.');
  await page.getByRole('button', { name: 'Save answer', exact: true }).click();
  await expect(page.getByText('Your input has been saved')).toBeVisible();
  await page.getByRole('button', { name: 'Add evidence', exact: true }).click();
  await page.getByLabel('Upload evidence files').setInputFiles(fixture('export.json'));
  await expect(page.locator('.additional-upload .file-text').filter({ hasText: 'export.json' })).toBeVisible();
  await page.getByRole('button', { name: 'Rerun investigation', exact: true }).click();
  await expect(page.getByLabel('Run history')).not.toHaveValue(firstRun);
  await expect(page.getByText('Review needed', { exact: true })).toBeVisible({ timeout: 45000 });
  await expect(page.getByRole('button', { name: 'Not approved', exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Investigation conversation' }).locator('.assistant-message')).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Analyst context', exact: true })).toBeVisible();
  await page.getByLabel('Run history').selectOption(firstRun);
  await expect(page.getByText(/Viewing run 1/)).toBeVisible();
  await expect(page.getByText('Your input has been saved')).toBeVisible();
  await page.goto(url);
  await expect(page.getByRole('heading', { name: 'Observed activity in supplied evidence' })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Calculated from evidence' }).last().click();
  await page.getByRole('button', { name: 'routine.csv', exact: true }).click();
  await expect(page.locator('.event-preview').first()).toContainText('analyst_07');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: '../.ui-mobile-review.png', fullPage: true });
  expect(errors).toEqual([]);
});

test('mobile intake is usable and unsupported files are rejected', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/incidents/new');
  await page.getByLabel('Alert or concern').fill('Review synthetic activity');
  await page.getByLabel('Upload evidence files').setInputFiles({ name: 'bad.zip', mimeType: 'application/zip', buffer: Buffer.from('not a supported file') });
  await expect(page.getByRole('alert')).toContainText('Choose CSV');
  await expect(page.getByRole('button', { name: 'Investigate', exact: true })).toBeDisabled();
  await page.getByLabel('Upload evidence files').setInputFiles(fixture('routine.csv'));
  await expect(page.getByRole('button', { name: 'Investigate', exact: true })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: '../.ui-mobile.png', fullPage: true });
});

test('unknown incident and network errors are actionable', async ({ page }) => {
  await page.goto('/incidents/00000000-0000-0000-0000-000000000000');
  await expect(page.getByRole('alert')).toContainText('Resource not found');
  await expect(page.getByRole('link', { name: 'Start a new investigation' })).toBeVisible();
  await page.goto('/incidents/new');
  await page.route('**/api/incidents', route => route.abort('failed'));
  await page.getByLabel('Alert or concern').fill('Synthetic connectivity test');
  await page.getByLabel('Upload evidence files').setInputFiles(fixture('routine.csv'));
  await page.getByRole('button', { name: 'Investigate', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Cannot reach the API');
  await expect(page.getByRole('button', { name: 'Investigate', exact: true })).toBeEnabled();
});

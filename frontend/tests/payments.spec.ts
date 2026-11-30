import { expect, test } from '@playwright/test';

test('payment SIIA panel keeps saved conversation separate from rule results', async ({page}) => {
  const reviewId = process.env.PAYMENT_ASSISTANT_REVIEW_ID;
  test.skip(!reviewId, 'Set a known synthetic review ID for a read-only assistant check');
  await page.goto(`/payments/${reviewId}`);
  await page.getByRole('tab',{name:/Bank execution reconciliation/}).click();
  const assistant = page.getByRole('region',{name:'Payment conversation with SIIA'});
  await expect(assistant).toBeVisible();
  await expect(assistant.getByText(/SIIA explains the saved checks/)).toBeVisible();
  await expect(assistant.getByLabel('Ask SIIA about this payment review')).toBeVisible();
  await expect(assistant.locator('.chat-turn').first()).toBeVisible();
  await page.reload();
  await expect(assistant.locator('.chat-turn').first()).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('two home dropdowns route to independent customer DB and payment workflows', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Choose your use case.'})).toBeVisible();
  await page.getByLabel('Customer DB workflows').selectOption('/customer-db');
  await expect(page).toHaveURL(/\/customer-db$/);
  await expect(page.getByRole('heading', {name:'Your investigation starts with evidence.'})).toBeVisible();
  await page.getByRole('link', {name:'Add Evidence',exact:true}).last().click();
  await expect(page).toHaveURL(/\/incidents\/new$/);
  await page.goto('/');
  await page.getByLabel('Payment security workflows').selectOption('/payments/new?workflow=tax');
  await expect(page.getByLabel('Workflow', {exact:true})).toHaveValue('tax');
  await expect(page.getByRole('heading', {name:'Approved authority register'})).toBeVisible();
  await expect(page.getByRole('heading', {name:'Final bank instructions'})).toHaveCount(0);
});

test('real payment checks preserve results and open masked evidence without peer identities', async ({page}) => {
  const errors: string[] = []; page.on('pageerror', e => errors.push(e.message));
  await page.goto('/payments/new');
  await page.getByRole('button', {name:'Load synthetic example'}).click();
  await expect(page.getByLabel('Review title')).toHaveValue('Synthetic payment security example');
  const title = `Synthetic browser payment review ${Date.now()}`;
  await page.getByLabel('Review title').fill(title);
  await page.getByRole('button', {name:'Run payment checks'}).click();
  await expect(page).toHaveURL(/\/payments\/[a-f0-9-]{36}$/);
  const savedUrl = page.url();
  await expect(page.getByRole('heading', {name:title})).toBeVisible();
  await expect(page.getByText('6 checks need review', {exact:false})).toBeVisible();
  await page.locator('.payment-result').filter({has:page.getByRole('heading',{name:'PAY-100',exact:true})}).getByRole('button', {name:'Payment instructions · record 1'}).click();
  await expect(page.locator('.payment-evidence dd').filter({hasText:'•••• 0001'})).toBeVisible();
  await page.getByRole('tab', {name:/Approval-to-bank-file integrity/}).click();
  await expect(page.locator('.payment-result').filter({has:page.getByRole('heading',{name:'PAY-101',exact:true})})).toContainText('Instruction mismatch: account');
  await page.getByRole('tab', {name:/Cross-client beneficiary review/}).click();
  await expect(page.locator('.payment-result').filter({has:page.getByRole('heading',{name:'PAY-102',exact:true})})).toContainText('2 distinct client references');
  await expect(page.locator('body')).not.toContainText('client-private-peer');
  await page.getByRole('tab', {name:/Bank execution reconciliation/}).click();
  await expect(page.locator('.payment-result').filter({has:page.getByRole('heading',{name:'PAY-102',exact:true})})).toContainText('Execution requires review: amount');
  await page.getByRole('tab', {name:/Tax obligation balance check/}).click();
  await expect(page.locator('.payment-result').first()).toContainText('combined 1550.00');
  await page.getByRole('tab', {name:/Payment batch control totals/}).click();
  await expect(page.locator('.payment-result').first()).toContainText('total 3000.00 / expected 3000.00');
  await page.getByRole('tab', {name:/Refund destination verification/}).click();
  await expect(page.locator('.payment-result').filter({has:page.getByRole('heading',{name:'REF-101',exact:true})})).toContainText('refund destination differs');
  await page.reload();
  await expect(page.getByRole('heading', {name:title})).toBeVisible();
  await page.goto('/payments');
  await page.getByRole('link').filter({has:page.getByRole('heading', {name:title,exact:true})}).click();
  await expect(page).toHaveURL(savedUrl);
  await expect(page.getByRole('heading', {name:title})).toBeVisible();
  await page.screenshot({path:'../.ui-payment-review.png', fullPage:true});
  expect(errors).toEqual([]);
});

test('missing payment evidence shows gaps and both use cases work on mobile', async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({path:'../.ui-usecases-mobile.png', fullPage:true});
  await page.getByLabel('Payment security workflows').selectOption('/payments/new');
  await page.getByRole('button', {name:'Load synthetic example'}).click();
  await expect(page.getByLabel('Review title')).toHaveValue('Synthetic payment security example');
  for (const label of ['Approved authority register','Approved transactions','Final bank instructions','Authorized beneficiary history','Expected shared accounts','Bank execution receipts','Prior tax settlements','Independent batch controls','Refund instructions','Original funding records']) {
    await page.getByRole('button', {name:`Remove ${label}`,exact:true}).click();
  }
  await page.getByRole('button', {name:'Run payment checks'}).click();
  await expect(page).toHaveURL(/\/payments\/[a-f0-9-]{36}$/);
  await expect(page.getByText('No matching obligation in the supplied authority register.').first()).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('tab',{name:/Approval-to-bank-file integrity/}).click();
  await expect(page.getByText('Supply one approval and one final bank instruction for this payment.').first()).toBeVisible();
});

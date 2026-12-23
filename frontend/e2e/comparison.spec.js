import { test, expect } from '@playwright/test';

test('numbered comparison reaches real backend and persists after reload', async ({ page, request }) => {
  const created = await request.post('/api/sessions', { data: { mode: 'demo' } });
  expect(created.status()).toBe(201);
  const session = await created.json();
  const started = await request.post('/api/research', {
    data: { session_id: session.id, topic: 'Game development engines', depth: 'quick', domains: [] },
  });
  expect(started.status()).toBe(202);
  await expect.poll(async () => {
    const response = await request.get(`/api/research/${session.id}`);
    return (await response.json()).status;
  }, { timeout: 30000 }).toBe('completed');
  await page.goto(`/research/${session.id}`);
  await page.getByRole('textbox', { name: 'Follow-up question' }).fill('compare 1,2');
  await page.getByRole('button', { name: 'Send question' }).click();
  const answer = page.locator('.chat-message.assistant');
  await expect(answer.getByRole('heading', { name: 'Source comparison', exact: true })).toBeVisible();
  await expect(answer.getByRole('heading', { name: /^S1/ })).toBeVisible();
  await expect(answer.getByRole('heading', { name: /^S2/ })).toBeVisible();
  const response = await request.get(`/api/research/${session.id}`);
  const saved = await response.json();
  expect(saved.chat.at(-1).diagnostics.decision).toBe('evidence_comparison');
  expect(saved.chat.at(-1).diagnostics.resolved_source_ids).toEqual(['S1', 'S2']);
  expect(new Set(saved.chat.at(-1).diagnostics.retrieval.selected_chunks.map(c => c.source_id))).toEqual(new Set(['S1', 'S2']));
  await page.reload();
  await expect(page.locator('.chat-message.assistant').getByRole('heading', { name: 'Source comparison', exact: true })).toBeVisible();
});

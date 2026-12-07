import { createHmac, timingSafeEqual } from 'node:crypto';
import { getDb, schema } from '@rsmm/db';
import { eq } from 'drizzle-orm';
import { Hono } from 'hono';
import { env, supportFundingConfigured } from '../env.js';
import { errString, log } from '../logger.js';
import type { AppEnv } from '../types.js';

export const supportRouter = new Hono<AppEnv>();

// Balance categories that are money received, net of fees, refunds and
// disputes. Payouts and transfers only move money that was already counted.
const RECEIPT_CATEGORIES = new Set([
  'charge',
  'refund',
  'dispute',
  'dispute_reversal',
  'fee',
  'charge_failure',
  'refund_failure',
  'partial_capture_reversal',
]);

// Events that change the year's net total. Wallets such as Alipay and WeChat
// Pay settle asynchronously; their charge.succeeded fires once the money is in.
const FUNDING_EVENTS = new Set([
  'charge.succeeded',
  'charge.refunded',
  'charge.dispute.closed',
  'charge.dispute.funds_withdrawn',
  'charge.dispute.funds_reinstated',
]);

async function stripeGet<T>(path: string): Promise<T> {
  const response = await fetch(`https://api.stripe.com/v1/${path}`, {
    headers: {
      Authorization: `Bearer ${env.stripe.secretKey}`,
      'Stripe-Version': '2025-09-30.clover',
    },
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) throw new Error(`Stripe ${path.split('?')[0]} answered ${response.status}`);
  return response.json() as Promise<T>;
}

async function usdRate(currency: string): Promise<number> {
  if (currency === 'usd') return 1;
  const response = await fetch(
    `https://api.frankfurter.dev/v1/latest?base=${currency.toUpperCase()}&symbols=USD`,
    { signal: AbortSignal.timeout(10_000) },
  );
  const data = (await response.json()) as { rates?: { USD?: unknown } };
  const rate = data.rates?.USD;
  if (!response.ok || typeof rate !== 'number' || !(rate > 0)) {
    throw new Error(`No USD rate for ${currency}`);
  }
  return rate;
}

/**
 * Recount this calendar year's net receipts from the Stripe balance and store
 * the USD total. Counts the whole account: it must be used for RSMM only.
 */
export async function syncSupportFunding(): Promise<number> {
  const now = new Date();
  const year = now.getUTCFullYear();
  const yearStart = Math.floor(Date.UTC(year, 0, 1) / 1000);
  const netByCurrency = new Map<string, number>();
  let after = '';
  for (let page = 0; page < 100; page++) {
    const list = await stripeGet<{
      data: { id: string; net: number; currency: string; reporting_category: string }[];
      has_more: boolean;
    }>(`balance_transactions?limit=100&created[gte]=${yearStart}${after}`);
    for (const tx of list.data) {
      if (!RECEIPT_CATEGORIES.has(tx.reporting_category)) continue;
      netByCurrency.set(tx.currency, (netByCurrency.get(tx.currency) ?? 0) + tx.net);
    }
    const last = list.data.at(-1);
    if (!list.has_more || !last) break;
    after = `&starting_after=${last.id}`;
  }

  let usdCents = 0;
  for (const [currency, cents] of netByCurrency) {
    // ponytail: one current ECB rate for the year's balance; fine for a progress
    // bar. Settlement currencies here (EUR) have two decimals.
    usdCents += cents * (await usdRate(currency));
  }
  const receivedCents = Math.max(0, Math.round(usdCents));
  const asOf = now.toISOString().slice(0, 10);
  await getDb()
    .insert(schema.supportFunding)
    .values({ year, receivedCents, asOf })
    .onConflictDoUpdate({
      target: schema.supportFunding.year,
      set: { receivedCents, asOf, updatedAt: now },
    });
  return receivedCents;
}

/** Stripe-Signature check: HMAC-SHA256 of `${t}.${body}`, within 5 minutes. */
export function verifyStripeSignature(
  body: string,
  header: string,
  secret: string,
  nowSeconds = Math.floor(Date.now() / 1000),
): boolean {
  const parts = header.split(',').map((part) => part.split('=', 2) as [string, string]);
  const timestamp = Number(parts.find(([k]) => k === 't')?.[1]);
  if (!Number.isSafeInteger(timestamp) || Math.abs(nowSeconds - timestamp) > 300) return false;
  const expected = createHmac('sha256', secret).update(`${timestamp}.${body}`).digest();
  return parts.some(([k, v]) => {
    if (k !== 'v1' || !/^[0-9a-f]{64}$/.test(v ?? '')) return false;
    return timingSafeEqual(expected, Buffer.from(v, 'hex'));
  });
}

supportRouter.post('/stripe-webhook', async (c) => {
  if (!supportFundingConfigured()) return c.json({ error: 'not configured' }, 503);
  const body = await c.req.text();
  const signature = c.req.header('stripe-signature') ?? '';
  if (!verifyStripeSignature(body, signature, env.stripe.webhookSecret)) {
    return c.json({ error: 'bad signature' }, 400);
  }
  let type = '';
  try {
    type = (JSON.parse(body) as { type?: unknown }).type as string;
  } catch {
    return c.json({ error: 'bad body' }, 400);
  }
  if (!FUNDING_EVENTS.has(type)) return c.json({ received: true });
  try {
    const receivedCents = await syncSupportFunding();
    log.info('support funding synced', { event: type, receivedCents });
    return c.json({ received: true });
  } catch (err) {
    // A 500 makes Stripe retry, and the hourly cron catches up regardless.
    log.error('support funding sync failed', { event: type, err: errString(err) });
    return c.json({ error: 'sync failed' }, 500);
  }
});

/** Public, anonymous total for the current year. Null until the first sync. */
supportRouter.get('/progress', async (c) => {
  const [row] = await getDb()
    .select({
      receivedCents: schema.supportFunding.receivedCents,
      asOf: schema.supportFunding.asOf,
    })
    .from(schema.supportFunding)
    .where(eq(schema.supportFunding.year, new Date().getUTCFullYear()))
    .limit(1);
  c.header('Cache-Control', 'public, max-age=300');
  return c.json(row ?? null);
});

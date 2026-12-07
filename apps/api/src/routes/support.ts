import { getDb, schema } from '@rsmm/db';
import { and, eq, gt, lt } from 'drizzle-orm';
import { Hono } from 'hono';
import { env, supportFundingConfigured } from '../env.js';
import { errString, log } from '../logger.js';
import { keepAlive } from '../scan-worker.js';
import { verifyStripeSignature } from '../stripe-signature.js';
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
  'charge.refund.updated',
  'charge.dispute.closed',
  'charge.dispute.funds_withdrawn',
  'charge.dispute.funds_reinstated',
]);

// Currencies Stripe counts in whole units rather than hundredths.
// https://docs.stripe.com/currencies#zero-decimal
const ZERO_DECIMAL = new Set(
  'bif clp djf gnf jpy kmf krw mga pyg rwf ugx vnd vuv xaf xof xpf'.split(' '),
);

// Most a whole recount may take, Stripe pages and rates together. It runs in
// the cron request after the scan drain, which must not be pushed past the
// function's time limit.
const RECOUNT_BUDGET_MS = 60_000;

async function stripeGet<T>(path: string, budget: AbortSignal): Promise<T> {
  const response = await fetch(`https://api.stripe.com/v1/${path}`, {
    headers: {
      Authorization: `Bearer ${env.stripe.secretKey}`,
      'Stripe-Version': '2025-09-30.clover',
    },
    signal: AbortSignal.any([budget, AbortSignal.timeout(15_000)]),
  });
  if (!response.ok) throw new Error(`Stripe ${path.split('?')[0]} answered ${response.status}`);
  return response.json() as Promise<T>;
}

// Two free, keyless sources, so one outage does not freeze the total. If both
// fail the sync throws and the stored total stays as it was: skipping the
// currency instead would store a lower total than was received.
const RATE_SOURCES = [
  (code: string) => `https://api.frankfurter.dev/v1/latest?base=${code}&symbols=USD`,
  (code: string) => `https://open.er-api.com/v6/latest/${code}`,
];

async function usdRate(currency: string, budget: AbortSignal): Promise<number> {
  if (currency === 'usd') return 1;
  for (const source of RATE_SOURCES) {
    try {
      const response = await fetch(source(currency.toUpperCase()), {
        signal: AbortSignal.any([budget, AbortSignal.timeout(10_000)]),
      });
      const data = (await response.json()) as { rates?: { USD?: unknown } };
      const rate = data.rates?.USD;
      if (response.ok && typeof rate === 'number' && rate > 0) return rate;
    } catch {
      // Try the next source.
    }
  }
  throw new Error(`No USD rate for ${currency}`);
}

/**
 * Recount this calendar year's net receipts from the Stripe balance and store
 * the USD total. Counts the whole account: it must be used for RSMM only.
 */
export async function syncSupportFunding(): Promise<number> {
  // The recount's start time is what is stored, so a slower recount that began
  // earlier cannot overwrite a newer total when two webhooks overlap.
  const now = new Date();
  const budget = AbortSignal.timeout(RECOUNT_BUDGET_MS);
  const year = now.getUTCFullYear();
  // Counted by when each balance transaction happened: a January refund of a
  // December contribution lowers the new year, as it does the account balance.
  const yearStart = Math.floor(Date.UTC(year, 0, 1) / 1000);
  const netByCurrency = new Map<string, number>();
  let after = '';
  let complete = false;
  for (let page = 0; page < 100; page++) {
    const list = await stripeGet<{
      data: { id: string; net: number; currency: string; reporting_category: string }[];
      has_more: boolean;
    }>(`balance_transactions?limit=100&created[gte]=${yearStart}${after}`, budget);
    for (const tx of list.data) {
      if (!RECEIPT_CATEGORIES.has(tx.reporting_category)) continue;
      netByCurrency.set(tx.currency, (netByCurrency.get(tx.currency) ?? 0) + tx.net);
    }
    const last = list.data.at(-1);
    if (!list.has_more || !last) {
      complete = true;
      break;
    }
    after = `&starting_after=${last.id}`;
  }
  // A partial count would store a lower total than was received; keep the old one.
  if (!complete) throw new Error('More than 10,000 balance transactions this year');

  let usdCents = 0;
  for (const [currency, cents] of netByCurrency) {
    // ponytail: one current ECB rate for the year's balance; fine for a progress bar.
    const hundredths = ZERO_DECIMAL.has(currency) ? cents * 100 : cents;
    usdCents += hundredths * (await usdRate(currency, budget));
  }
  const receivedCents = Math.max(0, Math.round(usdCents));
  const asOf = now.toISOString().slice(0, 10);
  await getDb()
    .insert(schema.supportFunding)
    .values({ year, receivedCents, asOf, updatedAt: now })
    .onConflictDoUpdate({
      target: schema.supportFunding.year,
      set: { receivedCents, asOf, updatedAt: now },
      setWhere: lt(schema.supportFunding.updatedAt, now),
    });
  return receivedCents;
}

/** Schedule a recount unless one started within the last hour. For the cron. */
export async function recountSupportFundingIfStale(): Promise<void> {
  const hourAgo = new Date(Date.now() - 60 * 60 * 1000);
  const [fresh] = await getDb()
    .select({ year: schema.supportFunding.year })
    .from(schema.supportFunding)
    .where(
      and(
        eq(schema.supportFunding.year, new Date().getUTCFullYear()),
        gt(schema.supportFunding.updatedAt, hourAgo),
      ),
    )
    .limit(1);
  if (!fresh) scheduleSupportRecount('cron');
}

let recount: Promise<void> | null = null;
let recountAgain = false;

/**
 * Recount after the response is sent. Events that arrive while a recount runs
 * share one follow-up recount instead of each starting their own. Per
 * instance; overlaps across instances are settled by the updatedAt guard.
 */
export function scheduleSupportRecount(reason: string): void {
  if (recount) {
    recountAgain = true;
    return;
  }
  recount = (async () => {
    do {
      recountAgain = false;
      try {
        const receivedCents = await syncSupportFunding();
        log.info('support funding synced', { reason, receivedCents });
      } catch (err) {
        // The cron recounts once the stored total is an hour old.
        log.error('support funding sync failed', { reason, err: errString(err) });
      }
    } while (recountAgain);
  })().finally(() => {
    recount = null;
  });
  keepAlive(recount);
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
  // Reply at once: Stripe gives up on slow webhooks, and a recount can take
  // a while. A failed recount is caught up by the cron within the hour.
  if (FUNDING_EVENTS.has(type)) scheduleSupportRecount(type);
  return c.json({ received: true });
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

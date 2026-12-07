export const hostingBudget = {
  currency: 'USD',
  updated: '2026-12-04',
  hostingMonthly: 20,
  domainAnnual: 22.15,
  storageElectricityMonthly: 2.5,
  suggestedMonthly: 2,
};

export const annualHostingGoalCents = Math.round(
  ((hostingBudget.hostingMonthly + hostingBudget.storageElectricityMonthly) * 12 +
    hostingBudget.domainAnnual) *
    100,
);

export const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: hostingBudget.currency,
});

export type FundingSnapshot = {
  receivedCents: number;
  asOf: string;
};

// Balance categories that are money received, net of fees, refunds and disputes.
// Payouts and transfers only move money that was already counted.
const receiptCategories = new Set([
  'charge',
  'refund',
  'dispute',
  'dispute_reversal',
  'fee',
  'charge_failure',
  'refund_failure',
  'partial_capture_reversal',
]);

const refreshSeconds = 3600;

/** Net receipts for the current calendar year, read from Stripe. Null when unavailable. */
async function stripeFundingSnapshot(): Promise<FundingSnapshot | null> {
  const key = process.env.RSMM_STRIPE_SECRET_KEY?.trim();
  if (!key) return null;
  const now = new Date();
  const yearStart = Math.floor(Date.UTC(now.getUTCFullYear(), 0, 1) / 1000);
  const netByCurrency = new Map<string, number>();
  try {
    let after = '';
    for (let page = 0; page < 50; page++) {
      const url = `https://api.stripe.com/v1/balance_transactions?limit=100&created[gte]=${yearStart}${after}`;
      const response = await fetch(url, {
        headers: { Authorization: `Bearer ${key}`, 'Stripe-Version': '2025-09-30.clover' },
        next: { revalidate: refreshSeconds },
        signal: AbortSignal.timeout(15_000),
      });
      if (!response.ok) return null;
      const list: {
        data: { id: string; net: number; currency: string; reporting_category: string }[];
        has_more: boolean;
      } = await response.json();
      for (const tx of list.data) {
        if (!receiptCategories.has(tx.reporting_category)) continue;
        netByCurrency.set(tx.currency, (netByCurrency.get(tx.currency) ?? 0) + tx.net);
      }
      if (!list.has_more || list.data.length === 0) break;
      after = `&starting_after=${list.data.at(-1)?.id}`;
    }

    let usdCents = 0;
    for (const [currency, cents] of netByCurrency) {
      // ponytail: one ECB rate for the whole year's balance, close enough for a progress bar.
      usdCents += currency === 'usd' ? cents : cents * (await usdRate(currency));
    }
    return {
      receivedCents: Math.max(0, Math.round(usdCents)),
      asOf: now.toISOString().slice(0, 10),
    };
  } catch {
    return null;
  }
}

async function usdRate(currency: string) {
  const response = await fetch(
    `https://api.frankfurter.dev/v1/latest?base=${currency.toUpperCase()}&symbols=USD`,
    { next: { revalidate: refreshSeconds }, signal: AbortSignal.timeout(10_000) },
  );
  const data: { rates?: { USD?: unknown } } = await response.json();
  const rate = data.rates?.USD;
  if (!response.ok || typeof rate !== 'number' || !(rate > 0)) throw new Error('No USD rate');
  return rate;
}

/** Live Stripe total when the key can read the balance, otherwise the configured snapshot. */
export async function fundingSnapshot(): Promise<FundingSnapshot | null> {
  return (await stripeFundingSnapshot()) ?? configuredFundingSnapshot();
}

/** Latest verified net receipts in USD for the calendar year of `asOf`. */
function configuredFundingSnapshot(): FundingSnapshot | null {
  const configured = process.env.RSMM_FUNDING_SNAPSHOT;
  if (!configured) return { receivedCents: 200, asOf: '2026-12-05' };

  try {
    const data: unknown = JSON.parse(configured);
    if (
      typeof data !== 'object' ||
      data === null ||
      !('receivedCents' in data) ||
      !('asOf' in data)
    )
      return null;

    const { receivedCents, asOf } = data;
    if (
      typeof receivedCents !== 'number' ||
      !Number.isSafeInteger(receivedCents) ||
      receivedCents < 0 ||
      typeof asOf !== 'string' ||
      !/^20\d\d-\d\d-\d\d$/.test(asOf) ||
      new Date(`${asOf}T00:00:00Z`).toISOString().slice(0, 10) !== asOf
    )
      return null;

    return {
      receivedCents,
      asOf,
    };
  } catch {
    return null;
  }
}

import { getApiUrl } from './api-url';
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

/** Total kept in the database by the API's Stripe webhook. Null when unavailable. */
async function storedFundingSnapshot(refresh: boolean): Promise<FundingSnapshot | null> {
  try {
    const query = refresh ? '?refresh=1' : '';
    const response = await fetch(`${getApiUrl()}/api/support/progress${query}`, {
      next: { revalidate: refresh ? 5 : 300 },
      // Short: the Support page and /support/progress wait on this while they render.
      signal: AbortSignal.timeout(3_000),
    });
    if (!response.ok) return null;
    return parseSnapshot(await response.json());
  } catch {
    return null;
  }
}

/** The stored total, or the manual RSMM_FUNDING_SNAPSHOT when the API has none. */
export async function fundingSnapshot(refresh = false): Promise<FundingSnapshot | null> {
  return (await storedFundingSnapshot(refresh)) ?? configuredFundingSnapshot();
}

/** Latest verified net receipts in USD for the calendar year of `asOf`. */
function configuredFundingSnapshot(): FundingSnapshot | null {
  const configured = process.env.RSMM_FUNDING_SNAPSHOT;
  if (!configured) return null;
  try {
    const snapshot = parseSnapshot(JSON.parse(configured));
    // A manual total from an earlier year is not this year's progress.
    return snapshot?.asOf.startsWith(String(new Date().getUTCFullYear())) ? snapshot : null;
  } catch {
    return null;
  }
}

export function parseSnapshot(data: unknown): FundingSnapshot | null {
  if (typeof data !== 'object' || data === null || !('receivedCents' in data) || !('asOf' in data))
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

  return { receivedCents, asOf };
}

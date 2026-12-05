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
  demo: boolean;
};

/** Latest verified net receipts in USD for the calendar year of `asOf`. */
export function fundingSnapshot(): FundingSnapshot | null {
  const configured = process.env.RSMM_FUNDING_SNAPSHOT;
  if (!configured) return null;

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
      demo: process.env.RSMM_STRIPE_PUBLISHABLE_KEY?.trim().startsWith('pk_test_') ?? false,
    };
  } catch {
    return null;
  }
}

export const hostingBudget = {
  currency: 'USD',
  updated: '2026-12-04',
  hostingMonthly: 20,
  domainAnnual: 22.15,
  storageElectricityMonthly: 2.5,
};

export const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: hostingBudget.currency,
});

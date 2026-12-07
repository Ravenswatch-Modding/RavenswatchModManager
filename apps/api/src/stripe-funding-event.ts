const FUNDING_EVENTS = new Set([
  'charge.succeeded',
  'charge.refunded',
  'charge.refund.updated',
  'charge.dispute.closed',
  'charge.dispute.funds_withdrawn',
  'charge.dispute.funds_reinstated',
]);

type StripeEvent = {
  type?: string;
  data?: {
    object?: { balance_transaction?: unknown };
    previous_attributes?: { balance_transaction?: unknown };
  };
};

/** Async capture can attach the charge's balance entry after charge.succeeded. */
export function fundingRecountReason(event: StripeEvent | null): string | undefined {
  if (!event?.type) return;
  const { type } = event;
  if (FUNDING_EVENTS.has(type)) return type;
  const balanceEntry = event.data?.object?.balance_transaction;
  if (
    type === 'charge.updated' &&
    event.data?.previous_attributes?.balance_transaction === null &&
    typeof balanceEntry === 'string' &&
    balanceEntry.startsWith('txn_')
  ) {
    return type;
  }
}

import { createHmac, timingSafeEqual } from 'node:crypto';

// Kept apart from routes/support.ts so it can be tested without the API env.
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

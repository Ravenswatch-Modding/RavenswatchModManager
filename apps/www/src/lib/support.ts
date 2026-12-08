import { maxSupportAmount, minimumCnySupport } from './support-options';

// Stripe closed the account on 2026-12-08 after a card-testing attempt and is
// reviewing it. Keep checkout off, in the page and in /support/session, until
// the review passes and the session route has a rate limit and a captcha.
const checkoutPaused = true;

export function stripeSupportConfig() {
  if (checkoutPaused) return null;
  const publishableKey = process.env.RSMM_STRIPE_PUBLISHABLE_KEY?.trim();
  const secretKey = process.env.RSMM_STRIPE_SECRET_KEY?.trim();
  const mode = publishableKey?.match(/^pk_(test|live)_/)?.[1];
  if (
    !publishableKey ||
    !secretKey ||
    !mode ||
    !(secretKey.startsWith(`sk_${mode}_`) || secretKey.startsWith(`rk_${mode}_`))
  ) {
    return null;
  }

  try {
    const url = new URL(process.env.RSMM_STRIPE_ORIGIN ?? 'https://rsmm.me');
    if (
      (url.protocol !== 'https:' &&
        !(
          mode === 'test' &&
          url.protocol === 'http:' &&
          ['localhost', '127.0.0.1'].includes(url.hostname)
        )) ||
      url.username ||
      url.password ||
      url.pathname !== '/' ||
      url.search ||
      url.hash
    )
      return null;
    const legacyCnyAmount = Number(process.env.RSMM_STRIPE_CNY_AMOUNT);
    const cnySetting = process.env.RSMM_STRIPE_CNY_ENABLED;
    const cnyEnabled =
      cnySetting === undefined
        ? Number.isSafeInteger(legacyCnyAmount) &&
          legacyCnyAmount > 0 &&
          legacyCnyAmount <= maxSupportAmount
        : cnySetting === 'true';
    return {
      publishableKey,
      secretKey,
      origin: url.origin,
      cnyAmount: cnyEnabled ? minimumCnySupport : null,
      paypalEnabled: process.env.RSMM_STRIPE_PAYPAL === 'true',
      billingPortalUrl: stripeBillingPortalUrl(),
    };
  } catch {
    return null;
  }
}

function stripeBillingPortalUrl() {
  const value = process.env.RSMM_STRIPE_BILLING_PORTAL_URL?.trim();
  return value && /^https:\/\/billing\.stripe\.com\/p\/login\/[a-zA-Z0-9_-]+$/.test(value)
    ? value
    : null;
}

export function stripeCheckoutRequest(
  secretKey: string,
  sessionId?: string,
  body?: URLSearchParams,
) {
  const suffix = sessionId ? `/${encodeURIComponent(sessionId)}` : '';
  return fetch(`https://api.stripe.com/v1/checkout/sessions${suffix}`, {
    method: body ? 'POST' : 'GET',
    headers: {
      Authorization: `Bearer ${secretKey}`,
      'Stripe-Version': '2025-09-30.clover',
      ...(body ? { 'Content-Type': 'application/x-www-form-urlencoded' } : {}),
    },
    body,
    cache: 'no-store',
    signal: AbortSignal.timeout(15_000),
  });
}

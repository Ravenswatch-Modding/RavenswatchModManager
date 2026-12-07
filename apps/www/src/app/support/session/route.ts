import { stripeCheckoutRequest, stripeSupportConfig } from '../../../lib/support';
import { maxSupportAmount, supportAmounts } from '../../../lib/support-options';

export async function POST(request: Request) {
  const config = stripeSupportConfig();
  if (!config) return new Response(null, { status: 503 });
  if (request.headers.get('origin') !== config.origin) {
    return new Response(null, { status: 403 });
  }
  if (!request.headers.get('content-type')?.startsWith('application/json')) {
    return new Response(null, { status: 415 });
  }

  const input: unknown = await request.json().catch(() => null);
  if (
    typeof input !== 'object' ||
    input === null ||
    !('plan' in input) ||
    !('method' in input) ||
    !('amountCents' in input)
  ) {
    return new Response(null, { status: 400 });
  }
  const { plan, method, amountCents } = input;
  const china = method === 'alipay' || method === 'wechat_pay';
  const monthly = plan === 'monthly';
  const minimum = china ? config.cnyAmount : supportAmounts[0];
  if (
    (plan !== 'once' && !monthly) ||
    (method !== 'card' && method !== 'paypal' && !china) ||
    (method !== 'card' && monthly) ||
    (monthly && !config.billingPortalUrl) ||
    (method === 'paypal' && !config.paypalEnabled) ||
    minimum === null ||
    typeof amountCents !== 'number' ||
    !Number.isSafeInteger(amountCents) ||
    amountCents < minimum ||
    amountCents > maxSupportAmount
  ) {
    return new Response(null, { status: 400 });
  }

  const params = new URLSearchParams({
    ui_mode: 'embedded',
    mode: monthly ? 'subscription' : 'payment',
    redirect_on_completion: method === 'card' ? 'never' : 'if_required',
    'metadata[purpose]': 'rsmm-hosting',
    'line_items[0][price_data][currency]': china ? 'cny' : 'usd',
    'line_items[0][price_data][product_data][name]': 'RSMM hosting support',
    'line_items[0][price_data][unit_amount]': String(amountCents),
    'line_items[0][quantity]': '1',
    'payment_method_types[0]': method,
  });
  if (monthly) params.set('line_items[0][price_data][recurring][interval]', 'month');
  if (method === 'wechat_pay') params.set('payment_method_options[wechat_pay][client]', 'web');
  if (method !== 'card') {
    params.set('return_url', `${config.origin}/support/return?session_id={CHECKOUT_SESSION_ID}`);
  }

  try {
    const response = await stripeCheckoutRequest(config.secretKey, undefined, params);
    if (response.ok) {
      const session: { client_secret?: unknown } = await response.json();
      if (typeof session.client_secret === 'string') {
        return Response.json(
          { clientSecret: session.client_secret },
          { headers: { 'Cache-Control': 'no-store' } },
        );
      }
    }
  } catch {
    // Provider details stay out of the public response.
  }
  return new Response(null, { status: 502 });
}

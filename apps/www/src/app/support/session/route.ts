import { stripeCheckoutRequest, stripeSupportConfig, supportAmounts } from '../../../lib/support';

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
  if (typeof input !== 'object' || input === null || !('plan' in input) || !('amount' in input)) {
    return new Response(null, { status: 400 });
  }
  const { plan, amount } = input;
  const china = plan === 'china';
  const monthly = plan === 'monthly';
  if (
    (plan !== 'once' && !monthly && !china) ||
    (china ? !config.cnyAmount : typeof amount !== 'number' || !supportAmounts.includes(amount))
  ) {
    return new Response(null, { status: 400 });
  }

  const params = new URLSearchParams({
    ui_mode: 'embedded',
    mode: monthly ? 'subscription' : 'payment',
    redirect_on_completion: china ? 'if_required' : 'never',
    'metadata[purpose]': 'rsmm-hosting',
    'line_items[0][price_data][currency]': china ? 'cny' : 'usd',
    'line_items[0][price_data][product_data][name]': 'RSMM hosting support',
    'line_items[0][price_data][unit_amount]': String(
      china ? config.cnyAmount : Number(amount) * 100,
    ),
    'line_items[0][quantity]': '1',
    'payment_method_types[0]': china ? 'alipay' : 'card',
  });
  if (monthly) params.set('line_items[0][price_data][recurring][interval]', 'month');
  if (china) {
    params.set('payment_method_types[1]', 'wechat_pay');
    params.set('locale', 'zh');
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

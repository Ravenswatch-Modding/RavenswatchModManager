import { stripeCheckoutRequest, stripeSupportConfig } from '../../../lib/support';
import { MarkSupporter } from '../../components/funding-strip';

type Outcome = 'paid' | 'processing' | 'unconfirmed';

async function outcome(sessionId: string | undefined): Promise<Outcome> {
  const config = stripeSupportConfig();
  if (!config || !sessionId || !/^cs_(test|live)_[a-zA-Z0-9]{1,180}$/.test(sessionId)) {
    return 'unconfirmed';
  }

  try {
    const response = await stripeCheckoutRequest(config.secretKey, sessionId);
    if (!response.ok) return 'unconfirmed';
    const session = await response.json();
    if (session.metadata?.purpose !== 'rsmm-hosting' || session.status !== 'complete') {
      return 'unconfirmed';
    }
    // Alipay and WeChat Pay can still be settling when the wallet sends the
    // supporter back; the session is complete but not yet paid.
    return session.payment_status === 'paid' ? 'paid' : 'processing';
  } catch {
    return 'unconfirmed';
  }
}

export default async function SupportReturn({
  searchParams,
}: {
  searchParams: Promise<{ session_id?: string | string[] }>;
}) {
  const { session_id } = await searchParams;
  const result = await outcome(typeof session_id === 'string' ? session_id : undefined);
  const copy = {
    paid: [
      'Thank you for supporting RSMM',
      'Your contribution helps keep the website and mod registry online.',
    ],
    processing: [
      'Thank you, your payment is processing',
      'Your wallet is still confirming the payment. There is no need to pay again; it counts towards the total once it clears.',
    ],
    unconfirmed: [
      'Payment not confirmed',
      'If your wallet shows a charge, check its receipt before trying again.',
    ],
  }[result];
  return (
    <main className="container mx-auto max-w-xl space-y-4 px-5 py-16">
      {result === 'paid' ? <MarkSupporter /> : null}
      <h1 className="font-display text-3xl text-parchment sm:text-4xl">{copy[0]}</h1>
      <p className="text-muted-foreground">{copy[1]}</p>
      <a
        href={result === 'unconfirmed' ? '/support' : '/support?refresh=1'}
        className="underline underline-offset-2"
      >
        Back to Support
      </a>
    </main>
  );
}

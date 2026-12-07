import { stripeCheckoutRequest, stripeSupportConfig } from '../../../lib/support';
import { MarkSupporter } from '../../components/funding-strip';

async function confirmed(sessionId: string | undefined) {
  const config = stripeSupportConfig();
  if (!config || !sessionId || !/^cs_(test|live)_[a-zA-Z0-9]{1,180}$/.test(sessionId)) return false;

  try {
    const response = await stripeCheckoutRequest(config.secretKey, sessionId);
    if (!response.ok) return false;
    const session = await response.json();
    return (
      session.metadata?.purpose === 'rsmm-hosting' &&
      session.status === 'complete' &&
      session.payment_status === 'paid'
    );
  } catch {
    return false;
  }
}

export default async function SupportReturn({
  searchParams,
}: {
  searchParams: Promise<{ session_id?: string | string[] }>;
}) {
  const { session_id } = await searchParams;
  const paid = await confirmed(typeof session_id === 'string' ? session_id : undefined);
  return (
    <main className="container mx-auto max-w-xl space-y-4 px-5 py-16">
      {paid ? <MarkSupporter /> : null}
      <h1 className="font-display text-3xl text-parchment sm:text-4xl">
        {paid ? 'Thank you for supporting RSMM' : 'Payment not confirmed'}
      </h1>
      <p className="text-muted-foreground">
        {paid
          ? 'Your contribution helps keep the website and mod registry online.'
          : 'If your wallet shows a charge, check its receipt before trying again.'}
      </p>
      <a href="/support" className="underline underline-offset-2">
        Back to Support
      </a>
    </main>
  );
}

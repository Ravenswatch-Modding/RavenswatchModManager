'use client';

import { Button } from '@rsmm/ui';
import Script from 'next/script';
import { type FormEvent, useEffect, useRef, useState } from 'react';

type StripeCheckout = {
  mount: (container: HTMLElement) => void;
  destroy: () => void;
};

type StripeWindow = Window & {
  Stripe?: (key: string) => {
    initEmbeddedCheckout(options: {
      clientSecret: string;
      onComplete: () => void;
    }): Promise<StripeCheckout>;
  };
};

type Status = 'select' | 'loading' | 'checkout' | 'complete';

export function StripeSupportCheckout({
  publishableKey,
  amounts,
  cnyLabel,
  testMode,
}: {
  publishableKey: string;
  amounts: number[];
  cnyLabel: string | null;
  testMode: boolean;
}) {
  const [ready, setReady] = useState(false);
  const [scriptError, setScriptError] = useState(false);
  const [frequency, setFrequency] = useState<'once' | 'monthly'>('once');
  const [wallet, setWallet] = useState(false);
  const [amount, setAmount] = useState(amounts[0]);
  const [status, setStatus] = useState<Status>('select');
  const [error, setError] = useState(false);
  const mount = useRef<HTMLDivElement>(null);
  const checkout = useRef<StripeCheckout | null>(null);
  const request = useRef<AbortController | null>(null);
  const plan = frequency === 'once' && wallet ? 'china' : frequency;
  const contributionLabel = plan === 'china' ? cnyLabel : `US$${amount}`;

  useEffect(
    () => () => {
      request.current?.abort();
      checkout.current?.destroy();
      checkout.current = null;
    },
    [],
  );

  async function begin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const Stripe = (window as StripeWindow).Stripe;
    if (!Stripe || request.current) return;

    const controller = new AbortController();
    request.current = controller;
    setError(false);
    setStatus('loading');

    try {
      const response = await fetch('/support/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan, amount }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('Checkout session unavailable');
      const { clientSecret } = await response.json();
      const instance = await Stripe(publishableKey).initEmbeddedCheckout({
        clientSecret,
        onComplete: () => {
          if (controller.signal.aborted) return;
          checkout.current?.destroy();
          checkout.current = null;
          setStatus('complete');
        },
      });
      if (controller.signal.aborted || !mount.current) {
        instance.destroy();
        return;
      }
      checkout.current = instance;
      instance.mount(mount.current);
      setStatus('checkout');
    } catch {
      checkout.current?.destroy();
      checkout.current = null;
      if (!controller.signal.aborted) {
        setError(true);
        setStatus('select');
      }
    } finally {
      if (request.current === controller) request.current = null;
    }
  }

  function cancel() {
    checkout.current?.destroy();
    checkout.current = null;
    setStatus('select');
  }

  return (
    <div className="min-w-0 space-y-4">
      <Script
        src="https://js.stripe.com/clover/stripe.js"
        strategy="afterInteractive"
        onReady={() => setReady(true)}
        onError={() => setScriptError(true)}
      />
      {testMode ? (
        <p className="text-sm text-muted-foreground">Test checkout. No real payments.</p>
      ) : null}
      {status === 'select' ? (
        <form onSubmit={begin} className="space-y-4">
          <fieldset disabled={!ready}>
            <legend className="sr-only">Contribution frequency</legend>
            <div className="grid grid-cols-2 gap-1 rounded-lg bg-background/70 p-1">
              {(['once', 'monthly'] as const).map((option) => (
                <Button
                  key={option}
                  type="button"
                  variant={frequency === option ? 'outline' : 'ghost'}
                  aria-pressed={frequency === option}
                  onClick={() => setFrequency(option)}
                  className="w-full"
                >
                  {option === 'once' ? 'One time' : 'Monthly'}
                </Button>
              ))}
            </div>
          </fieldset>
          {frequency === 'once' && cnyLabel ? (
            <fieldset className="grid gap-2 text-sm" disabled={!ready}>
              <legend className="mb-2 font-medium">Payment method</legend>
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="method"
                  checked={!wallet}
                  onChange={() => setWallet(false)}
                />
                Card (USD)
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="method"
                  checked={wallet}
                  onChange={() => setWallet(true)}
                />
                Alipay or WeChat Pay (支付宝 / 微信支付)
              </label>
            </fieldset>
          ) : null}
          {plan === 'china' ? (
            <p className="text-sm text-muted-foreground">
              Your wallet may ask you to authorize the payment in its app.
            </p>
          ) : (
            <fieldset disabled={!ready}>
              <legend className="mb-2 text-sm font-medium">Amount (USD)</legend>
              <div className="grid grid-cols-3 gap-2">
                {amounts.map((value) => (
                  <Button
                    key={value}
                    type="button"
                    variant="outline"
                    aria-pressed={amount === value}
                    onClick={() => setAmount(value)}
                    className="aria-pressed:border-gilt aria-pressed:bg-gilt/10"
                  >
                    ${value}
                  </Button>
                ))}
              </div>
            </fieldset>
          )}
          <Button type="submit" disabled={!ready} className="w-full">
            Give {contributionLabel} {plan === 'monthly' ? 'monthly' : 'once'}
          </Button>
          {!ready && !scriptError ? <output>Preparing secure checkout…</output> : null}
        </form>
      ) : null}
      {scriptError || error ? (
        <p role="alert" className="text-sm text-muted-foreground">
          Checkout couldn’t load. Reload the page or try again later.
        </p>
      ) : null}
      {status === 'loading' ? <output>Loading secure checkout…</output> : null}
      <div ref={mount} hidden={status !== 'checkout' && status !== 'loading'} />
      {status === 'checkout' ? (
        <Button type="button" variant="outline" onClick={cancel}>
          Change contribution
        </Button>
      ) : null}
      {status === 'complete' ? <output>Thank you for supporting RSMM.</output> : null}
    </div>
  );
}

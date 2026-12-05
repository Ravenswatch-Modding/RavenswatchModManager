'use client';

import { Button } from '@rsmm/ui';
import Script from 'next/script';
import { type FormEvent, useEffect, useRef, useState } from 'react';
import { type SupportMethod, maxSupportAmount, supportAmounts } from '../../lib/support-options';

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

const methodLabels = {
  card: 'Card, Apple Pay or Google Pay',
  paypal: 'PayPal',
  alipay: 'Alipay 支付宝',
  wechat_pay: 'WeChat Pay 微信支付',
} satisfies Record<SupportMethod, string>;

export function StripeSupportCheckout({
  publishableKey,
  cnyAmount,
  paypalEnabled,
}: {
  publishableKey: string;
  cnyAmount: number | null;
  paypalEnabled: boolean;
}) {
  const [ready, setReady] = useState(false);
  const [scriptError, setScriptError] = useState(false);
  const [frequency, setFrequency] = useState<'once' | 'monthly'>('monthly');
  const [method, setMethod] = useState<SupportMethod>('card');
  const [preset, setPreset] = useState<number | null>(supportAmounts[0]);
  const [custom, setCustom] = useState('');
  const [status, setStatus] = useState<Status>('select');
  const [error, setError] = useState(false);
  const mount = useRef<HTMLDivElement>(null);
  const checkout = useRef<StripeCheckout | null>(null);
  const request = useRef<AbortController | null>(null);
  const methods: SupportMethod[] = ['card'];
  if (paypalEnabled) methods.push('paypal');
  if (cnyAmount) methods.push('alipay', 'wechat_pay');
  const isCny = method === 'alipay' || method === 'wechat_pay';
  const currency = isCny ? 'CNY' : 'USD';
  const minimum = isCny && cnyAmount ? cnyAmount : supportAmounts[0];
  const amounts = isCny
    ? [minimum, minimum * 2, minimum * 4].filter((value) => value <= maxSupportAmount)
    : supportAmounts;
  const formatter = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
  const decimal = /^(\d+)(?:[.,](\d{1,2}))?$/.exec(custom.trim());
  const amountCents =
    preset ?? (decimal ? Number(decimal[1]) * 100 + Number((decimal[2] ?? '').padEnd(2, '0')) : 0);
  const validAmount = amountCents >= minimum && amountCents <= maxSupportAmount;
  const formatAmount = (value: number) => formatter.format(value / 100);

  function selectMethod(next: SupportMethod) {
    const nextIsCny = next === 'alipay' || next === 'wechat_pay';
    setMethod(next);
    if (nextIsCny !== isCny) {
      setPreset(nextIsCny ? cnyAmount : supportAmounts[0]);
      setCustom('');
    }
  }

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
    if (!Stripe || request.current || !validAmount) return;

    const controller = new AbortController();
    request.current = controller;
    setError(false);
    setStatus('loading');

    try {
      const response = await fetch('/support/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan: frequency, method, amountCents }),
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
      {status === 'select' ? (
        <form onSubmit={begin} className="space-y-4">
          <fieldset disabled={!ready}>
            <legend className="sr-only">Contribution frequency</legend>
            <div className="grid grid-cols-2 gap-1 rounded-lg bg-background/70 p-1">
              {(['monthly', 'once'] as const).map((option) => (
                <Button
                  key={option}
                  type="button"
                  variant={frequency === option ? 'outline' : 'ghost'}
                  aria-pressed={frequency === option}
                  onClick={() => {
                    setFrequency(option);
                    if (option === 'monthly') selectMethod('card');
                  }}
                  className="min-h-11 w-full aria-pressed:border-gilt/70 aria-pressed:bg-gilt/10"
                >
                  {option === 'once' ? 'One time' : 'Monthly'}
                </Button>
              ))}
            </div>
          </fieldset>
          <fieldset disabled={!ready}>
            <legend className="mb-2 text-sm font-semibold">Contribution amount ({currency})</legend>
            <div className="grid grid-cols-3 gap-2">
              {amounts.map((value) => (
                <Button
                  key={value}
                  type="button"
                  variant="outline"
                  aria-pressed={preset === value}
                  onClick={() => {
                    setPreset(value);
                    setCustom('');
                  }}
                  className="min-h-12 text-base aria-pressed:border-gilt aria-pressed:bg-gilt/10"
                >
                  {formatAmount(value)}
                </Button>
              ))}
            </div>
            <label className="mt-3 block text-sm font-medium">
              Custom amount
              <span className="mt-1 flex items-center gap-3 rounded-md border border-border bg-background px-3 focus-within:border-gilt">
                <span aria-hidden className="text-muted-foreground">
                  {currency}
                </span>
                <input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  className="min-h-12 min-w-0 flex-1 bg-transparent text-lg tabular-nums outline-none"
                  placeholder="0.00"
                  value={custom}
                  maxLength={12}
                  aria-invalid={preset === null && custom !== '' && !validAmount}
                  aria-describedby="contribution-amount-hint"
                  onChange={(event) => {
                    setPreset(null);
                    setCustom(event.target.value);
                  }}
                />
              </span>
            </label>
            <p id="contribution-amount-hint" className="mt-1 text-sm text-muted-foreground">
              {preset === null && custom !== '' && !validAmount
                ? `Enter ${formatAmount(minimum)} to ${formatAmount(maxSupportAmount)} with up to two decimal places.`
                : `Minimum ${formatAmount(minimum)}.`}
            </p>
          </fieldset>
          <fieldset disabled={!ready} className="space-y-2">
            <legend className="mb-2 text-sm font-semibold">Payment method</legend>
            {methods.map((option) => (
              <label
                key={option}
                className="flex min-h-11 cursor-pointer items-center gap-3 rounded-md border border-border px-3 py-2 text-sm has-[:checked]:border-gilt/70 has-[:checked]:bg-gilt/10 has-[:disabled]:cursor-default has-[:disabled]:text-muted-foreground"
              >
                <input
                  type="radio"
                  name="method"
                  checked={method === option}
                  disabled={frequency === 'monthly' && option !== 'card'}
                  onChange={() => selectMethod(option)}
                  className="accent-gilt"
                />
                <span>{methodLabels[option]}</span>
                {option !== 'card' && frequency === 'monthly' ? (
                  <span className="ml-auto text-xs">One time</span>
                ) : null}
              </label>
            ))}
            {method === 'card' ? (
              <p className="text-sm text-muted-foreground">
                Apple Pay and Google Pay appear in Stripe checkout when available on your device.
              </p>
            ) : (
              <p className="text-sm text-muted-foreground">
                You may need to authorize the payment in your wallet.
              </p>
            )}
            {frequency === 'monthly' && methods.length > 1 ? (
              <p className="text-sm text-muted-foreground">
                Select One time to use the other payment methods.
              </p>
            ) : null}
          </fieldset>
          <Button type="submit" disabled={!ready || !validAmount} className="min-h-12 w-full">
            {validAmount
              ? `Continue with ${formatAmount(amountCents)} ${currency}${frequency === 'monthly' ? ' monthly' : ''}`
              : 'Continue to checkout'}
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

import { Card, CardContent, CardHeader } from '@rsmm/ui';
import type { Metadata } from 'next';
import { annualHostingGoalCents, fundingSnapshot, hostingBudget, usd } from '../../lib/funding';
import { stripeSupportConfig, supportAmounts } from '../../lib/support';
import { FundingMeter } from '../components/funding-meter';
import { StripeSupportCheckout } from './stripe-checkout';

export const metadata: Metadata = {
  title: 'Support · Ravenswatch Mod Manager',
  description: 'Help cover hosting and domain costs for Ravenswatch Mod Manager.',
  alternates: { canonical: '/support' },
};

export default function SupportPage() {
  const { hostingMonthly, domainAnnual, storageElectricityMonthly, updated } = hostingBudget;
  const annualGoal = annualHostingGoalCents / 100;
  const snapshot = fundingSnapshot();
  const checkout = stripeSupportConfig();
  const cnyLabel = checkout?.cnyAmount
    ? new Intl.NumberFormat('en', { style: 'currency', currency: 'CNY' }).format(
        checkout.cnyAmount / 100,
      )
    : null;

  return (
    <main className="container mx-auto max-w-6xl px-5 py-10 sm:py-14">
      <header className="mb-6 max-w-2xl space-y-2 sm:mb-8">
        <h1 className="font-fraktur text-3xl font-semibold sm:text-4xl">Help keep RSMM online</h1>
        <p className="text-muted-foreground">
          Voluntary contributions cover the running costs of the website and mod registry.
        </p>
      </header>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <Card className="grimoire-card min-w-0">
          <CardHeader>
            <h2 className="font-fraktur text-2xl">Annual hosting goal</h2>
          </CardHeader>
          <CardContent className="space-y-6">
            <section
              aria-label="Funding progress"
              className="space-y-3 rounded-md border border-border bg-background/60 p-4 sm:p-5"
            >
              <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
                <div>
                  <p className="text-sm text-muted-foreground">
                    {snapshot?.demo
                      ? 'Demo funding'
                      : snapshot
                        ? 'Net support received'
                        : 'Annual target'}
                  </p>
                  <p className="font-fraktur text-3xl tabular-nums">
                    {usd.format(snapshot ? snapshot.receivedCents / 100 : annualGoal)}
                  </p>
                </div>
                {snapshot ? (
                  <p className="pb-1 text-sm text-muted-foreground">
                    of {usd.format(annualGoal)} USD
                  </p>
                ) : null}
              </div>
              <FundingMeter snapshot={snapshot} />
              <p className="text-xs text-muted-foreground">
                {snapshot ? (
                  <>
                    {snapshot.asOf.slice(0, 4)} contributions through{' '}
                    <time dateTime={snapshot.asOf}>{snapshot.asOf}</time>
                  </>
                ) : (
                  'The first funding update is pending.'
                )}
              </p>
            </section>
            <section aria-labelledby="hosting-breakdown">
              <h3 id="hosting-breakdown" className="text-base font-semibold">
                What it costs to run RSMM
              </h3>
              <dl className="mt-3 divide-y divide-border text-sm">
                <div className="flex justify-between gap-4 py-2">
                  <dt>Website and API hosting</dt>
                  <dd className="text-right">{usd.format(hostingMonthly)} / month</dd>
                </div>
                <div className="flex justify-between gap-4 py-2">
                  <dt>Domain registration</dt>
                  <dd className="text-right">{usd.format(domainAnnual)} / year</dd>
                </div>
                <div className="flex justify-between gap-4 py-2">
                  <dt>File storage electricity</dt>
                  <dd className="text-right">
                    About {usd.format(storageElectricityMonthly)} / month
                  </dd>
                </div>
                <div className="flex justify-between gap-4 py-2 font-semibold">
                  <dt>Estimated total (USD)</dt>
                  <dd className="text-right">{usd.format(annualGoal / 12)} / month</dd>
                </div>
              </dl>
              <p className="mt-3 text-xs text-muted-foreground">
                Budget updated <time dateTime={updated}>{updated}</time>
              </p>
            </section>
          </CardContent>
        </Card>

        <Card className="grimoire-card min-w-0">
          <CardHeader>
            <h2 className="font-fraktur text-2xl">Make a contribution</h2>
            <p className="text-sm text-muted-foreground">
              Start at US${hostingBudget.suggestedMonthly}. RSMM is free for everyone.
            </p>
          </CardHeader>
          <CardContent className="space-y-4">
            {checkout ? (
              <>
                <StripeSupportCheckout
                  publishableKey={checkout.publishableKey}
                  amounts={supportAmounts}
                  cnyLabel={cnyLabel}
                  testMode={checkout.testMode}
                />
                {checkout.billingPortalUrl ? (
                  <a
                    href={checkout.billingPortalUrl}
                    className="inline-block text-sm text-muted-foreground underline underline-offset-2"
                  >
                    Manage monthly support
                  </a>
                ) : null}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Checkout will open once the funding account is verified.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  );
}

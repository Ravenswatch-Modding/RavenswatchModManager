import { Card, CardContent, CardHeader } from '@rsmm/ui';
import { ChevronDown } from 'lucide-react';
import type { Metadata } from 'next';
import { connection } from 'next/server';
import { annualHostingGoalCents, fundingSnapshot, hostingBudget, usd } from '../../lib/funding';
import { stripeSupportConfig } from '../../lib/support';
import { FundingMeter } from '../components/funding-meter';
import { StripeSupportCheckout } from './stripe-checkout';

export const metadata: Metadata = {
  title: 'Support · Ravenswatch Mod Manager',
  description: 'Help cover hosting and domain costs for Ravenswatch Mod Manager.',
  alternates: { canonical: '/support' },
};

export default async function SupportPage() {
  const { hostingMonthly, domainAnnual, storageElectricityMonthly, updated } = hostingBudget;
  const annualGoal = annualHostingGoalCents / 100;
  // Read the Stripe settings per request, not at build: the Deploy workflow
  // builds with `vercel pull`, which gives Sensitive variables as placeholders,
  // so a prerendered page always showed checkout as unavailable.
  await connection();
  const snapshot = await fundingSnapshot();
  const checkout = stripeSupportConfig();
  return (
    <main className="mx-auto max-w-2xl px-5 py-10 sm:px-6 sm:py-14 lg:max-w-6xl">
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-12">
        <div className="space-y-6">
          <header className="space-y-4">
            <h1 className="font-display text-3xl text-parchment sm:text-4xl">
              Help keep RSMM online
            </h1>
            <div className="user-prose max-w-[65ch]">
              <p>
                I started Ravenswatch Mod Manager to make it easier for players to find, install,
                and share mods. RSMM is free for everyone. Voluntary contributions help cover the
                running costs of the website and mod registry.
              </p>
              <p>
                If you’ve found a mod you enjoy or shared one of your own here, a contribution of
                any size helps keep the registry available. Thank you for being part of this
                community.
              </p>
              <p className="font-serif-italic">Ovilli, creator of RSMM</p>
            </div>
          </header>

          <section aria-label="Funding progress" className="space-y-3">
            <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
              <div>
                <p className="text-sm text-muted-foreground">
                  {snapshot ? 'Net support received' : 'Annual target'}
                </p>
                <p className="text-4xl font-bold tracking-tight tabular-nums">
                  {usd.format(snapshot ? snapshot.receivedCents / 100 : annualGoal)}
                </p>
              </div>
              {snapshot ? (
                <p className="pb-1 text-sm text-muted-foreground">
                  {usd.format(annualGoal)} USD annual goal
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
          <details className="group border-t border-border">
            <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 rounded-sm py-3 text-base font-semibold hover:text-gilt focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gilt [&::-webkit-details-marker]:hidden">
              Cost breakdown
              <span className="ml-auto text-right text-sm font-normal text-muted-foreground">
                {usd.format(annualGoal / 12)} / month
              </span>
              <ChevronDown className="h-4 w-4 shrink-0 group-open:rotate-180" aria-hidden />
            </summary>
            <dl className="divide-y divide-border text-sm">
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
            </dl>
            <p className="py-3 text-xs text-muted-foreground">
              Budget updated <time dateTime={updated}>{updated}</time>
            </p>
          </details>
        </div>

        <Card className="shadow-none lg:sticky lg:top-24">
          <CardHeader>
            <h2 className="font-display text-2xl text-parchment">Make a contribution</h2>
          </CardHeader>
          <CardContent className="space-y-4">
            {checkout ? (
              <>
                <StripeSupportCheckout
                  publishableKey={checkout.publishableKey}
                  cnyAmount={checkout.cnyAmount}
                  paypalEnabled={checkout.paypalEnabled}
                  monthlyEnabled={checkout.billingPortalUrl !== null}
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

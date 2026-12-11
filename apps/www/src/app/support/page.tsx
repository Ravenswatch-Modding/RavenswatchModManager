import type { Metadata } from 'next';
import { hostingBudget, usd } from '../../lib/funding';

export const metadata: Metadata = {
  title: 'Support · Ravenswatch Mod Manager',
  description: 'What it costs to run Ravenswatch Mod Manager.',
  alternates: { canonical: '/support' },
};

export default function SupportPage() {
  const { hostingMonthly, domainAnnual, storageElectricityMonthly, updated } = hostingBudget;
  return (
    <main className="mx-auto max-w-2xl space-y-6 px-5 py-10 sm:px-6 sm:py-14">
      <header className="space-y-4">
        <h1 className="font-display text-3xl text-parchment sm:text-4xl">Running costs</h1>
        <p className="text-muted-foreground">
          RSMM is free for everyone and isn&apos;t taking contributions right now.
        </p>
      </header>
      <dl className="divide-y divide-border border-y border-border text-sm">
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
          <dd className="text-right">About {usd.format(storageElectricityMonthly)} / month</dd>
        </div>
      </dl>
      <p className="text-xs text-muted-foreground">
        Budget updated <time dateTime={updated}>{updated}</time>
      </p>
    </main>
  );
}

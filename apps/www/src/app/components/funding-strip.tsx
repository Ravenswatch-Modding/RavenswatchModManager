import Link from 'next/link';
import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import { FundingMeter } from './funding-meter';

export function FundingStrip({ snapshot }: { snapshot: FundingSnapshot | null }) {
  const goal = usd.format(annualHostingGoalCents / 100);
  return (
    <aside
      className="funding-strip w-full bg-primary text-primary-foreground"
      aria-label="Support RSMM"
    >
      <Link
        href="/support"
        className="grid min-h-9 w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 px-4 py-1.5 text-xs hover:brightness-110 sm:grid-cols-[auto_minmax(0,1fr)_auto] sm:text-sm"
      >
        <span className="col-start-1 row-start-1 font-semibold">Support RSMM hosting</span>
        <span className="col-span-2 col-start-1 row-start-2 min-w-0 sm:col-span-1 sm:col-start-2 sm:row-start-1">
          <FundingMeter snapshot={snapshot} />
        </span>
        <span className="col-start-2 row-start-1 text-right tabular-nums sm:col-start-3">
          {snapshot
            ? `${usd.format(snapshot.receivedCents / 100)} of ${goal}`
            : `${goal} annual goal`}
        </span>
      </Link>
    </aside>
  );
}

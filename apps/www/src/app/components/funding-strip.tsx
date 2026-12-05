import Link from 'next/link';
import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import { FundingMeter } from './funding-meter';

export function FundingStrip({ snapshot }: { snapshot: FundingSnapshot | null }) {
  const goal = usd.format(annualHostingGoalCents / 100);
  return (
    <aside className="border-b border-border bg-background" aria-label="Support RSMM">
      <Link
        href="/support"
        className="mx-auto flex min-h-9 flex-wrap items-center justify-center gap-x-3 gap-y-1 px-4 py-1.5 text-center text-xs text-muted-foreground hover:text-foreground sm:text-sm"
      >
        <span className="font-semibold text-foreground">
          {snapshot?.demo ? 'Demo hosting progress' : 'Support RSMM hosting'}
        </span>
        {snapshot ? (
          <>
            <span className="w-16 sm:w-24">
              <FundingMeter snapshot={snapshot} />
            </span>
            <span className="tabular-nums">
              {usd.format(snapshot.receivedCents / 100)} of {goal}
            </span>
          </>
        ) : (
          <span>{goal} annual goal</span>
        )}
      </Link>
    </aside>
  );
}

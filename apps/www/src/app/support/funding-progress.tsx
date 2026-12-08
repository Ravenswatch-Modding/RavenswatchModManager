import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import { FundingMeter } from '../components/funding-meter';

export function FundingProgress({ snapshot }: { snapshot: FundingSnapshot | null }) {
  const annualGoal = annualHostingGoalCents / 100;
  return (
    <section aria-label="Funding progress" className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <div aria-live="polite" aria-atomic="true">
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
  );
}

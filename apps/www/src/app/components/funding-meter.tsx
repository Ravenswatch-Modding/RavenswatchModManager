import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import './funding-meter.css';

export function FundingMeter({ snapshot }: { snapshot: FundingSnapshot | null }) {
  if (!snapshot) return <div className="funding-meter" aria-hidden="true" />;

  return (
    <progress
      className="funding-meter"
      aria-label="Annual hosting funding progress"
      aria-valuetext={`${usd.format(snapshot.receivedCents / 100)} of ${usd.format(annualHostingGoalCents / 100)}`}
      max={annualHostingGoalCents}
      value={Math.min(snapshot.receivedCents, annualHostingGoalCents)}
    />
  );
}

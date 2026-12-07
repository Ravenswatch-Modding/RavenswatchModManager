'use client';

import { type ReactNode, createContext, useContext, useEffect, useState } from 'react';
import {
  type FundingSnapshot,
  annualHostingGoalCents,
  parseSnapshot,
  usd,
} from '../../lib/funding';
import { FundingMeter } from '../components/funding-meter';

const refreshDelays = [2_000, 5_000, 10_000, 20_000];
const FundingProgressContext = createContext<{
  snapshot: FundingSnapshot | null;
  refresh: () => void;
}>({ snapshot: null, refresh: () => {} });

export function useFundingProgress() {
  return useContext(FundingProgressContext);
}

export function FundingProgressProvider({
  initialSnapshot,
  children,
}: {
  initialSnapshot: FundingSnapshot | null;
  children: ReactNode;
}) {
  const [snapshot, setSnapshot] = useState(initialSnapshot);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get('refresh') === '1') setRefreshing(true);
  }, []);

  useEffect(() => {
    if (!refreshing) return;
    const controller = new AbortController();
    let attempt = 0;
    let timer: ReturnType<typeof setTimeout>;

    function schedule() {
      const delay = refreshDelays[attempt++];
      if (delay === undefined) {
        setRefreshing(false);
        return;
      }
      timer = setTimeout(async () => {
        try {
          const response = await fetch('/support/progress?refresh=1', {
            signal: controller.signal,
          });
          const next = response.ok ? parseSnapshot(await response.json()) : null;
          if (controller.signal.aborted) return;
          if (next && next.receivedCents !== initialSnapshot?.receivedCents) {
            setSnapshot(next);
            setRefreshing(false);
            return;
          }
        } catch {
          // Keep the last published total and retry within this checkout's budget.
        }
        if (!controller.signal.aborted) schedule();
      }, delay);
    }

    schedule();
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [initialSnapshot, refreshing]);

  return (
    <FundingProgressContext.Provider value={{ snapshot, refresh: () => setRefreshing(true) }}>
      {children}
    </FundingProgressContext.Provider>
  );
}

export function FundingProgress() {
  const { snapshot } = useFundingProgress();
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

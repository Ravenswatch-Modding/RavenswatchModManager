'use client';

import { X } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import { FundingMeter } from './funding-meter';

const dismissalKey = 'rsmm-funding-strip-dismissed';
const dismissalDurationMs = 7 * 24 * 60 * 60 * 1000;

export function FundingStrip({ snapshot }: { snapshot: FundingSnapshot | null }) {
  const [dismissedUntil, setDismissedUntil] = useState<number | null>(null);

  useEffect(() => {
    function syncDismissal() {
      let expiresAt = 0;
      try {
        const stored = localStorage.getItem(dismissalKey);
        const now = Date.now();
        const maxExpiry = now + dismissalDurationMs;
        if (stored === 'true') {
          expiresAt = maxExpiry;
          localStorage.setItem(dismissalKey, String(expiresAt));
        } else {
          const expiry = Number(stored);
          if (expiry > now && expiry <= maxExpiry) expiresAt = expiry;
        }
      } catch {
        // Storage can be unavailable in some browsers.
      }
      setDismissedUntil(expiresAt);
    }

    function handleStorage(event: StorageEvent) {
      if (event.key === dismissalKey || event.key === null) syncDismissal();
    }

    syncDismissal();
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  useEffect(() => {
    if (!dismissedUntil) return;
    const timer = window.setTimeout(() => setDismissedUntil(0), dismissedUntil - Date.now());
    return () => window.clearTimeout(timer);
  }, [dismissedUntil]);

  function dismiss() {
    const expiresAt = Date.now() + dismissalDurationMs;
    setDismissedUntil(expiresAt);
    try {
      localStorage.setItem(dismissalKey, String(expiresAt));
    } catch {
      // The banner can still be dismissed when browser storage is unavailable.
    }
  }

  if (dismissedUntil !== 0) return null;
  const goal = usd.format(annualHostingGoalCents / 100);
  return (
    <aside className="funding-strip bg-oxblood text-parchment" aria-label="Support RSMM">
      <div className="container mx-auto flex items-stretch px-6">
        <Link
          href="/support"
          className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-2 gap-y-1 rounded-l-lg py-2 pl-3 pr-2 text-xs hover:text-gilt sm:grid-cols-[auto_minmax(0,1fr)_auto] sm:gap-x-4 sm:pl-4 sm:text-sm"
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
        <button
          type="button"
          aria-label="Dismiss support banner for 7 days"
          onClick={dismiss}
          className="grid min-h-11 w-11 shrink-0 place-items-center rounded-r-lg hover:bg-parchment/10"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>
    </aside>
  );
}

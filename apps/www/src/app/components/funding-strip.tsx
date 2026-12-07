'use client';

import { X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { type FundingSnapshot, annualHostingGoalCents, usd } from '../../lib/funding';
import { FundingMeter } from './funding-meter';

const dismissalKey = 'rsmm-funding-strip-dismissed';
const dismissalDurationMs = 7 * 24 * 60 * 60 * 1000;
const supporterKey = 'rsmm-supporter-until';
const supporterDurationMs = 365 * 24 * 60 * 60 * 1000;

/** Remember a completed contribution so the banner stops asking for a year. */
export function markSupporter() {
  try {
    localStorage.setItem(supporterKey, String(Date.now() + supporterDurationMs));
  } catch {
    // Storage can be unavailable in some browsers.
  }
}

/** Renders nothing; marks this browser as a supporter once mounted. */
export function MarkSupporter() {
  useEffect(markSupporter, []);
  return null;
}

/**
 * Loads its total in the browser from /support/progress, so the root layout
 * never waits on the API and pages keep their own caching.
 */
export function FundingStrip() {
  const [dismissedUntil, setDismissedUntil] = useState<number | null>(null);
  const [snapshot, setSnapshot] = useState<FundingSnapshot | null | undefined>(undefined);

  useEffect(() => {
    if (dismissedUntil !== 0) return;
    const controller = new AbortController();
    fetch('/support/progress', { signal: controller.signal })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: FundingSnapshot | null) => setSnapshot(data))
      .catch(() => {
        if (!controller.signal.aborted) setSnapshot(null);
      });
    return () => controller.abort();
  }, [dismissedUntil]);

  useEffect(() => {
    function syncDismissal() {
      let expiresAt = 0;
      try {
        const now = Date.now();
        const supporterUntil = Number(localStorage.getItem(supporterKey));
        if (supporterUntil > now && supporterUntil <= now + supporterDurationMs) {
          setDismissedUntil(supporterUntil);
          return;
        }
        const stored = localStorage.getItem(dismissalKey);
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
      if (event.key === dismissalKey || event.key === supporterKey || event.key === null)
        syncDismissal();
    }

    syncDismissal();
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  useEffect(() => {
    // setTimeout overflows past ~24.8 days and would fire at once; the yearlong supporter mark waits for a reload.
    if (!dismissedUntil || dismissedUntil - Date.now() > 2 ** 31 - 1) return;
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

  if (dismissedUntil !== 0 || snapshot === undefined) return null;
  const goal = usd.format(annualHostingGoalCents / 100);
  return (
    <aside className="funding-strip bg-oxblood text-parchment" aria-label="Support RSMM">
      <div className="container mx-auto flex items-stretch px-6">
        <a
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
        </a>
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

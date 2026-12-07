import { useQuery } from '@tanstack/react-query';
import { ChevronDown } from 'lucide-react';
import { useState } from 'react';
import { useT } from '../lib/i18n-react';
import { SUPPORT_URL, SupportLink, isSupporter, markSupporter } from './support-link';

async function loadProgress(signal: AbortSignal) {
  const endpoint =
    (import.meta.env.DEV && import.meta.env.VITE_SUPPORT_PROGRESS_URL) || `${SUPPORT_URL}/progress`;
  const response = await fetch(endpoint, { credentials: 'omit', signal });
  if (!response.ok) return null;
  const data: unknown = await response.json();
  if (
    !data ||
    typeof data !== 'object' ||
    !('receivedCents' in data) ||
    typeof data.receivedCents !== 'number' ||
    !Number.isSafeInteger(data.receivedCents) ||
    data.receivedCents < 0 ||
    !('goalCents' in data) ||
    typeof data.goalCents !== 'number' ||
    !Number.isSafeInteger(data.goalCents) ||
    data.goalCents <= 0
  ) {
    return null;
  }
  return { receivedCents: data.receivedCents, goalCents: data.goalCents };
}

export function SupportProgress() {
  const t = useT();
  const [hidden, setHidden] = useState(isSupporter);
  const { data } = useQuery({
    queryKey: ['support-progress'],
    queryFn: ({ signal }) => loadProgress(signal),
    staleTime: 30 * 60 * 1000,
    retry: false,
    enabled: !hidden,
  });
  if (hidden || !data) return null;

  const usd = new Intl.NumberFormat(t.tag, { style: 'currency', currency: 'USD' });
  const amount = `${usd.format(data.receivedCents / 100)} / ${usd.format(data.goalCents / 100)}`;
  return (
    <div className="sidebar-section shrink-0 pb-app-sm">
      <details className="grimoire-card group">
        <summary className="cursor-pointer list-none rounded-md px-3 py-2 hover:text-gilt [&::-webkit-details-marker]:hidden">
          <span className="flex items-center justify-between gap-2 text-sm font-semibold">
            {t('pls help pay for servers 😭')}
            <ChevronDown className="h-4 w-4 shrink-0 group-open:rotate-180" aria-hidden />
          </span>
          <span className="mt-1 flex items-center gap-2">
            <progress
              aria-hidden
              className="h-1.5 min-w-0 flex-1 appearance-none overflow-hidden rounded-full bg-muted [&::-moz-progress-bar]:bg-gilt [&::-webkit-progress-bar]:bg-muted [&::-webkit-progress-value]:bg-gilt"
              value={Math.min(data.receivedCents, data.goalCents)}
              max={data.goalCents}
            />
            <span className="text-right text-xs tabular-nums text-smoke">{amount}</span>
          </span>
        </summary>
        <div className="grid gap-1 px-3 pb-2 pt-1">
          <SupportLink />
          <button
            type="button"
            className="rounded-md px-3 py-1.5 text-xs text-smoke hover:text-gilt"
            onClick={() => {
              markSupporter();
              setHidden(true);
            }}
          >
            {t('I already contributed')}
          </button>
        </div>
      </details>
    </div>
  );
}

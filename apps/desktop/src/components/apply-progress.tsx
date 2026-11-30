import { LoaderCircle } from 'lucide-react';
import { useSyncExternalStore } from 'react';
import { getApplyProgress, subscribeApplyProgress } from '../lib/apply-progress';
import { useT } from '../lib/i18n-react';
import './notification-surface.css';

/** Visible for both Launch Modded and the explicit Apply mods command. */
export function ApplyProgressToast() {
  const progress = useSyncExternalStore(subscribeApplyProgress, getApplyProgress, getApplyProgress);
  const t = useT();
  if (!progress) return null;
  const labels = {
    preparing: t('Preparing mods…'),
    building: t('Building mod assets…'),
    restoring: t('Restoring files…'),
    installing: t('Preparing files…'),
    finalizing: t('Finishing apply…'),
  };
  const label = labels[progress.phase];
  const total = progress.total;
  const percent = total && total > 0 ? Math.floor((progress.completed / total) * 100) : undefined;
  const count =
    total && total > 0
      ? t('{completed} of {total} files', { completed: progress.completed, total })
      : undefined;
  return (
    <div className="apply-progress-toast toast-card notification-surface grimoire-card grimoire-card--raised p-4">
      <div className="flex items-center gap-3">
        <LoaderCircle
          className="apply-progress-spinner h-5 w-5 shrink-0 text-parchment"
          aria-hidden
        />
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-3">
            <output className="min-w-0 font-medium leading-5 text-parchment">{label}</output>
            {count ? (
              <span className="shrink-0 text-sm tabular-nums text-smoke">{count}</span>
            ) : null}
          </div>
          <div
            role="progressbar"
            aria-label={label}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={percent}
            aria-valuetext={count}
            className="apply-progress-track mt-2"
            data-indeterminate={percent === undefined}
          >
            <div
              className="apply-progress-fill"
              style={{ width: percent === undefined ? '30%' : `${percent}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

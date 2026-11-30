import { useSyncExternalStore } from 'react';
import { getApplyProgress, subscribeApplyProgress } from '../lib/apply-progress';
import { useT } from '../lib/i18n-react';

/** Visible for both Launch Modded and the explicit Apply mods command. */
export function ApplyProgressBanner() {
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
    <div className="apply-progress shrink-0 px-app py-3">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="font-semibold text-parchment">{t('Applying mods')}</span>
        <div className="flex flex-wrap gap-x-3 text-sm text-smoke">
          <output>{label}</output>
          {count ? <span className="tabular-nums">{count}</span> : null}
        </div>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={count}
        className="apply-progress-track"
        data-indeterminate={percent === undefined}
      >
        <div
          className="apply-progress-fill"
          style={{ width: percent === undefined ? '30%' : `${percent}%` }}
        />
      </div>
    </div>
  );
}

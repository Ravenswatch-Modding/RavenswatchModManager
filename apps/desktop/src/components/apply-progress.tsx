import { ChevronDown, CircleAlert, CircleCheck, LoaderCircle, X } from 'lucide-react';
import { useEffect, useState, useSyncExternalStore } from 'react';
import {
  type ApplyOutcome,
  dismissApplyOutcome,
  getApplyOutcome,
  getApplyProgress,
  subscribeApplyProgress,
} from '../lib/apply-progress';
import { useT } from '../lib/i18n-react';
import './notification-surface.css';

/** Visible for both Launch Modded and the explicit Apply mods command. */
export function ApplyProgressToast() {
  const progress = useSyncExternalStore(subscribeApplyProgress, getApplyProgress, getApplyProgress);
  const outcome = useSyncExternalStore(subscribeApplyProgress, getApplyOutcome, getApplyOutcome);
  const t = useT();
  if (!progress) return outcome ? <ApplyOutcomeToast outcome={outcome} /> : null;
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

/** A success closes itself unless its details are open. */
const SUCCESS_LIFETIME_MS = 8000;

/**
 * How the last apply ended. A failure stays until dismissed, because it
 * carries the reason a launch did not happen. A success closes itself after a
 * few seconds unless its details are open. Both keep the full output one click
 * away.
 */
function ApplyOutcomeToast({ outcome }: { outcome: ApplyOutcome }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!outcome.ok || open) return;
    const timer = setTimeout(dismissApplyOutcome, SUCCESS_LIFETIME_MS);
    return () => clearTimeout(timer);
  }, [outcome, open]);
  const Icon = outcome.ok ? CircleCheck : CircleAlert;
  return (
    <div
      role={outcome.ok ? 'status' : 'alert'}
      className="apply-progress-toast toast-card notification-surface grimoire-card grimoire-card--raised pointer-events-auto p-4"
    >
      <div className="flex items-start gap-3">
        <Icon
          className={`h-5 w-5 shrink-0 ${outcome.ok ? 'text-gilt' : 'text-danger'}`}
          aria-hidden
        />
        <div className="min-w-0 flex-1">
          <p className="font-medium leading-5 text-parchment">
            {outcome.ok ? t('Mods applied') : t('Apply failed')}
          </p>
          {outcome.summary ? (
            <p className="font-data mt-1 whitespace-pre-wrap break-words text-sm text-smoke">
              {outcome.summary}
            </p>
          ) : null}
          {outcome.details ? (
            <>
              <button
                type="button"
                aria-expanded={open}
                onClick={() => setOpen((v) => !v)}
                className="mt-2 flex items-center gap-1 text-sm text-ash transition-colors duration-150 hover:text-parchment"
              >
                <ChevronDown
                  className={`h-4 w-4 transition-transform duration-150 ${open ? 'rotate-180' : ''}`}
                  aria-hidden
                />
                {open ? t('Hide details') : t('Show details')}
              </button>
              {open ? (
                <pre className="font-data mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words rounded bg-pitch/50 p-2 text-xs text-smoke">
                  {outcome.details}
                </pre>
              ) : null}
            </>
          ) : null}
        </div>
        <button
          type="button"
          onClick={dismissApplyOutcome}
          aria-label={t('Dismiss')}
          className="shrink-0 text-ash transition-colors duration-150 hover:text-parchment"
        >
          <X className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}

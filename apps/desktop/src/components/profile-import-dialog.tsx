import { Dialog } from '@rsmm/ui';
import { useQueryClient } from '@tanstack/react-query';
import { Loader2, Upload } from 'lucide-react';
import { useId, useMemo, useRef, useState } from 'react';
import { useT } from '../lib/i18n-react';
import { type ImportFailure, importProfileWithMods, useProfileImport } from '../lib/profile-import';
import type { InstallProgress } from '../lib/profile-mods';
import { type SharedProfile, readProfileCode } from '../store';
import { Button } from './chrome';
import { useToast } from './toast';

/**
 * Paste a share code, see what is in it, then import it.
 *
 * The mods are listed before anything is downloaded: a code comes from another
 * person, and a mod can carry scripts. Mounted once at the app root; see
 * `useProfileImport`. Closing it does not stop a running import, which reports
 * back through a toast, or by reopening the dialog when mods are missing.
 */
export function ProfileImportDialog() {
  const t = useT();
  const toast = useToast();
  const queryClient = useQueryClient();
  const open = useProfileImport((s) => s.open);
  const setOpen = useProfileImport((s) => s.setOpen);
  const [code, setCode] = useState('');
  const [progress, setProgress] = useState<InstallProgress | null>(null);
  const [failed, setFailed] = useState<ImportFailure[]>([]);
  /** Set once a profile was added without some of its mods. */
  const [partial, setPartial] = useState<string | null>(null);
  const running = useRef(false);
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const titleId = useId();
  const fieldId = useId();
  const errorId = useId();

  const shared = useMemo(() => (code.trim() ? readProfileCode(code) : null), [code]);
  const invalid = code.trim() !== '' && shared === null;

  const reset = () => {
    setCode('');
    setFailed([]);
    setPartial(null);
  };

  const close = () => {
    setOpen(false);
    if (!running.current) reset();
  };

  const run = async (profile: SharedProfile) => {
    if (running.current) return;
    running.current = true;
    setFailed([]);
    setProgress({ value: 0, max: profile.loadOrder.length, slug: null });
    try {
      const result = await importProfileWithMods(code, queryClient, setProgress);
      if (result?.failed.length) {
        setFailed(result.failed);
        if (result.profileId) setPartial(result.name);
        setOpen(true);
        return;
      }
      if (result?.profileId) {
        toast.push(
          t.n(
            result.installed,
            'Created profile "{name}" with {n} mod',
            'Created profile "{name}" with {n} mods',
            { name: result.name },
          ),
          'success',
        );
      }
      setOpen(false);
      reset();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      running.current = false;
      setProgress(null);
    }
  };

  if (!open) return null;

  return (
    <Dialog
      overlay
      onDismiss={close}
      initialFocusRef={fieldRef}
      aria-labelledby={titleId}
      className="fixed inset-0 z-[70] flex items-center justify-center p-4 animate-fade-in"
    >
      <div className="absolute inset-0 bg-pitch/80" onClick={close} />
      <div className="grimoire-card grimoire-card--raised relative max-h-[calc(100dvh-2rem)] w-[min(480px,92vw)] overflow-y-auto p-5">
        <h3 id={titleId} className="font-fraktur text-xl text-parchment">
          {t('Import profile')}
        </h3>
        {partial === null ? (
          <>
            <label htmlFor={fieldId} className="mt-2 block text-smoke">
              {t('Paste a profile share code to get the same mods in a new profile.')}
            </label>
            <textarea
              id={fieldId}
              ref={fieldRef}
              value={code}
              onChange={(event) => {
                setCode(event.target.value);
                setFailed([]);
              }}
              readOnly={progress !== null}
              aria-invalid={invalid}
              aria-describedby={invalid ? errorId : undefined}
              spellCheck={false}
              className="field-grim mt-3 h-24 w-full resize-none break-all p-3 font-mono text-xs"
            />
          </>
        ) : null}
        <div aria-live="polite">
          {invalid ? (
            <p id={errorId} className="mt-2 text-danger">
              {t('That is not a profile share code. Copy the whole code and try again.')}
            </p>
          ) : null}
          {failed.length > 0 ? (
            <p className="mt-3 text-danger">
              {partial === null
                ? t('None of the mods could be downloaded, so no profile was added.')
                : t('“{name}” was added without these mods, which could not be downloaded:', {
                    name: partial,
                  })}
            </p>
          ) : null}
        </div>
        {failed.length > 0 ? (
          <ul className="mt-2 max-h-60 space-y-2 overflow-y-auto">
            {failed.map(({ id, error }) => (
              <li key={id} className="break-words">
                <span className="text-parchment">{id}</span>
                <span className="block text-sm text-ash">{error}</span>
              </li>
            ))}
          </ul>
        ) : shared ? (
          <>
            <p className="mt-3 text-parchment">
              {t.n(
                shared.loadOrder.length,
                '“{name}” has {n} mod. The latest version will be downloaded.',
                '“{name}” has {n} mods. The latest version of each will be downloaded.',
                { name: shared.name },
              )}
            </p>
            <ul className="mt-2 max-h-48 overflow-y-auto text-smoke">
              {shared.loadOrder.map((id) => (
                <li key={id} className="flex justify-between gap-3 py-0.5">
                  <span className="min-w-0 break-words">{id}</span>
                  {shared.disabled.has(id) ? (
                    <span className="shrink-0 text-sm text-ash">{t('Disabled')}</span>
                  ) : null}
                </li>
              ))}
            </ul>
          </>
        ) : null}
        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" size="sm" onClick={close}>
            {partial === null && progress === null ? t('Cancel') : t('Close')}
          </Button>
          {partial === null ? (
            <Button
              type="button"
              size="sm"
              variant="primary"
              disabled={shared === null || progress !== null}
              aria-busy={progress !== null}
              onClick={() => shared && void run(shared)}
            >
              {progress ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              ) : (
                <Upload className="h-4 w-4" aria-hidden />
              )}
              {progress
                ? t('Installing {done}/{total}…', { done: progress.value, total: progress.max })
                : t('Import')}
            </Button>
          ) : null}
        </div>
      </div>
    </Dialog>
  );
}

import { Dialog } from '@rsmm/ui';
import { Activity, ShieldAlert } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { PRIVACY_REVISION, privacyChoice, recordPrivacyChoice } from '../lib/first-run';
import { msg } from '../lib/i18n';
import { useT } from '../lib/i18n-react';
import { pingInstall } from '../lib/telemetry';
import { useApp } from '../store';
import { Button } from './chrome';

const POLICY_URL = 'https://rsmm.me/privacy';

/** The two reporting choices. Settings → Privacy shows the same text, so a
 * user reads one description of each report wherever they meet it. */
export const REPORT_CHOICES = {
  crashReports: {
    label: msg('Send crash reports'),
    detail: msg(
      'When the app hits an unexpected error, send the error type, message, stack trace, RSMM version and OS to the RSMM API so it can be fixed. A stack trace can contain file paths from your computer, which may include your user name. No mod list and no account details. With this off, crashes go to your local launcher log only.',
    ),
    Icon: ShieldAlert,
  },
  usageReports: {
    label: msg('Send usage stats'),
    detail: msg(
      'Once a day, send a random install id, the RSMM version and OS so we know how many people use the manager. After a modded game session, send how long each mod’s scripts ran, with the mod ids, so slow mods can be found. Never linked to your account and no file paths.',
    ),
    Icon: Activity,
  },
} as const;

async function openExternal(url: string): Promise<void> {
  try {
    const { openUrl } = await import('@tauri-apps/plugin-opener');
    await openUrl(url);
  } catch {
    window.open(url, '_blank', 'noreferrer,noopener');
  }
}

/**
 * Asks, once, whether this install may send crash reports and usage stats.
 *
 * Both boxes start unticked and one button saves whatever is ticked, so
 * sending nothing takes the same single click as agreeing. Until this is
 * answered no report leaves the machine (see `reportingAllowed`).
 */
export function PrivacyConsentDialog({ onAnswered }: { onAnswered?: () => void }) {
  const [open, setOpen] = useState(false);

  // biome-ignore lint/correctness/useExhaustiveDependencies: mount-only — the answer is read from storage, and re-running on a new onAnswered identity would reopen a dialog the user just closed
  useEffect(() => {
    if (privacyChoice() !== PRIVACY_REVISION) setOpen(true);
    else onAnswered?.();
  }, []);

  if (!open) return null;

  const save = (choice: { crashReports: boolean; usageReports: boolean }) => {
    useApp.getState().updateSettings(choice);
    recordPrivacyChoice(PRIVACY_REVISION);
    setOpen(false);
    if (choice.usageReports) void pingInstall();
    onAnswered?.();
  };

  return <PrivacyConsentCard onSave={save} />;
}

/** No `onClose`: the question has to be answered, so Escape does nothing. */
function PrivacyConsentCard({
  onSave,
}: {
  onSave: (choice: { crashReports: boolean; usageReports: boolean }) => void;
}) {
  const t = useT();
  const cardRef = useRef<HTMLDivElement>(null);
  const [choice, setChoice] = useState({ crashReports: false, usageReports: false });

  return createPortal(
    <Dialog
      overlay
      initialFocusRef={cardRef}
      aria-labelledby="privacy-consent-title"
      className="fixed inset-0 z-[85] flex items-center justify-center p-4 animate-fade-in"
    >
      <div className="absolute inset-0 bg-pitch/80" />
      <div
        ref={cardRef}
        tabIndex={-1}
        className="grimoire-card grimoire-card--raised relative flex max-h-[88vh] w-[min(620px,94vw)] flex-col p-6 focus:outline-none"
      >
        <header>
          <h2 id="privacy-consent-title" className="font-fraktur text-2xl text-parchment">
            {t('Help improve RSMM?')}
          </h2>
          <p className="font-serif-italic mt-1 text-ash">
            {t(
              'Nothing is sent unless you tick it. You can change this later in Settings → Privacy.',
            )}
          </p>
        </header>

        <div className="mt-4 min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
          {(Object.keys(REPORT_CHOICES) as Array<keyof typeof REPORT_CHOICES>).map((key) => {
            const { label, detail, Icon } = REPORT_CHOICES[key];
            return (
              <label key={key} className="flex cursor-pointer items-start gap-3 text-parchment">
                <input
                  type="checkbox"
                  checked={choice[key]}
                  onChange={(e) => setChoice((c) => ({ ...c, [key]: e.target.checked }))}
                  className="mt-1 h-4 w-4 accent-crimson"
                />
                <span>
                  <span className="font-mono text-sm flex items-center gap-2">
                    <Icon className="h-4 w-4 text-crimson" />
                    {t(label)}
                  </span>
                  <span className="font-serif-italic mt-1 block text-sm text-ash">{t(detail)}</span>
                </span>
              </label>
            );
          })}
        </div>

        <footer className="mt-5 flex flex-wrap items-center justify-end gap-2 border-t border-border pt-4">
          <Button type="button" size="sm" onClick={() => void openExternal(POLICY_URL)}>
            {t('Read the privacy policy')}
          </Button>
          <Button type="button" size="sm" variant="primary" onClick={() => onSave(choice)}>
            {t('Save my choice')}
          </Button>
        </footer>
      </div>
    </Dialog>,
    document.body,
  );
}

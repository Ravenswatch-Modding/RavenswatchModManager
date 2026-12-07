import { openUrl } from '@tauri-apps/plugin-opener';
import { useT } from '../lib/i18n-react';
import { inTauri } from '../lib/platform';
import { useToast } from './toast';

export const SUPPORT_URL = 'https://rsmm.me/support';

const SUPPORTER_KEY = 'rsmm:supporter-until';
const SUPPORTER_DURATION_MS = 365 * 24 * 60 * 60 * 1000;

/** True for a year after the user says they already contributed. */
export function isSupporter(): boolean {
  try {
    return Number(window.localStorage.getItem(SUPPORTER_KEY)) > Date.now();
  } catch {
    return false;
  }
}

export function markSupporter(): void {
  try {
    window.localStorage.setItem(SUPPORTER_KEY, String(Date.now() + SUPPORTER_DURATION_MS));
  } catch {
    /* storage unavailable: the appeal stays visible, harmless */
  }
}

export function SupportLink({ onOpen }: { onOpen?: () => void }) {
  const t = useT();
  const toast = useToast();

  return (
    <a
      href={SUPPORT_URL}
      target="_blank"
      rel="noreferrer noopener"
      className="btn-grim inline-flex items-center justify-center px-3 py-1.5 text-sm"
      onClick={(event) => {
        if (!inTauri()) {
          onOpen?.();
          return;
        }
        event.preventDefault();
        void openUrl(SUPPORT_URL)
          .then(() => onOpen?.())
          .catch(() => toast.push(t('Could not open the support page.'), 'error'));
      }}
    >
      {t('Support RSMM')}
    </a>
  );
}

import { openUrl } from '@tauri-apps/plugin-opener';
import { useT } from '../lib/i18n-react';
import { inTauri } from '../lib/platform';
import { useToast } from './toast';

export const SUPPORT_URL = 'https://rsmm.me/support';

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

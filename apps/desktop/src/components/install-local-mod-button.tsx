import { useQueryClient } from '@tanstack/react-query';
import { FileArchive, Loader2 } from 'lucide-react';
import { useRef, useState } from 'react';
import { useT } from '../lib/i18n-react';
import { importLocalMod } from '../lib/local-mod-import';
import { useApp } from '../store';
import { Button } from './chrome';
import { useToast } from './toast';

export function InstallLocalModButton() {
  const t = useT();
  const toast = useToast();
  const queryClient = useQueryClient();
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);

  const install = async () => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    const profileId = useApp.getState().activeProfileId;
    try {
      const name = await importLocalMod(profileId, queryClient);
      if (name) {
        toast.push(t('Installed {name}.', { name }), 'success');
      }
    } catch (error) {
      toast.push(error instanceof Error ? error.message : String(error), 'error');
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };

  return (
    <Button
      type="button"
      onClick={() => void install()}
      disabled={busy}
      aria-busy={busy}
      title={t('Install a local mod ZIP into this profile')}
      className="shrink-0 whitespace-nowrap"
    >
      {busy ? (
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
      ) : (
        <FileArchive className="h-4 w-4" aria-hidden />
      )}
      {busy ? t('Installing…') : t('Install from ZIP')}
    </Button>
  );
}

import { useState, useSyncExternalStore } from 'react';
import { CliUpdateCard } from '../components/cli-update-dialog';
import { useToast } from '../components/toast';
import { getApplyProgress, subscribeApplyProgress } from '../lib/apply-progress';
import { applyMods } from '../lib/rsmm';

/** Only mounted in the development browser preview; no native commands run. */
export function ApplyProgressPreview() {
  const [showUpdate, setShowUpdate] = useState(false);
  const progress = useSyncExternalStore(subscribeApplyProgress, getApplyProgress, getApplyProgress);
  const toast = useToast();
  return (
    <>
      <button
        type="button"
        disabled={!!progress}
        className="text-parchment underline underline-offset-4 hover:text-white disabled:opacity-50"
        onClick={async () => {
          try {
            await applyMods();
            toast.push('Preview complete · no game files changed', 'success');
          } catch {
            toast.push('Preview apply failed', 'error');
          }
        }}
      >
        {progress ? 'Preview running…' : 'Preview apply progress'}
      </button>
      <button
        type="button"
        className="text-parchment underline underline-offset-4 hover:text-white"
        onClick={() => {
          toast.push('Your sample profile is up to date');
          toast.push('Couldn’t apply sample mods', 'error');
          toast.push('Preview complete · no game files changed', 'success');
        }}
      >
        Preview notifications
      </button>
      <button
        type="button"
        className="text-parchment underline underline-offset-4 hover:text-white"
        onClick={() => setShowUpdate(true)}
      >
        Preview update popup
      </button>
      {showUpdate ? (
        <CliUpdateCard
          version={12}
          onLater={() => setShowUpdate(false)}
          onUpdate={async () => setShowUpdate(false)}
        />
      ) : null}
    </>
  );
}

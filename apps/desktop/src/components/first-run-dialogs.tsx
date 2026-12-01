import { useState } from 'react';
import { inTauri } from '../lib/platform';
import { AiDisclosureDialog } from './ai-disclosure';
import { CliUpdateDialog } from './cli-update-dialog';
import { PrivacyConsentDialog } from './privacy-consent';

/** One modal at a time: the privacy question, then the disclosure, then the
 * actionable CLI update prompt. */
export function FirstRunDialogs() {
  const preview =
    import.meta.env.DEV &&
    !inTauri() &&
    new URLSearchParams(window.location.search).get('preview') === 'cli-update';
  const [privacyDone, setPrivacyDone] = useState(preview);
  const [disclosureDone, setDisclosureDone] = useState(preview);
  return (
    <>
      {preview ? null : <PrivacyConsentDialog onAnswered={() => setPrivacyDone(true)} />}
      {preview || !privacyDone ? null : (
        <AiDisclosureDialog onAcknowledged={() => setDisclosureDone(true)} />
      )}
      <CliUpdateDialog enabled={disclosureDone} preview={preview} />
    </>
  );
}

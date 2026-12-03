'use client';
import type { createApiClient } from '@rsmm/api-client';
import { useMutation } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { useId, useState } from 'react';
import { Button } from './button';
import { Dialog } from './dialog';

/** "Report this mod" button + modal. Available to everyone (reporting malware
 *  must not require an account). Posts to POST /api/mods/:slug/report. */
export function ModReport({
  slug,
  report,
  t = (message) => message,
}: {
  slug: string;
  report: ReturnType<typeof createApiClient>['mods']['report'];
  t?: (message: string) => string;
}) {
  const reasons: { value: string; label: string }[] = [
    { value: 'malware', label: t('Malware / virus') },
    { value: 'stolen', label: t('Stolen / copyrighted assets') },
    { value: 'broken', label: t('Broken / does not work') },
    { value: 'inappropriate', label: t('Inappropriate content') },
    { value: 'spam', label: t('Spam') },
    { value: 'other', label: t('Other') },
  ];

  const titleId = useId();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('malware');
  const [detail, setDetail] = useState('');
  const [done, setDone] = useState(false);

  const submit = useMutation({
    mutationFn: () => report(slug, { reason, detail: detail.trim() || null }),
    onSuccess: () => setDone(true),
  });

  return (
    <>
      <button
        type="button"
        className="mod-report-action"
        onClick={() => {
          setOpen(true);
          setDone(false);
          if (submit.isError) submit.reset();
        }}
      >
        {t('Report')}
      </button>
      {open && (
        <Dialog
          overlay
          aria-labelledby={titleId}
          onDismiss={() => setOpen(false)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
        >
          <div className="max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto rounded-lg border border-border bg-background p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 id={titleId} className="text-lg font-semibold">
                {t('Report this mod')}
              </h2>
              <button type="button" onClick={() => setOpen(false)} aria-label={t('Close')}>
                <X className="h-5 w-5 text-muted-foreground" />
              </button>
            </div>

            {done ? (
              <div className="space-y-4">
                <p className="text-sm text-muted-foreground">
                  {t('Thanks — your report was submitted and will be reviewed by a moderator.')}
                </p>
                <Button className="w-full" onClick={() => setOpen(false)}>
                  {t('Close')}
                </Button>
              </div>
            ) : (
              <form
                className="space-y-4"
                onSubmit={(e) => {
                  e.preventDefault();
                  submit.mutate();
                }}
              >
                <label className="block text-sm">
                  <span className="mb-1 block text-muted-foreground">{t('Reason')}</span>
                  <select
                    className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                  >
                    {reasons.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block text-muted-foreground">
                    {t('Details (optional)')}
                  </span>
                  <textarea
                    className="h-24 w-full resize-none rounded-md border border-border bg-background px-3 py-2 text-sm"
                    maxLength={2000}
                    value={detail}
                    onChange={(e) => setDetail(e.target.value)}
                    placeholder={t("What's wrong with this mod?")}
                  />
                </label>
                {submit.isError && (
                  <p role="alert" className="text-sm text-danger">
                    {t('Could not submit report. Please try again later.')}
                  </p>
                )}
                <Button type="submit" className="w-full" disabled={submit.isPending}>
                  {submit.isPending ? t('Submitting…') : t('Submit report')}
                </Button>
              </form>
            )}
          </div>
        </Dialog>
      )}
    </>
  );
}

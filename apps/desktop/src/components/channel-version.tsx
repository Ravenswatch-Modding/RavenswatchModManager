import { Tooltip } from '@base-ui/react/tooltip';
import { CircleAlert, Loader2 } from 'lucide-react';
import { useId } from 'react';
import { type ChannelName, type ChannelPhase, describePhase } from '../lib/channel-status';
import { useT } from '../lib/i18n-react';

export function ChannelVersion({
  name,
  version,
  phase,
}: {
  name: ChannelName;
  version: string | null;
  phase: ChannelPhase;
}) {
  const t = useT();
  const tooltipId = useId();
  const checking = phase.kind === 'checking';
  const failed = phase.kind === 'failed';
  if (!version && !checking && !failed) return null;

  const channel = name === 'loader' ? t('Game loader') : t('CLI');
  return (
    <span className="inline-flex items-center gap-1">
      <span aria-hidden="true">·</span>
      <span>{version ?? channel}</span>
      {checking ? (
        <output className="inline-flex">
          <Loader2 className="h-3 w-3 text-gilt motion-safe:animate-spin" aria-hidden="true" />
          <span className="sr-only">{describePhase(name, phase)}</span>
        </output>
      ) : null}
      {failed ? (
        <Tooltip.Root>
          <Tooltip.Trigger
            className="pointer-events-auto inline-flex text-danger"
            aria-label={t('{what} update failed', { what: channel })}
            aria-describedby={tooltipId}
          >
            <CircleAlert className="h-3 w-3" aria-hidden="true" />
          </Tooltip.Trigger>
          <Tooltip.Portal>
            <Tooltip.Positioner align="end" sideOffset={8} className="z-[45]">
              <Tooltip.Popup
                id={tooltipId}
                role="tooltip"
                className="max-w-[min(20rem,calc(100vw-1rem))] break-words rounded bg-black px-3 py-2 text-sm text-text-title shadow-lg"
              >
                {describePhase(name, phase)}
              </Tooltip.Popup>
            </Tooltip.Positioner>
          </Tooltip.Portal>
        </Tooltip.Root>
      ) : null}
    </span>
  );
}

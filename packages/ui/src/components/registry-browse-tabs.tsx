import { Fragment, type ReactElement } from 'react';

export type RegistryBrowseKind = 'mods' | 'collections';

type Props = {
  active: RegistryBrowseKind;
  labels?: Record<RegistryBrowseKind, string>;
} & (
  | { onSelect: (kind: RegistryBrowseKind) => void; renderLink?: never }
  | {
      renderLink: (
        kind: RegistryBrowseKind,
        props: { className: string; children: string; 'aria-current'?: 'page' },
      ) => ReactElement;
      onSelect?: never;
    }
);

export function RegistryBrowseTabs({
  active,
  labels = { mods: 'Mods', collections: 'Collections' },
  renderLink,
  onSelect,
}: Props) {
  return (
    <div className="registry-browse-tabs">
      {(['mods', 'collections'] as const).map((kind) => {
        const className = 'registry-browse-tab';
        const selected = active === kind;
        return renderLink ? (
          <Fragment key={kind}>
            {renderLink(kind, {
              className,
              children: labels[kind],
              'aria-current': selected ? 'page' : undefined,
            })}
          </Fragment>
        ) : (
          <button
            key={kind}
            type="button"
            className={className}
            aria-pressed={selected}
            onClick={() => onSelect(kind)}
          >
            {labels[kind]}
          </button>
        );
      })}
    </div>
  );
}

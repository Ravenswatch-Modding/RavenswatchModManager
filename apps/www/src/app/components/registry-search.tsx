'use client';

import { type RegistryBrowseKind, RegistryBrowseTabs, RegistrySearchBar } from '@rsmm/ui';
import type { Route } from 'next';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { registrySearchParams } from '../../lib/registry-query';

function BrowseLinks({
  kind,
  queryString = '',
}: { kind: RegistryBrowseKind; queryString?: string }) {
  return (
    <nav aria-label="Browse registry">
      <RegistryBrowseTabs
        active={kind}
        renderLink={(item, props) => {
          const path = item === 'mods' ? '/registry' : '/c';
          return (
            <Link href={(queryString ? `${path}?${queryString}` : path) as Route} {...props} />
          );
        }}
      />
    </nav>
  );
}

export function RegistrySearch({
  kind = 'mods',
  activeFilters,
  filtersOpen,
  onOpenFilters,
}: {
  kind?: RegistryBrowseKind;
  activeFilters?: number;
  filtersOpen?: boolean;
  onOpenFilters?: () => void;
}) {
  const params = useSearchParams();
  const appliedQuery = params.get('q') ?? '';
  const [query, setQuery] = useState(appliedQuery);

  useEffect(() => setQuery(appliedQuery), [appliedQuery]);
  const queryString = registrySearchParams(params.toString(), query).toString();
  const path = kind === 'mods' ? '/registry' : '/c';
  const href = queryString ? `${path}?${queryString}` : path;

  useEffect(() => {
    if (query.trim() === appliedQuery) return;
    const timer = setTimeout(() => window.history.replaceState(null, '', href), 300);
    return () => clearTimeout(timer);
  }, [query, appliedQuery, href]);

  return (
    <>
      <BrowseLinks kind={kind} queryString={queryString} />
      <RegistrySearchBar
        query={query}
        onSubmit={() => window.history.replaceState(null, '', href)}
        onQueryChange={setQuery}
        placeholder={kind === 'collections' ? 'Search collections…' : 'Search the index…'}
        searchLabel={kind === 'collections' ? 'Search collections' : 'Search mods'}
        activeFilters={activeFilters}
        filtersOpen={filtersOpen}
        onOpenFilters={onOpenFilters}
      />
    </>
  );
}

export function RegistrySearchFallback({ kind = 'mods' }: { kind?: RegistryBrowseKind }) {
  return (
    <>
      <BrowseLinks kind={kind} />
      <div className="registry-search-slot" aria-hidden>
        <div className="registry-search" />
      </div>
    </>
  );
}

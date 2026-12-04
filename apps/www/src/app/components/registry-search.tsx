'use client';

import { RegistrySearchBar } from '@rsmm/ui';
import type { Route } from 'next';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { registrySearchParams } from '../../lib/registry-query';

type BrowseKind = 'mods' | 'collections';

function BrowseLinks({ kind, queryString = '' }: { kind: BrowseKind; queryString?: string }) {
  return (
    <nav aria-label="Browse registry" className="flex items-center gap-5 whitespace-nowrap">
      {(['mods', 'collections'] as const).map((item) => {
        const path = item === 'mods' ? '/registry' : '/c';
        return (
          <Link
            key={item}
            href={(queryString ? `${path}?${queryString}` : path) as Route}
            aria-current={item === kind ? 'page' : undefined}
            className={`inline-flex min-h-10 items-center rounded font-fraktur text-2xl leading-none transition-colors ${item === kind ? 'text-parchment' : 'text-ash hover:text-white'}`}
          >
            {item === 'mods' ? 'Mods' : 'Collections'}
          </Link>
        );
      })}
    </nav>
  );
}

export function RegistrySearch({
  kind = 'mods',
  activeFilters,
  filtersOpen,
  onOpenFilters,
}: {
  kind?: BrowseKind;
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

export function RegistrySearchFallback({ kind = 'mods' }: { kind?: BrowseKind }) {
  return (
    <>
      <BrowseLinks kind={kind} />
      <div className="registry-search-slot" aria-hidden>
        <div className="registry-search" />
      </div>
    </>
  );
}

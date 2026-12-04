'use client';

import { RegistryGridSkeleton, buttonVariants } from '@rsmm/ui';
import { useQuery } from '@tanstack/react-query';
import type { Route } from 'next';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense } from 'react';
import { api } from '../../lib/api';
import { ListingCard } from '../components/listing-card';
import { RegistrySearch, RegistrySearchFallback } from '../components/registry-search';
import '../components/registry-browse.css';

export default function CollectionsIndexPage() {
  return (
    <main className="registry-explore">
      <h1 className="sr-only">Collections</h1>
      <header className="registry-browse-bar">
        <Suspense fallback={<RegistrySearchFallback kind="collections" />}>
          <RegistrySearch kind="collections" />
        </Suspense>
        <Link
          href="/c/new"
          className={buttonVariants({ size: 'sm', className: 'justify-self-end' })}
        >
          New collection
        </Link>
      </header>
      <div className="registry-results">
        <Suspense fallback={<RegistryGridSkeleton />}>
          <CollectionResults />
        </Suspense>
      </div>
    </main>
  );
}

function CollectionResults() {
  const query = (useSearchParams().get('q') ?? '').trim().toLowerCase();
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['collections', 'list'],
    queryFn: () => api.collections.list(),
  });

  const items = (data?.items ?? []).filter((item) =>
    [item.name, item.summary].some((value) => value?.toLowerCase().includes(query)),
  );

  return (
    <>
      {isLoading ? (
        <div aria-busy="true" aria-label="Loading collections">
          <RegistryGridSkeleton />
        </div>
      ) : isError ? (
        // Not "No collections yet": an outage must not tell a visitor the
        // community has made nothing, or invite them to be the first.
        <div className="grimoire-card flex flex-col items-center gap-3 p-10 text-center">
          <p className="text-sm text-muted-foreground">
            Collections could not be loaded. Check your connection and try again.
          </p>
          <button
            type="button"
            onClick={() => refetch()}
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
          >
            Try again
          </button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-12 text-center">
          <h2 className="text-lg font-semibold">No collections yet</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Be the first to create a curated bundle of mods.
          </p>
          <Link
            href={'/c/new' as Route}
            className="mt-4 inline-flex h-10 items-center justify-center rounded-md bg-primary px-6 text-sm font-medium text-primary-foreground hover:bg-primary/90"
          >
            Create a collection
          </Link>
        </div>
      ) : items.length === 0 ? (
        <div className="registry-empty">
          <h2>No collections found</h2>
          <p>Try a different search.</p>
        </div>
      ) : (
        <div className="registry-grid">
          {items.map((c) => (
            <ListingCard key={c.id} kind="collection" item={c} />
          ))}
        </div>
      )}
    </>
  );
}

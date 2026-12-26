'use client';

import { buttonVariants } from '@rsmm/ui';
import { Spinner } from '@rsmm/ui';
import { useQuery } from '@tanstack/react-query';
import { PlusCircle } from 'lucide-react';
import Link from 'next/link';
import { api } from '../../lib/api';
import { useSession } from '../../lib/auth-client';
import { ListingCard } from '../components/listing-card';
import { SessionLoading, SignInGate } from '../components/session-gate';

export default function MyModsPage() {
  const { data: session, isPending: sessionLoading } = useSession();

  const list = useQuery({
    queryKey: ['me', 'mods'],
    queryFn: () => api.me.mods(),
    enabled: !!session,
    staleTime: 10_000,
  });

  if (sessionLoading) {
    return <SessionLoading />;
  }

  if (!session) {
    return (
      <SignInGate title="Sign in to manage your mods">
        <em>My Mods</em> is your dashboard for editing metadata, shipping new versions, and managing
        your published mods.
      </SignInGate>
    );
  }

  return (
    <main className="container mx-auto px-6 py-12">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-5xl text-parchment">My mods</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Mods you own. Click one to edit metadata, upload a new version, or manage assets.
          </p>
        </div>
        <Link href={{ pathname: '/publish' }} className={buttonVariants({ className: 'gap-2' })}>
          <PlusCircle className="h-4 w-4" /> Publish a new mod
        </Link>
      </header>

      {list.isLoading ? (
        <div className="flex justify-center py-16">
          <Spinner />
        </div>
      ) : list.isError ? (
        <p className="text-sm text-danger">Cannot reach API ({String(list.error)})</p>
      ) : (list.data?.items.length ?? 0) === 0 ? (
        <div className="grimoire-card p-10 text-center">
          <p className="text-lg font-semibold">No mods yet.</p>
          <p className="mt-2 text-sm text-muted-foreground">
            Publish your first mod to see it here.
          </p>
          <Link
            href={{ pathname: '/publish' }}
            className={buttonVariants({ className: 'mt-6 gap-2' })}
          >
            <PlusCircle className="h-4 w-4" /> Publish a mod
          </Link>
        </div>
      ) : (
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {list.data?.items.map((m) => (
            <li key={m.id}>
              <ListingCard kind="mod" item={{ ...m, author: m.authorName }} mode="manage" />
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

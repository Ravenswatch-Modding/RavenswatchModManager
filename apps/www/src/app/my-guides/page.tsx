'use client';

import { buttonVariants } from '@rsmm/ui';
import { Spinner } from '@rsmm/ui';
import { useQuery } from '@tanstack/react-query';
import { PlusCircle } from 'lucide-react';
import type { Route } from 'next';
import Link from 'next/link';
import { api } from '../../lib/api';
import { useSession } from '../../lib/auth-client';
import { type GuideCard, GuideGrid } from '../components/guide-grid';
import { SessionLoading, SignInGate } from '../components/session-gate';

export default function MyGuidesPage() {
  const { data: session, isPending: sessionLoading } = useSession();

  const list = useQuery({
    queryKey: ['guides', 'mine'],
    queryFn: () => api.guides.mine(),
    enabled: !!session,
  });

  if (sessionLoading) {
    return <SessionLoading />;
  }

  if (!session) {
    return (
      <SignInGate title="Sign in to see your guides">
        <em>My Guides</em> lists every guide you wrote, published or not.
      </SignInGate>
    );
  }

  const newGuide = (
    <Link href={'/guides/new' as Route} className={buttonVariants({ className: 'gap-2' })}>
      <PlusCircle className="h-4 w-4" /> Write a guide
    </Link>
  );

  return (
    <main className="container mx-auto px-6 py-12">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-5xl text-parchment">My guides</h1>
          <p className="mt-2 text-muted-foreground">
            Every guide you wrote, including drafts and ones still in review. Open one to edit it.
          </p>
        </div>
        {newGuide}
      </header>

      {list.isLoading ? (
        <div className="flex justify-center py-16">
          <Spinner />
        </div>
      ) : list.isError ? (
        <p className="text-sm text-danger">Cannot reach API ({String(list.error)})</p>
      ) : (list.data?.items.length ?? 0) === 0 ? (
        <div className="grimoire-card flex flex-col items-center gap-3 p-10 text-center">
          <p className="text-lg font-semibold">No guides yet.</p>
          <p className="text-sm text-muted-foreground">Write your first guide to see it here.</p>
          {newGuide}
        </div>
      ) : (
        <GuideGrid items={(list.data?.items ?? []) as GuideCard[]} />
      )}
    </main>
  );
}

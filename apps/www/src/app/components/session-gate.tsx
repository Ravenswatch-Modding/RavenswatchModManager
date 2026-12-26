import { Spinner, buttonVariants } from '@rsmm/ui';
import Link from 'next/link';
import type { ReactNode } from 'react';

/** Full-page state while the session (or the page's first load) resolves. */
export function SessionLoading() {
  return (
    <main className="container mx-auto flex justify-center px-6 py-24">
      <Spinner />
    </main>
  );
}

/** Full-page state for a signed-out visitor on an account-only page. */
export function SignInGate({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <main className="container mx-auto px-6 py-16">
      <div className="mx-auto max-w-md text-center">
        <h1 className="font-display text-3xl text-parchment">{title}</h1>
        {children ? <p className="mt-3 text-sm text-muted-foreground">{children}</p> : null}
        <Link href="/auth/signin" className={buttonVariants({ className: 'mt-6' })}>
          Sign in
        </Link>
      </div>
    </main>
  );
}

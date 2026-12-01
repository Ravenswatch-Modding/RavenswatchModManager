import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  buttonVariants,
} from '@rsmm/ui';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { Metadata } from 'next';
import Link from 'next/link';
import feed from '../../../../../data/changelog.json';

const PAGE_SIZE = 10;

type SearchParams = Promise<{ page?: string | string[] }>;

/** `?page=N`, as the registry does; anything unreadable is page 1. */
function readPage(raw: string | string[] | undefined): number {
  const n = Number.parseInt(Array.isArray(raw) ? (raw[0] ?? '') : (raw ?? ''), 10);
  return Number.isFinite(n) && n > 1 ? n : 1;
}

export async function generateMetadata({
  searchParams,
}: { searchParams: SearchParams }): Promise<Metadata> {
  const page = readPage((await searchParams).page);
  return {
    title: 'Changelog · Ravenswatch Mod Manager',
    description:
      'Release notes for the Ravenswatch Mod Manager desktop app, the script loader, and the command-line tool.',
    alternates: { canonical: page > 1 ? `/changelog?page=${page}` : '/changelog' },
  };
}

interface ChangelogEntry {
  version: string;
  loader_version?: number;
  cli_version?: number;
  date: string;
  summary?: string;
  highlights: string[];
}

const ENTRIES: ChangelogEntry[] = [...feed.entries].sort((a, b) => b.date.localeCompare(a.date));

/** Loader and CLI notes carry no app version; they name their own channel. */
function releaseLabel(e: ChangelogEntry): string {
  if (e.version) return `v${e.version}`;
  if (e.loader_version !== undefined) return `Loader v${e.loader_version}`;
  return `CLI v${e.cli_version ?? 0}`;
}

const pageHref = (n: number) =>
  n > 1 ? { pathname: '/changelog' as const, query: { page: n } } : '/changelog';

export default async function ChangelogPage({ searchParams }: { searchParams: SearchParams }) {
  const totalPages = Math.max(1, Math.ceil(ENTRIES.length / PAGE_SIZE));
  const page = Math.min(readPage((await searchParams).page), totalPages);
  const shown = ENTRIES.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  return (
    <main className="container mx-auto px-6 py-16">
      <Card className="mx-auto max-w-3xl grimoire-card">
        <CardHeader>
          <CardTitle>Changelog</CardTitle>
          <CardDescription>
            What changed in the desktop app, the script loader, and the command-line tool, newest
            first.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-8 text-sm leading-relaxed text-muted-foreground">
          {shown.map((e, i) => (
            <section key={`${i}-${releaseLabel(e)}`} className="space-y-2">
              <header className="flex flex-wrap items-baseline gap-3">
                <h2 className="text-lg font-semibold text-foreground">{releaseLabel(e)}</h2>
                <time dateTime={e.date} className="font-mono text-xs">
                  {e.date}
                </time>
              </header>
              {e.summary ? <p>{e.summary}</p> : null}
              <ul className="list-outside list-disc space-y-1 pl-5">
                {e.highlights.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </section>
          ))}
        </CardContent>
        {totalPages > 1 ? (
          <CardFooter>
            <nav
              className="flex w-full items-center justify-between gap-3 text-sm"
              aria-label="Changelog pages"
            >
              {page > 1 ? (
                <Link
                  href={pageHref(page - 1)}
                  className={buttonVariants({ variant: 'outline', size: 'sm' })}
                >
                  <ChevronLeft size={16} aria-hidden /> Newer
                </Link>
              ) : (
                <span />
              )}
              <span>
                Page {page} of {totalPages}
              </span>
              {page < totalPages ? (
                <Link
                  href={pageHref(page + 1)}
                  className={buttonVariants({ variant: 'outline', size: 'sm' })}
                >
                  Older <ChevronRight size={16} aria-hidden />
                </Link>
              ) : (
                <span />
              )}
            </nav>
          </CardFooter>
        ) : null}
      </Card>
    </main>
  );
}

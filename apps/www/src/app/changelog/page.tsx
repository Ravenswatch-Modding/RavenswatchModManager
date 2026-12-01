import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@rsmm/ui';
import type { Metadata } from 'next';
import feed from '../../../../../data/changelog.json';

export const metadata: Metadata = {
  title: 'Changelog · Ravenswatch Mod Manager',
  description:
    'Release notes for the Ravenswatch Mod Manager desktop app, the script loader, and the command-line tool.',
  alternates: { canonical: '/changelog' },
};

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

export default function ChangelogPage() {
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
          {ENTRIES.map((e, i) => (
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
      </Card>
    </main>
  );
}

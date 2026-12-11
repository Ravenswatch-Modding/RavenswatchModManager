import { RegistryDetailLayout } from '@rsmm/ui';
import { ArrowLeft } from 'lucide-react';
import type { Route } from 'next';
import Link from 'next/link';
import type { ReactNode } from 'react';
import { getImpressum } from '../../lib/impressum';

const DOCS = [
  { href: '/terms', label: 'Terms of service' },
  { href: '/legal', label: 'Legal notice' },
  { href: '/privacy', label: 'Privacy policy' },
  { href: '/dmca', label: 'Content policy' },
] as const;

export type LegalDoc = (typeof DOCS)[number]['href'];

/**
 * The legal pages (terms, legal notice, privacy policy, content policy) in the
 * registry detail frame: same header, sticky tab row and reading column as a
 * mod page, with the contact facts and an "On this page" list in the side card.
 */
export async function LegalPage({
  doc,
  title,
  summary,
  updated,
  toc,
  children,
}: {
  doc: LegalDoc;
  title: string;
  summary: string;
  updated?: string;
  toc: readonly { id: string; title: string }[];
  children: ReactNode;
}) {
  const impressum = await getImpressum();
  const email = impressum.configured ? impressum.email : undefined;

  return (
    <RegistryDetailLayout
      className="mod-detail-mod"
      name={title}
      summary={summary}
      breadcrumb={
        <>
          <Link href="/" className="mod-back">
            <ArrowLeft size={16} aria-hidden />
            Home
          </Link>
          <span aria-hidden>/</span>
          <span>Legal</span>
        </>
      }
      stats={updated ? <span className="text-muted-foreground">Last updated {updated}</span> : null}
      media={null}
      navigationLabel="Legal documents"
      navigation={DOCS.map((d) => (
        <Link
          key={d.href}
          href={d.href as Route}
          aria-current={d.href === doc ? 'page' : undefined}
        >
          {d.label}
        </Link>
      ))}
      sidebarLabel="Contact and contents"
      sidebar={
        <div className="mod-download-card">
          <h2>Contact</h2>
          <div className="mod-facts">
            <dl>
              {impressum.configured ? (
                <div>
                  <dt>Operator</dt>
                  <dd>{impressum.name}</dd>
                </div>
              ) : null}
              <div>
                <dt>Email</dt>
                <dd>
                  {email ? (
                    <a href={`mailto:${email}`} className="underline underline-offset-4">
                      {email}
                    </a>
                  ) : (
                    'See legal notice'
                  )}
                </dd>
              </div>
              {updated ? (
                <div>
                  <dt>Updated</dt>
                  <dd>{updated}</dd>
                </div>
              ) : null}
            </dl>
          </div>
          {toc.length > 1 ? (
            <nav aria-label="On this page" className="mod-facts">
              <ol className="space-y-2 text-sm">
                {toc.map((s) => (
                  <li key={s.id}>
                    <a href={`#${s.id}`} className="text-muted-foreground hover:text-foreground">
                      {s.title}
                    </a>
                  </li>
                ))}
              </ol>
            </nav>
          ) : null}
        </div>
      }
    >
      {children}
    </RegistryDetailLayout>
  );
}

/** One section of a legal page, in the registry reading-column style. */
export function LegalSection({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section id={id} className="mod-section" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>{title}</h2>
      <div className="mod-description space-y-4">{children}</div>
    </section>
  );
}

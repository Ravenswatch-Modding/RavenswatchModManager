import type { Metadata } from 'next';
import Link from 'next/link';
import { getImpressum } from '../../lib/impressum';
import { LegalPage, LegalSection } from '../components/legal-page';

export const metadata: Metadata = {
  title: 'Legal Notice (Impressum) · Ravenswatch Mod Manager',
  description: 'Provider identity and contact details for rsmm.me, as required under §5 DDG.',
  alternates: { canonical: '/legal' },
};

export default async function LegalNoticePage() {
  const impressum = await getImpressum();

  return (
    <LegalPage
      doc="/legal"
      title="Legal notice"
      summary="Impressum: the provider of this site, as German law requires (§5 DDG)."
      toc={[
        { id: 'provider', title: 'Provider' },
        { id: 'contact', title: 'Contact' },
        { id: 'disclaimer', title: 'Disclaimer' },
        { id: 'license', title: 'License' },
        { id: 'intellectual-property', title: 'Intellectual Property' },
      ]}
    >
      <LegalSection id="provider" title="Provider">
        {impressum.configured ? (
          <p className="whitespace-pre-line">
            {impressum.name}
            {'\n'}
            {impressum.address}
            {'\n'}
            {impressum.email}
          </p>
        ) : (
          <p className="text-danger">
            Provider contact details are not configured. This page is not §5 DDG compliant.
          </p>
        )}
      </LegalSection>

      <LegalSection id="contact" title="Contact">
        <p>
          Ravenswatch Mod Manager is an open-source project maintained by contributors. This is an
          unofficial third-party tool and is not affiliated with or endorsed by Passtech Games or
          NACON.
        </p>
        <p>
          Project repository:{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-foreground"
          >
            github.com/Ravenswatch-Modding/RavenswatchModManager
          </a>
        </p>
      </LegalSection>

      <LegalSection id="disclaimer" title="Disclaimer">
        <p>
          The software and the registry are provided free of charge and &quot;as is&quot;. The mod
          manager changes game files on your own computer; keep a backup of your game data. Mods in
          the registry are made by their authors, not by the project, and the project does not check
          that they work.
        </p>
        <p>
          Because the service is free, the project is liable only for intent and gross negligence.
          This limit does not apply to injury to life, body or health, to liability under the German
          Product Liability Act (Produkthaftungsgesetz), or where a defect was fraudulently
          concealed.
        </p>
        <p>
          The pages of this site are made with care, but no guarantee is given that their content is
          correct, complete or current. Links to other websites lead to content the project does not
          control; when a link is found to lead to unlawful content, it is removed.
        </p>
      </LegalSection>

      <LegalSection id="license" title="License">
        <p>
          The source code is distributed under the terms of the license found in the repository.
          Third-party components bundled with the desktop client are listed in the{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/THIRD_PARTY_NOTICES.md"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-foreground"
          >
            THIRD_PARTY_NOTICES.md
          </a>{' '}
          file.
        </p>
      </LegalSection>

      <LegalSection id="intellectual-property" title="Intellectual Property">
        <p>
          &quot;Ravenswatch&quot; is a trademark of Passtech Games. All game assets, trademarks, and
          copyrights are property of their respective owners. The mod manager applies overrides to a
          user&apos;s own local game files. Community mods are uploaded by their authors; the
          registry forbids redistribution of copyrighted game assets and removes infringing material
          on request — see our{' '}
          <Link href="/dmca" className="underline hover:text-foreground">
            Content Policy &amp; Copyright
          </Link>{' '}
          page.
        </p>
      </LegalSection>
    </LegalPage>
  );
}

import type { Metadata } from 'next';
import Link from 'next/link';
import { getImpressum } from '../../lib/impressum';
import { LegalPage, LegalSection } from '../components/legal-page';

export const metadata: Metadata = {
  title: 'Content Policy & Copyright (DMCA)',
  description:
    'Acceptable-use rules for the Ravenswatch Mod Manager registry and how to report copyright-infringing content for takedown.',
  alternates: { canonical: '/dmca' },
};

export default async function DmcaPage() {
  const impressum = await getImpressum();
  const email = impressum.configured ? impressum.email : undefined;
  const mail = email ? (
    <a href={`mailto:${email}`} className="underline hover:text-foreground">
      {email}
    </a>
  ) : (
    'the email address in the legal notice'
  );
  return (
    <LegalPage
      doc="/dmca"
      title="Content policy"
      summary="What may be uploaded to the registry, and how to report infringing content."
      toc={[
        { id: 'user-generated-content', title: '1. User-generated content' },
        { id: 'what-you-may-not-upload', title: '2. What you may not upload' },
        { id: 'fair-play', title: '3. Fair play' },
        { id: 'trademarks', title: '4. Trademarks' },
        {
          id: 'reporting-infringing-content-dmca-takedown',
          title: '5. Reporting infringing content (DMCA / takedown)',
        },
        { id: 'counter-notice', title: '6. Counter-notice' },
      ]}
    >
      <LegalSection id="user-generated-content" title="1. User-generated content">
        <p>
          Mods listed on this registry are uploaded by community members. Each uploader is solely
          responsible for the content they publish and warrants that they hold the rights to
          distribute it. The maintainers do not claim ownership of community submissions.
        </p>
        <p>
          Every uploaded mod version is scanned for malware and goes live only once the scan comes
          back clean. Guides are reviewed by a moderator before they are published, and an edit to a
          published guide goes back for review. Other mod content is not reviewed before it is
          listed: moderators act on reports and on what they find themselves.
        </p>
      </LegalSection>

      <LegalSection id="what-you-may-not-upload" title="2. What you may not upload">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Copyrighted game assets — textures, models, audio, or other files extracted from
            Ravenswatch or any other game — redistributed on their own or in bulk.
          </li>
          <li>Pirated, cracked, or otherwise unlawfully obtained material.</li>
          <li>
            Anything that unlocks paid content (DLC heroes, outfits or other bought content) for
            players who do not own it.
          </li>
          <li>Malware, miners, or code intended to harm or deceive other users.</li>
          <li>Counterfeit goods, or content that infringes a third party&apos;s trademark.</li>
          <li>Illegal content, or content that violates the rights of others.</li>
        </ul>
        <p>
          Mods should ship original or properly-licensed assets and the declarative manifest the
          tooling produces. Overrides are applied to a user&apos;s own local game files; the
          registry is not a place to mirror the game&apos;s shipped content.
        </p>
      </LegalSection>

      <LegalSection id="fair-play" title="3. Fair play">
        <p>
          Mods may change how the game plays, but not at the expense of other players. A mod that
          changes what the party plays (content, balance, enemies, rules) carries the{' '}
          <strong>Private games only</strong> label, set automatically when the mod is packed, and
          only a moderator can remove it. While such a mod is applied, the mod manager keeps public
          matchmaking closed, so it is only played with people who joined a private game.
        </p>
        <p>
          Mods built to gain an advantage over other players in public games, to get around that
          restriction, or to tamper with other players&apos; accounts, saves or progress are not
          allowed and are removed.
        </p>
      </LegalSection>

      <LegalSection id="trademarks" title="4. Trademarks">
        <p>
          &quot;Ravenswatch&quot; and related marks are trademarks of Passtech Games. This is an
          unofficial, fan-made project and is not affiliated with or endorsed by Passtech Games or
          NACON. The game&apos;s name is used here only to describe compatibility (nominative fair
          use).
        </p>
      </LegalSection>

      <LegalSection
        id="reporting-infringing-content-dmca-takedown"
        title="5. Reporting infringing content (DMCA / takedown)"
      >
        <p>
          If you are a rights holder and believe material on this site infringes your copyright or
          trademark, send a takedown notice to our designated agent at {mail}. We review every
          notice and remove infringing content promptly. Under 17 U.S.C. §512(c)(3) a notice must
          include:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Your physical or electronic signature.</li>
          <li>Identification of the work you claim is infringed.</li>
          <li>The exact URL(s) of the infringing material on this site.</li>
          <li>Your name, postal address, telephone number and email address.</li>
          <li>
            A statement that you have a good-faith belief that the use is not authorised by the
            copyright owner, its agent or the law.
          </li>
          <li>
            A statement that the information in the notice is accurate and, under penalty of
            perjury, that you are the owner or authorised to act on the owner&apos;s behalf.
          </li>
        </ul>
        <p>
          Please send notices by email rather than in a public GitHub issue, so your contact details
          stay private. A copy of the notice, with your contact details removed, may be passed to
          the uploader. We also remove content that violates this policy on our own initiative, and
          we terminate the accounts of repeat infringers.
        </p>
        <p>
          For non-copyright issues — malware, stolen work, broken uploads, spam, or otherwise
          inappropriate content — use the <strong>Report</strong> button on the mod&apos;s page.
          Reports go straight to the moderation queue and each is reviewed by a moderator.
        </p>
        <p>
          A moderator who acts on a mod either hides it from the registry while the author fixes it,
          or removes it. The author is told why and can reply to the moderator from the mod&apos;s
          page. Accounts that keep breaking this policy can be banned from publishing.
        </p>
        <p>
          If you disagree with a moderation decision about your content or account, reply in the
          mod&apos;s moderation thread or write to {mail}; a different moderator reviews it where
          possible. If you live in the EU, you may also turn to a certified out-of-court dispute
          settlement body or to the courts (Art. 20–21 Digital Services Act).
        </p>
      </LegalSection>

      <LegalSection id="counter-notice" title="6. Counter-notice">
        <p>
          If your content was removed after a copyright notice and you believe that was a mistake or
          misidentification, send a counter-notice to {mail} containing:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Your physical or electronic signature.</li>
          <li>The removed material and the URL where it appeared.</li>
          <li>
            A statement under penalty of perjury that you have a good-faith belief the material was
            removed by mistake or misidentification.
          </li>
          <li>
            Your name, address and telephone number, and a statement that you consent to the
            jurisdiction of the U.S. federal district court for your address (or, outside the United
            States, any judicial district in which we may be found), and that you will accept
            service of process from the person who sent the notice.
          </li>
        </ul>
        <p>
          We forward the counter-notice to the person who sent the original notice. Unless they tell
          us within 10 business days that they have filed a court action, we restore the material
          within 10 to 14 business days.
        </p>
      </LegalSection>
    </LegalPage>
  );
}

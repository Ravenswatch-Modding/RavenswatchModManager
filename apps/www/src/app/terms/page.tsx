import type { Metadata } from 'next';
import Link from 'next/link';
import { LegalPage, LegalSection } from '../components/legal-page';

export const metadata: Metadata = {
  title: 'Terms of Service · Ravenswatch Mod Manager',
  description:
    'The rules for using the Ravenswatch Mod Manager website, registry, API and desktop app: accounts, uploads, moderation, liability and governing law.',
  alternates: { canonical: '/terms' },
};

// Bump whenever a section changes. Material changes are announced in advance
// (section 14), so the date here is the date the current text took effect.
const LAST_UPDATED = '7 December 2026';

const link = 'underline underline-offset-2 hover:text-foreground';

const TOC = [
  { id: 'scope', title: '1. Who we are and what these terms cover' },
  { id: 'agreement', title: '2. Agreeing to these terms' },
  { id: 'accounts', title: '3. Accounts' },
  { id: 'your-content', title: '4. Content you upload' },
  { id: 'using-mods', title: '5. Using mods from the registry' },
  { id: 'rules', title: '6. Rules of use' },
  { id: 'moderation', title: '7. Moderation' },
  { id: 'the-game', title: '8. Ravenswatch and its publisher' },
  { id: 'software', title: '9. The desktop app and source code' },
  { id: 'availability', title: '10. Availability, contributions and changes to the service' },
  { id: 'liability', title: '11. Liability' },
  { id: 'claims', title: '12. Claims about your content' },
  { id: 'ending', title: '13. Ending your account' },
  { id: 'changes', title: '14. Changes to these terms' },
  { id: 'law', title: '15. Governing law and disputes' },
  { id: 'final', title: '16. Final provisions' },
] as const;

export default function TermsPage() {
  return (
    <LegalPage
      doc="/terms"
      title="Terms of service"
      summary="The rules for using the website, the mod registry, the API and the desktop app."
      updated={LAST_UPDATED}
      toc={TOC}
    >
      <p className="grimoire-card mb-8 p-5 leading-relaxed">
        <strong className="text-foreground">The short version.</strong> RSMM is free and run by
        volunteers. You keep the rights to the mods you upload and let us host and share them. Only
        upload what you have the right to share, and don&apos;t use mods to harm other players. Mods
        are made by their authors, not by us, so install them at your own risk. German law applies,
        and you keep the consumer protections of the country you live in.
      </p>

      <LegalSection id="scope" title={TOC[0].title}>
        <p>
          Ravenswatch Mod Manager (&quot;RSMM&quot;, &quot;we&quot;) is a free, open-source
          community project run by the operator named in the{' '}
          <Link href="/legal" className={link}>
            legal notice
          </Link>
          . These terms cover the website and mod registry at rsmm.me, the API at api.rsmm.me, the
          documentation at docs.rsmm.me and the RSMM desktop app (together, &quot;the
          service&quot;).
        </p>
        <p>
          The{' '}
          <Link href="/dmca" className={link}>
            content policy
          </Link>{' '}
          is part of these terms. The{' '}
          <Link href="/privacy" className={link}>
            privacy policy
          </Link>{' '}
          explains how we handle personal data; it is information, not a contract.
        </p>
      </LegalSection>

      <LegalSection id="agreement" title={TOC[1].title}>
        <p>
          You agree to these terms when you create an account, including by signing in with GitHub,
          Google or Discord for the first time. You can browse the registry and download mods
          without an account; sections 5, 6, 8, 9 and 11 also apply to that use.
        </p>
        <p>
          You must be at least 16 years old to create an account. If you are younger, you may use
          the service without an account only with a parent or guardian&apos;s permission.
        </p>
      </LegalSection>

      <LegalSection id="accounts" title={TOC[2].title}>
        <ul className="list-disc space-y-1 pl-5">
          <li>Give a working email address. We use it for sign-in and service notices.</li>
          <li>
            Keep your password and API tokens secret. You are responsible for what is done with your
            account unless you could not have prevented it.
          </li>
          <li>
            One account per person. Don&apos;t share an account, and don&apos;t create a new one to
            get around a suspension or ban.
          </li>
          <li>
            Your display name and handle must not impersonate another person, the game&apos;s
            developer or publisher, or RSMM staff.
          </li>
        </ul>
      </LegalSection>

      <LegalSection id="your-content" title={TOC[3].title}>
        <p>
          &quot;Content&quot; means anything you upload or write: mods and their files, versions,
          descriptions, screenshots, collections, guides, reviews, ratings and messages.
        </p>
        <p>
          <strong className="text-foreground">You keep your rights.</strong> Uploading does not
          transfer ownership to us. You give us a non-exclusive, worldwide, royalty-free licence to
          store, copy, scan, display and distribute your content through the service, and to make
          the technical changes that requires (such as resizing images, packaging files or
          generating previews). The licence covers sending files to our malware scanner, VirusTotal,
          as described in the privacy policy.
        </p>
        <p>
          The licence ends when you or a moderator remove the content, with three exceptions: copies
          other users already downloaded, backups that are deleted on their normal schedule, and
          content we must keep to comply with the law or defend a legal claim.
        </p>
        <p>
          <strong className="text-foreground">You confirm that</strong> you have the rights needed
          to grant this licence, and that your content follows the content policy. In particular, a
          mod must not contain the game&apos;s own files beyond what the content policy allows, must
          not unlock paid content for players who don&apos;t own it, and must not contain malware.
        </p>
        <p>
          Reviews and ratings must describe your own experience with the mod. Don&apos;t post fake
          reviews or reviews of your own work.
        </p>
      </LegalSection>

      <LegalSection id="using-mods" title={TOC[4].title}>
        <p>
          Mods are made by their authors, not by RSMM. Each mod is scanned for known malware before
          it can be downloaded, but we don&apos;t check that a mod works, is balanced, or is
          compatible with your game version or other mods. A clean scan is not a guarantee.
        </p>
        <p>
          Unless a mod&apos;s author gives you broader rights (for example in a licence file in the
          mod), you may download a mod and use it in your own game, but not re-upload, sell or
          redistribute it.
        </p>
        <p>
          The desktop app backs up every game file before replacing it and can restore the original.
          Keep your own backup of saves and important data anyway.
        </p>
      </LegalSection>

      <LegalSection id="rules" title={TOC[5].title}>
        <p>When using the service, don&apos;t:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>break the law or the content policy;</li>
          <li>
            attack, overload or probe the service, or get around rate limits, scans, bans or other
            protections;
          </li>
          <li>
            collect data from the service in bulk, other than through the API within its limits;
          </li>
          <li>harass, threaten or spam other people, including in reviews and messages;</li>
          <li>
            use mods to gain an unfair advantage in public games, to get around the &quot;Private
            games only&quot; restriction, or to tamper with other players&apos; accounts, saves or
            progress.
          </li>
        </ul>
        <p>
          If you find a security problem, report it privately as described in our{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/SECURITY.md"
            target="_blank"
            rel="noopener noreferrer"
            className={link}
          >
            security policy
          </a>
          .
        </p>
      </LegalSection>

      <LegalSection id="moderation" title={TOC[6].title}>
        <p>
          <strong className="text-foreground">How we review content.</strong> Every uploaded mod
          version is scanned automatically for malware and published only once the scan comes back
          clean. Guides are reviewed by a moderator before they are published. Other content is not
          checked in advance; moderators act on reports and on what they find themselves. Anyone,
          with or without an account, can report content with the <em>Report</em> button on a
          mod&apos;s page or as described in the content policy.
        </p>
        <p>
          <strong className="text-foreground">What we can do.</strong> If content or behaviour
          breaks these terms or the law, a moderator can hide content while its author fixes it,
          remove it, stop an account from publishing, or suspend or close an account. We choose the
          step that fits the case, taking into account how serious and how frequent the breach is,
          whether it was intentional, and the interests of everyone involved. Accounts that
          repeatedly upload infringing content are closed.
        </p>
        <p>
          <strong className="text-foreground">Telling you why.</strong> When we act on your content
          or account, we tell you what we did, why, and which rule it was based on, unless the law
          forbids it or the content is spam.
        </p>
        <p>
          <strong className="text-foreground">Disagreeing.</strong> You can contest a decision for
          six months by replying in the mod&apos;s moderation thread or by writing to the address in
          the legal notice. A person reviews every complaint, and we reverse the decision if it was
          wrong. If you live in the EU, you can also turn to a certified out-of-court dispute
          settlement body (Art. 21 Digital Services Act) or to the courts.
        </p>
        <p>
          We may report content that suggests a threat to someone&apos;s life or safety to the
          authorities.
        </p>
      </LegalSection>

      <LegalSection id="the-game" title={TOC[7].title}>
        <p>
          RSMM is an unofficial tool. It is not made, endorsed or supported by Passtech Games or
          NACON. &quot;Ravenswatch&quot; is a trademark of its owner, used here only to say what
          RSMM works with.
        </p>
        <p>
          The game&apos;s own terms still apply to you. You are responsible for whether modding the
          game is allowed for your copy and account. Game updates can break mods or the mod manager
          at any time.
        </p>
      </LegalSection>

      <LegalSection id="software" title={TOC[8].title}>
        <p>
          The RSMM source code, including the desktop app, is licensed under the{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/LICENSE"
            target="_blank"
            rel="noopener noreferrer"
            className={link}
          >
            MIT License
          </a>
          . That licence governs your use of the code. Third-party components are listed in{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/THIRD_PARTY_NOTICES.md"
            target="_blank"
            rel="noopener noreferrer"
            className={link}
          >
            THIRD_PARTY_NOTICES.md
          </a>
          . These terms govern the online service.
        </p>
      </LegalSection>

      <LegalSection id="availability" title={TOC[9].title}>
        <p>
          The service is free. We run it as well as we can, but there is no right to have it
          available at any particular time or with any particular feature. We may change, limit or
          end features, or the whole service, at any time. Before we shut the registry down, we will
          announce it at least 30 days in advance where we can, so you can download your content.
        </p>
        <p>
          You can support the running costs with a voluntary contribution on the{' '}
          {/* A full page load, so checkout gets the Support page's own security headers. */}
          <a href="/support" className={link}>
            Support page
          </a>
          . A contribution is a gift: you get no goods, services, features or other rights in
          return, and RSMM is not a registered charity, so contributions are not tax deductible.
          Payment is handled by Stripe under its own terms. You can cancel a monthly contribution at
          any time through the &ldquo;Manage monthly support&rdquo; link; no further payments are
          taken after that. If you contributed by mistake, contact us within 14 days at the address
          in the legal notice and we will refund it.
        </p>
      </LegalSection>

      <LegalSection id="liability" title={TOC[10].title}>
        <p>
          Because the service is free, we are liable only for intent and gross negligence. This
          limit does not apply to injury to life, body or health, to liability under the German
          Product Liability Act (Produkthaftungsgesetz), or where we fraudulently concealed a
          defect. These rules also protect our volunteers and moderators.
        </p>
        <p>
          We are not responsible for mods or other content made by users, except where we knew it
          was unlawful and did not act promptly to remove it.
        </p>
      </LegalSection>

      <LegalSection id="claims" title={TOC[11].title}>
        <p>
          If someone makes a claim against us because content you uploaded broke these terms or
          their rights, and you are at fault, you are responsible for the reasonable costs of
          defending against it, including legal fees. We will tell you about the claim promptly and
          let you help respond to it.
        </p>
      </LegalSection>

      <LegalSection id="ending" title={TOC[12].title}>
        <p>
          You can delete your account at any time in{' '}
          <Link href="/account" className={link}>
            Account settings
          </Link>
          . The privacy policy explains what is deleted and what stays.
        </p>
        <p>
          We can close your account with 30 days&apos; notice by email without giving a reason, or
          immediately for a serious breach of these terms or the law, or after repeated breaches.
          Section 7 applies to how we decide and how you can contest it.
        </p>
      </LegalSection>

      <LegalSection id="changes" title={TOC[13].title}>
        <p>
          If we change these terms, we tell account holders by email at least 30 days before the
          change takes effect, and show what changed. Changes that only fix wording or reflect a new
          legal requirement take effect on the date given. For any change that takes away a right
          you have under these terms, we ask for your agreement; if you don&apos;t agree, you can
          delete your account, and we may close it under section 13.
        </p>
      </LegalSection>

      <LegalSection id="law" title={TOC[14].title}>
        <p>
          German law applies, excluding the UN Convention on Contracts for the International Sale of
          Goods. If you are a consumer living in another country, you keep the protection of the
          mandatory consumer laws of that country.
        </p>
        <p>
          If you are a merchant, the courts of Berlin, Germany have jurisdiction. Consumers can be
          sued only in the courts where they live.
        </p>
        <p>
          We are neither obliged nor willing to take part in dispute resolution proceedings before a
          consumer arbitration board.
        </p>
      </LegalSection>

      <LegalSection id="final" title={TOC[15].title}>
        <p>
          If part of these terms is invalid, the rest stays in force. The English text is the
          binding version. Questions about these terms go to the address in the legal notice.
        </p>
      </LegalSection>
    </LegalPage>
  );
}

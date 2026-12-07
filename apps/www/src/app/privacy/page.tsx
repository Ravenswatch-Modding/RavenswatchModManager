import type { Metadata } from 'next';
import Link from 'next/link';
import { ADS_ENABLED } from '../../lib/ads';
import { getImpressum } from '../../lib/impressum';
import { CookieSettingsButton } from '../components/ads-loader';
import { LegalPage, LegalSection } from '../components/legal-page';

export const metadata: Metadata = {
  title: 'Privacy Policy · Ravenswatch Mod Manager',
  description:
    'What data the Ravenswatch Mod Manager collects, how anonymous usage and crash reporting works, and how to turn it off.',
  alternates: { canonical: '/privacy' },
};

// Bump whenever a section changes materially. Shown at the top so a returning
// reader can tell at a glance whether anything moved since they last agreed.
const LAST_UPDATED = '7 December 2026';

export default async function PrivacyPage() {
  const impressum = await getImpressum();
  const contact = impressum.configured ? impressum.email : undefined;
  return (
    <LegalPage
      doc="/privacy"
      title="Privacy policy"
      summary="What data is collected, how it is stored and used, and how to turn it off."
      updated={LAST_UPDATED}
      toc={[
        { id: 'data-controller', title: '1. Data Controller' },
        { id: 'data-we-collect', title: '2. Data We Collect' },
        {
          id: 'usage-and-crash-reports-and-your-choice',
          title: '3. Usage and Crash Reports, and Your Choice',
        },
        { id: 'what-other-people-can-see', title: '4. What Other People Can See' },
        { id: 'email', title: '5. Email' },
        { id: 'how-we-store-data', title: '6. How We Store Data' },
        { id: 'third-party-services', title: '7. Third-Party Services' },
        { id: 'legal-basis-and-retention', title: '8. Legal Basis and Retention' },
        { id: 'cookies', title: `9. ${ADS_ENABLED ? 'Advertising & Cookies' : 'Cookies'}` },
        { id: 'your-rights-gdpr', title: '10. Your Rights (GDPR)' },
        { id: 'visitors-from-the-united-states', title: '11. Visitors from the United States' },
        { id: 'children', title: '12. Children' },
        { id: 'changes-to-this-policy', title: '13. Changes to This Policy' },
      ]}
    >
      <p className="grimoire-card mb-8 p-5 leading-relaxed">
        <strong className="text-foreground">The short version.</strong> An account needs an email
        address and a display name. The desktop app sends usage and crash reports{' '}
        <strong className="text-foreground">only if you agree</strong> when it first starts, and
        they are anonymous unless you choose to link them to your account. Your game files and save
        data are never uploaded. Change your choice in the app’s Settings → Privacy, or for a
        signed-in account in{' '}
        <Link href="/account" className="underline underline-offset-2 hover:text-foreground">
          Account → Privacy &amp; data sharing
        </Link>
        .
      </p>

      <LegalSection id="data-controller" title="1. Data Controller">
        <p>
          The controller responsible for your data under the GDPR is the operator named in the{' '}
          <Link href="/legal" className="underline underline-offset-2 hover:text-foreground">
            legal notice
          </Link>
          {impressum.configured ? `: ${impressum.name}, ${impressum.address}.` : '.'} Send privacy
          questions and requests to{' '}
          {contact ? (
            <a
              href={`mailto:${contact}`}
              className="underline underline-offset-2 hover:text-foreground"
            >
              {contact}
            </a>
          ) : (
            'the email address in the legal notice'
          )}
          . Please do not post personal data in a public GitHub issue.
        </p>
        <p>
          This policy covers the registry website (rsmm.me), the documentation site (docs.rsmm.me),
          the API backend (api.rsmm.me), and the desktop client.
        </p>
      </LegalSection>

      <LegalSection id="data-we-collect" title="2. Data We Collect">
        <p>
          <strong className="text-foreground">Account data</strong>, when you register:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Email address — authentication, password reset, and service notices</li>
          <li>Display name and optional handle — shown publicly beside your submissions</li>
          <li>Avatar image, if you upload one</li>
          <li>Password hash, or the identifier issued by your sign-in provider if you use one</li>
        </ul>
        <p>
          <strong className="text-foreground">Session data</strong>, while you are signed in: a
          session token, its expiry, and the IP address and browser user-agent the session was
          created from. These are security records — they let us end a stolen session — and are
          deleted when the session expires or you sign out.
        </p>
        <p>
          <strong className="text-foreground">Content you publish</strong>: mod files and their
          metadata, descriptions, version history, screenshots, collections, guides, reviews and
          ratings. This is public by design.
        </p>
        <p>
          <strong className="text-foreground">What you send to moderators or other users</strong>:
          reports you file about a mod, messages in a mod&apos;s moderation thread, the authors and
          collections you follow, and your notifications. Reports and moderation messages are seen
          only by the people involved and the moderators.
        </p>
        <p>
          <strong className="text-foreground">API tokens</strong>, if you create one: its name, a
          short display prefix and a hash. The token itself is shown once and never stored.
        </p>
        <p>
          <strong className="text-foreground">Technical data on every request</strong>: our hosting
          provider receives your IP address, the address requested and your browser user-agent, and
          keeps them in short-lived server logs used to run and secure the service. To limit abuse,
          some actions (uploads, reports, sign-in, guide edits) are counted per account, or per IP
          address when you are not signed in; each counter expires after its time window, at most
          one hour.
        </p>
        <p>
          <strong className="text-foreground">Desktop app requests</strong>: the app contacts
          api.rsmm.me to list and download mods, and GitHub to check for and download updates. Like
          any request, these reveal your IP address to the server that answers them.
        </p>
        <p>
          <strong className="text-foreground">Download counts</strong>: a per-mod, per-day counter.
          It records that a download happened, not who made it.
        </p>
        <p>
          <strong className="text-foreground">Optional reports from the desktop app</strong> — see
          section 3.
        </p>
        <p>
          We do <strong className="text-foreground">not</strong> collect your game directory
          contents, your save files, or any in-game activity. The one report that names mods is the
          performance report in section 3, which is sent only if you allow usage stats.
        </p>
      </LegalSection>

      <LegalSection
        id="usage-and-crash-reports-and-your-choice"
        title="3. Usage and Crash Reports, and Your Choice"
      >
        <p>
          The desktop app can send two kinds of report: usage stats and crash reports. When it first
          starts, it asks whether you allow each one. Both boxes start unticked, and the app sends
          nothing until you answer. You can change your answer at any time in the app’s Settings →
          Privacy. If the reports change to include something new, the app asks again. Versions
          6.2.1 and older did not ask, so the server discards every report they send.
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="text-foreground">Usage stats: install count</strong> — once a day
            when the app is opened: a random install id generated and stored on your machine, the
            RSMM version and your operating system family (Windows/Linux). It is never stored with
            your account and is used only to count how many installs are active.
          </li>
          <li>
            <strong className="text-foreground">Usage stats: performance report</strong> — after a
            modded game session: how long the session lasted and, for up to twelve mods, the mod id,
            how long its scripts ran, its slowest call and how much memory it used. It helps find
            mods that slow the game down.
          </li>
          <li>
            <strong className="text-foreground">Crash reports</strong> — the error type, message and
            stack trace when the app hits an unhandled error. A stack trace can incidentally contain
            file paths from your machine, which may include your user name. That is why this is a
            separate choice from usage stats.
          </li>
        </ul>
        <p>
          If you have an account, you can also set each kind in{' '}
          <Link href="/account" className="underline underline-offset-2 hover:text-foreground">
            Account → Privacy &amp; data sharing
          </Link>{' '}
          to <em>don’t send</em>, <em>send anonymously</em> (the default), or{' '}
          <em>send linked to my account</em>. This applies only to reports you have already allowed
          in the app.
        </p>
        <p>
          <strong className="text-foreground">What each setting means.</strong> <em>Don’t send</em>{' '}
          — the server discards the submission; no row is written. <em>Send anonymously</em> — the
          record is stored with no account identifier, so it counts toward aggregate figures (how
          many installs succeeded, which versions are in use) but cannot be traced back to you.{' '}
          <em>Send linked</em> — your account id stays attached so a maintainer can follow up with
          you about a specific crash.
        </p>
        <p>
          The choice is enforced on the server, not just in the app. It therefore applies to every
          device you are signed in on, including one running an older build. Reports sent by a
          client that is not signed in have no account to attach and are always anonymous.
        </p>
        <p>
          Either the app’s switch or the account setting being off is enough to stop a report. Local
          log entries are written on your machine regardless — they never leave it, and they are
          what a bug report needs.
        </p>
        <p>
          The desktop app keeps a playtime total for each of your profiles, counted while a game it
          launched with mods is running. It is stored only on your computer. It is not uploaded, is
          not linked to your account, and is left out of shared profile codes. Deleting a profile
          deletes its playtime.
        </p>
        <p>
          <strong className="text-foreground">Discord status</strong> — off unless you turn on{' '}
          <em>Show on Discord</em> in Settings → Privacy. When it is on, the desktop app passes your
          status to the Discord app running on your computer: whether you are playing Ravenswatch
          modded or vanilla, for how long, and how many mods are enabled. Discord then shows it on
          your profile to the people who can see your activity there, under Discord’s own privacy
          policy. No mod or profile names are included, and none of this is sent to RSMM. Turning
          the setting off clears the status.
        </p>
        <p>
          <strong className="text-foreground">Shared logs are different.</strong> When you press{' '}
          <em>Share link</em> on the app’s Log screen, the app uploads the log text you were shown
          in the preview and gives you a URL to paste into a bug report. This is not covered by the
          settings above, because nothing is sent until you ask for it — the act of sharing is the
          consent. The page is <em>unlisted, not private</em>: anyone you give the link to can read
          it, and you should treat it as public. It is deleted automatically 30 days after upload.
        </p>
        <p>
          Before uploading, the app replaces your account name in file paths, e-mail addresses, IP
          addresses, Steam IDs and player names with placeholders. That is pattern matching on a log
          we do not control, so it is a strong default rather than a guarantee — the dialog shows
          you the exact text first, and you can turn the replacement off. Read the preview before
          you share.
        </p>
      </LegalSection>

      <LegalSection id="what-other-people-can-see" title="4. What Other People Can See">
        <p>Two further choices control your visibility to other users:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="text-foreground">Public author profile</strong> — on by default.
            Turning it off makes your profile page return “not found” for visitors. Your published
            mods stay in the registry, credited to the author name written on each one.
          </li>
          <li>
            <strong className="text-foreground">Public download counts</strong> — on by default.
            Turning it off hides the per-mod download number from the public listing and detail
            pages. You still see your own figures, and site-wide totals still include them.
          </li>
        </ul>
      </LegalSection>

      <LegalSection id="email" title="5. Email">
        <p>
          <strong className="text-foreground">Transactional email</strong> — sign-in and
          password-reset messages, and notices about your own content (a mod approved, taken down,
          or reported). These are part of running the account and are sent whatever your settings
          say.
        </p>
        <p>
          <strong className="text-foreground">Announcements</strong> — occasional email about new
          releases. <strong className="text-foreground">Off unless you turn it on</strong>, and
          revocable at any time in Account → Privacy.
        </p>
      </LegalSection>

      <LegalSection id="how-we-store-data" title="6. How We Store Data">
        <p>
          Account, mod and report data is stored in a PostgreSQL database hosted on Supabase in the
          EU (Ireland). Mod files, screenshots and avatars are stored in S3-compatible object
          storage. All connections are encrypted with TLS.
        </p>
        <p>
          <strong className="text-foreground">Transfers outside the EU.</strong> Some of the
          providers in section 7 (Vercel, Cloudflare, GitHub, Google, Discord, Upstash) are based in
          the United States or may process data there. Transfers to them rely on the EU–US Data
          Privacy Framework where the provider is certified under it, and otherwise on the European
          Commission&apos;s standard contractual clauses (Art. 46(2)(c) GDPR). You can ask for a
          copy of the safeguards at the address in section 1.
        </p>
      </LegalSection>

      <LegalSection id="third-party-services" title="7. Third-Party Services">
        <ul className="list-disc space-y-1 pl-5">
          <li>Supabase — PostgreSQL database hosting (EU)</li>
          <li>Cloudflare R2 / S3-compatible storage — mod files, images and avatars</li>
          <li>
            Vercel — hosting for the website, the documentation site and the API. Vercel Web
            Analytics on both sites and Speed Insights on this website count page views and load
            times without cookies and without identifying you
          </li>
          <li>Upstash — short-lived rate-limit counters (section 2)</li>
          <li>
            GitHub, Google and Discord — optional sign-in providers. If you use one, it tells us
            your account id, name, email address and avatar, under its own privacy policy
          </li>
          <li>GitHub — release file downloads</li>
          <li>
            VirusTotal — every uploaded mod file is submitted for malware scanning before it becomes
            downloadable. Files submitted to VirusTotal are shared with its security partners; do
            not upload anything you would not want scanned.
          </li>
          <li>An SMTP provider — delivery of the email described in section 5</li>
          <li>
            Stripe (Stripe Payments Europe, Ltd., Ireland) — when contributions are enabled, the
            Support page loads Stripe's embedded checkout. Stripe and the selected wallet handle
            payment. We receive the contribution details Stripe shares with us, such as your name,
            email address, country and payment amount; card details go to Stripe only. Stripe may
            process data in the United States under the EU–US Data Privacy Framework and standard
            contractual clauses. The funding total shown on the site is a sum of all contributions
            and names no one. See{' '}
            <a href="https://stripe.com/privacy" className="underline underline-offset-2">
              Stripe's privacy policy
            </a>
            .
          </li>
          {ADS_ENABLED && <li>Google AdSense — advertising on this website only (section 9)</li>}
        </ul>
        <p>
          The desktop application carries no advertising and no third-party analytics. The
          documentation site carries no advertising.
        </p>
      </LegalSection>

      <LegalSection id="legal-basis-and-retention" title="8. Legal Basis and Retention">
        <p>
          Account and content data, reports, moderation messages and follows are processed to
          provide the service you asked for (Art. 6(1)(b) GDPR). Session records, server logs,
          rate-limit counters and malware scanning rest on our legitimate interest in keeping the
          service running and secure; contribution records are processed to carry out the payment
          you asked for (Art. 6(1)(b)) and kept because tax and commercial law requires it (Art.
          6(1)(c)); cookie-free page statistics rest on our legitimate interest in knowing which
          pages work (both Art. 6(1)(f)). Usage and crash reports, announcement email
          {ADS_ENABLED ? ' and advertising cookies' : ''} rest on your consent (Art. 6(1)(a) GDPR,
          and §25(1) TDDDG for anything stored in your browser). Cookies strictly needed for sign-in
          need no consent (§25(2) TDDDG).
        </p>
        <p>
          You can withdraw consent at any time without affecting anything processed before: usage
          and crash reports in the app&apos;s Settings → Privacy, announcement email in Account →
          Privacy
          {ADS_ENABLED
            ? ', and advertising cookies with the cookie settings link in section 9'
            : ''}
          .
        </p>
        <p>
          You need an email address to create an account. Everything else is optional, and you can
          browse and download mods without an account. No decisions about you are made by automated
          means; the automatic malware scan judges files, not people.
        </p>
        <p>
          Account data is kept until you delete your account. Mod files stay available until removed
          by their author or by a moderator. Session records are deleted once the session expires
          (after 30 days without use) or when you sign out. Usage and crash reports are kept for 12
          months and then deleted. Logs you share by link are deleted 30 days after upload.
          Contribution records are kept for as long as German tax and commercial law requires
          (generally up to 10 years). Download counters are day-buckets with no identifier and are
          kept indefinitely.
        </p>
        <p>
          <strong className="text-foreground">When you delete your account</strong>, your profile,
          sessions, sign-in links, API tokens, follows, ratings and notifications are deleted, and
          usage and crash reports linked to you lose that link. Content others rely on stays,
          without a link to your account: mods you published (under the author name written on each,
          which you can change before deleting), guides, reports you filed and moderation messages.
          Ask at the address in section 1 if you want any of that removed too.
        </p>
      </LegalSection>

      <LegalSection id="cookies" title={`9. ${ADS_ENABLED ? 'Advertising & Cookies' : 'Cookies'}`}>
        {!ADS_ENABLED && (
          <p>
            This website shows no advertising and loads no advertising or tracking scripts, so it
            sets no advertising cookies. If that changes, this policy is updated first and visitors
            in the EU/EEA/UK are asked for consent before any such cookie is set.
          </p>
        )}
        {ADS_ENABLED && (
          <>
            <p>
              This website uses cookies and may display advertising served by Google AdSense and its
              partners. Third-party vendors, including Google, use cookies to serve ads based on
              your prior visits to this and other websites.
            </p>
            <ul className="list-disc space-y-1 pl-5">
              <li>
                Google&apos;s use of advertising cookies (including the DoubleClick DART cookie)
                enables it and its partners to serve ads to you based on your visit to this site
                and/or other sites on the Internet.
              </li>
              <li>
                You may opt out of personalised advertising by visiting{' '}
                <a
                  href="https://www.google.com/settings/ads"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline hover:text-foreground"
                >
                  Google Ads Settings
                </a>
                .
              </li>
              <li>
                You can opt out of a third-party vendor&apos;s use of cookies for personalised
                advertising at{' '}
                <a
                  href="https://www.aboutads.info/choices/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline hover:text-foreground"
                >
                  aboutads.info/choices
                </a>
                .
              </li>
              <li>
                Visitors in the EU/EEA/UK and other applicable regions are shown a consent prompt,
                managed through a Google-certified Consent Management Platform, before personalised
                ads and non-essential cookies are used. Your choice is recorded and applied via
                Google Consent Mode. You can withdraw or change it at any time with this link:{' '}
                <CookieSettingsButton />.
              </li>
            </ul>
          </>
        )}
        <p>
          The only cookies the site itself sets are the sign-in session cookies, which exist only
          while you are signed in. The site also keeps a few small settings in your browser&apos;s
          local storage: the registry list layout, a marker used to show your own edits straight
          away, when you dismissed the funding banner (for 7 days), and, after a completed
          contribution, a marker that hides the banner for a year. None of them leaves your browser.
          The Support page&apos;s checkout is provided by Stripe, which sets its own cookies to
          process the payment and prevent fraud. Essential cookies required for sign-in and security
          are always set; you can disable all cookies in your browser settings, though parts of the
          site may stop working. The desktop application shows no ads and sets no advertising
          cookies.
        </p>
      </LegalSection>

      <LegalSection id="your-rights-gdpr" title="10. Your Rights (GDPR)">
        <p>You have the right to:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Access your personal data</li>
          <li>Rectify inaccurate data</li>
          <li>Delete your account and associated data</li>
          <li>Restrict or object to processing of your data</li>
          <li>Withdraw consent for anything based on it, at any time</li>
          <li>Export your data in a machine-readable format</li>
          <li>
            Lodge a complaint with a data protection authority — the one where you live, or the one
            responsible for us: the Berlin Commissioner for Data Protection and Freedom of
            Information (Berliner Beauftragte für Datenschutz und Informationsfreiheit)
          </li>
        </ul>
        <p className="grimoire-card p-5">
          <strong className="text-foreground">Right to object (Art. 21 GDPR).</strong> Where we
          process your data on the basis of legitimate interest (section 8), you may object at any
          time, on grounds relating to your particular situation. We then stop, unless we can show
          compelling legitimate grounds that override your interests, or the processing is needed to
          establish, exercise or defend legal claims.
        </p>
        <p>
          The reporting and visibility choices in{' '}
          <Link href="/account" className="underline underline-offset-2 hover:text-foreground">
            Account → Privacy &amp; data sharing
          </Link>{' '}
          exercise several of these directly, and Account → Delete account deletes your account
          yourself. For anything else, including a copy of your data, write to the address in
          section 1. We answer within one month.
        </p>
        <p>
          Reports you chose to send anonymously carry no identifier, so they cannot be located or
          deleted on request — that is the trade-off that makes them anonymous. Choose{' '}
          <em>don’t send</em> if you would rather they never existed.
        </p>
      </LegalSection>

      <LegalSection
        id="visitors-from-the-united-states"
        title="11. Visitors from the United States"
      >
        <p>
          The rights in section 10 are open to everyone, wherever you live: write to the address in
          section 1 to see, correct or delete your data. This site does not change its behaviour in
          response to browser &quot;Do Not Track&quot; signals.{' '}
          {ADS_ENABLED
            ? 'Google and its advertising partners (section 9) may collect information about your activity on this site and on other websites over time; the opt-out links in section 9 apply to them.'
            : 'No third party collects information about your activity across this site and other websites.'}{' '}
          The desktop app contains no advertising or cross-site tracking.
        </p>
      </LegalSection>

      <LegalSection id="children" title="12. Children">
        <p>
          This service is not directed at children under 16. We do not knowingly collect data from
          them; if you believe a child has created an account, contact the maintainers and it will
          be removed. We do not knowingly collect personal information from children under 13 in the
          United States.
        </p>
      </LegalSection>

      <LegalSection id="changes-to-this-policy" title="13. Changes to This Policy">
        <p>
          This privacy policy may be updated from time to time. The date at the top of this page
          records the last change, and material changes are announced through the project
          repository.
        </p>
      </LegalSection>
    </LegalPage>
  );
}

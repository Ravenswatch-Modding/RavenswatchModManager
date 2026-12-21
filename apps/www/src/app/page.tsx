import { type ModListItem, jsonLd, safeHttpUrl } from '@rsmm/schemas';
import { buttonVariants } from '@rsmm/ui';
import { ArrowRight } from 'lucide-react';
import Link from 'next/link';
import { getApiUrl } from '../lib/api-url';
import { fetchEntity } from '../lib/entity';
import { REGISTRY_CATEGORIES } from '../lib/registry-query';
import { type LatestRelease, getLatestRelease } from '../lib/releases';
import { FAQ } from './components/faq';
import { faqs } from './components/faq-data';
import { ListingCard } from './components/listing-card';
import { DownloadOptions } from './download/download-options';
import { type FeaturedHeroMod, FeaturedModStack } from './featured-mod-stack';
import { HeroBackground } from './hero-background';
import { InsideTheApp } from './inside-the-app';

export const revalidate = 300;

interface HomeData {
  mods: ModListItem[];
  featured: ModListItem[];
  heroMods: FeaturedHeroMod[];
  totalMods: number;
  totalModDownloads: number;
  appDownloads: number;
  release: LatestRelease;
}

const HERO_FEATURES = [
  { slug: 'bloodwolf', title: 'Blood Wolf', description: 'Custom hero' },
  { slug: 'camera-control', title: 'Camera control', description: 'Gameplay tools' },
  { slug: 'shrek-replacement', title: 'SHREKwatch', description: 'Custom skin' },
];

async function getHeroMods(apiBase: string): Promise<FeaturedHeroMod[]> {
  // Resolve pinned listings directly so a popularity change cannot remove them.
  const results = await Promise.allSettled(
    HERO_FEATURES.map(async (feature) => {
      const response = await fetch(`${apiBase}/api/mods/${feature.slug}`);
      if (!response.ok) return null;
      const { mod }: { mod?: ModListItem } = await response.json();
      if (!mod || mod.nsfw) return null;
      return {
        id: mod.id,
        slug: mod.slug,
        imageUrl: mod.imageUrl,
        ownerId: mod.ownerId,
        author: mod.author,
        title: feature.title,
        description: feature.description,
      };
    }),
  );
  return results.flatMap((result) =>
    result.status === 'fulfilled' && result.value ? [result.value] : [],
  );
}

async function featuredDeck(pinned: FeaturedHeroMod[], popular: ModListItem[]) {
  const extras = popular
    .filter((mod) => !mod.nsfw && mod.imageUrl && !pinned.some((pin) => pin.id === mod.id))
    .map(({ id, slug, name, author, imageUrl, category, ownerId }) => ({
      id,
      slug,
      author,
      imageUrl,
      ownerId,
      title: name,
      description: REGISTRY_CATEGORIES.find((item) => item.id === category)?.label ?? 'Mod',
    }));
  // Keep the left neighbour of the opening card at the end of the loop.
  const deck = [...pinned.slice(0, 2), ...extras, ...pinned.slice(2)];
  const avatars = new Map<string, string | null>();
  const owners = new Set(deck.map((mod) => mod.ownerId));
  await Promise.all(
    Array.from(owners, async (id) => {
      if (!id) return;
      const profile = await fetchEntity<{ user?: { image?: string | null } }>(
        `/api/users/${encodeURIComponent(id)}`,
      );
      if (profile.state === 'ok') avatars.set(id, safeHttpUrl(profile.data?.user?.image));
    }),
  );
  return deck.map((mod) => ({ ...mod, avatar: mod.ownerId ? avatars.get(mod.ownerId) : null }));
}

// Installer bundles only. `latest.json` and `*.sig` are fetched by the updater on
// every launch, so counting them reports polling traffic, not downloads.
const INSTALLER_EXT = ['.exe', '.msi', '.deb', '.rpm', '.AppImage', '.dmg'];

function isInstaller(name: string): boolean {
  return INSTALLER_EXT.some((ext) => name.endsWith(ext));
}

interface GhRelease {
  draft?: boolean;
  assets?: { name: string; download_count?: number }[];
}

// Sums installer downloads across every published release — `releases/latest`
// alone reports one version and undercounts the real total by an order of
// magnitude.
async function getAppDownloads(): Promise<number> {
  let total = 0;

  for (let page = 1; page <= 5; page++) {
    const res = await fetch(
      `https://api.github.com/repos/Ravenswatch-Modding/RavenswatchModManager/releases?per_page=100&page=${page}`,
    );
    if (!res.ok) break;

    const releases: GhRelease[] = await res.json();
    if (!Array.isArray(releases) || releases.length === 0) break;

    for (const rel of releases) {
      if (rel.draft) continue;
      for (const asset of rel.assets ?? []) {
        if (isInstaller(asset.name)) total += asset.download_count ?? 0;
      }
    }

    if (releases.length < 100) break;
  }

  return total;
}

async function getHomeData(): Promise<HomeData> {
  const apiBase = getApiUrl().replace(/\/+$/, '');
  const noRelease: LatestRelease = { tag: null, windows: null, linux: null, assets: [] };
  const fallback: HomeData = {
    mods: [],
    featured: [],
    heroMods: [],
    totalMods: 0,
    totalModDownloads: 0,
    appDownloads: 0,
    release: noRelease,
  };

  try {
    const [modRes, featRes, ghRes, relRes, heroRes] = await Promise.allSettled([
      fetch(`${apiBase}/api/mods?sort=popular&limit=48`),
      fetch(`${apiBase}/api/mods?featured=true&sort=featured&limit=8`),
      getAppDownloads(),
      getLatestRelease(),
      getHeroMods(apiBase),
    ]);

    let mods: ModListItem[] = [];
    let featured: ModListItem[] = [];
    let totalMods = 0;
    let totalModDownloads = 0;
    let appDownloads = 0;
    let release = noRelease;

    if (modRes.status === 'fulfilled' && modRes.value.ok) {
      const body = await modRes.value.json();
      mods = body.items ?? [];
      totalMods = body.total ?? 0;
      // Prefer the server-side aggregate over all mods; fall back to summing
      // the current page only if an older API build omits it.
      totalModDownloads =
        body.totalDownloads ??
        mods.reduce((s: number, m: ModListItem) => s + (m.downloads ?? 0), 0);
    }

    if (featRes.status === 'fulfilled' && featRes.value.ok) {
      const body = await featRes.value.json();
      featured = body.items ?? [];
    }

    if (ghRes.status === 'fulfilled') {
      appDownloads = ghRes.value;
    }

    if (relRes.status === 'fulfilled') {
      release = relRes.value;
    }

    const heroMods = heroRes.status === 'fulfilled' ? heroRes.value : [];
    return { mods, featured, heroMods, totalMods, totalModDownloads, appDownloads, release };
  } catch {
    return fallback;
  }
}

function fmt(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 10_000) return `${Math.round(n / 1_000)}K`;
  return n.toLocaleString('en-US');
}

export default async function Home() {
  const { mods, featured, heroMods, totalMods, totalModDownloads, appDownloads, release } =
    await getHomeData();
  const byDownloads = [...mods].sort((a, b) => (b.downloads ?? 0) - (a.downloads ?? 0));
  const popular = [
    ...featured,
    ...byDownloads.filter((m) => !featured.some((f) => f.id === m.id)),
  ].slice(0, 8);
  const deck = await featuredDeck(heroMods, popular);

  return (
    <main className="home">
      <section className="home-intro" aria-labelledby="home-heading">
        <HeroBackground />
        <div className="home-intro-content">
          <div className="home-intro-copy">
            <h1 id="home-heading" className="font-display text-parchment">
              Mods for <span>Ravenswatch.</span>
            </h1>
            <p className="home-intro-description">
              Ravenswatch Mod Manager (RSMM) is a free app that installs Ravenswatch mods, keeps
              them in order and puts your game back the way it was whenever you ask.
            </p>
            <DownloadOptions release={release} placement="hero" />
            {release.tag ? (
              <p className="home-intro-platforms">Version {release.tag.replace(/^v/, '')}</p>
            ) : null}
          </div>
          <FeaturedModStack mods={deck} />
        </div>
      </section>

      {/* Popular mods: the registry is the front page */}
      <section className="container mx-auto px-6 pb-16 lg:pb-24">
        <div className="flex items-center gap-3">
          <h2 className="font-display text-3xl text-parchment sm:text-4xl">Popular mods</h2>
          <Link
            href="/registry"
            aria-label="Browse all mods"
            className="group inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-parchment/10 text-parchment/70 hover:bg-parchment/25 hover:text-parchment focus-visible:bg-parchment/25 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gilt motion-safe:transition-colors"
          >
            <ArrowRight
              aria-hidden="true"
              className="h-4 w-4 motion-safe:transition-transform motion-safe:group-hover:translate-x-0.5"
            />
          </Link>
        </div>
        {totalMods > 0 ? (
          <p className="mt-2 text-base text-parchment/70">
            {totalMods} community mods · {fmt(totalModDownloads)} downloads
          </p>
        ) : null}
        {popular.length > 0 ? (
          <div className="mt-8 grid gap-x-7 gap-y-[52px] sm:grid-cols-2 lg:grid-cols-4 lg:gap-x-10 lg:gap-y-[60px]">
            {popular.map((mod) => (
              <ListingCard key={mod.id} kind="mod" item={mod} headingLevel={3} />
            ))}
          </div>
        ) : (
          <p className="mt-8 text-lg text-parchment/70">
            The registry could not be reached just now.{' '}
            <Link href="/registry" className="underline underline-offset-4 hover:text-parchment">
              Open it directly
            </Link>
            .
          </p>
        )}
      </section>

      <InsideTheApp />

      {/* For mod authors */}
      <section className="border-y border-border/60 bg-card/40">
        <div className="container mx-auto grid items-center gap-10 px-6 py-16 lg:grid-cols-2 lg:py-20">
          <div>
            <h2 className="font-display text-3xl text-parchment sm:text-4xl">Make your own</h2>
            <p className="mt-5 max-w-lg text-lg leading-relaxed text-parchment/70">
              Mods are data, not code: a manifest that says what changes, plus any textures, models
              or sounds. The open-source <code className="text-gilt">rsmm</code> tool builds, tests
              and publishes them. Gameplay scripting in Lua is there when you need it.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/modding" className={buttonVariants({ size: 'lg' })}>
                Modding guide
              </Link>
              <a
                href="https://github.com/Ravenswatch-Modding/RavenswatchModManager"
                className={buttonVariants({ variant: 'outline', size: 'lg' })}
                target="_blank"
                rel="noopener noreferrer"
              >
                Source code
              </a>
            </div>
            <p className="mt-5 text-base text-parchment/60">
              Stuck on a setup problem instead?{' '}
              <Link href="/guides" className="underline underline-offset-4 hover:text-parchment">
                Read the community guides
              </Link>
              .
            </p>
          </div>
          <pre className="overflow-x-auto rounded border border-border bg-background/80 p-6 font-data !text-[0.95rem] leading-7 text-parchment/85">
            <code>
              <span className="text-parchment/45">
                # start from a copy of an existing magical object
              </span>
              {'\n'}rsmm new my-first-mod --kind item{'\n'}
              <span className="text-parchment/45"># check it, then try it in the game</span>
              {'\n'}rsmm lint my-first-mod{'\n'}rsmm apply{'\n'}
              <span className="text-parchment/45"># upload it to the registry</span>
              {'\n'}rsmm publish my-first-mod
            </code>
          </pre>
        </div>
      </section>

      <script
        type="application/ld+json"
        // biome-ignore lint/security/noDangerouslySetInnerHtml: server-built JSON-LD. Serialized through jsonLd() so every ld+json block on the site escapes identically.
        dangerouslySetInnerHTML={{
          __html: jsonLd({
            '@context': 'https://schema.org',
            '@type': 'SoftwareApplication',
            name: 'Ravenswatch Mod Manager',
            alternateName: 'RSMM',
            description:
              'Free, open-source mod manager for Ravenswatch. Installs mods from the registry, backs up every file it replaces and restores the original game on request.',
            applicationCategory: 'UtilitiesApplication',
            operatingSystem: 'Windows, Linux, SteamOS',
            url: 'https://rsmm.me',
            downloadUrl: 'https://rsmm.me/download',
            image: 'https://rsmm.me/screens/library.jpg?v=3',
            ...(release.tag ? { softwareVersion: release.tag.replace(/^v/, '') } : {}),
            offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
            publisher: { '@id': 'https://rsmm.me/#org' },
          }),
        }}
      />

      {/* FAQ */}
      <script
        type="application/ld+json"
        // biome-ignore lint/security/noDangerouslySetInnerHtml: static FAQ content. Still serialized through jsonLd() so every ld+json block on the site escapes identically.
        dangerouslySetInnerHTML={{
          __html: jsonLd({
            '@context': 'https://schema.org',
            '@type': 'FAQPage',
            mainEntity: faqs.map((f) => ({
              '@type': 'Question',
              name: f.q,
              acceptedAnswer: { '@type': 'Answer', text: f.a },
            })),
          }),
        }}
      />
      <section className="container mx-auto px-6 pb-16 pt-20 lg:pb-20 lg:pt-28">
        <h2 className="font-display text-3xl text-parchment sm:text-4xl">Questions</h2>
        <FAQ />
        <p className="mt-10 text-lg text-parchment/70">
          Not answered here? The{' '}
          <a
            href="https://docs.rsmm.me"
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-4 hover:text-parchment"
          >
            documentation
          </a>{' '}
          goes deeper, or{' '}
          <a
            href="https://github.com/Ravenswatch-Modding/RavenswatchModManager/issues"
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-4 hover:text-parchment"
          >
            open an issue
          </a>
          .
        </p>
        {appDownloads > 0 ? (
          <p className="mt-2 text-base text-parchment/50">
            The app has been downloaded {fmt(appDownloads)} times.
          </p>
        ) : null}
      </section>
    </main>
  );
}

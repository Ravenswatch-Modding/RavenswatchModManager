import { ApiError, isRateLimited } from '@rsmm/api-client';
import { hasPrivateOnlyTag } from '@rsmm/schemas';
import {
  ProgressBar,
  RegistryDetailLayout,
  RegistryListingCard,
  RegistryListingGallery,
  RegistryPrimaryAction,
  getRegistryMedia,
} from '@rsmm/ui';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { createFileRoute, useCanGoBack, useNavigate, useRouter } from '@tanstack/react-router';
import { ArrowLeft, Download, Layers, Loader2, UserPlus } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Button, CopyButton, Markdown } from '../components/chrome';
import { InstalledState } from '../components/installed-state';
import { ListingRatingSummary, ListingReviews } from '../components/listing-reviews';
import { useToast } from '../components/toast';
import { useDialog } from '../components/toast';
import { api, describeApiError, logApiError } from '../lib/api';
import { useSession } from '../lib/auth-client';
import { useT } from '../lib/i18n-react';
import {
  installModIntoProfile,
  installModsIntoProfile,
  isModInstalledInProfile,
  resolveInstallTarget,
} from '../lib/profile-mods';
import { CATEGORY_LABEL } from '../lib/registry-labels';
import {
  registryCardLabels,
  registryGalleryLabels,
  registryMediaLabels,
} from '../lib/registry-labels';
import { activeProfile, useApp } from '../store';

export const Route = createFileRoute('/collection/$slug')({
  component: CollectionDetailPage,
});

function CollectionDetailPage() {
  const t = useT();
  const { data: session } = useSession();
  const { slug } = Route.useParams();
  const navigate = useNavigate();
  const router = useRouter();
  const canGoBack = useCanGoBack();

  /**
   * Return the way the user arrived. /browse is only correct when there is no
   * history to step back through (a deep link, a fresh window) — navigating
   * there unconditionally sent anyone who opened this from elsewhere to a page
   * they had never been on.
   */
  const goBack = () => {
    if (canGoBack) router.history.back();
    else navigate({ to: '/browse' });
  };
  const queryClient = useQueryClient();
  const toast = useToast();
  const dialog = useDialog();
  const profile = useApp(activeProfile);
  const installed = useApp((s) => s.installed);
  const localMods = useApp((s) => s.localMods);
  const createProfile = useApp((s) => s.createProfile);
  const [installing, setInstalling] = useState<Record<string, boolean>>({});
  const [installAllRunning, setInstallAllRunning] = useState(false);
  const [installProgress, setInstallProgress] = useState({ value: 0, max: 0 });
  const [installError, setInstallError] = useState<string | null>(null);

  const { data, error, isLoading } = useQuery({
    queryKey: ['collections', 'detail', slug, session?.user.id ?? null],
    queryFn: () => api.collections.get(slug),
    retry: (count, err) => (err instanceof ApiError && err.status === 404 ? false : count < 1),
    staleTime: 30_000,
  });

  // A failed fetch is not a 404 — distinguish "collection does not
  // exist" from "the index could not be reached" so network/CSP
  // problems are not reported as a missing collection.
  const fetchFailed = Boolean(error) && !(error instanceof ApiError && error.status === 404);
  useEffect(() => {
    if (fetchFailed) logApiError('collection-detail', error);
  }, [fetchFailed, error]);

  async function installOne(modSlug: string) {
    setInstallError(null);
    setInstalling((m) => ({ ...m, [modSlug]: true }));
    try {
      // Capture the target so the download and profile entry use one folder.
      await installModIntoProfile(modSlug, resolveInstallTarget(profile.id));
      await queryClient.invalidateQueries({ queryKey: ['mods', 'list'] });
      toast.push(t('Added {slug} to profile', { slug: modSlug }), 'success');
    } catch (err) {
      if (isRateLimited(err)) {
        toast.push(
          t('Rate limited — try again in {seconds}s', { seconds: err.retryAfter ?? 60 }),
          'error',
        );
      } else {
        setInstallError(err instanceof Error ? err.message : String(err));
      }
    } finally {
      setInstalling((m) => ({ ...m, [modSlug]: false }));
    }
  }

  async function installAll() {
    if (!data?.mods) return;
    setInstallAllRunning(true);
    setInstallError(null);
    setInstallProgress({ value: 0, max: data.mods.length });
    const targetProfileId = resolveInstallTarget(profile.id);
    try {
      await installModsIntoProfile(
        data.mods.map((mod) => mod.slug),
        targetProfileId,
        ({ value, max, slug }) => {
          setInstallProgress({ value, max });
          setInstalling(slug ? { [slug]: true } : {});
        },
      );
      await queryClient.invalidateQueries({ queryKey: ['mods', 'list'] });
      toast.push(
        t.n(
          data.mods.length,
          'Installed {n} mod to current profile',
          'Installed {n} mods to current profile',
        ),
        'success',
      );
    } catch (err) {
      setInstallError(err instanceof Error ? err.message : String(err));
    } finally {
      setInstalling({});
      setInstallAllRunning(false);
      setInstallProgress({ value: 0, max: 0 });
    }
  }

  async function installAsProfile() {
    if (!data?.mods || data.mods.length === 0) {
      toast.push(t('This collection has no mods to install.'), 'error');
      return;
    }
    const name = await dialog.prompt({
      title: t('New profile from collection'),
      initialValue: data.name,
      placeholder: t('Profile name'),
    });
    if (!name) return;
    setInstallAllRunning(true);
    setInstallError(null);
    setInstallProgress({ value: 0, max: data.mods.length });
    const newProfileId = createProfile(name);
    try {
      await installModsIntoProfile(
        data.mods.map((mod) => mod.slug),
        newProfileId,
        ({ value, max, slug }) => {
          setInstallProgress({ value, max });
          setInstalling(slug ? { [slug]: true } : {});
        },
      );
      await queryClient.invalidateQueries({ queryKey: ['mods', 'list'] });
      toast.push(
        t.n(
          data.mods.length,
          'Created profile "{name}" with {n} mod',
          'Created profile "{name}" with {n} mods',
          { name },
        ),
        'success',
      );
    } catch (err) {
      setInstallError(err instanceof Error ? err.message : String(err));
    } finally {
      setInstalling({});
      setInstallAllRunning(false);
      setInstallProgress({ value: 0, max: 0 });
    }
  }

  const isInstalled = (slug: string) =>
    isModInstalledInProfile(slug, profile, installed, localMods);
  const allInstalled = Boolean(data?.mods.length) && data?.mods.every((m) => isInstalled(m.slug));
  const someInstalled = data?.mods.some((m) => isInstalled(m.slug)) ?? false;

  if (isLoading) {
    return (
      <div className="space-y-6 animate-pulse" aria-busy="true">
        <div className="h-8 w-24 bg-oxblood/15 rounded" />
        <div className="aspect-[21/9] w-full bg-oxblood/20 rounded" />
        <div className="h-10 w-2/3 bg-oxblood/25 rounded" />
        <div className="h-4 w-full bg-oxblood/15 rounded" />
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="h-32 bg-oxblood/10 rounded" />
          <div className="h-32 bg-oxblood/10 rounded" />
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-4">
        <Button type="button" size="sm" onClick={goBack}>
          <ArrowLeft className="h-4 w-4" aria-hidden /> {t('back')}
        </Button>
        {fetchFailed ? (
          <div className="ember-banner flex flex-col gap-2 px-4 py-3">
            <div className="flex items-center gap-3">
              <span className="font-serif-italic text-base">
                {t('Could not load this collection.')}
              </span>
              <CopyButton value={describeApiError(error)} />
            </div>
            <p className="font-serif-italic text-sm text-ash">{describeApiError(error)}</p>
          </div>
        ) : (
          <p className="font-serif-italic text-parchment">
            {t('No collection matches "{slug}".', { slug })}
          </p>
        )}
      </div>
    );
  }

  const {
    name,
    summary,
    description,
    imageUrl,
    ownerName,
    modCount,
    updatedAt,
    screenshots,
    mods,
  } = data;

  const markdown = description || summary || '';
  const media = getRegistryMedia(
    { name, imageUrl, screenshots: screenshots ?? [], videos: [] },
    registryMediaLabels(t),
  );

  return (
    <div className="space-y-4">
      <RegistryDetailLayout
        as="div"
        className="desktop-mod-detail mod-detail-mod"
        name={name}
        summary={summary ?? ''}
        breadcrumbLabel={t('Breadcrumb')}
        breadcrumb={
          <button type="button" className="mod-back" onClick={goBack}>
            <ArrowLeft size={16} aria-hidden /> {t('back')}
          </button>
        }
        stats={
          <>
            <span>
              <Layers size={16} aria-hidden />
              {t.n(modCount, '{n} mod', '{n} mods')}
            </span>
            <ListingRatingSummary target="collection" slug={slug} />
          </>
        }
        media={
          <RegistryListingGallery
            media={media}
            name={name}
            nsfw={false}
            labels={registryGalleryLabels(t, name)}
          />
        }
        navigationLabel={t('On this page')}
        navigation={
          <>
            {markdown ? <a href="#about">{t('About')}</a> : null}
            <a href="#included-mods">
              {t('Mods')}
              <span>{mods.length}</span>
            </a>
            <a href="#reviews">{t('Reviews')}</a>
          </>
        }
        sidebarLabel={t('Facts')}
        sidebar={
          <div className="mod-download-card">
            {allInstalled ? (
              <InstalledState />
            ) : mods.length > 0 ? (
              <>
                <RegistryPrimaryAction
                  type="button"
                  onClick={installAll}
                  disabled={installAllRunning}
                >
                  {installAllRunning ? (
                    <Loader2 size={17} className="animate-spin" aria-hidden />
                  ) : (
                    <Download size={17} aria-hidden />
                  )}
                  {installAllRunning
                    ? t('installing…')
                    : someInstalled
                      ? t('install rest')
                      : t('install all')}
                </RegistryPrimaryAction>
                <RegistryPrimaryAction
                  type="button"
                  variant="secondary"
                  className="mt-2"
                  onClick={installAsProfile}
                  disabled={installAllRunning}
                >
                  <UserPlus size={17} aria-hidden /> {t('new profile')}
                </RegistryPrimaryAction>
              </>
            ) : null}
            {installAllRunning && installProgress.max > 0 ? (
              <ProgressBar
                value={installProgress.value}
                max={installProgress.max}
                label={t('Installing {done}/{total}…', {
                  done: installProgress.value,
                  total: installProgress.max,
                })}
              />
            ) : null}
            {installError ? (
              <div role="alert" className="ember-banner mt-3 px-4 py-2 text-sm text-ash">
                <p className="mb-2">{installError}</p>
                <Button type="button" size="sm" onClick={() => setInstallError(null)}>
                  {t('dismiss')}
                </Button>
              </div>
            ) : null}
            <div className="mod-facts">
              <dl>
                {ownerName ? <Row k={t('Author')} v={ownerName} /> : null}
                <Row k={t('Mods')} v={String(modCount)} />
                <Row k={t('Updated')} v={new Date(updatedAt).toLocaleDateString(t.tag)} />
              </dl>
            </div>
          </div>
        }
      >
        {markdown ? (
          <section id="about" className="mod-section" aria-labelledby="collection-about-heading">
            <h2 id="collection-about-heading">{t('About')}</h2>
            <Markdown source={markdown} className="mod-description" />
          </section>
        ) : null}
        <section id="included-mods" className="mod-section" aria-labelledby="collection-mods">
          <h2 id="collection-mods">{t('Mods')}</h2>
          {mods.length === 0 ? (
            <p className="mod-description">{t('This collection has no mods yet.')}</p>
          ) : (
            <div className="registry-list">
              {mods.map((m) => (
                <RegistryListingCard
                  key={m.id}
                  view="list"
                  headingLevel={3}
                  listing={{
                    ...m,
                    imageUrl: m.nsfw ? null : m.imageUrl,
                    category: m.category && t(CATEGORY_LABEL[m.category]),
                  }}
                  labels={registryCardLabels(t, m)}
                  locale={t.tag}
                  privateOnly={hasPrivateOnlyTag(m.tags)}
                  onOpen={() => navigate({ to: '/mod/$slug', params: { slug: m.slug } })}
                  actions={
                    isInstalled(m.slug) && !installing[m.slug] ? (
                      <InstalledState />
                    ) : (
                      <Button
                        type="button"
                        size="sm"
                        variant="primary"
                        onClick={() => installOne(m.slug)}
                        disabled={installAllRunning || installing[m.slug]}
                        aria-label={t('Install')}
                      >
                        {installing[m.slug] ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Download className="h-3.5 w-3.5" aria-hidden />
                        )}
                      </Button>
                    )
                  }
                />
              ))}
            </div>
          )}
        </section>
        <ListingReviews
          target="collection"
          slug={slug}
          isAuthor={data.ownerId === session?.user.id}
        />
      </RegistryDetailLayout>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <dt>{k}</dt>
      <dd>{v}</dd>
    </div>
  );
}

import { DiscordIcon, GitHubIcon } from '@rsmm/ui/brand-icons';
import { createFileRoute } from '@tanstack/react-router';
import { invoke } from '@tauri-apps/api/core';
import {
  Activity,
  ChevronDown,
  ChevronLeft,
  EyeOff,
  Gamepad2,
  Info,
  Palette,
  ScrollText,
  Settings2,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { type KeyboardEvent, useEffect, useMemo, useRef, useState } from 'react';
import { AboutPanels } from '../components/about-panels';
import { Button, Fleuron, MonoTag, SectionHeader } from '../components/chrome';
import { CommandsPanel } from '../components/commands-panel';
import { GameLogPanel } from '../components/game-log-panel';
import { useLaunch } from '../components/launch';
import { REPORT_CHOICES } from '../components/privacy-consent';
import { ReleaseNotesPanel } from '../components/release-notes-panel';
import { useExitSettings } from '../components/settings-navigation';
import { useToast } from '../components/toast';
import { UpdaterSettings } from '../components/updater';
import {
  DEFAULT_FONT,
  DEFAULT_FONT_SCALE,
  type Density,
  FONT_CHOICES,
  FONT_PRESETS,
  MAX_FONT_SCALE,
  MIN_FONT_SCALE,
  normalizeFont,
  normalizeFontScale,
} from '../lib/appearance';
import { useChangelog } from '../lib/changelog-state';
import { PRIVACY_REVISION, privacyChoice, recordPrivacyChoice } from '../lib/first-run';
import { LOCALES, LOCALE_CHOICES, type Locale, msg, t as tr } from '../lib/i18n';
import { TParts, useT } from '../lib/i18n-react';
import {
  type LauncherLogEntry,
  clearLauncherLog,
  parseLauncherLog,
  readLauncherLog,
} from '../lib/launcher-log';
import {
  type BackendState,
  type LoaderFlag,
  clearBackend,
  getBackend,
  getLoaderFlags,
  setBackend,
  setLoaderFlags,
} from '../lib/rsmm';
import { useApp } from '../store';
import './settings.css';

export const Route = createFileRoute('/settings')({
  component: SettingsPage,
  // Only ever a hint at which group to open. Anything unrecognised is dropped
  // rather than rejected — a stale link should still show Settings. The key is
  // OMITTED when absent, not set to undefined: a declared-but-undefined search
  // param makes `search` a required prop on every <Link to="/settings">.
  validateSearch: (search: Record<string, unknown>): { tab?: string } =>
    typeof search.tab === 'string' ? { tab: search.tab } : {},
});

/** Poll cadence for the launcher log while a launch is live. */
const LOG_POLL_INTERVAL_MS = 3000;

const DENSITY_CHOICES: { value: Density; label: string; hint: string }[] = [
  { value: 'cozy', label: msg('Cozy'), hint: msg('Roomy padding — the default.') },
  { value: 'compact', label: msg('Compact'), hint: msg('Tighter panels; more fits on screen.') },
];

/**
 * Settings is grouped, not split.
 *
 * Every panel still lives on this one route — nothing moved to another tab of
 * the app — but eight stacked panels had turned the page into a long scroll
 * where the thing you came for was never on screen. The groups below are the
 * whole page, one group at a time.
 *
 * A hidden group is UNMOUNTED, not hidden with CSS: the launcher log polls
 * every few seconds during a launch and the loader/GPU panels each hit the
 * sidecar on mount, and none of that should run while you are reading a
 * different group.
 */
const TABS = [
  {
    id: 'general',
    label: msg('General'),
    icon: Settings2,
    hint: msg('Paths, mod sources, updates'),
  },
  {
    id: 'appearance',
    label: msg('Appearance'),
    icon: Palette,
    hint: msg('Language, typeface, density, motion, content'),
  },
  {
    id: 'game',
    label: msg('Game'),
    icon: Gamepad2,
    hint: msg('Online server, loader features, graphics'),
  },
  {
    id: 'diagnostics',
    label: msg('Diagnostics'),
    icon: Activity,
    hint: msg('Game log, launcher log, commands, privacy'),
  },
  {
    id: 'release-notes',
    label: msg('Release notes'),
    icon: ScrollText,
    hint: msg('App, loader, and CLI changes'),
  },
  { id: 'about', label: msg('About'), icon: Info, hint: msg('Version, disclosure, credits') },
] as const;

type SettingsTab = (typeof TABS)[number]['id'];

const TAB_IDS = TABS.map((t) => t.id) as readonly string[];

function isTab(value: unknown): value is SettingsTab {
  return typeof value === 'string' && TAB_IDS.includes(value);
}

function SettingsPage() {
  const t = useT();
  const exitSettings = useExitSettings();
  const requestedTab = Route.useSearch().tab;
  const tab: SettingsTab = isTab(requestedTab) ? requestedTab : 'general';
  const navigate = Route.useNavigate();
  const contentRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus({ preventScroll: true });
  }, []);

  // A category opens at its heading even when the previous one was scrolled.
  // Leave hash links to the router so diagnostics links still reach their section.
  // biome-ignore lint/correctness/useExhaustiveDependencies: Reset the page on category changes.
  useEffect(() => {
    if (!window.location.hash)
      contentRef.current?.closest('.settings-detail-scroll')?.scrollTo({ top: 0 });
  }, [tab]);
  // Keep links and the command palette in sync even when Settings is already
  // open. Replacing the URL avoids a history entry for every tab selection.
  const setTab = (next: SettingsTab) => {
    void navigate({ search: { tab: next }, hash: '', replace: true });
  };

  const category = TABS.find((item) => item.id === tab) ?? TABS[0];

  return (
    <div className="settings-page">
      <div className="settings-layout">
        <aside className="settings-sidebar" aria-label={t('Settings')}>
          <div className="settings-sidebar-content">
            <h1
              ref={headingRef}
              tabIndex={-1}
              aria-label={t('Settings')}
              className="settings-sidebar-title font-fraktur text-2xl leading-none focus:outline-none"
            >
              <button
                type="button"
                className="settings-back"
                onClick={exitSettings}
                aria-label={t('Back')}
                title={t('Back')}
              >
                <ChevronLeft className="settings-nav-icon" aria-hidden="true" />
                <span className="settings-back-label" aria-hidden="true">
                  <span className="settings-back-default">{t('Settings')}</span>
                  <span className="settings-back-hover">{t('Back')}</span>
                </span>
              </button>
            </h1>
            <SettingsSidebar value={tab} onChange={setTab} />
          </div>
          <div className="settings-community flex flex-wrap items-center gap-4">
            <a
              href="https://discord.gg/dZbsKBWjSF"
              aria-label={t('Discord')}
              title={t('Discord')}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-2 rounded py-1 text-sm font-semibold text-smoke transition-colors duration-150 hover:text-parchment"
            >
              <DiscordIcon className="h-5 w-5 shrink-0" />
              <span className="settings-community-label">{t('Discord')}</span>
            </a>
            <a
              href="https://github.com/Ravenswatch-Modding/RavenswatchModManager"
              aria-label={t('Github')}
              title={t('Github')}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-2 rounded py-1 text-sm font-semibold text-smoke transition-colors duration-150 hover:text-parchment"
            >
              <GitHubIcon className="h-5 w-5 shrink-0" />
              <span className="settings-community-label">{t('Github')}</span>
            </a>
          </div>
        </aside>
        <div className="settings-detail-scroll">
          <div className="settings-detail">
            {tab === 'release-notes' ? null : (
              <SectionHeader title={t(category.label)} className="items-center" />
            )}

            <div
              ref={contentRef}
              role="tabpanel"
              id={`settings-panel-${tab}`}
              aria-labelledby={`settings-tab-${tab}`}
              // biome-ignore lint/a11y/noNoninteractiveTabindex: A tabpanel is a keyboard destination, including About's non-interactive content.
              tabIndex={0}
              className="settings-content"
            >
              {tab === 'general' ? (
                <>
                  <PathsPanel />
                  <SourcesPanel />
                  <UpdatesPanel />
                </>
              ) : null}
              {tab === 'appearance' ? <AppearancePanel /> : null}
              {tab === 'game' ? (
                <>
                  <OnlineServerPanel />
                  <LoaderFlagsPanel />
                  <GraphicsPanel />
                </>
              ) : null}
              {tab === 'diagnostics' ? (
                <>
                  <GameLogPanel />
                  <CommandsPanel />
                  <LauncherLogPanel />
                  <PrivacyPanel />
                </>
              ) : null}
              {tab === 'release-notes' ? <ReleaseNotesPanel /> : null}
              {tab === 'about' ? <AboutPanels /> : null}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function SettingsSidebar({
  value,
  onChange,
}: {
  value: SettingsTab;
  onChange: (tab: SettingsTab) => void;
}) {
  const t = useT();
  const unreadNotes = useChangelog((s) => s.unread);
  // Keep one tab stop in the vertical list, with arrow keys between categories.
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const index = TABS.findIndex((item) => item.id === value);
    let nextIndex: number;
    switch (e.key) {
      case 'ArrowDown':
        nextIndex = (index + 1) % TABS.length;
        break;
      case 'ArrowUp':
        nextIndex = (index - 1 + TABS.length) % TABS.length;
        break;
      case 'Home':
        nextIndex = 0;
        break;
      case 'End':
        nextIndex = TABS.length - 1;
        break;
      default:
        return;
    }
    e.preventDefault();
    const next = TABS[nextIndex]?.id;
    if (!next) return;
    onChange(next);
    document.getElementById(`settings-tab-${next}`)?.focus();
  };

  return (
    <div
      role="tablist"
      aria-label={t('Settings sections')}
      aria-orientation="vertical"
      className="settings-nav"
      onKeyDown={onKeyDown}
    >
      {TABS.map((tab) => {
        const active = tab.id === value;
        const unread = tab.id === 'release-notes' && unreadNotes;
        const Icon = tab.icon;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            id={`settings-tab-${tab.id}`}
            aria-label={unread ? t('Release notes — unread') : undefined}
            aria-selected={active}
            aria-controls={`settings-panel-${tab.id}`}
            tabIndex={active ? 0 : -1}
            title={unread ? t('Release notes — unread') : `${t(tab.label)} — ${t(tab.hint)}`}
            onClick={() => onChange(tab.id)}
            className="settings-nav-item"
          >
            <span className="relative shrink-0">
              <Icon className="settings-nav-icon" aria-hidden="true" />
              {unread ? (
                <span
                  className="absolute -right-1 -top-1 h-1.5 w-1.5 rounded-full bg-gilt"
                  aria-hidden="true"
                />
              ) : null}
            </span>
            <span className="settings-nav-label">{t(tab.label)}</span>
          </button>
        );
      })}
    </div>
  );
}

function PathsPanel() {
  const t = useT();
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Paths')}</h3>
      <Field
        label={t('Game install')}
        value={settings.gameDir}
        onChange={(v) => update({ gameDir: v })}
        validate={(v) => validateDirPath(v, t('Game install path'))}
      />
      <Field
        label={t('Backup folder')}
        value={settings.backupDir}
        onChange={(v) => update({ backupDir: v })}
        validate={(v) => validateDirPath(v, t('Backup folder path'))}
      />
      <Field
        label={t('Mods folder')}
        value={settings.modsDir}
        placeholder={t('Leave empty to use the default rsmm mods folder')}
        onChange={(v) => update({ modsDir: v })}
        validate={(v) => validateDirPath(v, t('Mods folder path'))}
      />
    </section>
  );
}

function SourcesPanel() {
  const t = useT();
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);
  const [newSource, setNewSource] = useState('');
  const [sourceError, setSourceError] = useState<string | null>(null);
  const toast = useToast();

  const addSource = () => {
    const v = newSource.trim();
    if (!v) {
      setSourceError(t('Enter a URL first.'));
      return;
    }
    let parsed: URL;
    try {
      parsed = new URL(v);
    } catch {
      setSourceError(t('Not a valid URL (include https:// or http://).'));
      return;
    }
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      setSourceError(t('URL must use http or https.'));
      return;
    }
    if (settings.sources.includes(v)) {
      setSourceError(t('That source is already in the list.'));
      return;
    }
    update({ sources: [...settings.sources, v] });
    setNewSource('');
    setSourceError(null);
    toast.push(t('Mod source added.'), 'success');
  };

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Mod sources')}</h3>
      <ul className="space-y-2">
        {settings.sources.map((src) => (
          <li
            key={src}
            className="flex items-center justify-between gap-3 border border-border px-3 py-2"
          >
            <span className="font-data text-parchment break-all">{src}</span>
            <button
              type="button"
              onClick={() => update({ sources: settings.sources.filter((s) => s !== src) })}
              title={t('Remove this source')}
              aria-label={t('Remove the source {source}', { source: src })}
              className="font-mono text-ash hover:text-crimson"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex items-center gap-2">
        <input
          value={newSource}
          onChange={(e) => {
            setNewSource(e.target.value);
            if (sourceError) setSourceError(null);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              addSource();
            }
          }}
          placeholder="https://example.invalid/registry"
          className="field-grim font-mono min-w-0 flex-1"
          aria-invalid={sourceError ? true : undefined}
        />
        <Button type="button" variant="primary" onClick={addSource}>
          {t('Add')}
        </Button>
      </div>
      {sourceError ? (
        <p className="font-mono mt-2 text-sm text-crimson" role="alert">
          {sourceError}
        </p>
      ) : null}
    </section>
  );
}

function UpdatesPanel() {
  const t = useT();
  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Updates')}</h3>
      <p className="font-serif-italic text-ash mb-3">
        {t(
          'RSMM checks for new releases automatically. Checking manually covers the launcher itself, its CLI, and the game loader & Lua SDK planted in your Ravenswatch folder.',
        )}
      </p>
      <UpdaterSettings />
    </section>
  );
}

/** The launcher log, collapsed by default. Mounted only on Diagnostics;
 * live polling continues while collapsed so reopening shows the current run. */
function LauncherLogPanel() {
  const t = useT();
  const [launcherLog, setLauncherLog] = useState('');
  const [logQuery, setLogQuery] = useState('');
  const [logLevel, setLogLevel] = useState<'all' | 'info' | 'warn' | 'error'>('all');
  const [loadingLog, setLoadingLog] = useState(false);
  const toast = useToast();
  const { busy: launchBusy } = useLaunch();

  const refreshLog = async () => {
    setLoadingLog(true);
    try {
      setLauncherLog(await readLauncherLog());
    } finally {
      setLoadingLog(false);
    }
  };

  useEffect(() => {
    setLoadingLog(true);
    readLauncherLog().then(
      (log) => {
        setLauncherLog(log);
        setLoadingLog(false);
      },
      () => {
        setLoadingLog(false);
      },
    );
  }, []);

  // While a launch is in flight the log is the only place a stuck apply or a
  // failed restore shows up, and it is written by another process — poll it
  // so the user isn't left hitting Refresh to find out what happened.
  useEffect(() => {
    if (!launchBusy) return;
    let cancelled = false;
    const handle = window.setInterval(() => {
      readLauncherLog().then(
        (log) => {
          if (!cancelled) setLauncherLog(log);
        },
        () => undefined,
      );
    }, LOG_POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(handle);
    };
  }, [launchBusy]);

  const onClearLog = async () => {
    await clearLauncherLog();
    setLauncherLog('');
    toast.push(t('Launcher log cleared.'), 'success');
  };

  const logEntries = useMemo(() => parseLauncherLog(launcherLog), [launcherLog]);
  const query = logQuery.trim().toLowerCase();
  const filteredEntries = logEntries.filter((entry) => {
    if (logLevel !== 'all' && entry.level !== logLevel) return false;
    if (!query) return true;
    return entry.raw.toLowerCase().includes(query);
  });

  return (
    <details className="settings-section group/launcher-log">
      <summary className="flex min-h-10 cursor-pointer list-none items-center justify-between gap-3 rounded [&::-webkit-details-marker]:hidden">
        <h3 className="settings-section-title text-parchment">{t('Launcher log')}</h3>
        <ChevronDown
          className="h-4 w-4 shrink-0 text-ash group-open/launcher-log:rotate-180"
          aria-hidden="true"
        />
      </summary>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="font-serif-italic text-ash">
            {t('Current run only. Cleared whenever you launch Vanilla or Modded.')}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {launchBusy ? (
            <span className="font-mono inline-flex items-center gap-1.5 border border-gilt/60 px-2 py-1 text-xs text-gilt">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-gilt" aria-hidden />
              {t('live')}
            </span>
          ) : null}
          <Button type="button" size="sm" onClick={() => refreshLog().catch(() => undefined)}>
            {loadingLog ? t('Refreshing…') : t('Refresh')}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="danger"
            onClick={() => onClearLog().catch(() => undefined)}
          >
            {t('Clear')}
          </Button>
        </div>
      </div>
      <Fleuron className="my-3" />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <input
          value={logQuery}
          onChange={(e) => setLogQuery(e.target.value)}
          placeholder={t('Search launcher log...')}
          aria-label={t('Search launcher log')}
          className="field-grim font-mono min-w-56 flex-1 text-sm"
        />
        <div className="relative inline-flex">
          <select
            value={logLevel}
            onChange={(e) => setLogLevel(e.target.value as 'all' | 'info' | 'warn' | 'error')}
            aria-label={t('Filter the launcher log by level')}
            className="select-grim font-mono appearance-none py-2 pl-3 pr-9 text-sm"
          >
            <option value="all">{t('All levels')}</option>
            <option value="info">{t('Info')}</option>
            <option value="warn">{t('Warnings')}</option>
            <option value="error">{t('Errors')}</option>
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ash"
            aria-hidden="true"
          />
        </div>
      </div>
      {filteredEntries.length === 0 ? (
        <p className="grimoire-card grimoire-card--inset font-serif-italic p-3 text-ash">
          {logEntries.length > 0
            ? t('No launcher log entries match the current filters.')
            : t('No launcher log entries yet. Launch the game once and they will show up here.')}
        </p>
      ) : (
        <ul className="grimoire-card grimoire-card--inset max-h-72 divide-y divide-border/60 overflow-auto">
          {filteredEntries.map((entry, i) => (
            // Log lines carry no id and repeat verbatim, so position is
            // part of the identity.
            <LogRow key={`${i}-${entry.raw}`} entry={entry} />
          ))}
        </ul>
      )}
    </details>
  );
}

function AppearancePanel() {
  const t = useT();
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);

  return (
    <>
      <LanguageControl />
      <TypographyControls />
      <section className="settings-section">
        <fieldset className="flex flex-col gap-2">
          <legend className="font-mono mb-2 text-ash">{t('Density')}</legend>
          {DENSITY_CHOICES.map(({ value, label, hint }) => (
            <label key={value} className="flex cursor-pointer items-start gap-2 text-parchment">
              <input
                type="radio"
                name="density"
                checked={settings.density === value}
                onChange={() => update({ density: value })}
                className="mt-1 accent-crimson"
              />
              <span>
                <span className="font-serif-italic block">{t(label)}</span>
                <span className="font-serif-italic block text-sm text-ash">{t(hint)}</span>
              </span>
            </label>
          ))}
        </fieldset>
      </section>
      <section className="settings-section">
        <label className="flex cursor-pointer items-start gap-3 text-parchment">
          <input
            type="checkbox"
            checked={settings.animations}
            onChange={(e) => update({ animations: e.target.checked })}
            className="mt-1 h-4 w-4 accent-crimson"
          />
          <span>
            <span className="font-mono text-sm flex items-center gap-2">
              {t('Animate the interface')}
            </span>
            <span className="font-serif-italic mt-1 block text-sm text-ash">
              {t(
                'Page entrances, hover lifts and the button glow. Turn it off for a still interface — useful on a slow machine, or if motion bothers you. If your system already asks for reduced motion, that is honoured whatever this says.',
              )}
            </span>
          </span>
        </label>
      </section>
      <section className="settings-section">
        <label className="flex cursor-pointer items-center gap-3 text-parchment">
          <input
            type="checkbox"
            checked={settings.showNsfw}
            onChange={(e) => update({ showNsfw: e.target.checked })}
            className="h-4 w-4 accent-crimson"
          />
          <span className="font-mono text-sm flex items-center gap-2">
            <EyeOff className="h-4 w-4 text-crimson" />
            {t('Show NSFW content')}
          </span>
        </label>
      </section>
    </>
  );
}

function PrivacyPanel() {
  const t = useT();
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);
  const [answered, setAnswered] = useState(() => privacyChoice() === PRIVACY_REVISION);

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Privacy')}</h3>
      <div className="space-y-4">
        {(Object.keys(REPORT_CHOICES) as Array<keyof typeof REPORT_CHOICES>).map((key) => {
          const { label, detail, Icon } = REPORT_CHOICES[key];
          return (
            <label key={key} className="flex cursor-pointer items-start gap-3 text-parchment">
              <input
                type="checkbox"
                // Shows what is actually sent: a switch stored by an older
                // build reads as off until the privacy dialog is answered.
                checked={answered && settings[key]}
                onChange={(e) => {
                  // A switch flipped here is an answer too. The other one
                  // keeps what is actually sent, which is off before an answer.
                  update({
                    crashReports: answered && settings.crashReports,
                    usageReports: answered && settings.usageReports,
                    [key]: e.target.checked,
                  });
                  recordPrivacyChoice(PRIVACY_REVISION);
                  setAnswered(true);
                }}
                className="mt-1 h-4 w-4 accent-crimson"
              />
              <span>
                <span className="font-mono text-sm flex items-center gap-2">
                  <Icon className="h-4 w-4 text-crimson" />
                  {t(label)}
                </span>
                <span className="font-serif-italic mt-1 block text-sm text-ash">{t(detail)}</span>
              </span>
            </label>
          );
        })}
        {/* Not part of the privacy dialog: nothing reaches RSMM's servers.
            It only talks to the Discord app on this computer. */}
        <label className="flex cursor-pointer items-start gap-3 text-parchment">
          <input
            type="checkbox"
            checked={settings.discordPresence}
            onChange={(e) => update({ discordPresence: e.target.checked })}
            className="mt-1 h-4 w-4 accent-crimson"
          />
          <span>
            <span className="font-mono text-sm flex items-center gap-2">
              <DiscordIcon className="h-4 w-4 text-[#5865F2]" />
              {t('Show on Discord')}
            </span>
            <span className="font-serif-italic mt-1 block text-sm text-ash">
              {t(
                'Your Discord friends see that you are using RSMM, whether you are playing modded or vanilla, for how long, and how many mods are enabled. No mod or profile names. RSMM talks only to the Discord app on this computer; nothing is sent to RSMM.',
              )}
            </span>
          </span>
        </label>
      </div>
    </section>
  );
}

const LOG_LEVEL_TONE: Record<LauncherLogEntry['level'], string> = {
  info: 'border-border text-smoke',
  warn: 'border-gilt/60 text-gilt',
  error: 'border-crimson/70 bg-crimson/15 text-parchment',
  other: 'border-border text-smoke',
};

/** One launcher-log line: local time, level chip, message, and the JSON
 * context tucked behind a disclosure so a busy line stays one row tall. */
function LogRow({ entry }: { entry: LauncherLogEntry }) {
  const t = useT();
  return (
    <li className="px-3 py-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="font-mono shrink-0 text-xs text-ash">
          {entry.at ? new Date(entry.at).toLocaleTimeString(t.tag) : '—'}
        </span>
        <span
          className={`font-mono shrink-0 border px-1.5 py-[1px] text-xs ${LOG_LEVEL_TONE[entry.level]}`}
        >
          {entry.level}
        </span>
        <span className="min-w-0 break-words text-sm text-parchment/90">{entry.message}</span>
      </div>
      {entry.context ? (
        <details className="mt-1">
          <summary className="font-mono cursor-pointer text-xs text-ash hover:text-parchment">
            {t('context')}
          </summary>
          <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap font-mono text-xs text-ash">
            {entry.context}
          </pre>
        </details>
      ) : null}
    </li>
  );
}

/**
 * UI language.
 *
 * Lives beside typeface because it is the same kind of setting — how the app
 * reads — and because switching it is instant: every component holds a `t` from
 * `useT()`, which is subscribed to this value, so there is nothing to restart.
 */
function LanguageControl() {
  const t = useT();
  const language = useApp((s) => s.settings.language);
  const update = useApp((s) => s.updateSettings);

  return (
    <section className="settings-section">
      <fieldset className="flex flex-col gap-2">
        <legend className="font-mono mb-2 text-ash">{t('Language')}</legend>
        <div className="settings-choices">
          {LOCALE_CHOICES.map((choice: Locale) => {
            const meta = LOCALES[choice];
            const active = language === choice;
            return (
              <label key={choice} className="settings-choice" data-selected={active}>
                <input
                  type="radio"
                  name="language"
                  checked={active}
                  onChange={() => update({ language: choice })}
                  className="mt-1 accent-crimson"
                />
                <span className="min-w-0">
                  {/* The native name is never translated — someone looking for
                    their own language looks for it written their way. */}
                  <span className="block text-parchment" lang={meta.tag}>
                    {meta.native}
                  </span>
                  <span className="font-serif-italic block text-sm text-ash">
                    {t(meta.english)}
                  </span>
                </span>
              </label>
            );
          })}
        </div>
        <p className="font-serif-italic text-sm text-ash">
          {t(
            'Applies immediately. Text that comes from the rsmm command-line tool, from a mod, or from the game itself stays in its own language.',
          )}
        </p>
      </fieldset>
    </section>
  );
}

/** Typeface + UI scale. Both are written straight to CSS vars on <html> by
 * `applyAppearance` (subscribed in main.tsx), so every change previews live
 * across the whole app — this panel only edits the stored values. */
function TypographyControls() {
  const t = useT();
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);
  const font = normalizeFont(settings.fontFamily);
  const scale = normalizeFontScale(settings.fontScale);
  const isDefault = font === DEFAULT_FONT && scale === DEFAULT_FONT_SCALE;

  return (
    <section className="settings-section space-y-6">
      <fieldset className="flex flex-col gap-2">
        <legend className="font-mono mb-2 text-ash">{t('Font')}</legend>
        <div className="settings-choices">
          {FONT_CHOICES.map((choice) => {
            const preset = FONT_PRESETS[choice];
            const active = font === choice;
            return (
              <label key={choice} className="settings-choice" data-selected={active}>
                <input
                  type="radio"
                  name="font-family"
                  checked={active}
                  onChange={() => update({ fontFamily: choice })}
                  className="mt-1 accent-crimson"
                />
                <span className="min-w-0">
                  <span className="block text-parchment" style={{ fontFamily: preset.vars.body }}>
                    {t(preset.label)}
                  </span>
                  <span className="font-serif-italic block text-sm text-ash">{t(preset.hint)}</span>
                </span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <div>
        <div className="mb-2 flex items-center justify-between gap-3">
          <span className="font-mono text-ash">{t('Font size')}</span>
          <span className="font-mono text-parchment">{scale}%</span>
        </div>
        <input
          type="range"
          min={MIN_FONT_SCALE}
          max={MAX_FONT_SCALE}
          step={5}
          value={scale}
          aria-label={t('UI font size')}
          onChange={(e) => update({ fontScale: normalizeFontScale(e.target.value) })}
          className="w-full accent-crimson"
        />
        <div className="font-mono mt-1 flex justify-between text-xs text-ash">
          <span>{MIN_FONT_SCALE}%</span>
          <span>100%</span>
          <span>{MAX_FONT_SCALE}%</span>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 py-2">
        {/* A pangram: it exists to show the typeface, so each language wants
            its own specimen rather than a literal translation. */}
        <p className="font-serif-italic min-w-0 text-ash">
          {t('The quick brown fox jumps over the lazy dog — 0123456789')}
        </p>
        <button
          type="button"
          disabled={isDefault}
          onClick={() => update({ fontFamily: DEFAULT_FONT, fontScale: DEFAULT_FONT_SCALE })}
          className="shrink-0 border border-border px-3 py-1.5 text-sm text-ash hover:border-gilt/50 hover:text-parchment disabled:opacity-40 disabled:hover:border-border disabled:hover:text-ash"
        >
          {t('Reset')}
        </button>
      </div>
    </section>
  );
}

/**
 * Software-rendering escape hatch.
 *
 * A machine blue-screened with VIDEO_SCHEDULER_INTERNAL_ERROR (bug check
 * 0x119) with a mod page open: a display-driver fault raised by the Windows
 * video scheduler. The app cannot cause that on its own — it can only submit
 * GPU work a broken driver mishandles — but "update your driver" is a poor
 * only-answer, so this turns the app's GPU usage off entirely.
 *
 * The renderer is chosen when the webview process starts, so the change lands
 * on the next launch. Saying that plainly beats a toggle that appears to do
 * nothing.
 */
function GraphicsPanel() {
  const t = useT();
  const [disabled, setDisabled] = useState<boolean | null>(null);
  const [pending, setPending] = useState(false);
  const [restartNeeded, setRestartNeeded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    invoke<boolean>('gpu_acceleration_disabled')
      .then((v) => {
        if (alive) setDisabled(v);
      })
      .catch(() => {
        if (alive) setDisabled(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const toggle = async () => {
    if (disabled === null || pending) return;
    setPending(true);
    setError(null);
    try {
      const next = await invoke<boolean>('set_gpu_acceleration_disabled', { disabled: !disabled });
      setDisabled(next);
      setRestartNeeded(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPending(false);
    }
  };

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Graphics')}</h3>
      <p className="font-serif-italic text-ash mb-3">
        <TParts
          text={t(
            'RSMM draws through your GPU like any browser window. If your machine crashes, freezes or blue-screens while RSMM is open — especially with a display-driver bug check such as {code} — switch this on to render in software instead. Update your GPU driver as well; that is the real fix.',
          )}
          parts={{ code: <span className="font-mono">VIDEO_SCHEDULER_INTERNAL_ERROR</span> }}
        />
      </p>
      <label className="flex items-center gap-3">
        <input
          type="checkbox"
          checked={disabled === true}
          disabled={disabled === null || pending}
          onChange={() => void toggle()}
          className="h-4 w-4 accent-crimson"
        />
        <span className="text-parchment">{t('Disable GPU acceleration (software rendering)')}</span>
      </label>
      {restartNeeded ? (
        <p className="font-mono mt-3 text-sm text-gilt">
          {t('Restart RSMM for this to take effect.')}
        </p>
      ) : null}
      {error ? (
        <p className="font-mono mt-3 text-sm text-crimson" role="alert">
          {error}
        </p>
      ) : null}
    </section>
  );
}

/** Loader feature flags. The native loader reads these from a JSON file next
 * to winhttp.dll (so they work on native Windows too, where Steam launch
 * options cannot set environment variables). Only flags the bridge marks
 * `safe` are togglable here; locked ones are shown greyed-out with the reason. */
/**
 * Play through a community-hosted backend instead of the official servers.
 *
 * A front end for `rsmm backend`: saving runs the CLI command, which also
 * installs a loader able to redirect and removes a leftover `setx
 * RSMM_BACKEND_URL`. Before this existed, a tester needed `setx`, a Steam
 * restart, `update-loader`, `install-loader` and a log hunt, across cmd and
 * PowerShell, and still gave up.
 */
function OnlineServerPanel() {
  const t = useT();
  const toast = useToast();
  const [state, setState] = useState<BackendState | null>(null);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState<'save' | 'off' | 'check' | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getBackend().then(
      (res) => {
        if (cancelled) return;
        setState(res);
        setDraft(res?.url ?? '');
      },
      () => {
        if (!cancelled) setLoadFailed(true);
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const run = async (kind: 'save' | 'off' | 'check') => {
    setBusy(kind);
    try {
      const res =
        kind === 'save'
          ? await setBackend(draft.trim())
          : kind === 'off'
            ? await clearBackend()
            : await getBackend({ checkServer: true });
      if (!res?.ok) {
        toast.push(res?.error ?? t('Could not save the server address.'), 'error');
        return;
      }
      setState(res);
      setDraft(res.url ?? '');
      if (kind === 'save') toast.push(t('Server saved. Start the game to play on it.'), 'success');
      if (kind === 'off') toast.push(t('Back to the official servers.'), 'success');
    } catch {
      toast.push(t('Could not save the server address.'), 'error');
    } finally {
      setBusy(null);
    }
  };

  const server = state?.server ?? null;
  const unchanged = draft.trim() === (state?.url ?? '');

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Online server')}</h3>
      <p className="font-serif-italic text-ash mb-3">
        {t(
          'Play online through a community-hosted server instead of the official one. Paste the address the host gave you; it is used from the next game start.',
        )}
      </p>
      {loadFailed || (state && !state.ok) ? (
        <p className="font-mono text-sm text-ash">
          {t('Set your game install path under General first.')}
        </p>
      ) : !state ? (
        <p className="font-mono text-sm text-ash">{t('Loading…')}</p>
      ) : (
        <div className="space-y-3">
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (draft.trim()) run('save').catch(() => undefined);
            }}
          >
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="http://host:8090"
              aria-label={t('Server address')}
              spellCheck={false}
              className="field-grim font-mono min-w-56 flex-1 text-sm"
            />
            <Button
              type="submit"
              size="sm"
              variant="primary"
              disabled={busy !== null || !draft.trim() || unchanged}
            >
              {busy === 'save' ? t('Saving…') : t('Use this server')}
            </Button>
            {state.url ? (
              <>
                <Button
                  type="button"
                  size="sm"
                  disabled={busy !== null}
                  onClick={() => run('check').catch(() => undefined)}
                >
                  {busy === 'check' ? t('Checking…') : t('Check server')}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={busy !== null}
                  onClick={() => run('off').catch(() => undefined)}
                >
                  {t('Use official servers')}
                </Button>
              </>
            ) : null}
          </form>
          {busy === 'save' ? (
            <p className="font-serif-italic text-sm text-ash">
              {t('Installing the loader if it is missing or too old — this can take a minute.')}
            </p>
          ) : null}

          <div className="flex flex-wrap gap-2">
            <StatusChip
              label={t('Playing on')}
              state="ok"
              okText={state.url ?? t('official servers')}
              missingText=""
            />
            <StatusChip
              label={t('Loader')}
              state={state.loaderCanRedirect ? 'ok' : 'missing'}
              okText={t('ready')}
              missingText={t('not ready — saving an address installs it')}
            />
            {server ? (
              <StatusChip
                label={t('Server')}
                state={server.reachable && !server.advertisesLoopback ? 'ok' : 'missing'}
                okText={t('reachable')}
                missingText={server.reachable ? t('misconfigured') : t('not reachable')}
              />
            ) : null}
          </div>

          {state.gameDir ? (
            <p className="font-mono text-xs text-ash">
              {t('Game folder: {path}', { path: state.gameDir })}
            </p>
          ) : null}

          {state.invalid ? (
            <p className="font-mono text-sm text-crimson">
              {t('The loader ignores the saved address: {reason}', { reason: state.invalid })}
            </p>
          ) : null}
          {state.envOverride ? (
            <p className="font-mono text-sm text-crimson">
              {t(
                'The RSMM_BACKEND_URL environment variable ({value}) overrides this setting. Saving an address removes it if it was set with setx — then restart Steam.',
                { value: state.envOverride },
              )}
            </p>
          ) : null}
          {server && !server.reachable ? (
            <p className="font-mono text-sm text-crimson">
              {t('No answer from the server: {error}. Is it running?', {
                error: server.error ?? '',
              })}
            </p>
          ) : null}
          {server?.advertisesLoopback ? (
            <p className="font-mono text-sm text-crimson">
              {t(
                'The server answers, but tells players to connect to localhost — its publicIp is not set. Tell the host.',
              )}
            </p>
          ) : null}

          {state.url && state.logModified ? (
            <div>
              <p className="font-mono text-xs uppercase text-ash">
                {t('Last launch ({when})', {
                  when: new Date(state.logModified * 1000).toLocaleString(),
                })}
              </p>
              {state.logLines?.length ? (
                <pre className="font-mono mt-1 whitespace-pre-wrap break-all text-xs text-parchment">
                  {state.logLines.join('\n')}
                </pre>
              ) : (
                <p className="font-serif-italic mt-1 text-sm text-ash">
                  {t('That launch did not use a server address. Start the game again.')}
                </p>
              )}
            </div>
          ) : null}

          {state.output ? (
            <details>
              <summary className="cursor-pointer font-mono text-xs text-ash">
                {t('What was done')}
              </summary>
              <pre className="font-mono mt-1 whitespace-pre-wrap break-all text-xs text-ash">
                {state.output}
              </pre>
            </details>
          ) : null}
        </div>
      )}
    </section>
  );
}

function LoaderFlagsPanel() {
  const t = useT();
  const [available, setAvailable] = useState<LoaderFlag[]>([]);
  const [enabled, setEnabled] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [loaderInstalled, setLoaderInstalled] = useState<boolean | null>(null);
  const [launchOptionsPresent, setLaunchOptionsPresent] = useState<boolean | null | undefined>(
    undefined,
  );
  const toast = useToast();

  useEffect(() => {
    let cancelled = false;
    getLoaderFlags().then(
      (res) => {
        if (cancelled) return;
        if (!res) {
          setUnavailable(true);
        } else {
          setAvailable(res.available ?? []);
          setEnabled(new Set(res.enabled ?? []));
          setUnavailable(!res.gameDir);
          setLoaderInstalled(res.loaderInstalled ?? null);
          // The Proton prefix override does the same job and needs no Steam edit.
          setLaunchOptionsPresent(res.prefixOverride ? true : res.launchOptionsPresent);
        }
        setLoading(false);
      },
      () => {
        if (cancelled) return;
        setUnavailable(true);
        setLoading(false);
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const toggle = async (flag: LoaderFlag, on: boolean) => {
    if (!flag.safe) return;
    const next = new Set(enabled);
    if (on) next.add(flag.name);
    else next.delete(flag.name);
    setEnabled(next); // optimistic
    setSaving(flag.name);
    try {
      const res = await setLoaderFlags([...next]);
      if (res?.ok) {
        setEnabled(new Set(res.enabled ?? []));
      } else {
        setEnabled(enabled); // revert
        toast.push(res?.error ?? t('Could not save loader flags.'), 'error');
      }
    } catch {
      setEnabled(enabled); // revert
      toast.push(t('Could not save loader flags.'), 'error');
    } finally {
      setSaving(null);
    }
  };

  return (
    <section className="settings-section">
      <h3 className="mb-4 settings-section-title text-parchment">{t('Loader features')}</h3>
      <p className="font-serif-italic text-ash mb-3">
        {t(
          "Opt-in hooks the script loader installs at launch. Off by default — most mods don't need them. Changes take effect next time you launch Modded.",
        )}
      </p>
      {!loading && !unavailable ? (
        <div className="mb-4 flex flex-wrap gap-2">
          <StatusChip
            label={t('Loader DLL')}
            state={loaderInstalled === null ? 'unknown' : loaderInstalled ? 'ok' : 'missing'}
            okText={t('installed')}
            missingText={t('not installed — launch Modded once')}
          />
          {launchOptionsPresent !== null && launchOptionsPresent !== undefined ? (
            <StatusChip
              label={t('Launch options')}
              state={launchOptionsPresent ? 'ok' : 'missing'}
              okText={t('winhttp override set')}
              missingText={t('missing — launch Modded for the fix')}
            />
          ) : null}
        </div>
      ) : null}
      {loading ? (
        <p className="font-mono text-sm text-ash">{t('Loading…')}</p>
      ) : unavailable ? (
        <p className="font-mono text-sm text-ash">
          {t(
            'Set your game install path under General, then reopen Settings to manage loader features.',
          )}
        </p>
      ) : (
        <ul className="space-y-3">
          {available.map((flag) => {
            const on = enabled.has(flag.name);
            return (
              <li
                key={flag.name}
                className="flex items-start justify-between gap-4 border border-border px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span id={`flag-${flag.name}-label`} className="font-mono text-parchment">
                      {flag.label}
                    </span>
                    {!flag.safe ? (
                      <MonoTag tone="crimson" className="uppercase">
                        {t('locked')}
                      </MonoTag>
                    ) : null}
                  </div>
                  <p
                    id={`flag-${flag.name}-description`}
                    className="font-serif-italic mt-0.5 text-sm text-ash"
                  >
                    {flag.description}
                  </p>
                </div>
                {/* The <label> wraps only the input, and the name sits in a
                    sibling above — so every one of these announced as a bare
                    "checkbox, unchecked". Point at the existing text instead
                    of duplicating it. */}
                <label className="flex shrink-0 cursor-pointer items-center gap-2 pt-0.5">
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={!flag.safe || saving === flag.name}
                    onChange={(e) => toggle(flag, e.target.checked).catch(() => undefined)}
                    aria-labelledby={`flag-${flag.name}-label`}
                    aria-describedby={`flag-${flag.name}-description`}
                    className="h-4 w-4 accent-crimson disabled:opacity-40"
                  />
                </label>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

function StatusChip({
  label,
  state,
  okText,
  missingText,
}: {
  label: string;
  state: 'ok' | 'missing' | 'unknown';
  okText: string;
  missingText: string;
}) {
  const t = useT();
  const tone =
    state === 'ok'
      ? 'border-gilt/50 text-gilt'
      : state === 'missing'
        ? 'border-crimson/60 text-crimson'
        : 'border-border text-ash';
  const detail = state === 'ok' ? okText : state === 'missing' ? missingText : t('unknown');
  return (
    <span className={`font-mono inline-flex items-center gap-1.5 border px-2 py-1 text-xs ${tone}`}>
      <span className="text-parchment">{label}:</span>
      <span>{detail}</span>
    </span>
  );
}

/** Lightweight syntactic check. A non-empty path that doesn't smell
 * like a URL or shell metacharacter blob is good enough for inline UI
 * feedback; the real existence check happens when the sidecar tries to
 * read from it. */
/** `label` arrives already translated from the call site. */
function validateDirPath(raw: string, label: string): string | null {
  const v = (raw ?? '').trim();
  if (!v) return null;
  for (const ch of v) {
    const code = ch.codePointAt(0);
    if (code !== undefined && code < 0x20) {
      return tr('{label} contains control characters.', { label });
    }
  }
  if (v.includes('://')) {
    return tr('{label} must be a filesystem path, not a URL.', { label });
  }
  return null;
}

/** How long typing pauses before the value reaches the store. */
const COMMIT_DEBOUNCE_MS = 300;

/**
 * A settings text field.
 *
 * The input is driven from local state and only reaches the store on a pause
 * or on blur. Wiring `onChange` straight through meant every keystroke
 * replaced the `settings` object, which makes the persist middleware
 * synchronously `JSON.stringify` the WHOLE store — every profile and load
 * order — and re-run `applyAppearance` + `setLocale` from the subscription in
 * main.tsx. A 40-character path was 40 of those.
 *
 * The store still wins when the value changes from somewhere else (an import,
 * a reset, the folder picker), which is what the sync effect is for; it skips
 * while the field has focus so a late commit cannot yank the caret.
 */
function Field({
  label,
  value = '',
  placeholder,
  onChange,
  validate,
}: {
  label: string;
  value?: string;
  placeholder?: string;
  onChange: (v: string) => void;
  validate?: (v: string) => string | null;
}) {
  const [draft, setDraft] = useState(value);
  const focused = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useEffect(() => {
    if (!focused.current) setDraft(value);
  }, [value]);

  // Whatever is still pending when the field unmounts (a tab switch) must
  // land — losing a typed path because the panel closed is worse than an
  // extra write.
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  const commit = (next: string) => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    if (next !== value) onChangeRef.current(next);
  };

  const error = validate ? validate(draft) : null;
  return (
    <label className="mb-3 block">
      <span className="font-mono mb-1 block text-ash">{label}</span>
      <input
        value={draft}
        onFocus={() => {
          focused.current = true;
        }}
        onChange={(e) => {
          const next = e.target.value;
          setDraft(next);
          if (timer.current) clearTimeout(timer.current);
          timer.current = setTimeout(() => commit(next), COMMIT_DEBOUNCE_MS);
        }}
        onBlur={(e) => {
          focused.current = false;
          commit(e.target.value);
        }}
        placeholder={placeholder}
        className="field-grim font-mono w-full"
        aria-invalid={error ? true : undefined}
      />
      {error ? (
        <span className="font-mono mt-1 block text-sm text-crimson" role="alert">
          {error}
        </span>
      ) : null}
    </label>
  );
}

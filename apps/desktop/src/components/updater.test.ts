import { useEffect } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { checkForUpdate } from '../lib/updater';

vi.mock('react', async (importOriginal) => ({
  ...(await importOriginal<typeof import('react')>()),
  useEffect: vi.fn(),
  useState: (initial: unknown) => [initial, vi.fn()],
}));
vi.mock('../lib/i18n-react', () => ({ useT: () => (text: string) => text }));
vi.mock('../lib/launcher-log', () => ({ appendLauncherLog: vi.fn() }));
vi.mock('../lib/updater', () => ({
  checkForUpdate: vi.fn(),
  getInstallTarget: async () => null,
}));

async function renderStartupEffect() {
  const { UpdaterBanner } = await import('./updater');
  UpdaterBanner();
  const effect = vi.mocked(useEffect).mock.lastCall?.[0];
  if (!effect) throw new Error('UpdaterBanner did not register a startup effect');
  return effect;
}

describe('launcher updates at startup', () => {
  let mount: Awaited<ReturnType<typeof renderStartupEffect>>;

  beforeEach(async () => {
    vi.resetModules();
    vi.clearAllMocks();
    mount = await renderStartupEffect();
    vi.useFakeTimers();
    vi.stubGlobal('window', globalThis);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it('checks and downloads once on a normal launch, including Strict Mode effect replay', async () => {
    vi.stubEnv('MODE', 'production');
    const apply = vi.fn().mockResolvedValue(undefined);
    vi.mocked(checkForUpdate).mockResolvedValue({
      currentVersion: '6.2.0',
      version: '6.3.0',
      apply,
    });
    mount()?.();
    const cleanup = mount();

    await vi.advanceTimersByTimeAsync(1499);
    expect(checkForUpdate).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(checkForUpdate).toHaveBeenCalledTimes(1);
    expect(apply).toHaveBeenCalledTimes(1);

    cleanup?.();
    mount();
    await vi.advanceTimersByTimeAsync(1500);
    expect(checkForUpdate).toHaveBeenCalledTimes(1);
  });

  it('skips the startup check and releases loader and CLI checks in no-updates mode', async () => {
    vi.stubEnv('MODE', 'no-updates');
    const { getAppUpdateBusy, whenAppUpdateIdle } = await import('../lib/channel-status');
    const waiting = whenAppUpdateIdle(30_000);
    mount();

    expect(getAppUpdateBusy()).toBe(false);
    await waiting;
    await vi.advanceTimersByTimeAsync(1500);
    expect(checkForUpdate).not.toHaveBeenCalled();
  });
});

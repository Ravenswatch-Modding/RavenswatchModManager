import { beforeEach, describe, expect, it, vi } from 'vitest';

const updateLoader = vi.fn();
vi.mock('./rsmm', () => ({
  cliChannel: vi.fn(),
  formatBytes: String,
  updateCli: vi.fn(),
  updateLoader: (...a: unknown[]) => updateLoader(...a),
}));

import {
  breakingNotice,
  describeBreaking,
  getChannelPhases,
  resetChannelPhases,
  trackLoaderUpdate,
} from './channel-status';

const BREAKING = [
  {
    target: 'R.old',
    kind: 'r' as const,
    effect: 'load_error' as const,
    replacement: 'R.new',
    loader_version: 7,
  },
];
const AVAILABLE = { ok: true, status: 'update_available' as const, remoteVersion: 7 };
const UPDATED = { ok: true, status: 'updated' as const, installedVersion: 7 };

beforeEach(() => {
  updateLoader.mockReset();
  resetChannelPhases();
});

describe('breaking-change notice', () => {
  it('words each item like `rsmm update-loader`', () => {
    expect(describeBreaking(BREAKING)).toEqual([
      '! breaking: R.old (load error) -> R.new (loader v7)',
    ]);
    expect(breakingNotice(BREAKING)).toBe(
      'Breaking changes for mods in this update:\n! breaking: R.old (load error) -> R.new (loader v7)',
    );
  });
});

describe('trackLoaderUpdate with breaking items', () => {
  it('installs only after the user accepts', async () => {
    updateLoader.mockImplementation(async (o?: { checkOnly?: boolean }) =>
      o?.checkOnly ? { ...AVAILABLE, breaking: BREAKING } : UPDATED,
    );
    const confirmBreaking = vi.fn(async () => true);
    const r = await trackLoaderUpdate({ confirmBreaking });
    expect(confirmBreaking).toHaveBeenCalledWith(BREAKING);
    expect(updateLoader).toHaveBeenCalledTimes(2);
    expect(r?.status).toBe('updated');
  });

  it('does not install when the user declines, and returns the check', async () => {
    updateLoader.mockResolvedValue({ ...AVAILABLE, breaking: BREAKING });
    const r = await trackLoaderUpdate({ confirmBreaking: async () => false });
    expect(updateLoader).toHaveBeenCalledTimes(1);
    expect(updateLoader).toHaveBeenCalledWith({ checkOnly: true });
    expect(r?.status).toBe('update_available');
    expect(getChannelPhases().loader.kind).toBe('idle');
  });

  it('does not install in the background, where nobody can be asked', async () => {
    updateLoader.mockResolvedValue({ ...AVAILABLE, breaking: BREAKING });
    const r = await trackLoaderUpdate();
    expect(updateLoader).toHaveBeenCalledTimes(1);
    expect(r?.breaking).toEqual(BREAKING);
  });

  it('installs an update without breaking items and never asks', async () => {
    updateLoader.mockImplementation(async (o?: { checkOnly?: boolean }) =>
      o?.checkOnly ? AVAILABLE : UPDATED,
    );
    const confirmBreaking = vi.fn(async () => false);
    const r = await trackLoaderUpdate({ confirmBreaking });
    expect(confirmBreaking).not.toHaveBeenCalled();
    expect(r?.status).toBe('updated');
  });
});

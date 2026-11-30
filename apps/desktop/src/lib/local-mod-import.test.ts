import { QueryClient } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { invoke, installLocalMod, listLocalModsForProfile, inTauri } = vi.hoisted(() => ({
  invoke: vi.fn(),
  installLocalMod: vi.fn(),
  listLocalModsForProfile: vi.fn(),
  inTauri: vi.fn(() => true),
}));
vi.mock('@tauri-apps/api/core', () => ({ invoke }));
vi.mock('./platform', () => ({ inTauri, getPlatform: () => 'linux' }));
vi.mock('./rsmm', () => ({ installLocalMod, listLocalModsForProfile }));
import { useApp } from '../store';
import { importLocalMod } from './local-mod-import';
import { localModsQueryOptions } from './local-mods-query';
import type { LocalMod } from './rsmm';

let client: QueryClient;

const listed = (id: string): LocalMod => ({
  id,
  slug: id,
  name: id,
  version: '1.0.0',
  author: null,
  summary: null,
  license: null,
  tags: [],
  enabled: false,
  path: `/mods/${id}`,
  dependencies: {},
  writes: [],
});

beforeEach(() => {
  vi.resetAllMocks();
  client = new QueryClient({ defaultOptions: { queries: { gcTime: Number.POSITIVE_INFINITY } } });
  inTauri.mockReturnValue(true);
  useApp.setState({
    profiles: ['default', 'other'].map((id) => ({
      id,
      name: id,
      loadOrder: [],
      disabled: new Set<string>(),
      createdAt: '',
    })),
    activeProfileId: 'default',
    installed: [],
    localMods: {},
  });
});

afterEach(() => client.clear());

describe('local mod import', () => {
  it('cancelling the picker does not install or change the profile', async () => {
    invoke.mockResolvedValue(null);
    expect(await importLocalMod('default', client)).toBeNull();
    expect(installLocalMod).not.toHaveBeenCalled();
    expect(listLocalModsForProfile).not.toHaveBeenCalled();
    expect(useApp.getState().installed).toEqual([]);
  });

  it('uses the captured profile even if the active profile changes during selection', async () => {
    invoke.mockImplementation(async () => {
      useApp.setState({ activeProfileId: 'other' });
      return '/tmp/my mod.zip';
    });
    installLocalMod.mockResolvedValue({ ok: true, slug: 'local-mod', name: 'Local Mod' });
    listLocalModsForProfile.mockResolvedValue(null);
    expect(await importLocalMod('default', client)).toBe('Local Mod');
    expect(installLocalMod).toHaveBeenCalledWith('/tmp/my mod.zip', 'default');
    expect(listLocalModsForProfile).toHaveBeenCalledWith('default');
    expect(useApp.getState().profiles.find((p) => p.id === 'default')?.loadOrder).toEqual([
      'local-mod',
    ]);
    expect(useApp.getState().profiles.find((p) => p.id === 'other')?.loadOrder).toEqual([]);
  });

  it('surfaces rejected archives without adding phantom mods', async () => {
    invoke.mockResolvedValue('/tmp/unsafe.zip');
    installLocalMod.mockResolvedValue({ ok: false, error: 'Archive rejected' });
    await expect(importLocalMod('default', client)).rejects.toThrow('Archive rejected');
    expect(useApp.getState().installed).toEqual([]);
    expect(listLocalModsForProfile).not.toHaveBeenCalled();
  });

  it('keeps a successful install when refreshing its metadata fails', async () => {
    invoke.mockResolvedValue('/tmp/mod.zip');
    installLocalMod.mockResolvedValue({ ok: true, slug: 'local-mod' });
    listLocalModsForProfile.mockRejectedValue(new Error('Refresh failed'));
    expect(await importLocalMod('default', client)).toBe('local-mod');
    expect(useApp.getState().profiles[0]?.loadOrder).toEqual(['local-mod']);
  });

  it('cancels an older folder read and refreshes the Library with the installed mod', async () => {
    let finishOldRead!: (mods: LocalMod[]) => void;
    listLocalModsForProfile.mockReturnValueOnce(
      new Promise<LocalMod[]>((resolve) => {
        finishOldRead = resolve;
      }),
    );
    const oldRead = client.fetchQuery(localModsQueryOptions('default')).catch(() => null);
    invoke.mockResolvedValue('/tmp/mod.zip');
    installLocalMod.mockResolvedValue({ ok: true, slug: 'local-mod' });
    const fresh = [listed('local-mod')];
    listLocalModsForProfile.mockResolvedValueOnce(fresh);
    await importLocalMod('default', client);
    finishOldRead([]);
    await oldRead;
    expect(useApp.getState().installed).toEqual(['local-mod']);
    expect(useApp.getState().localMods['local-mod']?.name).toBe('local-mod');
    expect(useApp.getState().profiles[0]?.loadOrder).toEqual(['local-mod']);
    expect(client.getQueryData(['rsmm', 'list', 'default'])).toEqual(fresh);
  });

  it('reports picker failures and leaves the library intact', async () => {
    invoke.mockRejectedValue(new Error('Picker failed'));
    await expect(importLocalMod('default', client)).rejects.toThrow('Picker failed');
    expect(installLocalMod).not.toHaveBeenCalled();
  });

  it('explains that local imports need the desktop app in a browser', async () => {
    inTauri.mockReturnValue(false);
    await expect(importLocalMod('default', client)).rejects.toThrow('Open the desktop app');
    expect(invoke).not.toHaveBeenCalled();
  });
});

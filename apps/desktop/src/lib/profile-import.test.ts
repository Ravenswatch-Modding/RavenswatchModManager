import { QueryClient } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { installModFromIndex, listLocalModsForProfile } = vi.hoisted(() => ({
  installModFromIndex: vi.fn(),
  listLocalModsForProfile: vi.fn(),
}));
vi.mock('./rsmm', () => ({ installModFromIndex, listLocalModsForProfile }));
import { useApp } from '../store';
import { localModsQueryOptions } from './local-mods-query';
import { importProfileWithMods } from './profile-import';
import type { LocalMod } from './rsmm';

let client: QueryClient;
/** Folder contents per profile id, as the CLI would leave them. */
let folders: Map<string, string[]>;

const listed = (id: string): LocalMod => ({
  id,
  slug: id,
  name: id,
  version: '1.0.0',
  author: null,
  summary: null,
  license: null,
  tags: [],
  enabled: true,
  path: `/mods/${id}`,
  dependencies: {},
  writes: [],
});

const code = (loadOrder: string[], disabled: string[] = []) =>
  btoa(
    JSON.stringify({
      kind: 'rsmm-profile',
      v: 1,
      profile: { name: 'Boss runs', loadOrder, disabled },
    }),
  );

const profileById = (id: string | null | undefined) =>
  useApp.getState().profiles.find((p) => p.id === id);

/** Every download works, except the mods named here. */
function downloads(errors: Record<string, string> = {}) {
  installModFromIndex.mockImplementation(async (slug: string, profileId: string) => {
    if (errors[slug]) return { ok: false, error: errors[slug] };
    folders.set(profileId, [...(folders.get(profileId) ?? []), slug]);
    return { ok: true, slug };
  });
}

beforeEach(() => {
  vi.resetAllMocks();
  client = new QueryClient({ defaultOptions: { queries: { gcTime: Number.POSITIVE_INFINITY } } });
  folders = new Map();
  listLocalModsForProfile.mockImplementation(async (id: string) =>
    (folders.get(id) ?? []).map(listed),
  );
  useApp.setState({
    profiles: ['default', 'other'].map((id) => ({
      id,
      name: id,
      loadOrder: ['mine'],
      disabled: new Set<string>(),
      createdAt: '',
    })),
    activeProfileId: 'other',
    installed: ['mine'],
    localMods: {},
  });
});

afterEach(() => client.clear());

describe('importProfileWithMods', () => {
  it('downloads every mod into the new profile, keeping order and switched-off mods', async () => {
    downloads();
    const progress = vi.fn();
    const result = await importProfileWithMods(
      code(['mod-c', 'mod-a', 'mod-b'], ['mod-a']),
      client,
      progress,
    );

    const profile = profileById(result?.profileId);
    expect(result).toMatchObject({ name: 'Boss runs (imported)', installed: 3, failed: [] });
    expect(folders.get(profile?.id ?? '')).toEqual(['mod-c', 'mod-a', 'mod-b']);
    expect(profile?.loadOrder).toEqual(['mod-c', 'mod-a', 'mod-b']);
    expect(profile?.disabled).toEqual(new Set(['mod-a']));
    expect(useApp.getState().activeProfileId).toBe(profile?.id);
    expect(Object.keys(useApp.getState().localMods).sort()).toEqual(['mod-a', 'mod-b', 'mod-c']);
    expect(progress).toHaveBeenLastCalledWith({ value: 2, max: 3, slug: 'mod-b' });
  });

  it('carries on past a mod that fails and leaves it out of the profile', async () => {
    downloads({ gone: "mod 'gone' not found in the index" });
    const result = await importProfileWithMods(code(['mod-a', 'gone', 'mod-b'], ['gone']), client);

    expect(result?.installed).toBe(2);
    expect(result?.failed).toEqual([{ id: 'gone', error: "mod 'gone' not found in the index" }]);
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['mod-a', 'mod-b']);
    expect(profileById(result?.profileId)?.disabled.size).toBe(0);
  });

  it('counts a thrown error as one failed mod', async () => {
    downloads();
    installModFromIndex.mockRejectedValueOnce(new Error('timed out'));
    const result = await importProfileWithMods(code(['mod-a', 'mod-b']), client);
    expect(result?.failed).toEqual([{ id: 'mod-a', error: 'timed out' }]);
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['mod-b']);
  });

  it('adds no profile when nothing could be downloaded', async () => {
    downloads({ 'mod-a': 'offline', 'mod-b': 'offline' });
    const result = await importProfileWithMods(code(['mod-a', 'mod-b']), client);
    expect(result).toMatchObject({ profileId: null, installed: 0 });
    expect(result?.failed).toHaveLength(2);
    expect(useApp.getState().profiles.map((p) => p.id)).toEqual(['default', 'other']);
    expect(useApp.getState().activeProfileId).toBe('other');
  });

  it('keeps a mod the last profile also has when the folder is listed mid-import', async () => {
    useApp.getState().syncLocalMods([listed('mod-b')], 'other');
    downloads();
    const install = installModFromIndex.getMockImplementation();
    installModFromIndex.mockImplementation(async (slug: string, profileId: string) => {
      const result = await install?.(slug, profileId);
      // The Library's own listing of the new folder, finishing before mod-b is there.
      if (slug === 'mod-a') await client.fetchQuery(localModsQueryOptions(profileId));
      return result;
    });
    const result = await importProfileWithMods(
      code(['mod-a', 'mod-b', 'mod-c'], ['mod-b']),
      client,
    );
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['mod-a', 'mod-b', 'mod-c']);
    expect(profileById(result?.profileId)?.disabled).toEqual(new Set(['mod-b']));
  });

  it('keeps the profile when every download fails but the user installed a mod into it', async () => {
    installModFromIndex.mockImplementation(async (_slug: string, profileId: string) => {
      folders.set(profileId, ['extra']);
      useApp.getState().installMod('extra', profileId, 'extra');
      return { ok: false, error: 'offline' };
    });
    const result = await importProfileWithMods(code(['mod-a', 'mod-b']), client);
    expect(result).toMatchObject({ installed: 0, failed: [{ id: 'mod-a' }, { id: 'mod-b' }] });
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['extra']);
    expect(useApp.getState().activeProfileId).toBe(result?.profileId);
  });

  it('keeps the profile when only its folder shows what the user added', async () => {
    installModFromIndex.mockImplementation(async (_slug: string, profileId: string) => {
      folders.set(profileId, ['dropped-in']);
      return { ok: false, error: 'offline' };
    });
    const result = await importProfileWithMods(code(['mod-a']), client);
    expect(profileById(result?.profileId)).toBeDefined();
    expect(useApp.getState().installed).toEqual(['dropped-in']);
  });

  it('does not drop a failed mod that the user has put there another way', async () => {
    installModFromIndex.mockImplementation(async (_slug: string, profileId: string) => {
      folders.set(profileId, ['mod-a']);
      return { ok: false, error: 'offline' };
    });
    const result = await importProfileWithMods(code(['mod-a', 'mod-b']), client);
    expect(result).toMatchObject({ installed: 1, failed: [{ id: 'mod-b', error: 'offline' }] });
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['mod-a']);
  });

  it('does not go back to a profile deleted during a failed import', async () => {
    installModFromIndex.mockImplementation(async () => {
      useApp.getState().deleteProfile('other');
      return { ok: false, error: 'offline' };
    });
    await importProfileWithMods(code(['mod-a']), client);
    expect(useApp.getState().profiles.map((p) => p.id)).toEqual(['default']);
    expect(useApp.getState().activeProfileId).toBe('default');
  });

  it('says a failed import was kept when it is the only profile left', async () => {
    installModFromIndex.mockImplementation(async () => {
      useApp.getState().deleteProfile('default');
      useApp.getState().deleteProfile('other');
      return { ok: false, error: 'offline' };
    });
    const result = await importProfileWithMods(code(['mod-a']), client);
    expect(useApp.getState().profiles.map((p) => p.id)).toEqual([result?.profileId]);
    expect(profileById(result?.profileId)?.loadOrder).toEqual([]);
  });

  it('keeps a failed import whose folder cannot be read', async () => {
    downloads({ 'mod-a': 'offline' });
    listLocalModsForProfile.mockRejectedValue(new Error('busy'));
    const result = await importProfileWithMods(code(['mod-a']), client);
    expect(profileById(result?.profileId)).toBeDefined();
  });

  it('never passes an id that is not a store slug to the CLI', async () => {
    downloads();
    const result = await importProfileWithMods(
      code(['--help', '../../evil', 'My Mod', 'mod-a']),
      client,
    );
    expect(installModFromIndex.mock.calls.map(([slug]) => slug)).toEqual(['mod-a']);
    expect(result?.failed.map((f) => f.id)).toEqual(['--help', '../../evil', 'My Mod']);
  });

  it('keeps the downloaded mods when the folder cannot be listed afterwards', async () => {
    downloads({ gone: 'not found' });
    listLocalModsForProfile.mockRejectedValue(new Error('busy'));
    const result = await importProfileWithMods(code(['mod-a', 'gone']), client);
    expect(profileById(result?.profileId)?.loadOrder).toEqual(['mod-a']);
  });

  it('stops downloading once the profile is deleted', async () => {
    installModFromIndex.mockImplementation(async (_slug: string, profileId: string) => {
      useApp.getState().deleteProfile(profileId);
      return { ok: true };
    });
    const result = await importProfileWithMods(code(['mod-a', 'mod-b']), client);
    expect(result).toMatchObject({ profileId: null, installed: 0, failed: [] });
    expect(installModFromIndex).toHaveBeenCalledTimes(1);
    expect(useApp.getState().profiles.map((p) => p.id)).toEqual(['default', 'other']);
  });

  it('imports an empty profile without downloading anything', async () => {
    const result = await importProfileWithMods(code([]), client);
    expect(profileById(result?.profileId)?.name).toBe('Boss runs (imported)');
    expect(installModFromIndex).not.toHaveBeenCalled();
  });

  it('changes nothing for text that is not a profile code', async () => {
    expect(await importProfileWithMods('hello', client)).toBeNull();
    expect(useApp.getState().profiles).toHaveLength(2);
  });
});

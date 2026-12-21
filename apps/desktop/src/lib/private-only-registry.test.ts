import { describe, expect, it, vi } from 'vitest';
import { fetchLibraryMetadata } from './private-only-registry';

describe('fetchLibraryMetadata', () => {
  it('merges server-side labels for exact installed slugs, including legacy tags', async () => {
    const listMods = vi.fn(async ({ slugs }: { slugs: string[]; limit: number }) => ({
      items: [
        { slug: slugs[0] ?? '', category: 'custom-hero' as const, tags: ['private-only'] },
        { slug: slugs[1] ?? '', category: null, tags: ['cheats'] },
        { slug: 'ordinary', category: 'custom-hero' as const, tags: ['private-only'] },
      ],
    }));

    const result = await fetchLibraryMetadata(['mod-b', 'mod-a', 'mod-a'], listMods);

    expect(listMods).toHaveBeenCalledExactlyOnceWith({ slugs: ['mod-a', 'mod-b'], limit: 100 });
    expect(result.privateOnly).toEqual(new Set(['mod-a', 'mod-b']));
    expect(result.categories).toEqual(new Map([['mod-a', 'custom-hero']]));
  });

  it('splits large libraries into bounded requests', async () => {
    const listMods = vi.fn(async (_params: { slugs: string[]; limit: number }) => ({ items: [] }));
    const slugs = Array.from({ length: 51 }, (_, index) => `mod-${index}`);

    await fetchLibraryMetadata(slugs, listMods);

    expect(listMods).toHaveBeenCalledTimes(2);
    expect(listMods.mock.calls[0]?.[0].slugs).toHaveLength(50);
    expect(listMods.mock.calls[1]?.[0].slugs).toHaveLength(1);
  });

  it('skips the API when there are no installed slugs', async () => {
    const listMods = vi.fn(async () => ({ items: [] }));

    expect(await fetchLibraryMetadata([], listMods)).toEqual({
      privateOnly: new Set(),
      categories: new Map(),
    });
    expect(listMods).not.toHaveBeenCalled();
  });
});

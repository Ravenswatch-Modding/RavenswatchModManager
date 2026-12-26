import { describe, expect, it } from 'vitest';
import { REGISTRY_CATEGORIES, detailTags, listingTags } from '../categories';
import { modPatchSchema } from '../mod';

describe('registry categories', () => {
  it('reserves every category key and label, preserving specific tags in order', () => {
    const parents = REGISTRY_CATEGORIES.flatMap(({ id, label }) => [id, label.toUpperCase()]);
    expect(
      detailTags([...parents, ' quality-of-life ', 'custom_hero', 'wolf', ' rework ', 'wolf']),
    ).toEqual(['wolf', 'rework']);
  });

  it('keeps private games separate from the category', () => {
    expect(listingTags(['minimap'], 'cheats')).toEqual(['minimap', 'private-only']);
    expect(listingTags(['hero', ' CHEATS ', 'private games only'], 'custom-hero')).toEqual([
      'hero',
      'private-only',
    ]);
    expect(listingTags(['carmilla'], 'custom-skin')).toEqual(['carmilla']);
  });

  it('allows a protected label on top of the full tag budget', () => {
    const tags = Array.from({ length: 16 }, (_, i) => String(i));
    expect(modPatchSchema.safeParse({ tags: listingTags(tags, 'cheats') }).success).toBe(true);
    expect(modPatchSchema.safeParse({ tags: [...tags, 'extra'] }).success).toBe(false);
  });
});

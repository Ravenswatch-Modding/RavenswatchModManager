import { type ModCategory, modCategorySchema } from './mod';
import { hasPrivateOnlyTag, isPrivateOnlyTag, setPrivateOnlyTag } from './private-only';

export const CATEGORY_LABELS: Record<ModCategory, string> = {
  gameplay: 'Gameplay',
  balance: 'Balance',
  cosmetic: 'Cosmetics',
  qol: 'Quality of life',
  audio: 'Audio',
  difficulty: 'Difficulty',
  speedrun: 'Speedrunning',
  utility: 'Utilities',
  'custom-hero': 'Custom hero',
  'custom-skin': 'Custom skin',
  'gameplay-tools': 'Gameplay tools',
  items: 'Custom items',
  cheats: 'Cheats',
};

export const REGISTRY_CATEGORIES = modCategorySchema.options.map((id) => ({
  id,
  label: CATEGORY_LABELS[id],
}));

export function categoryLabel(id: string | null | undefined) {
  return REGISTRY_CATEGORIES.find((category) => category.id === id)?.label ?? id;
}

function tagKey(tag: string) {
  return tag.toLowerCase().replace(/[\s_-]+/g, '');
}

const categoryNames = new Set([
  'item',
  ...REGISTRY_CATEGORIES.flatMap(({ id, label }) => [tagKey(id), tagKey(label)]),
]);

/** Only listing tags are normalized. Packed manifests may still use legacy tags. */
export function detailTags(tags: readonly string[]) {
  return [
    ...new Set(
      tags
        .map((tag) => tag.trim())
        .filter((tag) => tag && !isPrivateOnlyTag(tag) && !categoryNames.has(tagKey(tag))),
    ),
  ];
}

export function listingTags(tags: readonly string[], category?: ModCategory | null) {
  return setPrivateOnlyTag(detailTags(tags), category === 'cheats' || hasPrivateOnlyTag(tags));
}

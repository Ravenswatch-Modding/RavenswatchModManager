import { type ModCategory, type ModListItem, hasPrivateOnlyTag } from '@rsmm/schemas';

const SLUGS_PER_REQUEST = 50;

type RegistryMod = Pick<ModListItem, 'slug' | 'tags' | 'category'>;
type ListMods = (params: {
  slugs: string[];
  limit: number;
}) => Promise<{ items: RegistryMod[] }>;

/**
 * Resolve current store-side safety labels for installed mods. A registry
 * label can be added after the published archive was built, so local manifest
 * tags alone are not always authoritative for the Library warning.
 */
export async function fetchLibraryMetadata(slugs: readonly string[], listMods: ListMods) {
  const privateOnly = new Set<string>();
  const categories = new Map<string, ModCategory>();
  const uniqueSlugs = [...new Set(slugs.filter(Boolean))].sort();
  if (uniqueSlugs.length === 0) return { privateOnly, categories };
  const requestedSlugs = new Set(uniqueSlugs);
  const batches: string[][] = [];
  for (let index = 0; index < uniqueSlugs.length; index += SLUGS_PER_REQUEST) {
    batches.push(uniqueSlugs.slice(index, index + SLUGS_PER_REQUEST));
  }

  const pages = await Promise.all(batches.map((batch) => listMods({ slugs: batch, limit: 100 })));
  for (const { items } of pages) {
    for (const mod of items) {
      if (!requestedSlugs.has(mod.slug)) continue;
      if (hasPrivateOnlyTag(mod.tags)) privateOnly.add(mod.slug);
      if (mod.category) categories.set(mod.slug, mod.category);
    }
  }
  return { privateOnly, categories };
}

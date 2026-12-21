import type { ModCategory } from '@rsmm/schemas';

// Released desktop clients validate the entire response against the original
// enum. A single unknown category would break Browse, including safety labels.
// Use a query parameter so the CDN caches the two representations separately.
const legacyCategories = new Set([
  'gameplay',
  'balance',
  'cosmetic',
  'qol',
  'audio',
  'difficulty',
  'speedrun',
  'utility',
]);

export function responseCategory(category: ModCategory | null, version?: string) {
  return version === '2' || (category && legacyCategories.has(category)) ? category : null;
}

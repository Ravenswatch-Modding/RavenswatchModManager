-- A db:push installation may already have the check. Reinstate it below.
ALTER TABLE public.mods DROP CONSTRAINT IF EXISTS mods_cheats_private;
--> statement-breakpoint
-- Drizzle runs migrations in a transaction. Rebuild this small enum so the
-- backfill can use the new values before commit (ADD VALUE cannot do that).
ALTER TYPE public.mod_category RENAME TO mod_category_old;
--> statement-breakpoint
CREATE TYPE public.mod_category AS ENUM (
  'gameplay', 'balance', 'cosmetic', 'qol', 'audio', 'difficulty', 'speedrun', 'utility',
  'custom-hero', 'custom-skin', 'gameplay-tools', 'items', 'cheats'
);
--> statement-breakpoint
ALTER TABLE public.mods ALTER COLUMN category TYPE public.mod_category
  USING category::text::public.mod_category;
--> statement-breakpoint
DROP TYPE public.mod_category_old;
--> statement-breakpoint
-- Reviewed public listings. Leave later author edits and unrelated rows alone.
-- A private-only tag never implies a category.
UPDATE public.mods AS m SET category = changes.new_category::public.mod_category
FROM (VALUES
  ('kled', NULL, 'custom-hero'),
  ('dev-toolkit', NULL, 'utility'),
  ('boss-health', NULL, 'qol'),
  ('seeded-runs', NULL, 'gameplay-tools'),
  ('banned-talents', NULL, 'difficulty'),
  ('mute-sounds', NULL, 'audio'),
  ('bloodlust', NULL, 'gameplay'),
  ('unfog-map', NULL, 'cheats'),
  ('update5-backport', NULL, 'utility'),
  ('no-leash', NULL, 'difficulty'),
  ('ghost-mode', NULL, 'gameplay-tools'),
  ('more-choices', 'qol', 'cheats'),
  ('increased-move-speed', 'gameplay', 'cheats'),
  ('bloodwolf', 'gameplay', 'custom-hero'),
  ('camera-control', 'gameplay', 'gameplay-tools'),
  ('shrek-replacement', 'cosmetic', 'custom-skin'),
  ('nocturne-carmilla', 'cosmetic', 'custom-skin'),
  ('melusine_fish', 'cosmetic', 'custom-skin'),
  ('cammy-for-carmilla', 'cosmetic', 'custom-skin'),
  ('fatwolf', 'cosmetic', 'custom-skin'),
  ('metal-legend', 'cosmetic', 'custom-skin'),
  ('raven-blood', 'gameplay', 'items'),
  ('fern_flowers', 'gameplay', 'items'),
  ('draculablade', 'gameplay', 'items'),
  ('raven-tail', 'gameplay', 'items'),
  ('pebbles', 'gameplay', 'items')
) AS changes(slug, old_category, new_category)
WHERE m.slug = changes.slug AND m.category::text IS NOT DISTINCT FROM changes.old_category;
--> statement-breakpoint
-- Remove category IDs and display names from listing tags, leaving the archive
-- and version manifests intact. Preserve the meaning of legacy cheat tags.
WITH cleaned AS (
  SELECT id, ARRAY(
    SELECT tag FROM unnest(tags) AS t(tag)
    WHERE regexp_replace(lower(tag), '[[:space:]_-]+', '', 'g') NOT IN (
      'gameplay','balance','cosmetic','cosmetics','qol','qualityoflife','audio',
      'difficulty','speedrun','speedrunning','utility','utilities','customhero',
      'customskin','gameplaytools','item','items','customitems'
    ) AND lower(btrim(tag)) NOT IN (
      'cheat', 'cheats', 'private-only', 'private only', 'private-games-only', 'private games only'
    )
  ) || CASE WHEN category = 'cheats' OR EXISTS (
    SELECT FROM unnest(tags) AS t(tag) WHERE lower(btrim(tag)) IN (
      'cheat', 'cheats', 'private-only', 'private only', 'private-games-only', 'private games only'
    )
  ) THEN ARRAY['private-only'] ELSE ARRAY[]::text[] END AS new_tags
  FROM public.mods WHERE tags IS NOT NULL OR category = 'cheats'
)
UPDATE public.mods m SET tags = cleaned.new_tags FROM cleaned
WHERE m.id = cleaned.id AND m.tags IS DISTINCT FROM cleaned.new_tags;
--> statement-breakpoint
ALTER TABLE public.mods ADD CONSTRAINT mods_cheats_private CHECK (
  category::text IS DISTINCT FROM 'cheats' OR coalesce('private-only' = ANY(tags), false)
);

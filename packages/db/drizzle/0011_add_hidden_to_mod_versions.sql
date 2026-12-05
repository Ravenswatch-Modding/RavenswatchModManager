-- Match databases managed with db:push as well as migration-only installs.
ALTER TABLE "mod_versions" ADD COLUMN IF NOT EXISTS "hidden" boolean DEFAULT false NOT NULL;

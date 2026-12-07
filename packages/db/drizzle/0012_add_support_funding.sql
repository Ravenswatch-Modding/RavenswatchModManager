-- Match databases managed with db:push as well as migration-only installs.
CREATE TABLE IF NOT EXISTS "support_funding" (
	"year" integer PRIMARY KEY NOT NULL,
	"received_cents" integer NOT NULL,
	"as_of" date NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);

-- Like the other app tables: only rsmm_app (the owner, which bypasses RLS) reads or writes it.
ALTER TABLE "support_funding" ENABLE ROW LEVEL SECURITY;

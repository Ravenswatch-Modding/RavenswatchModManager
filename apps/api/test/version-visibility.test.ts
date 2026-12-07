import { Hono } from 'hono';
import { beforeEach, describe, expect, it, vi } from 'vitest';

process.env.DATABASE_URL ??= 'postgres://user:pass@localhost:5432/db';
process.env.BETTER_AUTH_SECRET ??= 'x'.repeat(32);

const VERSION_ID = '00000000-0000-4000-8000-000000000001';
const state = vi.hoisted(() => ({
  updates: [] as Record<string, unknown>[],
  versionRows: [] as { id: string; ownerId: string | null }[],
}));

function version(v: string, day: number, extra: Record<string, unknown> = {}) {
  return {
    id: `id-${v}`,
    modId: 'mod-id',
    version: v,
    sha256: 'a'.repeat(64),
    sizeBytes: 10,
    manifestJson: {},
    assetUrl: 'https://example.com/a.zip',
    createdAt: new Date(Date.UTC(2026, 0, day)),
    scanStatus: 'clean',
    changelog: null,
    hidden: false,
    ...extra,
  };
}

const mod = {
  id: 'mod-id',
  slug: 'sample',
  ownerId: 'owner',
  takedownStatus: 'active',
  updatedAt: new Date(),
  versions: [version('1.0.0', 1), version('1.1.0', 2), version('1.2.0', 3, { hidden: true })],
};

// A chain that resolves to state.versionRows wherever the route awaits a select.
function selectChain(): unknown {
  const chain = Object.assign(Promise.resolve(state.versionRows), {}) as Record<string, unknown>;
  for (const k of ['from', 'innerJoin', 'where', 'groupBy', 'limit', 'orderBy']) {
    chain[k] = () => chain;
  }
  return chain;
}

vi.mock('@rsmm/db', () => ({
  getDb: () => ({
    query: {
      mods: { findFirst: async () => mod },
      users: { findFirst: async () => null },
    },
    select: () => selectChain(),
    update: () => ({
      set: (values: Record<string, unknown>) => {
        state.updates.push(values);
        return { where: async () => [] };
      },
    }),
  }),
  schema: new Proxy({}, { get: () => new Proxy({}, { get: () => 'col' }) }),
}));
vi.mock('../src/rate-limit.js', () => ({
  createRateLimiter: () => async (_c: unknown, next: () => Promise<void>) => next(),
}));
vi.mock('../src/mod-access.js', () => ({
  canManageMod: async (_mod: unknown, userId: string) =>
    userId === 'owner' || userId === 'coauthor',
}));

const { modsRouter } = await import('../src/routes/mods.js');

function app(userId: string | null) {
  const a = new Hono();
  a.use('*', async (c, next) => {
    c.set('user' as never, (userId ? { id: userId } : null) as never);
    await next();
  });
  a.route('/api/mods', modsRouter);
  return a;
}

function setHidden(userId: string | null, hidden: unknown) {
  return app(userId).request(`/api/mods/versions/${VERSION_ID}/visibility`, {
    method: 'PATCH',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ hidden }),
  });
}

beforeEach(() => {
  state.updates = [];
  state.versionRows = [{ id: 'mod-id', ownerId: 'owner' }];
});

describe('PATCH /versions/:id/visibility', () => {
  it('requires sign-in and a place on the mod team', async () => {
    expect((await setHidden(null, true)).status).toBe(401);
    expect((await setHidden('stranger', true)).status).toBe(403);
    expect(state.updates).toHaveLength(0);
  });

  it('404s an unknown version and 400s a bad body', async () => {
    expect((await setHidden('owner', 'yes')).status).toBe(400);
    state.versionRows = [];
    expect((await setHidden('owner', true)).status).toBe(404);
    expect(state.updates).toHaveLength(0);
  });

  it('lets the owner and co-authors hide and show a version', async () => {
    const res = await setHidden('coauthor', true);
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true, hidden: true });
    expect((await setHidden('owner', false)).status).toBe(200);
    expect(state.updates).toEqual([{ hidden: true }, { hidden: false }]);
  });
});

describe('GET /:slug with a hidden version', () => {
  beforeEach(() => {
    state.versionRows = [];
  });

  it('leaves hidden versions out of the public list and the latest version', async () => {
    const body = (await (await app(null).request('/api/mods/sample')).json()) as {
      mod: { latestVersion: string };
      versions: { version: string }[];
    };
    expect(body.mod.latestVersion).toBe('1.1.0');
    expect(body.versions.map((v) => v.version)).toEqual(['1.1.0', '1.0.0']);
  });

  it('still shows hidden versions, marked, to the mod team', async () => {
    const body = (await (await app('owner').request('/api/mods/sample')).json()) as {
      mod: { latestVersion: string };
      versions: { version: string; hidden: boolean }[];
    };
    expect(body.mod.latestVersion).toBe('1.1.0');
    expect(body.versions[0]).toMatchObject({ version: '1.2.0', hidden: true });
  });
});

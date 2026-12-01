import { beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * Desktop releases up to LAST_UNASKED_VERSION sent reports without asking.
 * Their reports must be answered ok and never written.
 */
process.env.DATABASE_URL ??= 'postgres://user:pass@localhost:5432/db';
process.env.BETTER_AUTH_SECRET ??= 'x'.repeat(32);

const inserts: string[] = [];
const insertChain = () => {
  const done = Promise.resolve([]);
  return Object.assign(done, { onConflictDoUpdate: () => done });
};
vi.mock('@rsmm/db', () => ({
  getDb: () => ({
    select: () => ({
      from: () => ({ where: () => ({ limit: () => Promise.resolve([]) }) }),
    }),
    update: () => ({ set: () => ({ where: () => Promise.resolve([]) }) }),
    insert: (table: string) => ({
      values: () => {
        inserts.push(table);
        return insertChain();
      },
    }),
  }),
  schema: new Proxy({}, { get: (_t, table) => new Proxy({}, { get: () => String(table) }) }),
}));

const { app } = await import('../src/app.js');
const { LAST_UNASKED_VERSION, versionAskedConsent } = await import('../src/routes/telemetry.js');

const post = (path: string, body: unknown) =>
  app.request(`/api/telemetry/${path}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-real-ip': `10.0.0.${inserts.length}` },
    body: JSON.stringify(body),
  });

const bodies = (rsmmVersion: string) => ({
  crash: { rsmmVersion, os: 'windows', errorClass: 'Error', message: 'boom', stacktrace: '' },
  ping: { rsmmVersion, os: 'windows', installId: '7b0c2c4e-6f0a-4d6e-9a43-0d8a9f1c2b3d' },
  run: { rsmmVersion, os: 'windows', ok: true },
});

describe('telemetry version cutoff', () => {
  beforeEach(() => {
    inserts.length = 0;
  });

  it('treats only releases after the cutoff as having asked', () => {
    expect(versionAskedConsent(LAST_UNASKED_VERSION)).toBe(false);
    expect(versionAskedConsent('6.2.0')).toBe(false);
    expect(versionAskedConsent('5.9.9')).toBe(false);
    expect(versionAskedConsent('0.0.0')).toBe(false);
    expect(versionAskedConsent('not-a-version')).toBe(false);
    expect(versionAskedConsent('6.2.2')).toBe(true);
    expect(versionAskedConsent('6.3.0-beta.1')).toBe(true);
    expect(versionAskedConsent('7.0.0')).toBe(true);
  });

  for (const path of ['crash', 'ping', 'run'] as const) {
    it(`drops /${path} from ${LAST_UNASKED_VERSION} and writes it from a later release`, async () => {
      const old = await post(path, bodies(LAST_UNASKED_VERSION)[path]);
      expect(old.status).toBe(200);
      expect(await old.json()).toEqual({ ok: true });
      expect(inserts).toEqual([]);

      const current = await post(path, bodies('6.2.2')[path]);
      expect(current.status).toBe(200);
      expect(inserts).toHaveLength(1);
    });
  }
});

import { createHash, timingSafeEqual } from 'node:crypto';
import { getDb, schema } from '@rsmm/db';
import { lt } from 'drizzle-orm';
import { Hono } from 'hono';
import { cronConfigured, env, supportFundingConfigured } from '../env.js';
import { errString, log } from '../logger.js';
import { drainBatch } from '../scan-service.js';
import type { AppEnv } from '../types.js';
import { recountSupportFundingIfStale } from './support.js';

export const cronRouter = new Hono<AppEnv>();

/**
 * Constant-time string compare for the cron bearer secret.
 *
 * `timingSafeEqual` throws on a length mismatch, and comparing the raw bytes
 * would leak the secret's length through that early return, so both sides are
 * hashed to a fixed 32 bytes first and the digests are what get compared. The
 * previous hand-rolled version bailed on `auth.length === expected.length`
 * before folding characters, which is exactly the leak this avoids — and its
 * `.split('').reduce()` over a UTF-16 string is not constant-time in any case,
 * since V8 short-circuits and the intermediate array allocation is
 * length-dependent.
 */
function timingSafeEqualStr(a: string, b: string): boolean {
  const ha = createHash('sha256').update(a, 'utf8').digest();
  const hb = createHash('sha256').update(b, 'utf8').digest();
  return timingSafeEqual(ha, hb);
}

/**
 * Telemetry retention. The privacy policy states that usage and crash reports
 * are deleted after 12 months, so something has to actually delete them —
 * a stated retention period with no job behind it is a false statement, not a
 * policy. Runs on every scan-drain tick (every 10 minutes); the deletes are
 * no-ops on all but the first tick past each cutoff.
 */
const RETENTION_DAYS = 365;

async function purgeExpiredTelemetry(): Promise<{ runs: number; crashes: number }> {
  const cutoff = new Date(Date.now() - RETENTION_DAYS * 24 * 60 * 60 * 1000);
  const db = getDb();
  const runs = await db
    .delete(schema.telemetryRuns)
    .where(lt(schema.telemetryRuns.createdAt, cutoff))
    .returning({ id: schema.telemetryRuns.id });
  const crashes = await db
    .delete(schema.crashReports)
    .where(lt(schema.crashReports.createdAt, cutoff))
    .returning({ id: schema.crashReports.id });
  await db
    .delete(schema.installPings)
    .where(lt(schema.installPings.day, cutoff.toISOString().slice(0, 10)));
  return { runs: runs.length, crashes: crashes.length };
}

/**
 * Shared-log retention. Every share is stamped with an `expiresAt` at write
 * time and the read path already refuses an expired row, so this is what
 * turns "the link stops working" into "the text is actually gone".
 */
async function purgeExpiredSharedLogs(): Promise<number> {
  const rows = await getDb()
    .delete(schema.sharedLogs)
    .where(lt(schema.sharedLogs.expiresAt, new Date()))
    .returning({ id: schema.sharedLogs.id });
  return rows.length;
}

/**
 * Session retention. Better Auth refuses an expired session but never deletes
 * the row, so its IP address and user-agent would outlive the session forever —
 * the privacy policy says they are deleted when the session expires.
 */
async function purgeExpiredSessions(): Promise<number> {
  const rows = await getDb()
    .delete(schema.sessions)
    .where(lt(schema.sessions.expiresAt, new Date()))
    .returning({ id: schema.sessions.id });
  return rows.length;
}

// How many queue items one cron invocation drains. Each drainOnce holds the
// VirusTotal budget for the length of a scan and bails on a 429, so a small
// batch clears a backlog over successive ticks without blowing the free-tier
// 4-lookups/min limit. Steady-state upload volume is low, so 1 keeps up.
const CRON_DRAIN_MAX = 3;

/**
 * Scheduled scan-queue heartbeat. On serverless the in-process setInterval
 * worker (scan-worker.ts) is torn down between requests, so the only things
 * that advanced the queue were a publish or an owner status-poll — a freshly
 * uploaded version whose VirusTotal analysis wasn't finished at upload time
 * would sit 'pending' forever (hidden by the fail-closed serve gate) once the
 * owner stopped watching. This endpoint gives the queue a drain independent of
 * that. Wired to a Vercel Cron every 10 minutes (apps/api/vercel.json, Pro
 * plan); the GitHub Actions heartbeat that covered for Hobby's once-a-day cap
 * (.github/workflows/scan-drain.yml) is disabled.
 *
 * Auth: Vercel Cron sends `Authorization: Bearer <CRON_SECRET>`. We reject
 * anything else so the endpoint can't be used to trigger scans at will.
 */
cronRouter.get('/scan-drain', async (c) => {
  if (!cronConfigured()) return c.json({ error: 'cron not configured' }, 503);

  const auth = c.req.header('authorization') ?? '';
  const expected = `Bearer ${env.cronSecret}`;
  if (!timingSafeEqualStr(auth, expected)) return c.json({ error: 'unauthorized' }, 401);

  // Retention runs first and independently: a scan-drain failure must not be
  // the reason expired telemetry survives another day.
  let purged = { runs: 0, crashes: 0, sharedLogs: 0 };
  try {
    const t = await purgeExpiredTelemetry();
    purged = { ...purged, ...t };
    if (t.runs || t.crashes) log.info('cron telemetry purge', t);
  } catch (err) {
    log.error('cron telemetry purge failed', { err: errString(err) });
  }
  try {
    purged.sharedLogs = await purgeExpiredSharedLogs();
    if (purged.sharedLogs) log.info('cron shared-log purge', { deleted: purged.sharedLogs });
  } catch (err) {
    log.error('cron shared-log purge failed', { err: errString(err) });
  }
  try {
    const sessions = await purgeExpiredSessions();
    if (sessions) log.info('cron session purge', { deleted: sessions });
  } catch (err) {
    log.error('cron session purge failed', { err: errString(err) });
  }

  try {
    // Forced: this drain is awaited for the whole request, so it can finish a
    // scan, and it must not be blocked by a detached kick the platform froze
    // mid-scan in this instance (see DrainLock in scan-gate.ts).
    const results = await drainBatch(CRON_DRAIN_MAX, { force: true });
    if (results.length) log.info('cron scan-drain', { drained: results });
    await recountSupportFunding();
    return c.json({ ok: true, drained: results.length, results, purged });
  } catch (err) {
    log.error('cron scan-drain failed', { err: errString(err) });
    await recountSupportFunding();
    return c.json({ error: 'drain failed', purged }, 500);
  }
});

/**
 * Recount the hosting-support total when the last recount is over an hour old,
 * in case a webhook was missed. Only a quick database check is awaited; the
 * recount itself runs after the response, so it cannot slow or fail the cron.
 */
async function recountSupportFunding(): Promise<void> {
  if (!supportFundingConfigured()) return;
  try {
    await recountSupportFundingIfStale();
  } catch (err) {
    log.error('cron support funding check failed', { err: errString(err) });
  }
}

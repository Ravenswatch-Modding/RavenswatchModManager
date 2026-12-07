import { date, integer, pgTable, timestamp } from 'drizzle-orm/pg-core';

/**
 * Hosting-support total per calendar year, in USD cents, net of Stripe fees,
 * refunds and disputes. One row per year, rewritten whole on every Stripe
 * webhook and by the cron, so a missed or repeated event cannot drift it.
 * Holds no supporter data: only the sum.
 */
export const supportFunding = pgTable('support_funding', {
  year: integer('year').primaryKey(),
  receivedCents: integer('received_cents').notNull(),
  asOf: date('as_of').notNull(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
  // Matches migration 0012, so db:push never turns row level security off.
}).enableRLS();

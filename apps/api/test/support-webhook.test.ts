import { createHmac } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { fundingRecountReason } from '../src/stripe-funding-event.js';
import { verifyStripeSignature } from '../src/stripe-signature.js';

const secret = 'whsec_test';
const body = '{"type":"charge.succeeded"}';
const now = 1_800_000_000;
const sign = (t: number, payload = body) =>
  createHmac('sha256', secret).update(`${t}.${payload}`).digest('hex');

describe('verifyStripeSignature', () => {
  it('accepts a fresh, correctly signed body', () => {
    expect(verifyStripeSignature(body, `t=${now},v1=${sign(now)}`, secret, now)).toBe(true);
  });

  it('accepts when any v1 matches, as during secret rotation', () => {
    const header = `t=${now},v1=${'0'.repeat(64)},v1=${sign(now)}`;
    expect(verifyStripeSignature(body, header, secret, now)).toBe(true);
  });

  it('rejects a changed body, a wrong secret, an old timestamp and junk', () => {
    expect(verifyStripeSignature(`${body} `, `t=${now},v1=${sign(now)}`, secret, now)).toBe(false);
    expect(verifyStripeSignature(body, `t=${now},v1=${sign(now)}`, 'whsec_other', now)).toBe(false);
    expect(verifyStripeSignature(body, `t=${now - 301},v1=${sign(now - 301)}`, secret, now)).toBe(
      false,
    );
    expect(verifyStripeSignature(body, '', secret, now)).toBe(false);
    expect(verifyStripeSignature(body, `t=${now},v1=zz`, secret, now)).toBe(false);
  });
});

describe('funding recount events', () => {
  it('recounts when an asynchronous charge gains a balance transaction', () => {
    expect(
      fundingRecountReason({
        type: 'charge.updated',
        data: {
          previous_attributes: { balance_transaction: null },
          object: { balance_transaction: 'txn_checkout' },
        },
      }),
    ).toBe('charge.updated');
  });

  it('ignores unrelated charge updates and keeps payment and refund events', () => {
    expect(
      fundingRecountReason({
        type: 'charge.updated',
        data: { object: { balance_transaction: 'txn_existing' } },
      }),
    ).toBeUndefined();
    expect(fundingRecountReason({ type: 'charge.succeeded' })).toBe('charge.succeeded');
    expect(fundingRecountReason({ type: 'charge.refunded' })).toBe('charge.refunded');
  });
});

import { createHmac } from 'node:crypto';
import { describe, expect, it } from 'vitest';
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

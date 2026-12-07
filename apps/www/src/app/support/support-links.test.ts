import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

// The Stripe-allowing CSP is sent only when /support loads as a full document
// (next.config.mjs). A client-side navigation keeps the previous page's CSP,
// which blocks stripe.js and breaks checkout, so /support must only be linked
// with a plain <a>.
const SRC = fileURLToPath(new URL('../..', import.meta.url));

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return sources(path);
    return /\.tsx?$/.test(entry.name) && !entry.name.endsWith('.test.ts') ? [path] : [];
  });
}

describe('links to /support', () => {
  it('never navigate client-side', () => {
    const offenders = sources(SRC).filter((file) => {
      const text = readFileSync(file, 'utf8');
      return (
        /<Link\b[^>]*href=\{?["'`]\/support(?:["'`/?#])/.test(text) ||
        /router\.(?:push|replace|prefetch)\(\s*["'`]\/support(?:["'`/?#])/.test(text)
      );
    });
    expect(offenders).toEqual([]);
  });
});

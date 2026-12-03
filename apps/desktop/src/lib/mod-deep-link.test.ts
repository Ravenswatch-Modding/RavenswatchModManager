import { describe, expect, it } from 'vitest';
import { modSlugFromDeepLink } from './mod-deep-link';

describe('modSlugFromDeepLink', () => {
  it('reads the slug from a website mod link', () => {
    expect(modSlugFromDeepLink('rsmm://mods/bigger-crits')).toBe('bigger-crits');
  });

  it('decodes an encoded slug', () => {
    expect(modSlugFromDeepLink('rsmm://mods/my%20mod')).toBe('my mod');
  });

  it('ignores the sign-in relay link', () => {
    expect(modSlugFromDeepLink('rsmm://desktop-auth?token=abc&app=nonce-1')).toBeNull();
  });

  it.each(['%', '%2', '%GG', '%E0%A4%A', '%FF'])('ignores a malformed encoded slug: %s', (slug) => {
    expect(modSlugFromDeepLink(`rsmm://mods/${slug}`)).toBeNull();
  });

  it('ignores other schemes and malformed links', () => {
    expect(modSlugFromDeepLink('https://rsmm.me/registry/bigger-crits')).toBeNull();
    expect(modSlugFromDeepLink('rsmm://mods/')).toBeNull();
    expect(modSlugFromDeepLink('rsmm://mods/a/b')).toBeNull();
    expect(modSlugFromDeepLink('not a url')).toBeNull();
  });
});

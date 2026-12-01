import { describe, expect, it } from 'vitest';
import { presenceFor } from './discord-presence';

describe('presenceFor', () => {
  it('shows only the state and a count, never names', () => {
    expect(presenceFor('modded', 12, 100)).toEqual({
      details: 'Playing modded',
      state: '12 mods',
      start: 100,
    });
    expect(presenceFor('vanilla', 12, 100)).toEqual({ details: 'Playing vanilla', start: 100 });
    expect(presenceFor(null, 1)).toEqual({ details: 'Managing mods', state: '1 mod enabled' });
  });
});

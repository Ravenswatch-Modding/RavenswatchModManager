import { expect, it } from 'vitest';
import { responseCategory } from '../src/categories.js';

it('only returns new category IDs to clients that understand them', () => {
  expect(responseCategory('cheats', '2')).toBe('cheats');
  expect(responseCategory('cheats')).toBeNull();
  expect(responseCategory('custom-hero')).toBeNull();
  expect(responseCategory('qol')).toBe('qol');
  expect(responseCategory(null, '2')).toBeNull();
});

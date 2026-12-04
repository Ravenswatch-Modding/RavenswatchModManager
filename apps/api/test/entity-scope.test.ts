import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import table from '../../../data/entity_scope.json';
import { EntityFile, type EntityTable, checkEntities, entityKey } from '../src/entity-scope.js';

const T = table as unknown as EntityTable;
const GEN = '.entity.ot.EntitySettingsResource.gen';
const SKIN = `EntitySettings/Heroes/Hero_Piper/Hero_Piper_Albino${GEN}`;
// The game's current hero entities, decoded (`EntitySettings/Heroes/<Hero>/<file>`), as
// `rsmm.engine.corpus` reads them; the parity tests run only when it is set. Write it with
//   python -m rsmm.engine.entity_scope --export-heroes <dir>
// The data/uncooked mirror is not used: it can be older than the game the table was built from.
const HEROES = process.env.RSMM_HEROES_DIR ?? '';

describe('entity scope', () => {
  it('keys entity paths like the Python module', () => {
    expect(entityKey('Heroes\\Hero_Piper\\Hero_Piper.entity.ot')).toBe(
      'heroes/hero_piper/hero_piper.entity',
    );
    expect(entityKey(`Heroes/Hero_Piper/X${GEN}`)).toBe('heroes/hero_piper/x.entity');
    expect(entityKey('Characters/Heroes/Piper.fbx')).toBeNull();
  });

  it('keeps files it cannot check as gameplay', () => {
    const other = `EntitySettings/Objects/Magical_Objects/Rare/Damage_Attack${GEN}`;
    const v = checkEntities(
      new Map([
        [other, Buffer.alloc(64)],
        [SKIN, Buffer.from('not a cooked file')],
      ]),
    );
    expect(v.accepted.size).toBe(0);
    expect(v.reasons.get(other)).toBe('is not a hero entity');
    expect(v.reasons.get(SKIN)).toBe('cannot be read');
    expect(checkEntities(new Map([[SKIN, Buffer.alloc(1)]]), null).reasons.get(SKIN)).toMatch(
      /table is missing/,
    );
  });

  it.skipIf(!HEROES || !existsSync(HEROES))(
    'digests every shipped hero entity as the Python table does',
    () => {
      const safe = new Set(T.event_safe);
      let n = 0;
      for (const hero of readdirSync(HEROES)) {
        for (const name of readdirSync(join(HEROES, hero))) {
          if (!name.endsWith(GEN)) continue;
          const key = entityKey(`Heroes/${hero}/${name}`) as string;
          const want = T.files[key];
          if (!want) continue;
          const f = new EntityFile(readFileSync(join(HEROES, hero, name)), T.slots, safe);
          expect([f.records(), f.loose(), f.parents()], key).toEqual([
            want.records,
            want.loose,
            want.parents,
          ]);
          n++;
        }
      }
      expect(n).toBe(Object.keys(T.files).length);
    },
  );

  it.skipIf(!HEROES || !existsSync(HEROES))('accepts a shipped skin', () => {
    const raw = readFileSync(join(HEROES, 'Hero_Piper', `Hero_Piper_Albino${GEN}`));
    expect(checkEntities(new Map([[SKIN, raw]])).accepted.has(SKIN)).toBe(true);
  });
});

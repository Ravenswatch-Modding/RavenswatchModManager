/**
 * Whether a mod's hero entity files only change how a hero looks: the store's
 * copy of `src/rsmm/engine/entity_scope.py`, so the store and `rsmm pack`
 * reach the same verdict. Read the Python module for the rules and why they
 * hold; this file follows it step for step and must produce the same digests
 * (`entity-scope.test.ts` compares them over every shipped hero entity when
 * the game mirror is present).
 *
 * The reference is `data/entity_scope.json` (digests and GUIDs, no game
 * bytes), regenerated from the game on patch day. Fails closed: anything that
 * cannot be parsed or matched stays gameplay.
 */
import { createHash } from 'node:crypto';
import tableJson from '../../../data/entity_scope.json';

interface TableFile {
  parents: string[];
  records: [string, string][];
  loose: string[];
  skin: boolean;
}
export interface EntityTable {
  version: number;
  event_safe: string[];
  slots: Record<string, string>;
  files: Record<string, TableFile>;
  skin_allowed: Record<string, Record<string, string[]>>;
}

const TABLE_VERSION = 3;
const TABLE = tableJson as unknown as EntityTable;

export const PRESENTATION_CLASSES: ReadonlySet<string> = new Set([
  'oCEntityCpnt3dGraphicObjectSettings',
  'oCEntityCpntAnimSkeletonSettings',
  'oCEntityCpntPhysicSkeletonAnimSettings',
  'oCEntityCpntAnimLayerNodeSettings',
  'oCEntityCpntFModEventSettings',
  'oCEntityCpntFxSettings',
  'oCEntityCpntShaderParamSettings',
]);
const EVENT_SAFE_CLASSES = new Set(['oCEntityCpntFModEventSettings', 'oCEntityCpntFxSettings']);
const RES = /\.(fbx|mat|mat\.ot|tga|png)$/i;
const ENTITY = /^(?:EntitySettings[\\/])?(.+?\.entity)(?:\.ot)?$/i;
const PICKER = 'oCEntityCpntPicker';
const ACTIVATE_BLOC = 'oCActivateEntityCpntCineBloc';
const VFX_BLOC = 'oCVfxEventCineBloc';
const FX_SETUP = 'oCEntityCpntFxSetup';
const HEROES = 'heroes/';
const LOOSE = 'loose';
const GEN = '.ot.EntitySettingsResource.gen';
const BEGIN = Buffer.from([0x11, 0x11, 0xbb, 0xaa]);
const END = Buffer.from([0x22, 0x22, 0xbb, 0xaa]);
const COOKED = Buffer.from('Cooked');
/** Larger than any shipped hero entity (1.3 MB) by 3x; a bigger file is not
 *  read at all, which bounds the walk (`MAX_BYTES` in the Python module). */
export const MAX_ENTITY_BYTES = 4 * 1024 * 1024;

/** `Heroes\Hero_X\Y.entity.ot` (or a mod's path to its cooked file) as
 *  `heroes/hero_x/y.entity`; null when it is not an entity path. */
export function entityKey(path: string): string | null {
  let p = path.replace(/\\/g, '/');
  if (p.endsWith(GEN)) p = p.slice(0, -GEN.length);
  const m = ENTITY.exec(p);
  return m?.[1] ? m[1].replace(/\\/g, '/').toLowerCase() : null;
}

const folderOf = (key: string) => key.slice(0, key.lastIndexOf('/'));
const printable = (b: Buffer) => b.every((x) => x >= 0x20 && x < 0x7f);
const sha16 = (b: Buffer) => createHash('sha1').update(b).digest('hex').slice(0, 16);
const u32 = (p: Buffer, i: number) => p.readUInt32LE(i);
const at4 = (p: Buffer, i: number, sig: Buffer) =>
  i + 4 <= p.length && p.subarray(i, i + 4).equals(sig);

// ---- the cooked container (rsmm.engine.cooked.parse) ------------------------

function sectionEnd(data: Buffer, start: number): number {
  let depth = 1;
  let pos = start;
  for (;;) {
    const b = data.indexOf(BEGIN, pos);
    const e = data.indexOf(END, pos);
    if (b < 0 && e < 0) throw new Error('unterminated section');
    if (b >= 0 && (e < 0 || b < e)) {
      depth += 1;
      pos = b + 4;
      continue;
    }
    depth -= 1;
    pos = e + 4;
    if (depth === 0) return pos;
  }
}

function parseCooked(data: Buffer): { classes: string[]; sections: Buffer[] } {
  let pos = 8;
  const lstr = () => {
    const n = u32(data, pos);
    if (pos + 4 + n > data.length) throw new Error('string runs past the data');
    const s = data.subarray(pos + 4, pos + 4 + n);
    pos += 4 + n;
    return s;
  };
  const expect = (sig: Buffer) => {
    if (!at4(data, pos, sig)) throw new Error('bad marker');
    pos += 4;
  };
  if (!at4(data, pos, BEGIN)) {
    if (!lstr().equals(COOKED)) throw new Error("expected 'Cooked' tag");
    pos += 5; // u32 extra, u8 type tag
  }
  expect(BEGIN);
  const count = u32(data, pos);
  pos += 4;
  if (count > 4096) throw new Error('implausible class count');
  const classes: string[] = [];
  for (let k = 0; k < count; k++) {
    // Python decodes ascii with errors="replace": a byte past 0x7f is U+FFFD.
    classes.push(
      lstr()
        .toString('latin1')
        .replace(/[\x80-\xff]/g, '�'),
    );
    pos += 16;
  }
  expect(END);
  const sections: Buffer[] = [];
  while (pos < data.length && at4(data, pos, BEGIN)) {
    pos += 4;
    const end = sectionEnd(data, pos);
    sections.push(data.subarray(pos, end - 4));
    pos = end;
  }
  return { classes, sections };
}

// ---- component records (rsmm.engine.entity_graph.component_at) --------------

interface Component {
  index: number;
  cls: string;
  guid: string;
  override: string | null;
  flags: number;
  bodyFrom: number;
}

function componentAt(
  p: Buffer,
  si: number,
  classes: string[],
  pickerCls: number,
): Component | null {
  if (p.length < 4 || pickerCls < 0) return null;
  const ci = u32(p, 0);
  if (ci >= classes.length) return null;
  const tag = Buffer.alloc(8);
  BEGIN.copy(tag);
  tag.writeUInt32LE(pickerCls, 4);
  // The record's first valid picker must open it.
  let first: { at: number; guid: Buffer; path: Buffer } | null = null;
  for (let i = p.indexOf(tag); i >= 0; i = p.indexOf(tag, i + 1)) {
    const body = i + 8;
    if (body + 20 > p.length) continue;
    const n = u32(p, body + 16);
    const text = p.subarray(body + 20, body + 20 + n);
    if (n < 4096 && text.length === n && printable(text)) {
      first = { at: i, guid: p.subarray(body, body + 16), path: text };
      break;
    }
  }
  if (!first || first.at !== 4) return null;
  const after = 4 + 8 + 16 + 4 + first.path.length + 4;
  const own = p.subarray(after, after + 16);
  // lstr name, u32 flags, lstr group
  let at = after + 16;
  let group = 0;
  for (const skip of [0, 4]) {
    at += skip;
    if (at + 4 > p.length) return null;
    const n = u32(p, at);
    if (n > 4096 || at + 4 + n > p.length) return null;
    group = n;
    at += 4 + n;
  }
  if (own.length !== 16) return null;
  const flagsAt = at - 4 - group - 4;
  return {
    index: si,
    cls: classes[ci] ?? '?',
    guid: own.toString('hex'),
    override: first.path.length ? first.guid.toString('hex') : null,
    flags: flagsAt >= 0 ? u32(p, flagsAt) : 0,
    bodyFrom: at,
  };
}

const utf8 = new TextDecoder('utf-8', { fatal: true });

/** The entity's component vector: the sub-object ids it attaches
 *  (rsmm.engine.entity_append.component_vector). */
function componentIds(trailer: Buffer): number[] {
  const i = trailer.indexOf(BEGIN);
  if (i < 0) throw new Error('entity trailer has no nested BEGIN');
  const o = i + 8;
  const count = u32(trailer, o);
  if (o + 4 + 4 * count > trailer.length) throw new Error('component vector runs past');
  const ids: number[] = [];
  for (let k = 0; k < count; k++) ids.push(u32(trailer, o + 4 + 4 * k));
  return ids;
}

/** The entity's parent references (rsmm.engine.entity_components.parents). */
function parentPaths(trailer: Buffer): string[] {
  const i = trailer.indexOf(BEGIN);
  if (i < 0) throw new Error('entity trailer has no nested BEGIN');
  let o = i + 8;
  const count = u32(trailer, o);
  if (o + 4 + 4 * count > trailer.length) throw new Error('component vector runs past');
  o += 4 + 4 * count + 1;
  if (u32(trailer, o) !== 16) throw new Error('expected a 16-byte instance GUID');
  o += 4 + 16;
  const n = u32(trailer, o);
  o += 4;
  const out: string[] = [];
  for (let k = 0; k < n; k++) {
    const r = u32(trailer, o);
    utf8.decode(trailer.subarray(o + 4, o + 4 + r));
    o += 4 + r;
    const len = u32(trailer, o);
    out.push(utf8.decode(trailer.subarray(o + 4, o + 4 + len)));
    o += 4 + len;
  }
  // The known tail after the list (`_tail_end`).
  o += 4;
  const flag = u32(trailer, o);
  o += 4 + (flag === 1 ? 4 : 0);
  const tail = u32(trailer, o);
  o += 4;
  if (tail > 64) throw new Error('parent list tail not understood');
  for (let k = 0; k < 2 * tail; k++) {
    const len = u32(trailer, o);
    if (len > 300) throw new Error('parent list tail not understood');
    o += 4 + len;
  }
  if (!at4(trailer, o, END) || o + 4 !== trailer.length) {
    throw new Error('parent list tail not understood');
  }
  return out;
}

// ---- one parsed file ------------------------------------------------------------

type Tok =
  | ['byte', number, string]
  | ['begin', number, string]
  | ['picker', number, Buffer]
  | ['end', number]
  | ['str', number, Buffer]
  | ['one', number, number]
  | ['vec', number, number[]];

/** A cooked entity file read through the table's pointer slots (`EntityFile`
 *  in the Python module). */
export class EntityFile {
  readonly classes: string[];
  readonly sections: Buffer[];
  readonly components: Component[] = [];
  readonly pickerCls: number;
  private refmap: (k: string) => string = (k) => k;
  private readonly comp = new Set<number>();
  private readonly memo = new Map<number, string | null>();
  private readonly eventMemo = new Map<number, boolean>();
  private readonly ownSafe: Set<string>;
  private looseCache: string[] | null = null;

  constructor(
    raw: Buffer,
    private readonly slots: Record<string, string>,
    private readonly eventSafe: ReadonlySet<string>,
  ) {
    ({ classes: this.classes, sections: this.sections } = parseCooked(raw));
    this.pickerCls = this.classes.indexOf(PICKER);
    for (let si = 1; si < this.sections.length - 1; si++) {
      const c = componentAt(this.sections[si] as Buffer, si, this.classes, this.pickerCls);
      if (c) {
        this.components.push(c);
        this.comp.add(si);
      }
    }
    this.ownSafe = new Set(
      this.components.filter((c) => EVENT_SAFE_CLASSES.has(c.cls)).map((c) => c.guid),
    );
  }

  setRefmap(refmap: (k: string) => string): void {
    this.refmap = refmap;
    this.memo.clear();
    this.looseCache = null;
  }

  parents(): string[] {
    const out: string[] = [];
    for (const p of parentPaths(this.sections[this.sections.length - 1] as Buffer)) {
      const k = entityKey(p);
      if (k) out.push(this.refmap(k));
    }
    return out;
  }

  private isSub(v: number): boolean {
    return v + 1 >= 1 && v + 1 < this.sections.length - 1 && !this.comp.has(v + 1);
  }

  private clsOf(p: Buffer): string {
    if (p.length < 4) return '?';
    return this.classes[u32(p, 0)] ?? '?';
  }

  private firstPickerGuid(p: Buffer): string | null {
    for (let i = p.indexOf(BEGIN); i >= 0 && i + 24 <= p.length; i = p.indexOf(BEGIN, i + 4)) {
      if (u32(p, i + 4) === this.pickerCls) return p.subarray(i + 8, i + 24).toString('hex');
    }
    return null;
  }

  private cosmeticEvent(si: number): boolean {
    let r = this.eventMemo.get(si);
    if (r === undefined) {
      r = this.cosmeticEventUncached(si);
      this.eventMemo.set(si, r);
    }
    return r;
  }

  private cosmeticEventUncached(si: number): boolean {
    const p = this.sections[si] as Buffer;
    const cls = this.clsOf(p);
    if (cls === VFX_BLOC) return true;
    if (cls === ACTIVATE_BLOC) {
      const g = this.firstPickerGuid(p);
      return g !== null && (this.eventSafe.has(g) || this.ownSafe.has(g));
    }
    return false;
  }

  private *scan(p: Buffer): Generator<Tok> {
    const n = p.length;
    const stack: [string, number, number, number][] = [[this.clsOf(p), 0, 0, 0]];
    const top = () => stack[stack.length - 1] as [string, number, number, number];
    const newRun = (marker: boolean) => {
      const t = top();
      if (marker) {
        t[1] += 1;
        t[2] = 0;
      } else t[2] += 1;
      t[3] = 0;
    };
    let i = 4;
    while (i < n) {
      if (i + 8 <= n && at4(p, i, BEGIN)) {
        const ci = u32(p, i + 4);
        if (ci === this.pickerCls && i + 28 <= n) {
          // The engine binds a reference by GUID; the path is a label.
          yield ['picker', i, p.subarray(i + 8, i + 24)];
          i += 28 + u32(p, i + 24);
          if (at4(p, i, END)) i += 4;
          newRun(true);
          continue;
        }
        const name = this.classes[ci] ?? '?';
        yield ['begin', i, name];
        stack.push([name, 0, 0, 0]);
        i += 8;
        continue;
      }
      if (at4(p, i, END)) {
        yield ['end', i];
        if (stack.length > 1) stack.pop();
        newRun(true);
        i += 4;
        continue;
      }
      const t = top();
      const slot = `${t[0]}|${t[1]}|${t[2]}|${t[3]}`;
      const kind = this.slots[slot];
      if (i + 4 <= n) {
        const v = u32(p, i);
        if (kind === 'one') {
          yield ['one', i, v];
          i += 4;
          newRun(false);
          continue;
        }
        if (kind === 'vec' && v <= 4096 && i + 4 + 4 * v <= n) {
          const ids: number[] = [];
          for (let k = 0; k < v; k++) ids.push(u32(p, i + 4 + 4 * k));
          yield ['vec', i, ids];
          i += 4 + 4 * v;
          newRun(false);
          continue;
        }
        const s = p.subarray(i + 4, i + 4 + v);
        if (kind === undefined && v >= 1 && v <= 512 && s.length === v && printable(s)) {
          yield ['str', i, s];
          i += 4 + v;
          newRun(false);
          continue;
        }
      }
      yield ['byte', i, slot];
      t[3] += 1;
      i += 1;
    }
  }

  private form(p: Buffer, emitFrom = 0): Buffer {
    const out: Buffer[] = [];
    // Raw bytes go out as one view per run, not one per byte.
    let run = -1;
    let runEnd = -1;
    const flush = () => {
      if (run >= 0) out.push(p.subarray(run, runEnd));
      run = -1;
    };
    const lit = (s: string) => {
      flush();
      out.push(Buffer.from(s, 'utf8'));
    };
    for (const tok of this.scan(p)) {
      if (tok[1] < emitFrom) continue;
      switch (tok[0]) {
        case 'byte':
          if (run < 0 || runEnd !== tok[1]) {
            flush();
            run = tok[1];
          }
          runEnd = tok[1] + 1;
          break;
        case 'begin':
          lit(`{${tok[2]}|`);
          break;
        case 'picker':
          lit('{P|');
          out.push(tok[2]);
          lit('}');
          break;
        case 'end':
          lit('}');
          break;
        case 'str': {
          const t = tok[2].toString('latin1');
          const k = entityKey(t);
          if (RES.test(t)) lit('<R>');
          else if (k !== null) lit(`<E:${this.refmap(k)}>`);
          else {
            lit('<S:');
            out.push(tok[2]);
            lit('>');
          }
          break;
        }
        case 'one': {
          const v = tok[2];
          lit(`<1:${this.isSub(v) ? this.node(v + 1) : String(v)}>`);
          break;
        }
        case 'vec': {
          const items: string[] = [];
          let events = true;
          for (const x of tok[2]) {
            if (!this.isSub(x)) {
              items.push(String(x));
              events = false;
              continue;
            }
            if (this.cosmeticEvent(x + 1)) {
              this.node(x + 1); // walked so that it counts as reached
              continue;
            }
            events &&= this.clsOf(this.sections[x + 1] as Buffer).endsWith('CineBloc');
            items.push(this.node(x + 1));
          }
          if (events) items.sort(); // an event list is a set of timed events
          lit(`<V:${items.join(',')}>`);
          break;
        }
      }
    }
    flush();
    return Buffer.concat(out);
  }

  private node(si: number): string {
    if (this.memo.has(si)) return this.memo.get(si) ?? '<cyc>';
    this.memo.set(si, null);
    const p = this.sections[si] as Buffer;
    const h = sha16(Buffer.concat([Buffer.from(`${this.clsOf(p)}|`, 'utf8'), this.form(p)]));
    this.memo.set(si, h);
    return h;
  }

  digest(c: Component): string {
    const p = this.sections[c.index] as Buffer;
    const flags = Buffer.alloc(4);
    flags.writeUInt32LE(c.flags >>> 0);
    return sha16(
      Buffer.concat([Buffer.from(`${c.cls}|`, 'utf8'), flags, this.form(p, c.bodyFrom)]),
    );
  }

  loose(): string[] {
    if (this.looseCache) return this.looseCache;
    for (const c of this.components) this.digest(c);
    this.form(this.sections[this.sections.length - 1] as Buffer);
    const out: number[] = [];
    for (let si = 1; si < this.sections.length - 1; si++) {
      if (
        this.isSub(si - 1) &&
        !this.memo.has(si) &&
        this.clsOf(this.sections[si] as Buffer) !== FX_SETUP
      ) {
        out.push(si);
      }
    }
    this.looseCache = out.map((si) => this.node(si)).sort();
    return this.looseCache;
  }

  /** Throws unless the component vector attaches exactly this file's
   *  component records: a record left out of it is never attached, so the
   *  records compared would not be the ones the game uses. Every shipped hero
   *  entity attaches all of its records. */
  private checkVector(): void {
    const ids = componentIds(this.sections[this.sections.length - 1] as Buffer);
    const active = new Set(ids.map((x) => x + 1));
    if (
      active.size !== ids.length ||
      active.size !== this.comp.size ||
      [...active].some((si) => !this.comp.has(si))
    ) {
      throw new Error('component vector does not attach exactly the component records');
    }
  }

  records(): [string, string][] {
    this.checkVector();
    const cmp = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);
    return this.components
      .filter((c) => !PRESENTATION_CLASSES.has(c.cls))
      .map((c): [string, string] => [c.override ?? c.guid, this.digest(c)])
      .sort((a, b) => cmp(a[0], b[0]) || cmp(a[1], b[1]));
  }
}

// ---- the verdict ----------------------------------------------------------------

export interface EntityVerdict {
  /** Mod-relative asset paths that only change looks. */
  accepted: Set<string>;
  /** Path -> why it is gameplay. */
  reasons: Map<string, string>;
}

function twinOf(keys: Set<string>, files: Record<string, TableFile>): string | null {
  let best: string | null = null;
  let score = 0;
  for (const k of Object.keys(files).sort()) {
    const have = new Set((files[k] as TableFile).records.map((r) => r[0]));
    let s = 0;
    for (const x of keys) if (have.has(x)) s++;
    if (s > score) {
      best = k;
      score = s;
    }
  }
  return best;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Verdict for a mod's cooked entity files, keyed by their path under the
 *  mod's `assets/` (`entity_scope.check`). */
export function checkEntities(
  entityFiles: ReadonlyMap<string, Buffer>,
  table: EntityTable | null = TABLE.version === TABLE_VERSION ? TABLE : null,
): EntityVerdict {
  const v: EntityVerdict = { accepted: new Set(), reasons: new Map() };
  if (!table) {
    for (const p of entityFiles.keys()) {
      v.reasons.set(p, 'cannot be checked: the entity reference table is missing');
    }
    return v;
  }
  const tfiles = table.files;
  const safe = new Set(table.event_safe);
  const skinFiles = Object.fromEntries(Object.entries(tfiles).filter(([, r]) => r.skin));

  // Pass 1: parse, and pick each new file's twin from its record keys alone.
  const parsed = new Map<string, EntityFile>();
  const keys = new Map<string, string>();
  const twin = new Map<string, string>();
  for (const p of [...entityFiles.keys()].sort()) {
    if ((entityFiles.get(p) as Buffer).length > MAX_ENTITY_BYTES) {
      v.reasons.set(p, 'is larger than any hero entity the check reads');
      continue;
    }
    const k = entityKey(p.startsWith('EntitySettings/') ? p.slice('EntitySettings/'.length) : p);
    if (k === null || !k.startsWith(HEROES)) {
      v.reasons.set(p, 'is not a hero entity');
      continue;
    }
    let f: EntityFile;
    let rest: Component[];
    let skinShaped: boolean;
    try {
      f = new EntityFile(entityFiles.get(p) as Buffer, table.slots, safe);
      rest = f.components.filter((c) => !PRESENTATION_CLASSES.has(c.cls));
      // Only overrides and no parents: shaped like a skin, compared as one.
      skinShaped = rest.length > 0 && rest.every((c) => c.override) && f.parents().length === 0;
    } catch {
      v.reasons.set(p, 'cannot be read');
      continue;
    }
    parsed.set(p, f);
    keys.set(p, k);
    if (k in tfiles) twin.set(k, k);
    else {
      const t = twinOf(
        new Set(rest.map((c) => c.override ?? c.guid)),
        skinShaped ? skinFiles : tfiles,
      );
      if (t === null) v.reasons.set(p, 'is a new entity that matches no shipped hero entity');
      else twin.set(k, t);
    }
  }

  // Pass 2: compare each file with what it replaces or copies.
  const refmap = (k: string) => twin.get(k) ?? k;
  for (const [p, f] of parsed) {
    const tk = twin.get(keys.get(p) as string);
    if (tk === undefined) continue;
    f.setRefmap(refmap);
    const ref = tfiles[tk] as TableFile;
    let recs: [string, string][];
    let parents: string[];
    let loose: string[];
    try {
      recs = f.records();
      parents = f.parents();
      loose = f.loose();
    } catch {
      v.reasons.set(p, 'cannot be read');
      continue;
    }
    if (ref.skin) {
      const allowed = table.skin_allowed[folderOf(tk)] ?? {};
      const added = f.components.filter(
        (c) => !PRESENTATION_CLASSES.has(c.cls) && c.override === null,
      ).length;
      const bad = recs.filter(([key, dig]) => !(allowed[key] ?? []).includes(dig)).length;
      const looseOk = new Set(allowed[LOOSE] ?? []);
      if (added) v.reasons.set(p, `adds ${added} component(s) that no skin has`);
      else if (bad)
        v.reasons.set(p, `changes ${bad} component(s) beyond what the hero's skins change`);
      else if (!loose.every((d) => looseOk.has(d)))
        v.reasons.set(p, 'holds values that no skin of the hero holds');
      else if (!same(parents, ref.parents))
        v.reasons.set(p, 'inherits from other entities than a skin does');
    } else {
      const name = tk.slice(tk.lastIndexOf('/') + 1);
      if (!same(recs, ref.records))
        v.reasons.set(
          p,
          `differs from the shipped ${name} beyond meshes, materials, sound and effects`,
        );
      else if (!same(loose, ref.loose))
        v.reasons.set(p, `holds other values than the shipped ${name}`);
      else if (!same(parents, ref.parents))
        v.reasons.set(p, 'inherits from other entities than the shipped one');
    }
    if (!v.reasons.has(p)) v.accepted.add(p);
  }
  for (const p of [...v.accepted]) v.accepted.add(`${p.slice(0, -GEN.length)}.UsedRscCache.ot`);
  return v;
}

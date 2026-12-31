"""Whether a mod's hero entity files only change how a hero looks.

`mod_scope` decides client-only vs gameplay from file paths, and an
``EntitySettings`` file is gameplay by path: entities hold states, damage,
hit areas and timings. But a skin has to ship entity files too. A skin is an
entity listed in the herodef that overrides the hero's components (mesh,
materials, animations), and a skin with its own summons ships copies of the
summon entities that differ only in their meshes. This module compares such
files with the shipped game and accepts them when everything that is not
presentation is identical.

Everything is compared through a CANONICAL form of each component record:

* class indices (file-local) become class names;
* a sub-object id becomes the canonical digest of that sub-object, so two
  files that number their objects differently compare equal. An id is known
  by where it sits, not by its value (a mod tool may renumber every object
  from 1): the table holds the pointer SLOTS learned from the shipped files
  (``learn_slots``). An object held through a slot the table does not know
  is LOOSE: compared by content, as a multiset, against the shipped file;
* a component reference (picker) keeps the target GUID the engine binds by
  and drops its path text;
* a mesh, material or animation-clip path becomes ``<R>``;
* an entity reference becomes the entity's key, a mod's own copy mapped to the
  shipped entity it copies (its TWIN);
* in an animation's event list, an event that only plays a sound, a VFX or a
  physics-animation state is dropped; every other event (states, damage,
  intangibility, named events) stays, with its time.

Records of PRESENTATION classes (meshes, skeletons, anim layers, bone
physics, sound, VFX, shader params) may differ or be new.

Rules, per mod entity file under ``EntitySettings/Heroes/``:

* at a shipped SKIN path (listed in the hero's herodef): every other record
  must override a shipped component, and equal either the hero's effective
  record for it (most derived along the hero entity's inheritance) or a
  shipped skin's override of it. A skin that leaves a component alone gets
  the hero's own, which is what the game does with every shipped skin;
* at another shipped path: the same records as the shipped file, and the same
  parents;
* at a new path: the same records and parents as its twin, the shipped hero
  entity it shares the most component GUIDs with.

The record's header (own GUID, name, group, override reference) is left out:
an override and the original it replaces compare equal when they do the same.

The verdict needs only the mod's bytes and a reference table generated from
the game (``data/entity_scope.json``: digests and GUIDs, no game bytes), so
the store (``apps/api/src/entity-scope.ts``) reaches the same verdict without
the game. Regenerate the table after every game patch:
``python -m rsmm.engine.entity_scope --write`` (``--check`` when the game is
present).

The records compared must be the ones the game attaches: the entity's
component vector (``entity_append.component_vector``) must name exactly the
file's component records, as it does in every shipped hero entity. A record
left out of it is never attached, so a file that drops a gameplay component
from the vector would otherwise compare equal to the original.

Fails closed: a file that cannot be parsed, a record with no shipped
counterpart, a file over ``MAX_BYTES``, or anything outside
``EntitySettings/Heroes/`` stays gameplay.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from . import cooked
from . import entity_graph as EG
from .entity_append import component_vector
from .paths import DATA_DIR

TABLE_PATH = DATA_DIR / "entity_scope.json"
TABLE_VERSION = 3
#: Larger than any shipped hero entity (1.3 MB) by 3x; a bigger file is not
#: read at all, which bounds the walk (``MAX_ENTITY_BYTES`` in the store).
MAX_BYTES = 4 * 1024 * 1024

#: Component classes that only draw, animate or play sound on this machine.
PRESENTATION_CLASSES: frozenset[str] = frozenset({
    "oCEntityCpnt3dGraphicObjectSettings",
    "oCEntityCpntAnimSkeletonSettings",
    "oCEntityCpntPhysicSkeletonAnimSettings",
    "oCEntityCpntAnimLayerNodeSettings",
    "oCEntityCpntFModEventSettings",
    "oCEntityCpntFxSettings",
    "oCEntityCpntShaderParamSettings",
})
#: Component classes an animation event may activate and stay cosmetic.
EVENT_SAFE_CLASSES: frozenset[str] = frozenset({
    "oCEntityCpntFModEventSettings", "oCEntityCpntFxSettings",
})
#: The group of a hero's physics-animation (cloth, hair) states.
PHYSIC_GROUP = "Physic Anims"

_RES = re.compile(r"\.(fbx|mat|mat\.ot|tga|png)$", re.IGNORECASE)
_ENTITY = re.compile(r"^(?:EntitySettings[\\/])?(.+?\.entity)(?:\.ot)?$", re.IGNORECASE)
_PICKER = "oCEntityCpntPicker"
_ACTIVATE_BLOC = "oCActivateEntityCpntCineBloc"
_VFX_BLOC = "oCVfxEventCineBloc"
_FX_SETUP = "oCEntityCpntFxSetup"
_BEGIN, _END = cooked.MARK_BEGIN, cooked.MARK_END
_HEROES = "heroes/"
_LOOSE = "loose"  # skin_allowed key of the loose-object digests
_GEN = ".ot.EntitySettingsResource.gen"


def entity_key(path: str) -> str | None:
    """``Heroes\\Hero_X\\Y.entity.ot`` (or a mod's assets path to its cooked
    file) as ``heroes/hero_x/y.entity``; None when it is not an entity path."""
    p = path.replace("\\", "/")
    if p.endswith(_GEN):
        p = p[: -len(_GEN)]
    m = _ENTITY.match(p)
    return m[1].replace("\\", "/").lower() if m else None


def _folder(key: str) -> str:
    return key.rsplit("/", 1)[0]


def _record_key(c: EG.Component) -> str:
    """The GUID a record is compared under: its header link's when it has one,
    else its own. An editor leftover (``Component.leftover``) keeps its zero
    GUID here: the table and the store's copy of this check
    (``apps/api/src/entity-scope.ts``) key those records the same way."""
    if c.leftover:
        return bytes(16).hex()
    return (c.override.guid if c.override else c.guid).hex()


def _has_link(c: EG.Component) -> bool:
    """Whether the record's header names another part, leftovers included."""
    return c.override is not None or bool(c.leftover)


# ---- one parsed file ----------------------------------------------------------

class EntityFile:
    """A cooked entity file, read through the table's pointer slots.

    A sub-object id is a plain u32, and a mod tool may renumber every object
    from 1, so ids cannot be told from integers by value. They are told by
    WHERE they sit: a pointer SLOT is a location inside an object (its class,
    the run of raw bytes since its last marker, the strings and pointers read
    in that run, and the byte offset), and ``learn_slots`` finds the slots of
    the shipped files, whose ids are unambiguous. A value in a slot is followed
    to its sub-object; a value anywhere else is data. A pointer the table does
    not know stays data, so a renumbered copy of it differs: fails closed.
    """

    def __init__(self, raw: bytes, slots: dict[str, str] | None = None, *,
                 event_safe: frozenset[bytes] = frozenset()):
        self.raw = raw
        self.cf = cooked.parse(raw)
        self.classes = [c.name for c in self.cf.classes]
        self.slots = slots if slots is not None else {}
        self.refmap = lambda k: k
        self.event_safe = event_safe
        self.picker_cls = self.classes.index(_PICKER) if _PICKER in self.classes else -1
        self.components: list[EG.Component] = []
        for si, sec in enumerate(self.cf.sections[1:-1], 1):
            c = EG.component_at(sec.payload, si, self.classes, self.picker_cls)
            if c is not None:
                self.components.append(c)
        self._comp = {c.index for c in self.components}
        self._memo: dict[int, bytes | None] = {}
        self._event_memo: dict[int, bool] = {}
        self._loose: list[str] | None = None
        # Event-safe targets this file adds itself (its own sound/VFX).
        self.own_safe = {c.guid for c in self.components if c.cls in EVENT_SAFE_CLASSES}

    def reset(self, *, refmap=None, slots: dict[str, str] | None = None,
              event_safe: frozenset[bytes] | None = None) -> None:
        if refmap is not None:
            self.refmap = refmap
        if slots is not None:
            self.slots = slots
        if event_safe is not None:
            self.event_safe = event_safe
        self._memo.clear()
        self._event_memo.clear()
        self._loose = None

    def parents(self) -> list[str]:
        from .entity_components import parents
        return [self.refmap(k) for p in parents(self.raw) if (k := entity_key(p))]

    def is_sub(self, v: int) -> bool:
        """Whether object id ``v`` names a sub-object (not a component)."""
        return 1 <= v + 1 < len(self.cf.sections) - 1 and v + 1 not in self._comp

    def _cls_of(self, payload: bytes) -> str:
        if len(payload) < 4:
            return "?"
        ci = struct.unpack_from("<I", payload, 0)[0]
        return self.classes[ci] if ci < len(self.classes) else "?"

    def _first_picker_guid(self, payload: bytes) -> bytes | None:
        i = payload.find(_BEGIN)
        while 0 <= i and i + 24 <= len(payload):
            if struct.unpack_from("<I", payload, i + 4)[0] == self.picker_cls:
                return payload[i + 8:i + 24]
            i = payload.find(_BEGIN, i + 4)
        return None

    def _cosmetic_event(self, si: int) -> bool:
        if si not in self._event_memo:
            self._event_memo[si] = self._cosmetic_event_uncached(si)
        return self._event_memo[si]

    def _cosmetic_event_uncached(self, si: int) -> bool:
        p = self.cf.sections[si].payload
        cls = self._cls_of(p)
        if cls == _VFX_BLOC:
            return True
        if cls == _ACTIVATE_BLOC:
            g = self._first_picker_guid(p)
            return g is not None and (g in self.event_safe or g in self.own_safe)
        return False

    # -- the walk --------------------------------------------------------------

    def scan(self, p: bytes):
        """Tokens of section payload ``p`` (past its class index):
        ``("begin", i, class)``, ``("picker", i, guid)``, ``("end", i)``,
        ``("str", i, bytes)``, ``("one", i, id)``, ``("vec", i, ids)`` and
        ``("byte", i, slot)`` for every byte of raw data."""
        n = len(p)
        stack = [[self._cls_of(p), 0, 0, 0]]  # class, marker run, token run, offset

        def new_run(marker: bool) -> None:
            t = stack[-1]
            if marker:
                t[1] += 1
                t[2] = 0
            else:
                t[2] += 1
            t[3] = 0

        i = 4
        while i < n:
            w = p[i:i + 4]
            if w == _BEGIN and i + 8 <= n:
                ci = struct.unpack_from("<I", p, i + 4)[0]
                if ci == self.picker_cls and i + 28 <= n:
                    # The engine binds a reference by GUID; the path is a label.
                    yield ("picker", i, p[i + 8:i + 24])
                    i += 28 + struct.unpack_from("<I", p, i + 24)[0]
                    if p[i:i + 4] == _END:
                        i += 4
                    new_run(True)
                    continue
                name = self.classes[ci] if ci < len(self.classes) else "?"
                yield ("begin", i, name)
                stack.append([name, 0, 0, 0])
                i += 8
                continue
            if w == _END:
                yield ("end", i)
                if len(stack) > 1:
                    stack.pop()
                new_run(True)
                i += 4
                continue
            t = stack[-1]
            slot = f"{t[0]}|{t[1]}|{t[2]}|{t[3]}"
            kind = self.slots.get(slot)
            if i + 4 <= n:
                v = struct.unpack_from("<I", p, i)[0]
                if kind == "one":
                    yield ("one", i, v)
                    i += 4
                    new_run(False)
                    continue
                if kind == "vec" and v <= 4096 and i + 4 + 4 * v <= n:
                    yield ("vec", i, struct.unpack_from(f"<{v}I", p, i + 4))
                    i += 4 + 4 * v
                    new_run(False)
                    continue
                s = p[i + 4:i + 4 + v]
                if kind is None and 1 <= v <= 512 and len(s) == v \
                        and all(0x20 <= x < 0x7F for x in s):
                    yield ("str", i, s)
                    i += 4 + v
                    new_run(False)
                    continue
            yield ("byte", i, slot)
            t[3] += 1
            i += 1

    def form(self, p: bytes, emit_from: int = 0) -> bytes:
        """Canonical form of payload ``p``, from byte ``emit_from`` on."""
        out = bytearray()
        for tok in self.scan(p):
            kind, i = tok[0], tok[1]
            if i < emit_from:
                continue
            if kind == "byte":
                out.append(p[i])
            elif kind == "begin":
                out += b"{" + tok[2].encode() + b"|"
            elif kind == "picker":
                out += b"{P|" + tok[2] + b"}"
            elif kind == "end":
                out += b"}"
            elif kind == "str":
                t = tok[2].decode("ascii")
                if _RES.search(t):
                    out += b"<R>"
                elif (k := entity_key(t)) is not None:
                    out += b"<E:" + self.refmap(k).encode() + b">"
                else:
                    out += b"<S:" + tok[2] + b">"
            elif kind == "one":
                v = tok[2]
                out += b"<1:" + (self._node(v + 1) if self.is_sub(v) else str(v).encode()) + b">"
            else:  # vec
                items, events = [], True
                for x in tok[2]:
                    if not self.is_sub(x):
                        items.append(str(x).encode())
                        events = False
                        continue
                    if self._cosmetic_event(x + 1):
                        self._node(x + 1)  # walked so that it counts as reached
                        continue
                    events &= self._cls_of(self.cf.sections[x + 1].payload).endswith("CineBloc")
                    items.append(self._node(x + 1))
                if events:
                    items.sort()  # an event list is a set of timed events
                out += b"<V:" + b",".join(items) + b">"
        return bytes(out)

    def _node(self, si: int) -> bytes:
        """Digest of sub-object ``si`` (number-free; ``<cyc>`` on a cycle)."""
        if si in self._memo:
            return self._memo[si] or b"<cyc>"
        self._memo[si] = None
        p = self.cf.sections[si].payload
        h = hashlib.sha1(self._cls_of(p).encode() + b"|" + self.form(p)).hexdigest()[:16].encode()
        self._memo[si] = h
        return h

    def digest(self, c: EG.Component) -> str:
        """The record's canonical digest; its header (own GUID, name, group,
        override reference) is left out, so an override can equal the original."""
        p = self.cf.sections[c.index].payload
        body = self.form(p, len(p) - len(c.body))
        head = c.cls.encode() + b"|" + struct.pack("<I", c.flags)
        return hashlib.sha1(head + body).hexdigest()[:16]

    def loose(self) -> list[str]:
        """Digests of the sub-objects no walk reaches, sorted.

        They are held through a pointer slot the table does not know (a value
        picker's lists vary in layout), so the record holding one compares its
        id as a plain number and the object itself must be compared here: a
        copy must hold the same loose objects as its twin, a skin only loose
        objects the hero or a shipped skin holds. Effect setups are left out
        (they belong to effect components, which may differ)."""
        if self._loose is not None:
            return self._loose
        for c in self.components:
            self.digest(c)
        self.form(self.cf.sections[-1].payload)
        out = []
        for si in range(1, len(self.cf.sections) - 1):
            if self.is_sub(si - 1) and si not in self._memo:
                if self._cls_of(self.cf.sections[si].payload) != _FX_SETUP:
                    out.append(si)
        self._loose = sorted(self._node(si).decode() for si in out)
        return self._loose

    def records(self) -> list[tuple[str, str]]:
        """``(key, digest)`` of every non-presentation record: the key is the
        overridden component's GUID for an override, else the record's own.

        Raises unless the component vector attaches exactly these records."""
        _o, ids = component_vector(self.cf.sections[-1].payload)
        active = {x + 1 for x in ids}
        if len(active) != len(ids) or active != self._comp:
            raise ValueError("component vector does not attach exactly the component records")
        return sorted((_record_key(c), self.digest(c))
                      for c in self.components if c.cls not in PRESENTATION_CLASSES)


def learn_slots(files: list[EntityFile], rounds: int = 6) -> dict[str, str]:
    """The pointer slots of shipped entity files.

    In a shipped file an object id is unambiguous when exactly one place in the
    file can hold it: one u32 equal to it, or one vector of valid ids holding
    it (the u32 inside that vector being the same place). Such a place makes
    its slot a candidate, kept only if EVERY occurrence of the slot in the
    corpus holds a valid id or null (``one``) or a vector of valid ids
    (``vec``). A learned slot changes how the bytes after it split into runs,
    so learning repeats until nothing new is found."""
    slots: dict[str, str] = {}
    for _ in range(rounds):
        hits: dict[tuple[str, str], int] = {}
        seen: dict[str, int] = {}
        ok: dict[tuple[str, str], int] = {}
        for f in files:
            f.reset(slots=slots)
            cand: dict[int, list[tuple[str, int, int]]] = {}
            where: dict[tuple[int, int], str] = {}
            for si in range(1, len(f.cf.sections)):
                p = f.cf.sections[si].payload
                for tok in f.scan(p):
                    if tok[0] != "byte" or tok[1] + 4 > len(p):
                        continue
                    i, slot = tok[1], tok[2]
                    v = struct.unpack_from("<I", p, i)[0]
                    where[(si, i)] = slot
                    seen[slot] = seen.get(slot, 0) + 1
                    if v <= 256 and i + 4 + 4 * v <= len(p):
                        ids = struct.unpack_from(f"<{v}I", p, i + 4)
                        if all(f.is_sub(x) for x in ids):
                            ok[(slot, "vec")] = ok.get((slot, "vec"), 0) + 1
                            for x in ids:
                                cand.setdefault(x, []).append(("vec", si, i))
                    if f.is_sub(v) or v == 0xFFFFFFFF:
                        ok[(slot, "one")] = ok.get((slot, "one"), 0) + 1
                    if f.is_sub(v):
                        cand.setdefault(v, []).append(("one", si, i))
            for places in cand.values():
                vecs = [x for x in places if x[0] == "vec"]
                ones = [x for x in places if x[0] == "one"]
                if len(vecs) == 1 and len(ones) <= 1:
                    key = ("vec", where[vecs[0][1:]])
                elif not vecs and len(ones) == 1:
                    key = ("one", where[ones[0][1:]])
                else:
                    continue
                hits[key] = hits.get(key, 0) + 1
        new = dict(slots)
        for kind, slot in hits:
            if ok.get((slot, kind), 0) == seen.get(slot, -1):
                new.setdefault(slot, kind)
        if new == slots:
            break
        slots = new
    for f in files:
        f.reset(slots=slots)
    return slots


# ---- the reference table (built from the game) ----------------------------------

def _vanilla_entities() -> dict[str, str]:
    """key -> decoded cooked path, for every shipped entity."""
    from . import corpus
    out = {}
    for r in corpus.rels():
        if r.startswith("EntitySettings/") and r.endswith(".entity" + _GEN):
            k = entity_key(r[len("EntitySettings/"):])
            if k is not None:
                out[k] = r
    return out


def _skin_entities() -> dict[str, set[str]]:
    """hero folder -> keys of its skin entities, from the shipped herodefs."""
    from . import corpus
    from . import herodef_skins as HS
    out: dict[str, set[str]] = {}
    for r in corpus.rels():
        if r.startswith("Definitions/Heroes/") and r.endswith(".herodef.ot.DtHeroDefinition.gen"):
            raw = corpus.read(r)
            for s in HS.skins(raw) if raw is not None else ():
                if (k := entity_key(s.entity)) is not None:
                    out.setdefault(_folder(k), set()).add(k)
    return out


def build_table() -> dict:
    from . import corpus
    paths = _vanilla_entities()
    files: dict[str, EntityFile] = {}

    def load(k: str) -> EntityFile:
        if k not in files:
            raw = corpus.read(paths[k])
            if raw is None:
                raise FileNotFoundError(paths[k])
            files[k] = EntityFile(raw)
        return files[k]

    # Event-safe targets: sound/VFX components and physics-animation states anywhere.
    safe: set[bytes] = set()
    for k in paths:
        for c in load(k).components:
            physic = c.group.split("\\")[0] == PHYSIC_GROUP
            if c.cls in EVENT_SAFE_CLASSES or (c.cls == "oCEntityCpntStateSettings" and physic):
                safe.add(c.guid)
    slots = learn_slots([load(k) for k in sorted(paths)])
    frozen = frozenset(safe)
    for f in files.values():
        f.reset(event_safe=frozen)

    skins = _skin_entities()
    table_files: dict[str, dict] = {}
    for k in sorted(paths):
        if k.startswith(_HEROES):
            f = load(k)
            table_files[k] = {"parents": f.parents(), "records": [list(r) for r in f.records()],
                              "loose": f.loose(), "skin": k in skins.get(_folder(k), set())}

    def chain(k: str) -> list[str]:
        order, todo, seen = [], [k], set()
        while todo:
            x = todo.pop(0)
            if x in seen or x not in paths:
                continue
            seen.add(x)
            order.append(x)
            todo += load(x).parents()
        return order

    allowed: dict[str, dict[str, list[str]]] = {}
    for folder, skin_keys in sorted(skins.items()):
        name = folder.rsplit("/", 1)[1]
        candidates = (f"{folder}/{name}_update6.entity", f"{folder}/{name}.entity")
        hero = next((h for h in candidates if h in paths), None)
        acc: dict[str, set[str]] = {}
        if hero:
            for x in chain(hero):            # most derived first: its record of a key wins
                for key, dig in load(x).records():
                    if key not in acc:
                        acc[key] = {dig}
        for s in sorted(skin_keys & paths.keys()):
            for key, dig in load(s).records():
                acc.setdefault(key, set()).add(dig)
        loose = {d for x in (chain(hero) if hero else []) + sorted(skin_keys & paths.keys())
                 for d in load(x).loose()}
        allowed[folder] = {key: sorted(v) for key, v in sorted(acc.items())}
        allowed[folder][_LOOSE] = sorted(loose)

    return {
        "version": TABLE_VERSION,
        "event_safe": sorted(g.hex() for g in safe),
        "slots": dict(sorted(slots.items())),
        "files": table_files,
        "skin_allowed": allowed,
    }


@cache
def load_table() -> dict | None:
    try:
        t = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return t if t.get("version") == TABLE_VERSION else None


# ---- the verdict ----------------------------------------------------------------

@dataclass
class EntityVerdict:
    accepted: set[str] = field(default_factory=set)       # mod-relative asset paths
    reasons: dict[str, str] = field(default_factory=dict)  # path -> why it is gameplay


def _twin(keys: set[str], files: dict) -> str | None:
    """The shipped hero entity sharing the most record keys (ties: first by name)."""
    best, score = None, 0
    for k in sorted(files):
        s = len(keys.intersection(r[0] for r in files[k]["records"]))
        if s > score:
            best, score = k, s
    return best


def check(entity_files: dict[str, bytes], table: dict | None = None) -> EntityVerdict:
    """Verdict for a mod's cooked entity files, keyed by their path under the
    mod's ``assets/`` (``EntitySettings/Heroes/.../X.entity.ot.EntitySettingsResource.gen``).
    The ``.entity.UsedRscCache.ot`` beside an accepted file is accepted too: it
    is the preload list of what that entity uses."""
    v = EntityVerdict()
    table = table if table is not None else load_table()
    if table is None:
        for p in entity_files:
            v.reasons[p] = "cannot be checked: the entity reference table is missing"
        return v
    tfiles = table["files"]
    safe = frozenset(bytes.fromhex(g) for g in table["event_safe"])
    slots = table["slots"]
    skin_files = {k: r for k, r in tfiles.items() if r["skin"]}

    # Pass 1: parse, and pick each new file's twin from its record keys alone.
    parsed: dict[str, EntityFile] = {}
    keys: dict[str, str] = {}
    twin: dict[str, str] = {}
    for p in sorted(entity_files):
        if len(entity_files[p]) > MAX_BYTES:
            v.reasons[p] = "is larger than any hero entity the check reads"
            continue
        k = entity_key(p.removeprefix("EntitySettings/"))
        if k is None or not k.startswith(_HEROES):
            v.reasons[p] = "is not a hero entity"
            continue
        try:
            f = EntityFile(entity_files[p], slots, event_safe=safe)
            rest = [c for c in f.components if c.cls not in PRESENTATION_CLASSES]
            # Only overrides and no parents: shaped like a skin, so a new file
            # is compared as one (a skin the herodef does not list yet).
            skin_shaped = bool(rest) and all(_has_link(c) for c in rest) and not f.parents()
        except Exception:  # noqa: BLE001 - a file the walk cannot read is gameplay
            v.reasons[p] = "cannot be read"
            continue
        parsed[p], keys[p] = f, k
        if k in tfiles:
            twin[k] = k
        else:
            own = {_record_key(c) for c in rest}
            t = _twin(own, skin_files if skin_shaped else tfiles)
            if t is None:
                v.reasons[p] = "is a new entity that matches no shipped hero entity"
            else:
                twin[k] = t

    def refmap(k: str) -> str:
        return twin.get(k, k)

    # Pass 2: compare each file with what it replaces or copies.
    for p, f in parsed.items():
        k = keys[p]
        if k not in twin:
            continue
        f.reset(refmap=refmap)
        ref = tfiles[twin[k]]
        try:
            recs, parents, loose = f.records(), f.parents(), f.loose()
        except Exception:  # noqa: BLE001
            v.reasons[p] = "cannot be read"
            continue
        if ref["skin"]:
            allowed = table["skin_allowed"].get(_folder(twin[k]), {})
            new = sum(1 for c in f.components
                      if c.cls not in PRESENTATION_CLASSES and not _has_link(c))
            bad = sum(1 for key, dig in recs if dig not in allowed.get(key, ()))
            if new:
                v.reasons[p] = f"adds {new} component(s) that no skin has"
            elif bad:
                v.reasons[p] = f"changes {bad} component(s) beyond what the hero's skins change"
            elif not set(loose) <= set(allowed.get(_LOOSE, ())):
                v.reasons[p] = "holds values that no skin of the hero holds"
            elif parents != ref["parents"]:
                v.reasons[p] = "inherits from other entities than a skin does"
        elif [list(r) for r in recs] != ref["records"]:
            v.reasons[p] = (f"differs from the shipped {twin[k].rsplit('/', 1)[1]} "
                            "beyond meshes, materials, sound and effects")
        elif loose != ref["loose"]:
            v.reasons[p] = (f"holds other values than the shipped {twin[k].rsplit('/', 1)[1]}")
        elif parents != ref["parents"]:
            v.reasons[p] = "inherits from other entities than the shipped one"
        if p not in v.reasons:
            v.accepted.add(p)

    for p in list(v.accepted):
        v.accepted.add(p[: -len(_GEN)] + ".UsedRscCache.ot")
    return v


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true",
                   help="regenerate data/entity_scope.json from the game")
    g.add_argument("--check", action="store_true",
                   help="fail when the table does not match the game")
    g.add_argument("--export-heroes", metavar="DIR",
                   help="write the game's hero entity files, decoded, for the store's "
                        "parity test (apps/api/test/entity-scope.test.ts)")
    a = ap.parse_args(argv)
    if a.export_heroes:
        from . import corpus
        out = Path(a.export_heroes)
        for r in sorted(_vanilla_entities().values()):
            if r.startswith("EntitySettings/Heroes/"):
                dest = out / r[len("EntitySettings/Heroes/"):]
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(corpus.read(r) or b"")
        return 0
    text = json.dumps(build_table(), separators=(",", ":"), sort_keys=True) + "\n"
    if a.write:
        TABLE_PATH.write_text(text, encoding="utf-8")
        print(f"wrote {TABLE_PATH} ({len(text) // 1024} KiB)")
        return 0
    if not TABLE_PATH.exists() or TABLE_PATH.read_text(encoding="utf-8") != text:
        print(f"{TABLE_PATH} does not match the game: python -m rsmm.engine.entity_scope --write")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

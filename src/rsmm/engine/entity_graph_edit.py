"""Edit an entity-settings file as a graph: the ability editor's primitives.

``EntityFile`` holds a cooked entity as its objects and lets you:

* ``clone``     copy components (from this file or another entity) under new
                names, with their own GUIDs, their links among themselves
                rewired to the copies, and every sub-object they own copied too;
* ``set_value`` change a field's literal (a value picker's union, or a raw
                bool / u32 / f32);
* ``set_ref``   point a reference field at another component (or at nothing);
* ``add_ref`` / ``remove_ref``   grow or shrink a reference list (a State's
                ``activates`` and friends).

Fields are addressed by the names ``entity_fields`` gives them.

Invariants every edit keeps (``to_bytes`` re-checks them):

* the object table (section 0) lists every object with its class;
* new components are appended to the trailer's component vector, or they are
  orphans the engine never instantiates (see entity_append);
* component GUIDs are unique in the file;
* a class a copied record names exists in the class table.

Sub-objects (RE 2026-09-25). A file's objects are its components (the
trailer's vector; ids ``0..k-1`` in every shipped file) and SUB-OBJECTS a component owns: a
Tester's conditions, an Fx's setups, a spawner's retrievers. 1615 of 4700
shipped entities have them (Piper: 468). An owner points at one with a
poly-pointer, which in a cooked file is the sub-object's u32 id: either a
vector (``u32 count, count * u32 id``) or a single ``u32 id``. Ids are not
allocated in any order a clone could rely on, so ownership is READ: every
vector whose ids are all sub-object ids, and every single u32 equal to a
sub-object id that occurs exactly once in the file outside strings, pickers and
value unions. A sub-object whose pointer cannot be pinned down that way is
AMBIGUOUS, and cloning anything that might own it is refused rather than
guessed: a clone that shares a sub-object with its original, or remaps a
number that was not a pointer, would load and misbehave with nothing logged.
"""

from __future__ import annotations

import hashlib
import re
import struct
import uuid
from collections import OrderedDict, defaultdict, deque
from dataclasses import dataclass, replace
from functools import cache, lru_cache

from . import cooked
from . import entity_fields as EF
from . import entity_graph as EG
from .entity_append import (
    EntityAppendError,
    _Accessors,
    _directory,
    _label_kind,
    component_vector,
    fix_accessor,
    fix_format_slot,
    place_new_components,
    validate_layout,
)
from .entity_components import _remap_class_tags, class_closure, extend_class_table, upgrade_for

_B, _E = cooked.MARK_BEGIN, cooked.MARK_END
_NS = uuid.UUID("5f0c6a2e-4a55-4f0e-9d0a-6c1b1f5e7a11")

#: An empty text payload: no literal, then the localized half (3, type "",
#: bank "", row -1, key "") — what a label with no text holds, and what every
#: text slot that reads a node carries.
_TEXT_EMPTY = (b"\x00\x00\x00\x00" + b"\x03\x00\x00\x00" + bytes(8)
               + b"\xff\xff\xff\xff" + bytes(4))


def _text_payload_size(p: bytes | bytearray, at: int) -> int | None:
    """Bytes of the text payload at ``at`` (literal, 3, type, bank, row, key;
    Hero_Beowulf's trait description is ``'' 3 'Text' '<bank>' 2 '<key>'``),
    or None unless the union's END follows it."""
    i = at

    def lstr() -> bool:
        nonlocal i
        if i + 4 > len(p):
            return False
        i += 4 + struct.unpack_from("<I", p, i)[0]
        return i <= len(p)

    if not lstr() or i + 4 > len(p) or struct.unpack_from("<I", p, i)[0] != 3:
        return None
    i += 4
    if not (lstr() and lstr()) or i + 4 > len(p):
        return None
    i += 4
    if not lstr() or p[i:i + 4] != _E:
        return None
    return i - at


#: A String Format slot's trailing u32, the number format (FUN_1406dbbc0; the
#: editor's names at 0x140f73ac8, exe 2026-10-12). Ratio is x100 as an int with
#: no "%" sign; Int truncates (1.9 -> 1), Int up is ceil; nothing rounds to
#: nearest. 7 is deprecated and acts as 5.
FORMAT_MODES = ("Raw", "Ratio", "Int", "mm:ss", "hh:mm:ss", "Abs ratio", "Int up",
                "Abs percent", "%.01f", "%.02f", "At most 1 digit", "At most 2 digits")


class EntityEditError(ValueError):
    pass


@dataclass
class Pointer:
    owner: int          # object id, or len(objects) for the trailer
    offset: int         # of the u32 id within the owner's payload


def _lstr(s: str) -> bytes:
    b = s.encode("latin-1")
    return struct.pack("<I", len(b)) + b


@lru_cache(maxsize=1 << 16)
def _component_at(raw: bytes, si: int, classes: tuple[str, ...], picker: int):
    """`EG.component_at`, once per distinct part. A kit build loads the same
    shipped entities hundreds of times (1,603 loads of 593 files in one
    `apply`), and each fresh EntityFile read every part again: 1.94 M parses
    of 37,290 distinct parts. Nothing mutates a Component (graph() already
    hands one object to every caller of a file)."""
    return EG.component_at(raw, si, list(classes), picker)


#: Pointer scans by file content, across EntityFile instances (the same
#: reloads). Results are read-only to callers (`_scanned`'s contract).
_SCANS: OrderedDict[bytes, tuple] = OrderedDict()
_SCANS_MAX = 256


class EntityFile:
    def __init__(self, raw: bytes, name: str = ""):
        self.cf = cooked.parse(raw)
        validate_layout(self.cf)
        self.objects = [bytearray(s.payload) for s in self.cf.sections[1:-1]]
        self.trailer = bytearray(self.cf.sections[-1].payload)
        self.name = name
        # Components added from here on are placed in their class's run of the
        # vector when written (entity_append.place_new_components).
        self._first_new = len(self.objects)
        self._parts: dict[int, tuple[bytes, EG.Component | None]] = {}
        self._pointers_key: tuple | None = None
        self._pointers: tuple = ({}, {})
        self._index: tuple | None = None
        self._scan_slot: list = [None, None]
        self._parts_classes: list[str] = []

    # ---- reading ---------------------------------------------------------

    @property
    def component_ids(self) -> list[int]:
        return component_vector(bytes(self.trailer))[1]

    def to_bytes(self) -> bytes:
        out = self._emit()
        self._check(out)
        return out

    def _emit(self) -> bytes:
        n = len(self.objects)
        classes = [struct.unpack_from("<I", o, 0)[0] for o in self.objects]
        directory = struct.pack(f"<I{n}I", n, *classes)
        self.cf.sections = ([cooked.Section(directory)]
                            + [cooked.Section(bytes(o)) for o in self.objects]
                            + [cooked.Section(bytes(self.trailer))])
        return place_new_components(cooked.emit(self.cf), self._first_new,
                                    {c.index - 1: c.name for c in self.graph().components},
                                    cf=self.cf)

    def graph(self) -> EG.EntityGraph:
        # Each part is read once and kept until its bytes change: an edit
        # touches a few parts, and re-reading all 1,250 of a hero per lookup
        # (thousands of lookups in a kit) made `rsmm apply` take minutes.
        classes = [c.name for c in self.cf.classes]
        if classes != self._parts_classes:
            self._parts, self._parts_classes = {}, classes
        picker = classes.index("oCEntityCpntPicker") if "oCEntityCpntPicker" in classes else -1
        ctuple = tuple(classes)
        comps = []
        for i, o in enumerate(self.objects):
            hit = self._parts.get(i)
            if hit is None or hit[0] != o:
                raw = bytes(o)
                hit = (raw, _component_at(raw, i + 1, ctuple, picker))
                self._parts[i] = hit
            if hit[1] is not None:
                comps.append(hit[1])
        return EG.EntityGraph(self.name, comps)

    def component(self, name: str) -> EG.Component:
        """The unique component called ``name`` (or ``Group\\Name``)."""
        hits = [c for c in self.graph().components if name in (c.name, c.path)]
        if len(hits) != 1:
            raise EntityEditError(f"{len(hits)} components named {name!r}")
        return hits[0]

    def _class(self, obj: int) -> str:
        return self.cf.classes[struct.unpack_from("<I", self.objects[obj], 0)[0]].name

    def _payload(self, obj: int) -> bytearray:
        return self.trailer if obj == len(self.objects) else self.objects[obj]

    # ---- sub-object ownership --------------------------------------------

    def pointers(self) -> tuple[dict[int, Pointer], dict[int, list[Pointer]]]:
        """``(owned, ambiguous)``: each sub-object id's pointer, and the
        candidates for those whose pointer could not be pinned down. Kept
        until the file changes (a clone asks twice, a kit clones dozens of
        times, and each answer scans every object)."""
        owned, ambiguous = self._scanned()
        return dict(owned), {k: list(v) for k, v in ambiguous.items()}

    def _scanned(self) -> tuple[dict[int, Pointer], dict[int, list[Pointer]]]:
        """``pointers()`` without the defensive copies (callers must not
        mutate); a new scan drops the ``subtree`` index built on the old one."""
        # The file as last scanned, compared byte for byte: objects are edited
        # in place (pointers re-packed at the same length), so nothing short of
        # the bytes can tell, and a compare is a memcmp where hashing the whole
        # file on every call was most of a kit's clone time.
        key = (tuple(c.name for c in self.cf.classes), bytes(self.trailer))
        if (self._pointers_key is None or self._pointers_key[0] != key
                or self._pointers_key[1] != self.objects):
            objs = [bytes(o) for o in self.objects]
            # The same content scanned by another instance (a reload) is the
            # same answer: the scan reads only the classes, objects and trailer.
            h = hashlib.sha1(repr(key[0]).encode())
            h.update(key[1])
            for o in objs:
                h.update(len(o).to_bytes(4, "little"))
                h.update(o)
            digest = h.digest()
            hit = _SCANS.get(digest)
            if hit is None:
                hit = _SCANS[digest] = [self._scan_pointers(), None]
                if len(_SCANS) > _SCANS_MAX:
                    _SCANS.popitem(last=False)
            else:
                _SCANS.move_to_end(digest)
            self._pointers, self._scan_slot = hit[0], hit
            self._pointers_key = (key, objs)
            self._index = None
        return self._pointers

    def _spans(self, o: int, special: set[int],
               node_cls: int | None = None) -> tuple[tuple[int, int], ...]:
        """``_raw_spans`` of object ``o`` (the trailer when ``o`` is past the
        objects)."""
        p = self.objects[o] if o < len(self.objects) else self.trailer
        return _raw_spans(bytes(p), frozenset(special), node_cls)

    def _scan_pointers(self) -> tuple[dict[int, Pointer], dict[int, list[Pointer]]]:
        n = len(self.objects)
        comps = set(self.component_ids)
        is_sub = [x not in comps for x in range(n)]
        names = [c.name for c in self.cf.classes]
        special = {names.index(x) for x in ("oCEntityCpntPicker", "oCEntityValueUnion")
                   if x in names}
        node_cls = (names.index("oCEntityCpntNodeSettings")
                    if "oCEntityCpntNodeSettings" in names else None)
        vec: dict[int, list[Pointer]] = defaultdict(list)
        single: dict[int, list[Pointer]] = defaultdict(list)
        for o in range(n + 1):
            p = self._payload(o)
            start = 4
            if o == n:
                voff, ids = component_vector(bytes(p))
                start = voff + 4 + 4 * len(ids)
            for a, b in self._spans(o, special, node_cls):
                i = max(a, start)
                while i + 4 <= b:
                    c = struct.unpack_from("<I", p, i)[0]
                    if 1 <= c <= 4096 and i + 4 + 4 * c <= b:
                        ids = struct.unpack_from(f"<{c}I", p, i + 4)
                        if all(x < n and is_sub[x] for x in ids):
                            for j, x in enumerate(ids):
                                vec[x].append(Pointer(o, i + 4 + 4 * j))
                            i += 4 + 4 * c
                            continue
                    if c < n and is_sub[c]:
                        single[c].append(Pointer(o, i))
                    i += 1
        owned: dict[int, Pointer] = {}
        ambiguous: dict[int, list[Pointer]] = {}
        for x in (x for x in range(n) if is_sub[x]):
            if len(vec[x]) == 1:
                owned[x] = vec[x][0]
            elif not vec[x] and len(single[x]) == 1:
                owned[x] = single[x][0]
            else:
                ambiguous[x] = vec[x] + single[x]
        # A class owns the same kinds of sub-object throughout a file (a
        # Tester its conditions, an Fx its setups), so pairs read off the
        # unambiguous pointers narrow a candidate list whose id also occurs as
        # plain data (0x400 and 0x500 are common numbers).
        pairs = {(self._owner_class(p.owner), self._class(x)) for x, p in owned.items()}
        # Same idea one level finer: a field holding the number 0x400 sits at
        # one fixed offset in every object of a class (Update 6 took Piper past
        # 1024 objects, and eight cine blocs carry 0x400 at +12 while the ninth
        # owns #1024 at +117), so a candidate at an offset no real pointer of
        # that pair uses is data. Still only taken when exactly one is left.
        at = {(self._owner_class(p.owner), self._class(x), p.offset) for x, p in owned.items()}
        for x, cands in list(ambiguous.items()):
            fit = [p for p in cands if (self._owner_class(p.owner), self._class(x)) in pairs]
            # A vector hit outranks a single one -- unless no real pointer of
            # that class pair exists, in which case the "vector" is data too.
            vfit = [p for p in vec[x] if p in fit]
            if len(fit) > 1:
                fit = [p for p in fit
                       if (self._owner_class(p.owner), self._class(x), p.offset) in at] or fit
                vfit = [p for p in vfit if p in fit]
            if len(fit) == 1 and not (vfit and fit[0] not in vfit):
                owned[x] = fit[0]
                del ambiguous[x]
        # The same offset rule counted from the END of the field run: an owner
        # whose name string comes first puts its id list at a varying offset
        # from the start but a fixed distance before the next marker. Measured
        # on a scratch hero's "Ability Trait" Fx: bytes `01000000 00 01000000
        # 00010000` hold a field 1 and then count 1 / #256, so #256 reads at
        # +117, +122 and +127 in its own owner (and as data in 400+ others);
        # only +127, 4 bytes before the marker, matches every real Fx setup.
        def tail(p: Pointer) -> int | None:
            return next((b - p.offset for a, b in self._spans(p.owner, special, node_cls)
                         if a <= p.offset < b), None)
        tails = {(self._owner_class(p.owner), self._class(x), tail(p))
                 for x, p in owned.items()} if ambiguous else set()
        for x, cands in list(ambiguous.items()):
            fit = [p for p in cands
                   if (self._owner_class(p.owner), self._class(x), tail(p)) in tails]
            if len(fit) == 1:
                owned[x] = fit[0]
                del ambiguous[x]
        # Last, the neighbours: an owner's id list is consecutive ids in
        # consecutive u32 slots, so a candidate whose owner also owns x-1 in the
        # slot before it or x+1 in the slot after sits INSIDE that list.
        # Measured on Wolves_Model (Update 6): #512 is a number 212 places
        # spell, and only `Attack Giant Leap Condition` holds #510/#511 at
        # +257/+261, #512 at +265 and #513 at +269. Taken only when exactly one
        # candidate has a neighbour.
        for x, cands in list(ambiguous.items()):
            near = [p for p in cands
                    if any((q := owned.get(y)) is not None and q.owner == p.owner
                           and q.offset == p.offset + d
                           for y, d in ((x - 1, -4), (x + 1, 4)))]
            if len(near) == 1:
                owned[x] = near[0]
                del ambiguous[x]
        # Looser still, among candidates whose owner class owns this class
        # elsewhere: the one whose owner holds x-1 or x+1 ANYWHERE (sub-object
        # ids are handed out in serialization order, so an owner's subs sit
        # together; Merlin's #1280 is an Fx setup that two Fx parts spell, and
        # only the one that owns #1279 holds it). Only when exactly one does.
        for x, cands in list(ambiguous.items()):
            fit = [p for p in cands if (self._owner_class(p.owner), self._class(x)) in pairs]
            near = [p for p in fit
                    if any((q := owned.get(y)) is not None and q.owner == p.owner
                           for y in (x - 1, x + 1))]
            if len(near) == 1:
                owned[x] = near[0]
                del ambiguous[x]
        # Last, subtree()'s rule: a candidate whose owner's class owns NO
        # sub-object anywhere in the file is data. A lent Romeo FMod event
        # holds the number 35 where a scratch hero's #35 node is owned by a
        # node part (Kintaro Trait template, 2026-11-21). Only when one is left.
        owners = {self._owner_class(p.owner) for p in owned.values()}
        for x, cands in list(ambiguous.items()):
            fit = [p for p in cands if self._owner_class(p.owner) in owners]
            if len(fit) == 1:
                owned[x] = fit[0]
                del ambiguous[x]
        return owned, ambiguous

    def _owner_class(self, obj: int) -> str:
        return "(entity)" if obj == len(self.objects) else self._class(obj)

    def subtree(self, objs: set[int]) -> list[int]:
        """Every sub-object ``objs`` own, transitively. Fails closed when one
        of them might own an ambiguous sub-object."""
        children, suspects = self._subtree_index()
        for x, cands in suspects:
            if any(p.owner in objs for p in cands):
                raise EntityEditError(
                    f"cannot tell whether sub-object #{x} ({self._class(x)}) belongs to "
                    f"what is being copied ({len(cands)} candidate pointers)")
        out: list[int] = []
        todo = deque(sorted(objs))
        seen = set(objs)
        while todo:
            for x in children.get(todo.popleft(), ()):
                if x not in seen:
                    seen.add(x)
                    out.append(x)
                    todo.append(x)
        return out

    def _subtree_index(self) -> tuple[dict[int, list[int]], list[tuple[int, list[Pointer]]]]:
        """``(children, suspects)`` for ``subtree``, built once per scan: each
        owner's sub-objects in id order, and each ambiguous sub-object with the
        candidate pointers that could own it. Rebuilding both on every call
        (a scan of every pointer per node) made a kit's clones quadratic."""
        owned, ambiguous = self._scanned()
        if self._index is not None:
            return self._index
        if self._scan_slot[1] is not None:          # built by another instance of this content
            self._index = self._scan_slot[1]
            return self._index
        children: dict[int, list[int]] = defaultdict(list)
        for x in sorted(owned):
            children[owned[x].owner].append(x)
        # Only a candidate whose owner's class owns this class of sub-object
        # somewhere in the file can be the owner: the id also occurs as plain
        # data (0x300, 0x500, 0x600 are common numbers), and a copied part
        # holding it as data does not own it. Without such evidence every
        # candidate still counts (fail closed).
        pairs = {(self._owner_class(p.owner), self._class(x)) for x, p in owned.items()}
        # And a candidate whose owner's class owns NO sub-object anywhere in the
        # file is data too: a State is only link lists (no State owns a
        # sub-object in any hero file), so Scarlet's "Event Wolf Secondary
        # Ability Active" spelling #1536 inside a picker does not own it.
        owners = {o for o, _ in pairs}
        suspects = []
        for x, cands in ambiguous.items():
            fit = [p for p in cands if (self._owner_class(p.owner), self._class(x)) in pairs]
            suspects.append((x, fit or [p for p in cands if self._owner_class(p.owner) in owners]))
        self._index = self._scan_slot[1] = (dict(children), suspects)
        return self._index

    # ---- clone -------------------------------------------------------------

    def clone(self, names: list[str], *, rename: dict[str, str] | None = None,
              group: dict[str, str] | None = None, seed: str = "",
              source: EntityFile | None = None,
              clear_override: bool = False) -> dict[str, str]:
        """Copy the named components (and everything they own) into this file.

        ``rename`` maps old component names or ``group\\name`` paths to new ones;
        ``group`` maps old group names to new ones. Links among the copied
        components point at the copies; links out of the set are left alone.
        ``source`` copies from another entity (the class table is extended as
        needed). Returns ``{old path: new path}``. Every copy gets a fresh GUID
        derived from ``seed`` (keep it stable to rebuild byte-identically)."""
        src = source or self
        rename, group = rename or {}, group or {}
        g = src.graph()
        by_name = {}
        for want in names:
            hits = [c for c in g.components if want in (c.name, c.path)]
            if len(hits) != 1:
                raise EntityEditError(f"{len(hits)} components named {want!r}")
            by_name[hits[0].index - 1] = hits[0]
        comps = sorted(by_name)
        subs = src.subtree(set(comps))
        owned, _amb = src.pointers()

        base = len(self.objects)
        new_id = {old: base + i for i, old in enumerate(comps + subs)}
        guid = {c.guid: _mint(seed, c.guid) for c in by_name.values()}
        taken = {c.guid for c in self.graph().components}
        if any(v in taken for v in guid.values()):
            raise EntityEditError("a minted GUID collides; change the seed")
        paths: dict[str, str] = {}
        for c in by_name.values():
            ng, nn = group.get(c.group, c.group), rename.get(c.path, rename.get(c.name, c.name))
            paths[c.path] = f"{ng}\\{nn}" if ng else nn

        # A copy from another entity is referenced by THIS file's name: a link
        # among the copies kept the donor's (`[State] Hero_Romeo_Juliet_Common\...`)
        # in its label, which no reference in a shipped file ever carries.
        scope = self._scope() if src is not self else None
        payloads: list[bytearray] = []
        for old in comps + subs:
            p = bytearray(src.objects[old])
            for x, ptr in owned.items():              # re-point owned sub-objects
                if ptr.owner == old and x in new_id:
                    struct.pack_into("<I", p, ptr.offset, new_id[x])
            payloads.append(p)
        for i, old in enumerate(comps + subs):
            p = payloads[i]
            for a, b in guid.items():                 # own GUID + links to copies
                p[:] = p.replace(a, b)
            p[:] = _rewrite_ref_paths(bytes(p), src.cf, paths, set(guid.values()), scope)
            if old in by_name:
                c = by_name[old]
                p[:] = _rewrite_header(bytes(p), rename.get(c.path, rename.get(c.name, c.name)),
                                       group.get(c.group, c.group))
            if src is not self:
                needed = class_closure(bytes(p), src.cf)
                own_cls = src._class(old)
                up = upgrade_for(self.cf, src.cf, own_cls) if old in by_name else None
                if up is not None:
                    needed = needed - {own_cls}
                extend_class_table(self.cf, src.cf, needed)
                p[:] = _remap_class_tags(bytes(p), src.cf, self.cf)
                if up is not None:
                    p[:] = up(bytes(p), self.cf)
            if clear_override and old in by_name and by_name[old].override is not None:
                start, end = _override_span(p, by_name[old].name)
                p[start:end] = self._picker(None)
        self.objects.extend(payloads)
        voff, ids = component_vector(bytes(self.trailer))
        ids = ids + [new_id[o] for o in comps]
        self.trailer[voff:voff + 4 + 4 * (len(ids) - len(comps))] = (
            struct.pack("<I", len(ids)) + struct.pack(f"<{len(ids)}I", *ids))
        # Checked when written (to_bytes): a full check per copy made a kit of
        # dozens of copies take minutes.
        return paths

    # ---- fields ------------------------------------------------------------

    def _field(self, comp: str, field: str) -> tuple[EG.Component, EF.Field, int]:
        c = self.component(comp)
        base, _, idx = field.partition("[")
        f = EF.named(c, base)
        if f is None:
            names = [x.name for x in EF.fields(c)]
            have = ", ".join(f"{EF.readable(c.cls, n)} ({n})" if EF.readable(c.cls, n) != n
                             else n for n in names)
            raise EntityEditError(f"{c.name!r} has no field {base!r}; have {have}")
        if idx:
            f = f.items[int(idx.rstrip("]"))]
        return c, f, len(self.objects[c.index - 1]) - len(c.body)

    def _list_item_literal(self, comp: str, field: str) -> tuple[EG.Component, EF.Field, int]:
        """``entries[0][1]``: the n-th literal inside one item of an object list,
        e.g. the number in a selector's entry (a projectile's stagger power).
        Returns the component, the item and ``n``."""
        base, _, idx = field.partition("[")
        c = self.component(comp)
        f = EF.named(c, base)
        i, n = (int(x) for x in idx.rstrip("]").split("]["))
        if f is None or not 0 <= i < len(f.items) or f.items[i].kind != "obj":
            raise EntityEditError(f"{field!r}: {c.name!r} has no object entry {i} in {base!r}")
        return c, f.items[i], n

    def _value_literal(self, c: EG.Component, f: EF.Field, field: str):
        """The union token inside value field ``f`` (offsets within the field)."""
        sub = EG.Component(0, c.cls, "", "", b"", None,
                           body=c.body[f.offset:f.offset + f.size], classes=c.classes)
        u = next((t for t in EG.tokens(sub) if t.kind == "value"), None)
        if u is None:
            raise EntityEditError(f"{field!r} holds no literal")
        return u

    def get_value(self, comp: str, field: str) -> int | float | bool | str:
        """Read the literal ``set_value`` writes for the same ``field``: a raw
        bool/u32/f32/str field, the number in a value field, ``obj[n]``,
        ``entries[i][n]`` or ``cinebloc[i].start``. A value field that reads its
        number from elsewhere has no inline literal to read and is refused."""
        base, _, idx = field.partition("[")
        if idx and "][" in idx:
            c, item, n = self._list_item_literal(comp, field)
            return self._get_obj_literal(c, item, n, field)
        if base == "cinebloc":
            i, _, prop = idx.partition("]")
            if prop != ".start" or not i.isdigit():
                raise EntityEditError(f"{field!r}: a cine bloc reads only its start, "
                                      "as cinebloc[i].start")
            _c, sub = self._cinebloc(comp, int(i))
            return struct.unpack_from("<f", self.objects[sub], 4)[0]
        if idx:
            c = self.component(comp)
            f = EF.named(c, base)
            if f is not None and f.kind == "obj" and not f.items:
                return self._get_obj_literal(c, f, int(idx.rstrip("]")), field)
        c, f, at = self._field(comp, field)
        p = self.objects[c.index - 1]
        if f.kind in EF._PRIM:
            fmt = {"bool": "<?", "u32": "<I", "f32": "<f"}[f.kind]
            return struct.unpack_from(fmt, p, at + f.offset)[0]
        if f.kind == "str":
            n = struct.unpack_from("<I", p, at + f.offset)[0]
            return bytes(p[at + f.offset + 4:at + f.offset + 4 + n]).decode("latin-1")
        if f.kind != "value":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a literal")
        u = self._value_literal(c, f, field)
        kind = u.text.split()[0]
        fmt = {"f32": "<f", "int": "<i", "bool": "<?"}.get(kind)
        if fmt is None:
            raise EntityEditError(f"{field!r} is a {kind}; only a number or bool is read")
        if p[at + f.offset + 8]:
            raise EntityEditError(f"{field!r} reads its number from elsewhere, "
                                  "so it has no literal of its own")
        return struct.unpack_from(fmt, p, at + f.offset + u.offset + 16)[0]

    def _set_old_bytes(self, c: EG.Component, span: EF.Field, value, field: str) -> None:
        """Write hex over the bytes ``field`` named before ``c``'s class got a
        schema (:func:`EF.old_bytes`). The part must read as the same fields
        afterwards: a changed count, string length or flag that gates other
        fields would have the game misread the rest of the entity file."""
        if not isinstance(value, str):
            raise EntityEditError(f"{field!r} is {span.size} bytes: give them as hex")
        raw = _hex_bytes(field, span.size, value)

        def layout(body: bytes) -> list[tuple[str, int, int]]:
            return [(x.name, x.offset, x.size) for f in EF.fields(replace(c, body=body))
                    for x in (f, *f.items)]

        end = span.offset + span.size
        body = c.body[:span.offset] + raw + c.body[end:]
        if layout(body) != layout(c.body):
            have = ", ".join(f.name for f in EF.fields(c)
                             if f.offset < end and f.offset + f.size > span.offset)
            raise EntityEditError(f"{field!r}: {value!r} does not read as {have}, "
                                  f"the fields {c.name!r} has in those bytes")
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body)
        p[at + span.offset:at + end] = raw

    def set_value(self, comp: str, field: str, value) -> None:
        """Set a literal: a raw bool/u32/f32 field, the union inside a value
        field (keeping its type; ints and floats convert), or ``obj[n]``: the
        n-th scalar literal inside an object field, e.g. a spawner's
        ``position[8]`` (the spawn's yaw; see ``_set_obj_literal``)."""
        base, _, idx = field.partition("[")
        if idx and "][" in idx:
            c, item, n = self._list_item_literal(comp, field)
            self._set_obj_literal(c, item, n, value, field)
            return
        if base == "cinebloc":
            # `cinebloc[i].start`: when bloc i of an animatic's timeline fires.
            i, _, prop = idx.partition("]")
            if prop != ".start" or not i.isdigit():
                raise EntityEditError(f"{field!r}: a cine bloc sets only its start, "
                                      "as cinebloc[i].start")
            _c, sub = self._cinebloc(comp, int(i))
            struct.pack_into("<f", self.objects[sub], 4, float(value))
            return
        if idx:
            c = self.component(comp)
            f = EF.named(c, base)
            if f is not None and f.kind == "obj" and not f.items:
                if isinstance(value, str):
                    self._set_obj_string(c, f, int(idx.rstrip("]")), value, field)
                else:
                    self._set_obj_literal(c, f, int(idx.rstrip("]")), value, field)
                return
        c = self.component(comp)
        span = EF.old_bytes(c, field)
        if span is not None and (isinstance(value, str) or span.kind not in EF._PRIM):
            self._set_old_bytes(c, span, value, field)
            return
        c, f, at = self._field(comp, field)
        p = self.objects[c.index - 1]
        if f.kind in EF._PRIM:
            gated = [e[0] for e in EF.SCHEMAS.get(c.cls, ())
                     if len(e) > 2 and e[2] in (f.name, "!" + f.name)]
            if gated and _as(f.kind, value) != struct.unpack_from(
                    {"bool": "<?", "u32": "<I", "f32": "<f"}[f.kind], p, at + f.offset)[0]:
                # The record holds those fields only for one value of this
                # flag: flipping it in place leaves them in (or out of) the
                # bytes and the game misreads the rest of the entity file.
                raise EntityEditError(f"{field!r} decides whether {', '.join(gated)} "
                                      "is stored, so it cannot be changed in place")
            struct.pack_into({"bool": "<?", "u32": "<I", "f32": "<f"}[f.kind], p,
                             at + f.offset, _as(f.kind, value))
            return
        if f.kind == "str":
            p[at + f.offset:at + f.offset + f.size] = _lstr(str(value))
            return
        if f.kind == "bytes":
            # Undecoded bytes: a hex string of exactly the field's size, or for
            # a single byte (a damage record's bytes_30, 1 on bombs and 0 on DoT
            # damage) also a 0..255 integer or true/false.
            if isinstance(value, str):
                raw = _hex_bytes(field, f.size, value)
            elif isinstance(value, int) and f.size == 1 and 0 <= value <= 255:
                raw = bytes([int(value)])
            elif f.size == 1:
                raise EntityEditError(f"{field!r} is one byte: give 0..255 or true/false")
            else:
                raise EntityEditError(f"{field!r} is {f.size} bytes: give them as hex")
            p[at + f.offset:at + f.offset + f.size] = raw
            return
        if f.kind != "value":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a literal")
        u = self._value_literal(c, f, field)
        kind = u.text.split()[0]
        if kind == "text" and isinstance(value, str):
            # A one-string text (an "Alive Additional Flags Value" tag): its
            # length-prefixed string swapped, the payload re-framed by to_bytes.
            cur = re.findall(r"'([^']*)'", u.text)
            span = bytes(p[at + f.offset + u.offset:at + f.offset + u.offset + u.size])
            if len(cur) != 1 or span.count(_lstr(cur[0])) != 1:
                raise EntityEditError(f"{field!r} is {u.text}; only a one-string text is set")
            a = at + f.offset + u.offset + span.index(_lstr(cur[0]))
            old = bytes(p)
            p[a:a + len(_lstr(cur[0]))] = _lstr(value)
            try:
                self._check(self.to_bytes())
            except EntityEditError:
                p[:] = old
                raise
            return
        if kind == "resource" and isinstance(value, str):
            old = bytes(p)
            uoff = u.offset
            if p[at + f.offset + 8]:
                # A sourced picker becomes a literal first, as for numbers below.
                a, b = at + f.offset + 8, at + f.offset + u.offset
                p[a:b] = b"\x00"
                uoff = 9
            u_at = at + f.offset + uoff
            span = bytes(p[u_at:u_at + u.size])
            try:
                if len(span) < 28 or struct.unpack_from("<II", span, 8) != (9, 0):
                    raise EntityEditError(f"{field!r} is {u.text}; expected literal resource union")
                pkg_len = struct.unpack_from("<I", span, 16)[0]
                if not pkg_len:
                    # A sourced or unset slot's union is blank: no package ('3D',
                    # 'FX', 'Ui'...) to keep, and guessing one would misload.
                    raise EntityEditError(f"{field!r} holds a blank resource with no package; "
                                          "set the part it reads from, or a filled slot")
                path_off = 20 + pkg_len
                if path_off + 8 > len(span):
                    raise EntityEditError(f"{field!r}: malformed resource union")
                path_len = struct.unpack_from("<I", span, path_off)[0]
                if path_off + 4 + path_len + 4 != len(span):
                    raise EntityEditError(f"{field!r}: unexpected trailing bytes in resource union")
                p[u_at + path_off:u_at + path_off + 4 + path_len] = _lstr(value)
                self._check(self.to_bytes())
            except EntityEditError:
                p[:] = old
                raise
            return
        fmt = {"f32": "<f", "int": "<i", "bool": "<?", "vec2": "<2f", "vec3": "<3f",
               "vec4": "<4f"}.get(kind)
        if fmt is None:
            raise EntityEditError(f"{field!r} is a {kind}; only numbers and vectors are set")
        uoff = u.offset
        if p[at + f.offset + 8]:
            # A SOURCED picker reads its number from elsewhere and never reads
            # its inline one, so writing that alone changes nothing in game.
            # Make it a literal first: `00` + union is the shape of all 6490
            # literal pickers in the corpus; a sourced one is `01 00` + picker
            # + accessor, or `01 01` + a 4-byte global-value key, + union.
            a, b = at + f.offset + 8, at + f.offset + u.offset
            p[a:b] = b"\x00"
            uoff = 9
        vals = value if isinstance(value, (list, tuple)) else [value]
        conv = {"f32": float, "int": int, "bool": bool}.get(kind, float)
        struct.pack_into(fmt, p, at + f.offset + uoff + 16, *[conv(v) for v in vals])

    def _obj_token_span(self, c: EG.Component, f: EF.Field, kind: str, n: int,
                        label: str) -> tuple[int, int]:
        """``(start, end)`` in ``c.body`` of the n-th ``kind`` token inside object
        field ``f`` (a reference's span is its whole picker, a string's its
        length-prefixed text)."""
        sub = EG.Component(0, c.cls, "", "", b"", None,
                           body=c.body[f.offset:f.offset + f.size], classes=c.classes)
        toks = [t for t in EG.tokens(sub) if t.kind == kind]
        if not 0 <= n < len(toks):
            raise EntityEditError(f"{label!r}: {f.name} holds {len(toks)} {kind}s, no index {n}")
        t = toks[n]
        return f.offset + t.offset, f.offset + t.offset + t.size

    def _set_obj_string(self, c: EG.Component, f: EF.Field, n: int, text: str,
                        label: str) -> None:
        """Replace the n-th string inside an object field, e.g. a spawner's
        ``template[1]`` (the entity it spawns). The payload may change length;
        ``to_bytes`` re-frames it, as a clone's renamed paths already do."""
        a, b = self._obj_token_span(c, f, "string", n, label)
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body)
        old = bytes(p)
        p[at + a:at + b] = _lstr(text)
        try:
            self._check(self.to_bytes())
        except EntityEditError:
            p[:] = old
            raise

    def _obj_literal_at(self, c: EG.Component, f: EF.Field, n: int,
                        label: str) -> tuple[bytearray, int, str]:
        """``(object bytes, offset of the data, kind)`` of the n-th literal inside
        object field ``f``; what ``_set_obj_literal`` writes and
        ``_get_obj_literal`` reads."""
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body) + f.offset
        sub = EG.Component(0, c.cls, "", "", b"", None,
                           body=c.body[f.offset:f.offset + f.size], classes=c.classes)
        lits = [t for t in EG.tokens(sub) if t.kind == "value"]
        if not lits:
            p = self.objects[self._pointee(c, f, len(p) - len(c.body))]
            at = 0
            sub = EG.Component(0, c.cls, "", "", b"", None, body=bytes(p), classes=c.classes)
            lits = [t for t in EG.tokens(sub) if t.kind == "value"]
        if not 0 <= n < len(lits):
            raise EntityEditError(f"{label!r}: {f.name} holds {len(lits)} literals, "
                                  f"no index {n}")
        u = lits[n]
        return p, at + u.offset + 16, u.text.split()[0]

    def _get_obj_literal(self, c: EG.Component, f: EF.Field, n: int, label: str):
        p, off, kind = self._obj_literal_at(c, f, n, label)
        fmt = {"f32": "<f", "int": "<i", "bool": "<?"}.get(kind)
        if fmt is None:
            raise EntityEditError(f"{label!r} is a {kind} inside an object; only "
                                  f"an f32/int/bool literal there is read")
        return struct.unpack_from(fmt, p, off)[0]

    def _set_obj_literal(self, c: EG.Component, f: EF.Field, n: int, value, label: str) -> None:
        """The n-th literal inside an object field, counted as ``--show`` prints
        them. A spawner carries two transform-shaped blocks. ``position``:
        vec3, vec3 (0 0 1), f32 x4 (offset in 3-5), vec3, rotation in
        radians (7-9, yaw = 8), vec3, scale (11-13) -- the rotation is what
        the shipped scrap spawners set (1.5708). ``transform``: offset (0-2),
        vec3, rotation (4-6, yaw = 5), vec3, scale (8-10) -- 18 shipped
        spawners set one; a hero ability spawn IGNORES its yaw (four
        shockwaves turned by it all went the way the hero faced, 2026-09-26).
        Every literal's data starts 16 bytes into its token, as in a value
        field: a scalar there, a vecN's floats packed from there (read off
        ``position``'s ``vec3 0 0 1``: its 1.0 sits at +24)."""
        p, off, kind = self._obj_literal_at(c, f, n, label)
        fmt = {"f32": "<f", "int": "<i", "bool": "<?",
               "vec2": "<2f", "vec3": "<3f", "vec4": "<4f"}.get(kind)
        if fmt is None:
            raise EntityEditError(f"{label!r} is a {kind} inside an object; only "
                                  f"f32/int/bool/vecN literals there can be set")
        if kind.startswith("vec"):
            vals = list(value) if isinstance(value, (list, tuple)) else []
            if len(vals) != int(kind[3]):
                raise EntityEditError(f"{label!r} is a {kind}; give {kind[3]} numbers")
            struct.pack_into(fmt, p, off, *map(float, vals))
            return
        conv = {"f32": float, "int": int, "bool": bool}[kind]
        struct.pack_into(fmt, p, off, conv(value))

    def set_flags(self, comp: str, flags: int) -> None:
        """Set component ``comp``'s record header flags (``EG.Component.flags``:
        on a state, bit ``EG.EVENT_FLAG`` makes it a one-frame event; 0x100 is
        set on pure data parts: values, traversers, and a tester only ever READ
        as a condition, never switched on to fire)."""
        c = self.component(comp)
        p = self.objects[c.index - 1]
        struct.pack_into("<I", p, _header_at(bytes(p))[1], flags)

    def set_ref(self, comp: str, field: str, target: str | None) -> None:
        """Point a reference (``ref`` field, list element ``name[i]``, the
        reference inside a value field, or ``obj[n]``: the n-th reference
        inside an object field, counting the empty ones ``--tokens`` shows, or
        ``list[i][n]``: the n-th reference inside item i of an object list, e.g.
        a selector's ``entries[0][0]`` (its condition) and ``entries[0][1]``
        (its value)) at component ``target`` or at nothing."""
        base, _, idx = field.partition("[")
        if base == "cinebloc":
            # `cinebloc[i]`: the part bloc i of an animatic's timeline acts on.
            c, sub = self._cinebloc(comp, int(idx.rstrip("]")))
            self._repoint(sub, *self._only_picker(sub, f"{c.name}.{field}"), target,
                          f"{c.name}.{field}")
            return
        c = self.component(comp)
        fo = EF.named(c, base)
        item, _, nth = idx.partition("][")
        if nth and fo is not None and fo.kind == "obj[]":
            i, n = int(item), int(nth.rstrip("]"))
            if not 0 <= i < len(fo.items):
                raise EntityEditError(f"{c.name!r}: {base} has {len(fo.items)} items, no {i}")
            f, at = fo.items[i], len(self.objects[c.index - 1]) - len(c.body)
            a, b = self._obj_token_span(c, f, "ref", n, field)
        elif idx and fo is not None and fo.kind == "obj" and not fo.items:
            f, at = fo, len(self.objects[c.index - 1]) - len(c.body)
            a, b = self._obj_token_span(c, f, "ref", int(idx.rstrip("]")), field)
        else:
            c, f, at = self._field(comp, field)
            if f.kind == "value" and target and " <- " not in f.text:
                # A literal number: make the slot READ the target instead (the
                # bomb's copied damage record, whose amount is a plain 50).
                self.source_value(comp, self.value_slot(c, f), target)
                return
            if f.kind == "obj" and not idx:
                # An object field that points at a sub-object (a tester's
                # `test`: a Simple Bool Test reading one state): its reference.
                sub = self._pointee(c, f, at)
                self._repoint(sub, *self._only_picker(sub, f"{c.name}.{field}"), target,
                              f"{c.name}.{field}")
                return
            a, b = self._picker_span(c, f)
        self._repoint(c.index - 1, at + a, at + b, target, f"{c.name}.{field}")

    def _repoint(self, obj: int, a: int, b: int, target: str | None, what: str) -> None:
        """Replace the picker at ``[a, b)`` of object ``obj`` with one naming
        ``target`` (or nothing), fixing the accessor and talent-card format
        that follow it."""
        old = bytes(self.objects[obj][a:b])
        buf = self.objects[obj]
        if target is None and buf[a - 2:a] == b"\x01\x00" \
                and buf[b + 4:b + 8] == cooked.MARK_BEGIN:
            # A link inside a NUMBER slot goes back to its plain number: the
            # slot is `01 00 <picker> <u32 accessor> <number>` when it reads a
            # part and `00 <number>` when it holds the number itself (Piper's
            # aim node has both), so drop the flag, picker and accessor and
            # keep the number. An empty picker would need an accessor for
            # nothing, which the game never writes.
            linked = bytes(buf[a - 2:b + 4])
            buf[a - 2:b + 4] = b"\x00"
            try:
                self._check(self.to_bytes())
            except EntityEditError as e:
                buf[a - 2:a - 1] = linked              # leave the file as it was
                raise EntityEditError(f"cannot unlink {what}: {e}") from e
            return
        new = self._picker(target)
        # A reference inside a value picker is followed by the ACCESSOR the
        # target is read with, which depends on the target's class and value
        # type; a stale one reads the new target with the wrong method and
        # returns garbage (entity_append.fix_accessor has the RE).
        # Learn the accessors BEFORE the swap: afterwards this very picker
        # reads the target with its stale accessor, `resolve` counts it as the
        # file's own evidence and keeps it. A bleed modifier moved from a
        # selector onto an operation kept the selector's 0x0fd2c964 and dealt
        # 0 bleed in game (Blood Wolf, 2026-11-01).
        try:
            acc = _Accessors(cooked.parse(self._emit()))
        except (EntityAppendError, EntityEditError) as e:
            raise EntityEditError(f"cannot point {what} at {target!r}: {e}") from e
        self.objects[obj][a:b] = new
        label_end = a + len(new) - 4
        p = bytes(self.objects[obj])
        try:
            p = fix_accessor(p, label_end, old[8:24], new[8:24], acc,
                             _picker_path(old), _picker_path(new))
            p = fix_format_slot(p, a, label_end, new[8:24], acc)
        except (EntityAppendError, EntityEditError) as e:
            self.objects[obj][a:a + len(new)] = old      # leave the file as it was
            raise EntityEditError(f"cannot point {what} at {target!r}: {e}") from e
        self.objects[obj][:] = p

    def _cinebloc(self, comp: str, i: int) -> tuple[EG.Component, int]:
        """``(component, sub-object id)`` of bloc ``i`` of ``comp``'s animatic
        timeline. The inline ``oCCinematic`` holds ``u32 count`` + the blocs'
        ids; a bloc is ``u32 class`` + ``f32 start`` + its own fields (Red's
        Wolf Secondary Ability Default Anim: 5 blocs starting 0, 0.6, 0, 0, 1.02)."""
        c = self.component(comp)
        names = [x.name for x in self.cf.classes]
        p = self.objects[c.index - 1]
        pos = (p.find(_B + struct.pack("<I", names.index("oCCinematic")))
               if "oCCinematic" in names else -1)
        if pos < 0:
            raise EntityEditError(f"{c.name!r} has no cine blocs (an animatic's timeline)")
        count = struct.unpack_from("<I", p, pos + 8)[0]
        if not 0 <= i < count:
            raise EntityEditError(f"{c.name!r} has {count} cine blocs, no {i}")
        return c, struct.unpack_from("<I", p, pos + 12 + 4 * i)[0]

    def add_cinebloc(self, comp: str, target: str, start: float) -> int:
        """Append a new ``oCActivateEntityCpntCineBloc`` (cloned from ``cinebloc[0]``)
        to animatic ``comp``'s ``oCCinematic`` timeline, at ``start`` seconds,
        pointing at ``target``."""
        c, donor_sub = self._cinebloc(comp, 0)
        names = [x.name for x in self.cf.classes]
        p = self.objects[c.index - 1]
        pos = p.find(_B + struct.pack("<I", names.index("oCCinematic")))
        count = struct.unpack_from("<I", p, pos + 8)[0]
        subs = self.subtree({donor_sub})
        owned, _ = self.pointers()
        base = len(self.objects)
        new_id = {old: base + i for i, old in enumerate([donor_sub, *subs])}
        for old in [donor_sub, *subs]:
            obj = bytearray(self.objects[old])
            for x, ptr in owned.items():
                if ptr.owner == old and x in new_id:
                    struct.pack_into("<I", obj, ptr.offset, new_id[x])
            self.objects.append(obj)
        new_sub = new_id[donor_sub]
        struct.pack_into("<f", self.objects[new_sub], 4, float(start))
        self._repoint(new_sub, *self._only_picker(new_sub, f"{c.name}.cinebloc[{count}]"),
                      target, f"{c.name}.cinebloc[{count}]")
        ins = pos + 12 + 4 * count
        p[ins:ins] = struct.pack("<I", new_sub)
        struct.pack_into("<I", p, pos + 8, count + 1)
        return count

    def set_animatic_speed(self, comp: str, speed: float) -> None:
        """Set animatic ``comp``'s play rate (first f32 of ``bytes_8``) and scale
        its ``oCCinematic`` duration by ``old_rate / speed``."""
        if speed <= 0:
            raise EntityEditError(f"{comp!r}: speed must be > 0")
        c, f, at = self._field(comp, "bytes_8")
        if f.size < 4:
            raise EntityEditError(f"{comp!r}: bytes_8 too short for play rate")
        p = self.objects[c.index - 1]
        old_rate = struct.unpack_from("<f", p, at + f.offset)[0]
        if old_rate <= 0:
            old_rate = 1.0
        struct.pack_into("<f", p, at + f.offset, float(speed))
        names = [x.name for x in self.cf.classes]
        pos = (p.find(_B + struct.pack("<I", names.index("oCCinematic")))
               if "oCCinematic" in names else -1)
        if pos >= 0:
            count = struct.unpack_from("<I", p, pos + 8)[0]
            dur_at = pos + 12 + 4 * count
            dur = struct.unpack_from("<f", p, dur_at)[0]
            struct.pack_into("<f", p, dur_at, dur * (old_rate / float(speed)))

    def set_inline_width(self, comp: str, width: float) -> None:
        """Set the literal width (m) on an ``oCEntityCpntGpnTraverserSettings``
        component's ``oCEntityGpnInLineTraverserSettings`` shape."""
        if width <= 0:
            raise EntityEditError(f"{comp!r}: width must be > 0")
        c = self.component(comp)
        if c.cls != "oCEntityCpntGpnTraverserSettings":
            raise EntityEditError(f"{comp!r} is a {c.cls}, not a traverser")
        line = next((s for s in self.subtree({c.index - 1})
                     if self._class(s) == "oCEntityGpnInLineTraverserSettings"), None)
        if line is None:
            raise EntityEditError(f"{comp!r} has no in-line traverser shape")
        p = self.objects[line]
        vp = _B + struct.pack("<I", self._class_index("oCEntityCpntValuePicker"))
        un = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
        offs = []
        i = p.find(vp)
        while i >= 0:
            offs.append(i)
            i = p.find(vp, i + 1)
        if len(offs) < 2:
            raise EntityEditError(f"{comp!r}: in-line traverser lacks width/length pickers")
        a = offs[-2]
        u = p.find(un, a)
        if u < 0 or p[a + 8] != 0 or struct.unpack_from("<I", p, u + 8)[0] != 0:
            raise EntityEditError(f"{comp!r}: in-line width is not a literal decimal")
        struct.pack_into("<f", p, u + 16, float(width))

    def _pointee(self, c: EG.Component, f: EF.Field, at: int) -> int:
        """The sub-object ``c``'s object field ``f`` points at."""
        owned, _ambiguous = self.pointers()
        lo, hi = at + f.offset, at + f.offset + f.size
        hits = [x for x, ptr in owned.items()
                if ptr.owner == c.index - 1 and lo <= ptr.offset < hi]
        if len(hits) != 1:
            raise EntityEditError(f"{c.name!r}.{f.name} points at no single sub-object; "
                                  "use obj[n] for a reference written inside it")
        return hits[0]

    def repoint_targets(self, comp: str, field: str, target: str | list[str]) -> int:
        """Point every collector under ``comp``'s ``field`` selector at
        ``target`` (or distribute them across ``target`` if given a list):
        a named-event sender's ``targets`` lists collectors, each naming the
        spawner whose spawns receive the event (Piper's pet orders name her
        two pet spawners). Returns how many were re-pointed."""
        c, f, at = self._field(comp, field)
        # The selector is written inline in the field; the collectors are the
        # sub-objects it lists, owned by ``comp`` within the field's bytes.
        owned, _ambiguous = self.pointers()
        lo, hi = at + f.offset, at + f.offset + f.size
        subs = sorted(x for x, ptr in owned.items()
                      if ptr.owner == c.index - 1 and lo <= ptr.offset < hi)
        if not subs:
            raise EntityEditError(f"{comp!r}.{field} selects no collector")
        targets = [target] if isinstance(target, str) else list(target)
        for i, x in enumerate(subs):
            t = targets[i % len(targets)]
            label = f"{comp}.{field} collector {x}"
            self._repoint(x, *self._only_picker(x, label), t, label)
        return len(subs)

    def _only_picker(self, obj: int, what: str) -> tuple[int, int]:
        """``(start, end)`` of the one reference object ``obj`` holds."""
        buf = bytes(self.objects[obj])
        names = [x.name for x in self.cf.classes]
        pickers = EG._pickers(buf, names.index("oCEntityCpntPicker"))
        if len(pickers) != 1:
            raise EntityEditError(f"{what} holds {len(pickers)} references, not one")
        a = pickers[0][0]
        return a, a + 32 + struct.unpack_from("<I", buf, a + 24)[0]

    # ---- number slots (value pickers) ----------------------------------------
    #
    # A number slot is an `oCEntityCpntValuePicker`: `00` + a value union holds
    # a literal; `01 00` + a reference + a 4-byte accessor + the union reads the
    # number from another node. The accessor is how the target is read and
    # depends on its class and value type; for an f32 it is one per class across
    # every hero file (surveyed 2026-10-09), which is what lets a brand-new node,
    # one no picker in this file reads yet, be sourced.
    F32_ACCESSOR = {
        "oCEntityCpntValueSettings": 0x0FD2C964,
        "oCEntityCpntValueSelectorSettings": 0x0FD2C964,
        "oCEntityCpntValueOperationsSettings": 0x17AE7811,
        "oCEntityCpntGetValueSettings": 0x16ABF2EB,
        "oCEntityCpntTimerSettings": 0x1683197E,  # TIMER_ELAPSED: ability/talent cooldown UI
        "oCEntityCpntCollisionRaycastSettings": 0x1B5E390A,  # hit distance along ray
    }
    #: A vec3 slot (union type 3) reading a get-value: Piper's rat reads its
    #: attack seed position this way (Hero_Piper_Rat_Pet, 2026-11-03).
    VEC3_ACCESSOR = {
        "oCEntityCpntGetValueSettings": 0x16ABF2EE,
        "oCDtEntityCpntHeroControllerSettings": 0x0FD283D3,
        "oCEntityCpntCollisionRaycastSettings": 0x0FD28686,  # hit/end world position
        "oCEntityCpnt3dNodeSettings": 0x13324D47,  # world position
        "oCEntityCpntValueOperationsSettings": 0x17AE7814,
    }
    #: The same reads of an int node (Free Reroll, charges, the counts).
    INT_ACCESSOR = {
        "oCEntityCpntValueSettings": 0x0FD2C965,
        "oCEntityCpntValueOperationsSettings": 0x17AE780B,
        "oCEntityCpntCounterSettings": 0x1163B1E9,
        "oCEntityCpntValueSelectorSettings": 0x0FD2C965,
    }
    #: A Timer has several number outputs, so reading one names WHICH (RE
    #: 2026-10-20, docs/_re/kinds/items.md): the binder asks the timer's vt[13]
    #: by key. Time left is what "Transformed Time Left Value" and Dash_Crit_
    #: Chance's float test read; elapsed is what hero ability cooldowns and the
    #: one working item countdown (Curse_Lose_Life_Gain_Damage) read.
    TIMER_TIME_LEFT = 0x16831980
    TIMER_ELAPSED = 0x1683197E
    #: Reads of a text node into a text slot (union type 5), one per class
    #: over every shipped entity file (surveyed 2026-12-02: 414 String Format
    #: reads, 161 value / selector reads). A trait or ability description that
    #: shows live numbers reads a String Format this way (Hero_Piper).
    TEXT_ACCESSOR = {
        "oCEntityCpntStringFormatValueSettings": 0x13800D8D,
        "oCEntityCpntValueSettings": 0x0FD2C969,
        "oCEntityCpntValueSelectorSettings": 0x0FD2C969,
        "oCEntityCpntValueSwitchSelectorSettings": 0x0FD2C969,
        "oCEntityCpntGetValueSettings": 0x16ABF2F0,
    }

    def _value_pickers(self, c: EG.Component) -> list[EG.Token]:
        return [t for t in EG.tokens(c)
                if t.kind == "object" and t.text == "oCEntityCpntValuePicker"]

    def value_slot(self, c: EG.Component, f: EF.Field) -> int:
        """Which number slot of ``c`` the value field ``f`` is: the ``n`` of
        :meth:`source_value`. That counts the slots inside object fields too."""
        n = next((i for i, t in enumerate(self._value_pickers(c)) if t.offset == f.offset), None)
        if n is None:
            raise EntityEditError(f"{c.name!r}.{f.name} has no number slot to point")
        return n

    def source_value(self, comp: str, n: int, target: str, *, accessor: int | None = None,
                     external: tuple[bytes, str] | None = None) -> None:
        """Make the n-th number slot of ``comp`` read component ``target`` (a node
        of this file read as the slot's decimal, int, bool, vec3 or text),
        literal or sourced before; its inline value goes (a text slot's
        localized key becomes the blank payload sourced text slots hold).
        ``accessor`` names which output to read, for a target with several (a
        Timer: ``TIMER_ELAPSED`` / ``TIMER_TIME_LEFT``). ``external`` is a
        part of ANOTHER entity this file inherits, as ``(guid, "[Kind] Scope\\Group\\Name")``;
        it needs ``accessor`` and ``target`` is ignored."""
        c = self.component(comp)
        t = None if external else self.component(target)
        vps = self._value_pickers(c)
        if not 0 <= n < len(vps):
            raise EntityEditError(f"{comp!r} has {len(vps)} number slots, no index {n}")
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body) + vps[n].offset + 8          # just past BEGIN + class
        union = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
        u = p.find(union, at)
        if u < 0:
            raise EntityEditError(f"{comp!r}: number slot {n} has no value")
        kind = struct.unpack_from("<I", p, u + 8)[0]
        table = {0: self.F32_ACCESSOR, 1: self.INT_ACCESSOR, 2: self.BOOL_ACCESSOR,
                 3: self.VEC3_ACCESSOR, 5: self.TEXT_ACCESSOR}.get(kind)
        if table is None:
            raise EntityEditError(f"{comp!r}: number slot {n} is not a decimal, int, bool, "
                                  "vec3 or text")
        acc = accessor if accessor is not None else table.get(t.cls if t else "")
        if acc is None:
            want = {5: "text", 3: "a vec3", 2: "a bool", 1: "an int"}.get(kind, "a number")
            raise EntityEditError(f"{target!r} is a {t.cls if t else 'part of another entity'}; "
                                  f"no known way to read it into {want}")
        if kind == 5:
            size = _text_payload_size(p, u + 16)
            if size is None:
                raise EntityEditError(f"{comp!r}: text slot {n} has a layout this edit can't read")
        if external:
            picker = (_B + struct.pack("<I", self._class_index("oCEntityCpntPicker"))
                      + external[0] + _lstr(external[1]) + _E)
        else:
            picker = self._picker(target)
        p[at:u] = b"\x01\x00" + picker + struct.pack("<I", acc)
        u = p.find(union, at)
        if kind == 5:
            # A sourced text slot holds no text of its own: the blank payload
            # every shipped read carries (Hero_Piper's trait description).
            p[u + 16:u + 16 + size] = _TEXT_EMPTY
            return
        if kind == 1:
            struct.pack_into("<i", p, u + 16, 0)
        elif kind == 2:
            p[u + 16] = 0
        else:
            struct.pack_into("<f", p, u + 16, 0.0)

    def append_operand(self, comp: str, target: str) -> None:
        """Add ``target`` (an f32 node of this file) as one more operand of the
        value operation ``comp``: on a multiply, the result is multiplied by it."""
        c = self.component(comp)
        if not c.cls.endswith("ValueOperationsSettings"):
            raise EntityEditError(f"{comp!r} is not a value operation")
        t = self.component(target)
        acc = self.F32_ACCESSOR.get(t.cls)
        if acc is None:
            raise EntityEditError(f"{target!r} is a {t.cls}; no known way to read it as a number")
        toks = EG.tokens(c)
        node = next((i for i, x in enumerate(toks)
                     if x.kind == "object" and x.text == "oCEntityCpntNodeSettings"), None)
        ends = [x for x in toks if x.kind == "end"]
        if node is None or not ends:
            raise EntityEditError(f"{comp!r}: no operation list found")
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body)
        count_at = at + toks[node].offset + 8 + 4             # after BEGIN, class, op id
        item = (struct.pack("<Ii", 0, -1)
                + _B + struct.pack("<I", self._class_index("oCEntityCpntValuePicker"))
                + b"\x01\x00" + self._picker(target) + struct.pack("<I", acc)
                + self._f32_union() + _E)
        last = at + ends[-1].offset
        p[last:last] = item
        struct.pack_into("<I", p, count_at, struct.unpack_from("<I", p, count_at)[0] + 1)

    def _f32_union(self) -> bytes:
        """A decimal value union holding 0, in this file's class numbering, copied
        from one the file already has (BEGIN, class, type 0, u32, f32, END)."""
        union = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
        for p in self.objects:
            i = p.find(union)
            while i >= 0:
                if struct.unpack_from("<I", p, i + 8)[0] == 0 and p[i + 20:i + 24] == _E:
                    return bytes(p[i:i + 16]) + struct.pack("<f", 0.0) + _E
                i = p.find(union, i + 1)
        raise EntityEditError("this file holds no decimal number to copy the shape of")

    #: How a true/false switch reads each kind of node (surveyed 2026-10-09 over
    #: every damage debuff in the game: 76 read a [State], 56 a [Value], 41 an
    #: [Entity Get Value], all with these accessors).
    BOOL_ACCESSOR = {
        "oCEntityCpntStateSettings": 0x0FD2832A,
        "oCEntityCpntValueSettings": 0x0FD2832A,
        "oCEntityCpntGetValueSettings": 0x16ABF2ED,
        # A tester's result (Hero_Red: 39 reads; 424 shipped entity files).
        "oCEntityCpntTesterSettings": 0x103B05AF,
        "oCEntityCpntCollisionRaycastSettings": 0x0FD28685,  # raycast hit bool
    }

    def add_subobject(self, owner: str, list_field: str, donor: EntityFile, obj: int, *,
                      refs: dict[bytes, str] | None = None, switch: str | None = None) -> int:
        """Copy sub-object ``obj`` of ``donor`` into this file, owned by ``owner``
        through its id list ``list_field`` (``u32 count`` + ``count`` u32 ids, as a
        damage record's debuffs). ``refs`` re-points the copy's references (donor
        GUID -> a component of this file); ``switch`` makes its first number slot
        a true/false read of that component (a debuff's "is it on"). Returns the
        new sub-object's id. Fails closed on a donor that owns sub-objects."""
        c = self.component(owner)
        f = EF.named(c, list_field)
        if f is None:
            raise EntityEditError(f"{owner!r} has no field {list_field!r}")
        pad, tail = id_list_bounds(c, f)
        n = struct.unpack_from("<I", c.body, f.offset + pad)[0]
        if f.size != pad + 4 + 4 * n + tail:
            raise EntityEditError(f"{owner!r}.{list_field} is not an id list")
        payload = self._copy_subobject(donor, obj, refs, switch)
        new_id = len(self.objects)
        self.objects.append(payload)
        p = self.objects[c.index - 1]
        at = len(p) - len(c.body) + f.offset + pad
        p[at + 4 + 4 * n:at + 4 + 4 * n] = struct.pack("<I", new_id)
        struct.pack_into("<I", p, at, n + 1)
        return new_id                   # checked when written (to_bytes)

    def replace_subobject(self, owner: str, list_field: str, index: int, donor: EntityFile,
                          obj: int, *, refs: dict[bytes, str] | None = None) -> int:
        """Replace entry ``index`` of ``owner``'s id list ``list_field`` with a
        copy of ``donor``'s sub-object ``obj`` (``add_subobject``'s copy rules).
        The entry keeps its id and its place in the list; only what it is
        changes. Fails closed on an entry that owns sub-objects, which would be
        left behind unreferenced."""
        c = self.component(owner)
        f = EF.named(c, list_field)
        if f is None:
            raise EntityEditError(f"{owner!r} has no field {list_field!r}")
        pad, tail = id_list_bounds(c, f)
        n = struct.unpack_from("<I", c.body, f.offset + pad)[0]
        if f.size != pad + 4 + 4 * n + tail:
            raise EntityEditError(f"{owner!r}.{list_field} is not an id list")
        if not 0 <= index < n:
            raise EntityEditError(f"{owner}.{list_field} has entries 0..{n - 1}")
        old = struct.unpack_from("<I", c.body, f.offset + pad + 4 + 4 * index)[0]
        if self.subtree({old}):
            raise EntityEditError(f"{owner}.{list_field}[{index}] owns sub-objects of its "
                                  "own; not replaced")
        self.objects[old] = bytearray(self._copy_subobject(donor, obj, refs, None))
        return old

    def switch_off_subobject(self, owner: str, list_field: str, index: int) -> int:
        """Turn entry ``index`` of ``owner``'s id list off in place: its first
        number slot (a damage debuff's "is it on", what ``add_subobject``'s
        ``switch`` writes) becomes a literal false, whatever it read before.
        Removing the entry instead would orphan its sub-object. Returns the id."""
        c = self.component(owner)
        f = EF.named(c, list_field)
        if f is None:
            raise EntityEditError(f"{owner!r} has no field {list_field!r}")
        pad, tail = id_list_bounds(c, f)
        n = struct.unpack_from("<I", c.body, f.offset + pad)[0]
        if f.size != pad + 4 + 4 * n + tail:
            raise EntityEditError(f"{owner!r}.{list_field} is not an id list")
        if not 0 <= index < n:
            raise EntityEditError(f"{owner}.{list_field} has entries 0..{n - 1}")
        oid = struct.unpack_from("<I", c.body, f.offset + pad + 4 + 4 * index)[0]
        if self._class(oid) != "oCDtDamageDebuffSettings":
            raise EntityEditError(f"{owner}.{list_field}[{index}] is a {self._class(oid)}, "
                                  "not a damage debuff")
        p = self.objects[oid]
        vp = _B + struct.pack("<I", self._class_index("oCEntityCpntValuePicker"))
        un = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
        a = p.find(vp)
        u = p.find(un, a) if a >= 0 else -1
        if a < 0 or u < 0:
            raise EntityEditError(f"{owner}.{list_field}[{index}] has no switch")
        if p[a + 8] != 0:                    # read from a part: make it a literal
            p[a + 8:u] = b"\x00"
            u = a + 9
        if struct.unpack_from("<I", p, u + 8)[0] != 2:
            raise EntityEditError(f"{owner}.{list_field}[{index}]'s switch is not a true/false")
        p[u + 16] = 0
        return oid

    def set_override(self, comp: str, guid: bytes, label: str) -> None:
        """Make ``comp`` the override of an ancestor's component (``guid``, its
        ``[Kind] Scope\\Path`` label): a REPLACEMENT of that part, where a plain
        record would be a second one the engine builds next to it."""
        from . import entity_parts as P
        c = self.component(comp)
        p = self.objects[c.index - 1]
        start, end = _override_span(p, comp)
        p[start:end] = P.link_bytes(P.Link(guid, label), P.PartWriter(self, "override").ci)

    def _set_spawn_entry_weakref(self, oid: int, entity: str) -> None:
        """Point ``oCEntitySelectorToSpawnEntrySettings`` sub-object ``oid``'s
        weak reference at ``entity`` (``""`` clears it)."""
        from . import entity_parts as P
        if self._class(oid) != "oCEntitySelectorToSpawnEntrySettings":
            raise EntityEditError(f"sub-object #{oid} is {self._class(oid)}, "
                                  "not oCEntitySelectorToSpawnEntrySettings")
        p = self.objects[oid]
        if "oCResourceWeakRef" not in [x.name for x in self.cf.classes]:
            raise EntityEditError(f"sub-object #{oid} has no oCResourceWeakRef")
        wr = _B + struct.pack("<I", self._class_index("oCResourceWeakRef"))
        a = p.find(wr)
        if a < 0:
            raise EntityEditError(f"sub-object #{oid} has no oCResourceWeakRef")
        b = cooked._find_section_end(bytes(p), a + len(_B))
        if b < 0:
            raise EntityEditError(f"sub-object #{oid} weak reference has no end mark")
        body = (P._lstr("EntitySettings") + P._lstr(entity)) if entity else bytes(8)
        p[a + 8:b] = body + _E

    def _set_spawn_entry_condition(self, oid: int, condition: str | None) -> None:
        """Point ``oCEntitySelectorToSpawnEntrySettings`` sub-object ``oid``'s
        condition picker at ``condition`` (or constant True when None)."""
        p = self.objects[oid]
        vp = _B + struct.pack("<I", self._class_index("oCEntityCpntValuePicker"))
        un = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
        a = p.find(vp)
        u = p.find(un, a) if a >= 0 else -1
        if a < 0 or u < 0 or struct.unpack_from("<I", p, u + 8)[0] != 2:
            raise EntityEditError(f"sub-object #{oid} has no boolean condition slot")
        if condition is None:
            p[a + 8:u] = b"\x00"
            u = a + 9
            p[u + 16] = 1
            return
        t = self.component(condition)
        acc = self.BOOL_ACCESSOR.get(t.cls)
        if acc is None:
            raise EntityEditError(f"{condition!r} is a {t.cls}; no known way to read it as on/off")
        p[a + 8:u] = b"\x01\x00" + self._picker(condition) + struct.pack("<I", acc)
        u = p.find(un, a)
        p[u + 16] = 0

    def spawn_entries(self, comp: str) -> list[str]:
        """The entity each entry of spawn selector ``comp`` spawns (``""``: none),
        in the order ``set_spawn_entry`` numbers them."""
        c = self.component(comp)
        f = next((x for x in EF.fields(c) if x.name == "entries"), None)
        if f is None:
            raise EntityEditError(f"{comp!r} has no entries list")
        pad, _tail = id_list_bounds(c, f)
        at = f.offset + pad
        (n,) = struct.unpack_from("<I", c.body, at)
        wr = _B + struct.pack("<I", self._class_index("oCResourceWeakRef"))
        out = []
        for oid in struct.unpack_from(f"<{n}I", c.body, at + 4):
            p = bytes(self.objects[oid])
            a = p.find(wr)
            if a < 0:
                raise EntityEditError(f"sub-object #{oid} has no oCResourceWeakRef")
            a += len(wr)
            a += 4 + struct.unpack_from("<I", p, a)[0]              # its resource type
            (size,) = struct.unpack_from("<I", p, a)
            out.append(p[a + 4:a + 4 + size].decode("latin-1"))
        return out

    def set_spawn_entry(self, comp: str, index: int, entity: str, *,
                        condition: str | None = None) -> int:
        """Set entry ``index`` of ``oCEntitySelectorToSpawnEntityCpntSettings``
        ``comp`` to spawn ``entity`` (and optionally read ``condition``)."""
        c = self.component(comp)
        if c.cls != "oCEntitySelectorToSpawnEntityCpntSettings":
            raise EntityEditError(f"{comp!r} is a {c.cls}, not a spawn selector")
        f = next((x for x in EF.fields(c) if x.name == "entries"), None)
        if f is None:
            raise EntityEditError(f"{comp!r} has no entries list")
        pad, tail = id_list_bounds(c, f)
        n = struct.unpack_from("<I", c.body, f.offset + pad)[0]
        if f.size != pad + 4 + 4 * n + tail or not 0 <= index < n:
            raise EntityEditError(f"{comp}.entries has entries 0..{n - 1}")
        oid = struct.unpack_from("<I", c.body, f.offset + pad + 4 + 4 * index)[0]
        self._set_spawn_entry_weakref(oid, entity)
        if condition is not None:
            self._set_spawn_entry_condition(oid, condition)
        return oid

    def add_spawn_entry(self, comp: str, entity: str, *, condition: str | None = None,
                        prepend: bool = False) -> int:
        """Add an entry to ``oCEntitySelectorToSpawnEntityCpntSettings`` ``comp``
        spawning ``entity`` when ``condition`` holds (or always when None)."""
        c = self.component(comp)
        if c.cls != "oCEntitySelectorToSpawnEntityCpntSettings":
            raise EntityEditError(f"{comp!r} is a {c.cls}, not a spawn selector")
        f = next((x for x in EF.fields(c) if x.name == "entries"), None)
        if f is None:
            raise EntityEditError(f"{comp!r} has no entries list")
        pad, tail = id_list_bounds(c, f)
        n = struct.unpack_from("<I", c.body, f.offset + pad)[0]
        if f.size != pad + 4 + 4 * n + tail or n < 1:
            raise EntityEditError(f"{comp}.entries needs at least one donor entry to copy")
        donor_oid = struct.unpack_from("<I", c.body, f.offset + pad + 4)[0]
        new_id = self.add_subobject(comp, "entries", self, donor_oid, switch=condition)
        self._set_spawn_entry_weakref(new_id, entity)
        self._set_spawn_entry_condition(new_id, condition)
        if prepend:
            c2 = self.component(comp)
            f2 = next(x for x in EF.fields(c2) if x.name == "entries")
            pad2, _ = id_list_bounds(c2, f2)
            p = self.objects[c2.index - 1]
            at = len(p) - len(c2.body) + f2.offset + pad2 + 4
            ids = list(struct.unpack_from(f"<{n + 1}I", p, at))
            ids = [ids[-1], *ids[:-1]]
            struct.pack_into(f"<{n + 1}I", p, at, *ids)
        return new_id

    def _copy_subobject(self, donor: EntityFile, obj: int, refs: dict[bytes, str] | None,
                        switch: str | None) -> bytearray:
        if donor.subtree({obj}):
            raise EntityEditError(f"sub-object #{obj} owns sub-objects of its own; not copied")
        payload = bytes(donor.objects[obj])
        extend_class_table(self.cf, donor.cf, class_closure(payload, donor.cf))
        payload = bytearray(_remap_class_tags(payload, donor.cf, self.cf))
        head = _B + struct.pack("<I", self._class_index("oCEntityCpntPicker"))
        for old, target in (refs or {}).items():
            i = payload.find(head + old)
            if i < 0:
                raise EntityEditError(f"sub-object #{obj} does not reference the node to re-point")
            new = self._picker(target)
            while i >= 0:               # every read of it (an Fx setup reads its damage twice)
                end = i + 28 + struct.unpack_from("<I", payload, i + 24)[0] + 4
                payload[i:end] = new
                i = payload.find(head + old, i + len(new))
        if switch is not None:
            t = self.component(switch)
            acc = self.BOOL_ACCESSOR.get(t.cls)
            if acc is None:
                raise EntityEditError(f"{switch!r} is a {t.cls}; no known way to read it as on/off")
            vp = _B + struct.pack("<I", self._class_index("oCEntityCpntValuePicker"))
            union = _B + struct.pack("<I", self._class_index("oCEntityValueUnion"))
            a = payload.find(vp)
            u = payload.find(union, a)
            if a < 0 or u < 0:
                raise EntityEditError(f"sub-object #{obj} has no number slot to switch")
            payload[a + 8:u] = b"\x01\x00" + self._picker(switch) + struct.pack("<I", acc)
        return payload

    def retarget_external(self, comp: str, old: bytes, guid: bytes, label: str,
                          *, subobjects: bool = False, cross_kind: bool = False,
                          accessor: int | None = None) -> int:
        """Point every reference in ``comp`` to GUID ``old`` at a node of ANOTHER
        entity (``guid``, ``label`` = ``[Kind] Scope\\Group\\Name``) of the same
        kind, keeping the accessor after it: a get-value node reading its owner.
        With ``subobjects=True``, scan owned sub-objects too."""
        c = self.component(comp)
        obj = c.index - 1
        head = _B + struct.pack("<I", [x.name for x in self.cf.classes].index("oCEntityCpntPicker"))
        new = head + guid + _lstr(label) + _E
        objs = [obj, *sorted(self.subtree({obj}))] if subobjects else [obj]
        moved = 0
        for o in objs:
            p = self.objects[o]
            i = p.find(head + old)
            while i >= 0:
                n = struct.unpack_from("<I", p, i + 24)[0]
                end = i + 28 + n + 4
                got = _picker_path(bytes(p[i:end]))
                if not got and old == bytes(16):
                    # An UNSET picker (null GUID, no label), not a reference.
                    # Shipped data also links by label alone with a null GUID
                    # (Romeo's weapon -> its body mesh), so retargeting that
                    # link must leave the unset slots beside it alone.
                    i = p.find(head + old, end)
                    continue
                if not cross_kind and _label_kind(got) != _label_kind(label):
                    raise EntityEditError(
                        f"{c.name!r}: {got!r} is not the same kind of node as {label!r}")
                p[i:end] = new
                if accessor is not None and p[i + len(new) + 4 : i + len(new) + 8] == _B:
                    struct.pack_into("<I", p, i + len(new), accessor)
                moved += 1
                i = p.find(head + old, i + len(new))
        return moved

    def swap_refs(self, comp: str, old: bytes, target: str,
                  *, subobjects: bool = False, cross_kind: bool = False) -> int:
        """Point every reference in ``comp`` to GUID ``old`` at ``target``, a
        component of the SAME kind (unless ``cross_kind``), keeping what follows
        each reference. With ``subobjects=True``, scan owned sub-objects too.
        Returns how many it moved."""
        c = self.component(comp)
        obj = c.index - 1
        head = _B + struct.pack("<I", [x.name for x in self.cf.classes].index(
            "oCEntityCpntPicker"))
        new = self._picker(target)
        new_kind = _label_kind(_picker_path(new))
        objs = [obj, *sorted(self.subtree({obj}))] if subobjects else [obj]
        # The accessor after a value picker depends on the target's kind (see
        # `_repoint`): learn them BEFORE any swap, or a swapped picker's stale
        # accessor counts as the file's own evidence.
        acc = None
        moved = 0
        for o in objs:
            p = self.objects[o]
            i = p.find(head + old)
            while i >= 0:
                n = struct.unpack_from("<I", p, i + 24)[0]
                end = i + 28 + n + 4
                old_path = _picker_path(bytes(p[i:end]))
                if not cross_kind and _label_kind(old_path) != new_kind:
                    raise EntityEditError(f"{c.name!r}: {old_path!r} is not "
                                          f"the same kind of node as {target!r}")
                crossed = _label_kind(old_path) != new_kind
                if crossed and acc is None:
                    try:
                        acc = _Accessors(cooked.parse(self._emit()))
                    except (EntityAppendError, EntityEditError) as e:
                        raise EntityEditError(
                            f"cannot point {c.name!r} at {target!r}: {e}") from e
                old_picker = bytes(p[i:end])
                p[i:end] = new
                if crossed:
                    try:
                        p[:] = fix_accessor(bytes(p), i + len(new) - 4, old, new[8:24], acc,
                                            old_path, _picker_path(new))
                    except (EntityAppendError, EntityEditError) as e:
                        p[i:i + len(new)] = old_picker
                        raise EntityEditError(
                            f"cannot point {c.name!r} at {target!r}: {e}") from e
                moved += 1
                i = p.find(head + old, i + len(new))
        return moved

    def prepend_selector_entry(self, comp: str, target: str, condition: str) -> None:
        """Insert a conditional branch first on ``oCEntityCpntSelectorSettings``
        ``comp``: pick ``target`` while ``condition`` is true."""
        self.insert_selector_entry(comp, 0, target, condition)

    def insert_selector_entry(self, comp: str, index: int, target: str, condition: str, *,
                              source: EntityFile | None = None,
                              reactive: bool | None = None) -> None:
        """Insert a branch at a priority, optionally reading parts from a parent file."""
        c, f, at = self._field(comp, "bytes_1")
        if c.cls != "oCEntityCpntSelectorSettings" or f.size != 4:
            raise EntityEditError(f"{comp!r} is a {c.cls}, not a component selector")
        source = source or self
        cond = source.component(condition)
        acc = self.BOOL_ACCESSOR.get(cond.cls)
        if acc is None:
            raise EntityEditError(f"{condition!r} is a {cond.cls}; selector condition needs a "
                                  "state, value, or get-value")
        from .entity_parts import PartWriter
        ci = PartWriter(self, "").ci
        vp = (_B + struct.pack("<I", ci("oCEntityCpntValuePicker")) + b"\x01\x00"
              + self._picker(condition, source=source) + struct.pack("<I", acc)
              + _B + struct.pack("<III?", ci("oCEntityValueUnion"), 2, 0, False) + _E + _E)
        p = self.objects[c.index - 1]
        count = struct.unpack_from("<I", p, at + f.offset)[0]
        # An entry's last byte: 1 = picked again whenever a condition
        # changes; 0 = kept until its target signals (a clip playing out).
        # Shipped selectors are mostly one or the other (all 76 controller
        # selector entries 1, clip selectors mostly 0), so the new entry
        # follows its siblings. A 0 on a controller selector kept the button
        # on the first stance it picked (RW Mod Studio, 2026-12-08).
        mode = b"\x01"
        first = at + f.offset + 4
        if not 0 <= index <= count:
            raise EntityEditError(f"{comp!r} has {count} entries, cannot insert at {index}")
        if reactive is not None:
            mode = bytes([reactive])
        elif count:
            end = cooked._find_section_end(bytes(p), first + len(_B))
            mode = bytes(p[end - len(_E) - 1:end - len(_E)])
        entry = (_B + struct.pack("<I", ci("oCEntityCpntSelectorEntrySettings"))
                 + self._picker(target, source=source) + vp + mode + _E)
        pos = first
        for _ in range(index):
            pos = cooked._find_section_end(bytes(p), pos + len(_B))
        p[pos:pos] = entry
        struct.pack_into("<I", p, at + f.offset, count + 1)

    def add_ref(self, comp: str, field: str, target: str) -> None:
        c, f, at = self._field(comp, field)
        if f.kind != "ref[]":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a reference list")
        p = self.objects[c.index - 1]
        n = struct.unpack_from("<I", p, at + f.offset)[0]
        end = at + f.offset + f.size
        p[end:end] = self._picker(target)
        struct.pack_into("<I", p, at + f.offset, n + 1)

    def add_external_ref(self, comp: str, field: str, guid: bytes, label: str) -> None:
        """Append a reference to a component of ANOTHER entity (one this file
        inherits, e.g. ``Hero_Common``'s event senders) to the list ``field``:
        ``label`` is its full ``[Kind] Scope\\Group\\Name`` path."""
        c, f, at = self._field(comp, field)
        if f.kind != "ref[]":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a reference list")
        p = self.objects[c.index - 1]
        n = struct.unpack_from("<I", p, at + f.offset)[0]
        end = at + f.offset + f.size
        head = _B + struct.pack("<I", self._class_index("oCEntityCpntPicker"))
        p[end:end] = head + guid + _lstr(label) + _E
        struct.pack_into("<I", p, at + f.offset, n + 1)

    def set_external_ref(self, comp: str, field: str, guid: bytes, label: str) -> None:
        """Point a single ``ref`` field at a component of ANOTHER entity."""
        c, f, at = self._field(comp, field)
        a, b = self._picker_span(c, f)
        head = _B + struct.pack("<I", self._class_index("oCEntityCpntPicker"))
        self.objects[c.index - 1][at + a:at + b] = head + guid + _lstr(label) + _E

    def insert_ref(self, comp: str, field: str, index: int, target: str) -> None:
        """Put ``target`` into the reference list ``field`` at ``index`` (the
        lists run in order: a state's ``activates`` switches nodes on one after
        another, so a node must come before the ones that read it)."""
        c, f, at = self._field(comp, field)
        if f.kind != "ref[]":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a reference list")
        if not 0 <= index <= len(f.items):
            raise EntityEditError(f"{field!r} has {len(f.items)} items, no index {index}")
        if index == len(f.items):
            self.add_ref(comp, field, target)
            return
        p = self.objects[c.index - 1]
        pos = at + f.items[index].offset
        p[pos:pos] = self._picker(target)
        struct.pack_into("<I", p, at + f.offset, len(f.items) + 1)

    def add_format_slot(self, comp: str, target: str, *, percent: bool = True,
                        round: bool = False) -> int:
        """Append a value slot to the String Format ``comp``, reading ``target``.

        Returns the new slot's index: the ``{N}`` the card text uses for it.

        A String Format is ``value`` (the text key), a u32 slot count, then one
        ``oCStringFormatEntryPicker`` object per slot (RE 2026-10-05)::

            BEGIN oCStringFormatEntryPicker
              u32 0
              BEGIN oCEntityCpntValuePicker { flags, picker, accessor, union } END
              u32 number format     (FORMAT_MODES: 0 plain, 1 x100 as a
                                     percentage, 2 whole number, set by
                                     ``round``)
            END

        The new slot is WRITTEN in that layout (u32 0, a picker reading
        ``target``, a decimal fallback of 0), not copied from another slot: a
        rebuilt card has none, and the slot copied from another card could hold a
        plain number with no reference to re-point (Kintaro, 2026-10-23).
        ``percent`` sets the trailing format to 1 (else 0); ``round`` writes 2
        instead, which truncates (1.9 shows 1): no format rounds to nearest.
        """
        c = self.component(comp)
        if not c.cls.endswith("StringFormatValueSettings"):
            raise EntityEditError(f"{c.name!r} is a {c.cls}, not a String Format")
        slots, count_f = self._format_slots(c)
        if count_f is None:
            raise EntityEditError(f"{c.name!r}: cannot find its slot count")
        t = self.component(target)
        from . import entity_fields as EF
        is_int = any(
            (f.name in ("value", "operations") and f.text and f.text.startswith("int "))
            or (f.name == "entries" and any("  int " in it.text for it in f.items))
            for f in EF.fields(t))
        acc = (self.INT_ACCESSOR if is_int else self.F32_ACCESSOR).get(t.cls)
        if acc is None:
            raise EntityEditError(f"{c.name!r}: no known way for a card slot to read a {t.cls}")
        from .entity_parts import PartWriter
        ci = PartWriter(self, "").ci            # adds a class this file lacks
        entry = cooked.format_entry_index([x.name for x in self.cf.classes])
        if entry < 0:
            entry = ci(cooked.FORMAT_ENTRY_CLASSES[0])
        if is_int:
            union = _B + struct.pack("<IIIi", ci("oCEntityValueUnion"), 1, 0, 0) + _E
        else:
            union = _B + struct.pack("<IIIf", ci("oCEntityValueUnion"), 0, 0, 0.0) + _E
        picker = (_B + struct.pack("<I", ci("oCEntityCpntValuePicker")) + b"\x01\x00"
                  + self._picker(target) + struct.pack("<I", acc) + union + _E)
        slot = (_B + struct.pack("<II", entry, 1 if is_int else 0) + picker
                + struct.pack("<I", 2 if round else 1 if percent else 0) + _E)

        at = len(self.objects[c.index - 1]) - len(c.body)
        end = (slots[-1].offset + slots[-1].size) if slots else (count_f.offset + count_f.size)
        p = self.objects[c.index - 1]
        p[at + end:at + end] = slot
        struct.pack_into("<I", p, at + count_f.offset, len(slots) + 1)

        new_slots, _ = self._format_slots(self.component(comp))
        if len(new_slots) != len(slots) + 1:
            raise EntityEditError(f"{c.name!r}: the new slot did not parse back")
        if not is_int:
            self._slot_accessor(comp, target)
        return len(slots)

    def add_format_text_slot(self, comp: str, bank: str, key: str, *, row: int = -1) -> int:
        """Append a text slot to the String Format ``comp``: the localized text
        ``key`` of ``bank``, shown where the card text says the next ``{N}``.

        Returns the new slot's index. Shipped cards put the hero's name in this
        way (Hero_Beowulf "Skill String Desc Defense Dash": ``{0}`` is
        ``Hero_Name``, ``{1}`` a number). The slot is written in that layout:
        entry type 5, a picker holding text (flag ``00``, no link), the text
        (``Text``, bank, row, key), display mode 1. ``row`` -1 is the row an
        appended key takes until the build re-points it (``text_patches``)."""
        c = self.component(comp)
        if not c.cls.endswith("StringFormatValueSettings"):
            raise EntityEditError(f"{c.name!r} is a {c.cls}, not a String Format")
        slots, count_f = self._format_slots(c)
        if count_f is None:
            raise EntityEditError(f"{c.name!r}: cannot find its slot count")
        from .entity_parts import PartWriter
        ci = PartWriter(self, "").ci            # adds a class this file lacks
        entry = cooked.format_entry_index([x.name for x in self.cf.classes])
        if entry < 0:
            entry = ci(cooked.FORMAT_ENTRY_CLASSES[0])
        text = (struct.pack("<II", 0, 3) + _lstr("Text") + _lstr(bank)
                + struct.pack("<i", row) + _lstr(key))
        union = _B + struct.pack("<III", ci("oCEntityValueUnion"), 5, 0) + text + _E
        picker = _B + struct.pack("<I", ci("oCEntityCpntValuePicker")) + b"\x00" + union + _E
        slot = _B + struct.pack("<II", entry, 5) + picker + struct.pack("<I", 1) + _E

        at = len(self.objects[c.index - 1]) - len(c.body)
        end = (slots[-1].offset + slots[-1].size) if slots else (count_f.offset + count_f.size)
        p = self.objects[c.index - 1]
        p[at + end:at + end] = slot
        struct.pack_into("<I", p, at + count_f.offset, len(slots) + 1)
        new_slots, _ = self._format_slots(self.component(comp))
        if len(new_slots) != len(slots) + 1:
            raise EntityEditError(f"{c.name!r}: the new slot did not parse back")
        return len(slots)

    def _slot_accessor(self, comp: str, target: str) -> None:
        """Give the newest slot of ``comp`` the accessor CARD SLOTS use for
        ``target``'s kind.

        An accessor depends on who reads, not only on what is read: the game's
        card slots read a Value Selector with ``64 c9 d2 0f`` (236 of 236
        shipped slots), while a calculation reading the same selector uses
        ``11 78 ae 17``. ``set_ref`` learns accessors from the whole file, so a
        slot copied from one that read a calculation kept the calculation's
        accessor -- and the card showed 0 (a rebuilt Aladdin card, 2026-10-05).
        Learned here from this file's own slots; left alone when none reads
        that kind, rather than guessed."""
        from collections import Counter

        g = self.graph()
        cls_of_path = {x.path: x.cls for x in g.components}
        want_cls = next((x.cls for x in g.components if x.name == target), None)
        if want_cls is None:
            return

        def slot_tokens(c: EG.Component, f: EF.Field) -> list[EG.Token]:
            return EG.tokens(EG.Component(0, c.cls, "", "", b"", None,
                                          body=c.body[f.offset:f.offset + f.size],
                                          classes=c.classes))

        votes: Counter = Counter()
        for c in g.components:
            if not c.cls.endswith("StringFormatValueSettings"):
                continue
            for f in self._format_slots(c)[0]:
                toks = slot_tokens(c, f)
                for i, t in enumerate(toks[:-1]):
                    nxt = toks[i + 1]
                    if t.kind != "ref" or nxt.kind != "bytes" or nxt.size != 4:
                        continue
                    path = t.text.split("] ", 1)[-1].split("\\", 1)[-1]
                    if cls_of_path.get(path) == want_cls:
                        votes[c.body[f.offset + nxt.offset:f.offset + nxt.offset + 4]] += 1
        if not votes:
            return
        want = votes.most_common(1)[0][0]
        c = self.component(comp)
        f = self._format_slots(c)[0][-1]
        toks = slot_tokens(c, f)
        i = next(i for i, t in enumerate(toks) if t.kind == "ref")
        acc = toks[i + 1]
        if acc.kind != "bytes" or acc.size != 4:
            return
        at = len(self.objects[c.index - 1]) - len(c.body) + f.offset + acc.offset
        self.objects[c.index - 1][at:at + 4] = want

    def set_format_mode(self, comp: str, slot: str, mode: int) -> None:
        """Show String Format ``comp``'s slot ``slot`` (its field name, e.g.
        ``obj_4``) in number format ``mode``, an index into FORMAT_MODES:
        0 the plain number, 1 x100, 2 a truncated whole number. This is the slot's
        trailing display mode (see :meth:`add_format_slot`). A shield's card
        shows its value plain, so a copy turned into a 0.3 crit bonus read
        "+0%" until its slot was switched (2026-10-20)."""
        if mode not in range(len(FORMAT_MODES)):
            raise EntityEditError(f"display mode {mode!r} is not a number format "
                                  f"0..{len(FORMAT_MODES) - 1}")
        c = self.component(comp)
        if not c.cls.endswith("StringFormatValueSettings"):
            raise EntityEditError(f"{c.name!r} is a {c.cls}, not a String Format")
        slots, _ = self._format_slots(c)
        f = next((x for x in slots if x.name == slot), None)
        if f is None:
            raise EntityEditError(f"{c.name!r} has no value slot {slot!r}; have "
                                  f"{', '.join(x.name for x in slots) or 'none'}")
        body = c.body[f.offset:f.offset + f.size]
        if struct.unpack("<I", body[-8:-4])[0] > 15 or body[-4:] != _E:
            raise EntityEditError(f"{c.name!r}: unexpected slot layout; refusing to guess")
        at = len(self.objects[c.index - 1]) - len(c.body)
        struct.pack_into("<I", self.objects[c.index - 1], at + f.offset + f.size - 8,
                         int(mode))

    def clear_format_slots(self, comp: str) -> int:
        """Remove every value slot from the String Format ``comp``; returns how
        many there were. Text that still says ``{0}`` then shows nothing there,
        so the caller replaces the text too."""
        c = self.component(comp)
        if not c.cls.endswith("StringFormatValueSettings"):
            raise EntityEditError(f"{c.name!r} is a {c.cls}, not a String Format")
        slots, count_f = self._format_slots(c)
        if count_f is None:
            raise EntityEditError(f"{c.name!r}: cannot find its slot count")
        if not slots:
            return 0
        at = len(self.objects[c.index - 1]) - len(c.body)
        p = self.objects[c.index - 1]
        del p[at + slots[0].offset:at + slots[-1].offset + slots[-1].size]
        struct.pack_into("<I", p, at + count_f.offset, 0)
        return len(slots)

    def _format_slots(self, c: EG.Component) -> tuple[list[EF.Field], EF.Field | None]:
        """A String Format's slot fields and the u32 field holding their count."""
        ci = cooked.format_entry_index([k.name for k in self.cf.classes])
        tag = _B + struct.pack("<I", ci) if ci >= 0 else None
        fs = EF.fields(c)
        slots = [f for f in fs if tag and f.kind == "obj"
                 and c.body[f.offset:f.offset + len(tag)] == tag]
        count_f = None
        for f in fs:
            if f.kind == "bytes" and f.size == 4 and \
                    struct.unpack_from("<I", c.body, f.offset)[0] == len(slots):
                count_f = f
                if slots and f.offset + f.size == slots[0].offset:
                    break
        return slots, count_f

    def _class_index(self, name: str) -> int:
        for i, cls in enumerate(self.cf.classes):
            if cls.name == name:
                return i
        return -1

    def remove_ref(self, comp: str, field: str, index: int) -> None:
        c, f, at = self._field(comp, field)
        if f.kind != "ref[]":
            raise EntityEditError(f"{field!r} is a {f.kind}, not a reference list")
        if not 0 <= index < len(f.items):
            raise EntityEditError(f"{c.name}.{field}[{index}]: the list has "
                                  f"{len(f.items)} element(s)")
        e = f.items[index]
        p = self.objects[c.index - 1]
        del p[at + e.offset:at + e.offset + e.size]
        struct.pack_into("<I", p, at + f.offset, len(f.items) - 1)

    def _picker_span(self, c: EG.Component, f: EF.Field) -> tuple[int, int]:
        """``(start, end)`` in the body of the oCEntityCpntPicker ``f`` is or holds."""
        if f.kind == "ref":
            return f.offset, f.offset + f.size
        if f.kind == "value":
            sub = EG.Component(0, c.cls, "", "", b"", None,
                               body=c.body[f.offset:f.offset + f.size], classes=c.classes)
            r = next((t for t in EG.tokens(sub) if t.kind == "ref"), None)
            if r is None:
                raise EntityEditError(
                    f"{f.name!r} holds a literal, not a reference; a value field only "
                    "re-points a reference it already has")
            return f.offset + r.offset, f.offset + r.offset + r.size
        raise EntityEditError(f"{f.name!r} is a {f.kind}, not a reference")

    def _picker(self, target: str | None, *, source: EntityFile | None = None) -> bytes:
        names = [x.name for x in self.cf.classes]
        head = _B + struct.pack("<I", names.index("oCEntityCpntPicker"))
        if not target:
            return head + bytes(16) + _lstr("") + _E
        return (source or self)._picker_for(head, target)

    def _picker_for(self, head: bytes, target: str) -> bytes:
        """Resolve in this scope, keeping the destination file's picker class index."""
        try:
            t = self.component(target)
        except EntityEditError:
            # Not a part of this file: a part it already references by that
            # name (one of a parent entity's), reused exactly as written. Only
            # when the name is unambiguous; otherwise the typo it usually is.
            hits = {r.guid: r.path for c in self.graph().components for r in c.refs
                    if r.path == target or r.path.rsplit("\\", 1)[-1] == target}
            if len(hits) == 1:
                guid, path = next(iter(hits.items()))
                return head + guid + _lstr(path) + _E
            if hits:
                names = ", ".join(sorted(hits.values()))
                raise EntityEditError(f"{target!r} names {len(hits)} different parts this "
                                      f"file references: {names}") from None
            raise
        # A node with no group is named `Scope\Name` by every shipped reference
        # (Melusine's caster reads `...Power_Caster_Model\Owner Skill ...`), not
        # `Scope\\Name`, which is what its empty-group path would give.
        path = t.path if t.group else t.name
        # The engine registers an override part only under the GUID it
        # overrides (load sets the part's identity to the override GUID when
        # non-zero), so a link to the record's own GUID resolves to NULL with
        # no error: a scratch hero's physics found no Mesh Skeleton and never
        # simulated. Shipped files never link to an override record's own GUID.
        guid = t.override.guid if t.override is not None and any(t.override.guid) else t.guid
        return head + guid + _lstr(f"[{self._label(t.cls)}] {self._scope()}\\{path}") + _E

    def _label(self, cls: str) -> str:
        """The ``[Kind]`` label for ``cls``: from this file's own references
        when one names such a component, else learned from the corpus.

        Only a reference whose path names the component its GUID finds counts:
        some shipped paths are stale (Increase_Shield's ``[Timer] ...\\Shield
        Reload Timer`` carries the GUID of the State ``State Is In Cooldown``),
        and trusting those labelled a State target ``[Timer]``."""
        g = self.graph()
        idx = g.by_guid()
        for c in g.components:
            for r in c.refs:
                t = idx.get(r.guid)
                if t is not None and t.cls == cls and r.kind \
                        and r.path.endswith("\\" + t.name):
                    return r.kind
        return kind_label(cls)

    def _scope(self) -> str:
        """The scope this file's own references use (``Hero_Piper``)."""
        g = self.graph()
        mine = g.by_guid()
        for c in g.components:
            for r in c.refs:
                if r.guid in mine and r.scope:
                    return r.scope
        if self.name:
            return self.name
        raise EntityEditError("cannot tell this entity's scope; pass name=")

    def _splice(self, c: EG.Component, a: int, b: int, new: bytes) -> None:
        self.objects[c.index - 1][a:b] = new

    # ---- invariants --------------------------------------------------------

    def _check(self, raw: bytes) -> None:
        cf = cooked.parse(raw)
        validate_layout(cf)
        # `raw` is always this file as it is now: its parts are the per-part
        # cache's, not a second full parse of the bytes.
        g = self.graph()
        k = len(component_vector(cf.sections[-1].payload)[1])
        if len(g.components) != k:
            raise EntityEditError(f"{len(g.components)} components parse, vector has {k}")
        guids = [c.guid for c in g.components]
        if len(set(guids)) != len(guids):
            raise EntityEditError("two components share a GUID")
        n, _idx = _directory(cf)
        if n != len(self.objects):
            raise EntityEditError("object table and objects disagree")


# --------------------------------------------------------------------------


def _override_span(p: bytes | bytearray, name: str) -> tuple[int, int]:
    """``(start, end)`` of a component record's override link: the
    oCEntityCpntPicker right after its 4-byte header (BEGIN, class, GUID,
    lstr path, END)."""
    start, head = 4, len(_B) + 4 + 16
    end = start + head + 4 + struct.unpack_from("<I", p, start + head)[0] + len(_E)
    if bytes(p[start:start + len(_B)]) != _B or bytes(p[end - len(_E):end]) != _E:
        raise EntityEditError(f"{name!r}: its record has no override link where expected")
    return start, end


def _picker_path(picker: bytes) -> str:
    n = struct.unpack_from("<I", picker, 24)[0]
    return picker[28:28 + n].decode("latin-1")


def _mint(seed: str, guid: bytes) -> bytes:
    return uuid.uuid5(_NS, f"{seed}:{guid.hex()}").bytes


def _hex_bytes(field: str, size: int, value: str) -> bytes:
    """The ``size`` bytes of ``field`` written as a hex string."""
    try:
        raw = bytes.fromhex(value.replace(" ", ""))
    except ValueError:
        raise EntityEditError(f"{field!r}: {value!r} is not hex bytes") from None
    if len(raw) != size:
        raise EntityEditError(f"{field!r} is {size} byte(s), got {len(raw)}")
    return raw


def _as(kind: str, value):
    return {"bool": bool, "u32": int, "f32": float}[kind](value)


# ponytail: keyed on content, not object index: a hero build scans ~176k
# objects of which ~21k (11 MB) are distinct, across clones and index shifts.
@lru_cache(maxsize=1 << 15)
def _raw_spans(p: bytes, special: frozenset[int],
               node_cls: int | None = None) -> tuple[tuple[int, int], ...]:
    """Spans of ``p`` outside markers, lstrings, pickers, value unions and
    operator ids — where a poly-pointer id can sit."""
    spans: list[tuple[int, int]] = []
    i = start = 0
    n = len(p)
    while i < n:
        mark = p[i:i + 4]
        if mark in (_B, _E):
            if i > start:
                spans.append((start, i))
            if mark == _B and i + 8 <= n and struct.unpack_from("<I", p, i + 4)[0] in special:
                j = p.find(_E, i + 8)
                i = j + 4 if j >= 0 else n
            elif mark == _B and node_cls is not None and i + 12 <= n \
                    and struct.unpack_from("<I", p, i + 4)[0] == node_cls:
                i += 12
            else:
                i += 8 if mark == _B else 4
            start = i
            continue
        if i + 4 <= n:
            m = struct.unpack_from("<I", p, i)[0]
            s = p[i + 4:i + 4 + m]
            if 2 <= m <= 512 and len(s) == m and all(32 <= x < 127 for x in s):
                if i > start:
                    spans.append((start, i))
                i += 4 + m
                start = i
                continue
        i += 1
    if start < n:
        spans.append((start, n))
    return tuple(spans)


def _rewrite_ref_paths(p: bytes, cf: cooked.CookedFile, paths: dict[str, str],
                       new_guids: set[bytes], scope: str | None = None) -> bytes:
    """Rename the ``Group\\Name`` tail of every picker that targets a copy, and
    its ``scope`` (the entity's name) too when one is given."""
    names = [x.name for x in cf.classes]
    if "oCEntityCpntPicker" not in names:
        return p
    out, last = bytearray(), 0
    for off, ref in EG._pickers(p, names.index("oCEntityCpntPicker")):
        if ref.guid not in new_guids:
            continue
        m = EG._PATH.match(ref.path)
        # A part with no group has the path `\Name`, but references name it
        # `Scope\Name` (see _picker): without the second lookup a copy's link
        # to an ungrouped copy kept the donor's label.
        rest = m and next((k for k in (m["rest"], "\\" + m["rest"]) if k in paths), None)
        if not rest:
            continue
        new = f"[{m['kind']}] {scope or m['scope']}\\{paths[rest].lstrip(chr(92))}"
        s = off + 8 + 16                              # BEGIN, class, GUID
        n = struct.unpack_from("<I", p, s)[0]
        out += p[last:s] + _lstr(new)
        last = s + 4 + n
    return bytes(out + p[last:])


def _header_at(p: bytes) -> tuple[int, int, int]:
    """Where record ``p``'s header name starts, where its u32 flags sit (right
    after the name, before the group) and where its body starts."""
    pk = EG._pickers(p, struct.unpack_from("<I", p, 8)[0])
    first = pk[0][1] if pk and pk[0][0] == 4 else None
    if first is None:
        raise EntityEditError("record has no header picker")
    at = 4 + 8 + 16 + 4 + len(first.path.encode("latin-1")) + 4 + 16
    head = EG._header_strings(p, at)
    if head is None:
        raise EntityEditError("record header does not parse")
    return at, at + 4 + struct.unpack_from("<I", p, at)[0], head[2]


def _rewrite_header(p: bytes, name: str, group: str) -> bytes:
    """``p`` with the record header's name and group replaced."""
    at, flags_at, body = _header_at(p)
    return (p[:at] + _lstr(name) + p[flags_at:flags_at + 4] + _lstr(group) + p[body:])


@cache
def id_list_pad(cls: str, field: str) -> int:
    """Bytes before the ``u32 count`` of id list ``field``: a Gpn traverser's
    ``bytes_3`` starts with its GPN layer (u32: 0 Default, 0x0F9E2000 Detection,
    0x1724391E Detection Heroes, 0x0FF91FC7 Power Up, 0x15B5BE15 Interaction,
    0x1AFFBE54 Proximity) ahead of the list (the PR #149 kit edits)."""
    return 4 if cls == "oCEntityCpntGpnTraverserSettings" and field == "bytes_3" else 0


def id_list_bounds(c: EG.Component, f: EF.Field) -> tuple[int, int]:
    """``(pad, tail)`` around ``u32 count + count * u32`` in id-list field ``f``:
    collector selectors wrap ids in ``BEGIN oCEntityCollectorSelectorSettings ... END``."""
    if f.kind == "obj" and f.size >= 16 and c.body[f.offset:f.offset + 4] == _B \
            and c.body[f.offset + f.size - 4:f.offset + f.size] == _E:
        ci = struct.unpack_from("<I", c.body, f.offset + 4)[0]
        if ci < len(c.classes) and c.classes[ci] == "oCEntityCollectorSelectorSettings":
            return 8, 4
    return id_list_pad(c.cls, f.name), 0


@cache
def kind_label(cls: str) -> str:
    """The ``[Kind]`` label references to a ``cls`` component carry: the most
    common among the first references to one found in the corpus. Stops early
    (a whole-corpus vote per run cost ~10 s of every `rsmm apply`), and is
    cached per class: vanilla bytes never change within a run, and one hero
    build asks ~300 times for a handful of classes (~55 s uncached). The cache
    is also kept on disk, so a fresh process (each `rsmm apply`, each xdist
    worker) skips the sweep: a cold hero build spent ~24 s here (2026-12-10)."""
    import sys

    from . import corpus, corpus_cache
    from . import entity_strings as ES
    label = corpus_cache.load_or_build(
        f"kind_label.{cls}", corpus.root(), lambda: _kind_label_vote(cls),
        code=(sys.modules[__name__], EG, cooked, ES, corpus))
    if label is None:
        raise EntityEditError(f"no reference in the game names a {cls}; cannot label one")
    return label


def _kind_label_vote(cls: str) -> str | None:
    """:func:`kind_label`'s vote, uncached; None when nothing names a ``cls``."""
    from . import corpus
    votes: dict[str, int] = defaultdict(int)
    for rel in corpus.rels("EntitySettings/", ".EntitySettingsResource.gen"):
        raw = corpus.read(rel)
        if raw is None or cls.encode() not in raw:
            continue
        g = EG.parse(raw)
        idx = g.by_guid()
        for c in g.components:
            for r in c.refs:
                t = idx.get(r.guid)
                if t is not None and t.cls == cls and r.kind:
                    votes[r.kind] += 1
        if sum(votes.values()) >= 20:
            break
    return max(votes, key=votes.get) if votes else None

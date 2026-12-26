"""Static checks on an edited entity file, run before it is applied.

The shipped game is not a clean baseline. Across its 4700 entity files, 183
references resolve to no component anywhere and ~8000 bind into an entity that
is neither the file itself nor one of its ancestors (a camp reading
``NPC_Common``'s leash distance, a hero reading its own spawned rats). The
engine lives with all of that. So a check that flagged every such reference
would flag the game itself, and a check that flagged none would pass exactly
the mistakes an editor makes.

The checks therefore judge the EDIT: they compare the edited bytes with the
file they started from, and only what the edit introduced is held to the
rules. Everything here is static; it proves a file is well-formed and wired to
things that exist, not that the ability plays the way its author meant.

Errors (``Issue.error``) block an apply:

* structure: object table, component vector, class indexes, unique GUIDs;
* a sub-object the edit left without an owner, or with two;
* a new reference to a component that exists nowhere;
* a new reference into an entity this one does not inherit, when that entity
  is one other entities inherit from. That is how a component copied from
  Juliet keeps links into ``Hero_Romeo_Juliet_Common``, which Piper does not
  carry: the links bind to nothing and the copy does nothing;
* a resource the edit introduced that the entity's preload cache does not
  list. A resource the cache never listed resolves to null, and the engine's
  teardown destroys it unchecked (see rsc_cache).

Warnings are reported and do not block:

* a new reference into a standalone entity (a pet, a projectile, a zone):
  shipped heroes do this, and it binds only while that entity exists.
"""

from __future__ import annotations

import struct
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from . import cooked, rsc_cache
from . import entity_graph as EG
from . import entity_strings as ES
from .entity_graph_edit import EntityEditError, EntityFile

#: entity reference (``Heroes\\Hero_Piper\\Hero_Piper_FX.entity.ot``) -> bytes
Reader = Callable[[str], bytes | None]


@dataclass
class Issue:
    error: bool
    where: str          # component, or "" for the file
    message: str

    def __str__(self) -> str:
        tag = "error" if self.error else "warning"
        return f"[{tag}] {self.where + ': ' if self.where else ''}{self.message}"


def entity_rel(ref: str) -> str:
    """Corpus path of an entity reference."""
    return "EntitySettings/" + ref.replace("\\", "/") + ".EntitySettingsResource.gen"


def _corpus_reader(ref: str) -> bytes | None:
    from . import corpus
    return corpus.read(entity_rel(ref))


def check(edited: bytes, original: bytes | None, *, name: str = "",
          read: Reader | None = None, cache_text: bytes | None = None,
          cache_ref: str | None = None,
          aliases: dict[bytes, str] | None = None) -> list[Issue]:
    """Issues the edit from ``original`` to ``edited`` introduced.

    ``read`` resolves an entity reference to bytes (default: the shipped
    corpus); pass one that also knows a mod's own entities. ``cache_text`` is
    the entity's preload cache; when omitted it is read beside ``cache_ref``
    (the entity's own reference) from the corpus, and when there is none the
    resource check is skipped. ``aliases`` maps an alias GUID to the entity it
    names (ApplicationSettings.ot's AliasDesc table, plus a mod's own): an
    entity written from scratch inherits Hero_Common through an AliasPicker,
    not a parent path, and has no original whose links vouch for it."""
    read = read or _corpus_reader
    issues: list[Issue] = []
    try:
        ef = EntityFile(edited, name)
        ef.to_bytes()
    except (ValueError, EntityEditError) as e:
        return [Issue(True, "", f"file does not hold together: {e}")]
    issues += _class_tags(ef)
    g = ef.graph()
    before = EG.parse(original) if original else EG.EntityGraph(name, [])
    before_ef = EntityFile(original, name) if original else None
    issues += _ownership(ef, before_ef)
    issues += _references(ef, g, before, before_ef, read, aliases or {})
    issues += _resources(edited, original, read, cache_text, cache_ref)
    return issues


# ---- structure --------------------------------------------------------------

def _class_tags(ef: EntityFile) -> list[Issue]:
    n = len(ef.cf.classes)
    bad = []
    for i, p in enumerate([*ef.objects, ef.trailer]):
        at = p.find(cooked.MARK_BEGIN)
        while at >= 0:
            if at + 8 <= len(p) and struct.unpack_from("<I", p, at + 4)[0] >= n:
                bad.append(i)
                break
            at = p.find(cooked.MARK_BEGIN, at + 1)
    return [Issue(True, "", f"object #{i} names a class outside the class table")
            for i in bad]


#: The one class a lent button leaves an inert copy of (see _ownership).
_COMBO_STEP = "oCDtAttackComboStepSettings"


@cache
def _shipped_pairs() -> frozenset[tuple[str, str]]:
    """(owner class, sub-object class) for every sub-object a shipped hero file
    owns unambiguously: which classes the engine ever lets own which. One file
    may hold no second example to judge by (a scratch hero's single spawn
    entry), and its id may be a common number (#768 = 0x300 read as data in 50
    places). ~2 s over the 333 hero files; empty without a corpus (then
    nothing changes: the check stays closed)."""
    from . import corpus
    pairs: set[tuple[str, str]] = set()
    try:
        rels = [r for r in corpus.rels("EntitySettings/Heroes/")
                if r.endswith(".entity.ot.EntitySettingsResource.gen")]
    except OSError:
        return frozenset()
    for rel in rels:
        raw = corpus.read(rel)
        if not raw:
            continue
        try:
            ef = EntityFile(raw, rel)
            owned, _ = ef.pointers()
        except (EntityEditError, ValueError, IndexError, struct.error):
            continue
        pairs |= {(ef._owner_class(p.owner), ef._class(x)) for x, p in owned.items()}
    return frozenset(pairs)


def _ownership(ef: EntityFile, before: EntityFile | None) -> list[Issue]:
    owned, ambiguous = ef.pointers()
    was = set(before.pointers()[1]) if before else set()
    out = []
    owned_bytes = None
    for x, cands in ambiguous.items():
        if x in was:
            continue
        what = f"sub-object #{x} ({ef._class(x)})"
        if cands:
            # Only an owner of a class the shipped game lets own this class
            # can be the owner; the rest spell its id as data.
            pairs = _shipped_pairs()
            fit = [p for p in cands if (ef._owner_class(p.owner), ef._class(x)) in pairs]
            if len(fit) > 1:
                # One owner per sub-object: the same number in the SAME field
                # of several objects of a class is that field's value, not a
                # pointer (8 cine blocs hold #768 = 0x300 at +12; the 9th owns
                # it at +150).
                field = Counter((ef._owner_class(p.owner), p.offset) for p in fit)
                fit = [p for p in fit if field[(ef._owner_class(p.owner), p.offset)] == 1]
            if len(fit) == 1:
                continue
            if pairs and not fit:
                cands = []          # every candidate is data: owned by nothing
        if not cands:
            if owned_bytes is None:
                owned_bytes = {bytes(ef.objects[o]) for o in owned if o < len(ef.objects)}
            if ef._class(x) == _COMBO_STEP and bytes(ef.objects[x]) in owned_bytes:
                # An exact copy of an owned combo step: the inert placeholder a
                # lent button leaves when a combo step is dropped (ids cannot
                # shift; ability_template._drop_empty_combo_steps). Never
                # instantiated, so not an error -- a real orphan is new
                # content missing from the vector, not a copy of a live object.
                out.append(Issue(False, "", f"{what} is owned by nothing "
                                            "(a copy of an owned object, left inert)"))
                continue
            out.append(Issue(True, "", f"{what} is owned by nothing"))
        else:
            out.append(Issue(True, "", f"{what} has {len(cands)} possible owners"))
    return out


# ---- references ---------------------------------------------------------------

#: A link with no target: the shipped files leave thousands (a picker kept
#: for its label, a voice part's override of nothing); the engine skips them.
_UNBOUND = bytes(16)


def _alias_parents(data: bytes, aliases: dict[bytes, str]) -> list[str]:
    """The entities ``data`` inherits through an AliasPicker (an FX or skin file)."""
    if not aliases:
        return []
    from .hero_cook import _alias_guid_of
    try:
        g = _alias_guid_of(data)
    except ValueError:
        return []
    return [aliases[g]] if g in aliases else []


def _ancestors(data: bytes, read: Reader,
               aliases: dict[bytes, str] | None = None) -> dict[bytes, str]:
    """GUID -> entity stem, for every component this entity inherits, through
    parent paths and (given ``aliases``) alias parents."""
    from .entity_components import parents
    aliases = aliases or {}
    out: dict[bytes, str] = {}
    seen: set[str] = set()
    todo = list(parents(data)) + _alias_parents(data, aliases)
    while todo:
        ref = todo.pop()
        if ref in seen:
            continue
        seen.add(ref)
        raw = read(ref)
        if raw is None:
            continue
        stem = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        for c in EG.parse(raw).components:
            out.setdefault(c.guid, stem)
        todo += parents(raw) + _alias_parents(raw, aliases)
    return out


# Only math/selector/tester sub-objects; FMod/FX/GPN/debuff donors carry harmless unused pickers.
_SUBOBJECT_REF_CLASSES = frozenset({
    "oCEntityCpntValueOperationsSettings",
    "oCEntityCpntValueSelectorSettings",
    "oCEntityCpntTesterSettings",
    "oCEntitySelectorToSpawnEntityCpntSettings",
})


def _subobject_refs(ef: EntityFile, comps: list[EG.Component]) -> dict[bytes, list[EG.Ref]]:
    """Every ``oCEntityCpntPicker`` reference held inside owned sub-objects of
    math, selector, and tester ``comps``, keyed by component GUID."""
    picker = next((i for i, x in enumerate(ef.cf.classes) if x.name == "oCEntityCpntPicker"), None)
    if picker is None:
        return {}
    head = cooked.MARK_BEGIN + struct.pack("<I", picker)
    children, _ = ef._subtree_index()
    out: dict[bytes, list[EG.Ref]] = {}
    for c in comps:
        if c.cls not in _SUBOBJECT_REF_CLASSES:
            continue
        root = c.index - 1
        todo = list(children.get(root, ()))
        seen = {root}
        refs: list[EG.Ref] = []
        while todo:
            obj = todo.pop()
            if obj in seen:
                continue
            seen.add(obj)
            todo.extend(children.get(obj, ()))
            p = bytes(ef.objects[obj])
            i = p.find(head)
            while i >= 0 and i + 28 <= len(p):
                n = struct.unpack_from("<I", p, i + 24)[0]
                if i + 28 + n + 4 > len(p):
                    break
                guid = p[i + 8:i + 24]
                if guid != _UNBOUND:
                    refs.append(EG.Ref(guid, p[i + 28:i + 28 + n].decode("latin-1")))
                i = p.find(head, i + 28 + n + 4)
        if refs:
            out[c.guid] = refs
    return out


def _references(ef: EntityFile, g: EG.EntityGraph, before: EG.EntityGraph,
                before_ef: EntityFile | None, read: Reader,
                aliases: dict[bytes, str]) -> list[Issue]:
    old = {(c.guid, r.guid) for c in before.components for r in c.refs}
    old |= {(c.guid, c.override.guid) for c in before.components if c.override}
    if before_ef is not None:
        for guid, sub_refs in _subobject_refs(before_ef, before.components).items():
            old |= {(guid, r.guid) for r in sub_refs}
    sub_by_guid = _subobject_refs(ef, g.components)
    own = g.by_guid()
    # The engine knows an override record only by the GUID it overrides, so a
    # link to the record's own GUID binds to nothing (0 such links shipped).
    shadowed = {x.guid: x for x in g.components if x.override and any(x.override.guid)}
    inherited: dict[bytes, str] | None = None
    reached: set[str] | None = None
    templates: dict[str | None, set[bytes]] = {}
    out = []
    for c in g.components:
        links = list(c.refs) + ([c.override] if c.override else [])
        if c.cls == "oCEntityCpntGetValueSettings":
            # Reads its value ON its source entity (an item's "hero health" reads
            # the hero's Character_Common value), so the link binds there.
            links = [c.override] if c.override else []
        elif c.guid in sub_by_guid:
            links.extend(sub_by_guid[c.guid])
        spawned: set[bytes] = set()
        if c.cls == "oCEntityCpntSpawnerValueSettings":
            # Sets a number ON the entity it spawns (Kintaro's bear sets its
            # AOE's radius this way), so its target binds in that template or
            # what the template inherits, not in this file.
            tmpl = next((x for x in c.literals if x.endswith(".entity.ot")), None)
            if tmpl not in templates:          # a kit has dozens, on a few templates
                raw = read(tmpl) if tmpl else None
                templates[tmpl] = (set(_ancestors(raw, read, aliases))
                                   | {x.guid for x in EG.parse(raw).components}) if raw else set()
            spawned = templates[tmpl]
        for r in links:
            if r.guid == _UNBOUND:
                continue        # an empty link, as the game leaves 2481 of them
            if r.guid in shadowed and (c.guid, r.guid) not in old:
                out.append(Issue(True, c.name,
                    f"links to {r.path} by its own GUID, but it overrides an inherited "
                    f"part and the engine registers it only under that part's GUID: "
                    f"the link binds to nothing. Link to "
                    f"{shadowed[r.guid].override.guid.hex()} instead"))
                continue
            if (c.guid, r.guid) in old or r.guid in own or r.guid in spawned:
                continue
            if inherited is None:
                inherited = _ancestors(ef.to_bytes(), read, aliases)
                # Entities the original already binds into are available to it,
                # whatever the mechanism: a hero reaches Hero_Common and
                # Character_Common without naming them as parents.
                reached = {h for c0 in before.components for r0 in c0.refs
                           for h in _guid_index().get(r0.guid, ())}
            if r.guid in inherited:
                continue
            homes = _guid_index().get(r.guid, frozenset())
            if homes & reached:
                continue
            home = _entity_of(r)
            if home is None:
                out.append(Issue(True, c.name, f"links to {r.path}, which exists nowhere"))
            elif home in _inherited_entities():
                out.append(Issue(True, c.name,
                    f"links to {r.path} in {home}, which other entities inherit but this "
                    f"one does not: the link binds to nothing. Copy those components too, "
                    f"or re-point the link"))
            else:
                out.append(Issue(False, c.name,
                    f"links into {home} ({r.path}); that binds only while {home} exists"))
    return out


def _entity_of(r: EG.Ref) -> str | None:
    """The shipped entity holding the component ``r`` targets: preferably the
    one its path's scope names, else any."""
    homes = _guid_index().get(r.guid)
    if not homes:
        return None
    return r.scope if r.scope in homes else sorted(homes)[0]


@cache
def _guid_index() -> dict[bytes, frozenset[str]]:
    """Component GUID -> stems of the shipped entities that hold it. Built from
    every entity in the game (~10 s), so it is kept on disk under a key of
    those files' names, sizes and times: once per game build, not per apply."""
    import hashlib
    import os
    import pickle

    from . import corpus
    rels = [r for r in corpus.rels("EntitySettings/") if r.endswith(".EntitySettingsResource.gen")]
    h = hashlib.blake2b(digest_size=16)
    h.update(corpus.source().encode())
    for rel in rels:
        f = corpus.mirror_path(rel) or corpus.install_path(rel)
        try:
            st = f.stat() if f else None
        except OSError:
            st = None
        h.update(f"{rel}|{st.st_size if st else -1}|{int(st.st_mtime) if st else 0}\n".encode())
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rsmm"
    path = base / f"guid_index-{h.hexdigest()}.pickle"
    try:
        return pickle.loads(path.read_bytes())
    except (OSError, pickle.UnpicklingError, EOFError, ValueError):
        pass
    idx: dict[bytes, set[str]] = {}
    for rel in rels:
        stem = rel.rsplit("/", 1)[-1].removesuffix(".entity.ot.EntitySettingsResource.gen")
        for c in EG.parse(corpus.read(rel)).components:
            idx.setdefault(c.guid, set()).add(stem)
    out = {k: frozenset(v) for k, v in idx.items()}
    try:
        base.mkdir(parents=True, exist_ok=True)
        for old in base.glob("guid_index-*.pickle"):
            old.unlink(missing_ok=True)     # one game build kept
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL))
        tmp.replace(path)
    except OSError:
        pass                                # a cache, never required
    return out


@cache
def _inherited_entities() -> frozenset[str]:
    """Stems of every shipped entity some other entity names as a parent."""
    from . import corpus
    from .entity_components import parents
    out: set[str] = set()
    for rel in corpus.rels("EntitySettings/"):
        if rel.endswith(".EntitySettingsResource.gen"):
            for ref in parents(corpus.read(rel)):
                out.add(ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot"))
    return frozenset(out)


# ---- resources ------------------------------------------------------------------

def resource_paths(data: bytes) -> set[str]:
    """Resource paths the file names through a weak reference (the
    ``oCResourceWeakRef`` pair: archive, path)."""
    cf = cooked.parse(data)
    names = [c.name for c in cf.classes]
    if "oCResourceWeakRef" not in names:
        return set()
    tag = cooked.MARK_BEGIN + struct.pack("<I", names.index("oCResourceWeakRef"))
    out: set[str] = set()
    for sec in cf.sections:
        p = sec.payload
        i = p.find(tag)
        while i >= 0:
            strs = [s for _o, s in ES._scan_payload(p[i + 8:p.find(cooked.MARK_END, i)])]
            if len(strs) >= 2 and strs[1]:
                out.add(strs[1])
            i = p.find(tag, i + 1)
    return out


def _resources(edited: bytes, original: bytes | None, read: Reader,
               cache_text: bytes | None, cache_ref: str | None) -> list[Issue]:
    new = resource_paths(edited) - (resource_paths(original) if original else set())
    if not new:
        return []
    if cache_text is not None:
        caches = {"the given cache": _lines(cache_text)}
    elif cache_ref:
        # The caches that preload this entity must preload what it now names:
        # a hero's are its herodef's and the versiondef's, not its own.
        caches = {k: v for k, v in _cache_index().items() if cache_ref in v}
    else:
        caches = {}
    if not caches:
        return [Issue(False, "", f"{len(new)} new resource(s) and no preload cache to "
                                 f"check them against: {', '.join(sorted(new)[:5])}")]
    return [Issue(True, "", f"{p} is not in {where} (it would load as null)")
            for where, listed in sorted(caches.items()) for p in sorted(new - listed)]


def _lines(text: bytes) -> set[str]:
    return {ln.split("|")[1] for ln in rsc_cache.parse(text) if ln.count("|") == 2}


@cache
def _cache_index() -> dict[str, frozenset[str]]:
    """Every shipped preload cache -> the resource paths it lists."""
    from . import corpus
    out = {}
    # Caches are read by name, never listed (they are absent from asset_map,
    # so a player's install cannot enumerate them): derive each candidate from
    # the definition or entity it belongs to.
    for rel in corpus.rels("Definitions/") + corpus.rels("EntitySettings/"):
        try:
            path = rsc_cache.cache_path_for(rel)
        except rsc_cache.CacheError:
            continue
        raw = corpus.read(path)
        if raw is not None:
            out[path] = frozenset(_lines(raw))
    return out


def errors(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.error]

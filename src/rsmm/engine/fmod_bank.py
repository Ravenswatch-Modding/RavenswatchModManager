"""Read and rebuild the game's FMOD sound banks (``Audio/<Name>.bank``).

Ported from RW Mod Studio's ``core/fmod.py`` by segamanov (used with the
author's permission); the format facts below were measured there against the
game's banks (FMOD Studio 2.02, bank format 142).

* A bank is RIFF ``FEV ``: a ``LIST PROJ`` (events, timelines, instruments,
  waveforms, ``SNDH`` = where each sound table sits) followed by one ``SND ``
  chunk per sound table, each holding an FSB5.
* ``Master.strings.bank`` maps every GUID to its ``event:/…`` path.
* FSB5 sounds are Vorbis with the three Vorbis headers stripped. FMOD keeps
  only the CRC32 of the setup header and looks the header up in a table
  inside ``fmod.dll``; an ``.ogg`` can go into a bank only if its setup
  header is one of the 161 in that table (libvorbis at 32 / 44.1 / 48 kHz,
  mono or stereo, quality 0–10 fit; 24 kHz and below never do).

What this module does: resolve an event path to the waveforms it plays
(nested events and playlists included), turn a bank sound into a plain
``.ogg`` (no re-encode), turn an ``.ogg`` into an FSB5 sound, and splice
replacement sounds into a bank. Banks and ``fmod.dll`` are only read.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from . import cipher, corpus

FSB_ALIGN = 32
CODEC_VORBIS = 15
CHUNK_CHANNELS, CHUNK_FREQUENCY, CHUNK_VORBIS, CHUNK_PEAK = 1, 2, 11, 13
FREQ = {0: 4000, 1: 8000, 2: 11000, 3: 11025, 4: 16000, 5: 22050, 6: 24000, 7: 32000,
        8: 44100, 9: 48000, 10: 96000}
FREQ_CODE = {v: k for k, v in FREQ.items()}
CHANNELS = {0: 1, 1: 2, 2: 6, 3: 8}
CHANNELS_CODE = {v: k for k, v in CHANNELS.items()}
#: CMDB kind 4 = "start an event" (hero preview banks route sounds through it).
CMD_START = 4
SUPPORTED_HINT = ("encode with libvorbis at 32000 / 44100 / 48000 Hz, mono or stereo, e.g. "
                  "`ffmpeg -i in.wav -c:a libvorbis -q:a 5 -ar 48000 out.ogg`")


class FmodBankError(ValueError):
    """A bank, FSB5 or Ogg file is not in a layout this module reads."""


def _u16(b, o): return struct.unpack_from("<H", b, o)[0]
def _u32(b, o): return struct.unpack_from("<I", b, o)[0]


# ---------------------------------------------------------------------------
# RIFF + packed arrays

def _arr(b: bytes, p: int) -> tuple[list[bytes], int]:
    """Bank array at p: u16 (2n+1); if n > 0, u16 element size, then n elements."""
    h = _u16(b, p)
    if not h & 1:
        raise FmodBankError(f"unknown array header {h} at {p}")
    n = h >> 1
    if not n:
        return [], p + 2
    es = _u16(b, p + 2)
    if p + 4 + n * es > len(b):
        raise FmodBankError(f"array of {n} x {es} bytes runs past its chunk")
    d = p + 4
    return [b[d + es * i:d + es * (i + 1)] for i in range(n)], d + n * es


@dataclass
class Chunk:
    tag: str
    kind: str                           # LIST type ('PROJ', 'EVNT', …) or ''
    off: int
    size: int
    children: list = field(default_factory=list)

    @property
    def body(self) -> int:
        return self.off + 8

    def first(self, tag: str) -> Chunk | None:
        return next((c for c in self.children if tag in (c.tag, c.kind)), None)

    def all(self, tag: str) -> list[Chunk]:
        return [c for c in self.children if tag in (c.tag, c.kind)]


def _riff(b: bytes, off: int, end: int) -> list[Chunk]:
    out = []
    while off + 8 <= end:
        tag = b[off:off + 4].decode("latin1")
        n = _u32(b, off + 4)
        if off + 8 + n > end:
            raise FmodBankError(f"chunk {tag} at {off} runs past its parent")
        if tag in ("RIFF", "LIST"):
            out.append(Chunk(tag, b[off + 8:off + 12].decode("latin1"), off, n,
                             _riff(b, off + 12, off + 8 + n)))
        else:
            out.append(Chunk(tag, "", off, n))
        off += 8 + n + (n & 1)
    return out


def _top_chunks(read, size: int) -> list[tuple[str, int, int]]:
    """Top-level (tag, offset, size) — headers only, so a 740 MB bank is cheap."""
    head = read(0, 12)
    if head[:4] != b"RIFF" or head[8:12] != b"FEV ":
        raise FmodBankError("not an FMOD Studio bank (no RIFF FEV header)")
    out, off = [], 12
    end = min(size, 8 + _u32(head, 4))
    while off + 8 <= end:
        h = read(off, 8)
        n = _u32(h, 4)
        out.append((h[:4].decode("latin1"), off, n))
        off += 8 + n + (n & 1)
    return out


def _proj_end(top) -> int:
    return max(off + 8 + n for tag, off, n in top if tag != "SND ")


# ---------------------------------------------------------------------------
# game files

def bank_rel(name: str) -> str:
    return f"Audio/{name}.bank"


def bank_names() -> list[str]:
    """Every bank the install ships (``Hero_Piper``, ``Master``, …), sorted."""
    cooking = corpus.cooking_dir()
    folder = cooking / cipher.encode("Audio") if cooking else None
    out = set()
    for p in folder.iterdir() if folder and folder.is_dir() else ():
        try:
            dec = cipher.decode(p.name)
        except Exception:  # noqa: BLE001 — a stray file the cipher cannot read
            continue
        if dec.endswith(".bank"):
            out.add(dec[:-5])
    return sorted(out)


def _bank_path(name: str) -> Path:
    """The pristine copy of a bank (rsmm's backup first, else the live file)."""
    p = corpus.install_path(bank_rel(name))
    if p is None:
        raise FmodBankError(f"the game has no sound bank {name!r}")
    return p


def _reader(p: Path):
    def read(off: int, n: int) -> bytes:
        with open(p, "rb") as fh:
            fh.seek(off)
            return fh.read(n)
    return read


def fmod_dll() -> Path:
    cooking = corpus.cooking_dir()
    if cooking is None:
        raise FmodBankError("no Ravenswatch install found (set RSMM_GAME_DIR)")
    return cooking.parent.parent / "fmod.dll"


# ---------------------------------------------------------------------------
# Master.strings.bank: GUID <-> path

def parse_strings(data: bytes) -> dict[bytes, str]:
    """GUID (16 bytes, as stored in banks and entities) -> ``event:/…`` etc.

    STDT: u32 | node table (u16 2n+1, u16 8, n trie nodes — see
    ``fmod_strings``) | GUID table (u16 2m+1, u16 16, m GUIDs; GUID i belongs
    to the leaf whose first-child field is i) | u32 | label pool."""
    if data[:4] != b"RIFF":
        raise FmodBankError("strings bank: not a RIFF file")
    proj = next((c for c in _riff(data, 12, len(data)) if c.kind == "PROJ"), None)
    st = proj.first("STDT") if proj else None
    if st is None:
        raise FmodBankError("strings bank: no STDT chunk")
    c = data[st.body:st.body + st.size]
    h = _u32(c, 4)
    nn, es = (h & 0xFFFF) >> 1, h >> 16
    if not h & 1 or es != 8:
        raise FmodBankError(f"strings bank: unknown node table header {h:#x}")
    nodes = [struct.unpack_from("<II", c, 8 + 8 * k) for k in range(nn)]
    g0 = 8 + 8 * nn
    h = _u32(c, g0)
    ng, es = (h & 0xFFFF) >> 1, h >> 16
    if not h & 1 or es != 16 or ng != sum(1 for _, b in nodes if not b >> 24):
        raise FmodBankError("strings bank: GUID table does not match the trie leaves")
    g0 += 4
    pool = g0 + 16 * ng + 4
    fold = bytes(x + 32 if 65 <= x <= 90 else x for x in range(256))
    for a, _ in nodes:
        lo, ch = a & 0xFFFFFF, a >> 24
        if lo != 0xFFFFFF and ch and fold[c[pool + lo]] != ch:
            raise FmodBankError("strings bank: label pool does not match the trie")

    def label(lo: int) -> str:
        if lo == 0xFFFFFF:
            return ""
        s = pool + lo
        return c[s:c.index(b"\0", s)].decode("utf-8", "replace")

    out: dict[bytes, str] = {}
    stack = [(0, "")]
    while stack:
        k, prefix = stack.pop()
        a, b = nodes[k]
        s = prefix + label(a & 0xFFFFFF)
        first, n = b & 0xFFFFFF, b >> 24
        if n:
            stack.extend((first + j, s) for j in range(n))
        else:
            out[c[g0 + 16 * first:g0 + 16 * first + 16]] = s
    return out


@cache
def _strings_cached(path: str, mtime: float) -> dict[bytes, str]:
    return parse_strings(Path(path).read_bytes())


def strings() -> dict[bytes, str]:
    p = _bank_path("Master.strings")
    return _strings_cached(str(p), p.stat().st_mtime)


def guid_of(path: str) -> bytes | None:
    """``event:/…`` (case-insensitive) -> GUID."""
    low = path.lower()
    return next((g for g, s in strings().items() if s.lower() == low), None)


# ---------------------------------------------------------------------------
# bank model (LIST PROJ) — only what event -> sound resolution needs

@dataclass
class Instrument:
    guid: bytes
    kind: str                   # waveform | multi | scatterer | event | command | …
    wave: bytes | None = None   # waveform: WAV guid
    event: bytes | None = None  # event / command: target event guid
    mode: int = -1              # command kind
    entries: list = field(default_factory=list)   # multi / scatterer: [instrument guid]


@dataclass
class Waveform:
    guid: bytes
    table: int                  # which SND / FSB5 in the bank
    index: int                  # sound number in that FSB5


@dataclass
class EventModel:
    guid: bytes
    timeline: bytes
    sheets: list
    action: list


@dataclass
class BankModel:
    name: str
    events: dict = field(default_factory=dict)
    timelines: dict = field(default_factory=dict)       # guid -> [instrument guid]
    instruments: dict = field(default_factory=dict)
    waveforms: dict = field(default_factory=dict)
    sheets: dict = field(default_factory=dict)          # guid -> [instrument guid]
    tables: list = field(default_factory=list)          # SNDH: [(offset, size)]


_INSTRUMENT_LISTS = {"WAIS": ("WAIT", "WAIB", "waveform"), "MUIS": ("MUIT", "MUIB", "multi"),
                     "SPIS": ("SPIT", "SPIB", "scatterer"), "EVIS": ("EVIT", "EVIB", "event"),
                     "CMDS": ("CMDI", "CMDB", "command"), "SLNS": ("SLNI", "SLNB", "silence"),
                     "PRIS": ("PRIT", "PRIB", "programmer")}


def _parse_event(b: bytes) -> EventModel:
    """EVTB (format 142): GUID | 16 zero | timeline | input bus | master bus |
    … | [PMLO sheets] | 16 bytes | u32 | [GBUS] | [param ids] | [action
    instruments] | f32 min | f32 max distance. Must end exactly at the body's
    end — otherwise the layout is unknown and we stop."""
    p = 93
    sheets, p = _arr(b, p)
    p += 20
    _, p = _arr(b, p)
    _, p = _arr(b, p)
    action, p = _arr(b, p)
    if p + 8 != len(b):
        raise FmodBankError(f"unknown event layout ({len(b)} bytes, parsed {p + 8})")
    return EventModel(b[:16], b[32:48], sheets, action)


def parse_bank(data: bytes, name: str = "") -> BankModel:
    """Model of a bank from its bytes up to the end of LIST PROJ (SND optional)."""
    if data[:4] != b"RIFF" or data[8:12] != b"FEV ":
        raise FmodBankError("not an FMOD Studio bank (no RIFF FEV header)")
    top = _riff(data, 12, len(data))
    fmt = next((c for c in top if c.tag == "FMT "), None)
    proj = next((c for c in top if c.kind == "PROJ"), None)
    if fmt is None or proj is None:
        raise FmodBankError(f"bank {name}: no FMT / PROJ chunk")
    if _u32(data, fmt.body) != 142:
        raise FmodBankError(f"bank {name}: format {_u32(data, fmt.body)} "
                            "(only 142 = FMOD 2.02 is known)")

    def body(c):
        return data[c.body:c.body + c.size]

    bm = BankModel(name)
    sndh = proj.first("SNDH")
    if sndh is not None:
        bm.tables = [struct.unpack_from("<II", x) for x in _arr(body(sndh), 0)[0]]
    lst = proj.first("EVTS")
    for it in lst.all("EVNT") if lst else ():
        ev = _parse_event(body(it.first("EVTB")))
        bm.events[ev.guid] = ev
    lst = proj.first("TLNS")
    for it in lst.all("TMLN") if lst else ():
        b = body(it.first("TLNB"))
        a, p = _arr(b, 16)
        s, _ = _arr(b, p)
        bm.timelines[b[:16]] = [x[:16] for x in a + s]
    for lname, (item, head, kind) in _INSTRUMENT_LISTS.items():
        lst = proj.first(lname)
        for it in lst.all(item) if lst else ():
            hb = body(it.first(head))
            ins = Instrument(hb[:16], kind)
            if kind == "waveform":
                ins.wave = hb[16:32]
            elif kind == "event":
                ins.event = hb[16:32]
            elif kind == "command" and len(hb) >= 36:
                ins.mode, ins.event = _u32(hb, 16), hb[20:36]
            pl = it.first("PLST")
            if pl is not None:                      # PLST: u32 mode | u32 | [guid + f32 weight]
                ins.entries = [x[:16] for x in _arr(body(pl), 8)[0]]
            bm.instruments[ins.guid] = ins
    lst = proj.first("PMLS")
    for it in lst.all("PMLO") if lst else ():
        b = body(it.first("PMLB"))
        bm.sheets[b[:16]] = [x[:16] for x in _arr(b, 32)[0]]
    lst = proj.first("WAVS")
    for c in lst.all("WAV ") if lst else ():
        b = body(c)
        bm.waveforms[b[:16]] = Waveform(b[:16], _u16(b, 20), _u16(b, 22))
    return bm


def bank_head(data: bytes) -> bytes:
    """A bank's bytes up to the end of LIST PROJ."""
    return data[:_proj_end(_top_chunks(lambda o, n: data[o:o + n], len(data)))]


@cache
def _model_cached(name: str, path: str, mtime: float) -> BankModel:
    p = Path(path)
    read = _reader(p)
    return parse_bank(read(0, _proj_end(_top_chunks(read, p.stat().st_size))), name)


def bank_model(name: str) -> BankModel:
    p = _bank_path(name)
    return _model_cached(name, str(p), p.stat().st_mtime)


def event_index() -> dict[bytes, list[str]]:
    """Event GUID -> every bank that defines it (one event can be in several)."""
    out: dict[bytes, list[str]] = {}
    for n in bank_names():
        if n == "Master.strings":
            continue
        for g in bank_model(n).events:
            out.setdefault(g, []).append(n)
    return out


# ---------------------------------------------------------------------------
# event -> waveforms

@dataclass(frozen=True)
class SoundRef:
    bank: str
    table: int
    index: int


def _instrument_waves(bm: BankModel, guid: bytes, depth: int = 0):
    """Instrument -> the waveforms it can play, and ("event", guid) for nested events."""
    ins = bm.instruments.get(guid)
    if ins is None or depth > 16:
        return
    if ins.kind == "waveform":
        w = bm.waveforms.get(ins.wave)
        if w:
            yield w
    elif ins.kind == "event" or (ins.kind == "command" and ins.mode == CMD_START):
        yield ("event", ins.event)
    elif ins.kind in ("multi", "scatterer"):
        for g in ins.entries:
            yield from _instrument_waves(bm, g, depth + 1)


def event_sounds(guid: bytes, model=bank_model, index=None) -> list[SoundRef]:
    """Every bank sound an event can play: its timeline, action sheet and
    parameter sheets, through playlists and nested events (which may live in
    another bank). Programmer instruments (game-supplied sounds) are skipped."""
    index = index if index is not None else event_index()
    out: list[SoundRef] = []
    seen: set[bytes] = set()
    todo = [bytes(guid)]
    while todo:
        g = todo.pop()
        if g in seen:
            continue
        seen.add(g)
        banks = index.get(g)
        if not banks:
            continue
        bm = model(banks[0])
        ev = bm.events[g]
        places = list(bm.timelines.get(ev.timeline, [])) + list(ev.action)
        for sg in ev.sheets:
            places += bm.sheets.get(sg[:16], [])
        for ig in dict.fromkeys(places):
            for w in _instrument_waves(bm, ig):
                if isinstance(w, tuple):
                    todo.append(w[1])
                else:
                    ref = SoundRef(banks[0], w.table, w.index)
                    if ref not in out:
                        out.append(ref)
    return out


# ---------------------------------------------------------------------------
# FSB5

@dataclass
class Subsound:
    index: int
    name: str
    rate: int
    channels: int
    samples: int
    offset: int                 # from the start of the FSB5 data
    size: int                   # up to the next sound (with alignment)
    chunks: list                # [(type, bytes)]: 11 Vorbis (setup CRC + seek table), 13 peak

    def chunk(self, kind: int) -> bytes | None:
        return next((b for t, b in self.chunks if t == kind), None)

    @property
    def setup_crc(self) -> int | None:
        b = self.chunk(CHUNK_VORBIS)
        return _u32(b, 0) if b else None


@dataclass
class Fsb5:
    mode: int
    header: bytes               # first 60 bytes (flags + hash at 28..60 kept on rebuild)
    subsounds: list
    data_start: int
    data_size: int


def parse_fsb5(b: bytes) -> Fsb5:
    """FSB5 v1: '4s' | u32 version | u32 count | u32 headers size | u32 names
    size | u32 data size | u32 codec | 32 bytes | per sound u64 (bit 0 has
    chunks, 1..4 freq, 5..6 channels, 7..33 offset/32, 34..63 samples) +
    chunks (u32: bit 0 more, 1..24 size, 25..31 type) | names | data."""
    if b[:4] != b"FSB5":
        raise FmodBankError("not an FSB5 sound bank")
    ver, n, shs, nts, ds, mode = struct.unpack_from("<IIIIII", b, 4)
    if ver != 1:
        raise FmodBankError(f"FSB5 version {ver} is not supported")
    p, subs = 60, []
    for i in range(n):
        raw = struct.unpack_from("<Q", b, p)[0]
        p += 8
        more, fcode, ccode = raw & 1, (raw >> 1) & 0xF, (raw >> 5) & 3
        if fcode not in FREQ:
            raise FmodBankError(f"FSB5: unknown frequency code {fcode}")
        rate, ch, chunks = FREQ[fcode], CHANNELS[ccode], []
        while more:
            c = _u32(b, p)
            p += 4
            more, size, kind = c & 1, (c >> 1) & 0xFFFFFF, (c >> 25) & 0x7F
            chunks.append((kind, bytes(b[p:p + size])))
            if kind == CHUNK_CHANNELS:
                ch = b[p]
            elif kind == CHUNK_FREQUENCY:
                rate = _u32(b, p)
            p += size
        subs.append(Subsound(i, "", rate, ch, (raw >> 34) & 0x3FFFFFFF,
                             ((raw >> 7) & 0x7FFFFFF) << 5, 0, chunks))
    if p != 60 + shs:
        raise FmodBankError(f"FSB5: sample headers end at {p}, header says {60 + shs}")
    if nts:
        base = 60 + shs
        for s in subs:
            o = base + _u32(b, base + 4 * s.index)
            s.name = bytes(b[o:b.index(b"\0", o)]).decode("utf-8", "replace")
    for k, s in enumerate(subs):
        s.size = (subs[k + 1].offset if k + 1 < n else ds) - s.offset
    return Fsb5(mode, bytes(b[:60]), subs, 60 + shs + nts, ds)


def fsb5_subsounds(fsb: bytes) -> list[tuple[Subsound, bytes]]:
    f = parse_fsb5(fsb)
    if f.mode != CODEC_VORBIS:
        raise FmodBankError(f"FSB5 codec {f.mode} is not Vorbis")
    return [(s, fsb[f.data_start + s.offset:f.data_start + s.offset + s.size])
            for s in f.subsounds]


def _pad(b: bytes) -> bytes:
    return b + bytes(-len(b) % FSB_ALIGN)


def _pack_subsound_header(s: Subsound, offset: int) -> bytes:
    if s.rate not in FREQ_CODE or s.channels not in CHANNELS_CODE:
        raise FmodBankError(f"FSB5: {s.rate} Hz / {s.channels} channels cannot be written")
    if offset % FSB_ALIGN or s.samples >= 1 << 30 or offset >> 5 >= 1 << 27:
        raise FmodBankError("FSB5: sound offset / length out of range")
    raw = ((1 if s.chunks else 0) | FREQ_CODE[s.rate] << 1 | CHANNELS_CODE[s.channels] << 5
           | (offset >> 5) << 7 | s.samples << 34)
    out = bytearray(struct.pack("<Q", raw))
    for i, (kind, b) in enumerate(s.chunks):
        out += struct.pack("<I", (1 if i + 1 < len(s.chunks) else 0) | len(b) << 1 | kind << 25) + b
    return bytes(out)


def fsb5_build(subs: list[tuple[Subsound, bytes]], header: bytes | None = None) -> bytes:
    """FSB5 from sounds. ``header`` = the source's first 60 bytes (flags and
    hash carried as is). Data padded to 32; names table padded so the data
    starts on a multiple of 32."""
    heads, data = bytearray(), bytearray()
    for s, d in subs:
        heads += _pack_subsound_header(s, len(data))
        data += _pad(d)
    names = [s.name.encode("utf-8") + b"\0" for s, _ in subs]
    nt, pos = bytearray(), 4 * len(subs)
    for n in names:
        nt += struct.pack("<I", pos)
        pos += len(n)
    nt += b"".join(names)
    nt += bytes(-(60 + len(heads) + len(nt)) % FSB_ALIGN)
    tail = header[28:60] if header else struct.pack("<I", 1) + bytes(28)
    head = struct.pack("<4sIIIIII", b"FSB5", 1, len(subs), len(heads), len(nt), len(data),
                       CODEC_VORBIS) + tail
    return head + bytes(heads) + bytes(nt) + bytes(data)


def fsb5_replace(fsb: bytes, new: dict[int, bytes]) -> bytes:
    """``fsb`` with sound i replaced by the single sound of FSB5 ``new[i]``.
    Names and sound numbers are kept, so the bank's WAV records stay valid."""
    subs = fsb5_subsounds(fsb)
    for i, one in new.items():
        got = fsb5_subsounds(one)
        if len(got) != 1:
            raise FmodBankError(f"replacement FSB5 must hold one sound (it has {len(got)})")
        if not 0 <= i < len(subs):
            raise FmodBankError(f"FSB5 has no sound {i}")
        s, d = got[0]
        s.name = subs[i][0].name
        subs[i] = (s, d)
    return fsb5_build(subs, fsb[:60])


def bank_fsb(bank: bytes, table: int = 0) -> bytes:
    bm = parse_bank(bank_head(bank))
    if not 0 <= table < len(bm.tables):
        raise FmodBankError(f"bank has no sound table {table}")
    off, size = bm.tables[table]
    return bank[off:off + size]


def bank_replace_fsb(bank: bytes, new_fsbs: dict[int, bytes]) -> bytes:
    """Bank with FSB5 table t replaced by ``new_fsbs[t]``. The SND chunks
    (all at the end, after LIST PROJ) are written anew — each FSB5 starting on
    a file offset multiple of 32 — and SNDH + the RIFF size updated. SNDH is
    the only reference to FSB5 offsets in a bank."""
    top = _top_chunks(lambda o, n: bank[o:o + n], len(bank))
    snd = [(off, n) for tag, off, n in top if tag == "SND "]
    if not snd:
        raise FmodBankError("bank has no SND chunk")
    if any(not 0 <= t < len(snd) for t in new_fsbs):
        raise FmodBankError("bank has no such sound table")
    if snd[0][0] < max(off + 8 + n + (n & 1) for tag, off, n in top if tag != "SND ") \
            or any(tag != "SND " for tag, off, n in top if off >= snd[0][0]):
        raise FmodBankError("SND chunks are not at the end of the bank")
    head = bytearray(bank[:snd[0][0]])
    proj = next((c for c in _riff(bytes(head), 12, len(head)) if c.kind == "PROJ"), None)
    sndh = proj.first("SNDH") if proj else None
    if sndh is None:
        raise FmodBankError("bank has no SNDH chunk")
    items, _ = _arr(bytes(head[sndh.body:sndh.body + sndh.size]), 0)
    if len(items) != len(snd) or any(len(x) != 8 for x in items):
        raise FmodBankError("SNDH does not match the SND chunks")
    out = head
    for k, (off, n) in enumerate(snd):
        if k in new_fsbs:
            fsb = new_fsbs[k]
        else:                       # the FSB5 is the tail of the SND body
            size = _u32(items[k], 4)
            fsb = bank[off + 8 + n - size:off + 8 + n]
            if size > n:
                raise FmodBankError(f"SND chunk {k} does not end with its FSB5")
        if fsb[:4] != b"FSB5":
            raise FmodBankError("not an FSB5 sound bank")
        pad = -(len(out) + 8) % FSB_ALIGN
        body = bytes(pad) + fsb
        start = len(out) + 8 + pad
        out += b"SND " + struct.pack("<I", len(body)) + body + bytes(len(body) & 1)
        struct.pack_into("<II", out, sndh.body + 4 + 8 * k, start, len(fsb))
    struct.pack_into("<I", out, 4, len(out) - 8)
    return bytes(out)


def replace_sounds(bank: bytes, new: dict[tuple[int, int], bytes]) -> bytes:
    """Bank with sound (table, index) replaced by the one-sound FSB5 ``new[...]``."""
    by_table: dict[int, dict[int, bytes]] = {}
    for (t, i), one in new.items():
        by_table.setdefault(t, {})[i] = one
    return bank_replace_fsb(bank, {t: fsb5_replace(bank_fsb(bank, t), m)
                                   for t, m in by_table.items()})


# ---------------------------------------------------------------------------
# Vorbis setup headers (fmod.dll table)

def _pe_sections(d: bytes):
    if d[:2] != b"MZ":
        raise FmodBankError("fmod.dll is not a PE file")
    pe = _u32(d, 0x3C)
    if d[pe:pe + 4] != b"PE\0\0":
        raise FmodBankError("fmod.dll is not a PE file")
    nsec, optsz = _u16(d, pe + 6), _u16(d, pe + 20)
    opt = pe + 24
    if _u16(d, opt) != 0x20B:
        raise FmodBankError("fmod.dll is not a 64-bit PE file")
    image = struct.unpack_from("<Q", d, opt + 24)[0]
    secs = [struct.unpack_from("<8xIIII", d, opt + optsz + 40 * i) for i in range(nsec)]
    return image, [(va, vs, ro, rs) for vs, va, rs, ro in secs]


def parse_setup_table(dll: bytes) -> dict[int, bytes]:
    """CRC32 -> Vorbis setup header, from fmod.dll's .rdata table of 32-byte
    records: u64 ptr | u32 len | u32 crc | u64 base | u32 off | u32 patch len.
    base 0 = whole header at ptr; else base[:off] + patch + base[off+plen:len].
    Every record is checked: it starts ``\\x05vorbis`` and crc32 matches."""
    image, secs = _pe_sections(dll)

    def blob(va: int, n: int) -> bytes | None:
        r = va - image
        for sva, vs, ro, rs in secs:
            if sva <= r < sva + min(vs, rs):
                o = ro + r - sva
                return dll[o:o + n] if o + n <= len(dll) else None
        return None

    def entry(o: int):
        if o < 0 or o + 32 > len(dll):
            return None
        ptr, size, crc, base, off, plen = struct.unpack_from("<QIIQII", dll, o)
        if not 7 < size < 0x10000:
            return None
        if base == 0:
            h = None if off or plen else blob(ptr, size)
        else:
            b, patch = blob(base, size), blob(ptr, plen)
            h = None if b is None or patch is None or off + plen > size \
                else b[:off] + patch + b[off + plen:]
        if h is None or not h.startswith(b"\x05vorbis") or zlib.crc32(h) != crc:
            return None
        return crc, h

    targets = set()
    i = dll.find(b"\x05vorbis")
    while i >= 0:
        for sva, _vs, ro, rs in secs:
            if ro <= i < ro + rs:
                targets.add(struct.pack("<Q", image + sva + i - ro))
        i = dll.find(b"\x05vorbis", i + 1)
    hits = []
    for t in targets:
        j = dll.find(t)
        while j >= 0:
            if j % 8 == 0:
                hits.append(j)
            j = dll.find(t, j + 1)
    start = next((o for h in sorted(hits) for o in (h, h - 16) if entry(o)), None)
    if start is None:
        raise FmodBankError("fmod.dll: no Vorbis setup header table found")
    while entry(start - 32):
        start -= 32
    out: dict[int, bytes] = {}
    while (e := entry(start)) is not None:
        out[e[0]] = e[1]
        start += 32
    return out


@cache
def _setups_cached(path: str, mtime: float) -> dict[int, bytes]:
    return parse_setup_table(Path(path).read_bytes())


def setup_headers(dll: Path | None = None) -> dict[int, bytes]:
    p = Path(dll) if dll else fmod_dll()
    if not p.is_file():
        raise FmodBankError(f"fmod.dll not found: {p}")
    return _setups_cached(str(p), p.stat().st_mtime)


# ---------------------------------------------------------------------------
# Vorbis setup parsing (block sizes, which FSB5 does not store)

def _ilog(x: int) -> int:
    return x.bit_length() if x > 0 else 0


class _Bits:
    def __init__(self, b: bytes, pos: int = 0):
        self.b, self.p = b, pos * 8

    def r(self, n: int) -> int:
        if not n:
            return 0
        s, e = self.p >> 3, (self.p + n + 7) >> 3
        if e > len(self.b):
            raise FmodBankError("Vorbis setup header is truncated")
        v = (int.from_bytes(self.b[s:e], "little") >> (self.p & 7)) & ((1 << n) - 1)
        self.p += n
        return v


def _lookup1(entries: int, dims: int) -> int:
    r = int(round(entries ** (1.0 / dims)))
    while (r + 1) ** dims <= entries:
        r += 1
    while r > 0 and r ** dims > entries:
        r -= 1
    return r


@dataclass(frozen=True)
class SetupInfo:
    blockflags: tuple           # long-block flag per mode
    block0: int
    block1: int


@cache
def parse_setup(h: bytes, channels: int) -> SetupInfo:
    """Walk a setup header (Vorbis I spec 4.2.4) to its modes. Block sizes
    come from floor1's range (2^rangebits = half the block), as libvorbis
    writes it — checked against all 7852 hero and Master sounds."""
    if not h.startswith(b"\x05vorbis"):
        raise FmodBankError("not a Vorbis setup header")
    B = _Bits(h, 7)
    for _ in range(B.r(8) + 1):                     # codebooks
        if B.r(24) != 0x564342:
            raise FmodBankError("Vorbis setup header: bad codebook sync")
        dims, entries = B.r(16), B.r(24)
        if B.r(1):
            B.r(5)
            e = 0
            while e < entries:
                e += B.r(_ilog(entries - e))
        else:
            sparse = B.r(1)
            for _ in range(entries):
                if not sparse or B.r(1):
                    B.r(5)
        lt = B.r(4)
        if lt in (1, 2):
            B.r(32)
            B.r(32)
            vb = B.r(4) + 1
            B.r(1)
            B.p += vb * (_lookup1(entries, dims) if lt == 1 else entries * dims)
        elif lt:
            raise FmodBankError(f"Vorbis setup header: lookup type {lt}")
    for _ in range(B.r(6) + 1):
        if B.r(16):
            raise FmodBankError("Vorbis setup header: nonzero time domain transform")
    floors = []
    for _ in range(B.r(6) + 1):
        t = B.r(16)
        if t == 0:
            B.r(8), B.r(16), B.r(16), B.r(6), B.r(8)
            nb = B.r(4) + 1             # read first: `B.p += 8 * B.r(4)` reads B.p early
            B.p += 8 * nb
            floors.append(None)
        elif t == 1:
            pcl = [B.r(4) for _ in range(B.r(5))]
            dims = []
            for _ in range(max(pcl) + 1 if pcl else 0):
                dims.append(B.r(3) + 1)
                sub = B.r(2)
                if sub:
                    B.r(8)
                B.p += 8 * (1 << sub)
            B.r(2)
            rb = B.r(4)
            B.p += rb * sum(dims[c] for c in pcl)
            floors.append(rb)
        else:
            raise FmodBankError(f"Vorbis setup header: floor type {t}")
    for _ in range(B.r(6) + 1):
        if B.r(16) > 2:
            raise FmodBankError("Vorbis setup header: bad residue type")
        B.r(24), B.r(24), B.r(24)
        ncls = B.r(6) + 1
        B.r(8)
        cascade = []
        for _ in range(ncls):
            lo = B.r(3)
            cascade.append((B.r(5) if B.r(1) else 0) * 8 + lo)
        B.p += 8 * sum(bin(c).count("1") for c in cascade)
    maps = []
    cb = _ilog(channels - 1)
    for _ in range(B.r(6) + 1):
        if B.r(16):
            raise FmodBankError("Vorbis setup header: bad mapping type")
        subm = B.r(4) + 1 if B.r(1) else 1
        if B.r(1):
            steps = B.r(8) + 1
            B.p += 2 * cb * steps
        if B.r(2):
            raise FmodBankError(f"Vorbis setup header does not fit {channels} channel(s)")
        if subm > 1:
            B.p += 4 * channels
        fl = []
        for _ in range(subm):
            B.r(8)
            fl.append(B.r(8))
            B.r(8)
        maps.append(fl)
    modes = []
    for _ in range(B.r(6) + 1):
        bf = B.r(1)
        B.r(16), B.r(16)
        modes.append((bf, B.r(8)))
    if B.r(1) != 1 or (B.p + 7) // 8 != len(h):
        raise FmodBankError(f"Vorbis setup header does not fit {channels} channel(s)")
    sizes: dict[int, set] = {}
    for bf, m in modes:
        if m >= len(maps):
            raise FmodBankError("Vorbis setup header: bad mode mapping")
        for f in maps[m]:
            if f >= len(floors) or floors[f] is None:
                raise FmodBankError("Vorbis setup header: block size unknown (floor 0)")
            sizes.setdefault(bf, set()).add(2 << floors[f])
    if any(len(v) != 1 for v in sizes.values()) or 0 not in sizes:
        raise FmodBankError("Vorbis setup header: inconsistent block sizes")
    b0 = next(iter(sizes[0]))
    return SetupInfo(tuple(bf for bf, _ in modes), b0, next(iter(sizes.get(1, {b0}))))


def _granules(packets: list[bytes], si: SetupInfo) -> list[int]:
    """Granule after each audio packet: first 0, then += (prev + cur) / 4."""
    mb = _ilog(len(si.blockflags) - 1)
    out, g, prev = [], 0, None
    for p in packets:
        if not p or p[0] & 1:
            raise FmodBankError("Vorbis: not an audio packet")
        mode = (p[0] >> 1) & ((1 << mb) - 1)
        if mode >= len(si.blockflags):
            raise FmodBankError("Vorbis: packet mode out of range")
        cur = si.block1 if si.blockflags[mode] else si.block0
        if prev is not None:
            g += (prev + cur) // 4
        prev = cur
        out.append(g)
    return out


# ---------------------------------------------------------------------------
# Ogg

_REV = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def ogg_crc(data: bytes) -> int:
    """Ogg page CRC (poly 0x04C11DB7, unreflected, init 0) via zlib.crc32."""
    r = zlib.crc32(data.translate(_REV)) ^ zlib.crc32(bytes(len(data)))
    return int(f"{r:032b}"[::-1], 2)


class _OggWriter:
    def __init__(self, serial: int):
        self.serial, self.seq, self.out = serial, 0, bytearray()

    def page(self, packets: list[bytes], granule: int, flags: int):
        segs = [s for p in packets for s in [255] * (len(p) // 255) + [len(p) % 255]]
        if len(segs) > 255:
            raise FmodBankError("Ogg page overflow")
        pg = bytearray(struct.pack("<4sBBqIIIB", b"OggS", 0, flags, granule, self.serial,
                                   self.seq, 0, len(segs)))
        pg += bytes(segs) + b"".join(packets)
        struct.pack_into("<I", pg, 22, ogg_crc(bytes(pg)))
        self.out += pg
        self.seq += 1


def fsb_vorbis_packets(data: bytes) -> list[bytes]:
    """FSB5 Vorbis data: u16 length + packet, … until a zero length or the end."""
    out, q = [], 0
    while q + 2 <= len(data):
        n = _u16(data, q)
        if not n:
            break
        if q + 2 + n > len(data):
            raise FmodBankError("FSB5 Vorbis: packet runs past the sound data")
        out.append(data[q + 2:q + 2 + n])
        q += 2 + n
    if any(data[q:]):
        raise FmodBankError("FSB5 Vorbis: garbage after the last packet")
    return out


def subsound_to_ogg(sub: Subsound, data: bytes, setups: dict[int, bytes]) -> bytes:
    """FSB5 Vorbis sound -> plain .ogg (same stream, no re-encode). The first
    audio packet gets its own granule-0 page (ffmpeg otherwise trims the
    start); the last page is EOS with granule = the FSB5 sample count."""
    crc = sub.setup_crc
    if crc is None:
        raise FmodBankError(f"FSB5 sound {sub.name or sub.index} is not Vorbis")
    setup = setups.get(crc)
    if setup is None:
        raise FmodBankError(f"Vorbis setup header {crc:08x} is not in the game's fmod.dll")
    si = parse_setup(setup, sub.channels)
    packets = fsb_vorbis_packets(data)
    gr = _granules(packets, si)
    w = _OggWriter(sub.index + 1)
    bs = (_ilog(si.block0) - 1) | ((_ilog(si.block1) - 1) << 4)
    w.page([struct.pack("<7sIBIiiiBB", b"\x01vorbis", 0, sub.channels, sub.rate, 0, 0, 0, bs, 1)],
           0, 2)
    vendor = b"rsmm (FMOD FSB5)"
    comment = (b"\x03vorbis" + struct.pack("<I", len(vendor)) + vendor
               + struct.pack("<I", 0) + b"\x01")
    w.page([comment, setup], 0, 0)
    if not packets:
        w.page([], 0, 4)
        return bytes(w.out)
    total = min(gr[-1], sub.samples)
    if len(packets) == 1:
        w.page(packets, total, 4)
        return bytes(w.out)
    w.page([packets[0]], 0, 0)
    group, segs, size = [], 0, 0
    for k in range(1, len(packets)):
        p = packets[k]
        ns = len(p) // 255 + 1
        if ns > 255:
            raise FmodBankError(f"Vorbis packet too long for one Ogg page ({len(p)} bytes)")
        if group and (segs + ns > 255 or size + len(p) > 4096):
            w.page(group, gr[k - 1], 0)
            group, segs, size = [], 0, 0
        group.append(p)
        segs += ns
        size += len(p)
    w.page(group, total, 4)
    return bytes(w.out)


def ogg_packets(ogg: bytes) -> tuple[list[bytes], list[tuple[int, int, int]]]:
    """Packets of one logical Ogg stream, and pages [(flags, granule, packets ended)]."""
    p, packets, pages, cur, serial = 0, [], [], bytearray(), None
    while p < len(ogg):
        if ogg[p:p + 4] != b"OggS" or p + 27 > len(ogg):
            raise FmodBankError(f"not an Ogg file (bad page at {p})")
        flags, gran, ser = struct.unpack_from("<BqI", ogg, p + 5)
        ns = ogg[p + 26]
        if serial is None:
            serial = ser
        elif ser != serial:
            raise FmodBankError("Ogg file has several streams; one Vorbis stream is needed")
        q, done = p + 27 + ns, 0
        for s in ogg[p + 27:p + 27 + ns]:
            cur += ogg[q:q + s]
            q += s
            if s < 255:
                packets.append(bytes(cur))
                cur = bytearray()
                done += 1
        if q > len(ogg):
            raise FmodBankError("Ogg file is truncated")
        pages.append((flags, gran, done))
        p = q
    return packets, pages


@dataclass
class OggInfo:
    rate: int
    channels: int
    samples: int
    setup_crc: int
    in_table: bool              # setup header is in fmod.dll: can go into a bank
    packets: list
    granules: list


def ogg_info(ogg: bytes, setups: dict[int, bytes]) -> OggInfo:
    packets, pages = ogg_packets(ogg)
    if len(packets) < 3 or not packets[0].startswith(b"\x01vorbis") \
            or not packets[2].startswith(b"\x05vorbis"):
        raise FmodBankError("not an Ogg Vorbis file")
    ident, setup = packets[0], packets[2]
    ch, rate = ident[11], _u32(ident, 12)
    si = parse_setup(setup, ch)
    b0, b1 = 1 << (ident[28] & 15), 1 << (ident[28] >> 4)
    if b0 != si.block0 or (any(si.blockflags) and b1 != si.block1):
        raise FmodBankError(f"Ogg Vorbis: block sizes {b0}/{b1} do not match its setup header")
    audio = packets[3:]
    gr = _granules(audio, SetupInfo(si.blockflags, b0, b1))
    k = -3
    for i, (_flags, gran, done) in enumerate(pages):
        k += done
        if k <= 0 or gran == -1 or i == len(pages) - 1:
            continue
        if gran != gr[k - 1]:
            raise FmodBankError("Ogg Vorbis with a start offset or gaps is not supported")
    samples = pages[-1][1] if audio else 0
    if audio and not 0 <= samples <= gr[-1]:
        raise FmodBankError(f"Ogg Vorbis: last granule {samples} is past the decoded length")
    crc = zlib.crc32(setup)
    return OggInfo(rate, ch, samples, crc, crc in setups, audio, gr)


def _seek_table(granules: list[int], offsets: list[int], rate: int, samples: int):
    """FMOD seek table: for n = 1, 2, … while n*rate <= samples, the last
    packet whose granule < n*rate: (granule, offset of its u16 length)."""
    out, k, n = [], -1, 1
    while n * rate <= samples:
        while k + 1 < len(granules) and granules[k + 1] < n * rate:
            k += 1
        if k < 0:
            break
        out.append((granules[k], offsets[k]))
        n += 1
    return out


def ogg_to_fsb5(ogg: bytes, setups: dict[int, bytes], name: str = "sound",
                peak: float = 1.0) -> bytes:
    """Plain .ogg (Vorbis) -> FSB5 with one sound, as FMOD writes it."""
    info = ogg_info(ogg, setups)
    if not info.in_table:
        raise FmodBankError(f"this Ogg Vorbis ({info.rate} Hz, {info.channels} ch) was encoded "
                            f"with settings the game's FMOD cannot play (setup header "
                            f"{info.setup_crc:08x} is not in fmod.dll); {SUPPORTED_HINT}")
    if info.rate not in FREQ_CODE or info.channels not in (1, 2):
        raise FmodBankError(f"FSB5: {info.rate} Hz / {info.channels} channels cannot be written")
    data, offsets = bytearray(), []
    for p in info.packets:
        if len(p) > 0xFFFF:
            raise FmodBankError(f"Vorbis packet too long for FSB5 ({len(p)} bytes)")
        offsets.append(len(data))
        data += struct.pack("<H", len(p)) + p
    seek = _seek_table(info.granules, offsets, info.rate, info.samples)
    vorbis = struct.pack("<II", info.setup_crc, 8 * len(seek)) \
        + b"".join(struct.pack("<II", g, o) for g, o in seek)
    sub = Subsound(0, name, info.rate, info.channels, info.samples, 0, 0,
                   [(CHUNK_VORBIS, vorbis), (CHUNK_PEAK, struct.pack("<f", peak))])
    return fsb5_build([(sub, bytes(data))])


# ---------------------------------------------------------------------------
# convenience over the install

def read_bank(name: str) -> bytes:
    return _bank_path(name).read_bytes()


def sound_ogg(ref: SoundRef, bank: bytes | None = None) -> bytes:
    """One game sound as a plain .ogg."""
    subs = fsb5_subsounds(bank_fsb(bank if bank is not None else read_bank(ref.bank), ref.table))
    if not 0 <= ref.index < len(subs):
        raise FmodBankError(f"bank {ref.bank} has no sound {ref.index}")
    s, d = subs[ref.index]
    return subsound_to_ogg(s, d, setup_headers())

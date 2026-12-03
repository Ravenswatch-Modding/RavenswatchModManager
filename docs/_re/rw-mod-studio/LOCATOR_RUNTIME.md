# Entity locator and graphic-object world matrix at runtime (Ghidra, 2026-11-25)

How the engine places an `oCEntityCpnt3dNode` / `oCEntityCpnt3dGraphicObject` (GO) from its locator `obj_4`
(`oCEntity3dLocatorSettings`) and its own transform `obj_3`, and why the Piper Fortissimo ground decal is twice the
size the preview drew. Tags: **[V-gh]** read from decompiled code, **[inf]** inferred. Addresses = analysed exe of
2026-10-12 (project `ghidra/`, scripts `tools/ghidra_geo/`); re-find them before patching a newer exe.
Row-vector matrices as in the engine (row 3 = translation; `A · B` = A applied first, in B's frame).

## 1. Result in short

```
NodeWorld = P4 · L                     (bytes_1 = 1: the locator; obj_3 is NOT used)
NodeWorld = P3 · T                     (bytes_1 = 0: obj_2 target T, obj_3 transform P3)
MeshWorld = S_go · NodeWorld           (GO only: its own scale fields, a child scene node)

L  = target world matrix (obj_4 node locator: entity root / node / GO node / bone)
     orient 0: keep  | orient 2: 3×3 := basis(dir), i.e. world axes for dir (0,0,1) — target rotation AND scale gone
     | orient 1: rotation of the direction node (normalised) [inf: via quat 0x1404e5480 / 0x1404e2470]
     pos 1: t := vec3 picker | pos 2: t += vec3 picker | pos 0: keep
     if u32 @+0x280 == 1: rows of the 3×3 normalised (target scale dropped) and × max(f32 picker, 0.005)
P4 = obj_4 transform picker (T·R·S, FUN_1406e8df0); P4 is applied in L's frame, so the f32 also scales P4's offset
S_go = (s,s,s) with s = value_10 if bytes_6[1] (uniform flag) else (value_11, value_12, value_13); |s| < 0.001 → ±0.001
```

So (1) the locator f32 is an **absolute uniform scale** that replaces the target's scale, applied once, before
(= in the parent frame of) the transform groups — it is live data, not a legacy leftover; (2) a locator does **not**
inherit another GO's rotation / scale when orient = 2 (the Fortissimo ring only takes the ground's world POSITION
through its linked vec3 picker); (3) `obj_3` is ignored when `bytes_1 = 1`; (4) the missing ×2 is the GO's **own
uniform mesh scale** `value_10 = 2` on `\Zone Ground Mesh`.

## 2. Code

### 3d node component update — `FUN_140789810` (oCEntityCpnt3dNode; init `FUN_140789170` = vft[28]) [V-gh]

```
m = identity
if settings+0xf8 (bytes_1) == 1:  FUN_1406ea8a0(comp+0x130 /*locator rt*/, &m, applyTransform=1)
else:                             FUN_1405d0620(comp+0x150 /*obj_2 rt*/, &m, matrix(obj_3 picker comp+0x170))
FUN_140778f00(comp+0x70 /*scene node*/, &m)      // decompose → T, quat, S → node local TRS (0x140778db0)
comp+0x1c8 ← node world row 3 (position)         // value key 0x13324d47  (getter vft[15] 0x140789560)
comp+0x1e8 ← node world row 2 (Z axis)           // key 0x13324d4a
comp+0x208 ← normalize(row2.x, 0, row2.z)        // key 0x13324d4d (flat forward, default (0,0,1))
```

Settings layout (Serialize `0x140788b70`): `+0xf8 u32 bytes_1 (0..1)`, `+0x100 obj_2 node locator`,
`+0x1b0 obj_3 transform picker`, `+0x760 obj_4 locator`, `+0x1010 value_5 (visible)`, `+0x758 u8 = bytes_6[0]`.

### Locator evaluation — `FUN_1406ea8a0(rt, out, applyTransform)` [V-gh]

Runtime block `rt+0x18`: +0x00 node-locator rt (settings +0x10), +0x20/+0x28 vec3 position (+0xc8), +0x30 direction
node (+0x150), +0x50/+0x58 vec3 direction (+0x200), +0x60/+0x68 f32 (+0x288), +0x70 transform picker (+0x308, cached
matrix +0x88, dirty +0xa0). No runtime block → `out = (rt+0x10)+0x2b0` (owner's matrix).

```
FUN_1405d0310(nodeLoc, out)                 // target world: [local 4×4 ·] [bone matrix ·] node world (+0x40)
switch settings+0x148 (orient):
  1: d = identity; FUN_1405d0310(dirNode, d); normalize rows; quat ← d; set out rotation from quat   [inf: helpers]
  2: dir = vec3(+0x200) (normalized, fallback (0,0,1));
     |dir.y| >= 0.999 ? FUN_1404e2990(out, dir, out) : FUN_1404e2820(out, dir, up)
     // 0x1404e2820: row0 = norm(up × dir), row1 = dir × row0, row2 = dir — overwrites the 3×3, keeps row 3
switch settings+0xc0 (pos mode):  1: out.row3 = vec3(+0xc8)   2: out.row3 += vec3(+0xc8)
if settings+0x280 == 1 and FUN_1404e2af0(out):    // 0x1404e2af0 = normalize rows 0..2 (false if degenerate)
    f = max(f32(+0x288), 0.005); out.rows0..2 *= f
if applyTransform: out = P(+0x308) · out           // P = FUN_1406e8df0 (T·R·S)
```

The load-time step in Serialize `0x1406e9c60` (versions < 5 with +0x280 == 1: move the f32 into the transform's
uniform scale, set f32 = 1) only converts OLD files; in current files +0x280 = 1 keeps the f32 working.

### Graphic object mesh scale — `FUN_140788530`, called from GO update `FUN_140787ee0` (vft[28]) [V-gh]

GO init `0x1407874a0`: when `FUN_140787220` (any scale picker linked) or not `FUN_1407872d0` (all literal scales 1)
a child scene node `comp+0x230` is created under the component node and the mesh render object hangs on it;
otherwise the mesh hangs on the node directly. Update sets only that child's local scale (`0x1405b0ff0`):

```
if settings+0x10d8 (bytes_6[1]):  s = f32(+0x1260 = value_10); scale = (s,s,s)      // |s| < 0.001 → ±0.001
else:                             scale = (f32 +0x10e0, +0x1160, +0x11e0) = (value_11, value_12, value_13)
```

GO settings (Serialize `0x140786c50`, after the 3d-node part): `+0x10d8 u8 uniform`, `+0x12e0 u8` (bytes_6[2]),
`+0x12e8 value_7 colour`, `+0x1368 bytes_8 array`, `+0x1378 ref_9`, `+0x1260 value_10`, `+0x10e0/+0x1160/+0x11e0
value_11..13`, `+0x1090 bytes_14 mesh`, `+0x10c8 value_15 materials`.

## 3. Check against Fortissimo (Hero_Piper_Fortissimo_Zone)

| | `\Zone Ground Mesh` | `\Zone Boder Mesh` |
|---|---|---|
| bytes_1 | 1 (locator; obj_3 ignored) | 1 |
| locator target / orient | empty (entity root) / **2** (dir 0,0,1 → world axes) | empty / **2** |
| pos mode, vec3 | 0 | 1, vec3 **linked to `[3d graphic object] Zone Ground Mesh`** (key 0x13324d47 = its node world position) |
| u32 +0x280, f32 | **1**, f32 ← `Fx Scale Selector` = Radius 5 | 0 (f32 1 unused) |
| transform P4 | R (0, 0.785398, 0), S (1, 0.5, 1) | T (0, 0.5, 0), R.y ← Angle Value, S (5 ← selector, 2, 5 ← selector) |
| GO scale (bytes_6[1], value_10) | uniform, **2** | uniform, 1 (no scale node) |
| **world** | S(2)·S(1,0.5,1)·Ry45·5I → axes (10, 5, 10) | S(5,2,5)·Ry(θ)·T(0,0.5,0) + ground pos |
| DecalCube ±0.5 / ring r = 1 | half-extent **5 m** (height ±2.5 m) ✓ game | radius **5 m**, wall y −0.5…1.5 ✓ game |

## 4. What the preview should do

- `core/spawns._go_links` (and `projectile._node_frame` for nodes): evaluate a `bytes_1 = 1` locator exactly as
  `FUN_1406ea8a0` — target = `obj_4` node locator k[0] (empty = entity root), then orient k[3], pos mode k[1] with the
  vec3 k[2] (linked to a GO / node = that part's node WORLD POSITION, not a parent link), then **k[6] == 1 → uniform
  scale = f32 k[7]** (resolve the link; target scale dropped), then the groups. Never use `obj_3` when `bytes_1 = 1`.
- Drop the `radial` heuristic and the «`<- [3d graphic object] X` = parent» rule: with orient 2 the ring is not a
  child of the ground (no 45° + 45°, no y·0.5). The ring becomes one link: pos = ground position + (0, 0.5, 0),
  rot = Angle Value, scale = (5, 2, 5) — x / z from `Fx Scale Selector` (resolve the selector to its default entry
  Radius = 5 instead of the literal 1 cache).
- Add the GO's own mesh scale as the LAST factor of `MeshVis` (after all links, not inherited by parts that target
  the GO's position): `bytes_6[1]` ? `value_10` on all axes : `value_11..13`; clamp |s| ≥ 0.001. Ground →
  links scale (5, 2.5, 5) × 2 = (10, 5, 10).
- `bl/spawns._zone_meshes` / `_decal_template` need no special factor: the DecalCube (±0.5) stays 1:1 like the
  particle decals; `fx_locator` (ƒ marks on the ring's `Locator_0N`) inherits the corrected ring matrix.

## 5. Open

- What `FUN_1405d0310` resolves an EMPTY node-locator target to (entity root node assumed [inf]); whether a node /
  GO scene node at `comp+0x70` has a parent (zone root is identity-scaled, so the Fortissimo numbers do not depend on
  it).
- Whether an FxSetup / locator that targets a GO with a bone of its own mesh sees `S_go` (the mesh hangs on the scale
  child) — not needed for Fortissimo (the ring has no scale node).
- Orient 1 helpers `0x1404e5480` / `0x1404e2470` not decompiled (rare: 18 FxSetups).

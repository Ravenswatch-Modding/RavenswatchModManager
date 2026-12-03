# Ravenswatch VFX at runtime — how particles, trails and beams become vertices (Ghidra, 2026-11-25)

Companion of doc/VFX_FORMAT.md (file format, simulation). This file is the GROUND TRUTH for the preview geometry:
every formula below is read from the decompiled engine **[V-gh]** unless tagged **[inf]** (inferred) or **[?]**.
Addresses are for the analysed build (exe of 2026-10-12, project `ghidra/`); the installed exe is newer (2026-11-18),
the code paths are the same family but re-find VAs before patching anything.

Scripts: `tools/ghidra_geo/` — `run.sh <Script.java>` (env `GHIDRA_PROJECT_DIR` = a COPY of the project when another
session uses it), `Decomp.java` (DEC_ADDRS / DEC_OUT), `XRefs.java`, `Vft.java` (vftable dump / «which vftable holds
this address»), `RankByConsts.java` (functions by operand constants — found the quad builder), `ReadF32.java`,
`Disasm.java`; data checks `material_grid.py`, `survey_facing.py`, `survey_trail.py` (RSMM corpus + vfx_research
codec). Reproduce the key functions: `DEC_ADDRS="quad=0x1405af9d0,trail=0x1406168b0,beam=0x14045e4a0,init=0x1406175b0"`.

## 1. Pipeline (billboard particles)

1. Each frame `oI3dBillboardParticleRenderer` vftable 0x140f53788 slot 7 = **0x140627360** («submit»):
   - writes into EVERY particle `p+0x38 = uv_4c.x − 0.5`, `p+0x3c = uv_4c.y − 0.5` (renderer settings +0x4c / +0x50);
   - builds a 0x68-byte render record: +0x08 material, +0x10 → 4×4 matrix of the effect node (`(effect+0x10)+0x40`),
     +0x50 particle tank (oCParticleTank: array +0x90, count +0xb4, stride 0xa0), **+0x60 = renderer +0x48 = the
     facing mode** (RSMM `blend`), queued by 0x140590900;
   - or (game option «Global instantiation» on and < 50 particles) appends the particles to a shared batch per
     (material, mode) — 0x1405c96a0 transforms positions (point), axes A1/A2 (rotate + normalize, fallbacks
     (0,1,0) / (0,0,1)) and both sizes (× |matrix row Y|) into world space; flushed by 0x1405f1840 with an identity
     matrix. Same vertices either way.
2. Render pass: **0x1405f6b10** → 0x1405af650 (camera matrix, transformed into the record's space when the record
   matrix is not identity) → **0x1405af9d0 = the quad builder** (`oIParticleTankApiBuffer`, CPU). Instance data for the
   draw (World / InvWorld / Color, 144 B) = the record matrix. **No particle vertex shader exists**: the shipped VS are
   2D, DebugDraw*, Dt_CameraOffset, Dt_Water, Dt_Wind, Skinned, Static3D (+NormalDeform) — the quads are drawn with
   Static3DVertexShader.

### 1.1 Particle record (tank entry, 0xa0 B) [V-gh: 0x140617370, 0x1406175b0, 0x1405af9d0, effectors]
| off | field |
|---|---|
| 0x00 | position (simulation space: world, or node-local for `mode_6c` 1) |
| 0x0c | velocity |
| 0x18 | colour RGBA |
| 0x28 / 0x2c | **HALF size** x / y = `rand(range_80)·0.5` × \|frame row Z\| / \|frame row Y\| |
| 0x30 / 0x34 | scale x / y, reset to 1 every frame, × SizeRamp, × OrientWithSpeed |
| 0x38 / 0x3c | pivot − 0.5 (written by 0x140627360) |
| 0x40 / 0x44 | UV offset (UvRamp) |
| 0x48 / 0x4c | life left / life |
| 0x54 / 0x58 | 2D angle (rad) / angular velocity |
| 0x5c | flipbook frame (FLT_MAX = none) |
| 0x60 / 0x70 | custom channels 1 / 2 (RGBA; mesh renderer params) |
| 0x80 | random 0…1 (copied into every vertex; most likely the shaders' «UV2.x» random [inf]) |
| 0x88 | **axis A1** («up», init frame·q·Y) |
| 0x94 | **axis A2** («forward», init frame·q·Z; OrientWithSpeed overwrites it with normalize(velocity)) |

### 1.2 Particle axes A1 / A2 [V-gh]
- Frame at spawn (0x140618350): quaternion `color_f0` → matrix by 0x1404e2470 (rows = images of X, Y, Z under the
  ACTIVE rotation q), × effect matrix (world-space systems) — `vec_e4` offset is in effect space, not rotated by q.
- 0x1406175b0: `rate_90` is an `oCVec3ValueCompute` (mode at +0x98, six floats min xyz +0xa8.., max xyz +0xb4..;
  its Serialize 0x1404e2280 also copies min.x → +0xa0, max.x → +0xa4).
  mode 0: A1 = frame row Y, A2 = frame row Z, angle = rand(min.x, max.x);
  mode 1: q = Euler(rand(min, max)) by 0x1404e5a10 = **qz·qy·qx (Blender 'XYZ')**, A1 = frame·(q·Y), A2 =
  frame·(q·Z), angle = rand(min.x, max.x) again (a second draw).
- ForceOrient (0x140625450): A1 = M·(q·Y), A2 = M·(q·Z) with its own quaternion, M = the simulation-space matrix;
  «on start only» → only while life left == life.
- OrientWithSpeed (0x140624e20, `value_10` > 0): A2 = normalize(velocity) (fallback (0,0,1)); unless `flag_18`
  (static): scale x × \|v_world\|·`value_10`, scale y × `value_14`.
- CameraOffset (0x140626f70): copies its (x, y, z) into the tank +0xbc / +0xc0 / +0xc4.

## 2. The quad builder 0x1405af9d0 — all five modes

Camera matrix rows (in the particles' space): `Xc` (right) = m[0..2], `Yc` (up) = m[4..6], `Zc` = m[8..10]
(the normal of mode 0, toward the viewer [inf: right-handed]), `C` (eye position) = m[12..14].

```
for every particle p (sorted back to front by 0x1405bcf50):
    sx = p.halfsize.x * p.scale.x ;  sy = p.halfsize.y * p.scale.y          # HALF extents
    centre = p.pos + tank.camoff.x*Xc + tank.camoff.y*Yc
    e = normalize(C - p.pos)            (fallback (0,0,1))                    # toward the EYE POINT
    if tank.camoff.z != 0: centre += e * tank.camoff.z                        # CameraOffset: along e, not the view axis
    switch mode (record +0x60):
      0: R = Xc                    T = Yc                    N = Zc
      1: R = A2                    T = normalize(e × A2)     N = R × T        # axis along A2, turns to the eye
      2: R = normalize(A1 × e)     T = A1                    N = R × T        # cylindrical around A1
      3: R = A2                    T = A1                    N = R × T        # own axes, no camera
      4: R = normalize(A1 × e)     T = e × R                 N = R × T (= e)  # faces the eye, top toward A1
      (degenerate cross → R or T = (1,0,0))
    R *= sx ;  T *= sy
    if pivot != (0.5, 0.5):  centre += R*2*(pivot.x-0.5) + T*2*(pivot.y-0.5)  # BEFORE the angle; not rotated by it
    if angle != 0:  c, s = cos(angle), sin(angle)
                    R, T = c*R - s*T,  s*R + c*T                              # CLOCKWISE on screen, after scaling
    v0 = centre + R + T  uv (1, 0)      v1 = centre - R + T  uv (0, 0)
    v2 = centre - R - T  uv (0, 1)      v3 = centre + R - T  uv (1, 1)        # DirectX UV: v = 0 at +T (top)
    uv += p.uvoffset
    if p.frame != FLT_MAX:                                                     # flipbook, grid from the MATERIAL
        f = floor(p.frame); col = fmod(f, cols); row = floor(f / cols)
        uv = ((uv.u + col) / cols, (uv.v + row) / rows)                        # cols, rows = material +0x140 / +0x144
    vertex (22 floats, 88 B): rgba, N, uv, 0, position, p.random, 0, 0, R(rotated), 0, 1, 0
```
Consequences (all **[V-gh]**):
- **+R is u = 1, +T is the top of the picture.** Every mode keeps N = R × T toward the viewer, so the picture is
  never mirrored between modes.
- **Pivot**: the particle sits at **u = 1 − pivot.x, v = pivot.y** of the unrotated quad (x is mirrored compared with
  y — engine quirk; Speed_Lines `uv_4c` (0, 0.5) puts the particle at the u = 1 end). The pivot offset does not turn
  with the angle: the picture rotates about its own centre, which stays at a fixed offset from the particle.
- **Angle**: rotates the unit square first and the non-uniform size after it — corners =
  `centre + R̂·sx·(a·c + b·s) + T̂·sy·(b·c − a·s)`, a, b = ±1. With sx ≠ sy and an angle that is not a multiple of
  π/2 the quad becomes a parallelogram; at π/2 the rectangle keeps sx along R̂ and only the UV turns (so «mode 1 +
  π/2 = streak texture along the velocity» — 1040 emitters — is a UV turn, as the preview models it, but CLOCKWISE).
  Positive angle / spin = clockwise as seen by the camera, in every mode.
- Mode 1 is along **A2**, which is the velocity only when the part has OrientWithSpeed (886 of 1142 mode-1 parts);
  without it A2 is the frame Z axis (rotated by color_f0 / Euler / the node).
- Modes 2 and 4 use **A1** (frame·q·Y, i.e. the node's Y for an identity frame), not the world up.
- e is the direction to the eye POSITION (game camera ≈ 33 m away: within ~10° of the view axis near the hero).

### 2.1 Flipbook grid — in the material [V-gh + V-data]
`cols, rows` = u32 at oCMaterial +0x140 / +0x144, serialized by 0x14064afb0 (v ≥ 0xe) right before
`u8 (+0x14c), u8 1, u8 1, u32 (+0x154), u8 (+0x14d), lstr "shaders"` → in the file: the 8 bytes 16 bytes before the
length of the "shaders" string (`tools/ghidra_geo/material_grid.py`). All 1885 FX materials parse: 1×1 1390, 4×1 234,
2×2 223, 3×3 12, 2×1 9, 4×2 4, 1×4 4, 4×4 3, 12×1 2, 8×1, 1×2, 3×1, 6×1 (Star_Flipbook_01). Frames of 2159 / 2275
SubImageIndex users fit the grid; the rest index past it on 1×1 materials (the sampler wraps — same picture).
Row 0 is the TOP row (DirectX v), frames row-major. This replaces the aspect-ratio guess (VFX_FORMAT §3.7 «[?]»).

### 2.2 Worked example — Hero_Dash_Trail (the «dash trail turned the wrong way»)
Not a trail part: two billboard parts (`FX/Common_FX/Hero_Dash_Trail`), both local-space (`mode_6c` 1).
- **Speed_Lines**: mode 1, no OrientWithSpeed, identity frame → A2 = node +Z (forward); velocity (0, 0, 5.56),
  spawn at (0, 0, −1); size 4 (half 2), SizeRamp scale 0.5 → sy half 1; pivot (0, 0.5); angle 0.
  Game: centre = P − 2·R̂ → the quad spans **P − 4 m·Z … P** (behind the particle), u = 1 (thick end of
  Speed_Lines_02) at the particle — speed lines stream BEHIND the hero.
  Preview today: grid shifted by (0.5 − px) = +½ → spans **P … P + 4 m·Z**, thick end 4 m AHEAD → the whole
  effect points forward through the hero (a 180° flip along the dash). Measured in Blender (smoke test, frame 3):
  preview quad z ∈ [−0.25, 3.75] m, patched [−4.25, −0.25] m.
- **Speed_Lines 02**: mode 2, color_f0 = 90° about X → A1 = node +Z; SizeRamp scale 50 on Y → thin streaks
  2.75–3.5 m long; pivot (0.5, 0) (particle at the top end); ring of radius 0.5 around the dash axis.
  Game: T = A1 = forward → three thin lines along the dash, trailing back from the ring. Preview today: T = world up
  → the streaks stand VERTICAL, hanging 2.8 m down from the particles (rotated 90°).
Both errors come from the preview, not from the data or the attachment.

## 3. Mesh particles (oI3dMeshParticleRenderer, 0x1406280e0) [V-gh]
- Matrix (0x1405b12a0): rows `[A1 × A2, A1, A2, position]` × effect matrix (identity frame = identity matrix).
- **Spin**: if renderer `vec_48` ≠ 0 and angle ≠ 0: M = Euler_XYZ(angle·vec_48) (0x1404e25b0, active, X first) applied
  in the particle's LOCAL frame before the axes (row-vector `S·M`). 1061 mesh emitters have vec_48 (0,1,0) with a
  non-zero angle / spin, 162 (0,0,1), 117 (1,0,0), ~200 others.
- Scale: X × 2·halfsize.x·scale.x·tail.x, Y × 2·halfsize.y·scale.y·tail.y, Z × 2·halfsize.x·scale.x·tail.z
  (`tail` = renderer +0x90..0x98 — the codec's `tail` is the mesh scale, verified).

## 4. Trails [V-gh]
Objects: trail emitter (point 0x140f54950 / stick 0x140f54d38) → head record + `oCTrailTank` (points 0x54 B).
- **Emitter start 0x140599bf0** / 0x14059a800 (field names = engine offsets of `oC3dTrailEmitter*Settings`):
  `value_18` → point **life** (tank +0x48, head remaining life), `value_20` → **width** (head +0x3c / +0x40),
  `value_1c` → **min distance** between points (head +0x64, squared test), `mode_24 == 1` → U along the path
  (tank +0x5c), `value_28` → metres per U repeat (tank +0x58), `offset` → head = node matrix × offset (0x140610a70).
  (The preview took value_18 as width and value_1c as life.) Basic_Trail_Light: life 0.5 s, step 1 m, width 0.4 m.
- Point update (0x1406115d0): head = node·offset each frame; direction = normalize(head − point[n−2]) when the move
  > 0.05 m; the second-to-last point gets the central difference normalize(p[n−1] − p[n−3]) (0x14038fd30); append
  (0x14059ae50) when \|head − p[n−2]\| > min distance, else the last point follows the head; max count → oldest dropped;
  U (mode 1) of a new point = U(prev) + distance / value_28 — the texture is nailed to the path.
- Stick emitter (0x140611050 / 0x140610f50): direction = node-rotated `stick` vector; `flag_4c` → tank +0x5d.
- Effectors use **t = age / life** (1 − remaining / life): SizeRamp width = value_58·curve(t)·base (0x1406125a0),
  ColorRamp rgba = ramp(t) (0x140611ab0). t = 0 at the head.
- **Ribbon (0x1406168b0)** for each point P with remaining life r, width w, direction d:
  ```
  side = tank.stick ? d (as stored: the rotated stick vector, NOT normalized → |stick| scales the width)
                    : normalize(c × d)   (fallback renderer +0x34)
  c    = renderer flag_50 ? camera Z axis (0x14045d0d0, every frame)     # 163 / 180 simple, 85 / 101 smooth
                          : renderer vec3_54 (0x14045d200; (0,1,0) → a FLAT horizontal ribbon)
  U    = tank.u_by_path ? p.U (distance / value_28) : r / life            # 1 at the head → 0 at the tail end
  vA   = P + side·w/2  uv (U, 1)      vB = P − side·w/2  uv (U, 0)        # (+ UvRamp offsets)
  alpha = colour.a × tank+0x50 × p+0x34
  ```
  Dead points (r ≤ 0) are skipped; the tail end is interpolated to exactly r = 0. Smooth renderer (0x14045d6a0)
  resamples the points along a precomputed spline, lerping the other fields, then builds the same ribbon.
  Trail effect `mode_68` 0 → emitters get the node matrix, 1 → identity (0x140599300).

## 5. Beams [V-gh]
- Points (0x14062b800 → Bézier 0x1404b84a0): position, tangent d, width = emitter `width`, colour = emitter RGBA,
  arc length; `smooth_28` ≠ 0 → control points lag (0x14062bd80).
- Billboard beam renderer: c = camera Z (0x14045e380, always), ribbon 0x14045e4a0:
  `side = normalize(d × c)` (fallback camera X), `vA = P − side·w/2 uv (s, 1)`, `vB = P + side·w/2 uv (s, 0)`,
  `s = arc / total length` or `arc / L` when the beam's tiling flag (+0x38 / +0x3c of the beam object) is set
  [source field not traced; likely emitter `mode_10` / `value_14` — inf].
- Mesh beam renderer (47 parts, tube with `sides_48`): not read.

## 6. Our preview vs the engine — discrepancies, ordered by impact
(code: `addon/rw_mod_studio/bl/vfx_modules.py` = VM, `core/vfx.py` = X, `core/vfx_stack.py` = VS, `bl/vfx.py` = BV.
A patch was proposed for items 1–5, 7 (smoke-tested in Blender 5.2 on a scratch copy of the add-on, not on the repo,
tests not run); it was a temporary scratch file and is not kept.)

1. **Pivot x mirrored** — VM `_b_sprite`: grid Translation `(0.5 − px, py − 0.5)`. Engine: particle at u = 1 − px.
   Fix: centre = P + R̂·sx_full·(px − ½) + T̂·sy_full·(py − ½), applied to the POINT (not rotated by the angle).
   Affects every sprite with px ≠ 0.5: dash speed lines (Hero_Dash_Trail — the reported bug), flames / streaks with
   0.8–0.9 (mode 1 + π/2: flames drawn hanging backwards), spikes with 0 / 1.
2. **Modes 2 and 4 use the world up instead of A1** — VM `_facing` `world_up = (0,1,0)`. Fix: A1 =
   rotate((0,1,0), rw_euler) (rw_euler already = node ∘ frame ∘ Euler). Every part with a non-identity color_f0 /
   Euler (351 emitters are 90° about X): Speed_Lines 02 of the dash, ground sparks, the Piper note when its node is
   tilted.
3. **Mode 3 basis wrong** — VM `_facing` uses Euler(rw_euler) on the XY quad (u = frame X, normal = frame Z).
   Engine: R = A2 = frame·Z (u), T = A1 = frame·Y (top), normal = frame·(−X). Fix: R/T as in §2 (or rotation ∘
   R_y(−90°)). 402 parts; the common ground rings (Euler X 0…2π, Z −π/2: 195 emitters, warning rings / glows) lie
   FLAT in the game and stand vertical in the preview.
4. **Angle direction** — VM `_facing` (AxisAngle +Z, +rw_angle) and BV `_uv_turn` (picture turned counter-clockwise).
   Engine: positive angle / spin = clockwise, applied to the unit square before the size. Fix: corners as in §2
   (VM patch: one instance matrix [R̂·sx·c − T̂·sy·s, R̂·sx·s + T̂·sy·c, N, centre] via Combine Matrix + Set Instance
   Transform; rw_uvang / `_uv_turn` become unnecessary). Visible on every spinning sprite (reversed spin) and on fixed
   angles (mode 1 + π/2 streaks point the other way along the velocity).
5. **Mode 1 axis** — VM `_facing` `along` always uses the velocity. Engine: A2 = velocity only with
   OrientWithSpeed; otherwise frame·Z. Fix: Stretch by Speed marks `rw_ows`; sprites use normalize(vnow) only then.
6. **Mesh particles ignore the 2D angle / spin** — VM `_b_mesh` rotation = Euler(rw_euler) only. Engine: local spin
   Euler_XYZ(angle·vec_48) before the particle axes. Fix: parse renderer `vec_48` (X `_particle_part`, mesh renderer)
   into a «Spin Axis» input of Render · Mesh; rotation = RotateRotation(Euler(rw_euler), Euler(rw_angle·axis), LOCAL).
   ~1500 mesh emitters (debris, rings, slashes with random yaw). Not in the patch.
7. **Trail fields** — X `_trail_part`: width = value_18 and life = value_1c are wrong. Fix: width = `value_20`,
   life = `value_18`, `value_1c` = min point spacing, U = remaining / life (1 at the head; the preview's rw_u is
   0 at the head → texture mirrored) or, for `mode_24` 1 (231 / 261 point emitters), U = path length / `value_28`
   (patch: input «U Tile», Accumulate Field over the baked motion). Width / colour over the trail by age are right.
8. **Trail facing variants** — VM `_b_trail` always camera-facing. Engine: renderer `flag_50` 0 (33 renderers) →
   side = normalize(vec3_54 × d) — a flat ribbon on the ground for (0,1,0); stick emitters with `flag_4c` (20) → side =
   node-rotated stick vector (a sword-swipe sheet whose width scales with \|stick\|). Not in the patch.
9. **Flipbook grid** — BV `_grid_of` / X `frame_grid` guess the atlas from the picture's aspect. Engine: material
   +0x140 (§2.1, `material_grid.py`). The guess matches 4×1 / 6×1 strips; it cannot know 3×3 / 2×2 vs 4×4 etc.
   Not in the patch (one call in `BV.add_emitter` where «Grid X / Y» is filled).
10. **Eye point vs view axis** — VM `_facing` / patch use Back for e (modes 1, 2, 4) and Camera Push. Engine:
    normalize(eye − particle). Kept deliberately (a close viewport would turn sprites while panning); exact
    emulation = a virtual eye at the game distance (~33 m) behind the view target. Low impact.
11. Beams match (side = d × camera Z, V = 1 on the −side, U = arc fraction); missing: per-metre U tiling flag, mesh
    beams, UvOffset / RandomOffset / Oscillation (VFX_FORMAT §5).

Tests to update with the patch (tools/test_vfx.py): «Velocity — X axis along the velocity» (now needs Stretch by
Speed in the stack, otherwise frame Z), «angle 0.3 in Vertical / Upright» (magnitude unchanged, direction
reversed), instance rotations read with `matrix_world.to_quaternion()` (instance matrices now carry the sizes and,
for sx ≠ sy with odd angles, a shear).

## 7. Still unknown / not verified
- Handedness: formulas are exact in engine coordinates; the preview maps game → Blender by a rotation (util.C), so
  they hold there if the game world is right-handed as the mesh import assumes. Only the ribbon/beam V side and the
  mode-0 normal would flip if the camera's Z row pointed forward — check one asymmetric trail texture in game.
- Trail renderer `flag_48` (passed to the vertex allocator 0x1404c8c90) [?]; trail max point count source [?].
- Beam U tiling source fields [inf]; mesh beam renderer; sub-particle and trail-per-particle renderers not read.
- Which vertex input the shaders call «UV2» (probably float 13 = particle random) [inf].
- Nothing here was checked against game screenshots.

## Appendix: addresses (exe 2026-10-12)
Billboard: submit 0x140627360 (vftable 0x140f53788 slot 7), queue 0x140590900, batch add 0x1405c96a0, batch flush
0x1405f1840, pass 0x1405f6b10, camera→record space 0x1405af650, **quad builder 0x1405af9d0**, depth sort 0x1405bcf50,
corner UVs 0x1412f1b90 (1,0 · 0,0 · 0,1 · 1,1), axis fallbacks 0x1412ef948 (1,0,0) / 0x1412ef958 (0,0,1) /
0x1412ef970 (0,1,0), settings Serialize 0x140627630. Particle: spawn 0x140618350, init 0x140617370 / 0x1406175b0,
quat→matrix 0x1404e2470, Euler→quat 0x1404e5a10, Euler→matrix 0x1404e25b0, Vec3ValueCompute Serialize 0x1404e2280,
OrientWithSpeed 0x140624e20, ForceOrient 0x140625450, RandomOrient 0x140625ba0, CameraOffset 0x140626f70,
SizeRamp 0x14061f1c0. Mesh renderer 0x1406280e0, particle matrix 0x1405b12a0. Material Serialize 0x14064afb0 (grid
+0x140). Trail: emitter start 0x140599bf0, head/tank 0x14059a800, emitter update 0x140610a70, point 0x1406115d0,
stick 0x140611050 / 0x140610f50, tangent 0x14038fd30, append 0x14059ae50, SizeRamp 0x1406125a0, ColorRamp
0x140611ab0, renderer init 0x14045d200, camera axes 0x14045d0d0 (smooth 0x14045d490), ribbon 0x1406168b0, smooth
resample 0x14045d6a0, effect update 0x140599300. Beam: update 0x14062b800, points 0x14062bfe0, billboard beam camera
0x14045e380, ribbon 0x14045e4a0.

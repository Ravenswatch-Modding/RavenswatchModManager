# Hero locomotion at runtime: walk / run / strafe (Ghidra, 2026-11-25)

How the engine plays a hero's movement clips: the three «Move\…» component classes
(`oCEntityCpntTwoSpeedAnimaticSettings`, `…QuadDirAnimaticSettings`, `…QuadDirTwoSpeedAnimaticSettings`), the anim-tree
nodes they build, the values `Move\Move Locomotion` (oCEntityCpntCharacterLocomotion) feeds them, and how Piper switches
to strafing. Tags: **[V-gh]** read from decompiled code / disassembly, **[data]** read from game data, **[inf]**
inferred. Addresses = analysed exe of 2026-10-12 (project `ghidra/`; scripts `tools/ghidra_loco/`); re-find them by
RTTI vftables before using them on a newer exe. Game axes: Y up, hero faces +Z, his left is +X; heading = atan2(x, z)
(grows toward the hero's left). NOT verified in game (no captures yet).

## 1. Result in short

- **Layout** (after the common anim-node head ref_2 player, ref_3 start-ratio ref, bytes_4 = random start + blend-in
  time + blend curve, obj_5 inline cinematic) [V-gh]:
  - TwoSpeed: `value_6` play speed, `value_7` walk→run blend target, `bytes_8` = u8 loop, f32 **blend time** (0.2 s →
    the blend moves 5 /s), res walk, res run, f32 (read, never used).
  - QuadDir: `value_6` **angle** target (rad), `value_7` play speed, `bytes_8` = u8 loop, f32 **angle rate** (2π rad/s),
    u32 4 + res F, B, L, R, f32 (unused), f32 speed multiplier (1.0).
  - QuadDirTwoSpeed: `value_6` play speed, `value_7` angle, `value_8` blend target, `bytes_9` = u8 loop, f32 angle rate
    2π, f32 blend time 0.2, u32 8 + res walk F, B, L, R, run F, B, L, R, f32, f32 (unused).
  - No walk/run speed thresholds live in these components: they get ready numbers through links (below).
- **Blend math** [V-gh]:
  - QuadDir: the angle a (smoothed toward the target at ≤ 2π rad/s) picks the PRIMARY clip = nearest axis (|a| ≤ 45° F,
    45–135° L for a > 0 / R for a < 0, beyond B) and the SECONDARY = the neighbour on a's side; pose = lerp(primary,
    secondary, w), **w = |a − axis| / 90°** (linear in angle, 0.5/0.5 on a diagonal; only two clips ever). The secondary's
    time is set to the primary's time in SECONDS every frame (no normalisation); both advance at the same speed.
  - TwoSpeed: pose = lerp(walk, run, b); b moves linearly toward the target at 1/blend_time per s. Phase sync by
    NORMALISED time: the clip with the larger weight leads (b ≤ 0.5 → t_run = t_walk / d_walk · d_run, else the
    reverse). Clip rates = D / d_clip with D = lerp(d_walk, d_run, b) (exactly as coded, see §4.2), all × play speed.
  - QuadDirTwoSpeed = TwoSpeed over two QuadDir nodes (walk set, run set): normalised sync between their primary clips,
    and the leading set's current angle is copied into the other set.
- **Values from `Move\Move Locomotion`** (read keys, vft[13] 0x14080f790) [V-gh]: 0x0FADA4BC angle = heading(velocity) −
  heading(facing) wrapped to ±π (+ = moving to the hero's left); 0x0FADA4BD play speed = speed / lerp(walkAnim, runAnim,
  b) / mesh scale; 0x0FADA4BE b = (speed − walk) / (run − walk) (1 when run − walk ≤ 1e-7); 0x0FADA4BA / BB walk / run
  speed. Speed lives in [walk, run]; Pad Steering sets the target: stick ≤ 0.6 → walk, 0.6…0.95 → linear, ≥ 0.95 → run.
  Hero_Common: walk 2 m/s, run 7, walk-anim 2, run-anim 7 → clips play at their natural rate (play speed 1) at any
  stick; buffs (Move Speed Ratio) and the mesh scale change the rate.
- **Player and switch** [V-gh + data]: every move animatic plays on `Hero_Common\Base\Base Move Anim Player`
  (oCEntityCpntAnimPlayerSettings; only the anim-node head, no own fields): Play(node) pushes the node onto the
  player's multi-blend list with rate 1 / blend-in (0.2 s) through the blend curve. Locomotion activates its
  `Move\Locomotion Move Selector` while moving; the selector activates the first state whose condition is true and
  re-picks when a condition changes. Piper: `State Strafe Locomotion Move` (activates `Strafe Move Anim`, holds
  `Base\Default Attack Look At`) if `Ability Common\Is Move Attacking Condition` (Basic Attack OR Primary OR (Trait AND
  strafe) state on), else `State Default Locomotion Move` (Default Move Anim). Facing during strafe = the aim: Piper's
  `Move Use Look At Condition` → locomotion uses `Move LookAt Direction Selector` (aim, Dt Hero Controller key
  0x0FD283D3) as facing, turns the body to it and computes the angle against it.
- **Unknown**: what the trailing f32s mean (Serialize reads them, no code reads them back); how the inline cinematic
  (footsteps) is timed on a blended node; whether a re-activated loop keeps its phase (node flag +0x80); the
  D / d rate rule looks inverted but is what the code does — check in game.

## 2. What a mod / preview needs

### 2.1 Preview in Blender, like the game
Reference code: `tools/ghidra_loco/loco_sim.py` (pure Python; every function cites its engine address).
1. Inputs: move direction (stick), stick strength (or speed), facing (Default Move: facing = velocity → angle 0; strafe:
   facing = aim), buffs (Move Speed Ratio, 1 = none).
2. Speeds: walk / run = Walk / Run Locomotion Speed Selector × ratio; target speed = `pad_target_speed(stick)`;
   during a move-attack the run speed is `Attack Move Speed Default` (Piper 2, Merlin 2) and equals walk.
3. Default Move (TwoSpeed): b = (speed − walk)/(run − walk) (Merlin: his own `Move Speed Lerp Selector`, see §6), node
   speed = speed / lerp(walkAnim, runAnim, b) / mesh scale; feed `TwoSpeed.update(dt)` → weights and clip times.
4. Strafe (QuadDir / QuadDirTwoSpeed): angle = `move_angle(facing, velocity)`, smoothed at 2π rad/s by the node; weights
   from `quad_pick`; blend target and speed from the component's links (Piper strafe: speed literal 1, blend from the
   buff formula = 0 without buffs → walk clips at natural rate).
5. Pose = per-bone lerp (translation / scale) and slerp (rotation) by the weights — two clips for QuadDir, up to four for
   QuadDirTwoSpeed (two directions × walk/run); Default ↔ Strafe switch = 0.2 s crossfade (blend curve of bytes_4).
6. Move the hero along the velocity; Default Move turns the body toward the velocity (spring 8π rad/s max, §5.3),
   strafe keeps it on the aim.

### 2.2 Replace the clips
- Slots are plain resources (lstr "3D" + lstr `Characters\…\X.fbx`) inside `bytes_8` (TwoSpeed, QuadDir) /
  `bytes_9` (QuadDirTwoSpeed) in the order of §3. A swap changes the object length → write the field anew (like
  core/entity.swap_clip, which handles only one .fbx of a plain animatic; RSMM `animatic_clip` refuses non-Animatic
  classes) — a new own step «replace slot N» is needed [inf].
- A new clip must be in the hero's preload cache (`Definitions/Heroes/<Hero>….herodef.UsedRscCache.ot`, line
  `3D|<ref>|oCAnimation`; `loco_data.py` shows which caches hold each slot) — the add-on's cache_lines.json does it.
- Durations matter: TwoSpeed / QuadDirTwoSpeed sync walk ↔ run by normalised phase (any lengths work); QuadDir syncs
  directions by absolute seconds → give the four direction clips of one set the SAME length (all game sets do).

### 2.3 Strafe for Merlin while move-casting (user decision 2026-11-25)

> Not planned for now (requested 2026-11-25: do not touch Merlin - this is a Blender add-on, not a Merlin mod). Kept as the worked recipe for the add-on's generic "add strafe to a hero" tool (PLAN.md, "Walking").
State of play [data]: Merlin has only `Move\Default Move Anim` (TwoSpeed: Merlin_Walk_Loop 1.133 s, Merlin_Run_Loop
0.8 s); his `Move\Locomotion Move Selector` is his own override with one entry (Default Locomotion Move); his
`Move\Is Move Attacking Condition` is one literal False test, but everything around it is wired: `Run Locomotion Speed
Selector` (→ Attack Move Speed 2 m/s), `Move Use Look At Condition` (cinematic OR Is Move Attacking), `Move Speed Lerp
Selector` (→ `Move Attack Anim Lerp Operation`, the same buff formula as Piper's), an unused `Move\Strafe Move Lerp
Operation`. MerlinGauntletEdition (gen_merlin `move_cast`) already makes the tester read its «GW Move Cast» state
(held by the move-cast spells), sets the per-spell move speed, and clones Piper's `Move LookAt Direction Selector`
(aim when move-attacking) — so during a move-cast the locomotion ALREADY faces the aim and publishes the strafe angle
(key 0x0FADA4BC); only the 4-direction legs are missing: Merlin walks forward-clip sideways/backwards.

What to add (all in Hero_Merlin.entity, no other hero touched):
1. Clips: Merlin has no Back / Left / Right walk (or run) clips — author them (RW Mod Studio; Piper's are rig family B,
   Merlin A → retarget or hand-make). Same length per set (§2.2). Cache lines into Merlin's preload cache.
2. Component: clone Piper's `Move\Strafe Move Anim` (QuadDirTwoSpeed, 8 slots, no cine-blocs) — or `Move\Strafe Walk
   Anim` (QuadDir, 4 slots; its FMod cine-blocs point at Piper's parts → drop / re-point them) — into Hero_Merlin
   (cross-file `EntityFile.clone(source=piper)`, as gen_merlin does for the look-at selector). Its links: ref_2 Base
   Move Anim Player and the angle link (Hero_Common `Move\Move Locomotion`, 0x0FADA4BC) are Hero_Common parts → stay
   valid; `value_8` → Piper's `Strafe Move Lerp Operation` dangles → re-link to Merlin's own `Move\Strafe Move Lerp
   Operation` (same formula) or a literal. Then the slot step of §2.2 for the 8 (4) clips. `value_6` speed: Piper uses
   literal 1 (clips at natural rate at 2 m/s); with faster move-casts link it to Move Locomotion 0x0FADA4BD instead.
3. State: clone Piper's `Move\State Strafe Locomotion Move` together with the component (the clone re-wires `activates`
   to the copy); its `while_active` `Base\Default Attack Look At` (Hero_Common, aim Look At) is optional — the locomotion
   look-at already turns the body to the aim at up to 8π rad/s.
4. Selector: prepend to Merlin's `Move\Locomotion Move Selector` the entry «strafe state if move-casting». RSMM
   `add_selector` (prepend_selector_entry) accepts a State / Value / GetValue condition, not a Tester → use the «GW
   Move Cast» state (key 0x0FD2832A); Piper's form (Tester `Is Move Attacking Condition`, key 0x103B05AF) needs a raw
   write. The selector re-picks on its own when the condition flips; the player crossfades over the clone's blend-in.
   GUID pitfall (kb merlin_1): a ref to a part that Merlin OVERRIDES must carry the BASE part's GUID.
5. Upper body stays as it is: move-cast spells play on `Base\Top Move Anim Player` with `Base\State Anim Split Enable`
   held, and `Base\Move Split Layer` mixes Top Move over Base Move (legs = the new strafe component).
6. Footsteps: Default Move Anim fires its footstep / cloth FMod events from its inline cinematic; the clone has none →
   no footsteps while strafing unless blocs are added (timing rule unknown, §8).
RSMM capability check [V: ref clone `_ref/RavenswatchModManager` aa038fb]: `kind = "ability"` (hero_abilities) refuses
every `clone`; `kind = "entity"` refuses cross-file clones (`from`); only a custom hero (`kind = "hero"`) clones across
files. The project route is the raw override: gen_merlin / the add-on's `anim/entity_steps.json` run `ability_edit`
steps (`clone` with `from`, `link`, `add_selector`) + own steps on the raw file, + cache_lines.json. No RSMM op swaps
the clip slots of these classes.

## 3. Data layout and values

Serialize: TwoSpeed `0x1407b1dd0` (settings vft 0x140f87b90 slot 3), QuadDir `0x1407aba40` (vft 0x140f88240, version key
0x0FAD84CA), QuadDirTwoSpeed `0x1407ac660` (vft 0x140f84d38, key 0x0FB0A4EC); common head `0x1407a65e0`
(oIEntityCpntAnimNodeSettings «Anim Node»: m_oAnimaticPlayer +0xf8, m_oAnimaticStartRatioRef +0x138,
m_bRandomStartTime +0x178, m_fBlendDuration +0x17c, m_oBlendCurve +0x180 — reflection names) + obj_5 = inline
oCCinematic (+0x1d0). Defaults from the settings constructors 0x1407b1c80 / 0x1407ab930 / 0x1407ac530. [V-gh]

| class (size) | field | offset | meaning |
|---|---|---|---|
| TwoSpeed (0x420) | value_6 | +0x2a0 | f32 play speed (default 1) |
| | value_7 | +0x320 | f32 walk→run blend target (default 0) |
| | bytes_8 | +0x3a0 u8 / +0x3a4 f32 / +0x3a8 res / +0x3e0 res / +0x418 f32 | loop (1) / blend time (0.2) / walk / run / unused (0) |
| QuadDir (0x4a0) | value_6 | +0x328 | f32 angle target, rad (default 0) |
| | value_7 | +0x2a8 | f32 play speed (default 1) |
| | bytes_8 | +0x3a8 u8 / +0x3ac f32 / +0x3b0 u32 + 4 res / +0x490 f32 / +0x2a0 f32 | loop / angle rate (2π) / F B L R / unused / speed multiplier (1) |
| QuadDirTwoSpeed (0x600) | value_6 / 7 / 8 | +0x2a0 / +0x320 / +0x3a0 | play speed (1) / angle (0) / blend target (0) |
| | bytes_9 | +0x420 u8 / +0x424 f32 / +0x428 f32 / +0x430 u32 + 8 res / +0x5f0 f32 / +0x5f4 f32 | loop / angle rate / blend time / walk FBLR, run FBLR / unused ×2 |

A res = lstr type («3D») + lstr path; slot 0x38 bytes in memory (+0x30 = loaded oCAnimation*, duration at +0x78).
«unused» = no reader in 0x1407a0000–0x1407d0000 / 0x140630000–0x140640000 besides Serialize and the constructor
(`FindDisp.java`).

Parsed (`loco_data.py`) [data]:
- Piper `Move\Default Move Anim` (TwoSpeed, Piper's override): blend-in 0.2 s, value_6 ← Move Locomotion BD, value_7 ←
  BE, loop 1, blend time 0.2, walk `Piper_Walk_Flute_lowered_Front` 1.0 s, run `Piper_Run_Flute_Lowered` 0.8 s;
  cinematic 1.0: Footstep 0.2 / 0.601, Foley Cloth 0.247 / 0.65.
- Piper `Move\Strafe Move Anim` (QuadDirTwoSpeed): blend-in 0.2, value_6 literal 1, value_7 ← BC, value_8 ← `Strafe Move
  Lerp Operation` = (Run Locomotion Speed Operation − Run Locomotion Speed Selector) / (Default Run Speed − Default
  Walk Speed) = buff-added speed / 5, loop 1, angle rate 2π, blend time 0.2; walk `Piper_Walk_Flute_lowered_
  Front/Back/Left/Right` 1.0 s, run `Piper_Run_Flute_Attack_Front/Back/Left/Right` 0.8 s; no cinematic.
- Piper `Move\Strafe Walk Anim` (QuadDir): value_6 ← BC, value_7 ← BD, loop 1, rate 2π, the four walk clips, speed
  multiplier 1; cinematic 1.0 with 3 FMod blocs. No state activates it (legacy) [data].
- Merlin `Move\Default Move Anim` (TwoSpeed): blend-in 0.15, value_6 ← BD, value_7 ← `Move Speed Lerp Selector`
  (move-attacking → `Move Attack Anim Lerp Operation`, else BE), loop 1, blend time 0.2, `Merlin_Walk_Loop` 1.133 s,
  `Merlin_Run_Loop` 0.8 s; cinematic 1.133: Foley Cloth 0.176 / 0.564, Footstep 0.23 / 0.636.
- Kintaro (bear) `Move Quad Dir Two Speed Anim`: angle = Smooth Value of clamp(6 × BC, −3, 3) → a sidestep lean while
  turning; walk F = B = `Bear_Kintaro_Walk_Loop`, L/R side clips; run likewise.

## 4. Runtime: components → anim-tree nodes

### 4.1 Components [V-gh]
Runtime classes (vftables): TwoSpeed 0x140f86d58, QuadDir 0x140f84c08, QuadDirTwoSpeed 0x140f85c18 (base
oIEntityCpntAnimaticNode, runtime size 0x1a0). Slot [5] init: creates value links and the embedded blend node —
TwoSpeed node at component +0x1c0 (0x1407b2020), QuadDir node at +0x1c0 (0x1407abf40, clips via 0x140632fc0),
QuadDirTwoSpeed node at +0x1d0 with QuadDir sub-nodes at +0x298 (walk) and +0x400 (run) (0x1407acb90); copies loop to
every play node, angle rate to the QuadDir node(s), 1 / blend time to the blend rate. Slot [7] activate: installs
value-change callbacks and reads the current values — TwoSpeed value_6 → node speed (0x1407ac2a0), value_7 → blend
target (0x1407b2300); QuadDir value_6 → angle target (0x1407ac2a0), value_7 → both play-node speeds × the f32
multiplier (0x1407ac2b0); QuadDirTwoSpeed value_6 speed (0x1407ad090), value_7 angle of both sub-nodes (0x1407ad0a0),
value_8 blend target (0x1407ad0c0). Slot [28] start (0x1407a6360, shared): start time = 0, or random (bytes_4[0]), or
the ratio of the start-ratio ref's time; skipped for a loop when byte +0x80 is set [inf: resume]; then Player.Play
(node, m_fBlendDuration, m_oBlendCurve). [35] SetTime: TwoSpeed puts t on walk and t / d_walk · d_run on run.

### 4.2 oCAnimTwoSpeedBlendNode update `0x140633750` (vft 0x140f603e0) [V-gh, rates checked in the disassembly]
```
dA, dB = walk.duration, run.duration            (+0xd8 / +0x118 → oCAnimation +0x78)
if dA > 1e-7 and dB > 1e-7 and speed(+0x08) > 0:
    if b(+0x10) <= 0.5: run.t = walk.t / dA * dB   else: walk.t = run.t / dB * dA
    b = approach(b, target(+0x0c), rate(+0x14) * dt)          # rate = 1 / blend time
    lerp.weight(+0x24) = b
    D = (dB - dA) * b + dA
    walk.rate(+0x100) = D / dA ;  run.rate(+0x140) = D / dB    # play node: t += rate * dt'
    lerp.update(dt' = dt * speed)                               # pose = lerp(walk, run, b)
```
Play node `0x1406323b0`: t += rate · dt, wrap by the duration when looping. Lerp node evaluate `0x140631e80`: w ≤ 0 → A,
w ≥ 1 → B, else per-bone lerp(A, B, w) (`0x1406495f0`; a weighted variant per bone mask exists).

### 4.3 oCAnimQuadDirBlendNode update `0x140633110` (vft 0x140f5c2f8) [V-gh]
```
a = smooth(+0x08 target, +0x0c current, +0x10 rate, dt)       # 0x140634610: step ≤ rate·dt (≤ π), shortest arc
|a| <= π/4:        primary F,  w = |a| / (π/2),           secondary a >= 0 ? L : R
π/4 < |a| <= 3π/4: primary a > 0 ? L : R, f = (±π/2 − a)/(π/2), w = |f|, secondary F or B (the side a leans to)
|a| > 3π/4:        primary B,  f = wrap(π − a)/(π/2), w = |f|,  secondary f < 0 ? R : L
primary == secondary → w = 0
secondary.t = primary.t                                         # absolute seconds
lerp(+0x38).update(dt)                                          # pose = lerp(primary, secondary, w)
```
Clip slots +0x18 F, +0x20 B, +0x28 L, +0x30 R (= data order); the primary play node (+0xe8) keeps its time when its
clip changes. Sign: a = heading(velocity) − heading(facing), heading = atan2(x, z) → a > 0 = velocity on the hero's
left → Left clip [V-gh + axes].

### 4.4 oCAnimQuadDirTwoSpeedBlendNode update `0x1406333a0` (vft 0x140f5eba8) [V-gh]
Same as 4.2 with dA / dB = durations of the two QuadDirs' CURRENT primary clips; on sync it also copies the leader's
current angle (and target) into the follower; rates D / d go to both play nodes of each QuadDir; then lerp(walk set,
run set, b) — up to four clips at once.

### 4.5 Player and crossfade [V-gh]
`Base Move Anim Player` (oCEntityCpntAnimPlayer, vft 0x140f76d40; settings = only the anim-node head, Serialize
0x1407a8960 → 0x1407a5fd0). Play `0x1407a8c30` → multi-blend add `0x1406328e0`: blend time < 1e-7 → list cleared
(instant); same node on top → only its rate reset; else push {rate = 1 / blend time, weight 0, curve}. Update
`0x1406325e0`: the newest entry's weight grows rate·dt up to 1, entries under a full one are dropped; evaluate
`0x1406326c0`: chained lerp(previous pose, entry, curve(weight)). The player node is itself an input of `Base\Move
Split Layer` (AnimLayerNode: Main ← Base Move + masked Top Move, see CLAUDE.md «SPLIT LAYER»).

## 5. Character Locomotion (`Move\Move Locomotion`, Hero_Common)

### 5.1 Fields (Serialize 0x14080dbe0, version key 0x0F9F5038; runtime init 0x14080e9c0) [V-gh + data]
| field | settings → runtime | hero value | meaning |
|---|---|---|---|
| value_2 | +0x3f8 → +0x258 | ← Move Steering Selector (Pad Steering) | steering vec3 (desired − current velocity) / target speed |
| value_3 | +0x778 → +0x2f8 | ← Move LookAt Direction Selector | look direction while value_10 |
| obj_4 | +0x800 | 8π, 200π, π/2, 20, 1 | body-turn spring: max rad/s, max rad/s², slow-down angle, gain, snap |
| value_5 / 6 | +0x8e0 / +0x960 → +0x310 / +0x320 | 2 / 7 (Default Walk / Run Anim Speed) | clip reference speeds |
| ref_7 | +0x820 → +0x188 | Base\Character Mesh | its scale divides the play speed |
| ref_8 / 9 | +0x860 / +0x8a0 → +0x190 / +0x198 | Locomotion Idle / Move Selector | activated when stopping / moving |
| value_10 | +0x6f8 → +0x2e8 | ← Move Use Look At Condition | use value_3 as facing |
| value_11 / 12 | +0x178 / +0x1f8 → +0x1b0 / +0x1c0 | 2 / 7 (× Move Speed Ratio) | walk / run speed = speed clamp |
| value_13 | +0xf8 → +0x1a0 | 100 | acceleration per unit of steering along the velocity |
| value_14 / 19 | +0x2f8 / +0x378 | 20 / 4π | turn gain of the move direction / its max rad/s |
| value_15 / 16 | +0x4f8 / +0x578 | 0.5 / −0.5 | −0.5: «reverse» threshold of the along-velocity steering (0.5: no reader seen) |
| value_17 | +0x5f8 → +0x298 | ← Move Orient With Speed Selector (True) | turn the body to the velocity |
| value_18 | +0x678 → +0x2a8 | ← Behaviour Cinematic, key 0x0FD2833C (= OFF) | when false: angle = 0 |
| value_20 | +0x478 → +0x268 | False | pivot at max turn rate on reverse |
| bytes_21 | +0x7f8 | 01 | rotate the entity at all |
| value_22 | +0x278 → +0x1d0 | ← Pad Steering target speed (key 0x0FD285A5) | start speed |

### 5.2 Per frame [V-gh]
Update job «oCEntityCpntCharacterLocomotion - Locomotion update» 0x14080f9f0 → `0x14080fa40`: on the authority —
steering → `0x14080f810` (along = steering · v̂, perp = (v̂ × steering).y); look-at: value_10 true and value_3 ≠ 0 →
look heading +0x30c, flag +0x308; then the move job `0x140810000` (mode 2):
- speed = clamp(speed + along · value_13 · dt, walk, run); new heading = heading(v) − clamp(perp · value_14, ±value_19)
  · dt; velocity = speed · (sin h, 0, cos h).
- angle (BC) = value_18 ? signed angle(facing → previous velocity) : 0; facing = look heading if +0x308, else the
  entity's forward.
- body: look-at active and not cinematic → turn to the look heading; else value_17 → turn to the velocity heading; the
  turn runs through the obj_4 spring (`0x1404b23b0`, 0x140810af0).
- b (BE) and play speed (BD) as in §1. When byte +0x344 is 0 (non-authority replica [inf]) `0x14080fa40` derives b
  and BD the same way from |velocity| of the network data, and the angle comes from the network (vft[25]).
- `Move\Move Steering Selector`: cinematic → GoTo steering, else `Move\Move Steering` (Pad Steering).
Pad Steering (job 0x140807390 → `0x1408074a0`): t = clamp((|stick| − 0.6) / (0.95 − 0.6), 0, 1), target = lerp(walk,
run, t) (value_2 / value_4 = the Walk / Run Locomotion Speed Operations); steering = (dir · target − velocity) / target.
The 0.1 of bytes_5 is not read there.

### 5.3 Speeds where they live [data]
Hero_Common `Move\Default Walk Speed` 2, `Default Run Speed` 7, `Default Walk Anim Speed` 2, `Default Run Anim Speed` 7
(the selectors' literal 6 is only a fallback). `Walk / Run Locomotion Speed Selector` → `… Operation` = selector ×
`Base\Move Speed Ratio Replicate Value` (buffs). Overrides: Piper / Merlin `Run Locomotion Speed Selector` → `Attack
Move Speed Selector` (2) while move-attacking (Piper also Evasion speed); Piper `Run Anim Speed Selector` → 2 while
move-attacking. The «thresholds» are therefore just walk = 2 and run = 7 (× buffs); with walk = run (move-attack)
locomotion reports b = 1 and play speed = speed / walkAnim — which is why Piper / Merlin feed their own lerp
(buff-added speed / 5) to the strafe / Default Move blend.

## 6. Default ↔ Strafe switch (Piper) [V-gh selector + data]
- `Move\Move Locomotion` ref_9 → `Move\Locomotion Move Selector` (Piper override, 2 entries): `State Strafe Locomotion
  Move` if `Ability Common\Is Move Attacking Condition` (Tester, key 0x103B05AF), else Hero_Common `State Default
  Locomotion Move`. Selector start `0x14077ac60`: pick = first entry whose condition is true (`0x14077b290`), callbacks
  on every condition → queued re-pick (`0x14077afd0`).
- `Is Move Attacking Condition` = `State Basic Attack` on OR `State Primary Ability` on OR (`State Trait Ability` on AND
  `State Strafe Locomotion Move` on).
- `State Strafe Locomotion Move`: activates `Move\Strafe Move Anim`, while_active Hero_Common `Base\Default Attack Look
  At` (Look At TopDown ← Dt Hero Controller aim). `Move Use Look At Condition` = cinematic OR `Use Strafe Look At
  Condition` (= Is Move Attacking); `Move LookAt Direction Selector` = aim (0x0FD283D3) if that, else `Character_Common
  Base\Entity Node` forward (0x13324D4D).
- Other heroes: one entry (Default Locomotion Move); Kintaro's bear plays QuadDirTwoSpeed as its DEFAULT move;
  Hero_Alt_Form_Common adds an alt-form entry; Merlin: §2.3.
- Read keys of a generic part (base getter 0x140711590): 0x0FD2832A slot +0x18, 0x0FD2833C slot +0x38; RSMM / data:
  0x0FD2832A = on, 0x0FD2833C = off.

## 7. Who uses the classes (`loco_data.py --survey`, 2026-11-25) [data]
TwoSpeed 32 (every hero's Default Move, alt forms, Carmilla wings, Wukong Yin, RED cloak, Juliet / Romeo call and ult
loops with literal links, Sinbad), QuadDir 72 (standard ENEMY locomotion in NPC_Common: angle BC + speed BD; enemy
«Move Strafe» sets for wolves / thief assassin; Aladdin ult carpet lean via a Smooth Value; Ogre eye-beam aim), QuadDir
TwoSpeed 3 (Piper strafe, Kintaro bear ×2), LeftRight 1 (`oCEntityCpntLeftRightAnimatic`, a broom flight; node
0x140633b70: two side clips by the sign of a signed blend, |blend| as weight).

## 8. Unknown / to verify in game
- Trailing f32s (TwoSpeed +0x418, QuadDir +0x490, QDTS +0x5f0 / +0x5f4): no reader found.
- Cine-blocs on blended nodes: cinematic duration = the walk clip's length in all three heroes; the node's GetTime
  (TwoSpeed vft[30]) returns the RUN play node's time — footstep timing while running not derived.
- Restart vs resume of a loop on re-activation (byte +0x80 of the node), so whether Default → Strafe → Default keeps
  the walk phase.
- D / d clip rates (§4.2): mid-blend cycle is longer than both clips; matters only while b is between 0 and 1.
- value_15 (0.5) and the «reverse» job `0x14080fe80`.

## 9. Scripts (tools/ghidra_loco/)
- `run.sh <Script.java>` — headless, read-only; scripts from here, `../ghidra_geo` (Vft, Decomp, Disasm, XRefs) and
  `../ghidra` (DumpQwords …). Copy the project first when another session may use it.
- `FindDisp.java` — instructions with a displacement (`DISP=0x418,0x490`) in address ranges (who reads a field).
- `loco_data.py <hero main> …` — decoded move components (clips + durations + caches), states, selectors, testers,
  value selectors / operations around locomotion; `--survey` — all entities with these classes.
- `loco_sim.py` — reference implementation of §4–5 for the preview; `python3 loco_sim.py` prints a self-check.
Reproduce the decompiles: `DEC_OUT=… DEC_ADDRS="ts=0x140633750,qd=0x140633110,qdts=0x1406333a0,job=0x140810000"
GHIDRA_PROJECT_DIR=<copy> tools/ghidra_loco/run.sh Decomp.java`.

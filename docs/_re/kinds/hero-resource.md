# A hero resource (Carmilla's blood) and its life-bar gauge

For #542: a frame hero gauge that a hit fills. Read from the shipped data
2026-12-06 (static only, nothing tried in game yet).

## The resource is all entity data, in the hero file

Carmilla's blood lives in `Hero_Carmilla.entity.ot`, group `Ability Common`.
No native code, so a frame hero can have the same parts.

| Part | Class | Header flags | What it is |
|---|---|---|---|
| `Blood Max Default` | Value | 0x101 | 100 |
| `Blood Max Operation` | ValueOperations | 0x101 | Max Default × (1 + Passive Blood Reserve extra) |
| `Blood Max Operation Value` | Value | 0x101 | reads Max Operation (the life bar reads this) |
| `Event Blood Gain` | State | 0x10001 (event) | activates, in order: Gain Selector, Gain Multiplier Selector, Gain Operation Store, Current Store, Fx selector, `BLOOD_GAIN` UI event sender, heal tester |
| `Blood Gain Selector` | ValueSelector | 0x10001 | amount per source: one entry per impact event (`Event On Basic Attack Character Impact Finisher` → `Blood Gain Basic Attack Finisher`, ...), default `Blood Gain Default` = 2 |
| `Blood Gain Operation Store` | ValueOperations | 0x10001 | min(Max Operation, Current Store + Gain Selector × Gain Multiplier Selector) |
| `Blood Current Selector` | ValueSelector | 0x101 | Event Blood Gain → Gain Operation Store; Event Blood Actual Loss → Loss Operation Store; Event Blood Consume All → 0 |
| `Blood Current Store` | Value | 0x10001 | reads Current Selector |
| `Blood Loss Operation Store` | ValueOperations | 0x10001 | max(Current Store − Loss Selector, 0) |

Flag 0x10001 parts are evaluated when something activates them and keep that
result until the next time. 0x101 parts are evaluated live, every time they
are read. So the gain event first takes a snapshot of the amount, then of the
capped sum, then of the new current value.

A hit feeds it like this: the damage's impact event (one frame per enemy hit)
activates a tester (`Basic Attack Blood Gain Tester`) whose `on_true` is
`Event Blood Gain`. The gain selector still sees the impact event as on, so it
picks that source's amount.

### Operation ids

These come from the node class ids of the operations above. Add, subtract,
multiply and divide were already known (`talent_range.py`); min and max are
new:

| id | op |
|---|---|
| 0x17af9527 | add |
| 0x17af9539 | subtract |
| 0x17b29be2 | multiply |
| 0x17b29bec | divide |
| 0x17b29bee | **min** (Gain Operation Store caps at max) |
| 0x17b29bef | **max** (Loss Operation Store floors at 0) |

A node's operand is `u32 0, i32 child, Num`: `child` = -1 for a leaf, or the
object index of a nested `oCEntityCpntNodeSettings`.

## The gauge is in the life bar, a separate entity

The `Blood Gauge Ui` / `Blood_Gauge_Frame` parts in the hero file hang on a
`Character Specific Game Ui` that overrides `Character_Common\UI\...`, which no
shipped entity defines: probably left over. The gauge on screen is in
`GameUis\Common_Ui\Life_Bar_Hero_Carmilla.entity.ot`:

- `Blood Gauge Ui` (GaugeUi, desc `BLOOD_GAUGE`) on that file's `Character
  Specific Game Ui` (an override of `Life_Bar_Common\UI\Character Specific Game
  Ui`); its fill `value_21` = `Blood Current Ratio Operation` = Current ÷ Max,
  both read from the hero through get-value nodes (`[Value]
  Hero_Carmilla\Ability Common\Blood Current Store`, `... Blood Max Operation
  Value`).
- Glow, colour, graduation tiling and a `BLOOD_GAIN` listener are also in that
  file. The graduation tiling reads Max, and the length reads the Blood
  Reserve talent.

The hero picks its life bar by overriding `Hero_Common\Life Bar\Life Bar
Entity to spawn` (an `oCEntitySelectorToSpawnEntityCpntSettings`, two entries:
its own life bar and `Life_Bar_Hero_Peer`). Sun Wukong's life bar is the same
shape: a gauge reading `Hero_SunWukong\Life Bar\Character Specific Timer Ratio
Value` by get-value.

`hero_cook.satellites` already clones a life bar for a hero clone and renames
the names it reads. A frame hero has no base to clone from, so it needs a life
bar of its own.

## Built for a frame hero (`engine/hero_resource.py`)

1. Hero file: the parts above, written fresh under group `Resource <R>`
   (`<R> Max`, `<R> Current`, `<R> Gain Selector`, `<R> Gain Sum`,
   `<R> Gain Store`, `<R> Current Selector`, `Event <R> Gain`, `<R> Ratio`).
   There are no multiplier, loss or talent parts. The sum and the min are two
   operations rather than one nested node.
2. Each hit with `gain`: an entry in `<R> Gain Selector` (that hit's
   `Event <pre> Character Impact` → amount), and the impact event activates
   `Event <R> Gain` directly (Carmilla goes through a tester).
3. Life bar: `Life_Bar_Hero_Carmilla` copied as `Life_Bar_<hero>`, its strings
   renamed and its GUIDs restamped. Each get-value's `template` (the hero
   entity it reads) names the hero. Current and max read the hero's parts;
   draining, forced show and the Blood Reserve extra read constants (`<R>
   Gauge Off` = false, `<R> Gauge Extra` = 0). The hero overrides `Life Bar
   Entity to spawn` with the default entry renamed, and preloads the life bar.

### A button's `cost` (#622, `hero_resource.cost`)

Carmilla's own gate (`Primary Ability Blood Use Tester`) holds four
`SimpleBoolTest`s (input, state, flag) and no value comparison; her `Can Use
Blood Condition` is empty in the hero file. The comparison is built from
`oCEntityCpntFloatTestSettings` instead (as `item_effect._float_test`): two
value pickers and a `u32` operator. Operators seen in the 13 heroes: 2 (>) and
5 (<=) are used by built tests; 4 is read as >= (Hit Points against Carmilla's
Life Tap cost, a hold timer against its minimum hold) and 3 as < (Hit Points
against a threshold), both inferred from part names, not proven.

1. Gate: Hero_Common's `Enable <X> Condition` (the controller's enabled bool,
   `value_15`) ANDs `Flag Disable All Abilities` with `Child Enable <X>
   Condition`, a hook that holds one constant-true test. The hero overrides the
   hook (`fill_slot`) and its combiner becomes every-of [constant true,
   `<R> Current` >= cost]. A disabled button does not start.
2. Spend: `Event <button> Spend`, activated by the button's state, activates
   `<button> <R> Cost Difference` (subtract, snapshot), `Cost Store` (max with
   0, snapshot) and `<R> Current`. `<R> Current Selector` gets a first entry
   (spend event on -> Cost Store).

Not covered: `on_crit` (no crit-only impact event found yet), `requires` (a
button that needs gauge without spending it) and a cost that scales with the
gauge. A cost is for a single-state button: not a combo, passive or the dash.
Nothing here is tried in game, and the byte of the `<R> Current` instance that
holds the amount is not measured.

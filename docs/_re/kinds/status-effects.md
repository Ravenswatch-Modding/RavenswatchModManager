# What a status does on the body (Character_Common)

For a mod's own status (`kind = "status"`): how the shipped statuses get their
gameplay effect and their look on the enemy. Read from the shipped data
2026-12-06 (static). Played 2026-12-26 by an agent in the test arena: `effects = ["Weak", "Increase damage taken"]` at 0.5 raised a 10 hit to 15 for the status's 8 s, and the looping `Character_Chill.vfx.ot` showed for as long.

## Two halves

1. **The number.** A status is a modifier whose id is a stat key
   (`data/stat_keys.json`): Weak = `0x16ede068`, Vulnerable = `0x16ede062`,
   Chilled = `0x16ede066`, Marked = `0x1a40367d`. Native code reads those stats
   by key: the damage formula reads Weak, Vulnerable and Marked
   (`hero-damage-formula` memory). A mod's status id is a hash nothing reads,
   so the status shows an icon and changes nothing.
2. **The look and any extra effect.** In `Character_Common`, which every
   character inherits, a chain per status:

   ```
   Modifier Listener   ref_2 = Base\Modifier Holder, bytes_3 = status id
        ref_6 --> State   (on while the character has the status)
                  while_active: Fx, Modifier(s), FMod loop, UI
   ```

   | Status | Listener | State | Held while on |
   |---|---|---|---|
   | Marked | Marked Modifier Listener | State Marked | Fx Marked (`Marked_Glow`), Marked Frame UI |
   | Bleed | Bleed Modifier Listener | State Bleeding | nothing (Bleed Fx is fired per tick) |
   | Ignite | Ignite Modifier Listener | State Have Ignite Modifier | Ignite Fire Fx Selector (`Character_Fire_Ignite`, furnace variant), FMod |
   | Chilled | Chilled Modifier Listener | State Have Chilled Modifier | Chilled Fx (`Character_Chill`, `_Large`) |
   | Weak | Weak Modifier Listener, Weakened Modifier Listener | State Weak, State Has Weakened | nothing; ref_4 fires `Event On New Status Weakened` (feedback popup) |
   | Vulnerable | Vulnerable Modifier Listener | State Vulnerable | nothing |
   | Merlin's damage zone (`0x4cb43c93`, no native reader) | Buff Merlin DMG Zone Modifier Listener | State Buff Merlin DMG Zone Active | an `Attack power` Modifier whose amount reads the listener, Fx, sounds in/out |

   A listener's `ref_6` is a state held while the status is on; `ref_4` is an
   event fired when a new one lands.

## Damage over time is native

Bleed, ignite, poison and chilled damage are ticked by Character_Common's
`Remote Damage Target Base` (`oCDtEntityCpntRemoteDamageTarget`), one DoT slot
per shipped id, dealt through the source's `Remote Damage Owner`
(`dot-remote-damage-owner` memory). The slots are fixed in code, so a new id
cannot tick there. A mod status can still make a target take more damage
(`Increase damage taken`, `Vulnerable`), deal less (`Weak`) or move slower
(`Move Speed Ratio`) through `effects`.

## Built (`engine/status_fx.py`)

Merlin's damage zone is the template: a status with no native reader whose
state holds a stat modifier reading the status value, plus a glow. At apply,
for each mod status with `effects` or `fx`, the chain is copied inside
Character_Common (so class versions match), renamed `Status <id> ...`, grouped
`Status <name>`:

- the listener's `bytes_3` becomes the status id;
- the state's sound lists are emptied;
- `Effect 1` gets the first stat key; each further stat is a copy of it, also
  reading the listener, added to `while_active`;
- the Fx's own setup sub-object has Merlin's vfx swapped for `fx`.

Rebuilt from the pristine `.rsmm.bak` each apply, like the status table.

## Shipped looks to reuse (`fx`)

| Look | vfx |
|---|---|
| Bleed burst | `Settings\FX\Common_FX\Bleed_Burst.vfx.ot` |
| Burning | `Settings\FX\Common_FX\Character_Fire_Ignite.vfx.ot` |
| Furnace fire | `Settings\FX\Common_FX\Character_Fire_Ignite_Furnace.vfx.ot` |
| Frost | `Settings\FX\Common_FX\Character_Chill.vfx.ot` |
| Frost DoT tick | `Settings\FX\Common_FX\Character_Chilled_DOT.vfx.ot` |
| Marked glow | `Settings\FX\Common_FX\Marked_Glow.vfx.ot` |
| Stunned stars | `Settings\FX\Common_FX\Stun_Loop.vfx.ot` |
| Enemy strength buff | `Settings\FX\Common_FX\Enemies_Buff_Strength.vfx.ot` |
| Poison puff | `Settings\FX\Common_FX\Basic_Poison_Impact_02.vfx.ot` |
| Merlin's zone | `Settings\Heroes\Hero_Merlin_FX\Merlin_Skill_Buff_Zone_Character_Effect_01.vfx.ot` |

Open: whether a one-shot vfx (Bleed_Burst, Poison impact) plays once or loops
while held; looping ones (Chill, Fire, Marked, Stun) are the safe picks.

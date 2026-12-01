# Deferred `p_*` Symbols Archive Index (`e04db5c457dd` / Runs 1–4 `drcov`)

> Target binary: Ravenswatch `e04db5c457dd`, preferred image base `0x140000000` (Runs 1–4 `drcov` + static Ghidra triage).
> Entries listed here carry `p_*` static/dynamic research names — they are **not** promoted to `data/symbols.json`, not resolved by the live loader, and not established for runtime hook ABIs.

Portable index of all **992** remaining `p_*` candidate symbols across Runs 1–4 (`proposed-*.json`) that were **not** promoted into live `RavenswatchModManager/data/symbols.json` in PR #401 or PR #403.

## Accounting & Reconciliation

| Bucket | Count | Notes |
| --- | ---: | --- |
| Total `p_*` across all 4 proposed JSON files | 1032 | `P7a` (66) + `P7b` (101) + `P7c` (138) + `P7d` (727), 0 duplicate addresses |
| Promoted in PR #401 | -12 | Earlier XP, modifier, skill-slot, metaclass batch |
| Promoted in PR #403 (from `p_*`) | -27 | Plus `FUN_1402d3f50` (`MagicalObjectsDrop_RollChoices`, not in `p_*`) -> 28 total in PR #403 |
| Already in live `data/symbols.json` under canonical name | -1 | `0x140253f10` (`p_HeroList_FindByPeerGuidOrController` in P7d) = live `MagicalObjectPool_SourceLookup` |
| **Deferred `p_*` symbols indexed below** | **992** | Distributed across Sections 1–7 below (`sum == 992`) |

> [!NOTE]
> `0x140253f10` was mislabeled `p_HeroList_FindByPeerGuidOrController` in `proposed-run4-gameplay-drcov.json` before decompile inspection confirmed it is actually `MagicalObjectPool_SourceLookup` (already present in live `data/symbols.json`). Co-op ally/peer name resolution lives instead in PR #403's `StatReport_FindPeerEntry` (`0x1402ebb70`), `PauseInfoCpnt_UpdatePeerPauseDisplay` (`0x1402d7510`), and `P2PSession_UpsertPeerRecord` (`0x1402a8310`).

## Source Files Legend

Pass-line locators below (e.g. `P7d:L123`) point into the JSON proposal snapshots from the local `2026-11-26-bulk-symbols` evidence bundle:

- **P7a**: `proposed-hero-skills.json` (66 entries)
- **P7b**: `proposed-dash-drcov.json` (101 entries)
- **P7c**: `proposed-run3-kit-drcov.json` (138 entries)
- **P7d**: `proposed-run4-gameplay-drcov.json` (727 entries)

## Table of Contents

| Section | Count | Scope |
| --- | ---: | --- |
| [1. Evaluated Redundant / Covered by Live `data/symbols.json`](#sec-1-redundant) | 17 | Functions inspected directly during PR #403 triage and intentionally deferred because live `data/symbols.json` (plus `event_catalog` / `gameplay_event_catalog` / Lua SDK) already exposes the hook or equivalent semantic coverage. |
| [2. UI, Menus, Slot Viewers & HUD Controllers](#sec-2-ui) | 147 | In-game menus, Sandman/Inventory UI widgets, focus navigation, localization, tooltips, modals, and display viewers. |
| [3. Hero, Character, Ability & Combat Internals](#sec-3-combat) | 199 | Internal hero/character controller routines, ability execution steps, combo chains, stat/value operators, projectiles, and non-promoted combat helpers. |
| [4. Gameplay Systems, Scene Flow, AI, World & Items](#sec-4-gameplay) | 155 | Scene lifecycle (`InGameGs`, `LobbyGs` non-UI), run roster, magical object drops/effects, entities/components, quests, spawning, and enemy AI. |
| [5. Networking, Co-op, Stormancer, SLNet & Steam SDK](#sec-5-netcode) | 207 | Replication (`EntityCpntNetwork`, `SLNetReplica`, `SLNetObject`), Stormancer/P2P transport, lobby/party management, time sync, and Steam callbacks. |
| [6. Engine Physics (`bt*`), Graphics, Animation & Audio](#sec-6-engine) | 139 | Bullet physics (`btGjk*`, `Collision*`), 3D rendering/effects (`oC3d*`), animation, camera, and audio/Wwise internals. |
| [7. CRT, Toolchain, Concurrency (`pplx`), Containers, Telemetry & Misc](#sec-7-crt) | 128 | Microsoft PPL/concurrency, exception handlers (`eh_*`), allocators, flat hash maps (`SwissTable`), strings, analytics/telemetry, and miscellaneous engine utilities. |

## Quick-Jump Prefix Index

Prefixes appearing at least twice across deferred entries (click the section link to jump):

| Prefix | Total | Section(s) |
| --- | ---: | --- |
| `HeroController` | 53 | [Sec 3 (39)](#sec-3-combat), [Sec 2 (10)](#sec-2-ui), [Sec 1 (4)](#sec-1-redundant) |
| `EntityCpntNetwork` | 25 | [Sec 5 (25)](#sec-5-netcode) |
| `InGameGs` | 16 | [Sec 4 (14)](#sec-4-gameplay), [Sec 1 (2)](#sec-1-redundant) |
| `CharacterController` | 15 | [Sec 3 (15)](#sec-3-combat) |
| `ValueOpNode` | 15 | [Sec 3 (15)](#sec-3-combat) |
| `btGjkEpa` | 14 | [Sec 6 (14)](#sec-6-engine) |
| `SandmanMenuUi` | 14 | [Sec 2 (14)](#sec-2-ui) |
| `AbilityController` | 13 | [Sec 3 (13)](#sec-3-combat) |
| `InventoryMenuUi` | 13 | [Sec 2 (13)](#sec-2-ui) |
| `SLNetObject` | 11 | [Sec 5 (11)](#sec-5-netcode) |
| `NetworkData` | 10 | [Sec 5 (10)](#sec-5-netcode) |
| `SLNetReplica` | 10 | [Sec 5 (10)](#sec-5-netcode) |
| `LobbyGs` | 9 | [Sec 5 (7)](#sec-5-netcode), [Sec 1 (1)](#sec-1-redundant), [Sec 2 (1)](#sec-2-ui) |
| `pplx` | 9 | [Sec 7 (9)](#sec-7-crt) |
| `Stormancer` | 9 | [Sec 5 (9)](#sec-5-netcode) |
| `UIFocusNav` | 9 | [Sec 2 (9)](#sec-2-ui) |
| `btGjk` | 8 | [Sec 6 (8)](#sec-6-engine) |
| `eh` | 8 | [Sec 7 (6)](#sec-7-crt), [Sec 5 (2)](#sec-5-netcode) |
| `HittableListener` | 8 | [Sec 3 (8)](#sec-3-combat) |
| `P2PConnection` | 8 | [Sec 5 (8)](#sec-5-netcode) |
| `P2PSession` | 8 | [Sec 5 (8)](#sec-5-netcode) |
| `RemoteDamageTarget` | 8 | [Sec 3 (8)](#sec-3-combat) |
| `RunRoster` | 8 | [Sec 4 (8)](#sec-4-gameplay) |
| `SelectionMenuUiController` | 8 | [Sec 2 (7)](#sec-2-ui), [Sec 1 (1)](#sec-1-redundant) |
| `TimeSync` | 8 | [Sec 5 (8)](#sec-5-netcode) |
| `AttackComboStep` | 7 | [Sec 3 (7)](#sec-3-combat) |
| `Entity` | 7 | [Sec 4 (6)](#sec-4-gameplay), [Sec 1 (1)](#sec-1-redundant) |
| `MultiplayerModalUi` | 7 | [Sec 2 (7)](#sec-2-ui) |
| `oC3dBeamEffect` | 7 | [Sec 6 (7)](#sec-6-engine) |
| `RefugeeUiViewer` | 7 | [Sec 2 (7)](#sec-2-ui) |
| `SignalChannel` | 7 | [Sec 5 (7)](#sec-5-netcode) |
| `StormancerParty` | 7 | [Sec 5 (7)](#sec-5-netcode) |
| `AttackCombo` | 6 | [Sec 3 (6)](#sec-3-combat) |
| `CollisionVolumeExtraction` | 6 | [Sec 6 (6)](#sec-6-engine) |
| `FriendsListUi` | 6 | [Sec 2 (6)](#sec-2-ui) |
| `GpnProjectileAttack` | 6 | [Sec 3 (6)](#sec-3-combat) |
| `MagicalObjectUiViewer` | 6 | [Sec 2 (6)](#sec-2-ui) |
| `SLNetBitSerializer` | 6 | [Sec 5 (6)](#sec-5-netcode) |
| `BulletWorld` | 5 | [Sec 6 (5)](#sec-6-engine) |
| `EntityValueModifierMap` | 5 | [Sec 3 (5)](#sec-3-combat) |
| `GameScene` | 5 | [Sec 4 (4)](#sec-4-gameplay), [Sec 5 (1)](#sec-5-netcode) |
| `GameSessionGs` | 5 | [Sec 5 (3)](#sec-5-netcode), [Sec 4 (1)](#sec-4-gameplay), [Sec 7 (1)](#sec-7-crt) |
| `InGameMenuGs` | 5 | [Sec 2 (5)](#sec-2-ui) |
| `Netcode` | 5 | [Sec 5 (5)](#sec-5-netcode) |
| `oCString` | 5 | [Sec 7 (5)](#sec-7-crt) |
| `SLNetSwissTable` | 5 | [Sec 5 (5)](#sec-5-netcode) |
| `StatusUiViewer` | 5 | [Sec 2 (5)](#sec-2-ui) |
| `StormancerGameFinder` | 5 | [Sec 5 (5)](#sec-5-netcode) |
| `SwissTable` | 5 | [Sec 7 (5)](#sec-7-crt) |
| `AnimaticDirSpeed` | 4 | [Sec 6 (4)](#sec-6-engine) |
| `BasicLocomotionCpnt` | 4 | [Sec 4 (2)](#sec-4-gameplay), [Sec 7 (2)](#sec-7-crt) |
| `EnemyController` | 4 | [Sec 4 (4)](#sec-4-gameplay) |
| `EntityCpntZoneAttack` | 4 | [Sec 4 (4)](#sec-4-gameplay) |
| `EntitySpawner` | 4 | [Sec 4 (3)](#sec-4-gameplay), [Sec 2 (1)](#sec-2-ui) |
| `EntityValueStore` | 4 | [Sec 1 (2)](#sec-1-redundant), [Sec 3 (2)](#sec-3-combat) |
| `FModDialogUiController` | 4 | [Sec 2 (4)](#sec-2-ui) |
| `FriendUiViewer` | 4 | [Sec 2 (4)](#sec-2-ui) |
| `InteractionCpnt` | 4 | [Sec 4 (4)](#sec-4-gameplay) |
| `LevelGs` | 4 | [Sec 4 (4)](#sec-4-gameplay) |
| `oC3dBeamEmitter` | 4 | [Sec 6 (4)](#sec-6-engine) |
| `oC3dSubParticleRenderer` | 4 | [Sec 6 (4)](#sec-6-engine) |
| `ResourceGainCpnt` | 4 | [Sec 1 (2)](#sec-1-redundant), [Sec 4 (2)](#sec-4-gameplay) |
| `SkillUiViewer` | 4 | [Sec 2 (4)](#sec-2-ui) |
| `SLNetReplicationMgr` | 4 | [Sec 5 (4)](#sec-5-netcode) |
| `TrailParticleRenderer` | 4 | [Sec 6 (4)](#sec-6-engine) |
| `TunnelClient` | 4 | [Sec 5 (4)](#sec-5-netcode) |
| `btCollisionWorld` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `btConvexShape` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `BulletGhostOrStatic` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `BulletGhostSphere` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `CharacterLocomotion` | 3 | [Sec 3 (3)](#sec-3-combat) |
| `CollisionVolumeDetector` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `CustomFlagList` | 3 | [Sec 7 (3)](#sec-7-crt) |
| `EnemyFlagListSpawnSelector` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityCpntBasicDynamic` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityCpntBasicMove` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityCpntFModEvent` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityCpntHitPoint` | 3 | [Sec 1 (2)](#sec-1-redundant), [Sec 4 (1)](#sec-4-gameplay) |
| `EntityCpntHittable` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityCpntValue` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `EntityValueModifierList` | 3 | [Sec 3 (3)](#sec-3-combat) |
| `EosP2P` | 3 | [Sec 7 (2)](#sec-7-crt), [Sec 5 (1)](#sec-5-netcode) |
| `GameEventListener` | 3 | [Sec 3 (2)](#sec-3-combat), [Sec 7 (1)](#sec-7-crt) |
| `GlobalValueSceneCtx` | 3 | [Sec 5 (2)](#sec-5-netcode), [Sec 4 (1)](#sec-4-gameplay) |
| `LogFormatter` | 3 | [Sec 7 (3)](#sec-7-crt) |
| `MagicalObjectsDrop` | 3 | [Sec 2 (2)](#sec-2-ui), [Sec 4 (1)](#sec-4-gameplay) |
| `MapPinCpnt` | 3 | [Sec 7 (3)](#sec-7-crt) |
| `ModalHandlerCpnt` | 3 | [Sec 2 (3)](#sec-2-ui) |
| `MultiLifeBarCalculator` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `NetPlatform` | 3 | [Sec 5 (3)](#sec-5-netcode) |
| `NetSyncPointCpnt` | 3 | [Sec 5 (3)](#sec-5-netcode) |
| `RefugeeSelector` | 3 | [Sec 2 (2)](#sec-2-ui), [Sec 4 (1)](#sec-4-gameplay) |
| `SceneCtxValueMap` | 3 | [Sec 4 (3)](#sec-4-gameplay) |
| `SkillController` | 3 | [Sec 3 (3)](#sec-3-combat) |
| `SteamImpl` | 3 | [Sec 5 (3)](#sec-5-netcode) |
| `SwissTable64` | 3 | [Sec 7 (3)](#sec-7-crt) |
| `TimeSyncPeerMap` | 3 | [Sec 5 (3)](#sec-5-netcode) |
| `TrailParticleMap` | 3 | [Sec 6 (3)](#sec-6-engine) |
| `Vec3` | 3 | [Sec 7 (3)](#sec-7-crt) |
| `AttackPosComputer` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `btRigidBody` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `BulletGhostCapsuleOrBox` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `BulletPhysics` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `BulletRigidBodyOwner` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `CharacterControllerNetData` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `CinematicUiController` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `CollisionRaycast` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `DeliveryPoint` | 2 | [Sec 3 (1)](#sec-3-combat), [Sec 7 (1)](#sec-7-crt) |
| `DtDamage` | 2 | [Sec 3 (1)](#sec-3-combat), [Sec 7 (1)](#sec-7-crt) |
| `DtGameSessionsPlugin` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `EntityComponentMap` | 2 | [Sec 2 (1)](#sec-2-ui), [Sec 4 (1)](#sec-4-gameplay) |
| `EntityCpntAnimClip` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityCpntCollisionGpn` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `EntityCpntHitEjection` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityCpntSequence` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityCpntValueNetData` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityCpntValueSelectorNetData` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityModifiersHolder` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityReplicaFactory` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `EntityValueEntryVector` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `EntityValueUnion` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `EntityValueUnionVector` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `EosRtcAudio` | 2 | [Sec 6 (1)](#sec-6-engine), [Sec 7 (1)](#sec-7-crt) |
| `FModDialogLine` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `FModEventProject` | 2 | [Sec 2 (1)](#sec-2-ui), [Sec 7 (1)](#sec-7-crt) |
| `FModNarration` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `FriendEntryVector` | 2 | [Sec 2 (1)](#sec-2-ui), [Sec 7 (1)](#sec-7-crt) |
| `FriendsListUiController` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `GameNamedEventNetwork` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `GameNamedEventNetworkDamage` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `GameNamedEventNetworkDamageResponse` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `GlobalShaderParamCpnt` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `GuidVector` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `HeroHudSlot` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `HeroScoreSwissTable` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `HitPoint` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `HitPointCpnt` | 2 | [Sec 1 (1)](#sec-1-redundant), [Sec 3 (1)](#sec-3-combat) |
| `MagicalObject` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `MeshBeamRenderer` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `MultiplayerModalUiController` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `MultiplayerModalUiSettings` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `NamedEvent` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `NamedEventNetworkWithCpntId` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `NetBitStream` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `NetLog` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `NetSerializer` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `oC3dBeamEffectorFade` | 2 | [Sec 6 (2)](#sec-6-engine) |
| `PathFindingEntityCpnt` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `PowerUpCpnt` | 2 | [Sec 3 (2)](#sec-3-combat) |
| `RefCountedPtr` | 2 | [Sec 6 (1)](#sec-6-engine), [Sec 7 (1)](#sec-7-crt) |
| `SignalNode` | 2 | [Sec 3 (1)](#sec-3-combat), [Sec 7 (1)](#sec-7-crt) |
| `StormancerEvent` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `StormancerGameSession` | 2 | [Sec 5 (2)](#sec-5-netcode) |
| `SwissTable16` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `SwitchSelector` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `SwitchStyleFlag` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `TipsUiDisplay` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `UIEdit` | 2 | [Sec 2 (2)](#sec-2-ui) |
| `VectorU32` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `VectorU64` | 2 | [Sec 7 (2)](#sec-7-crt) |
| `XpComponent` | 2 | [Sec 4 (2)](#sec-4-gameplay) |
| `ZoneAttack` | 2 | [Sec 4 (2)](#sec-4-gameplay) |

<a id="sec-1-redundant"></a>

## 1. Evaluated Redundant / Covered by Live `data/symbols.json` (17)

Functions inspected directly during PR #403 triage and intentionally deferred because live `data/symbols.json` (plus `event_catalog` / `gameplay_event_catalog` / Lua SDK) already exposes the hook or equivalent semantic coverage.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_Entity_SendOrDispatchNamedEvent` | `0x140702cd0` | `P7d:L2632` | **Redundant:** Dispatcher wrapper already exposed via live NamedEvent_Dispatch / NamedEvent_NetSend. *(Raw note: Dispatches named event locally if authority/offline or transmits via oCNamedEventNetworkMessage)* |
| `p_EntityComponent_Deactivate` | `0x140711ab0` | `P7a:L220` | **Redundant:** Paired with live EntityComponent_RunDeactivate. *(Raw note: Paired inverse of EntityComponent_Activate (called by 0x1403a6ae0, 0x1403aa8f0); checks vftable[27] (+0xd8) and invokes EntityComponent_RunDeactivate or increments deactivate count.)* |
| `p_EntityCpntHitPoint_AddHealth` | `0x140820a90` | `P7c:L550` | **Redundant:** Equivalent to live HitPoint_SetHitPoints + GAIN_HEALTH / HEALTH_MODIFICATION events. *(Raw note: Called by Entity_GiveHandler, oCEntityCpntHitPoint::vf30/31, 0x140820ca0, 0x140821290, str_max_change, str_force_value; runs pre/post-heal listeners (0x14082c3c0/0x14082c240), adds HP, and sends HitPointModification event.)* |
| `p_EntityCpntHitPoint_RemoveHealth` | `0x1408208e0` | `P7c:L544` | **Redundant:** Equivalent to live HitPoint_SetHitPoints + HEALTH_MODIFICATION events. *(Raw note: Called by oCEntityCpntHitPoint::vf30, 0x140820ca0, str_max_change, str_force_value; subtracts HP via vf33, updates observable +0x1f8, activates damage subcomponent, and sends oCGameEventHitPointModification.)* |
| `p_EntityValueStore_HasOverrideKey` | `0x1407488f0` | `P7a:L184` | **Redundant:** Overlaps live EntityValue_Lookup / EntityValue_Get. *(Raw note: Called by RemoteDamageTarget_OnModifierAdded and Emit_ADD_MODIFIER; scans override array *(store+0xc0) (stride 0x38, count +0xc8) for key == param_2.)* |
| `p_EntityValueStore_RemoveModifierEvent` | `0x14074b7f0` | `P7b:L148` | **Redundant:** Overlaps live EntityValueStore_RemoveModifierById / EraseModifierFromTable. *(Raw note: EntityValueStore callback (@rdata 0x140f80590); handles modifier removal event, checks oCEntityCpntModifierHolderPersistentData (DAT_141477c88), calls 0x1406ec790.)* |
| `p_HeroController_AddOrStackMagicalObject` | `0x1403b4820` | `P7d:L1738` | **Redundant:** Subsumed by live Hero_GrantMagicalObject + magical object events. *(Raw note: Called by Hero_GrantMagicalObject; stacks existing object or spawns new entity + persistent data.)* |
| `p_HeroController_DuplicateRandomMagicalObject` | `0x1403b1430` | `P7d:L1708` | **Redundant:** Subsumed by live Hero_GrantMagicalObject + DUPLICATE_RANDOM_*_OBJECT events. *(Raw note: Collects eligible objects (0x1403a4830), adds "Duplicate" flag, grants via Hero_GrantMagicalObject.)* |
| `p_HeroController_UpgradeRandomSkills` | `0x1403b0ac0` | `P7d:L1702` | **Redundant:** Subsumed by live SkillController_SetTier + UPGRADE_*_SKILL events. *(Raw note: Called by 0x1403b5590; upgrades random eligible hero skills via SkillController_SetTier.)* |
| `p_HeroController_UpgradeRandomSkillsWithFilter` | `0x1403b02f0` | `P7d:L1696` | **Redundant:** Subsumed by live SkillController_SetTier + UPGRADE_*_SKILL events. *(Raw note: Called by 0x1403b5590; selects filtered skills, upgrades via SkillController_SetTier, fires trigger.)* |
| `p_HitPointCpnt_SetCurrentHp` | `0x140820ca0` | `P7d:L3574` | **Redundant:** Equivalent to live HitPoint_SetHitPoints + GAIN_HEALTH / HEALTH_MODIFICATION events. *(Raw note: Authority-gated current HP setter (kills via vf+0xf8 if <0 or adjusts HP delta, HeroLinker::vf32))* |
| `p_InGameGs_EnterBossFightPhase` | `0x1402832f0` | `P7d:L376` | **Redundant:** Covered by live BOSS_FIGHTING_START + Analytics_EmitActiveBoss. *(Raw note: In oCDtInGameGs block; sets GlobalEntityValue boss flags and "boss.fighting" telemetry tag.)* |
| `p_InGameGs_ExitBossFightPhase` | `0x140283490` | `P7d:L382` | **Redundant:** Covered by live BOSS_FIGHTING_STOP + Analytics_EmitActiveBoss. *(Raw note: In oCDtInGameGs block; clears boss fighting flag (+0x211) and GlobalEntityValue 0xf122efd2.)* |
| `p_LobbyGs_OnNetMessageRosterOrReady` | `0x140269200` | `P7d:L208` | **Redundant:** Overlaps live RunRoster_Build / RunRoster_Apply / RosterCpnt_ReconcileSlots. *(Raw note: Handles msg 0x15dba49e (RunRoster_Apply) and msg 0x163939a5 (ready count +0x180).)* |
| `p_ResourceGainCpnt_ComputeScaledExpAndGrant` | `0x1402e4ea0` | `P7d:L868` | **Redundant:** Equivalent to live Hero_GainExperience + XpComponent_ApplyExp / XpComponent_LevelUp. *(Raw note: Called by oCDtEntityCpntResourceGain::vf28; scales EXP by difficulty and calls 0x1402e4b40.)* |
| `p_ResourceGainCpnt_GrantDreamShardsToHeroes` | `0x1402e5860` | `P7d:L874` | **Redundant:** Equivalent to live Hero_ModifyDreamShards / ResourceGain flow. *(Raw note: Called by oCDtEntityCpntResourceGain::vf28; dispatches NamedEvent_GainDreamShards to heroes.)* |
| `p_SelectionMenuUiController_CommitChoice` | `0x14034c690` | `P7d:L1210` | **Redundant:** Analytics/selection side covered by live Analytics_EmitSkillSelected / ObjectSelected. *(Raw note: Updates Encyclopedia/GlobalEntityValue, emits game event, and fires trigger.)* |

<a id="sec-2-ui"></a>

## 2. UI, Menus, Slot Viewers & HUD Controllers (147)

In-game menus, Sandman/Inventory UI widgets, focus navigation, localization, tooltips, modals, and display viewers.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_AbilityUiController_OnAbilityStateChanged` | `0x14034fb50` | `P7c:L154` | oCDtEntityCpntAbilityUiController callback registered via 0x140362f20 in 0x14034ed10/0x14034f010; dispatches active variant icon/text, bool flags, charge value, and activates component. |
| `p_BossTimerUiController_UpdateSegments` | `0x140370290` | `P7d:L1414` | After BossTimerUiController::vf19; updates boss countdown bar segment entities. |
| `p_CinematicUiController_GetClassId` | `0x14027f0b0` | `P7d:L334` | Vftable slot 0/9 on oCDtEntityCpntCinematicUiController(/Settings); returns DAT_1414784c8. |
| `p_CinematicUiController_UpdateSkipInput` | `0x140351c50` | `P7d:L1222` | Called by CinematicUiController_Input_update; updates skip hold observable and emits CINE_ASK_SKIP. |
| `p_ComboPointUiController_RebuildPips` | `0x1403744d0` | `P7d:L1432` | After ComboPointUiController::vf29; reads max pip count (+0xe8/+0xf0) and rebuilds pip UI. |
| `p_DtGameSessionService_FactoryCreate` | `0x14032ab10` | `P7d:L1120` | Called by ContainerBuilder::registerDependency<DtGameSessionService>; allocates _Ref_count_obj2. |
| `p_EntityComponentMap_LookupStatusUiKey` | `0x1402ebc60` | `P7d:L904` | Called by oe::dt::StatusUiViewerEntityCpnt::vf28; probes SwissTable (+0x600) for key 0x15a04b1a. |
| `p_EntityModalWithSpawner_BindSpawnerEntity` | `0x1406edda0` | `P7d:L2602` | Binds modal entity to spawner component (DAT_141478e88) and registers callback LAB_1406fdc50 |
| `p_EntityModalWithSpawnerCpnt_Alloc` | `0x1407f8540` | `P7d:L3490` | Allocates 0xd8B oCEntityModalWithSpawnerCpnt for p_ModalHandlerCpnt_OpenModal |
| `p_EntitySpawner_SpawnSelectionMenu` | `0x1402ebb00` | `P7c:L106` | Called by 0x1402dad80 and 0x1403a5990; spawns entity via 0x1406eb930, looks up oCDtEntityCpntSelectionMenuUiController (DAT_1414786d0), and destroys entity if absent. |
| `p_FModDialogLine_StartPlayback` | `0x140875640` | `P7d:L3910` | Activates dialog start component +0x50, allocates 2D FMOD event instance, starts playback |
| `p_FModDialogLine_StopPlayback` | `0x140875800` | `P7d:L3916` | Activates dialog stop component +0x58, unsubscribes listener, stops FMOD instance |
| `p_FModDialogUiController_AdvanceLine` | `0x140876de0` | `P7d:L3928` | Advances dialog line index, updates UI text/events, switches active line via SetActiveLine |
| `p_FModDialogUiController_FinishDialog` | `0x140877150` | `P7d:L3940` | Stops active dialog line (0xffff) and invokes entity completion callback *(entity+0x48) |
| `p_FModDialogUiController_SetActiveLine` | `0x1408770e0` | `P7d:L3934` | Stops previous dialog line (+0x68) via StopPlayback and starts line index param_2 via StartPlayback |
| `p_FModDialogUiController_UpdateBatch` | `0x140876c40` | `P7d:L3922` | Schedule step callback (Dialog line update) advancing active dialog lines and triggering completion |
| `p_FModEventProject_Alloc2dInstance` | `0x14088b160` | `P7d:L3976` | Pops/allocates pooled oCFModEvent2dInstance from +0xa0 free-list (oCUIGameButtonFModEventAction::vf10) |
| `p_FriendCategoryVector_ClearAndFree` | `0x140385c80` | `P7d:L1540` | Called by FriendsListUiController::vf2/29; destroys 0x10-byte category entries and frees buffer. |
| `p_FriendEntryVector_ClearAndFree` | `0x140385bf0` | `P7d:L1534` | Called by FriendsListUiController::vf2/29; destroys 0x90-byte friend entries and frees buffer. |
| `p_FriendsListUi_OnFriendFocused` | `0x140376990` | `P7d:L1492` | Copies focused friend data (0x1403750c0), updates detail viewer (0x140449af0), scrolls visible. |
| `p_FriendsListUi_RebuildFriendEntries` | `0x1403762b0` | `P7d:L1480` | Called by 0x1403760f0; queries oCStormancerSceneContext friends, populates and sorts friend vectors. |
| `p_FriendsListUi_RefreshList` | `0x1403760f0` | `P7d:L1474` | Called by FriendsListUiController::vf28; rebuilds Stormancer friend list and updates scrollbar/empty state. |
| `p_FriendsListUi_SyncScrollPosition` | `0x140376a30` | `P7d:L1498` | Updates scroll panel offset and calls UiScrollPanel_UpdateBar. |
| `p_FriendsListUi_TickAll` | `0x140375ff0` | `P7d:L1468` | Called by str_FriendsListUiControllerEntityCpnt_Friend_list_update; updates active friend list controllers. |
| `p_FriendsListUi_UpdateEmptyState` | `0x140376890` | `P7d:L1486` | Called by 0x1403760f0; focuses list when non-empty or clears friend preview when empty. |
| `p_FriendsListUiController_Ctor` | `0x140374a90` | `P7d:L1444` | Constructs oe::dt::FriendsListUiControllerEntityCpnt. |
| `p_FriendsListUiController_GetClassId` | `0x140374a70` | `P7d:L1438` | Vftable slot 0/9 on oe::dt::FriendsListUiControllerEntityCpnt(/Settings); returns DAT_141478ba0. |
| `p_FriendUiViewer_Ctor` | `0x140374ce0` | `P7d:L1456` | Constructs oe::dt::FriendUiViewerEntityCpnt and embedded friend entry +0x1f0. |
| `p_FriendUiViewer_GetClassId` | `0x140374cc0` | `P7d:L1450` | Vftable slot 0/9 on oe::dt::FriendUiViewerEntityCpnt(/Settings); returns DAT_141478af0. |
| `p_FriendUiViewer_GetFriendDataCopy` | `0x1403750c0` | `P7d:L1462` | Called by 0x140376990; copy-constructs 0x90-byte friend struct from +0x1f0 via 0x1400d6540. |
| `p_FriendUiViewer_SetFriendData` | `0x140449af0` | `P7d:L2176` | Called by FriendsListUiController::vf32; moves friend data, resolves display name & icon, updates signals. |
| `p_GameModifierUi_SyncRowState` | `0x140362fc0` | `P7d:L1306` | Called by 0x140353e10; updates row bool observables at +0x4c8/+0x4e8/+0x508. |
| `p_HeroController_BindIdleMenuThunk` | `0x1404010d0` | `P7d:L1960` | Called by HeroController::vf28 and 0x1403b37f0; binds thunk LAB_14040d7a0. |
| `p_HeroController_BindSandmanMenuThunk` | `0x140401250` | `P7d:L1978` | Called by 0x1403a3840; binds state callback thunk LAB_14040d860. |
| `p_HeroController_EnterIdleMenuState` | `0x1403b37f0` | `P7d:L1726` | Transitions hero menu state machine (+0x68) to 0x1403a67d0 via 0x1403fa4e0. |
| `p_HeroController_EnterSandmanMenuState` | `0x1403a3840` | `P7d:L1600` | Called by SandmanMenuUiController/MagicMirror::vf28; transitions menu state (+0x68) to 0x1403a68e0. |
| `p_HeroController_LayoutReviveFeatherUi` | `0x1403ab640` | `P7d:L1684` | Called by 0x1403ab520; recalculates revive feather bar layout in container +0x1438. |
| `p_HeroController_RebuildReviveFeatherUi` | `0x1403ab520` | `P7d:L1678` | Called by HeroController::vf32; updates revive-feather UI icons in +0x1440 and calls 0x1403ab640. |
| `p_HeroController_RefreshAllMagicalObjectViewers` | `0x1403b15b0` | `P7d:L1714` | Loops viewers (+0xda0/+0xda8), refreshing stacks, prices (0x1402ceed0), and observables. |
| `p_HeroController_SkillSelectionMenuState` | `0x1403a5990` | `P7c:L190` | Hero FSM state (0=enter, 1=exit) called by 0x1403a5560; spawns SelectionMenuUiController, rolls/displays skill choices, grants confirmed skill via HeroController_AddSkill, emits analytics events (0x17d370a8/0x17fc7683), and unlocks input. |
| `p_HeroController_StateInventoryMenu` | `0x1403a69b0` | `P7d:L1624` | Called by 0x140292ed0; sets "hero.inventory" context and toggles inventory entity +0x1578. |
| `p_HeroController_StateSandmanMenu` | `0x1403a68e0` | `P7d:L1618` | Called by SandmanMenuUiController/MagicMirror::vf29; sets "hero.context"="Sandman" on enter. |
| `p_HeroHudSlot_BindHeroAndRefresh` | `0x140301270` | `P7b:L130` | Hero HUD slot callback (@rdata 0x140f298e8); detaches prior binding via 0x140301530 if param_1+0x148!=0 then calls 0x1403012b0. |
| `p_HeroHudSlot_SyncAvailabilitySignal` | `0x1403011b0` | `P7b:L124` | Called by 0x1403012b0; scans *(hero+0x1dc0)+0x48 (stride 0x18) for slot id == *(settings+0xfc) and dispatches bool signal param_1+0x130. |
| `p_InGameMenuGs_BindEnterThunk` | `0x1402b23c0` | `P7d:L634` | Called by InGameMenuGs_OnEnter; binds member-callback thunk LAB_1402be8e0. |
| `p_InGameMenuGs_BindMenuCallbackThunk` | `0x1402b1fc0` | `P7d:L604` | Called by 0x140292ed0; binds member-callback thunk LAB_1402be6e0. |
| `p_InGameMenuGs_RequestClose` | `0x140293c10` | `P7d:L454` | In oe::dt::InGameMenuGs block; marks close flag +0x30=1 when sub-state +0x68 is null. |
| `p_InGameMenuGs_ToggleMultiplayerPause` | `0x140293c50` | `P7d:L460` | Sends oCDtNetMsgMultiplayerAskPause or AskUnpause via P2PSessionSceneContext. |
| `p_InGameMenuGs_UpdateMenuState` | `0x140292ed0` | `P7d:L448` | Called by InGameMenuGs_OnEnter; updates encyclopedia/inventory/pause menu state. |
| `p_InputCursor_UpdateVisibility` | `0x140251710` | `P7d:L148` | Called by str_PAD_NSPRO and InventoryMenuUiController; updates ShowCursor and cursor mode. |
| `p_InventoryMenuUi_ClearAllPanels` | `0x140359170` | `P7d:L1252` | Called by InventoryMenuUiController::vf29; clears object viewers, tooltips, and status icons. |
| `p_InventoryMenuUi_ClearBuffIcons` | `0x140359c40` | `P7d:L1288` | Called by 0x140359170/3a1520; clears and hides buff icons in container +0xb8. |
| `p_InventoryMenuUi_ComputeScrollSpeeds` | `0x140358990` | `P7d:L1234` | Called by 0x140357eb0; scales map/menu pan and zoom speeds (+0x178/+0x180) by viewport height. |
| `p_InventoryMenuUi_FindNearestMapPin` | `0x1403593a0` | `P7d:L1258` | Called by 0x140357eb0/59d20; scans map pins (+0x118) for closest icon to cursor. |
| `p_InventoryMenuUi_HideTooltips` | `0x140359a50` | `P7d:L1276` | Called by 0x140357eb0/59170; hides and unbinds skill (+0x1e8) and object (+0x1f0) tooltips. |
| `p_InventoryMenuUi_OnMapPinTeleportClicked` | `0x14035a2b0` | `P7d:L1300` | Checks pin teleport flag (+0x110/+0x118), invokes Teleporter (0x1402c0930), closes menu. |
| `p_InventoryMenuUi_PopulateAllPanels` | `0x140358f80` | `P7d:L1246` | Called by InventoryMenuUiController::vf28; populates magical objects, talents, and status icons. |
| `p_InventoryMenuUi_PopulateBuffIcons` | `0x140359ac0` | `P7d:L1282` | Called by 0x140358f80/3a1520; populates active buff/modifier icons in container +0xb8. |
| `p_InventoryMenuUi_PopulateMagicalObjects` | `0x1403595b0` | `P7d:L1264` | Called by 0x140358f80; lays out magical object viewers in container +0x80. |
| `p_InventoryMenuUi_ShowHoveredItemTooltip` | `0x140359880` | `P7d:L1270` | Called by 0x140357eb0; binds hovered MagicalObjectUiViewer or SkillUiViewer tooltip. |
| `p_InventoryMenuUi_SyncOptions` | `0x140358e20` | `P7d:L1240` | Called by InventoryMenuUiController::vf28; reads g_GameOptions+0x340 UI settings. |
| `p_InventoryMenuUi_Update` | `0x140357eb0` | `P7d:L1228` | Called by InventoryMenuUiController::vf28 and 0x140292ed0; main inventory/map menu tick. |
| `p_InventoryMenuUi_UpdateMapCursorAndPin` | `0x140359d20` | `P7d:L1294` | Called by 0x140357eb0; updates map cursor, nearest pin, discovered/teleport state, preview. |
| `p_LobbyGs_CancelMatchmakingAndResetUi` | `0x140268900` | `P7d:L202` | Called by 0x1403e24e0; cancels Stormancer matchmaking and resets lobby UI state. |
| `p_MagicalObjectsDrop_BindChoiceViewer` | `0x1402d4770` | `P7d:L748` | Binds MagicalObjectUiViewer (0x1404467f0) to choice at +0x250[idx] and sets 0x1b4aab3e=1. |
| `p_MagicalObjectsDrop_CloseDropUi` | `0x1402d4700` | `P7d:L742` | Clears GlobalEntityValue bool 0x1b4aab3e and marks drop component via 0x140711ab0. |
| `p_MagicalObjectUiViewer_BindObject` | `0x1404467f0` | `P7d:L2116` | Binds magical object to viewer, checks "Astral", computes price (0x1402ceed0), updates signals. |
| `p_MagicalObjectUiViewer_MarkPurchased` | `0x1404473b0` | `P7d:L2122` | Called by Sandman Purchase and MagicMirror; sets +0x5e1=1 and toggles purchased observables. |
| `p_MagicalObjectUiViewer_RefreshDynamicValues` | `0x1404473f0` | `P7d:L2128` | Refreshes stack count, affordability, scaled price, and progress floats on viewer. |
| `p_MagicalObjectUiViewer_RemoveListener` | `0x14044bdb0` | `P7d:L2188` | Called by MagicalObjectUiViewer::vf8 and Unbind; removes listener from callback array. |
| `p_MagicalObjectUiViewer_SyncRarityFlags` | `0x140447830` | `P7d:L2140` | Called by 0x1404467f0; syncs 3 bool observables (+0x1d0..+0x210) and int (+0x230). |
| `p_MagicalObjectUiViewer_Unbind` | `0x1404475c0` | `P7d:L2134` | Unsubscribes channels, clears +0xf0, resets progress observables to 0. |
| `p_ModalAppSettingsSection_Alloc` | `0x1406f93a0` | `P7d:L2626` | Allocates 0xf0B oCModalApplicationSettingsSection and invokes post-init vf+8 |
| `p_ModalHandlerCpnt_OnModalClosed` | `0x1407e5600` | `P7d:L3340` | Unsubscribes modal channels (+0x50/+0x68), clears +0x158, sets bool false, fires trigger +0xe0 |
| `p_ModalHandlerCpnt_OnModalOpened` | `0x1407e56a0` | `P7d:L3346` | Sets modal-open bool observable true (+0xa0) and fires open trigger +0xb8 |
| `p_ModalHandlerCpnt_OpenModal` | `0x1407e5180` | `P7d:L3334` | Finds oIModalSceneContext, allocates oCEntityModalWithSpawnerCpnt, wires spawner/entity callbacks |
| `p_MultiplayerModalUi_HandleAnalyticsCallback` | `0x140441240` | `P7d:L2092` | Called by MultiplayerModalUiController::vf28/29; forwards matchmaking analytics payload. |
| `p_MultiplayerModalUi_OnCopyCodePressed` | `0x14042fac0` | `P7d:L2062` | Copies Stormancer lobby code (+0x278->+0x3f8) and shows feedback. |
| `p_MultiplayerModalUi_OnJoinCodeSubmitted` | `0x14042fc50` | `P7d:L2068` | Reads entered lobby code and submits join request to oCDtStormancerSceneContext. |
| `p_MultiplayerModalUi_RefreshPartyCode` | `0x14042f790` | `P7d:L2056` | Called by MultiplayerModalUiController::vf28; refreshes player count (<4) and lobby code. |
| `p_MultiplayerModalUi_TickAll` | `0x14042f1b0` | `P7d:L2044` | Called by MultiChoiceOptionUiController tick; updates active multiplayer modals. |
| `p_MultiplayerModalUi_UpdateAnalyticsText` | `0x1404481b0` | `P7d:L2146` | Called by str_Error_getting_matchmaking_analytics; formats "{}-{}" range via 0x14044be70. |
| `p_MultiplayerModalUi_UpdateInputAndState` | `0x14042f480` | `P7d:L2050` | Called by MultiplayerModalUiController::vf28; updates modal input and matchmaking state. |
| `p_MultiplayerModalUiController_Ctor` | `0x140260980` | `P7d:L178` | Constructs oe::dt::MultiplayerModalUiControllerEntityCpnt. |
| `p_MultiplayerModalUiController_GetClassId` | `0x140260960` | `P7d:L172` | Vftable slot 0/9 on MultiplayerModalUiControllerEntityCpnt(/Settings); returns DAT_141478360. |
| `p_MultiplayerModalUiSettings_Ctor` | `0x14042dca0` | `P7d:L2038` | Constructs oe::dt::MultiplayerModalUiControllerEntityCpntSettings. |
| `p_MultiplayerModalUiSettings_Dtor` | `0x14042da20` | `P7d:L2032` | Called by MultiplayerModalUiControllerEntityCpntSettings::vf2; destroys pickers and base. |
| `p_oCDtEntityCpntSelectionMenuUiController_GetMetaClass` | `0x1402d13b0` | `P7c:L82` | oCDtEntityCpntSelectionMenuUiController::vftable[0] and Settings::vftable[9]; returns DAT_1414786d0. |
| `p_oCUIGauge_ComputeFillRect` | `0x14056a150` | `P7c:L388` | Called exclusively by oCUIGauge::vf30; computes clipped min/max pixel rect from origin, size, fill ratio, and fill direction enum *(this+0x360) (0..3). |
| `p_PlayBookPageUi_UpdateSlotIcon` | `0x1403e15d0` | `P7d:L1888` | Matches slot (+0x260, 1..3) and resolves resource icon into EntityValueUnion. |
| `p_RefugeeSelector_BindChoiceViewer` | `0x1402dac40` | `P7d:L802` | Copies scenario choices (0x1402d79c0) and binds RefugeeUiViewer (0x140448e10). |
| `p_RefugeeSelector_OpenChoiceMenu` | `0x1402dad80` | `P7d:L808` | Spawns refugee selector UI (+0xf8), populates choices, and subscribes callback. |
| `p_RefugeeUiViewer_BindChoice` | `0x140448e10` | `P7d:L2152` | Called by 0x1402dac40 and RefugeeUiViewer::vf32; binds refugee choice and spawns preview widgets. |
| `p_RefugeeUiViewer_Ctor` | `0x1402d9960` | `P7d:L790` | Constructs oe::dt::RefugeeUiViewerEntityCpnt. |
| `p_RefugeeUiViewer_Dtor` | `0x1402d9c10` | `P7d:L796` | Called by oe::dt::RefugeeUiViewerEntityCpnt::vf2; destroys closure, ValueSignalBase, spawner, base. |
| `p_RefugeeUiViewer_GetClassId` | `0x1402d9940` | `P7d:L784` | Vftable slot 0/9 on oe::dt::RefugeeUiViewerEntityCpnt(/Settings); returns DAT_141478800. |
| `p_RefugeeUiViewer_OnChoiceUpdated` | `0x140449680` | `P7d:L2170` | Calls 0x140449590 and fires EntityEventTrigger_Fire at +0x238. |
| `p_RefugeeUiViewer_RefreshChoiceState` | `0x140449590` | `P7d:L2164` | Called by 0x140448e10/49680; evaluates choice availability binding and updates bool observable. |
| `p_RefugeeUiViewer_Unbind` | `0x1404493b0` | `P7d:L2158` | Called by 0x1402db020; disconnects scenario callback and unbinds nested MagicalObjectUiViewer. |
| `p_SandmanMenuUi_ApplySoloPause` | `0x140369ff0` | `P7d:L1342` | Called by SandmanMenuUiController::vf28; applies solo pause if option g_GameOptions+0x1180 enabled. |
| `p_SandmanMenuUi_CheckAutoClose` | `0x14036a070` | `P7d:L1348` | Checks menu close condition (+0xd0/+0xd8) and triggers UiButton_PressCommit. |
| `p_SandmanMenuUi_ClearObjectSlots` | `0x14036a930` | `P7d:L1360` | Called by SandmanMenuUiController::vf29; unbinds all 6 shop viewers (+0x180) and buttons. |
| `p_SandmanMenuUi_ClearUpgradeSlots` | `0x14036afa0` | `P7d:L1372` | Called by SandmanMenuUiController::vf29 and 0x14036bac0; unbinds talent upgrade viewers. |
| `p_SandmanMenuUi_EmitGreetingBarkEvent` | `0x14036b3c0` | `P7d:L1378` | Called by SandmanMenuUiController::vf28; emits bark flags "Liked_Hero"/"Disliked_Hero"/"AltForm_Hero". |
| `p_SandmanMenuUi_OnClose` | `0x140369e20` | `P7d:L1324` | In SandmanMenuUiController block; releases solo pause (+0x268) and calls 0x140369f50. |
| `p_SandmanMenuUi_OnObjectSlotFocused` | `0x14036ba00` | `P7d:L1384` | Hides skill preview (+0x120) and updates magical-object detail viewer (+0x128). |
| `p_SandmanMenuUi_OnOpen` | `0x140369e00` | `P7d:L1318` | In SandmanMenuUiController block; invokes 0x140369e60 and 0x140369ff0. |
| `p_SandmanMenuUi_OnUpgradeSlotFocused` | `0x14036c280` | `P7d:L1396` | Hides object preview (+0x118) and updates skill upgrade preview (+0x130). |
| `p_SandmanMenuUi_PopMenuFocusState` | `0x140369f50` | `P7d:L1336` | Called by SandmanMenuUiController::vf29; tears down shop focus state at +0x260. |
| `p_SandmanMenuUi_PopulateObjectSlots` | `0x14036a140` | `P7d:L1354` | Called by SandmanMenuUiController::vf28; populates up to 6 magical-object shop slots (+0x178). |
| `p_SandmanMenuUi_PopulateUpgradeSlots` | `0x14036acc0` | `P7d:L1366` | Called by SandmanMenuUiController::vf28 and 0x14036bac0; binds talent upgrade offer viewers. |
| `p_SandmanMenuUi_PushMenuFocusState` | `0x140369e60` | `P7d:L1330` | Called by SandmanMenuUiController::vf28; pushes shop menu focus state via 0x14035eb20. |
| `p_SandmanMenuUi_RefreshAllPrices` | `0x14036c940` | `P7d:L1408` | Called by 0x14036bac0/c350; refreshes detail viewer and all Sandman shop/upgrade slots. |
| `p_SelectionMenuUiController_ApplySoloPause` | `0x14034c360` | `P7c:L148` | Called by oCDtEntityCpntSelectionMenuUiController::vf28 and 0x14034c170; in solo sessions (players < 2) with g_GameOptions+0x11a8 enabled, pushes scene pause token via 0x14066b590. |
| `p_SelectionMenuUiController_Dtor` | `0x1402d16b0` | `P7c:L88` | Called by oCDtEntityCpntSelectionMenuUiController::vf2; destroys closures, six oe::ValueSignalBase members (+0x198..+0x238), embedded oCEntitySpawner (+0x90), and oIEntityCpnt base. |
| `p_SelectionMenuUiController_OnFocusGain` | `0x14034c170` | `P7d:L1198` | In SelectionMenuUiController block; invokes 0x14034c1d0 and 0x14034c360 to focus and pause. |
| `p_SelectionMenuUiController_OnFocusLoss` | `0x14034c190` | `P7d:L1204` | In SelectionMenuUiController block; releases solo pause (+0xf0) and calls 0x14034c2c0. |
| `p_SelectionMenuUiController_PopFocusedUpdateGs` | `0x14034c2c0` | `P7c:L142` | Called by oCDtEntityCpntSelectionMenuUiController::vf29 and 0x14034c190; clears callbacks on this+0x160 FocusedUpdateGs, sets finished flag +0x30=1, and nulls +0x160. |
| `p_SelectionMenuUiController_PushFocusedUpdateGs` | `0x14034c1d0` | `P7c:L136` | Called by oCDtEntityCpntSelectionMenuUiController::vf28 and 0x14034c170; allocates oe::FocusedUpdateGs (0x14035eb20) and attaches it to oCDtInGameGs+0x28 with callbacks 0x14035ef70/0x14035ef90. |
| `p_SelectionMenuUiController_RefreshSlots` | `0x14034c9a0` | `P7d:L1216` | Iterates slot entities at (+0x118)->+0x108/+0x110 and refreshes components. |
| `p_SkillUiViewer_BindSkillEntity` | `0x1404454e0` | `P7d:L2110` | Reads skill tier/stats (+0xb0/+0xb8), updates observables, refreshes upgrade preview. |
| `p_SkillUiViewer_SetVisibleRecursive` | `0x140445480` | `P7c:L352` | Called by EntityCpntPlayerResultStatBookPage::vf28/29/32 and 0x140444fd0; sets visibility byte +0x85 and recurses over child viewer array +0xb0 (stride 0x28). |
| `p_SkillUiViewer_UnsubscribeSkillSignals` | `0x140445be0` | `P7c:L358` | Registered via 0x14044c480 in oe::dt::SkillUiViewerEntityCpnt::vf5; unsubscribes bound skill tier (+0x1c0), update (+0x1a0 via 0x14044bcf0), and unlock (+0x70->+0x58) signals. |
| `p_SkillUiViewer_UnsubscribeSkillUpdateChannel` | `0x14044bcf0` | `P7c:L364` | Called by SkillUiViewerEntityCpnt::vf8, 0x1404446b0, 0x140444fd0, 0x140445be0; removes (viewer, 0, &LAB_14044c720) via p_SignalChannel_RemoveAtIndex. |
| `p_StatusUiViewer_Ctor` | `0x140391880` | `P7d:L1552` | Constructs oe::dt::StatusUiViewerEntityCpnt. |
| `p_StatusUiViewer_Dtor` | `0x140391a80` | `P7d:L1558` | Called by oe::dt::StatusUiViewerEntityCpnt::vf2; destroys collector selector, signal, base. |
| `p_StatusUiViewer_GetClassId` | `0x140391860` | `P7d:L1546` | Vftable slot 0/9 on oe::dt::StatusUiViewerEntityCpnt(/Settings); returns DAT_141478da0. |
| `p_StatusUiViewer_InitFromModifierSettings` | `0x140443750` | `P7d:L2104` | Called by StatusUiViewer::vf28; finds ModifierAppSettingsSection and binds tier observables. |
| `p_StatusUiViewer_TickAll` | `0x140443550` | `P7d:L2098` | Called by str_StatusUiViewerEntityCpnt_Value_update; updates modifier observables across viewers. |
| `p_StdVectorU16_EmplaceReallocate` | `0x140c0d090` | `P7b:L556` | MSVC std::vector<uint16_t>::_Emplace_reallocate (1.5x growth, allocates uVar5*2 via Std_AllocateBytes). |
| `p_TipsUiDisplay_BindActionList` | `0x1402563c0` | `P7c:L64` | Called by 0x1404446b0 and 0x1404467f0; binds action list at this+0x78, updates label via 0x140256200, and dispatches count via p_SignalChannel_DispatchU32(this+0x60). |
| `p_TipsUiDisplay_UpdateActionLabel` | `0x140256200` | `P7c:L58` | Called by 0x1402563c0 (near str_Dt_Tips_Ui_Display); queries oCDtEncyclopediaSceneContext, resolves action slot label (s_Explo_BasicAttack/s_Options_BasicAttack), updates text signals +0x20/+0x40. |
| `p_TlsRng_NextFloat01` | `0x140517b30` | `P7a:L322` | Called by Hero_GrantMagicalObject, EnemyCamp_TierSelector, EnemyCamp_TribeEntryBuilder; steps TLS PCG-RXS-M-XS-32 state at TLS+0xff4c and returns float in [0, 1) (* 2^-31). |
| `p_UI2dCanvas_DrawClippedLine` | `0x1405be450` | `P7d:L2344` | Clips and draws a 2D line segment with thickness/color for UI ramps and windows |
| `p_UI2dTransform_DrawScaledLine` | `0x1405c7fa0` | `P7d:L2350` | Scales/translates 2D endpoints by +0x30/+0x34/+0x38 and calls p_UI2dCanvas_DrawClippedLine |
| `p_UIEdit_BuildDisplayText` | `0x14055bf70` | `P7d:L2320` | Formats/updates oCUIEdit/oCUISpinner display text buffer when visible (vf4) |
| `p_UIEdit_CommitPendingText` | `0x14055ce20` | `P7d:L2326` | Compares and commits pending edit text buffer on oCUIEdit::vf23 |
| `p_UIFocusNav_FindNeighborSlot0` | `0x1406a38e0` | `P7d:L2506` | Resolves next focusable UI widget along neighbor link +0x390 (direction 0) with cycle guard |
| `p_UIFocusNav_FindNeighborSlot1` | `0x1406a3aa0` | `P7d:L2512` | Resolves next focusable UI widget along neighbor link +0x398 (direction 1) with cycle guard |
| `p_UIFocusNav_FindNeighborSlot2` | `0x1406a3c60` | `P7d:L2518` | Resolves next focusable UI widget along neighbor link +0x3a0 (direction 2) with cycle guard |
| `p_UIFocusNav_FindNeighborSlot3` | `0x1406a3e20` | `P7d:L2524` | Resolves next focusable UI widget along neighbor link +0x3a8 (direction 3) with cycle guard |
| `p_UIFocusNav_MarkVisitedNode` | `0x1406a37e0` | `P7d:L2500` | Inserts/checks UI focus widget in visited-node list during directional traversal to prevent cycles |
| `p_UIFocusNav_MoveFocusDir0` | `0x1406a6600` | `P7d:L2530` | Moves active UI focus along direction 0 (+0x390) via p_UIFocusNav_FindNeighborSlot0 |
| `p_UIFocusNav_MoveFocusDir1` | `0x1406a6680` | `P7d:L2536` | Moves active UI focus along direction 1 (+0x398) via p_UIFocusNav_FindNeighborSlot1 |
| `p_UIFocusNav_MoveFocusDir2` | `0x1406a6700` | `P7d:L2542` | Moves active UI focus along direction 2 (+0x3a0) via p_UIFocusNav_FindNeighborSlot2 |
| `p_UIFocusNav_MoveFocusDir3` | `0x1406a6780` | `P7d:L2548` | Moves active UI focus along direction 3 (+0x3a8) via p_UIFocusNav_FindNeighborSlot3 |
| `p_UIWidget_IsHierarchyVisible` | `0x140550620` | `P7d:L2314` | Walks UI widget chain checking visibility flag bit 0x20 at +0x234, called by oCUIButton/oCUIEdit |

<a id="sec-3-combat"></a>

## 3. Hero, Character, Ability & Combat Internals (199)

Internal hero/character controller routines, ability execution steps, combo chains, stat/value operators, projectiles, and non-promoted combat helpers.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_AbilityController_AllocStateId` | `0x1402efdf0` | `P7a:L64` | Called exclusively by AbilityController_Ctor and oCDtEntityCpntAbilityController::vf8; allocates 4 bytes initialized to 0xffffffff. |
| `p_AbilityController_CanAcceptInputSlot` | `0x1402c63c0` | `P7b:L4` | Called by 0x1403ac2c0 and 0x1403ac440; checks ability block flag (+0xe8/+0xf0), override flag (+0x118/+0x120), and settings input slot match (+0x400/+0xf8 == param_2). |
| `p_AbilityController_EnqueueCooldown` | `0x1402c8c30` | `P7b:L58` | Called by 0x1402c7f70 and 0x1402c7d10; pushes cooldown value from ctrl+0x158/+0x160 onto circular cooldown queue ctrl+0x70/+0x78/+0x80/+0x88. |
| `p_AbilityController_MarkAimLocked` | `0x1402c65d0` | `P7d:L700` | Called by p_HeroController_UpdateAbilityAimAndInput; sets lock +0x9a=1 and notifies +0xa0. |
| `p_AbilityController_OnExecutionFinished` | `0x1402c76f0` | `P7b:L34` | Ability completion callback (@rdata 0x140f25d60); sets finished flag +0x95=1, dispatches bool channels +0x2c0/+0x2e0, calls 0x1402c7f70 and 0x1402c7810. |
| `p_AbilityController_RefreshActiveVariant` | `0x1402c7eb0` | `P7c:L70` | AbilityController callback (near p_AbilityController_*); evaluates active variant index via 0x1402c7ef0, updates +0x378 on change, and dispatches signal channel +0x338. |
| `p_AbilityController_SetNetFlag0` | `0x1402ca0d0` | `P7b:L64` | AbilityController callback (@rdata 0x140f26268); writes *(ctrl+0x180)=param_2, dispatches bool signal ctrl+0xf8, marks net component dirty via 0x140720000. |
| `p_AbilityController_SetNetFlag1` | `0x1402ca130` | `P7b:L70` | AbilityController callback (@rdata 0x140f262d0); writes *(ctrl+0x181)=param_2, dispatches bool signal ctrl+0x118, marks net component dirty via 0x140720000. |
| `p_AbilityController_StartNextCooldown` | `0x1402c8b80` | `P7b:L52` | Called by 0x1402c66c0 and 0x1402c7f70; pops next queued cooldown from circular buffer ctrl+0x70/+0x84/+0x88 (or base +0x158/+0x160), computes duration via 0x1402c8810 into ctrl+0x90. |
| `p_AbilityController_SyncMaxCharges` | `0x1402c82b0` | `P7d:L706` | Called by 0x1402c7b10/8380; reads max charges (+0x228/+0x230), updates observable +0x2a0. |
| `p_AbilityController_TickAll` | `0x1402c66c0` | `P7b:L16` | Called exclusively by str_Dt_Ability_Controller schedule step; iterates active AbilityControllers, ticks cooldowns via FloatObservable_Set and 0x1402c8b80. |
| `p_AbilityController_TriggerAction` | `0x1402c6500` | `P7b:L10` | Called by 0x1403ac440; writes trigger slot *(ctrl+0xd0)=param_2 and cycles action component *(ctrl+0xa0) via EntityComponent_RunDeactivate and 0x140711a20. |
| `p_AbilityController_UpdateRechargeFlag` | `0x1402c7810` | `P7b:L40` | Called by 0x1402c72f0 and 0x1402c76f0; compares current charges **(uint**)(ctrl+0x370) against max charges (+0x228/+0x230) and sets recharge flag *(ctrl+0x97)=1. |
| `p_AbilityCtrlListener_OnChargeCountChanged` | `0x1402c9ff0` | `P7c:L76` | AbilityCtrlListener callback registered by 0x1402c98c0 on abilityCtrl+0x308; clamps count >= 0, stores +0x178, dispatches +0xb8, and marks net component dirty (0x140720000). |
| `p_Attack_CancelPendingTimer` | `0x1403c6df0` | `P7c:L232` | Registered via 0x14040cc30 in oIDtEntityCpntAttack::vf31; removes timer handle this+0x80 from scene timer manager (+0x1c0). |
| `p_AttackCombo_AdvanceComboStep` | `0x1403c9ef0` | `P7d:L1834` | Called by p_AttackCombo_TickAll; selects and activates next attack step (0x1403ca140/a460). |
| `p_AttackCombo_CountEnabledSteps` | `0x1403ca0c0` | `P7c:L256` | Called by oCDtEntityCpntAttackCombo::vf30/vf31 and 0x1403c9ef0; counts enabled combo steps in this+0xf0 (stride 0x108) and dispatches count to +0x130. |
| `p_AttackCombo_GetCurrentStep` | `0x1403ca140` | `P7c:L262` | Called by oCDtEntityCpntAttackCombo::vf31..vf35 and 0x1403c9ef0; returns enabled combo step matching current index *(int*)(this+0x100) (fallback index 0). |
| `p_AttackCombo_StartStep` | `0x1403ca460` | `P7c:L274` | Called by oCDtEntityCpntAttackCombo::vf31 and 0x1403c9ef0; subscribes step-finished callback, enters p_AttackComboStep_ActivePhaseState (0x1403c8a80), and notifies step+0x50. |
| `p_AttackCombo_StopStep` | `0x1403ca620` | `P7c:L280` | Called by oCDtEntityCpntAttackCombo::vf32 and 0x1403c9ef0; unsubscribes step-finished callback, exits step FSM (0x14026f1d0), clears FSM, and notifies step+0x50. |
| `p_AttackCombo_TickAll` | `0x1403ca240` | `P7c:L268` | Called exclusively by str_oCDtEntityCpntAttackCombo_State_update; updates active AttackCombo input state and consumes buffered/auto-repeat inputs to advance combo via 0x1403c9ef0. |
| `p_AttackComboStep_ActivePhaseState` | `0x1403c8a80` | `P7c:L238` | Called by 0x1403ca460; combo step FSM active phase (0=enter, 1=exit): binds callbacks, activates step component +0xc8, subscribes completion (0x14040b8b0), or transitions to recovery (0x1403c8ef0). |
| `p_AttackComboStep_DispatchFinished` | `0x1403c9180` | `P7c:L250` | Registered via 0x14040b8d0 in 0x1403fc190/0x1403fc280; dispatches step completion signal list this+0xf0 with safe deferred removal. |
| `p_AttackComboStep_MakeActivePhaseClosure` | `0x140401790` | `P7c:L328` | Called by 0x1403ca460; builds 0x18-byte FSM state closure {step, 0, &LAB_14040db00} for active combo step phase. |
| `p_AttackComboStep_MakeRecoveryPhaseClosure` | `0x1404017d0` | `P7c:L334` | Called by 0x1403c8a80, 0x1403c8dc0, 0x1403c8e20; builds 0x18-byte FSM state closure {step, 0, &LAB_14040db20} for combo step recovery phase. |
| `p_AttackComboStep_RecoveryPhaseState` | `0x1403c8ef0` | `P7c:L244` | Called by 0x1403c8a80; combo step FSM recovery phase (0=enter, 1=exit): activates/deactivates recovery component +0xd0 and subscribes/unsubscribes completion via 0x1403fc190/0x1403fc280. |
| `p_AttackComboStep_SubscribeRecoveryDone` | `0x1403fc190` | `P7c:L310` | Called by 0x1403c8ef0 and 0x1403c90c0; subscribes completion thunk LAB_14040b8d0 (p_AttackComboStep_DispatchFinished) onto recovery signal channel. |
| `p_AttackComboStep_UnsubscribeRecoveryDone` | `0x1403fc280` | `P7c:L316` | Called by 0x1403c8ef0 and 0x1403c90c0; removes LAB_14040b8d0 listener from recovery signal channel via p_SignalChannel_RemoveAtIndex. |
| `p_AttackHit_ResolveSourceComponent` | `0x14081c510` | `P7a:L232` | Called by HeroStats_OnDamageTaken, NamedEvent_EmitNetworkDamageFromHit, Emit_ADD_MODIFIER, oCEntityCpntHittable::vf31/32; returns cached *(hit+0x90) or resolves entity handle *(hit+0x80) via 0x140726090 and indexes component slot *(ushort*)(hit+0x88). |
| `p_AttackPosComputer_Evaluate` | `0x140819440` | `P7d:L3538` | Evaluates valid attack position around target using navmesh query and range check (+0x100) |
| `p_AttackPosComputer_UpdateBatch` | `0x140819330` | `P7d:L3532` | Schedule step callback (oCEntityCpntAttackPosComputer - Signal update) invoking Evaluate |
| `p_BarkSetup_UpdateBatch` | `0x140877ea0` | `P7d:L3946` | Schedule step callback (BarkSetup update) ticking active bark cooldown/setup states |
| `p_BasicDamage_CopyFields` | `0x1403ca850` | `P7c:L286` | Called by oCDtDamage::vf4, oCDtProcessedDamage::vf4/vf5, oCBasicDamage::vf4, oCBasicProcessedDamage::vf4; copies base damage fields +0x08..+0x82. |
| `p_CharacterController_ApplyActionChannel` | `0x1403c3eb0` | `P7d:L1786` | Called by CharacterController::vf21; activates/deactivates action slot +0x570[slot] and timer +0xbac. |
| `p_CharacterController_BindStateThunk_A` | `0x140401050` | `P7d:L1948` | Called by 0x1403c2390; binds state callback thunk LAB_14040d760. |
| `p_CharacterController_BindStateThunk_B` | `0x140401090` | `P7d:L1954` | Called by 0x1403c2390; binds state callback thunk LAB_14040d780. |
| `p_CharacterController_BindStateThunk_C` | `0x1404014d0` | `P7d:L2008` | Called by 0x1403c2390; binds state callback thunk LAB_14040d9a0. |
| `p_CharacterController_BindStateThunk_D` | `0x140401510` | `P7d:L2014` | Called by 0x1403c2390; binds state callback thunk LAB_14040d9c0. |
| `p_CharacterController_BindStateThunk_E` | `0x140401590` | `P7d:L2020` | Called by 0x1403c2390; binds state callback thunk LAB_14040da00. |
| `p_CharacterController_BindStateThunk_F` | `0x1404015d0` | `P7d:L2026` | Called by 0x1403c2390; binds state callback thunk LAB_14040da20. |
| `p_CharacterController_CanAcceptMovement` | `0x1403c3770` | `P7d:L1780` | Called by CharacterController::vf30/32; checks not staggered (0x1403c0900) and movement-lock flags. |
| `p_CharacterController_GetAbilitySlotDamageBonus` | `0x1403c1330` | `P7c:L226` | Called exclusively by 0x1403be4a0; reads base value 0x17032652 and overrides from per-ability-slot (0..6) entity values 0x1b8db6e4..0x1b8db6ef. |
| `p_CharacterController_IsInIdleActionState` | `0x140390fe0` | `P7c:L166` | Called by oCDtEntityCpntCharacterController::vf34 and 0x1403c3360; returns true when FSM state fn at +0x2b8 equals FUN_1403c09e0 and substate +0x2c0 == 0. |
| `p_CharacterController_RefreshAllActionStates` | `0x1403c2a60` | `P7d:L1762` | Invokes 0x1403c0e00, 0x1403c1040, 0x1403bf650, and 0x1403c2aa0. |
| `p_CharacterController_StateDead` | `0x1403c09e0` | `P7d:L1756` | Called by CharacterController::vf30/32; death state subscribing revive channel (0x1403fbe30). |
| `p_CharacterController_StateStaggered` | `0x1403c0900` | `P7d:L1750` | Called by CharacterController::vf30/32; staggered state managing stagger timer (+0x33c). |
| `p_CharacterController_TriggerRevive` | `0x1403c3280` | `P7d:L1774` | Sets reviving flag +0x9f4, reads revive duration, triggers "revive" animation/event. |
| `p_CharacterController_UpdateStaggerRatio` | `0x1403c2c10` | `P7d:L1768` | Called by CharacterController::vf32; updates stagger ratio FloatObservable +0x8b0. |
| `p_CharacterControllerNetData_ClearQueue` | `0x1403c4440` | `P7d:L1804` | Called by CharacterControllerNetworkData::vf2 and 0x1403c42a0; frees queued net-action list. |
| `p_CharacterControllerNetData_Serialize` | `0x1403c42a0` | `P7d:L1798` | Called by CharacterControllerNetworkData::vf4; serializes action state and queued net actions list. |
| `p_CharacterControllerNetworkData_Alloc` | `0x140400a70` | `P7d:L1936` | Allocates 0x118-byte oCDtEntityCpntCharacterControllerNetworkData. |
| `p_CharacterLocomotion_MovingState` | `0x140810630` | `P7c:L526` | Called by 0x1408111a0 (oCEntityCpntCharacterLocomotion::vf28) and 0x140811450; locomotion FSM moving state (enter/exit/tick): integrates speed & yaw steering, updates FloatObservables, syncs net component. |
| `p_CharacterLocomotion_SetHeadingAngle` | `0x140811070` | `P7c:L532` | Called by 0x1408104b0 and 0x140810630; wraps yaw angle into [-pi, pi), stores +0x2d8, and dispatches XZ unit forward vector to this+0x170. |
| `p_CharacterLocomotion_SyncYawFromEntity` | `0x1408113c0` | `P7d:L3514` | Extracts yaw from entity transform, wraps to [-pi,pi], resets steering velocity |
| `p_CharacterLocomotionNetData_Alloc` | `0x14082ccd0` | `P7d:L3610` | Allocates 0xd8B oCEntityCpntCharacterLocomotionNetworkData |
| `p_CharacterNetActionNode_Alloc` | `0x140400ad0` | `P7d:L1942` | Called by 0x1403c3d30/c42a0; allocates linked-list node for queued net actions. |
| `p_CharacterNetActionState_Serialize` | `0x1403c4120` | `P7d:L1792` | Called by 0x1403c42a0; serializes u8 action ID (+0x10), floats (+0x14/+0x18), u32 (+0x1c). |
| `p_CombatEvent_FinalizeAndDestroy` | `0x1403fc3a0` | `P7a:L250` | Called by Entity_ResolveAttackHits, NamedEvent_EmitNetworkDamageFromHit, RemoteDamageTarget_OnModifierAdded/Removed; calls obj->vftable[3] (+0x18) then tail-calls deleting dtor obj->vftable[0](obj, 1). |
| `p_DamageStatusEffectVector_CopyAssign` | `0x140249fd0` | `P7c:L46` | Called by 0x140247600 and 0x1403ca910; copy-assigns vector of 0x14-byte status-effect entries (oCDtDamage+0xc0), growing via 0x14024db00 or shrinking via _realloc_base/Crt_Free. |
| `p_DeliveryPoint_TrySubmitIngredients` | `0x1403005d0` | `P7d:L946` | Checks hero ingredient count (0x1403a3330) and dispatches oCDtNamedEventDPCollectIngredient. |
| `p_DtDamage_Alloc` | `0x14020fa90` | `P7c:L34` | Called by oCDtDamage::vf4 and oCDtEntityCpntDamage::vf30; allocates 0x130 bytes, constructs oCDtDamage, and invokes vf3. |
| `p_DtDamageFeedback_Alloc` | `0x14020fae0` | `P7c:L40` | Called by DtGame_Init, oCDtDamageFeedback::vf3, and Entity_ResolveAttackHits; allocates 0x38 bytes, sets oCDtDamageFeedback::vftable, and invokes vf1. |
| `p_DtProcessedDamage_Alloc` | `0x14020fa30` | `P7c:L28` | Called by DtGame_Init and oCDtProcessedDamage::vf4; allocates 0xf0 bytes, zero-fills, constructs oCDtProcessedDamage, and invokes vf3. |
| `p_EntityValue_SetIntValue` | `0x1403fb650` | `P7d:L1906` | Called by str_Fall_Again; packs int param_3 into temporary oCEntityValueUnion and commits via 0x1407054a0. |
| `p_EntityValueEntry_CopyAssign` | `0x140746b80` | `P7d:L3010` | Copies oCEntityValueEntry fields and EntityValueUnion payload (EntityValueEntry_Ctor) |
| `p_EntityValueEntryVector_AssignRange` | `0x14076b8e0` | `P7d:L3124` | Copies/resizes oCEntityValueEntry array (oCEntityCpntModifierHolder::vf24) |
| `p_EntityValueEntryVector_EraseAt` | `0x14076bb30` | `P7d:L3130` | Destructs 0x38B entry at index param_2 and compacts array (p_EntityValueStore_RemoveModifierEvent) |
| `p_EntityValueModifierAddComputer_Alloc` | `0x14044bfc0` | `P7a:L124` | Called by EntityValueStore_ApplyModifierEvent (kind 0); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierAddComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierList_ForEach` | `0x1406ec640` | `P7a:L172` | Called by EntityValueStore_InitBaseValues, EntityValueStore_Recompute, EntityValueStore_ApplyModifierEvent; iterates modifier ptrs at *(param_1+0x20) (count +0x28) invoking param_2->vftable[3] (+0x18). |
| `p_EntityValueModifierList_InsertAndNotify` | `0x1406ec6a0` | `P7a:L178` | Called by EntityValueStore_ApplyModifierEvent; obtains modifier via 0x1406f8790, prepends if *(float*)(mod+0x3c) <= 0.0 else appends to list+0x20, then notifies list+8 via 0x1401fd6f0. |
| `p_EntityValueModifierList_RemoveMatching` | `0x1406ec790` | `P7b:L142` | Called by 0x14074a390 and 0x14074b7f0; finds modifier matching (source, id) at +0x30/+0x38, deletes via NamedEvent_Delete, compacts array, notifies +8 via p_SignalChannel_DispatchPtr. |
| `p_EntityValueModifierMap_EraseKey` | `0x14076be20` | `P7d:L3142` | Erases entry by key from modifier SwissTable (p_EntityValueStore_RemoveModifierEvent) |
| `p_EntityValueModifierMap_FindKey` | `0x14076e010` | `P7d:L3160` | SwissTable lookup by 32-bit key in entity modifier map |
| `p_EntityValueModifierMap_FindOrInsert` | `0x14076ed80` | `P7d:L3190` | SwissTable find-or-insert by 32-bit key for EntityValueStore_ApplyModifierEvent |
| `p_EntityValueModifierMap_PrepareInsertSlot` | `0x14076f210` | `P7d:L3196` | SwissTable slot probing and growth trigger for p_EntityValueModifierMap_FindOrInsert |
| `p_EntityValueModifierMap_Rehash` | `0x14076fc20` | `P7d:L3202` | Allocates grown SwissTable control/slot arrays and rehashes entity modifier map |
| `p_EntityValueModifierMaxComputer_Alloc` | `0x14044c1a0` | `P7a:L142` | Called by EntityValueStore_ApplyModifierEvent (kind 3); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierMaxComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierMinComputer_Alloc` | `0x14044c240` | `P7a:L148` | Called by EntityValueStore_ApplyModifierEvent (kind 4); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierMinComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierMultComputer_Alloc` | `0x14044c100` | `P7a:L136` | Called by EntityValueStore_ApplyModifierEvent (kind 2); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierMultComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierOldestComputer_Alloc` | `0x14044c380` | `P7a:L160` | Called by EntityValueStore_ApplyModifierEvent (kind 6); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierOldestComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierReduceComputer_Alloc` | `0x14044c2e0` | `P7a:L154` | Called by EntityValueStore_ApplyModifierEvent (kind 5); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierReduceComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierSubComputer_Alloc` | `0x14044c060` | `P7a:L130` | Called by EntityValueStore_ApplyModifierEvent (kind 1); allocates 0x28 bytes, calls EntityValueUnion_CopyAssign, sets oCEntityValueModifierSubComputer::vftable, calls vftable[1]. |
| `p_EntityValueModifierVector_AssignRange` | `0x14076bc00` | `P7d:L3136` | Copies/resizes oCEntityValueModifier vector for p_EntityValueStore_RecalculateValueModifiers |
| `p_EntityValueStore_GetModifierHolderPersistentData` | `0x14030d830` | `P7a:L166` | Called by EntityValueStore_ApplyModifierEvent; calls Entity_LookupMagicalObjectComponent and checks RTTI IsKindOf (+0x58) against DAT_141477c88 (oCEntityCpntModifierHolderPersistentData). |
| `p_EntityValueStore_RecalculateValueModifiers` | `0x14074bb70` | `P7d:L3016` | Builds oCEntityValueModifier, reconciles active modifiers on value store, and notifies listeners |
| `p_EntityValueUnion_NetSerialize` | `0x14082aa50` | `P7d:L3604` | Switches on EntityValueUnion type tag (+0x18) to bit-serialize/deserialize every supported union variant |
| `p_EntityValueUnion_ResolveResource` | `0x14082ba30` | `P7a:L298` | Called by EntityValueStore_ApplyModifierEvent, ModifierValueDesc_Ctor, StatusValueDefs_Register (387 callers); resolves resource ref by type tag (+0x18: 5->0x1406886f0, 6->oCTexture DAT_1414773f0, 9->oCMaterial DAT_1414776d0) via ResourceRef_Resolve + 0x1400bf810. |
| `p_EntityValueUnionArray_DefaultConstruct` | `0x1404006e0` | `P7d:L1924` | Called by oCDtEntityCpntDamage::vf30 and 0x1403faaf0; constructs param_2 oCEntityValueUnion items. |
| `p_EntityValueUnionVector_CopyAssign` | `0x14024a730` | `P7c:L52` | Called by 0x140247600, 0x1403ca910, oCTMetaAttribute<oe::Vector<oCEntityValueUnion> >::vf8, and TemporaryStackableValueCpntPersistentData; copy-assigns oe::Vector<oCEntityValueUnion>. |
| `p_EntityValueUnionVector_Resize` | `0x1403faaf0` | `P7d:L1900` | Called by 0x1403cf380 and str_GlobalValueSceneContext; grows vector and constructs elements (0x1404006e0). |
| `p_GameEventListener_OnAccumulateFloatStat` | `0x140695010` | `P7d:L2488` | Checks event filter, adds nonzero float payload to +0x14 stat, and fires callback +0x38 |
| `p_GameEventListener_OnRecordLastStat` | `0x140695190` | `P7d:L2494` | Checks event filter, increments count +0x10, stores latest stat at +0x14, and fires callback +0x38 |
| `p_GameStateStack_FindSessionState` | `0x1402af770` | `P7d:L562` | Called by 0x140283970; walks state list +0x8 until vcall 0 returns DAT_1414782f8. |
| `p_GpnInConeTester_TestTarget` | `0x1404afbf0` | `P7c:L370` | Called by 0x1404b0200 and oCGpnInConeTester::vf2; tests horizontal XZ cone (origin, dir, minRange, maxRange, halfAngle) against target circle (pos +0x2c/+0x34, radius +0x44). |
| `p_GpnInLineTester_TestTarget` | `0x1404afee0` | `P7c:L376` | Called exclusively by oCGpnInLineTester::vf2; tests horizontal XZ line/capsule box (start, end, width) against target circle (pos +0x2c/+0x34, radius +0x44). |
| `p_GpnProjectileAttack_CollectTargetsInLine` | `0x14083e010` | `P7d:L3664` | Runs spatial query callback (FUN_14083f510) collecting hittable Gpn targets along projectile line |
| `p_GpnProjectileAttack_CompareTargetDistXZ` | `0x14083e330` | `P7d:L3670` | Comparator ordering hit targets by XZ surface distance (distXZ - radius) from projectile origin |
| `p_GpnProjectileAttack_OnQueryHitCallback` | `0x14083f510` | `P7d:L3682` | Spatial query visitor appending hit candidate pointer to projectile hit list +0xf0/+0xf8 via Vector_Grow |
| `p_GpnProjectileAttack_StepDamageAllInLine` | `0x14083dfc0` | `P7d:L3658` | oCEntityCpntGpnProjectileAttack step: calls DamageAllHittableGpnInLineST_Col on active projectiles |
| `p_GpnProjectileAttack_StepSweepSegment` | `0x14083dc90` | `P7d:L3652` | oCEntityCpntGpnProjectileAttack step: sweeps projectile travel segment (+0xd0->+0xdc) against physics world |
| `p_GpnProjectileAttack_StepTickHitCooldowns` | `0x14083db60` | `P7d:L3646` | oCEntityCpntGpnProjectileAttack step: updates origin and ticks per-target hit cooldowns |
| `p_GpnTargetAttack_ApplyHitToTarget` | `0x14083bde0` | `P7d:L3640` | Builds oCEntityHitData, activates hit feedback, emits NamedEvent_EmitNetworkDamageFromHit (vf28) |
| `p_GroupLevelComponent_AllocLevelXpPair` | `0x1402f0020` | `P7a:L70` | Called exclusively by GroupLevelComponent_Ctor and oCDtEntityCpntGroupLevel::vf8; allocates 8 bytes initialized to 1 (level=1, xp=0). |
| `p_HeroController_BindActionThunk_A` | `0x1404011d0` | `P7d:L1966` | Called by 0x1403a86d0/ac440; binds state callback thunk LAB_14040d820. |
| `p_HeroController_BindInteractingThunk` | `0x140401210` | `P7d:L1972` | Called by 0x1403a86d0/aab00; binds state callback thunk LAB_14040d840. |
| `p_HeroController_BindStateThunk_C` | `0x140401310` | `P7d:L1984` | Called by 0x1403a8530/86d0; binds state callback thunk LAB_14040d8c0. |
| `p_HeroController_BindStateThunk_D` | `0x140401390` | `P7d:L1990` | Called by 0x1403a8530/86d0; binds state callback thunk LAB_14040d900. |
| `p_HeroController_BindStateThunk_E` | `0x140401410` | `P7d:L1996` | Called by 0x1403a8530/86d0; binds state callback thunk LAB_14040d940. |
| `p_HeroController_BindStateThunk_F` | `0x140401450` | `P7d:L2002` | Called by 0x1403a8530/86d0; binds state callback thunk LAB_14040d960. |
| `p_HeroController_CancelActiveInteraction` | `0x1403aaae0` | `P7d:L1642` | Invokes 0x1403a83b0 and clears interaction target via 0x1403aa8f0(this, 0). |
| `p_HeroController_ClearPickedUpTarget` | `0x1403b0050` | `P7d:L1690` | Updates observable +0x1710, activates component, clears pointer +0x1730. |
| `p_HeroController_CollectDuplicateEligibleObjects` | `0x1403a4830` | `P7d:L1612` | Called by 0x140380380 and 0x1403b0f90..1430; collects eligible magical objects from +0xdb0. |
| `p_HeroController_ConsumeBufferedInput` | `0x1403a1d90` | `P7b:L82` | Processes buffered input slot hero+0x368+slot*0xd8 against window settings+0x280, invokes 0x1403abd20, clears overlapping keybinds via 0x140681540. |
| `p_HeroController_CreateMagicalObjectPersistentData` | `0x14039fd80` | `P7d:L1564` | Called by 0x1403b4820; allocates oe::dt::HeroMOPersistentData and snapshots magical object state. |
| `p_HeroController_DispatchInteractTrigger` | `0x1403aace0` | `P7d:L1660` | Queries Entity/GlobalEntityValueSceneContext and dispatches oCDtNamedEventInteraction. |
| `p_HeroController_EmitReviveLikedDislikedFlags` | `0x1403ab0f0` | `P7d:L1672` | Loops allies (+0x1498/+0x14a0) via p_HeroDef_IsLikedAlly, emits "Token"/"Liked_Ally"/"Disliked_Ally" flags. |
| `p_HeroController_EnterInteractingState` | `0x1403aab00` | `P7d:L1648` | Transitions hero action state machine (+0xc8) to 0x1403a6ec0 via 0x1403fa370. |
| `p_HeroController_EnterSkillSelectionWaitState` | `0x1403a38a0` | `P7c:L178` | Called by oCDtEntityCpntSandmanMenuUiController::vf29 and MagicMirrorMenuUiControllerEntityCpnt::vf29; transitions hero FSM (this+0x68) into FUN_1403a5560. |
| `p_HeroController_FilterOwnedMagicalObjects` | `0x1403a4570` | `P7d:L1606` | Called by 0x1402d9560 and 0x1403b1920..9e0; filters hero magical objects (+0xdb0) by rarity/criteria. |
| `p_HeroController_FinishInteraction` | `0x1403aabe0` | `P7d:L1654` | Clears +0x1760, activates completion component +0x1740, transitions state (+0xc8) to 0x1403a6ae0. |
| `p_HeroController_ForwardHeal50Achievement` | `0x14040b2e0` | `P7a:L76` | Called by oCDtEntityCpntHeroController::vf28 and NamedEvent_HeroUnsubscribeAll; moves string arg *param_3 out and calls str_HEAL_50_OR_MORE. |
| `p_HeroController_GetCurrentStateId` | `0x1403a36e0` | `P7d:L1594` | Called by AltarOfHeroesController::vf32, HeroController::vf22, str_Fall_Again; returns state ID (default 0xd). |
| `p_HeroController_GetIngredientCount` | `0x1403a3330` | `P7d:L1582` | Called by 0x1403005d0; scans hero ingredient array (+0x1dc0->+0x48, stride 0x18) for u16 count. |
| `p_HeroController_InAbilityState` | `0x1403a6b70` | `P7b:L88` | Hero state handler paired with p_HeroController_SetState (called by 0x1403a1cd0); on tick (param_2==2) calls 0x1403abfd0, 0x1403aa7d0, and 0x1403ac2c0. |
| `p_HeroController_IncrementReviveCount` | `0x1403ab0a0` | `P7d:L1666` | Activates +0x1420, increments revive u16 (+0x1dc0->+0x14), updates stat float (+0x1df0->+0xf0). |
| `p_HeroController_MakeInAbilityStateClosure` | `0x140401150` | `P7b:L106` | Called by 0x1403a1cd0 paired with 0x140401190; initializes closure {obj=param_2, fn=LAB_14040d7e0}. |
| `p_HeroController_MakeSkillSelectionStateClosure` | `0x140401290` | `P7c:L322` | Called by 0x1403a5560; builds 0x18-byte FSM state closure {hero, 0, &LAB_14040d880} for skill selection menu state. |
| `p_HeroController_ModifyIngredientCount` | `0x1403a3380` | `P7d:L1588` | Resolves IngredientDef (0x14031eb80), updates oSDtHeroIngredient entry, emits game event. |
| `p_HeroController_NotifyMagicalObjectMilestone` | `0x1403b54e0` | `P7d:L1744` | Checks MagicalObject milestone tier (<3) and notifies via 0x1403a12d0. |
| `p_HeroController_OnMagicalObjectChanged` | `0x1403a1520` | `P7d:L1570` | Called by 0x1402d6600; resolves MagicalObject component and refreshes inventory buff icons. |
| `p_HeroController_OrientTowardDirection` | `0x1403acdc0` | `P7b:L100` | Called by 0x1402c6af0 and 0x1403ac2c0; reads entity quaternion via vftable[11] (+0x58), normalizes target direction param_2, rotates hero orientation. |
| `p_HeroController_PopulateSkillChoiceCard` | `0x1403b2a40` | `P7c:L196` | Callback registered via 0x140401ad0 in 0x1403a5990; binds SkillUiViewerEntityCpnt to offered skill via 0x1404446b0, records viewer in hero+0x1390, and sets card enabled state. |
| `p_HeroController_ScaleValueBySkillCount` | `0x1403b3930` | `P7c:L214` | Registered via 0x140401970 in oCDtEntityCpntHeroController::vf28; scales param_2 by (sum_skills_e80..e90 * value(0x17099302) + 1.0). |
| `p_HeroController_SetAbilityActiveState` | `0x1403a1cd0` | `P7b:L76` | Called by 0x1402c6af0 and 0x1402c72f0; switches HeroController state machine at hero+0xc8 between p_HeroController_SetState (0x1403a6ae0) and 0x1403a6b70 via 0x1403fa370. |
| `p_HeroController_SetActiveTarget` | `0x1403aa8f0` | `P7a:L52` | Called by NamedEvent_HeroUnsubscribeAll and hero handlers; swaps hero+0x1758, deactivating old target+0x138 via 0x140711ab0 and unsubscribing LAB_14040b5b0 via 0x14051bfe0, then activating new target via EntityComponent_Activate and subscribing LAB_14040b5b0. |
| `p_HeroController_SetState` | `0x1403a6ae0` | `P7a:L46` | Called by HeroStats_OnDamageTaken and hero handlers; switches on state 0 (EntityComponent_Activate hero+0x300), 1 (deactivate hero+0x300 via 0x140711ab0), 2 (teardown 0x1403abfd0/0x1403aa7d0 and branch on hero+0xd80). |
| `p_HeroController_SpawnMagicalObjectEntity` | `0x1403b4600` | `P7d:L1732` | Called by HeroController::vf28 and 0x1403b4820; spawns magical object entity via EntityPool_AllocNode. |
| `p_HeroController_StateInteracting` | `0x1403a6ec0` | `P7d:L1636` | Called by HeroStats_OnDamageTaken and str_InteractionPending; active interaction state. |
| `p_HeroController_StateInteractionPending` | `0x1403a6bb0` | `P7d:L1630` | Called by str_InteractionPending; manages pending interaction state and emits INTERACTION_REQUEST. |
| `p_HeroController_SyncPendingSkillsToPersistentData` | `0x1403b3680` | `P7c:L208` | Called by 0x1403a5990 and 0x1403b34f0; syncs pending offered skill GUIDs and rarities from hero+0x1380 into oCDtEntityCpntHeroControllerPersistentData (DAT_1414778c8). |
| `p_HeroController_TickAll` | `0x1403a4e30` | `P7a:L82` | Iterates hero controller list, queries GlobalEntityValueSceneContext via GameScene_FindContextByTester, reads entity position via vftable[9], ages 5s/1s damage ring buffer at hero+0x1778/+0x1780, and calls 0x1403b24a0. |
| `p_HeroController_UpdateAbilityAimAndInput` | `0x1403ac2c0` | `P7b:L94` | Called by p_HeroController_SetState and 0x1403a6b70; orients hero via 0x1403acdc0 and checks active ability hero+0xd80 input acceptance via 0x1402c63c0. |
| `p_HeroControllerNetworkData_Alloc` | `0x1404008b0` | `P7d:L1930` | Allocates 0xd0-byte oCDtEntityCpntHeroControllerNetworkData. |
| `p_HeroDef_IsLikedAlly` | `0x14031a120` | `P7d:L1054` | Called by HeroStats_OnDamageDealt, str_Fall_Again, 0x1403ab0f0; checks heroDef+0x808 liked-ally array. |
| `p_HeroScene_RegisterFilteredEntityUnique` | `0x14025fcf0` | `P7d:L166` | Filters type 0x163985f5 and appends unique entity ptr to vector at this+0x20f8. |
| `p_HeroScoreSwissTable_PrepareInsert` | `0x1402b3070` | `P7d:L658` | Called by 0x1402b2bd0; prepare_insert for 0x110-byte HeroScoreData slots. |
| `p_HeroScoreSwissTable_Rehash` | `0x1402b4180` | `P7d:L676` | Called by 0x1402b3070; rehashes 0x110-byte HeroScoreData SwissTable slots. |
| `p_HeroSelect_CancelMatchmaking` | `0x1403e24e0` | `P7d:L1894` | Cancels matchmaking task, resets LobbyGs (0x140268900), logs cancel analytics. |
| `p_HitPoint_DispatchPostHealListeners` | `0x14082c240` | `P7c:L598` | Called by 0x140820a90 and 0x140821470; dispatches post-heal signal channel (this+0x80) with (requested, applied, sourceTag, sourceEntity, flag) and safe deferred removal. |
| `p_HitPoint_DispatchPreHealModifiers` | `0x14082c3c0` | `P7c:L604` | Called by 0x140820a90 and 0x140821470; dispatches pre-heal modifier signal channel (this+0x68) with (&healAmount, &sourceTag) and safe deferred removal. |
| `p_HitPointCpnt_OnNetHpModification` | `0x140821470` | `P7d:L3580` | Applies replicated HP modification event (+0x50 delta, +0x54 val, +0x58 seq), fires heal/damage triggers |
| `p_HitPointNetData_Alloc` | `0x14082ce70` | `P7d:L3616` | Allocates 0xd8B oCEntityCpntHitPointNetworkData |
| `p_HittableListener_OnHealthGainedCheckThreshold` | `0x140383440` | `P7c:L160` | Called via 0x14038e9a0 from oCDtEntityCpntHittableListener::vf30; checks hp/maxHp against DarkTalesAppSettingsSection+0x110 threshold and deactivates low-HP component this+0x428. |
| `p_HittableListener_SetBoolAndMarkNetDirty` | `0x1408254c0` | `P7d:L3598` | Writes bool +0x294, updates bool observable +0x198, marks network component dirty if replicated |
| `p_HittableListener_SetFloatAndMarkNetDirty` | `0x140825460` | `P7d:L3592` | Writes float +0x290, updates FloatObservable_Set(+0x178), marks network component dirty if replicated |
| `p_HittableListener_SetFloatStatAAndSync` | `0x140384620` | `P7d:L1504` | Sets float +0x490, updates FloatObservable +0x330, and marks net dirty via 0x140720000. |
| `p_HittableListener_SetFloatStatBAndSync` | `0x140384680` | `P7d:L1510` | Sets float +0x494, updates FloatObservable +0x350, and marks net dirty via 0x140720000. |
| `p_HittableListener_TriggerAndMarkNetDirty` | `0x140825410` | `P7d:L3586` | Fires EntityEventTrigger_Fire(+0x250) and marks oCEntityCpntNetwork dirty if replicated (+0x81) |
| `p_HittableListener_TriggerThresholdHigh` | `0x140384740` | `P7d:L1516` | If param_2>0 fires trigger +0x430, sets bool +0x4a3=1 / observable +0x410=1, syncs net. |
| `p_HittableListener_TriggerThresholdLow` | `0x1403847b0` | `P7d:L1522` | If param_2>0 fires trigger +0x458, sets bool +0x4a3=0 / observable +0x410=0, syncs net. |
| `p_ModifierSignal_UnsubscribeHandler` | `0x1406f66a0` | `P7a:L208` | Called by EntityValueStore_ApplyModifierEvent; scans callback array *param_1 for {obj==param_2, fn==LAB_1406fdb90} and removes via 0x14051bfe0. |
| `p_ModifierTierTable_FindEntryByFloat` | `0x14024f760` | `P7d:L142` | Called by 0x140443750 (StatusUiViewer); finds matching 0x48-byte tier threshold entry. |
| `p_ModifierValueDesc_Alloc` | `0x1406f84f0` | `P7a:L118` | Called by ModifierSettings_CreateDesc and StatusValueDefs_Register; allocates 0x80 bytes, constructs via ModifierValueDesc_Ctor, invokes vftable[1] (FUN_1400bb470). |
| `p_PowerUpCollector_InitFromSettings` | `0x14024f1b0` | `P7d:L136` | Vftable slot 3 on oCDtPowerUpEntityCollector and oCDtEntityModifierPowerUp; initializes power-up ref. |
| `p_PowerUpCpnt_CollectTargetEntities` | `0x1402e3700` | `P7d:L856` | Called by oCDtEntityCpntPowerUp::vf23 and str_power_up; collects power-up target entities. |
| `p_PowerUpCpnt_RequestCollect` | `0x1402e2da0` | `P7d:L850` | Called by 0x1403b2400; sets +0xe0=1 and dispatches/sends oCDtNamedEventPowerUpCollectRequest. |
| `p_PowerUpEntityCollector_GetClassId` | `0x14024e9c0` | `P7d:L124` | Vftable slot 0/12 on oCDtPowerUpEntityCollector(/Settings); returns DAT_141478310. |
| `p_PowerUpNetworkData_Alloc` | `0x1402f00c0` | `P7d:L928` | Allocates 0xd0-byte oCDtEntityCpntPowerUpNetworkData. |
| `p_RemoteDamageTarget_ApplyDamageBucket` | `0x1403d2060` | `P7d:L1852` | Called by 0x1403d4360/d5900; selects bucket (1/2/4), updates observable, dispatches hit (0x1403d24a0). |
| `p_RemoteDamageTarget_DispatchNetworkHit` | `0x1403d24a0` | `P7d:L1858` | Called by 0x1403d2060; scales hit data and emits NamedEvent_EmitNetworkDamageFromHit. |
| `p_RemoteDamageTarget_EmitStatusEvent` | `0x1403d5e80` | `P7d:L1876` | Called by 0x1403d4360/d64c0; builds oCNamedEventNetworkWithData int event and dispatches on authority. |
| `p_RemoteDamageTarget_GetOrLogModifierSlot` | `0x1403d22c0` | `P7a:L244` | Called by RemoteDamageTarget_OnModifierAdded and RemoteDamageTarget_OnModifierRemoved; returns slot->vftable[30] (+0xf0) if target+0x68+idx*8 is non-null, else formats backslash-joined path via 0x140710ef0 and returns 0. |
| `p_RemoteDamageTarget_OnEventHash` | `0x1403d5200` | `P7b:L136` | RemoteDamageTarget callback (@rdata 0x140f383e0); dispatches on hashes 0x19c98c42, 0x1f13cff5, 0x1b8f65d5 to 0x140663040 on target+0x1e8/+0x200/+0x218. |
| `p_RemoteDamageTarget_OnStatusNetEvent` | `0x1403d6090` | `P7d:L1882` | Copies received oCNamedEventNetworkWithData and activates status effect component. |
| `p_RemoteDamageTarget_TickAll` | `0x1403d4310` | `P7d:L1864` | Called by str_oCDtEntityCpntRemoteDamageTarget_Damage_update; ticks 0x1403d4360 per component. |
| `p_RemoteDamageTarget_TickDotAndDamage` | `0x1403d4360` | `P7d:L1870` | Called by 0x1403d4310; ticks 1s DOT accumulator (+0x98), resolves hits, applies damage buckets. |
| `p_SignalClosure_MoveAssign` | `0x14051bcf0` | `P7a:L286` | Called by HeroController_AddSkill, NamedEvent_HeroSubscribeAll, 0x1403aa8f0 (428 callers); destroys old closure, moves {vtable, fn} from param_2 to param_1, runs move op (2, dst, src) or copies inline payload. |
| `p_SignalNode_Alloc` | `0x140214980` | `P7a:L292` | Called before 0x14051bcf0 in HeroController_AddSkill, NamedEvent_HeroSubscribeAll, 0x1403aa8f0 (427 callers); allocates 0x20 bytes via _malloc_base and zero-initializes. |
| `p_SkillController_ApplyTierSignals` | `0x1402e9b40` | `P7a:L28` | Called by SkillController_SetTier and oCDtEntityCpntSkillController::vf28; dispatches tier-change channel ctrl+0x108 (0x14026ece0) and activates exactly one tier signal ctrl+0x128/+0x148/+0x168/+0x188 for tier 0..3 via 0x1402af350. |
| `p_SkillController_CompareChoiceOrder` | `0x1402e9a50` | `P7c:L100` | qsort comparator called by 0x1403b2b80 and 0x1404142a0; orders skill choices by lock flag (+0xc8), required hero rank (0x140317af0), and sort index (+0xcc). |
| `p_SkillController_GetQuestProgressRatio` | `0x140443910` | `P7c:L346` | Called by 0x1404446b0 and 0x1404454e0; returns float ratio prop(+0xf0/+0xf8) / prop(+0xe0/+0xe8), or 0.0 when max <= 0. |
| `p_SkillUnlock_GetRequiredHeroRank` | `0x140317af0` | `P7c:L124` | Called exclusively by 0x1402e9a50; scans lock conditions at +0xb8 for oe::dt::HeroRankGameLockConditionSettings (DAT_141478510) and returns required rank (+0xb0). |
| `p_SkinProfileDataSettings_Alloc` | `0x14032eec0` | `P7a:L58` | Called by HeroDef_Deserialize; allocates 0x498 bytes, calls oe::dt::SkinProfileDataSettings::ctor_or_dtor, invokes vftable[1] (+0x08). |
| `p_ValueOpContext_ReadVec3Var` | `0x14076b120` | `P7c:L484` | Called by 22 ValueOp node evaluators (0x1407687c0..0x140769ad0); reads oCEntityValueUnion variable slot and extracts Vec3 (tag==3) or zeroes output. |
| `p_ValueOpNode_EvalDistance2D` | `0x140769ad0` | `P7c:L478` | Function pointer referenced by oe::EntityCpntValueOperations::oCEntityCpntNodeSettings::vf3; evaluates two Vec3 inputs (child vf8 or 0x14076b120) and returns XZ Euclidean distance as double. |
| `p_ValueOpNode_EvalDistance2DSq` | `0x140769be0` | `P7d:L3106` | Evaluates EntityCpntValueOperations squared XZ distance dx^2+dz^2 |
| `p_ValueOpNode_EvalDistance3D` | `0x1407694c0` | `P7d:L3088` | Evaluates EntityCpntValueOperations 3D Euclidean distance sqrt(dx^2+dy^2+dz^2) |
| `p_ValueOpNode_EvalFloatUnaryOp` | `0x140768760` | `P7d:L3040` | Evaluates EntityCpntValueOperations unary float op via FUN_140d3a670 returning double |
| `p_ValueOpNode_EvalInverseLerp` | `0x140768190` | `P7d:L3034` | Evaluates EntityCpntValueOperations inverse lerp (x-a)/(b-a) guarded for b-a!=0 |
| `p_ValueOpNode_EvalVec3Angle` | `0x140769740` | `P7d:L3094` | Evaluates EntityCpntValueOperations angle/dot metric between two vec3s via FUN_140390160 |
| `p_ValueOpNode_EvalVec3Cross` | `0x140768a20` | `P7d:L3058` | Evaluates EntityCpntValueOperations vec3 cross product a x b |
| `p_ValueOpNode_EvalVec3Length` | `0x140769840` | `P7d:L3100` | Evaluates EntityCpntValueOperations vec3 magnitude sqrt(x^2+y^2+z^2) |
| `p_ValueOpNode_EvalVec3Lerp` | `0x140769ce0` | `P7d:L3112` | Evaluates EntityCpntValueOperations vec3 linear interpolation (1-t)*a+t*b |
| `p_ValueOpNode_EvalVec3NormalizeXZ` | `0x140768da0` | `P7d:L3070` | Evaluates EntityCpntValueOperations horizontal XZ normalization (y=0) |
| `p_ValueOpNode_EvalVec3Project` | `0x140768f30` | `P7d:L3076` | Evaluates EntityCpntValueOperations vec3 projection dot(a,norm(b))*norm(b) |
| `p_ValueOpNode_EvalVec3Scale` | `0x140769290` | `P7d:L3082` | Evaluates EntityCpntValueOperations scalar*vec3 multiplication |
| `p_ValueOpNode_EvalVec3Sub` | `0x1407688f0` | `P7d:L3052` | Evaluates EntityCpntValueOperations vec3 subtraction a-b |
| `p_ValueOpNode_EvalVec3Sum` | `0x1407687c0` | `P7d:L3046` | Evaluates EntityCpntValueOperations N-ary vec3 sum across operand list |
| `p_ValueOpNode_EvalVec3Transform` | `0x140768c80` | `P7d:L3064` | Evaluates EntityCpntValueOperations vec3 rotation/transform via FUN_14038ff20 |

<a id="sec-4-gameplay"></a>

## 4. Gameplay Systems, Scene Flow, AI, World & Items (155)

Scene lifecycle (`InGameGs`, `LobbyGs` non-UI), run roster, magical object drops/effects, entities/components, quests, spawning, and enemy AI.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_ActivityScoreVector_InsertDefault` | `0x140214300` | `P7d:L106` | Called by ActivityScoreEntityCpnt::vf28; grows and default-constructs ActivityScore entries. |
| `p_ActorActionCpnt_UnscheduleUpdate` | `0x1408357c0` | `P7d:L3634` | Removes oCEntityCpntActorAction update node +0xf8 from scene scheduler |
| `p_BasicLocomotionCpnt_Ctor` | `0x14081baa0` | `P7d:L3556` | Constructs oe::BasicLocomotionEntityCpnt with oIEntityCpnt and bool/vec3 EntityCpntValueSignal bases |
| `p_BasicLocomotionCpnt_GetTypeMeta` | `0x14081b6a0` | `P7d:L3550` | Shared vftable type-meta getter returning DAT_14147bf98 for oe::BasicLocomotionEntityCpnt |
| `p_DayNightCycle_BindStateCallback` | `0x140214a10` | `P7d:L112` | Called by DayNightCycle_InitCycle; binds state thunk LAB_1402457c0. |
| `p_DayNightCycleNetworkData_Alloc` | `0x140210670` | `P7d:L100` | Called by str_DayNightCycle; allocates 0x30-byte DayNightCycleSceneContext::oCCycleNetworkData. |
| `p_DeliveryPointNetworkData_Alloc` | `0x14030e3b0` | `P7d:L1000` | Allocates 0xd0-byte oCDtEntityCpntDeliveryPointNetwotkData. |
| `p_DreamShardsSpawnSelector_AppendEntities` | `0x14030d740` | `P7d:L988` | Called by DreamShardsEntitySelectorToSpawn::vf28; appends param_3 spawn entities. |
| `p_EnemyController_PickInitialHeroTarget` | `0x1403c6020` | `P7d:L1828` | Called by 0x1403c5e60; scans active hero list (+0xa0->+0x400) for alive target. |
| `p_EnemyController_SubscribeTargetUpdates` | `0x1403c5e60` | `P7d:L1810` | Registers enemy with target-update system (0x140711f90) and picks initial target (0x1403c6020). |
| `p_EnemyController_TickRetrieveTargets` | `0x1403c5ec0` | `P7d:L1822` | Called by str_Retrieve_hero_target_update; refreshes hero targets across active enemies. |
| `p_EnemyController_UnsubscribeTargetUpdates` | `0x1403c5e90` | `P7d:L1816` | Unregisters from target-update system (0x140712070) and clears target (0x1403c6130). |
| `p_EnemyDef_ResolveFromEntityRecursive` | `0x140315a70` | `P7d:L1048` | Called by HeroStats_OnDamageDealt and EnemyController::vf7; resolves enemy def recursively. |
| `p_EnemyFlagListSpawnSelector_BuildCandidatePool` | `0x14033a3b0` | `P7d:L1168` | Called by EnemyFlagListSpawnSelector::vf28; builds SearchFilter + CustomFlagFilter and picks spawn candidates. |
| `p_EnemyFlagListSpawnSelector_ClearSpawned` | `0x14033ad20` | `P7d:L1174` | Called by EnemyFlagListSpawnSelector::vf8/29; detaches and releases tracked spawns (+0x68/+0x70). |
| `p_EnemyFlagListSpawnSelector_GetClassId` | `0x140339f30` | `P7d:L1162` | Vftable slot 0/9 on oCDtEnemyFlagListEntitySelectorToSpawnEntityCpnt(/Settings); returns DAT_141478aa0. |
| `p_Entity_BroadcastNamedEventNetwork` | `0x140702dc0` | `P7d:L2638` | Optionally dispatches named event locally and transmits oCNamedEventNetworkMessage (0x157f6854) if networked |
| `p_Entity_ClearSweepHitList` | `0x1406e2970` | `P7d:L2578` | Releases and clears entity physics sweep hit list (+0x470/+0x478), called by p_BulletPhysics_SweepActiveShape |
| `p_Entity_DispatchImpulseListeners` | `0x1406e2850` | `P7c:L430` | Called by EntitySpawner_InstantiateRecord, oCEntityCpntBasicMove::vf28, and 0x140827100; dispatches entity impulse listener list at entity+0x450 with safe deferred removal. |
| `p_Entity_DispatchOrQueueNetEvent` | `0x1407262c0` | `P7d:L2854` | Routes event through oCEntityCpntNetwork if active (+0x64 & 8), otherwise dispatches locally via FUN_1406e2d90 |
| `p_Entity_EnableAndActivateComponents` | `0x1406e42e0` | `P7d:L2584` | Sets entity enabled bit 2 at +0x220, notifies listeners +0x228, and activates eligible components |
| `p_Entity_GetDebugNameView` | `0x1404a35b0` | `P7d:L2254` | Called by HeroStats_OnDamageDealt/Taken and str_Fall_Again; returns string view of entity name +0x48. |
| `p_EntityCollector_AppendResolvedEntity` | `0x140252870` | `P7d:L154` | Shared slot 6 on oCSpawnerGoEntityCollector and PeerHeroEntityCollector; appends non-null entity. |
| `p_EntityComponentMap_LookupRemoteDamageKey` | `0x1403fc3d0` | `P7d:L1918` | Called by 0x1403d4360 and RemoteDamageTarget handlers; probes SwissTable (+0x600) for key 0x170176e5. |
| `p_EntityCpntAnimClip_OnClipFinished` | `0x1407a60f0` | `P7d:L3262` | Activates completion output (+0xc8), marks clip finished (+0x15c=1), and notifies dependents |
| `p_EntityCpntAnimClip_ScheduleFinishCallback` | `0x1407a6130` | `P7d:L3268` | Resets timer +0x14c and registers anim-clip finish callback FUN_1407c87c0 when param_2 nonzero |
| `p_EntityCpntAnimClipNetData_Alloc` | `0x1407c7990` | `P7d:L3322` | Allocates 0xe0B oCEntityCpntAnimClipNetworkData |
| `p_EntityCpntAttack_ComputeForwardDir` | `0x140816c40` | `P7b:L214` | Attack component callback (@rdata 0x140f95dc0); derives forward vector from entity quaternion (+0x58) or override property (+0x70/+0x78) based on *(settings+0x138). |
| `p_EntityCpntBasicDamage_FillDamageRecord` | `0x14081e3a0` | `P7c:L538` | Called by oCDtEntityCpntDamage::vf30 and oCEntityCpntBasicDamage::vf30; populates base oCBasicDamage fields (+0x08..+0x82), monotonic hit ID, scene counter, and local P2P peer ID. |
| `p_EntityCpntBasicDynamic_AllocPushRecord` | `0x1406f87e0` | `P7d:L2620` | Allocates 16B dynamic push/impulse record for oCEntityCpntBasicDynamic::vf30 |
| `p_EntityCpntBasicDynamic_ApplyPushTarget` | `0x14073d610` | `P7d:L2998` | Reads push-target value (+0xb8/+0xc0) and refreshes oCEntityCpntBasicDynamic push state |
| `p_EntityCpntBasicDynamic_ApplyVerticalImpulse` | `0x14073d3c0` | `P7d:L2992` | Applies impulse/push velocity checks (+0x1b8==2, sqrt) and updates oCEntityCpntBasicDynamic state |
| `p_EntityCpntBasicMove_ApplyVelocityHeading` | `0x14073fe40` | `P7b:L172` | Called by oCEntityCpntBasicMove::vf28 and 0x14073f920; normalizes velocity +0x70..+0x78 relative to entity quaternion (+0x58). |
| `p_EntityCpntBasicMove_ComputeLocalVelocity` | `0x14073fd00` | `P7b:L166` | Called by oCEntityCpntBasicMove::vf28/vf20 and 0x14073f920; reads 3 velocity properties (+0x80/+0x90/+0xa0) and computes transformed velocity vector. |
| `p_EntityCpntBasicMove_UpdateAllVelocities` | `0x14073f920` | `P7b:L160` | Called exclusively by str_oCEntityCpntBasicMove_Velocity_update; ticks active BasicMove components using 0x14073fd00 and 0x14073fe40. |
| `p_EntityCpntContinuousAttack_GetClassId` | `0x1403d0cd0` | `P7d:L1846` | Vftable slot 0/9 on oCDtEntityCpntContinuousAttack(/Settings); returns DAT_141478e60. |
| `p_EntityCpntCounter_DecrementOrWrap` | `0x14072c410` | `P7d:L2872` | Decrements counter (+0x6c) on authority/local entity, optionally wrapping to max value when flag +0x1f8 set |
| `p_EntityCpntFModEvent_SetPaused` | `0x140873350` | `P7d:L3904` | Updates pause state +0xc0 and calls FMOD::Studio::EventInstance::setPaused on +0x90 |
| `p_EntityCpntFModEvent_UpdateAll3dInstances` | `0x140873750` | `P7b:L238` | Called exclusively by str_oCEntityCpntFModEvent_3d_instance_update; batch-updates 3D FMOD attributes across active FModEvent components. |
| `p_EntityCpntFModEvent_UpdateInstance3dAttrs` | `0x1408735a0` | `P7b:L232` | Reads entity 3D coords +0x3cc..+0x3d4 and updates all active FMOD EventInstance* handles in +0x90/+0x98 with str_FMod_event_Inst_nullptr guard. |
| `p_EntityCpntGetValueNetData_Alloc` | `0x14076e420` | `P7d:L3184` | Allocates 0xf0B oCEntityCpntGetValueNetworkData |
| `p_EntityCpntGpnProjectileAttack_GetTypeMeta` | `0x1406dbab0` | `P7d:L2566` | Shared vftable type-meta getter returning DAT_14147b1d0 for oCEntityCpntGpnProjectileAttack |
| `p_EntityCpntHitEjection_ComputeImpulseVector` | `0x1408271c0` | `P7c:L592` | Called exclusively by 0x140827100; computes directional + radial knockback vector from hit origin/forward, directional/radial strength, and inverse-square distance falloff. |
| `p_EntityCpntHitEjection_OnApplyEjection` | `0x140827100` | `P7c:L586` | Registered via 0x140832340 in oCEntityCpntHitEjection::vf28/29; computes knockback impulse via 0x1408271c0 and dispatches to target entity via p_Entity_DispatchImpulseListeners (0x1406e2850). |
| `p_EntityCpntHitPoint_OnGainHealthEvent` | `0x140821290` | `P7c:L556` | Registered via 0x140832360 in oCEntityCpntHitPoint::vf7; resolves flat vs max-HP-percent heal amount from event and calls p_EntityCpntHitPoint_AddHealth (0x140820a90). |
| `p_EntityCpntHittable_BuildHitTransform` | `0x140823de0` | `P7c:L580` | Called by 0x140823500 and oCEntityCpntHittable::vf36; transforms incoming oCEntityHitData contact/axes by damage orientation matrix (0x1404e2ba0) into 15-float feedback struct. |
| `p_EntityCpntHittable_OnPreProcessHit` | `0x1408233b0` | `P7c:L568` | Registered via 0x1408321a0 in oCEntityCpntHittable::vf28/29; sets client-side local hit prediction flag *(damage+0x70) when attack source matches local peer, then tail-calls 0x140823500. |
| `p_EntityCpntHittable_RegisterNamedEventThunk` | `0x1408320d0` | `P7c:L610` | Called exclusively by oCEntityCpntHittable::vf5; moves event name string and forwards to 0x14040f1f8. |
| `p_EntityCpntLookAt_SyncYawFromEntity` | `0x140813ce0` | `P7d:L3520` | Extracts entity yaw and forwards to oCEntityCpntLookAt angle setter (FUN_140813b50) |
| `p_EntityCpntModifierHolderNetData_Alloc` | `0x14076df60` | `P7d:L3154` | Allocates 0x110B oCEntityCpntModifierHolderNetworkData |
| `p_EntityCpntPowerUp_GetClassId` | `0x14024ed50` | `P7d:L130` | Vftable slot 0/9 on oCDtEntityCpntPowerUp(/Settings); returns DAT_141478240. |
| `p_EntityCpntSequence_AdvanceStep` | `0x14077c000` | `P7d:L3214` | Advances oCEntityCpntSequence cursor +0x78, subscribes listener, and activates next component |
| `p_EntityCpntSequence_OnChildCompleted` | `0x14077bee0` | `P7d:L3208` | Unsubscribes finished child step +0x78 in oCEntityCpntSequence and advances to next step |
| `p_EntityCpntSpreadPos_UpdateBatch` | `0x140743070` | `P7d:L3004` | Schedule step callback (oCEntityCpntSpreadPos - Spread pos activation update) running FUN_1407430c0 |
| `p_EntityCpntTeleport_ExecuteMove` | `0x14081abd0` | `P7d:L3544` | Executes oCEntityCpntTeleport transform move via str_Move_Teleport and sets done bool +0x140 (vf28) |
| `p_EntityCpntTimerNetData_Alloc` | `0x140733050` | `P7d:L2962` | Allocates 0xd8B oCEntityCpntTimerNetworkData |
| `p_EntityCpntValue_CachedState_Alloc` | `0x14076e240` | `P7c:L490` | Called exclusively by oCEntityCpntValue::vf5; allocates 0x70-byte cached state and default-constructs three oCEntityValueUnion fields (+0x08/+0x28/+0x48). |
| `p_EntityCpntValue_CachedState_Dtor` | `0x14030db40` | `P7c:L118` | Called by oCEntityCpntValue::vf2/vf5 and 0x14030d4e0; destructs and frees the three embedded oCEntityValueUnion fields (+0x48, +0x28, +0x08) of the 0x70-byte cached state. |
| `p_EntityCpntValue_GetNetworkData` | `0x14075a080` | `P7d:L3022` | Retrieves component's oCEntityCpntValueNetworkData via Entity_GetNetComponent + FUN_140720110 |
| `p_EntityCpntValueNetData_Alloc` | `0x14076e1c0` | `P7d:L3172` | Allocates 0x108B oCEntityCpntValueNetworkData (oCEntityCpntValueSettings::vf31) |
| `p_EntityCpntValueNetData_SerializeBase` | `0x1406ee680` | `P7d:L2608` | Shared vftable serializer calling FUN_14082aa50(this+0xc8) for ValueNetworkData/StackableValueCpntNetworkData |
| `p_EntityCpntValueSelector_Evaluate` | `0x14075bfd0` | `P7b:L154` | Called exclusively by oCEntityCpntValueSelector::vf28; evaluates selector entries against count *(param_1+0x78). |
| `p_EntityCpntValueSelectorNetData_Alloc` | `0x14076e340` | `P7d:L3178` | Allocates 0xf0B oCEntityCpntValueSelectorNetworkData (oCEntityCpntValueSelectorSettings::vf31) |
| `p_EntityCpntValueSelectorNetData_Serialize` | `0x14075aec0` | `P7d:L3028` | Shared vftable[4] serializing selector index (+0xe8) and base value (+0xc8) |
| `p_EntityCpntZoneAttack_ApplyHitsToTargets` | `0x14083b180` | `P7c:L616` | Called exclusively by p_EntityCpntZoneAttack_EvaluateHits; deduplicates hit targets via intrusive list (+0xe8), computes contact point/normal, activates on-hit component, and calls NamedEvent_EmitNetworkDamageFromHit. |
| `p_EntityCpntZoneAttack_ComputeAttackTransform` | `0x1407b8100` | `P7c:L502` | Called exclusively by p_EntityCpntZoneAttack_EvaluateHits; computes world attack transform from 0, 1, or N zone-point entities at this+0xa0. |
| `p_EntityCpntZoneAttack_EvaluateHits` | `0x14083acb0` | `P7b:L226` | Called by oCEntityCpntZoneAttack::vf28 and 0x14083ab70; evaluates zone overlap targets and activates hit responses via EntityComponent_Activate/RunActivate. |
| `p_EntityCpntZoneAttack_UpdateAll` | `0x14083ab70` | `P7b:L220` | Called exclusively by str_oCEntityCpntZoneAttack_Attack_update; ticks duration timer +0xe0, activates child component +0xa8 via EntityComponent_RunActivate, calls 0x14083acb0. |
| `p_EntityGetValueGpnScoreComputer_Alloc` | `0x1407c85f0` | `P7d:L3328` | Allocates 0x40B oe::EntityGetValueGpnScoreComputer (EntityGetValueGpnScoreComputerSettings::vf11) |
| `p_EntityGpnAttackSettings_Alloc` | `0x14083f400` | `P7d:L3676` | Allocates 200B oCEntityGpnAttackSettings for oCEntityCpntZoneAttackSettings::vf3 |
| `p_EntityListenerCpntNetData_Alloc` | `0x14076e100` | `P7d:L3166` | Allocates 0xd0B oe::EntityListenerEntityCpntNetworkData |
| `p_EntityModifiersHolder_FlushExpiredTempMods` | `0x1406ece30` | `P7d:L2590` | Scans temporary modifier list +0x10 for matching bucket +0x18 and removes/releases expired entries |
| `p_EntityModifiersHolder_UpdateTempModsBatch` | `0x1406ecf00` | `P7d:L2596` | Schedule step callback (oCEntityModifiersHolder::_UpdateTempMods) ticking durations and flushing expired mods |
| `p_EntityModifierTable_CopyCtor` | `0x14076b340` | `P7d:L3118` | Copies modifier holder hash table for oCEntityCpntModifierHolder::vf24 |
| `p_EntityReplicaFactory_CreateOwnedReplica` | `0x140707fa0` | `P7d:L2668` | Builds oCEntitySpawnData and requests replica creation via oINetworkReplicationManagerSceneContext |
| `p_EntityReplicaFactory_EnqueueDeferredSpawn` | `0x140707c40` | `P7d:L2662` | Allocates pooled spawn entry from +0x98 free-list in oCEntityReplicaFactorySceneContext and binds LAB_140715d30 |
| `p_EntitySignalMap_SubscribeByChannelId` | `0x1403fbe30` | `P7d:L1912` | Called by 0x1403c09e0 and Emit_FORCE_DEATH; looks up channel and subscribes thunk LAB_14040cc10. |
| `p_EntitySpawnData_Release` | `0x1407155a0` | `P7d:L2674` | Frees owned payload buffer (+0x60/+0x68/+0x6c) inside oCEntitySpawnData |
| `p_EntitySpawner_ProcessDeferredDespawnBatch` | `0x14072fba0` | `P7c:L472` | Registered via 0x1407336c0 in 0x14072f830; despawns entities from spawner+0x1c0 within QPC microsecond budget param_2, unsubscribes destroy signals, updates count +0x1f8, and unregisters when empty. |
| `p_EntitySpawner_ProcessDeferredSpawnBatch` | `0x14072fac0` | `P7d:L2878` | Time-budgeted (QueryPerformanceCounter) deferred spawn batch runner calling EntitySpawner_InstantiateRecord |
| `p_EntitySpawner_ScheduleAsyncSpawnOrDespawn` | `0x14072f830` | `P7c:L466` | Registered via 0x1407336a0 in oCEntityCpntEntitySpawner::vf5; schedules/cancels deferred spawn (scene+0x460, LAB_1407336e0) or despawn (scene+0x480, LAB_1407336c0) job on entity scene context. |
| `p_EntityTransform_SetWorldPosition` | `0x1402e9d20` | `P7d:L892` | Called by 0x140806ce0; copies vec3 position and calls 0x1402e9d60(this+8). |
| `p_EntityVec3Modifier_Alloc` | `0x14076def0` | `P7d:L3148` | Allocates 0x18B oCEntityVec3Modifier for oCEntityCpntBasicDynamic::vf30 |
| `p_EntityWindowCineBloc_GetDuration` | `0x14071cc90` | `P7d:L2704` | Shared vftable[12] returning field +0x98 for oCEntityWindowAnimationCineBloc/PictureCineBloc |
| `p_GameScene_FindGameEventSceneContext` | `0x140204120` | `P7d:L46` | Called by 0x14034c690; finds oCGameEventSceneContext via GameScene_FindContextByTester. |
| `p_GameScene_FindMapSceneContext` | `0x140203a20` | `P7d:L34` | Called by 0x140359d20; finds oe::dt::MapSceneContext via GameScene_FindContextByTester. |
| `p_GameScene_FindNetReplicationSceneContext` | `0x140204170` | `P7d:L52` | Called by 0x1407819a0; finds oINetworkReplicationManagerSceneContext via GameScene_FindContextByTester. |
| `p_GameScene_FindReplicaFactorySceneContext` | `0x1402afac0` | `P7d:L574` | Called by str_LevelGs_StateDownloading; finds oCEntityReplicaFactorySceneContext. |
| `p_GameSessionGs_IsGlobalFlagActive` | `0x140290de0` | `P7d:L430` | Called by 0x140283970/8e9a0; reads GlobalEntityValue bool 0x1a8a3688. |
| `p_GlobalValueSceneCtx_OnReplicaSync` | `0x140704140` | `P7d:L2644` | Syncs global entity value scene context on replica arrival (oCDtGameScene::vf22) |
| `p_InGameGs_ApplyMultiplayerPauseOwner` | `0x140284e00` | `P7d:L412` | Called by 0x1402842d0; stores pause requester peer GUID (+0x150) and timestamp (+0x148). |
| `p_InGameGs_BindActivePlayThunk` | `0x1402b1f40` | `P7d:L598` | Called by 0x140282fe0; binds member-callback thunk LAB_1402be6a0. |
| `p_InGameGs_BindNextChapterThunk` | `0x1402b2080` | `P7d:L610` | Called by Emit_GAME_END_NEXT_CHAPTER; binds member-callback thunk LAB_1402be740. |
| `p_InGameGs_EnterActivePlayState` | `0x140282fe0` | `P7d:L364` | In oCDtInGameGs block; transitions state machine +0x38 to 0x140281eb0 via 0x1402b1f40. |
| `p_InGameGs_EnterPausedState` | `0x140283050` | `P7d:L370` | In oCDtInGameGs block; transitions state machine +0x38 to 0x140281a90 via 0x1402b2040. |
| `p_InGameGs_HandleMultiplayerPauseMsg` | `0x1402842d0` | `P7d:L406` | Handles oCDtNetMsgMultiplayerPause/Unpause and updates pause state. |
| `p_InGameGs_IsInActivePlayState` | `0x14027dee0` | `P7d:L328` | Called by 0x1402842d0; checks if state machine +0x38 is in 0x140281eb0. |
| `p_InGameGs_OnHeroNamedEventSync` | `0x140282930` | `P7d:L358` | In oCDtInGameGs block; updates GlobalEntityValueSceneContext int and dispatches network event. |
| `p_InGameGs_OnSessionEventSyncState` | `0x140282770` | `P7d:L352` | In oCDtInGameGs block; looks up session context and probes SwissTable at param_2+0x600. |
| `p_InGameGs_ResetChapterPhaseFlags` | `0x140283590` | `P7d:L388` | In oCDtInGameGs block; clears GlobalEntityValue bools 0x181d17fe/ff/1800 and 0xf122efd2. |
| `p_InGameGs_SetChapterPhaseFlag3` | `0x140283650` | `P7d:L394` | In oCDtInGameGs block; sets GlobalEntityValue 0x181d1800=1 and clears sibling phase flags. |
| `p_InGameGs_StateActivePlay` | `0x140281eb0` | `P7d:L340` | Called by 0x14027dee0 and p_AbilityController_TickAll; oCDtInGameGs active gameplay state. |
| `p_InGameGs_StateNextChapterTransition` | `0x1402820d0` | `P7d:L346` | Called by Emit_GAME_END_NEXT_CHAPTER; updates GameUiSceneContext and marks +0x30=1. |
| `p_InGameGs_TriggerRunEndSequence` | `0x140283970` | `P7d:L400` | After Emit_ALL_PLAYER_DEAD; checks P2P host flag and triggers run-end flow. |
| `p_InteractionCpnt_CanAcceptInteractor` | `0x1402dfdf0` | `P7d:L826` | Called by 0x1403aa530/ac440; checks max-interactors binding (+0x88/+0x90). |
| `p_InteractionCpnt_NotifyInteractStarted` | `0x1402e0c00` | `P7d:L844` | Called by 0x1402e0370; dispatches trigger +0x178 via 0x1406631a0/3040 when active. |
| `p_InteractionCpnt_OnInteractionCanceled` | `0x1402e0950` | `P7d:L838` | Called by Emit_INTERACTION_CANCELED; removes canceling hero from active interactors +0x160. |
| `p_InteractionCpnt_OnInteractionRequest` | `0x1402e0370` | `P7d:L832` | Called by Emit_INTERACTION_REQUEST; validates capacity, tracks interactor, syncs net component. |
| `p_InteractionNetworkData_Alloc` | `0x1402f0050` | `P7d:L922` | Allocates 0xd0-byte oCDtEntityCpntInteractionNetworkData. |
| `p_LeftRightAnimatic_GetTypeMeta` | `0x1407ad7f0` | `P7d:L3304` | Shared vftable type-meta getter returning DAT_14147bc50 for oCEntityCpntLeftRightAnimatic |
| `p_LevelGs_BindDownloadThunk` | `0x1402b21c0` | `P7d:L622` | Called by str_LevelGs_StateWaitAllPeerLoaded; binds member-callback thunk LAB_1402be7e0. |
| `p_LevelGs_BindInitThunk` | `0x1402b2140` | `P7d:L616` | Called by oe::dt::LevelGs::vf8; binds member-callback thunk LAB_1402be7a0. |
| `p_LevelGs_BindLoadStageThunk` | `0x1402b22c0` | `P7d:L628` | Called by 0x14028aa80; binds member-callback thunk LAB_1402be860. |
| `p_LevelGs_FormatLoadProgress` | `0x1402afa80` | `P7d:L568` | Called by str_LevelGs_StateWaitAllPeerLoaded/Downloading; formats "{} {}/{}". |
| `p_MagicalObject_GetLocalizedName` | `0x1402cf1e0` | `P7d:L724` | Called by MagicalObjectsDrop, Sandman Purchase, MagicMirror; resolves localized name key. |
| `p_MagicalObject_GetRemainingStacks` | `0x1402cf2b0` | `P7d:L730` | Called by 0x1403a10e0; returns total or remaining stack count from +0x2a8->+0x50. |
| `p_MagicalObjectData_GetScalingFloat` | `0x1402cc840` | `P7d:L712` | Called by 0x1402d0170 and MagicalObjectUiViewer; reads float scaling binding (+0x70/+0x78). |
| `p_MagicalObjectsDrop_OnHeroReroll` | `0x1402d4d00` | `P7d:L760` | Unsubscribes reroll signal, rerolls pool (0x1402d3900), increments counter +0x228, refreshes UI. |
| `p_MultiLifeBarCalculator_Ctor` | `0x140308e90` | `P7d:L964` | Constructs oe::dt::MultiLifeBarCalculatorEntityCpnt. |
| `p_MultiLifeBarCalculator_GetClassId` | `0x140308e70` | `P7d:L958` | Vftable slot 0/9 on oe::dt::MultiLifeBarCalculatorEntityCpnt(/Settings); returns DAT_1414788f8. |
| `p_MultiLifeBarCalculator_RecalculateBars` | `0x140309ad0` | `P7d:L970` | Called by MultiLifeBarCalculatorEntityCpnt::vf28; updates segmented multi-bar HP floats. |
| `p_NamedEventExpGain_Alloc` | `0x14030e5b0` | `P7d:L1030` | Called by oCDtNamedEventExpGain::vf3; allocates 0x58-byte event. |
| `p_NamedEventExpGainNotif_Alloc` | `0x14030e600` | `P7d:L1036` | Called by oCDtNamedEventExpGainNotif::vf3; allocates 0x58-byte event. |
| `p_NamedEventExpOrLevel_NetSerialize` | `0x14030a640` | `P7d:L982` | Shared slot 5 on LevelUp/ExpGain/ExpGainNotif; serializes +0x38..+0x50 (u32). |
| `p_NamedEventGainDreamShards_Alloc` | `0x14030e510` | `P7d:L1018` | Called by oCDtNamedEventGainDreamShards::vf3; allocates 0x60-byte event. |
| `p_NamedEventPowerUpCollectRequest_Alloc` | `0x14030e4c0` | `P7d:L1012` | Called by oCDtNamedEventPowerUpCollectRequest::vf3; allocates 0x58-byte event. |
| `p_oCEntityCpntAnimatedBoneController_GetMetaClass` | `0x140794700` | `P7b:L298` | Returns DAT_14147bb58 initialized by oCEntityCpntAnimatedBoneController::Register. |
| `p_oCSpawnerGoEntityCollector_GetMetaClass` | `0x1401c6e50` | `P7b:L250` | Returns DAT_1414779e0 initialized by oCSpawnerGoEntityCollector::Register. |
| `p_QuadDirTwoSpeedAnimatic_GetTypeMeta` | `0x1407ac9e0` | `P7d:L3274` | Shared vftable type-meta getter returning DAT_14147bd58 for oCEntityCpntQuadDirTwoSpeedAnimatic |
| `p_RefugeeScenario_CopyChoiceList` | `0x1402d79c0` | `P7d:L772` | Called by 0x1402dac40/dad80; copies choice pointer array from +0x70 (count +0x78). |
| `p_RefugeeScenarioChoice_ResolveReward` | `0x1402d9560` | `P7d:L778` | Queries EncyclopediaSceneContext and resolves refugee choice reward via 0x1403a47b0/4570. |
| `p_RefugeeSelector_OnChoiceConfirmed` | `0x1402db020` | `P7d:L814` | Unbinds viewers (0x1404493b0), fires completion triggers/game event, and unsubscribes. |
| `p_ResourceGainCpnt_GrantExpToHeroes` | `0x1402e4b40` | `P7d:L862` | Called by oCDtEntityCpntResourceGain::vf28; dispatches ExpGain and ExpGainNotif events. |
| `p_ResourceGainCpnt_UpdateDisplayAmount` | `0x1402e6110` | `P7d:L880` | For resource type 0 or 5, reads amount (+0x90/+0x98) and updates observable +0x108. |
| `p_RunRoster_HeroMap_Clear` | `0x14026a8d0` | `P7d:L214` | Called by RunRoster_Build; clears and frees hero SwissTable allocation. |
| `p_RunRoster_HeroSwissTable_FindIndex` | `0x14027bf20` | `P7d:L310` | Called by RunRoster_Build; probes 0x88-byte SwissTable by hash. |
| `p_RunRoster_HeroSwissTable_PrepareInsert` | `0x1402724a0` | `P7d:L286` | Called by RunRoster_Build; SwissTable prepare_insert for 0x88-byte slots (rehash 0x140272f80). |
| `p_RunRoster_HeroSwissTable_Rehash` | `0x140272f80` | `P7d:L298` | Called by 0x1402724a0; reallocates and rehashes 0x88-byte SwissTable slots. |
| `p_RunRoster_PeerMap_Clear` | `0x14026a920` | `P7d:L220` | Called by RunRoster_Build; clears and frees peer SwissTable allocation. |
| `p_RunRoster_PeerSwissTable_FindIndex` | `0x14027c010` | `P7d:L316` | Called by RunRoster_Build and P2PSessionSceneContext::vf39; probes 0x10-byte SwissTable. |
| `p_RunRoster_PeerSwissTable_PrepareInsert` | `0x140272610` | `P7d:L292` | Called by RunRoster_Build; SwissTable prepare_insert for 0x10-byte slots (rehash 0x1402734f0). |
| `p_RunRoster_PeerSwissTable_Rehash` | `0x1402734f0` | `P7d:L304` | Called by 0x140272610; reallocates and rehashes 0x10-byte SwissTable slots. |
| `p_SandmanShop_CopyOfferList` | `0x140367290` | `P7d:L1312` | Called by 0x14036a140/a5d0; copies shop offer pointers from +0x250 (count +0x258). |
| `p_SceneCtxValueMap_FindOrInsert` | `0x140716470` | `P7d:L2686` | SwissTable find-or-insert by 32-bit key for SceneContextValue_SetInt/SetFloat and oe::MutexEntityCpnt |
| `p_SceneCtxValueMap_PrepareInsertSlot` | `0x140716980` | `P7d:L2692` | SwissTable slot probing and growth trigger for p_SceneCtxValueMap_FindOrInsert |
| `p_SceneCtxValueMap_Rehash` | `0x140717480` | `P7d:L2698` | Allocates grown SwissTable control/slot arrays and rehashes SceneContextValue entries |
| `p_Sort_InsertionByDistance2D` | `0x1402393a0` | `P7b:L418` | Called exclusively by _Sort_unchecked<...> in action_only; insertion-sorts entity pointers by 2D XZ Euclidean distance from param_3. |
| `p_SwitchSelector_CancelScheduledRefresh` | `0x14077d090` | `P7d:L3220` | Clears pending selection and removes oCEntityCpntSwitchSelector refresh node from scheduler |
| `p_SwitchSelector_RefreshSelection` | `0x14077d100` | `P7c:L496` | Registered via 0x140798b20 in oCEntityCpntSwitchSelector::vf28; resolves active branch via 0x14077d340 and transitions via 0x14077d120. |
| `p_TeleporterCpnt_TeleportEntityToTarget` | `0x1402c0930` | `P7d:L694` | Called by oCDtEntityCpntTeleporter::vf28 and 0x14035a2b0; moves entity and fires teleport event. |
| `p_TeleporterNetworkData_Alloc` | `0x1402efc80` | `P7d:L910` | Allocates 0xd8-byte oCDtEntityCpntTeleporterNetworkData. |
| `p_XpComponent_SyncHeroLevelToEncyclopedia` | `0x1402ddc20` | `P7d:L820` | Between Hero_GainExperience and p_XpComponent_AddLevels; updates Encyclopedia level entry. |
| `p_XpComponent_SyncStatReportLevel` | `0x1402de420` | `P7a:L112` | Called by XpComponent_SetLevel, XpComponent_SetXp, and oCDtEntityCpntGroupLevel::vf28; computes float(level) + float(xp)/float(xpNeeded) via 0x1402dd800/830/8d0 and stores into *(g_StatReportRoot+0x20)+0x238. |
| `p_ZoneAttack_AllocHitRecordNode` | `0x1406f8ab0` | `P7c:L436` | Called by p_EntityCpntZoneAttack_EvaluateHits, 0x14083b180, and str_CpntGpnProjectileAttack_DamageAllHittableGpnInLineST_Col; allocates zeroed doubly-linked hit-record node. |
| `p_ZoneAttack_TickHitCooldownList` | `0x1406f50e0` | `P7d:L2614` | Advances cooldown timers on active zone-attack target list and removes expired entries |

<a id="sec-5-netcode"></a>

## 5. Networking, Co-op, Stormancer, SLNet & Steam SDK (207)

Replication (`EntityCpntNetwork`, `SLNetReplica`, `SLNetObject`), Stormancer/P2P transport, lobby/party management, time sync, and Steam callbacks.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_eh_catch_Stormancer_PartySync_140df4320` | `0x140df4320` | `P7b:L580` | MSVC EH catch funclet; handles Stormancer party-sync exception via 0x1409455a0 and 0x140b0e5a0. |
| `p_eh_catch_Stormancer_Rethrow_140df3af0` | `0x140df3af0` | `P7b:L574` | MSVC EH catch funclet; locks weak_ptr, invokes 0x1408d8b10, releases shared_ptr, and rethrows via _CxxThrowException(0,0). |
| `p_EntityCpntNetwork_AllocActivationNode` | `0x140732b40` | `P7d:L2920` | Allocates pooled node for timestamped component activation sync |
| `p_EntityCpntNetwork_AllocQueuedEventNode` | `0x140732b80` | `P7d:L2926` | Allocates 0x18B linked-list node for queued remote named event |
| `p_EntityCpntNetwork_ApplyReplicaCpntStates` | `0x140724110` | `P7d:L2812` | Syncs network clock/latency (FUN_14085cad0) and applies replicated state to each component (+0x58) |
| `p_EntityCpntNetwork_ApplyReplicaPersistentData` | `0x140724260` | `P7d:L2824` | Iterates replicated persistent/network data list (+0x68) applying initial/updated payloads |
| `p_EntityCpntNetwork_BindReplica` | `0x1407238c0` | `P7d:L2794` | Binds/unbinds oCSLNetReplica (+0xb8), allocates oCNetworkData blocks for replicated components, wires callbacks |
| `p_EntityCpntNetwork_ClearPendingEvents` | `0x140720870` | `P7d:L2728` | Drains and frees queued remote named events at +0x190/+0x198 via p_EntityCpntNetwork_FreeQueuedEventNode |
| `p_EntityCpntNetwork_CreateNetReplica` | `0x1407237b0` | `P7d:L2788` | Allocates oCSLNetReplica (0x154fce5c) from network manager, configures channels, and binds via BindReplica |
| `p_EntityCpntNetwork_FlushCpntActivations` | `0x140722a40` | `P7d:L2764` | Applies timestamped queued component activations against remote clock via EntityComponent_RunActivate |
| `p_EntityCpntNetwork_FreeQueuedEventNode` | `0x1407322b0` | `P7d:L2902` | Deletes queued oCGameNamedEvent (NamedEvent_Delete) and frees list node |
| `p_EntityCpntNetwork_OnReplicaCreate` | `0x14071eea0` | `P7d:L2710` | Handles incoming entity replica creation in oCDtGameScene::vf22 (pos read, encyclopedia spawn, sync passes) |
| `p_EntityCpntNetwork_OnReplicaDestroyed` | `0x1407242e0` | `P7d:L2830` | Detaches destroyed replica, removes from EntityReplicaFactorySceneContext, clears events, notifies entity |
| `p_EntityCpntNetwork_OnReplicaUpdate` | `0x14071f490` | `P7d:L2716` | Handles incoming entity replica state update in oCDtGameScene::vf22 |
| `p_EntityCpntNetwork_PostInitReplicaCpnts` | `0x1407241f0` | `P7d:L2818` | Second per-component pass over replica component list (+0x58) during entity replica creation |
| `p_EntityCpntNetwork_PreInitReplicaCpnts` | `0x1407240a0` | `P7d:L2806` | First per-component pass over replica component list (+0x58) during entity replica creation |
| `p_EntityCpntNetwork_QueueCpntActivationSync` | `0x1407207a0` | `P7d:L2722` | Records timestamped component activation toggle (+0x62, param_3) and marks replica dirty |
| `p_EntityCpntNetwork_ReceiveNamedEvent` | `0x140724540` | `P7d:L2836` | Dispatches incoming network named event immediately if delay<=0 or queues on +0x198 list |
| `p_EntityCpntNetwork_ScheduleStepSlot` | `0x140722110` | `P7d:L2740` | Checks period timer for replication step slot 0..5 and enqueues component into step batch |
| `p_EntityCpntNetwork_SpawnReplicaFromEncyclopedia` | `0x140723d70` | `P7d:L2800` | Looks up "EntitySettings" in oCEntitySettingsEncyclopediaSceneContext and allocates entity via EntityPool_AllocNode |
| `p_EntityCpntNetwork_StepApplyRemoteMotion` | `0x140722580` | `P7d:L2752` | oCEntityCpntNetwork schedule step 3: applies replicated target pos/rot and computes velocity (target-pos)/dt |
| `p_EntityCpntNetwork_StepBlendMotionControl` | `0x140722210` | `P7d:L2746` | oCEntityCpntNetwork schedule step 2: updates m_fMotionLocalControlBlendOutDuration interpolation |
| `p_EntityCpntNetwork_StepDispatchNetEvents` | `0x140722bd0` | `P7d:L2770` | oCEntityCpntNetwork schedule step 4: resolves target entities and dispatches queued network named events |
| `p_EntityCpntNetwork_StepSampleLocalMotion` | `0x140722ff0` | `P7d:L2776` | oCEntityCpntNetwork schedule step 1: samples authoritative motion/transform state for outgoing replication |
| `p_EntityCpntNetwork_StepSyncCpntActivations` | `0x1407228c0` | `P7d:L2758` | oCEntityCpntNetwork schedule step 5: runs FlushCpntActivations and reschedules if pending |
| `p_EntityCpntNetwork_StepUpdateMastership` | `0x140721cf0` | `P7d:L2734` | oCEntityCpntNetwork schedule step 0: updates mastership/replica authority and schedules periodic replication |
| `p_EntityCpntNetwork_StepUpdateReplicaDestruction` | `0x140723620` | `P7d:L2782` | oCEntityCpntNetwork schedule step "Update Replica Destruction": flushes expired replicas and triggers destruction |
| `p_EntityCpntNetworkNetData_Alloc` | `0x140732af0` | `P7d:L2914` | Allocates 0x100B oCEntityCpntNetworkNetworkData and invokes post-init vf |
| `p_EosP2P_AcquireSocketId` | `0x140896680` | `P7d:L3994` | Builds EOS_P2P_SocketId (ApiVersion=1, 32-char name) and interns it in thread-safe socket registry |
| `p_GameNamedEventNetwork_Alloc` | `0x140798460` | `P7d:L3250` | Allocates 0x50B oCGameNamedEventNetwork instance (called by FUN_1407809c0) |
| `p_GameNamedEventNetwork_CloneAlloc` | `0x1408608a0` | `P7d:L3862` | Allocates 0x50B oCGameNamedEventNetwork for oCGameNamedEventNetwork::vf3 |
| `p_GameNamedEventNetworkDamage_Alloc` | `0x140732c90` | `P7d:L2938` | Allocates 0x110B oCGameNamedEventNetworkDamage (vf3 factory) |
| `p_GameNamedEventNetworkDamage_CopyPayload` | `0x140725c80` | `P7d:L2842` | Shared vftable[4] copying damage fields (+0x60..+0x100) for NetworkDamage and NetworkDamageResponse |
| `p_GameNamedEventNetworkDamageResponse_Alloc` | `0x140732ce0` | `P7d:L2944` | Allocates 0x110B oCGameNamedEventNetworkDamageResponse (vf3 factory) |
| `p_GameNamedEventNetworkDamageResponse_Ctor` | `0x140821c60` | `P7c:L562` | Called by 0x140823500 and oCEntityCpntHittable::vf36; constructs oCGameNamedEventNetworkDamageResponse and embedded oCEntityProcessedHitData. |
| `p_GameScene_FindP2PSessionSceneContext` | `0x14026fef0` | `P7d:L250` | Called by str_HEAL_50_OR_MORE; finds oCDtP2PSessionSceneContext via GameScene_FindContextByTester. |
| `p_GameSessionGs_BroadcastLocalPeerReady` | `0x140290c00` | `P7d:L424` | Called by Chapter_StartHeroSetup; emits peer ready game event using P2P local peer ID. |
| `p_GameSessionGs_OnPeerReconnectUnpause` | `0x140291420` | `P7d:L442` | Handles oCDtNetMsgMultiplayerReconnectUnpause and clears peer pause flags. |
| `p_GameSessionGs_SetPeerFlags` | `0x14028bfe0` | `P7d:L418` | Called by 0x140283af0/91420; ORs peer status bitmask param_3 in vector at +0x198. |
| `p_GlobalEntityValueNetworkData_Alloc` | `0x1407157d0` | `P7d:L2680` | Allocates 0x30B oCGlobalEntityValueNetworkData for str_GlobalValueSceneContext |
| `p_GlobalValueSceneCtx_ApplyReplicaValues` | `0x1407058b0` | `P7d:L2656` | Copies replicated global entity values via EntityValueUnion_CopyAssign |
| `p_GlobalValueSceneCtx_EnsureNetReplica` | `0x140705620` | `P7d:L2650` | Creates GlobalValueSceneContext network replica (0x136edb18) on network state 2 or 5 if absent |
| `p_GroupLevelNetworkData_Alloc` | `0x1402eff50` | `P7d:L916` | Allocates 0xd0-byte oCDtEntityCpntGroupLevelNetworkData. |
| `p_LobbyGs_BindStateCallback_A` | `0x140271a90` | `P7d:L256` | Called by oe::dt::LobbyGs::vf15; binds state thunk LAB_14027d3d0. |
| `p_LobbyGs_BindStateCallback_B` | `0x140271ad0` | `P7d:L262` | Called by str_Lobby_Received_ID_FULLMESH_CREATED_incorrect_state; binds thunk LAB_14027d3f0. |
| `p_LobbyGs_BindStateCallback_C` | `0x140271bd0` | `P7d:L268` | Called by 0x14026b360; binds state thunk LAB_14027d470. |
| `p_LobbyGs_CheckPartyReadyAndTransition` | `0x14026b360` | `P7d:L226` | Checks Stormancer party readiness vcalls (+0x50/+0xa8) and transitions lobby state. |
| `p_LobbyGs_FormatP2PConnectionLog` | `0x1402721b0` | `P7d:L274` | Called by str_Lobby_Received_ID_ALL_P2P_CONNECTIONS_ESTABLISHED_from; formats log via 0x14052ce80. |
| `p_LobbyGs_HandleMatchmakingEvent` | `0x14026c980` | `P7d:L232` | On event 0x194d13d1 validates lobby and starts Stormancer_StartMatchmaking. |
| `p_LobbyGs_LogHostStatus` | `0x14026dd00` | `P7d:L238` | Called by oe::dt::LobbyGs::vf15/vf16; logs lobby host state via str_Lobby_Host(_2). |
| `p_MatchmakingAnalyticsDto_Dtor` | `0x14042ff30` | `P7d:L2074` | Called by str_Error_getting_matchmaking_analytics; frees analytics DTO strings and list. |
| `p_NamedEventNetworkMessage_Alloc` | `0x1408606a0` | `P7d:L3850` | Allocates 0x20B oCNamedEventNetworkMessage instance |
| `p_NamedEventNetworkWithCpntId_Alloc` | `0x140732f60` | `P7d:L2956` | Allocates 0x58B oCNamedEventNetworkWithCpntId (vf3 factory) |
| `p_NamedEventNetworkWithCpntId_NetSerialize` | `0x14030a580` | `P7d:L976` | Shared slot 5 on oCNamedEventNetworkWithCpntId and GainReroll; serializes +0x38..+0x50 (u16). |
| `p_NetBitSerializer_ReadRakString` | `0x1402a47b0` | `P7d:L478` | Called by 0x1402a84b0 and oCSLNetBitSerializer::vf13; reads length-prefixed RakString. |
| `p_NetBitStream_ReadU32BigEndian` | `0x1402b0220` | `P7d:L586` | Called by P2PSession_OnFcm2NewHost and oCSLNetReplicaManager::vf4; reads u32 from BitStream. |
| `p_NetBitStream_WriteU32BigEndian` | `0x1402aff40` | `P7d:L580` | Called by P2PSessionSceneContext::vf36 and oCSLNetP2PSessionSceneContext::vf31/32; writes u32. |
| `p_Netcode_AddPeerSlot` | `0x1402a9a60` | `P7d:L526` | Called by 0x1402a9cc0/aa280; initializes 0x60-byte Netcode_PeerSlots entry and creates tunnel client. |
| `p_Netcode_FindPeerSlotByAccountId` | `0x1402aad20` | `P7d:L532` | Called by 0x1402a9cc0/aa280; finds Netcode_PeerSlots entry matching string at +0x10. |
| `p_Netcode_FindPeerSlotByUserId` | `0x1402aade0` | `P7d:L538` | Called by P2PSessionSceneContext::vf36/41; finds Netcode_PeerSlots entry matching string at +0x20. |
| `p_Netcode_ResolvePlatformUserId` | `0x1402a99c0` | `P7d:L520` | Called by 0x1402a9a60/aa280; parses EOS_ProductUserId_FromString or alt platform ID. |
| `p_Netcode_SendPeerSlotRelayPacket` | `0x1402a6e70` | `P7d:L490` | Finds peer GUID in Netcode_PeerSlots (0x60 stride) and sends relay packet via 0x1408b4680. |
| `p_NetcodePeerSlot_Destroy` | `0x1402af4f0` | `P7d:L556` | Called by Netcode_DropPeer; destroys tunnel client (0x1403282a0) and frees strings. |
| `p_NetData_ClearPointerVector` | `0x140731d70` | `P7d:L2884` | Releases/clears pointer array used across network event/replica helpers |
| `p_NetLog_EmitFormattedLine` | `0x1402bd520` | `P7d:L682` | Called by str_Net_stats_peer_ping and RakNet error loggers; forwards to 0x14052c930. |
| `p_NetLog_FormatRedactedPeerId` | `0x1402bd560` | `P7d:L688` | Called by str_Sending_Session_Join_Request_PeerGUID; formats "[%.3s...%.3s] (%llu)". |
| `p_NetMsgDownloadComplete_Alloc` | `0x14020fcd0` | `P7d:L88` | Allocates 0x10-byte oCDtNetMsgDownloadComplete (oINetworkMessage). |
| `p_NetMsgHealOrShieldResponse_Serialize` | `0x1402a4710` | `P7d:L472` | Shared slot 1 on oCDtNetMsgHealResponse/ShieldResponse; serializes float at +0x10. |
| `p_NetMsgInRakNetSession_Alloc` | `0x14020fbb0` | `P7d:L76` | Allocates 0x10-byte oCDtNetMsgInRakNetSession (oINetworkMessage). |
| `p_NetMsgLevelLoaded_Alloc` | `0x14020fc10` | `P7d:L82` | Allocates 0x10-byte oCDtNetMsgLevelLoaded (oINetworkMessage). |
| `p_NetMsgMultiplayerPause_Serialize` | `0x1402a46f0` | `P7d:L466` | Shared slot 1 on oCDtNetMsgMultiplayerPause/Unpause; serializes u64 at +0x10. |
| `p_NetMsgSyncHeroScoreData_Alloc` | `0x14020fd90` | `P7d:L94` | Allocates 0x118-byte oCDtNetMsgSyncHeroScoreData with embedded HeroScoreData. |
| `p_NetPeerMap_FindByHash` | `0x1408609b0` | `P7d:L3868` | SwissTable lookup by precomputed 64-bit peer hash (oCEntityCpntNetwork / TimeSync peer tables) |
| `p_NetPlatform_FormatPeerAddress` | `0x140260d70` | `P7d:L190` | Called by str_Lobby_Received_ID_FULLMESH_CREATED_incorrect_state; formats EOS or fallback peer address. |
| `p_NetPlatform_IsLocalUserConnected` | `0x140260dc0` | `P7d:L196` | Called by oe::dt::LobbyGs::vf15/vf16; checks EOS local handle or Stormancer user connection. |
| `p_NetPlatform_ParseUserId` | `0x140260cd0` | `P7d:L184` | Called by str_No_party_member_found_for_P2P_User; parses EOS_ProductUserId_FromString or alt platform ID. |
| `p_NetSerializer_QuantizeVec3` | `0x140726690` | `P7d:L2860` | Serializes 3D position vector quantized at 0.01 precision (*100.0) with bit-packed ranges |
| `p_NetSerializer_ReadWriteDeltaFloat` | `0x14085df60` | `P7d:L3790` | Writes/reads dirty bool followed by float only if *param_1 != param_1[1] (delta float compression) |
| `p_NetSyncPointCpnt_Ctor` | `0x1407a0530` | `P7d:L3256` | Constructs oe::NetworkSynchronizationPointEntityCpnt with oIEntityCpnt and EntityCpntValueSignal<bool> bases |
| `p_NetSyncPointCpnt_GetTypeMeta` | `0x140782720` | `P7d:L3226` | Shared vftable type-meta getter returning DAT_14147ba38 for oe::NetworkSynchronizationPointEntityCpnt |
| `p_NetSyncPointCpnt_OnValidatedEvent` | `0x140782ec0` | `P7d:L3232` | Validates matching component ID (+0x62==event+0x50) and activates NetworkSynchronizationPointEntityCpnt output |
| `p_NetworkData_AllocBase` | `0x140732be0` | `P7d:L2932` | Allocates base oCNetworkData instance for p_EntityCpntNetwork_BindReplica |
| `p_NetworkData_DestroySlotMap` | `0x140731e70` | `P7d:L2890` | Destroys SwissTable entries and frees table buffer on oCNetworkData::vf0 |
| `p_NetworkData_EraseKey` | `0x1407323e0` | `P7d:L2908` | Erases entry from oCNetworkData SwissTable (oCNetworkData::vf4/vf5) |
| `p_NetworkData_FindKey` | `0x140732dd0` | `P7d:L2950` | SwissTable lookup by 32-bit key for oCNetworkData::vf4/vf5 and EraseKey |
| `p_NetworkData_FindOrInsertKey` | `0x140733750` | `P7d:L2968` | SwissTable find-or-insert by 32-bit key for oCNetworkData::vf2 |
| `p_NetworkData_FindOrInsertPeerKey` | `0x1407338f0` | `P7d:L2974` | SwissTable find-or-insert by 64-bit peer/handle key for oCNetworkData::vf1/2/4/5 |
| `p_NetworkData_PrepareInsertSlot` | `0x140733a80` | `P7d:L2980` | SwissTable slot probing and growth trigger for p_NetworkData_FindOrInsertKey |
| `p_NetworkData_PushBandwidthSample` | `0x140731f90` | `P7d:L2896` | Pushes serialized bit-size into ring buffer (+0x20/+0x2c/+0x30) and recomputes rolling average at +0x10 |
| `p_NetworkData_Rehash` | `0x140733eb0` | `P7d:L2986` | Allocates grown SwissTable control/slot arrays and rehashes oCNetworkData map |
| `p_NetworkData_SerializeAndRecordBitSize` | `0x140727590` | `P7d:L2866` | Measures bit-cursor delta across vf+0x20 serialization and records sample into bandwidth ring buffer |
| `p_NetworkMessage_Alloc` | `0x140860840` | `P7d:L3856` | Allocates 0x10B oCNetworkMessage fallback instance (p_NetworkMsgRegistry_CreateById) |
| `p_NetworkMsgRegistry_CreateById` | `0x14085ddd0` | `P7d:L3784` | Looks up message factory by 32-bit CRC ID in SwissTable or falls back to p_NetworkMessage_Alloc |
| `p_Object_GetU32Field18` | `0x1404e6b00` | `P7d:L2290` | Shared slot 3 on oCNullPartitioner and slot 8 on RakNet::RakPeer/oCSLNetPeer; returns *(u32*)(this+0x18). |
| `p_P2PConnection_FindByPeerId` | `0x14085e000` | `P7d:L3796` | Scans global P2P connection list DAT_141472c68 matching peer ID string (EOS/Stormancer disconnect) |
| `p_P2PConnection_FormatClosingLog` | `0x14085ff90` | `P7d:L3826` | Formats "({}) P2P Connection State: {} -> {}" with "Closing" (oe::IP2PConnection::vf2) |
| `p_P2PConnection_FormatConnectedLog` | `0x140860070` | `P7d:L3832` | Formats "({}) P2P Connection State: {} -> {}" with "Connected" (P2PEosConnection::vf1) |
| `p_P2PConnection_FormatConnectingLog` | `0x14085feb0` | `P7d:L3820` | Formats "({}) P2P Connection State: {} -> {}" with "Connecting" (oe::IP2PConnection::vf1) |
| `p_P2PConnection_FormatTwoArgLog` | `0x140860150` | `P7d:L3838` | Formats 2-argument P2P connection log message via FUN_14052ce80 (ConnectionInterruptedCallback) |
| `p_P2PConnection_OnLogCallbackThunk` | `0x1408622d0` | `P7d:L3898` | Closure adapter forwarding IP2PConnection log event to p_P2PConnection_OnStateTransitionLog |
| `p_P2PConnection_OnStateCallbackThunk` | `0x1408621e0` | `P7d:L3892` | Closure adapter forwarding IP2PConnection state event to oINetworkP2PSessionSceneContext::vf35 |
| `p_P2PConnection_OnStateTransitionLog` | `0x14085f3a0` | `P7d:L3802` | Compares peer ID and logs P2P connection state transition string (Closed, etc.) |
| `p_P2PSession_DeserializePeerInfo` | `0x1402a84b0` | `P7d:L514` | Called by 0x1402a7e90; deserializes peer ID and RakString fields from BitStream. |
| `p_P2PSession_DeserializePeerTable` | `0x1402a7e90` | `P7d:L496` | Called by oCDtP2PSessionSceneContext::vf37; deserializes full peer table from bitstream. |
| `p_P2PSession_FormatFcm2HostLog` | `0x1408c2180` | `P7d:L4174` | Formats FCM2 new-host log string via FUN_14052ce80 (P2PSession_OnFcm2NewHost) |
| `p_P2PSession_GetOrInsertPeerU64Map` | `0x1402aeaf0` | `P7d:L550` | Called by oCDtP2PSessionSceneContext::vf39; looks up or inserts entry in 0x10-byte peer SwissTable. |
| `p_P2PSession_HasLocalPeerSlot` | `0x1402a6090` | `P7d:L484` | Called by str_voice_chat_mode and P2PSessionSceneContext::vf39; checks local Netcode_PeerSlots entry. |
| `p_P2PSession_PeerMap_EraseByKey` | `0x1402b19e0` | `P7d:L592` | Called by oCDtP2PSessionSceneContext::vf38; erases entry from 0x40-byte peer SwissTable. |
| `p_P2PSession_PushFcm2PeerRecord` | `0x1408c2250` | `P7d:L4180` | Grows (2x) and appends 0x88B peer info record into vector (P2PSession_OnFcm2NewHost) |
| `p_P2PSession_SerializePeerInfo` | `0x1402a83a0` | `P7d:L508` | Called by oCDtP2PSessionSceneContext::vf36; serializes peer ID and strings to BitStream. |
| `p_PeerGuid_FormatHex16` | `0x14052d360` | `P7d:L2308` | Formats 64-bit peer GUID as "%016llx" into engine string, called by str_INVALID_PEER_GUID |
| `p_SignalChannel_AppendHeapClosure24` | `0x140201ae0` | `P7d:L28` | Called by 0x1401c1b10; allocates signal node and 0x18-byte heap closure, appends to channel. |
| `p_SignalChannel_DispatchBool` | `0x1402af350` | `P7a:L262` | Called by 0x1403b24a0 (HeroController) and 0x1402e9b40 (SkillController); dispatches bool* arg to signal subscribers with deferred swap-remove. |
| `p_SignalChannel_DispatchPtr` | `0x1401fd6f0` | `P7a:L256` | Called by EntityValueStore_ApplyModifierEvent, Hero_GrantMagicalObject, XpComponent_SetLevel/SetXp, NamedEvent_HeroUnsubscribeAll (267 callers); dispatches ptr arg to signal subscribers with deferred swap-remove. |
| `p_SignalChannel_DispatchPtrU32` | `0x1406f52c0` | `P7a:L214` | Called by EntityValueStore_ApplyModifierEvent; iterates signal subscribers *param_1 calling (*(code**)(node+0x10))(param_2, &param_3, node) with swap-remove cleanup if param_1[2]==-1. |
| `p_SignalChannel_DispatchU32` | `0x14026ece0` | `P7a:L268` | Called by Hero_ModifyDreamShards, Reroll_GrantToHeroes, 0x1402e9b40 (SkillController) (208 callers); dispatches uint32_t* arg to signal subscribers with deferred swap-remove. |
| `p_SignalChannel_RemoveAtIndex` | `0x14051bfe0` | `P7a:L274` | Called by EntityValueStore_ApplyModifierEvent, NamedEvent_HeroUnsubscribeAll, 0x1403aa8f0, 0x1406f66a0 (251 callers); marks active iterator -1 or swap-removes subscriber at index param_2 and frees node via 0x14051f2c0. |
| `p_SignalChannel_SubscribeWrappedClosure` | `0x140201800` | `P7c:L16` | Called by 0x1401c1b10; allocates signal node (p_SignalNode_Alloc), wraps 0x18-byte heap closure (0x14023e5f0/0x140238b60), moves via p_SignalClosure_MoveAssign, and appends to channel. |
| `p_SLNet_ClearConnectionPtrArray` | `0x1408c1910` | `P7d:L4150` | Frees and clears pointer array (param_1[1..2]) inside P2PSession_OnFcm2NewHost |
| `p_SLNetBitSerializer_FormatIntRangeError` | `0x1408c2bf0` | `P7d:L4204` | Formats out-of-range diagnostic string via str_oCSLNetBitSerializer_SerializeIntegerRange (vf26) |
| `p_SLNetBitSerializer_ReadCompressedQuat` | `0x1408c2c30` | `P7d:L4210` | Reads RakNet normalized quaternion (4 sign bits + 3 quantized 16-bit components + sqrt) (vf10) |
| `p_SLNetBitSerializer_ReadWriteByte` | `0x1408c2a60` | `P7d:L4198` | Reads or writes an 8-bit byte in RakNet bitstream (oCSLNetBitSerializer::vf17) |
| `p_SLNetBitSerializer_ReadWriteIntRange` | `0x1408c2ff0` | `P7d:L4216` | Bit-packs or unpacks integer bounded in [min,max] (oCSLNetBitSerializer::vf26) |
| `p_SLNetBitSerializer_WriteBoolBit` | `0x1408b4720` | `P7d:L4030` | Writes single boolean bit (0/1) into RakNet bitstream (oCSLNetBitSerializer::vf22) |
| `p_SLNetBitSerializer_WriteCompressedQuat` | `0x1408c37d0` | `P7d:L4246` | Writes RakNet normalized quaternion (sign bits + 3 quantized 16-bit components) (vf10) |
| `p_SLNetBitStream_CopyBitSlice` | `0x1408bf0d0` | `P7d:L4090` | Copies bit-aligned slice (param_2 bits) out of RakNet bitstream into byte buffer (oCSLNetReplica::vf25) |
| `p_SLNetHandlerMap_FindOrInsert` | `0x14085f830` | `P7d:L3808` | SwissTable find-or-insert by 32-bit handler ID returning 0x20-stride handler slot |
| `p_SLNetJitterQueue_PeekFront` | `0x1408bf9a0` | `P7d:L4096` | Returns pointer to front 0x20B packet entry in jitter ring queue (param_1[3]!=0) |
| `p_SLNetObject_Alloc` | `0x1408c3720` | `P7d:L4240` | Allocates 0x100B oCSLNetworkObject (oCSLNetReplica::ctor_or_dtor) |
| `p_SLNetObject_ApplyUnreliablePacket` | `0x1408c0480` | `P7d:L4114` | Wraps queued unreliable payload in oCSLNetBitSerializer and applies deserialized state |
| `p_SLNetObject_DeleteWithRefCount` | `0x1408c2820` | `P7d:L4186` | Releases/deletes oCSLNetworkObject (vf+8(this,1)) during oCSLNetReplica::ctor_or_dtor_2 |
| `p_SLNetObject_DispatchCreateHandler` | `0x1408c06c0` | `P7d:L4132` | Reads/writes handler ID (+0x50), looks up create handler in *(+0x38)+0x40 map, invokes it |
| `p_SLNetObject_DispatchUpdateHandler` | `0x1408c0740` | `P7d:L4138` | Looks up update handler by +0x50 in *(+0x38)+0x78 map and invokes it with bit serializer |
| `p_SLNetObject_DrainReliableJitterBuffer` | `0x1408c0210` | `P7d:L4102` | Drains queued reliable replica packets (+0x12c0) with timestamp <= param_2 via oCSLNetBitSerializer |
| `p_SLNetObject_DrainUnreliableJitterBuffer` | `0x1408c03d0` | `P7d:L4108` | Drains queued unreliable replica packets (+0x12e8) via p_SLNetObject_ApplyUnreliablePacket |
| `p_SLNetObject_FindPeerSlot` | `0x1408c2850` | `P7d:L4192` | SwissTable lookup by 64-bit peer key (FUN_140215460) for oCSLNetworkObject::vf11/vf12 |
| `p_SLNetObject_FlushAndNotifyDestroyed` | `0x1408c07b0` | `P7d:L4144` | Drains all remaining reliable jitter packets (UINT64_MAX) and tail-calls destroy callback +0xc8 |
| `p_SLNetObject_InvokeCreateCallback` | `0x1408c05e0` | `P7d:L4120` | Invokes user callback +0x68 on network object +0x40 and increments counter +0x54 |
| `p_SLNetObject_InvokeDestroyCallback` | `0x1408c0650` | `P7d:L4126` | Invokes user callback +0x80 on network object +0x40 and increments counter +0x54 |
| `p_SLNetReplica_Alloc` | `0x1408c3540` | `P7d:L4228` | Allocates 0x1550B oCSLNetReplica (oCSLNetReplicationManagerSceneContext::vf15/vf17) |
| `p_SLNetReplica_ClearChannelBufferArray` | `0x1408c3380` | `P7d:L4222` | Frees param_2 consecutive channel byte buffers during oCSLNetReplica::ctor_or_dtor_2 |
| `p_SLNetReplica_ClearReplicationMap` | `0x1408bc410` | `P7d:L4042` | Scans and destroys SwissTable entries (+0x208) during oCSLNetReplica::ctor_or_dtor_2 |
| `p_SLNetReplica_FindOrInsertChannelKey` | `0x1408c3d90` | `P7d:L4258` | SwissTable find-or-insert by 32-bit key (str_packet_will_be_split_b_send) |
| `p_SLNetReplica_FindOrInsertPeerEntry` | `0x1408c3c10` | `P7d:L4252` | SwissTable find-or-insert by 64-bit peer key (oCSLNetReplica::vf23, str_packet_will_be_split_b_send) |
| `p_SLNetReplica_InitChannelBuffers` | `0x1408ba7b0` | `P7d:L4036` | Initializes per-channel serialization buffer structs inside oCSLNetReplica::ctor_or_dtor |
| `p_SLNetReplica_OnSyncRequestMessage` | `0x1408bcd90` | `P7d:L4066` | Handles message ID 0x1a55533c, builds 1-element peer vector, invokes vf+0xe8 |
| `p_SLNetReplica_PrepareInsertSlot` | `0x1408c3f30` | `P7d:L4264` | SwissTable slot probing and growth/cleanup trigger for p_SLNetReplica_FindOrInsertChannelKey |
| `p_SLNetReplica_RehashChannelMap` | `0x1408c4320` | `P7d:L4276` | Allocates grown SwissTable control/slot arrays and rehashes oCSLNetReplica channel map |
| `p_SLNetReplica_UnregisterReplicaId` | `0x1408bcbb0` | `P7d:L4060` | Swap-removes ID param_3 from +0x240/+0x248 list and erases it from +0x208 SwissTable |
| `p_SLNetReplicaManager_FindConnectionByPeer` | `0x1408bceb0` | `P7d:L4072` | Scans connection array *(this+0x48)+0x10 comparing peer IDs (vf+0x18) |
| `p_SLNetReplicationMgr_CancelPendingForReplica` | `0x1408bca10` | `P7d:L4048` | Removes matching pending RPC/deferred entries for replica param_2 from +0x198/+0x1a0 array |
| `p_SLNetReplicationMgr_DispatchOrQueuePeerMsg` | `0x1408bcac0` | `P7d:L4054` | Finds peer connection via FindConnectionByPeer and invokes +0xe0 immediately, or queues on +0x198 |
| `p_SLNetReplicationMgr_SendBroadcastMessage88` | `0x1408bd1c0` | `P7d:L4084` | Serializes packet ID 0x88 (oCSLNetBitSerializer) and broadcasts message to peers (vf26/vf27) |
| `p_SLNetReplicationMgr_SendDirectMessage87` | `0x1408bcf10` | `P7d:L4078` | Serializes packet ID 0x87 (oCSLNetBitSerializer) and sends direct message to target peer (vf24/vf25) |
| `p_SLNetSwissTable_DropDeletedWithoutResize` | `0x1408c40a0` | `P7d:L4270` | SwissTable drop_deletes_without_resize converting tombstones in-place without reallocating |
| `p_SLNetSwissTable_EraseSlot` | `0x1408c1ba0` | `P7d:L4168` | Marks SwissTable control byte deleted/empty and updates size/growth-left (oCSLNetReplica::vf45) |
| `p_SLNetSwissTable_FindU32Key` | `0x1408c3630` | `P7d:L4234` | SwissTable lookup by 32-bit replica/channel key (oCSLNetReplica::vf45, ClearReplicationMap) |
| `p_SLNetSwissTable_FreeBuffer` | `0x1408c1a20` | `P7d:L4156` | Frees control/slot buffer of oCSLNetReplica SwissTable if capacity param_1[3]!=0 |
| `p_SLNetSwissTable_InitEmpty` | `0x1408c1a80` | `P7d:L4162` | Initializes empty oCSLNetReplica SwissTable pointing to static empty sentinel DAT_140f03fb0 |
| `p_StdVector16_FreeBuffer` | `0x14051aee0` | `P7b:L478` | Called by 0x1408c49c0 and Stormancer::PeerFilter::dtor_deleting; frees aligned std::vector buffer (16-byte stride) via Crt_Free. |
| `p_SteamImpl_InitPartySceneLockApi` | `0x1400dd4a0` | `P7d:L10` | SteamImpl::initializePartyScene lambda; locks weak SteamApi ref or throws ObjectDeletedException. |
| `p_SteamImpl_InitPartySceneSendVoidResult` | `0x1400dd830` | `P7d:L16` | SteamImpl::initializePartyScene lambda; sends VoidSteamOperationResult RPC response. |
| `p_SteamImpl_OnSubscriptionDispatch` | `0x1400dc660` | `P7d:L4` | SteamImpl::subscribe lambda; copies entry vector and destroys temp param_2. |
| `p_SteamPersona_ForwardFriendEntry` | `0x1400fbc20` | `P7d:L22` | Called by str_steam_personaName; copies 0x90-byte friend entry and forwards to 0x1401083e0. |
| `p_Stormancer_AsyncInitMap_OnException` | `0x1409fb860` | `P7b:L520` | Called by pplx::_Task_impl_base::_AsyncInit<std::unordered_map<...>>::vf3; formats error string and calls 0x140a080a0. |
| `p_Stormancer_BuildStringFromCStrPtr` | `0x14026fd80` | `P7d:L244` | Called by 0x140915290/17730; constructs oCString from C-string pointer *param_2. |
| `p_Stormancer_ForwardRpcInvoke` | `0x140333950` | `P7d:L1156` | Called by 0x140331cc0; builds request via 0x140333e40 and invokes 0x140334050. |
| `p_Stormancer_PacketObserver_OnError` | `0x140b073a0` | `P7b:L544` | Called by rxcpp::detail::specific_observer<shared_ptr<Stormancer::Packet<IScenePeer>>>::vf3; formats error string and propagates via 0x1400c7170. |
| `p_Stormancer_PartyService_HandleSyncError` | `0x1409455a0` | `P7b:L496` | Called exclusively by EH catch 0x140df4320; marks state +0x28=1 and chains retry/error continuation via 0x14096b070. |
| `p_Stormancer_PartyService_SyncPartyStateBody` | `0x1408d9660` | `P7b:L490` | Called exclusively by std::_Func_impl_no_alloc<...PartyService::syncPartyStateTaskWithRet...>::vf2; locks weak_ptr via 0x14092e140 and executes party sync body. |
| `p_Stormancer_PeerFilter_Dtor` | `0x1408c49c0` | `P7b:L484` | Called by EH dtor 0x140e6bdf0; frees internal vector at param_1+0x10 via 0x14051aee0. |
| `p_Stormancer_RpcObserver_OnError` | `0x140b05440` | `P7b:L538` | Called by str_RPC_failed_An_unknown_error_occured_on_the_server and str_Failed_to_send_rpc_packet_on_route; forwards exception_ptr to observer vftable[3] and unsubscribes. |
| `p_Stormancer_SendRpcPacket` | `0x140b0e5a0` | `P7b:L550` | Called by Stormancer::RakNetTransport::vf11 and 0x140df4320; serializes/sends Stormancer RPC packet. |
| `p_StormancerDi_WrapDtGameSessionFactory` | `0x140332930` | `P7d:L1144` | Called by DtGameSessionsPlugin::vf6; wraps DtGameSessionService std::function factory. |
| `p_StormancerEvent_SubscribePacketHandler` | `0x140329650` | `P7d:L1102` | Called by DtGameSessionsApiImpl::vf3 and P2PStormancerConnection::vf1; subscribes packet event. |
| `p_StormancerEvent_UnsubscribePacketHandler` | `0x140329950` | `P7d:L1108` | Called by Stormancer packet Event cleanup lambda; unsubscribes under mutex. |
| `p_StormancerGameFinder_CopyStatusPayload` | `0x1408ca4b0` | `P7d:L4282` | Copies two strings (+0x00,+0x20) and shared_ptr control block (+0x40/+0x48) for GameFinder status |
| `p_StormancerGameFinder_DestroyStatusPayload` | `0x1408ca5b0` | `P7d:L4288` | Decrements shared_ptr refcount (+0x28) and destructs status string (GameFinderService lambdas) |
| `p_StormancerGameFinder_OnContainerErrorLambda` | `0x1408cf140` | `P7d:L4306` | GameFinderContainer async continuation handling status/error code (param_2) and cleanup |
| `p_StormancerGameFinder_OnContainerReadyLambda` | `0x1408cee00` | `P7d:L4300` | GameFinderContainer async continuation dispatching GameFinder status update and releasing payload |
| `p_StormancerGameFinder_OnServiceUpdateLambda` | `0x1408cac30` | `P7d:L4294` | GameFinderService::initialize <lambda_1> unpacking incoming Stormancer GameFinder update stream |
| `p_StormancerGameSession_InitConnectionState` | `0x1408fcac0` | `P7d:L4354` | Initializes Stormancer GameSession connection/token state structs and strings |
| `p_StormancerGameSession_RequestP2PToken` | `0x1408ff000` | `P7d:L4360` | Calls "GameSession.GetP2PToken" RPC (throws Stormancer::ObjectDeletedException if disposed) |
| `p_StormancerParty_ApplyMemberStatusDiff` | `0x1408dc790` | `P7d:L4336` | Mutex-locked (+0x218) handler merging incoming party member status list against +0x158/+0x160 |
| `p_StormancerParty_CompleteVoidTaskContinuation` | `0x1408da250` | `P7d:L4330` | Unwraps completed pplx::task (FUN_1400c7330) and builds completed void task result |
| `p_StormancerParty_OnGameFinderEventLambda` | `0x1408ed700` | `P7d:L4348` | Party_Impl::initialize <lambda_3> copying GameFinder payload and dispatching |
| `p_StormancerParty_OnGameFinderStatusLambda` | `0x1408ed4f0` | `P7d:L4342` | Party_Impl::initialize <lambda_2> handling GameFinder status notification from party service |
| `p_StormancerParty_OnMemberStatusUpdateLambda` | `0x1408d6580` | `P7d:L4312` | PartyService::initialize <lambda_4> forwarding received member status update to handler |
| `p_StormancerParty_SendUpdatePlayerStatusRpc` | `0x1408d9ea0` | `P7d:L4324` | PartyService::updatePlayerStatusWithRetries RPC sender calling "party.updategamefinderplayerstatus" |
| `p_StormancerParty_UpdateGameFinderStatus` | `0x1408d9980` | `P7d:L4318` | Mutex-locked PartyService task launching player GameFinder status update (str_party_partyNotReady) |
| `p_StormancerRpc_SerializeStringArg` | `0x140332e30` | `P7d:L1150` | Shared slot 2 on Stormancer::RpcService::rpc<..., string> lambdas; writes captured string +0x10. |
| `p_TimeSync_DetachReplica` | `0x14085d100` | `P7d:L3766` | Detaches Time Synchronizer replica and clears parent pointer param_1[2] |
| `p_TimeSync_ErasePeerEntry` | `0x14085fc10` | `P7d:L3814` | Erases peer entry from oCTimeSynchronizer SwissTable and frees slot payload |
| `p_TimeSync_EstimateOneWayLatencyMs` | `0x14085ca30` | `P7d:L3742` | Estimates one-way network latency min(rtt,500)*0.5*1.15 + baseDelay for remote clock sync |
| `p_TimeSync_GetPeerSyncedTime` | `0x14085cbe0` | `P7d:L3754` | Looks up peer entry in +0x160 SwissTable and returns synchronized float timestamp +0x24 |
| `p_TimeSync_OnPacketTimestamp` | `0x14085d3d0` | `P7d:L3772` | Stores remote timestamp +0x20 and updates peer clock via SyncPeerClockFromReplica |
| `p_TimeSync_OnReplicaCreate` | `0x14085d020` | `P7d:L3760` | Handles incoming Time Synchronizer replica creation in oCDtGameScene::vf22, registers peer |
| `p_TimeSync_OnReplicaDestroyed` | `0x14085d400` | `P7d:L3778` | Removes destroyed peer entry from time-sync SwissTable and calls DetachReplica |
| `p_TimeSync_SyncPeerClockFromReplica` | `0x14085cad0` | `P7d:L3748` | Computes peer clock offset and synchronized timestamp (*param_4) using EstimateOneWayLatencyMs |
| `p_TimeSynchronizerNetData_Alloc` | `0x140860630` | `P7d:L3844` | Allocates 0x28B oCTimeSynchronizerNetworkData for str_Time_Synchronizer |
| `p_TimeSyncPeerMap_FindOrInsert` | `0x140860cd0` | `P7d:L3874` | SwissTable find-or-insert by 64-bit peer ID for p_TimeSync_OnReplicaCreate |
| `p_TimeSyncPeerMap_PrepareInsertSlot` | `0x140860ff0` | `P7d:L3880` | SwissTable slot probing and growth trigger for p_TimeSyncPeerMap_FindOrInsert |
| `p_TimeSyncPeerMap_Rehash` | `0x140861a50` | `P7d:L3886` | Allocates grown SwissTable control/slot arrays and rehashes TimeSync peer table |
| `p_TunnelClient_AttachReplicaAndSubscribe` | `0x140327a10` | `P7d:L1072` | Called by LobbyGs::vf15; assigns tunnel port (ntohs) and subscribes replica. |
| `p_TunnelClient_Destroy` | `0x1403282a0` | `P7d:L1078` | Called by 0x1402af4f0; destroys oCSLNetReplica at +0x8 and closes tunnel socket. |
| `p_TunnelClient_OnSocketPacketReceived` | `0x140328310` | `P7d:L1084` | Called by TunnelRNS2EventHandler::vf1; forwards RakNet packet into Stormancer tunnel. |
| `p_TunnelClient_SendPacket` | `0x140328540` | `P7d:L1090` | References TunnelClient.cpp; packs payload into 0x800-byte BitStream and sends via RakNet. |

<a id="sec-6-engine"></a>

## 6. Engine Physics (`bt*`), Graphics, Animation & Audio (139)

Bullet physics (`btGjk*`, `Collision*`), 3D rendering/effects (`oC3d*`), animation, camera, and audio/Wwise internals.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_AnimaticDirSpeed_CleanupCallbacks` | `0x1407ad500` | `P7d:L3298` | Shared vftable[8] unbinding delegate callbacks and forwarding to oIEntityCpntAnimaticNode::vf8 |
| `p_AnimaticDirSpeed_GetSettingsFlag` | `0x1407aca10` | `P7d:L3280` | Shared vftable[33] returning bool flag at settings+0x420 for QuadDirTwoSpeedAnimatic/LeftRightAnimatic |
| `p_AnimaticDirSpeed_IsSpeedNegative` | `0x1407aca20` | `P7d:L3286` | Shared vftable[34] returning whether bound speed signal (+0x1a0/+0x1a8) is < 0.0 |
| `p_AnimaticDirSpeed_ResetBindings` | `0x1407ad2f0` | `P7d:L3292` | Shared vftable[6] releasing speed signal +0x1a8 and zeroing cached node pointers |
| `p_AnimaticOrBulletOwner_GetField2a0` | `0x1407ad890` | `P7d:L3310` | Shared vftable getter returning *(u32*)(this+0x2a0) (LeftRightAnimatic::vf30, BulletRigidBodyOwner::vf17) |
| `p_AnimaticStateGraph_PruneInactiveNodes` | `0x1407bdf20` | `P7d:L3316` | Queries active animatic nodes (FUN_1407b7db0) and removes stale listeners from +0x400/+0x408 |
| `p_BeamRenderer_UpdateIfOwnerValid` | `0x14045ea70` | `P7d:L2212` | Shared slot 8 on BillboardBeamRenderer and MeshBeamRenderer; tail-calls slot +0x58 if owner valid. |
| `p_btClosestPointInput_Init` | `0x140a8b7d0` | `P7c:L676` | Called by btConvexConvexAlgorithm::vf1; initializes btDiscreteCollisionDetectorInterface::ClosestPointInput::m_maximumDistanceSquared = BT_LARGE_FLOAT (1e18f) at +0x80. |
| `p_btCollisionWorld_ComputeSweptAabb` | `0x140a77870` | `P7b:L208` | Called by 0x140a73930; calls shape getAabb vftable[1] and expands min/max bounds by linear velocity param_3 * param_5. |
| `p_btCollisionWorld_ConvexSweepTest` | `0x140a73930` | `P7b:L202` | Called by oCBulletWorld::vf49/vf51; constructs btSingleSweepCallback and computes swept AABB via 0x140a77870. |
| `p_btCollisionWorld_ObjectQuerySingleInternal` | `0x140a71590` | `P7c:L652` | Bullet btCollisionWorld::objectQuerySingleInternal; called by btSingleSweepCallback::vf1, invokes btContinuousConvexCollision::vf1 and btBvhTriangleMeshShape::performConvexcast. |
| `p_btContinuousConvexCollision_ComputeClosestPoints` | `0x140a8bdd0` | `P7c:L682` | Bullet btContinuousConvexCollision::computeClosestPoints; called exclusively by btContinuousConvexCollision::vf1, delegates to btGjkPairDetector::getClosestPointsNonVirtual (0x140aa5aa0). |
| `p_btConvexShape_GetMarginNonVirtual` | `0x140a7c900` | `P7c:L670` | Bullet btConvexShape::getMarginNonVirtual; switches on m_shapeType (+0x08) to return collision margin or virtual getMargin() (+0x58). |
| `p_btConvexShape_LocalGetSupportVertexNonVirtual` | `0x140a7c790` | `P7c:L664` | Bullet btConvexShape::localGetSupportVertexNonVirtual; normalizes direction and adds margin (0x140a7c900) to support vertex without margin (0x140a7c230). |
| `p_btConvexShape_LocalGetSupportVertexWithoutMarginNonVirtual` | `0x140a7c230` | `P7c:L658` | Bullet btConvexShape::localGetSupportVertexWithoutMarginNonVirtual; switches on m_shapeType (+0x08) to compute unmargined support vertex. |
| `p_btGjk_ComputeMinkowskiSupport` | `0x140aa4520` | `P7c:L688` | Called by 0x140aa5aa0; computes world support points supA, supB and Minkowski difference w = supA - supB via localGetSupportVertexWithoutMarginNonVirtual. |
| `p_btGjk_FloatNearEqual` | `0x140aa4820` | `P7c:L694` | Called by 0x140aa49a0; float approximate equality within FLT_EPSILON (1.1920929e-7). |
| `p_btGjk_FloatSign` | `0x140aa4960` | `P7c:L706` | Called by 0x140aa55c0; returns -1, 0 (within FLT_EPSILON), or +1 for float sign. |
| `p_btGjk_PointToSegmentDistSq` | `0x140aa49a0` | `P7c:L712` | Called by 0x140aa4c30; computes squared distance and optional closest point from point to line segment. |
| `p_btGjk_PointToTriangleDistSq` | `0x140aa4c30` | `P7c:L718` | Called by 0x140aa5020 and 0x140aa55c0; computes squared distance from point to triangle (interior projection or 3-edge fallback via 0x140aa49a0). |
| `p_btGjk_ReduceTetrahedronSimplex` | `0x140aa55c0` | `P7c:L730` | Called by 0x140aa5aa0; reduces 4-vertex GJK simplex toward origin using face signs and delegates triangle reduction to 0x140aa5020. |
| `p_btGjk_ReduceTriangleSimplex` | `0x140aa5020` | `P7c:L724` | Called by 0x140aa55c0 and 0x140aa5aa0; reduces 3-vertex GJK simplex toward origin and computes next search direction. |
| `p_btGjk_Vec3NearEqual` | `0x140aa4870` | `P7c:L700` | Called by 0x140aa5020; component-wise FLT_EPSILON equality test for two 3D vectors. |
| `p_btGjkEpa_Det3` | `0x140aa9b90` | `P7c:L766` | Bullet btGjkEpa2 det(a, b, c); called by GJK::projectorigin4 (0x140aaa380) to compute 3x3 determinant / scalar triple product. |
| `p_btGjkEpa_EPA_Evaluate` | `0x140aaa8c0` | `P7c:L790` | Bullet btGjkEpa2 EPA::Evaluate; expands polytope around origin to find minimum penetration normal and depth. |
| `p_btGjkEpa_EPA_ExpandHorizon` | `0x140aab760` | `P7c:L814` | Bullet btGjkEpa2 EPA::expand; recursively removes faces visible from new support vertex and stitches horizon faces. |
| `p_btGjkEpa_EPA_FindBestFace` | `0x140aab710` | `P7c:L808` | Bullet btGjkEpa2 EPA::findbest; scans hull face list (+0x7068) for face with minimum squared origin distance. |
| `p_btGjkEpa_EPA_GetEdgeDist` | `0x140aab190` | `P7c:L796` | Bullet btGjkEpa2 EPA::getedgedist; computes origin-to-edge distance when face projection falls outside edge. |
| `p_btGjkEpa_EPA_NewFace` | `0x140aab410` | `P7c:L802` | Bullet btGjkEpa2 EPA::newface; allocates sFace from stock (+0x7078), computes plane normal/distance, and appends to hull (+0x7068). |
| `p_btGjkEpa_EPA_RemoveFaceFromList` | `0x140aaa880` | `P7c:L784` | Bullet btGjkEpa2 EPA::remove; unlinks sFace node (+0x48/+0x50) from doubly-linked sList. |
| `p_btGjkEpa_GJK_EncloseOrigin` | `0x140aa9380` | `P7c:L754` | Bullet btGjkEpa2 GJK::EncloseOrigin; called by EPA::Evaluate (0x140aaa8c0) to expand 1/2/3-simplex into origin-enclosing tetrahedron. |
| `p_btGjkEpa_GJK_Evaluate` | `0x140aa8910` | `P7c:L748` | Bullet btGjkEpa2 GJK::Evaluate; runs GJK loop using getsupport (0x140aa9a30) and projectorigin3/4 (0x140aa9c40/0x140aaa380). |
| `p_btGjkEpa_GJK_GetSupport` | `0x140aa9a30` | `P7c:L760` | Bullet btGjkEpa2 GJK::getsupport; normalizes direction and computes Support0(d) - Support1(-d). |
| `p_btGjkEpa_GJK_ProjectOrigin3` | `0x140aa9c40` | `P7c:L772` | Bullet btGjkEpa2 GJK::projectorigin(a, b, c, w, m); projects origin onto triangle simplex. |
| `p_btGjkEpa_GJK_ProjectOrigin4` | `0x140aaa380` | `P7c:L778` | Bullet btGjkEpa2 GJK::projectorigin(a, b, c, d, w, m); projects origin onto tetrahedron simplex using Det3 and ProjectOrigin3. |
| `p_btGjkEpa_InitializeShapes` | `0x140aab910` | `P7c:L820` | Bullet btGjkEpa2 Initialize; populates sResults and MinkowskiDiff relative transform and support fn pointer. |
| `p_btGjkEpa_MinkowskiDiff_Support1` | `0x140aa87c0` | `P7c:L742` | Bullet btGjkEpa2 MinkowskiDiff::Support1; transforms direction to shape1 local space, invokes support fn +0x80, transforms result back. |
| `p_btGjkEpaSolver2_Penetration` | `0x140aac350` | `P7c:L826` | Bullet btGjkEpaSolver2::Penetration; called exclusively by btGjkEpaPenetrationDepthSolver::vf1, runs GJK + EPA and fills sResults. |
| `p_btGjkPairDetector_GetClosestPointsNonVirtual` | `0x140aa5aa0` | `P7c:L736` | Bullet btGjkPairDetector::getClosestPointsNonVirtual; called by btGjkConvexCast::vf1, 0x140a8bdd0, btMinkowskiPenetrationDepthSolver::vf1, btConvexConvexAlgorithm::vf1. |
| `p_btRigidBody_ApplyImpulse` | `0x140846f50` | `P7c:L628` | Called by 0x1408539d0 and oCTBulletRigidBodyOwner::vf34; updates linear velocity (+0x1b0) and calls p_btRigidBody_ApplyTorqueImpulse with relPos x (impulse * linearFactor). |
| `p_btRigidBody_ApplyTorqueImpulse` | `0x140846e00` | `P7c:L622` | Called by 0x140846f50 and btDiscreteDynamicsWorld::vf36; adds (m_invInertiaTensorWorld * torque) * m_angularFactor to btRigidBody::m_angularVelocity (+0x1c0). |
| `p_btVoronoiSimplexSolver_Init` | `0x140a6f8c0` | `P7c:L646` | Called by btConvexConvexAlgorithm::vf1; initializes btVoronoiSimplexSolver m_equalVertexThreshold=1e-4f (+0x140) and clears cached-valid flags (+0x160). |
| `p_BulletDynamicCapsuleOwner_Dtor` | `0x1408510f0` | `P7d:L3706` | Destroys oCTBulletRigidBodyOwner<oIDynamicCapsule,oBtCapsuleShape,...> and btRigidBody/btMotionState |
| `p_BulletDynamicCylinderOwner_Dtor` | `0x140850eb0` | `P7d:L3700` | Destroys oCTBulletRigidBodyOwner<oIDynamicCylinder,oBtCylinderShape,...> and btRigidBody/btMotionState |
| `p_BulletGhost_UpdateSingleAabb` | `0x1407f7830` | `P7d:L3442` | Shared vftable[14] updating ghost object AABB in Bullet collision world |
| `p_BulletGhostCapsuleOrBox_GetTransformMatrix` | `0x1407f7b40` | `P7d:L3472` | Shared vftable[12] reading 4x4 transform matrix from Bullet object +0x270 (Capsule/Box/Cylinder) |
| `p_BulletGhostCapsuleOrBox_SetPosition` | `0x1407f7c20` | `P7d:L3478` | Shared vftable[10] writing 3D origin vector into Bullet object +0x270+0x40 (Capsule/Box/Cylinder) |
| `p_BulletGhostCapsuleOwner_Dtor` | `0x1407f7d60` | `P7d:L3484` | Destroys oCTBulletGhostObjectOwner<oIGhostCapsule,oBtCapsuleShape,...> and btPairCachingGhostObject |
| `p_BulletGhostOrStatic_SetCollisionGroup` | `0x1407f7810` | `P7d:L3436` | Shared vftable[16] incrementing dirty counter +0x168 and writing collision group at +0x100 |
| `p_BulletGhostOrStatic_SetCollisionMask` | `0x1407f77e0` | `P7d:L3430` | Shared vftable[18] incrementing dirty counter +0x168 and writing collision mask at +0x104 |
| `p_BulletGhostOrStatic_SetEnabled` | `0x1407f7770` | `P7d:L3424` | Shared vftable[8] setting active flag +0x4c on oCBulletGhostSphere/oCBulletStaticShapeList |
| `p_BulletGhostSphere_GetTransformMatrix` | `0x1407f7860` | `P7d:L3448` | Shared vftable[12] reading 4x4 transform matrix from Bullet object +0x260 |
| `p_BulletGhostSphere_SetPosition` | `0x1407f7940` | `P7d:L3460` | Shared vftable[10] writing 3D origin vector into Bullet object +0x260+0x40 |
| `p_BulletGhostSphere_SetTransformMatrix` | `0x1407f78d0` | `P7d:L3454` | Shared vftable[11] writing 4x4 transform matrix into Bullet object +0x260 |
| `p_BulletGhostSphereOwner_Dtor` | `0x1407f7990` | `P7d:L3466` | Destroys oCTBulletGhostObjectOwner<oIGhostSphere,btSphereShape,float> and btPairCachingGhostObject |
| `p_BulletPhysics_ConvexSweepQuery` | `0x1407f7120` | `P7b:L196` | Called exclusively by 0x1407f6f60; runs Bullet convex sweep query against world shapes. |
| `p_BulletPhysics_SweepActiveShape` | `0x1407f6f60` | `P7b:L190` | Physics sweep callback (@rdata 0x140f90498); checks active flag *(comp+0x64) & 8, prepares identity transform, calls 0x1407f7120. |
| `p_BulletRigidBodyOwner_ApplyImpulse` | `0x1408539d0` | `P7c:L640` | oCTBulletRigidBodyOwner<Box/Capsule/Cylinder>::vftable[34]; activates rigid body (+0x298=1) and forwards to p_btRigidBody_ApplyImpulse(this+0x1a0, ...). |
| `p_BulletRigidBodyOwner_GetCenterOfMass` | `0x140851fd0` | `P7c:L634` | oCTBulletRigidBodyOwner<Box/Capsule/Cylinder>::vftable[25]; returns world origin (+0x1e0..+0x1e8) of embedded btRigidBody at +0x1a0. |
| `p_BulletStaticShape_GetCollisionObj` | `0x1408516c0` | `P7d:L3712` | Shared vftable[20] returning btCollisionObject* at +0x240 (StaticCylinder/StaticCapsule) |
| `p_BulletWorld_CollectGhostOverlaps` | `0x140847270` | `P7d:L3688` | Queries Bullet btPairCachingGhostObject overlapping pair cache (+0x1a0) and collects contact manifolds |
| `p_BulletWorld_CreateDynamicCapsule` | `0x140855670` | `P7d:L3724` | Allocates 0x4c0B oCBulletDynamicCapsule for oCBulletWorld::vf33 |
| `p_BulletWorld_CreateDynamicCylinder` | `0x1408555f0` | `P7d:L3718` | Allocates 0x4c0B oCBulletDynamicCylinder for oCBulletWorld::vf31 |
| `p_BulletWorld_CreateGhostCapsule` | `0x140855990` | `P7d:L3736` | Allocates 0x280B oCBulletGhostCapsule for FUN_1407ee2c0 |
| `p_BulletWorld_CreateGhostSphere` | `0x1408558a0` | `P7d:L3730` | Allocates 0x270B oCBulletGhostSphere for FUN_1407ee2c0 |
| `p_CollisionRaycast_CastSingle` | `0x1407f4d30` | `P7d:L3418` | Performs single physics raycast on oCEntityCpntCollisionRaycast::vf28, sets observables, activates output |
| `p_CollisionRaycast_UpdateBatch` | `0x1407f48d0` | `P7d:L3412` | Schedule step callback (Ray update) casting physics ray and updating hit/distance observables |
| `p_CollisionVolume_RefreshOverlaps` | `0x1407edfd0` | `P7d:L3358` | Dispatches by physics object class ID (0xd17ff66, etc.) to refresh overlap list +0xb0 via Bullet |
| `p_CollisionVolumeDetector_Ctor` | `0x1408008b0` | `P7d:L3496` | Constructs oCEntityCpntCollisionVolumeDetector with oIEntityCpnt and EntityCpntValueSignal<bool> bases |
| `p_CollisionVolumeDetector_GetTypeMeta` | `0x1407ef330` | `P7d:L3364` | Shared vftable type-meta getter returning DAT_14147be38 for oCEntityCpntCollisionVolumeDetector |
| `p_CollisionVolumeDetector_UpdateBatch` | `0x1407ef740` | `P7d:L3370` | Schedule step callback (Detection update) refreshing overlaps and activating/deactivating outputs |
| `p_CollisionVolumeExtraction_AccumulatePush` | `0x1407f0f90` | `P7d:L3406` | Sums weighted depenetration push vectors across active contacts for SolveOffset |
| `p_CollisionVolumeExtraction_ComputeContactWeight` | `0x1407f0df0` | `P7d:L3400` | Filters self/type-tested collision contacts (DAT_14147be50/bef0) and computes extraction push weight |
| `p_CollisionVolumeExtraction_GetTypeMeta` | `0x1407efb00` | `P7d:L3376` | Shared vftable type-meta getter returning DAT_14147bdd0 for oCEntityCpntCollisionVolumeExtraction |
| `p_CollisionVolumeExtraction_SolveOffset` | `0x1407f08b0` | `P7d:L3394` | Iteratively resolves overlapping collision volumes up to param_4 passes via AccumulatePush |
| `p_CollisionVolumeExtraction_UnregisterStep` | `0x1407f0520` | `P7d:L3382` | Removes extraction component from DAT_1412fb908 schedule step list on vf29 |
| `p_CollisionVolumeExtraction_UpdateBatch` | `0x1407f0690` | `P7d:L3388` | Schedule step callback (Extract update) solving depenetration vector and clearing sweep hits |
| `p_ConstraintZone_ContainsPoint` | `0x1404bea40` | `P7b:L304` | Called exclusively by oC3dParticleEffectorConstraintZone::vf7; tests 3D point param_2 against shape enum param_1[10] (box/sphere/cylinder/cone). |
| `p_ControlsList_PartitionByMedian` | `0x14040c190` | `P7c:L340` | Called by 0x140402e50 (OptionsMenu_BuildKeyboardControls/GamepadControls sort); MSVC median-of-3/9 partition over 8-byte (actionId, isGamepad) pairs using order tables DAT_140eda764/DAT_140eda710. |
| `p_CustomizeChallengePage_UpdateModifierSelection` | `0x140427dd0` | `P7a:L202` | Called by CustomizeChallengePage_OnToggleModifier and CustomizeChallengePageUiControllerEntityCpnt::vf28; copies modifier list (0x1401bc190), checks preset via 0x140320a30, calls GameModifierUi_PadSelectedSlots or 0x14035b260. |
| `p_EntityCpntCollisionGpn_OnOverlapHit` | `0x1407ba940` | `P7b:L184` | CollisionGpn callback (@rdata 0x140f8b2c8); skips self entity, tests 2D distance against combined radii +0xdc/+0x44, checks RTTI DAT_141477920. |
| `p_EntityCpntCollisionGpn_UpdateAll` | `0x1407ba740` | `P7b:L178` | Called exclusively by str_oCEntityCpntCollisionGpn_Collision_update; queries GPN collision traverser *(comp+0x190) and normalizes pushback vector +0x1b0..0x1b8. |
| `p_EosRtcAudio_FmodPcmReadCallback` | `0x140899f00` | `P7d:L4000` | FMOD PCM read callback streaming buffered EOS voice-chat audio from ring buffer +0x88..+0x98 |
| `p_GlobalShaderParamCpnt_ApplyValue` | `0x14078c8d0` | `P7d:L3244` | Switches on shader param type (settings+0x190) and writes value into global shader uniform block (+0x68) |
| `p_GlobalShaderParamCpnt_GetTypeMeta` | `0x14078c420` | `P7d:L3238` | Shared vftable type-meta getter returning DAT_14147bb60 for oe::GlobalShaderParamEntityCpnt |
| `p_MeshBeamRenderer_BuildSegmentBuffer` | `0x140631220` | `P7d:L2440` | Resizes/populates mesh beam segment vertex buffer (+0x28), called by oC3dMeshBeamRenderer::vf12 |
| `p_MeshBeamRenderer_GetTypeMeta` | `0x1406308c0` | `P7d:L2434` | Shared vftable type-meta getter returning DAT_14147a688 for oC3dMeshBeamRenderer |
| `p_MeshParticleRenderer_AllocInstanceArray` | `0x140635c20` | `P7d:L2446` | Overflow-checked new[N] allocating 0x68B mesh particle instances for oI3dMeshParticleRenderer::vf7 |
| `p_NavMeshRebuilder_RebuildTiles` | `0x140801f10` | `P7d:L3502` | Finds oe::DetourSceneContext and rebuilds affected Detour navmesh tiles for oCEntityCpntNavMeshRebuilder |
| `p_oC3dBeamEffect_AllocUpdateEmittersStep` | `0x1405ccc50` | `P7b:L364` | Called exclusively by 0x1405b2c40; allocates 200-byte oCTArrayScheduleStep<oC3dBeamEffect, _UpdateEmittersEffectors> and initializes two critical sections. |
| `p_oC3dBeamEffect_ComputeBounds` | `0x1405b3320` | `P7b:L358` | Called exclusively by 0x1405b29a0; initializes AABB (+FLT_MAX/-FLT_MAX) and computes 3D min/max bounds over beam vertices. |
| `p_oC3dBeamEffect_StartAndSchedule` | `0x1405b2c40` | `P7b:L346` | Called by oCVisualEffectBeam::vf9 and oC3dBeamEffect::vf4; allocates/registers update schedule step via 0x1405ccc50. |
| `p_oC3dBeamEffect_StopOrReset` | `0x1405b2ed0` | `P7b:L352` | Called by oCVisualEffectBeam::vf9/vf11, oC3dBeamEffect::vf4, 0x1405b29a0; stops emitters/renderers, clears buffers via 0x1405a4080, unregisters via 0x1405b25e0. |
| `p_oC3dBeamEffect_UnregisterScheduleSteps` | `0x1405b25e0` | `P7b:L328` | Called by oCVisualEffectBeam::vf7, oC3dBeamEffect::vf4, 0x1405b2ed0; unlinks beam schedule step (700/0x1245f196) from scheduler DAT_14143dda0. |
| `p_oC3dBeamEffect_UpdateEmittersEffectors` | `0x1405b2770` | `P7b:L334` | Called exclusively by oCTArrayScheduleStep<oC3dBeamEffect, &_UpdateEmittersEffectors>::vf1; steps beam emitters/effectors over active buffer. |
| `p_oC3dBeamEffect_UpdateRenderers` | `0x1405b29a0` | `P7b:L340` | Called exclusively by oCTArrayScheduleStep<oC3dBeamEffect, &_UpdateRenderers>::vf1; updates beam renderers and bounds via 0x1405b3320. |
| `p_oC3dBeamEffectorFade_ApplyAlphaScale` | `0x14062f140` | `P7b:L394` | Called exclusively by oC3dBeamEffectorFade::vf7; clamps fade param_2 to [0,1] and scales vertex alpha at +0x24 across all beam strips. |
| `p_oC3dBeamEffectorFade_GetMetaClass` | `0x14062da10` | `P7b:L292` | Returns DAT_14147a888 initialized by oC3dBeamEffectorFade::Register. |
| `p_oC3dBeamEffectorSizeRamp_GetMetaClass` | `0x14062d930` | `P7b:L286` | Returns DAT_14147a6e0 initialized by oC3dBeamEffectorSizeRamp::Register. |
| `p_oC3dBeamEmitter_EmitSegments` | `0x14062c610` | `P7b:L388` | Called exclusively by oC3dBeamEmitter::vf11 and vf6; generates beam ribbon segment vertices. |
| `p_oC3dBeamEmitter_GetMetaClass` | `0x1405b1f40` | `P7b:L268` | Returns DAT_141479ea0 initialized by oC3dBeamEmitter::Register. |
| `p_oC3dBeamEmitter_InitVertices` | `0x140636250` | `P7b:L406` | Called exclusively by oC3dBeamEmitter::vf11; default-initializes param_2 0x38-byte beam vertex structs (pos/dir/color/scale=1.0). |
| `p_oC3dBeamEmitter_IntegrateSpringPoint` | `0x14062c3b0` | `P7b:L382` | Called exclusively by oC3dBeamEmitter::vf11; integrates spring-damper force (+0x28 stiffness, +0x2c damping) on pos param_2, target param_3, vel param_4 over dt param_5. |
| `p_oC3dBillboardBeamRenderer_GetMetaClass` | `0x14045e850` | `P7b:L256` | Returns DAT_1414790f0 initialized by oC3dBillboardBeamRenderer::Register. |
| `p_oC3dEffector_ResetState` | `0x140615670` | `P7c:L412` | oC3dTrailEffectorUvRamp::vftable[6] and oC3dBeamEffectorOscillation::vftable[6]; clears active flag +0x10 and accumulator +0x20. |
| `p_oC3dParticleEffectorConstraintZone_GetMetaClass` | `0x14061bed0` | `P7b:L274` | Returns DAT_14147a7a0 initialized by oC3dParticleEffectorConstraintZone::Register. |
| `p_oC3dParticleEffectorForceSpeedNorm_GetMetaClass` | `0x14061d4c0` | `P7c:L418` | oC3dParticleEffectorForceSpeedNorm::vftable[0] and Settings::vftable[8]; returns DAT_14147a870. |
| `p_oC3dSubParticleRenderer_ClearNodes` | `0x140635cc0` | `P7b:L400` | Called by oC3dSubParticleRenderer::vf10/vf2 and 0x14062b1b0; destroys oC3dGraphNode entries via oC3dGraphNode::meta_cb2_impl and frees vector. |
| `p_oC3dSubParticleRenderer_GetMetaClass` | `0x14062ae50` | `P7b:L280` | Returns DAT_14147a710 initialized by oC3dSubParticleRenderer::Register. |
| `p_oC3dSubParticleRenderer_ReleaseAllInstances` | `0x14062b1b0` | `P7b:L370` | Called exclusively by oC3dSubParticleRenderer::vf2; locks pool SRWLock DAT_141451988 and releases all active sub-particle instances. |
| `p_oC3dSubParticleRenderer_UpdateAndSpawn` | `0x14062b610` | `P7b:L376` | Called exclusively by oC3dSubParticleRenderer::vf8; updates/spawns sub-particles via 0x1405b1a90 and Vector_InsertRange. |
| `p_oC3dTrailEffectorAlphaRamp_GetMetaClass` | `0x140610af0` | `P7c:L400` | oC3dTrailEffectorAlphaRamp::vftable[0] and Settings::vftable[8]; returns DAT_14147a838. |
| `p_oC3dTrailEffectorUvRamp_GetMetaClass` | `0x140610db0` | `P7c:L406` | oC3dTrailEffectorUvRamp::vftable[0] and Settings::vftable[8]; returns DAT_14147a8a8. |
| `p_oC3dTrailEmitterStick_GetMetaClass` | `0x140599450` | `P7c:L394` | oC3dTrailEmitterStick::vftable[0] and Settings::vftable[8]; returns DAT_141479e48. |
| `p_oCDtSurfaceParticleEmitter_GetMetaClass` | `0x1400be0a0` | `P7b:L244` | Returns DAT_1414775e0 initialized by oCDtSurfaceParticleEmitter::Register. |
| `p_ParticleEffectorAlphaConstant_GetTypeMeta` | `0x14061cf30` | `P7d:L2386` | Shared vftable type-meta getter returning DAT_14147a6a0 for oC3dParticleEffectorAlphaConstant |
| `p_ParticleEffectorApplyParentColor_GetTypeMeta` | `0x14061d200` | `P7d:L2392` | Shared vftable type-meta getter returning DAT_14147a660 for oC3dParticleEffectorApplyParentColor |
| `p_ParticleEffectorCollisionPlane_GetTypeMeta` | `0x14061c2b0` | `P7d:L2374` | Shared vftable type-meta getter returning DAT_14147a8c0 for oC3dParticleEffectorCollisionPlane |
| `p_ParticleEffectorColorConstant_GetTypeMeta` | `0x14061ce50` | `P7d:L2380` | Shared vftable type-meta getter returning DAT_14147a730 for oC3dParticleEffectorColorConstant |
| `p_ParticleEffectorPhysicCollision_GetTypeMeta` | `0x1408a4060` | `P7d:L4024` | Shared vftable type-meta getter returning DAT_14147c570 for oC3dParticleEffectorPhysicCollision |
| `p_ParticleEffectorUvRamp_GetTypeMeta` | `0x14061d7d0` | `P7d:L2398` | Shared vftable type-meta getter returning DAT_14147a738 for oC3dParticleEffectorUvRamp |
| `p_ParticleEmitterPoint_GetTypeMeta` | `0x14061adf0` | `P7d:L2368` | Shared vftable type-meta getter returning DAT_14147a8f8 for oC3dParticleEmitterPoint |
| `p_PhysicVolume_OnEntityApplyImpulse` | `0x1407f2d10` | `P7c:L508` | Registered via 0x1407fe8f0 in oCEntityCpntPhysicVolume::vf28/29; computes relative position from rigid body COM (vf25) and applies impulse via vf34 (+0x110). |
| `p_RefCountedPtr_Release` | `0x14010a880` | `P7b:L412` | Called by Reward_InitAllRewards, LobbyGs::vf4, oIRenderModule::vf3; atomically decrements refcount at +8, invokes release vftable[1] on 1->0, nulls *param_1. |
| `p_RenderPipelineOrNetSerializer_SetUserPtr` | `0x140591460` | `P7d:L2332` | Shared vftable setter storing param_2 at +0x20 (oCRenderPipeline::vf3, oCSLNetBitSerializer::vf29) |
| `p_RsRuntime_ForwardMemberSlot4` | `0x14045f340` | `P7d:L2224` | Shared slot 6 on oC3dTrailParticleRenderer and slot 4 on oCAnim*BlendNode; forwards to +0x18 slot +0x20. |
| `p_SubParticleRenderer_BuildTransformMatrix` | `0x1405b1a90` | `P7b:L322` | Called exclusively by 0x14062b610; initializes 4x4 identity matrix and computes sub-particle world transform. |
| `p_TerrainMeshTile_BuildChunkGeometry` | `0x1406c5790` | `P7d:L2554` | Builds terrain tile mesh chunk geometry/buffers and registers callback FUN_1406cd8b0 (oCTerrainMeshTile::vf11) |
| `p_TopDownCameraCpnt_SetTargetPosition` | `0x1407e7940` | `P7d:L3352` | Queries target entity position (vf+0x40) and copies XYZ into camera target +0x178..+0x180 |
| `p_TrailEffectorConstantSpeed_GetTypeMeta` | `0x140610510` | `P7d:L2356` | Shared vftable type-meta getter returning DAT_14147a8e8 for oC3dTrailEffectorConstantSpeed |
| `p_TrailEffectorSpeedNorm_GetTypeMeta` | `0x1406105f0` | `P7d:L2362` | Shared vftable type-meta getter returning DAT_14147a898 for oC3dTrailEffectorSpeedNorm |
| `p_TrailGraphic_AllocUpdateScheduleStep` | `0x1405a59c0` | `P7d:L2338` | Allocates 200B oIScheduleStep bound to oCTrailGraphic3dObject::UpdateNodeCallback |
| `p_TrailParticleMap_EraseById` | `0x140464b60` | `P7d:L2236` | Called by oC3dTrailParticleRenderer::vf8; erases trail particle entry via 0x140465c20. |
| `p_TrailParticleMap_FindById` | `0x140465c20` | `P7d:L2242` | Called by oC3dTrailParticleRenderer::vf8 and 0x140464b60; probes SwissTable by u32 key hash. |
| `p_TrailParticleMap_IteratorNext` | `0x1404642e0` | `P7d:L2230` | Called by oC3dTrailParticleRenderer::vf9 and 0x14076b340; advances 0x10-byte SwissTable iterator. |
| `p_TrailParticleRenderer_AppendNode` | `0x1406634e0` | `P7d:L2452` | Appends trail particle node pointer to vector via Vector_Grow (oC3dTrailParticleRenderer::vf3) |
| `p_TrailParticleRenderer_CreateGraphicNode` | `0x1406636a0` | `P7d:L2458` | Acquires trail graphic node from scene graph and binds renderer (oC3dTrailParticleRenderer::vf3) |
| `p_TrailParticleRenderer_Ctor` | `0x14046e2f0` | `P7d:L2248` | Called by oC3dTrailParticleRenderer::meta_cb0; constructs renderer, TrailGraphic3dObject, and pool. |
| `p_TrailParticleRenderer_GetClassId` | `0x14045ef30` | `P7d:L2218` | Vftable slot 0/8 on oC3dTrailParticleRenderer(/Settings); returns DAT_141479090. |

<a id="sec-7-crt"></a>

## 7. CRT, Toolchain, Concurrency (`pplx`), Containers, Telemetry & Misc (128)

Microsoft PPL/concurrency, exception handlers (`eh_*`), allocators, flat hash maps (`SwissTable`), strings, analytics/telemetry, and miscellaneous engine utilities.

| Symbol | Address | Source | Summary / Deferral Reason |
| --- | --- | --- | --- |
| `p_Analytics_AccumulateMetricBucket` | `0x1401f0c50` | `P7c:L10` | Callback registered by 0x1401f6990/0x1401f79d0 (Analytics session); accumulates float sum (+0x18) and count (+0x1c) in keyed 0x20-byte bucket vector at this+0xe8. |
| `p_AnalyticsMetricBucket_CopyKey` | `0x1400bb5b0` | `P7c:L4` | Called by 0x1401f0970 and 0x1401f0c50; copies u32 key hash and assigns bucket label string via String_Assign. |
| `p_AnalyticsMetricBucketVector_EmplaceBack` | `0x140203820` | `P7c:L22` | Called by 0x1401f0970 and 0x1401f0c50; grows 0x20-byte-stride metric bucket vector (0x14020f220) and default-initializes appended entry. |
| `p_BallisticComputer_ComputeTrajectory` | `0x1408161e0` | `P7d:L3526` | Computes ballistic arc velocity/flight-time and writes FloatObservable_Set(+0xe0) (vf28) |
| `p_BarkNarration_FilterSpeakersByRange` | `0x140878100` | `P7d:L3952` | Looks up narration range in AppSettings_SectionList and filters candidate speaker positions (+0x58) |
| `p_BasicLocomotionCpnt_SetVelocity` | `0x14081c400` | `P7d:L3568` | Stores vec3 velocity at +0xb8..+0xc0, computes speed magnitude, publishes float/vec3 signals (vf29) |
| `p_BasicLocomotionCpnt_UpdateBatch` | `0x14081c140` | `P7d:L3562` | Schedule step callback (Basic Locomotion update) advancing velocity/speed observables |
| `p_BeamEffectorAlphaRamp_GetTypeMeta` | `0x14062d830` | `P7d:L2410` | Shared vftable type-meta getter returning DAT_14147a8f0 for oC3dBeamEffectorAlphaRamp |
| `p_BeamEffectorColorRamp_GetTypeMeta` | `0x14062d730` | `P7d:L2404` | Shared vftable type-meta getter returning DAT_14147a5b8 for oC3dBeamEffectorColorRamp |
| `p_BeamEffectorFade_ApplyAlphaLoop` | `0x14062ef20` | `P7d:L2428` | Iterates beam vertices applying fade-in/fade-out alpha weights, called by oC3dBeamEffectorFade::vf7 |
| `p_BeamEffectorOscillation_GetTypeMeta` | `0x14062dd00` | `P7d:L2422` | Shared vftable type-meta getter returning DAT_14147a6b8 for oC3dBeamEffectorOscillation |
| `p_BeamEffectorUvOffset_GetTypeMeta` | `0x14062dc00` | `P7d:L2416` | Shared vftable type-meta getter returning DAT_14147a718 for oC3dBeamEffectorUvOffset |
| `p_BeamVertexBufferVector_Clear` | `0x1405a4080` | `P7b:L316` | Called by oCBeamGraphic3dObject, oCVisualEffectBeam::vf7, oC3dBeamEffect; frees inner buffers at +0x34 (stride 0x60) and outer vector. |
| `p_BulletSphere_SetRadius` | `0x14084fee0` | `P7d:L3694` | Shared vftable[15] setting uniform sphere radius +0x50..+0x58 and updating btSphereShape |
| `p_ByteVector_ResizeGrow` | `0x14027c800` | `P7d:L322` | Called by 0x14051f3a0/8bf0d0; doubles capacity from min 8 via 0x1402143d0 and sets count. |
| `p_ClipperPoly_SimplifyCollinearLoop` | `0x1404dba40` | `P7d:L2278` | Called by 0x1404d9760; walks 2D polygon vertex ring removing coincident/collinear vertices. |
| `p_CrtFree_DeleteNonNull` | `0x140328740` | `P7d:L1096` | Shared slot 2/18 on TunnelRNS2EventHandler and MetaTypes; frees non-null param_2. |
| `p_Ctti_GetTypeName_DtGameSessionService` | `0x14032f480` | `P7d:L1132` | Called by DtGameSessionsPlugin::vf6 and 0x14032ac40; computes ctti type hash/name. |
| `p_CustomFlagList_AddTag` | `0x140669590` | `P7a:L358` | Called by Entity_GainHealthHandler, HeroStats_OnDamageDealt/Taken, Hero_GrantMagicalObject; copies/strips string (0x14052af30), clamps to <=0x100, hashes via Crc32_TableInit + NamedEvent_Id_FromCrc, inserts {crc, oCString} into flag vector. |
| `p_CustomFlagList_ContainsTag` | `0x140669c80` | `P7b:L118` | Called by str_NotADash, Analytics_EmitSandmanBuy, str_revive_player, str_note_gain, str_key_used; linear-scans flag vector param_1+8 (stride 0x18) comparing length + memcmp against oCString *param_2. |
| `p_CustomFlagList_Merge` | `0x1406697f0` | `P7a:L364` | Called by HeroStats_OnDamageDealt, Hero_ModifyDreamShards, TileSpawn_PlaceTiles; merges {crc, oCString} entries (stride 0x18) from param_2+8 into param_1+8 deduplicated by CRC. |
| `p_DeliveryPoint_OnCollectIngredient` | `0x140300980` | `P7d:L952` | Resolves IngredientDef (0x14031eb80), updates delivery progress, broadcasts completion. |
| `p_DtDamage_NetSerialize` | `0x1403cf380` | `P7d:L1840` | Called by oCDtDamage::vf1 and oCDtProcessedDamage::vf1; serializes quantized damage floats and vectors. |
| `p_DtDamageExtension_CopyFields` | `0x1403ca910` | `P7c:L292` | Called by oCDtDamage::vf4 and oCDtProcessedDamage::vf4/vf5; copies oCDtDamage extension fields (+0x88+) including status vector (0x140249fd0) and value union vector (0x14024a730). |
| `p_DtGameSessionsPlugin_OnSceneCreated` | `0x140324700` | `P7d:L1066` | Called by DtGameSessionsPlugin::vf11; locks weak service ptr and calls initialize. |
| `p_DtGameSessionsPlugin_ResolveService` | `0x14032ac40` | `P7d:L1126` | Called by DtGameSessionsPlugin::vf11/13; resolves DtGameSessionService from DI container. |
| `p_DtNamedEventGainHealthResource_Alloc` | `0x1402f0130` | `P7c:L112` | Called by oCDtNamedEventGainHealthResource::vf3; allocates 0x68 bytes, constructs oCNamedEventGainHealth, sets oCDtNamedEventGainHealthResource::vftable, and invokes vf1. |
| `p_eh_catch_pplx_TaskCancelWithCurrentException` | `0x140d62870` | `P7b:L562` | MSVC EH catch funclet; captures __ExceptionPtrCurrentException and calls 0x1400c6920 to cancel pplx task. |
| `p_eh_cleanup_DestructExceptionObject` | `0x140e90342` | `P7b:L604` | MSVC EH cleanup funclet; calls _IsExceptionObjectToBeDestroyed and __DestructExceptionObject on C++ exception 0xe06d7363. |
| `p_eh_dtor_PeerFilter_140e6bdf0` | `0x140e6bdf0` | `P7b:L592` | MSVC EH unwind funclet; if flag bit 0 set at frame+0x40 destroys PeerFilter at frame+0x48 via 0x1408c49c0. |
| `p_eh_dtor_SharedPtr_140e6bd30` | `0x140e6bd30` | `P7b:L586` | MSVC EH unwind funclet; if flag bit 0 set at frame+0x40 releases shared_ptr at frame+0x90 via 0x1400fadd0. |
| `p_eh_dtor_StdFunction_140d654f0` | `0x140d654f0` | `P7b:L568` | MSVC EH unwind funclet; if flag bit 0 set at frame+0x20 destroys std::function at frame+0xd0 via 0x14014d610. |
| `p_eh_filter_RethrowFH4` | `0x140e90313` | `P7b:L598` | MSVC FH4 EH filter funclet; saves EXCEPTION_POINTERS and calls ExFilterRethrowFH4. |
| `p_EosP2P_FlushConnectionEstablishedList` | `0x14089e0f0` | `P7d:L4018` | Drains and frees global connection-established callback list (DAT_14146ff30/DAT_14146ff38) |
| `p_EosP2P_ReleasePendingCallbackList` | `0x14089dfb0` | `P7d:L4012` | Frees pointer array in EOS P2P connection-interrupted/remote-closed notification handlers |
| `p_EosRtcAudio_OnAudioFramesReceived` | `0x140899fd0` | `P7d:L4006` | Lazily creates FMOD stream (createStream/setSoundGroup/setUserData) and enqueues EOS RTC PCM frames |
| `p_FModEventInstance_StopAndDetach` | `0x14088d6d0` | `P7d:L3988` | Calls FMOD::Studio::EventInstance::stop, clears FMOD callback, releases instance |
| `p_FModEventProject_Free2dInstance` | `0x14088b280` | `P7d:L3982` | Unlinks oCFModEvent2dInstance from active list +0x90, calls dtor, returns node to pool |
| `p_FModNarration_CompareBarkPriority` | `0x14087d760` | `P7d:L3964` | Comparator sorting candidate barks by enabled flag (+0x78/+0x80) and priority score |
| `p_FModNarration_ResetGroupPlayedFlags` | `0x14087db70` | `P7d:L3970` | Recursively clears played flag +0x48 across bark group hierarchy (+0x348/+0x350) |
| `p_FModNarrationSceneCtx_OnLineEnded` | `0x14087cf00` | `P7d:L3958` | Clears active narration handle +0x2e8 and notifies/releases owner component +0x2c0 when param_3==0 |
| `p_FriendData_SwapMoveAssign` | `0x14044bc50` | `P7d:L2182` | Called by 0x140449af0; clears target via 0x14010df30 and swaps friend metadata qwords. |
| `p_FriendEntryVector_PushBack` | `0x140385b70` | `P7d:L1528` | Called by 0x1403762b0; grows 0x90-byte friend vector via 0x140214460 and copies entry. |
| `p_GameEventHitPointMod_Alloc` | `0x14082ced0` | `P7d:L3622` | Allocates 0x60B oCGameEventHitPointModification (vf3 factory) |
| `p_GameEventListener_OnMaxStatEvent` | `0x140694f90` | `P7c:L424` | Registered via 0x14069b6f0 in 0x140694650 (oCGameEventListener); filters tags (0x140695200), tracks max float at +0x14, dispatches changed (+0x38), goal (+0x20), and event (+0x50) signals. |
| `p_GameEventMaxHitPointMod_Alloc` | `0x14082cf20` | `P7d:L3628` | Allocates 0x60B oCGameEventMaxHitPointModification (vf3 factory) |
| `p_GameSessionGs_HandlePauseNetMsg` | `0x140290e80` | `P7d:L436` | Called by 0x140291420; handles msg 0x1a5bebbe ("PAUSE"/"UNPAUSE") over P2P session. |
| `p_GuidVector_InsertUnique` | `0x1402eb2d0` | `P7a:L34` | Called by HeroController_AddSkill on magicalObjectComp+0x1d*8 with settings+0x88 (16-byte identity GUID); scans 16-byte pairs and appends via 0x14014e1e0 if absent. |
| `p_GuidVector_Remove` | `0x1402eb360` | `P7a:L40` | Called by HeroController_RemoveSkill on magicalObjectComp+0x1d*8 with settings+0x88 (16-byte identity GUID); finds matching 16-byte entry, shifts remaining entries down, decrements count, returns 1 if removed. |
| `p_IngredientDef_FindById` | `0x14031eb80` | `P7d:L1060` | Called by IngredientGain::vf28, 0x140300980, 0x1403a3380; finds IngredientDef by ID. |
| `p_InputBinding_SharesKey` | `0x140681540` | `P7b:L112` | Called by 0x1403a1d90; compares 3-slot keybind arrays (+0x10, stride 4) checking matching scancode and 4 modifier bits. |
| `p_JsonObject_FindStringKey` | `0x14068c480` | `P7d:L2482` | Computes string length and probes JSON/config object for key (str_key_has_no_string_value, Account_GetDisplayName) |
| `p_LogFormatter_FormatDashRange` | `0x14044be70` | `P7d:L2194` | Called by 0x1404481b0; formats "{}-{}" into oCString via 0x14052ce80. |
| `p_LogFormatter_FormatTripletProgress` | `0x1402b2490` | `P7d:L640` | Called by 0x1402afa80; formats "{} {}/{}" via 0x14052ce80. |
| `p_LogFormatter_FormatU8OrHex` | `0x1402723f0` | `P7d:L280` | Called by str_GUID_Index and 0x14044be70; formats u8 as "%u" or hex via 0x1402bd650. |
| `p_MapPinCpnt_GetLabelOrRef` | `0x140342360` | `P7d:L1192` | Called by 0x140359d20 (InventoryMenu map); resolves entity value ptr at +0x150/+0x158. |
| `p_MapPinCpnt_IsDiscovered` | `0x140342320` | `P7d:L1186` | Called by 0x140359d20 (InventoryMenu map); reads bool entity value at +0x120/+0x128. |
| `p_MapPinCpnt_IsTeleportEnabled` | `0x1403422e0` | `P7d:L1180` | Called by 0x140359d20 (InventoryMenu map); reads bool entity value at +0x110/+0x118. |
| `p_Math_BuildBasisFromForwardUp` | `0x1404e58b0` | `P7b:L310` | Called by 0x1402c6af0 and oCUIntLightWithDropDown::vf8; normalizes forward/up vectors via 0x1403900a0 and computes orthonormal basis via cross products. |
| `p_MetaMethod_GetKindId7` | `0x14050ebb0` | `P7d:L2296` | Shared vftable[1] for oCTMetaMethod<oC2dWindowDescGo,...> returning constant 7 |
| `p_NamedEvent_BuildWithStringPayload` | `0x14066a320` | `P7d:L2464` | Assigns string payload and dispatches named event (oCDtEntityCpntPowerUp::vf5, NamedEventSenderCineBloc::vf25) |
| `p_NamedEvent_ReleaseQueuedBatch` | `0x14066c110` | `P7d:L2470` | Cleans up and frees queued named-event dispatch batch, called by NamedEvent_Dispatch |
| `p_NamedEventDPCollectIngredient_Alloc` | `0x14030e6a0` | `P7d:L1042` | Called by oCDtNamedEventDPCollectIngredient::vf3; allocates 0x58-byte event. |
| `p_NamedEventGainIngredient_Alloc` | `0x14030e360` | `P7d:L994` | Called by oCGameEventGainIngredient::vf3; allocates 0x58-byte event. |
| `p_NamedEventGainReroll_Alloc` | `0x14030e560` | `P7d:L1024` | Called by oCDtNamedEventGainReroll::vf3; allocates 0x58-byte event. |
| `p_NamedEventGameLockCondition_OnEventTriggered` | `0x140728210` | `P7c:L460` | Registered via 0x140738490 in oe::NamedEventGameLockConditionData::vf10; increments counter +0x28, checks completion vf14 (+0x70), and dispatches signal +0x10. |
| `p_NamedEventInteraction_Alloc` | `0x14030e420` | `P7d:L1006` | Called by oCDtNamedEventInteraction::vf3; allocates 0x58-byte event. |
| `p_NamedEventRemoveMelody_CopyCtor` | `0x1402fc7a0` | `P7d:L940` | Called by str_NamedEventRemoveMelody; copies melody ref at +0x50. |
| `p_oCString_CopyCtor` | `0x14010ee00` | `P7a:L340` | Called 677 times incl. HeroDef_LoadBaseEntity/LoadSkinEntity, Hero_GrantMagicalObject, RunRoster_ApplyModifiers, XpComponent_SetLevel; shallow-copies static oCString (flag 0x80000000) or heap-allocates and copies bytes. |
| `p_oCString_PathBasename` | `0x140528820` | `P7a:L328` | Called by HeroStats_OnDamageDealt and HeroStats_OnDamageTaken; scans backwards for '\' in oCString and returns view after last backslash. |
| `p_oCString_PathStripExtension` | `0x140528930` | `P7a:L334` | Called by HeroStats_OnDamageDealt and HeroStats_OnDamageTaken; finds last '\' then first '.' after it and returns copy truncated before '.'. |
| `p_oCString_RemoveChar` | `0x14052af30` | `P7a:L346` | Called by 0x140669590 to strip ' ', ',', ';', '!'; removes all occurrences of char param_2 in-place (COW via 0x14052bfe0 if static) and returns removal count. |
| `p_oCString_Reserve` | `0x14052ba70` | `P7a:L352` | Called by 0x140669590, 0x1403d22c0, 0x140528930; promotes static oCString or reallocates heap buffer to capacity >= param_2. |
| `p_oCVisualEffectBeam_GetMetaClass` | `0x14059dde0` | `P7b:L262` | Returns DAT_141479d78 initialized by oCVisualEffectBeam::Register. |
| `p_OString_ConcatTwo` | `0x1404a45a0` | `P7d:L2260` | Called by 0x140521020; reserves combined length and concatenates two oCStrings. |
| `p_PathFindingCpnt_ComputePath` | `0x140806ce0` | `P7d:L3508` | Runs Detour pathfinding query, updates path-valid bool, fires trigger (PathFindingEntityCpnt::vf28) |
| `p_PathFindingEntityCpnt_Ctor` | `0x140806480` | `P7c:L520` | Constructs oe::PathFindingEntityCpnt (oIEntityCpnt base, bool and 3 Vec3 EntityCpntValueSignals, embedded oCDetourRequest at +0xf8, zeroed state). |
| `p_PathFindingEntityCpnt_GetMetaClass` | `0x140806460` | `P7c:L514` | oe::PathFindingEntityCpnt::vftable[0] and Settings::vftable[9]; returns DAT_14147c048. |
| `p_PictureCineBlocFade_Start` | `0x1406d28b0` | `P7d:L2560` | Shared vftable[25] for oCPictureCineBlocFadeOut/FadeOutIn initializing picture size and visibility |
| `p_PlatformIconMap_FindByName` | `0x1403711f0` | `P7d:L1420` | Called by 0x1403762b0/449af0; hashes platform string via FNV-1a and resolves icon ID via 0x14011fa30. |
| `p_pplx_ContinuationTaskHandle_InvokePartySync` | `0x1409f58b0` | `P7b:L514` | Called exclusively by pplx::details::_PPLTaskHandle<...PartyService...>::vf1; promotes weak_ptr +0x38/+0x40 and invokes party sync continuation. |
| `p_pplx_Task_CreateContinuation` | `0x1409ae0e0` | `P7b:L508` | Called exclusively by 0x14096b070; allocates and links continuation task impl via 0x1400c7390. |
| `p_pplx_Task_Then` | `0x14096b070` | `P7b:L502` | Called by 0x1409455a0; throws pplx::invalid_operation("then() cannot be called on a default constructed task.") if empty, else creates continuation via 0x1409ae0e0. |
| `p_pplx_TaskCompletionEvent_CancelAll` | `0x14010a520` | `P7b:L466` | Locks CRITICAL_SECTION at +0x18, sets cancel flag +0x71=1, swaps and drains waiting task vector. |
| `p_pplx_TaskCompletionEvent_CancelAllLarge` | `0x140a182d0` | `P7b:L532` | Called exclusively by 0x140a080a0; locks CRITICAL_SECTION +0x18, sets cancel flag +0x171=1, drains waiting task list. |
| `p_pplx_TaskCompletionEvent_SetException` | `0x1400c7170` | `P7b:L460` | Called by 0x140b073a0; copies exception_ptr via __ExceptionPtrCopy, propagates exception via 0x140110580, frees temp buffer. |
| `p_pplx_TaskCompletionEvent_SetExceptionLocked` | `0x140a080a0` | `P7b:L526` | Called exclusively by 0x1409fb860; locks CRITICAL_SECTION +0x18, stores exception_ptr at +0x160, calls 0x140a182d0. |
| `p_pplx_TaskImpl_CancelWithException` | `0x1400c6920` | `P7b:L448` | Called by EH catch 0x140d62870; builds exception holder via 0x1400c6af0/0x1401104c0, cancels task via vftable[1], releases shared_ptr. |
| `p_pplx_TaskImpl_GetCreationContext` | `0x1400c6af0` | `P7b:L454` | Called exclusively by 0x1400c6920; copies task creation context at param_1+0x98 via 0x1400c6190. |
| `p_PtrHeap_SiftDown` | `0x1402fbf60` | `P7d:L934` | Called by 0x1402f0f00; binary heap sift-down on pointer array. |
| `p_PtrVector_InsertRangeCopy` | `0x14020f430` | `P7d:L70` | Called by Reward_InitAllRewards; inserts param_4 qwords at param_2 via Vector_InsertRange. |
| `p_Quat_RotateVec3` | `0x1404e6330` | `P7d:L2284` | Called by ParticleEmitter, AnimEvalNode, EntityCpnt3dText, CineBlocDummyAnim; rotates vec3 by quat. |
| `p_RefCountedPair_InsertOrLookup` | `0x140203ec0` | `P7d:L40` | Called by 0x1401e2e60; increments refcount on *param_3 and inserts/looks up pair via 0x14024be20. |
| `p_RefCountedPtr_Assign` | `0x1400bf810` | `P7a:L304` | Called by 0x14082ba30; atomically decrements old refcount at (*param_1)+8 (releasing via vftable[1] on 1->0), assigns *param_1 = *param_2, atomically increments new refcount. |
| `p_Reward_PopFarthestWithinRadius2D` | `0x14033e130` | `P7b:L430` | Called exclusively by Reward_InitAllRewards; removes all entries within radius param_2 in XZ plane from vector *param_3 and returns the farthest removed entry. |
| `p_SharedPtr_LockWeakDtGameSessionService` | `0x14032aaa0` | `P7d:L1114` | Called by DtGameSessionsApiImpl::vf3 and 0x14032ab10; increments control block refcount. |
| `p_SignalNode_Destroy` | `0x14051f2c0` | `P7a:L280` | Called by 0x14051bfe0; invokes optional closure destructor node+8(0, node, 0) and frees node via Crt_Free. |
| `p_StdFunction_Destroy` | `0x14014d610` | `P7b:L472` | Called by EH dtor 0x140d654f0; if param_1[7]!=0 invokes _Delete_this at vftable[4] (+0x20) and zeroes param_1[7]. |
| `p_String_FormatLocalizedTemplate` | `0x140521020` | `P7d:L2302` | Parses/substitutes formatted text template tokens (split, strtol base-10, param lookup), called by FUN_1402e8cb0 |
| `p_StringList_ClearAndFree` | `0x14043a350` | `P7d:L2086` | Called by 0x14042ff30 and 0x14095fac0; frees singly-linked list of string nodes. |
| `p_StringVector_Contains` | `0x1403712b0` | `P7d:L1426` | Called by Account_GetDisplayName and 0x14092a410; scans std::vector<std::string> with memcmp. |
| `p_SwissTable16_PrepareInsert` | `0x1402b2d90` | `P7d:L646` | Called by 0x1402aeaf0 and P2PSessionSceneContext::vf39; prepare_insert for 0x10-byte slots. |
| `p_SwissTable16_Rehash` | `0x1402b3530` | `P7d:L664` | Called by 0x1402b2d90; rehashes 0x10-byte SwissTable slots. |
| `p_SwissTable64_IteratorNext` | `0x1402ae720` | `P7d:L544` | Called by GameSessionGs::vf4 and P2PSessionSceneContext::vf33; advances 0x40-byte SwissTable iterator. |
| `p_SwissTable64_PrepareInsert` | `0x1402b2f00` | `P7d:L652` | Called by 0x1402b29f0; prepare_insert for 0x40-byte peer slots. |
| `p_SwissTable64_Rehash` | `0x1402b3a90` | `P7d:L670` | Called by 0x1402b2f00; rehashes 0x40-byte peer SwissTable slots. |
| `p_SwissTable_ClearResetCtrl` | `0x140439bf0` | `P7d:L2080` | Called by MagicalObjectsCompendiumPage and TrailParticleRenderer; resets control bytes to 0x80. |
| `p_SwissTable_FindByFnv1aKey` | `0x140215300` | `P7d:L118` | Called by 0x1401e2e60; 64-bit FNV-1a hash lookup in SwissTable. |
| `p_SwissTable_FindOrInsertDamageKey` | `0x140716270` | `P7c:L442` | Called exclusively by oCEntityCpntBasicDamage::vf34; Abseil SwissTable SIMD probe/insert for 10-byte key (u64, u16) in 0x18-byte slots, calling 0x140716810 on insert. |
| `p_SwissTable_PrepareInsertDamageKey` | `0x140716810` | `P7c:L448` | Called exclusively by 0x140716270; finds first empty/deleted SwissTable slot, triggers rehash (0x140716f90) or tombstone drop (0x140716c60), and decrements growth_left. |
| `p_SwissTable_ResizeDamageKeyTable` | `0x140716f90` | `P7c:L454` | Called exclusively by 0x140716810; allocates new SwissTable control+slot buffer (0x18-byte slots), rehashes active entries, and frees old buffer. |
| `p_SwitchStyleFlag_GetEnabled` | `0x1406101e0` | `P7b:L442` | Called exclusively by str_GetSwitchEnableStyleJoyRight_SetSwitchEnableStyleJoyRigh; returns *(byte*)(param_1+0x10). |
| `p_SwitchStyleFlag_SetEnabled` | `0x1406101d0` | `P7b:L436` | Paired setter beside 0x1406101e0 (@rdata 0x140f61230); sets *(byte*)(param_1+0x10)=1. |
| `p_TaggedStringView_GetDataPtr` | `0x140209d80` | `P7d:L64` | Called by Account_GetDisplayName; returns inline ptr if flag 0x1000 at +0xe else low 48-bit ptr. |
| `p_TunnelRNS2EventHandler_Alloc` | `0x14032fa40` | `P7d:L1138` | Called by str_Tunnel_client_created; allocates 0x10-byte oe::dt::TunnelRNS2EventHandler. |
| `p_Unicode_FoldCodepointToAscii` | `0x14051a7a0` | `P7c:L382` | Called by 7 font/text helpers (0x140653700..0x140688430); folds Latin-1/Latin-Ext, Cyrillic (via 0x14051a4b0), and typographic space/dash/quote codepoints to fallback ASCII. |
| `p_UpgradePreview_FormatStatDiffText` | `0x1402e8cb0` | `P7d:L886` | Called by str_IsUpgradePreview; formats "{0} #>>@ {1}" stat upgrade transition string. |
| `p_Vec2_NormalizeInPlace` | `0x140453de0` | `P7d:L2200` | Called by 0x1405be450; normalizes vec2 in place using sqrt(x^2+y^2). |
| `p_Vec3_DirectionNormalized` | `0x140453f70` | `P7d:L2206` | Called by 0x140806ce0; computes normalized direction (param_3 - param_1) into param_2. |
| `p_Vec3_IsCollinearWithYAxis` | `0x1404b4990` | `P7d:L2272` | Called by 0x1404e9720/5fc500; returns true if \|len(v) - \|v.y\|\| < epsilon. |
| `p_Vec3_NormalizeAndScaleClamped` | `0x1404b2b70` | `P7d:L2266` | Called by 0x14081c140; normalizes vec3 param_2 and scales into param_1 with clamped bounds. |
| `p_Vector24_InsertRange` | `0x1401997c0` | `P7a:L394` | Called by 0x140669590 and 0x1406697f0 (CustomFlagList); inserts param_3 0x18-byte entries at index param_2, growing via 0x14014df70. |
| `p_Vector_ClearAndFree` | `0x14023df80` | `P7b:L424` | Called by Reward_InitAllRewards; clears vector count, frees *param_1 via Crt_Free, zeroes ptr and capacity +0xc. |
| `p_VectorU32_InsertRange` | `0x14014dda0` | `P7a:L382` | Called by CustomizeChallengePage_OnToggleModifier, HeroStats_OnDamageDealt, RemoteDamageTarget_OnModifierAdded; inserts param_3 uint32_t elements at index param_2, growing geometrically via 0x14014de30. |
| `p_VectorU32_Realloc` | `0x14014de30` | `P7a:L388` | Called by 0x14014dda0; reallocates/frees 4-byte element buffer (param_3*4) and updates capacity at +0xc. |
| `p_VectorU64_AssignFromSpan` | `0x14020a870` | `P7a:L376` | Called by Chapter_StartHeroSetup, GameModifierLock_OnStateChange; assigns qword span {count=*param_2, data=*(param_2+8)} into oCVector<uint64_t>. |
| `p_VectorU64_AssignRange` | `0x1401bc190` | `P7a:L370` | Called by CustomizeChallengePage_OnToggleModifier, GameModifierUi_PadSelectedSlots, RunRoster_ApplyModifiers; assigns param_3 qwords from param_2 into oCVector<uint64_t> growing via Vector_InsertRange or shrinking via _realloc_base. |
| `p_WinMsgQueue_EnqueuePoolNode` | `0x14067dad0` | `P7d:L2476` | Pops node from free-list +0xe0/+0xe8 (or allocates) and appends to active list +0xc8/+0xd0 (WndProc FUN_14057b2b0) |

## Audit Reference: Excluded `p_*` Entries Already Promoted or Live (40)

| Symbol | Address | Source | Disposition |
| --- | --- | --- | --- |
| `p_MetaClass_AllocAndRegister` | `0x1401a1d40` | `P7a:L310` | Promoted in PR #401 |
| `p_XpComponent_GetLevel` | `0x1402dd800` | `P7a:L88` | Promoted in PR #401 |
| `p_XpComponent_GetXp` | `0x1402dd830` | `P7a:L94` | Promoted in PR #401 |
| `p_XpComponent_GetXpForCurrentLevel` | `0x1402dd8d0` | `P7a:L100` | Promoted in PR #401 |
| `p_XpComponent_AddLevels` | `0x1402ddd70` | `P7a:L106` | Promoted in PR #401 |
| `p_HeroController_CountHeldSkills` | `0x1403a0420` | `P7a:L4` | Promoted in PR #401 |
| `p_HeroController_RefreshSkillSlotStates` | `0x1403b24a0` | `P7a:L10` | Promoted in PR #401 |
| `p_HeroController_RecountSkillTiers` | `0x1403b2590` | `P7a:L16` | Promoted in PR #401 |
| `p_HeroController_RecountSkillCategories` | `0x1403b2860` | `P7a:L22` | Promoted in PR #401 |
| `p_MetaClassRegistry_EnqueueInit` | `0x14050b970` | `P7a:L316` | Promoted in PR #401 |
| `p_EntityComponentSettings_ResolveDisplayName` | `0x140710ef0` | `P7a:L226` | Promoted in PR #403 |
| `p_Entity_GetOwnerPeerId` | `0x140725fd0` | `P7a:L238` | Promoted in PR #403 |
| `p_EntityValueStore_RemoveModifierById` | `0x1407490c0` | `P7a:L190` | Promoted in PR #401 |
| `p_EntityValueStore_EraseModifierFromTable` | `0x14074c650` | `P7a:L196` | Promoted in PR #401 |
| `p_AbilityController_OnActivate` | `0x1402c6af0` | `P7b:L22` | Promoted in PR #403 |
| `p_AbilityController_OnDeactivate` | `0x1402c72f0` | `P7b:L28` | Promoted in PR #403 |
| `p_AbilityController_ConsumeChargeAndStartCooldown` | `0x1402c7f70` | `P7b:L46` | Promoted in PR #403 |
| `p_SkillController_ComputeUpgradeCost` | `0x1402e9800` | `P7c:L94` | Promoted in PR #403 |
| `p_SelectionMenuUiController_OpenChoiceList` | `0x14034b650` | `P7c:L130` | Promoted in PR #403 |
| `p_HeroController_ApplyAbilityDamageModifiers` | `0x1403a2090` | `P7c:L172` | Promoted in PR #403 |
| `p_HeroController_CheckRerollThreshold` | `0x1403a42c0` | `P7c:L184` | Promoted in PR #403 |
| `p_HeroController_RollSkillChoices` | `0x1403b2b80` | `P7c:L202` | Promoted in PR #403 |
| `p_CharacterController_PopulateDamageFromStats` | `0x1403be4a0` | `P7c:L220` | Promoted in PR #403 |
| `p_EntityCpntDamage_GetSlotDamageMultiplierBonus` | `0x1403ceaa0` | `P7c:L298` | Promoted in PR #403 |
| `p_EntityCpntDamage_GetSlotCritChanceBonus` | `0x1403ceea0` | `P7c:L304` | Promoted in PR #403 |
| `p_EntityCpntHittable_ProcessIncomingHit` | `0x140823500` | `P7c:L574` | Promoted in PR #403 |
| `p_AnalyticsBag_SetFloat` | `0x140204990` | `P7d:L58` | Promoted in PR #403 |
| `p_HeroList_FindByPeerGuidOrController` | `0x140253f10` | `P7d:L160` | Already live as `MagicalObjectPool_SourceLookup` |
| `p_P2PSession_UpsertPeerRecord` | `0x1402a8310` | `P7d:L502` | Promoted in PR #403 |
| `p_MagicalObject_ComputeScaledPrice` | `0x1402ceed0` | `P7d:L718` | Promoted in PR #403 |
| `p_MagicalObjectsDrop_ClearAndReroll` | `0x1402d3900` | `P7d:L736` | Promoted in PR #403 |
| `p_MagicalObjectsDrop_RollRarityTier` | `0x1402d4850` | `P7d:L754` | Promoted in PR #403 |
| `p_PauseInfoCpnt_UpdatePeerPauseDisplay` | `0x1402d7510` | `P7d:L766` | Promoted in PR #403 |
| `p_P2PSession_PeerMap_FindById` | `0x1402ebb70` | `P7d:L898` | Promoted in PR #403 |
| `p_SandmanMenuUi_OnBuyMagicalObject` | `0x14036bac0` | `P7d:L1390` | Promoted in PR #403 |
| `p_SandmanMenuUi_OnBuySkillUpgrade` | `0x14036c350` | `P7d:L1402` | Promoted in PR #403 |
| `p_HeroController_ApplyArmorDamageReduction` | `0x1403a25f0` | `P7d:L1576` | Promoted in PR #403 |
| `p_HeroController_OnSkillRerollRequested` | `0x1403b34f0` | `P7d:L1720` | Promoted in PR #403 |
| `p_Entity_Teleport` | `0x1406e27f0` | `P7d:L2572` | Promoted in PR #403 |
| `p_EntityCpntNetwork_ResolveEntityByNetId` | `0x140726090` | `P7d:L2848` | Promoted in PR #403 |

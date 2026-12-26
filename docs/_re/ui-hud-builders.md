# Native UI & HUD Builders (`e04db5c457dd`)

Static RE survey of Ravenswatch's 2D UI runtime, desktop layers, widget `New` builders, `*Desc::vf16` factories, layouters, and remaining `R.ui` / `R.ui.menus` gaps on corpus `Ravenswatch-e04db5c457dd.exe`.

> All addresses below are preferred-base VAs for `e04d`. Newly identified routines are documented as `status: "unverified"` in `data/symbols.json` until proven in a live launch.

## 1. Desktop & Layer Hierarchy (`oCGameUiDesktop`)

- `oe::GameUiSceneContext` owns `oCGameUiDesktop` (`class id = 0xf9e1ac0`, `size = 0x380`, inherits `oCUIWindow`) inline at `+0x28`.
- `oe::GameUiSceneContext::vf6` (`0x14047f710`) attaches `desktop` to the root UI manager (`**(DAT_141476c58 + 0x90)`), sets anchor flags `+0x200 = 0x0f`, and sizes it to the root client rect.
- `oCGameUiDesktop::meta_cb0_impl` (`0x14047de70`) creates `"GameDesktop_MainLayer"` at `desktop + 0x310` (`sceneCtx + 0x338`), sets `desktop + 0x1c0 = &0x1412f7588` layouter, and marks the main layer visible (`+0x234 |= 0x10`).
- `desktop + 0x330 / +0x338`: registered layer records (`0x50` bytes each, keyed by 16-byte `oCGUID`); `desktop + 0x340 / +0x348`: instantiated layer `oCUIWindow*` vector sorted by `oCGameUiDesktop::vf30` (`0x14047f090`); `desktop + 0x350`: lazy `"Fallback Layer"` (`oCUIDeferredRenderWindow`, z `0`); `desktop + 0x360`: modal/focus `oCUIWindow*` (`vf31 = 0x14047f6a0`, `vf32 = 0x14047f6c0`).
- `GameUiDesktop_GetLayer` (`0x14047e030`): resolves a `oCGUID` layer on `desktop`, reading `GameUiLayersSettings` from `AppSettings_SectionList` and calling `FUN_14047f1e0` on miss, or creating `"Fallback Layer"` via `UiDeferredRenderWindow_New` (`0x140486650`).
- `oCGameUiDesktopRenderLayer::vf6` (`0x140460340`, `size = 0x88`): constructs stack `oCUiDrawer` (`0x1c0f8` B), runs `window->vf28(window, drawer)` (`+0xe0`, `UiWindow_Render` `0x1405506f0`), flushes (`FUN_1405c8810`), and ends layer.

## 2. `oCUIWindow` (`0x310` B) & `oC2dElementDesc` Instantiation

- `oCUIWindow::Register` (`0x140187920`, class id `0x168b`, `vtable = 0x140f54808`, 33 slots); script meta registration at `0x14054ec90` (`Sc_AddPicture` `0x140550030`, `Sc_AddLabel` `0x140550170`, `Sc_SetFont` `0x140550240`, `Sc_SetTitle` `0x1405503a0`, `Sc_SetPosition` `0x1405503f0`, `Sc_GetHeight` `0x140550420`, `Sc_Delete` `0x140550430`, `Sc_GetWidth` `0x140550460`, `Sc_SetTextColor` `0x140550470`).
- `oCUIWindow` key fields:
  - `+0x08 / +0x10`: next (`-1` end) / prev (`0` start) sibling
  - `+0x18 / +0x1c`: scroll/client offset `x, y`
  - `+0x1c0`: `oIUILayouter*` (`&0x1412f74f0` `oCUILayouterNull` default)
  - `+0x1d8..+0x1e4`: `float[4]` RGBA (`vf27` `+0xd8` sets it)
  - `+0x1e8..+0x1f4`: text `oCString` (`vf12` `+0x60` sets it)
  - `+0x1f8`: ref-counted font pointer (`UiWindow_SetFont` `0x140550680`)
  - `+0x200`: anchors (`0x0f` = fill); `+0x204..+0x220`: margins `[L,T,R,B]` & padding `[L,T,R,B]`; `+0x224..+0x230`: `min/max w/h`
  - `+0x234`: flags (`0x01` autoW, `0x02` autoH, `0x04` clipChildren, `0x08` hovered, `0x10` visible, `0x20` enabled, `0x40` hitTest)
  - `+0x240` / `+0x244` / `+0x2dc`: local alpha / z-order / effective alpha
  - `+0x278` / `+0x280`: CRC hash ID / name `oCString`
  - `+0x290` / `+0x298` / `+0x2a0..+0x2b0`: root, parent, child count / first / last
  - `+0x2b8..+0x2d4`: base `[x,y,w,h]` and current `[x,y,w,h]`
- `oCUILayoutWindow` (`class id = 0x1668`, `size = 0x310`, `vtable = 0x140f54958`): zeroes `+0x214/+0x21c` padding and passes through hit-testing (`vf15 = 0x140553740`) unless bit `0x40` is set.
- `UiElementDesc_Instantiate` (`0x140571990`): recursively walks an `oC2dElementDesc*` tree (`desc+0x08/+0x10` children), calls `desc->vf16(desc)` (`+0x80`) per node, sets ID/name/visibility/clip/z, and attaches children via `desc->vf17(desc, parent, child)` (`+0x88`). Used by `oCEntityCpntGameUi::vf30` (`0x1407d7340`).

## 3. Standalone Widget Builders & `*Desc::vf16` Field Maps

- Standalone `New` helpers (alloc + ctor + `vf1` init):
  - `UiLayoutWindow_New` (`0x1404865f0`, `0x310` B, `oCUILayoutWindow`)
  - `UiDeferredRenderWindow_New` (`0x140486650`, `0x320` B, `oCUIDeferredRenderWindow`)
  - `UiPicture_New` (`0x14043d570`, `0x360` B, `oCUIPicture`)
  - `UiWindow_AddPictureByTexRef` (`0x140553060`, helper wrapping `UiPicture_New` + `UiWindow_AddChild` + tex ref + size)
  - `UiAnimPicture_New` (`0x14057def0`, `0x378` B, `oCUIAnimPicture`)
  - `UiSplitPicture_New` (`0x14057df40`, `0x350` B, `oCUISplitPicture`)
  - `UiGauge_New` (`0x14057df90`, `0x368` B, `oCUIGauge`)
  - `UiCircularGauge_New` (`0x14057dfe0`, `0x350` B, `oCUICircularGauge`)
  - `UiEdit_New` (`0x14056e2a0`, `0x380` B, `oCUIEdit`)
  - `UiPictureButton_New` (`0x14056e2f0`, `0x3b0` B, `oCUIPictureButton`)
  - `UiScrollBar_New` (`0x14056e990`, `0x418` B, `oCUIScrollBar`)
  - `UiNavigable_New` (`0x140401f10`, `0x470` B, `oCUINavigable`)
  - `UiNavigableZone_New` (`0x1404024a0`, `0x360` B, `oCUINavigableZone`)
  - `UiGameButton_New` (`0x1406b28d0`, `0x680` B, `oCUIGameButton`)
- Selected subclass fields verified from `*Desc::vf16` and `vf30` renderers:
  - `oCUIPicture` (`vf30` -> `UiPicture_Draw` `0x140558270`): `+0x310..+0x31c` RGBA floats, `+0x320` (`800`) ref-counted texture (`tex+0x38 == 1 && tex+0x3c == 1`), `+0x328..+0x340` crop rect, `+0x350` material ref.
  - `oCUISplitPicture` (`vf30 = 0x140557e70`, `Desc::vf16 = 0x140577b10`): `+0x310/+0x314` `borderX, borderY`, `+0x318/+0x31c` `texW - borderX, texH - borderY`, `+0x328/+0x32c` tile/stretch params, `+0x330` tex ref, `+0x338..+0x344` RGBA floats, `+0x348` style/material ref.
  - `oCUIGauge` (`Desc::vf16 = 0x140578e90`): `+0x310` fill value (`0..1`), `+0x314` delayed value, `+0x318/+0x320/+0x328` 3 tex refs (fill/delayed/bg), `+0x330..+0x35c` 3 RGBA float4s, `+0x360` mode, `+0x364` clip-fill flag (`1` -> scissor draw). `GaugeUiCpnt_SetValue` (`0x1407d8660`) drives both `oCUIGauge` (`cpnt+0x178`) and `oCUICircularGauge` (`cpnt+0x180`).
  - `oCUICircularGauge` (`vf30 = 0x14056aa90`, `Desc::vf16 = 0x140579fc0`): `+0x310` direction flip byte, `+0x314` value, `+0x318..+0x33c` gradient (`0x14056a9c0`), `+0x340/+0x348` textures.
  - `oCUILayouter*` (`vf1` Measure, `vf2` Arrange): `Null` (`0x1412f74f0`), `BoundChildren` (`0x140f53080`), `VertMini` (`0x140f53008`), `VertMiniInv` (`0x140f52fd0`), `HorzMini` (`0x140f528e0`), `HorzEqual` (`0x140f530a0`), `HorzFlow` (`0x140f531d0`), `VertFlow` (`0x140f52f08`).

## 4. Phase 5 Sequence / Selector & Menu Gaps

- `UiEvent_FireBool` (`0x1402af350`) / `UiEvent_FireVoid` (`0x1402af270`): iterate listener vectors at `eventVec[0]` (`count = eventVec[1]`, active sentinel `eventVec[2]`), invoke `(arg, entry)` / `(entry)` at `entry+0x10`, and swap-remove entries whose callback set `eventVec[2] = -1`.
- `UiSelector_SetCurrent` (`0x1406a6800`), `UiSelector_Prev` (`0x1406a6700`), `UiSelector_Next` (`0x1406a6780`): manage active navigable `+0x310`, call `FUN_1406a46b0` to toggle state, and notify selection listeners at `+0x328`.
- `TutoCompendiumPageEntityCpnt::vf36` (`0x14042d0f0`): ticks auto-advance timer `+0x1a8` by `scene+0x20` and calls either `UiEvent_FireVoid(&this->field_0x180)` at the final dot or `UiSelector_Next(this + 0x218)`.
- `OptionsMenu_AddCategory` (`0x1403f2430`) -> `OptionsMenu_SpawnMultiChoice` (`0x1403fcd80`) -> `OptionsMenu_AppendRow` (`0x1403f52a0`) -> `OptionsMenu_RestackZone` (`0x1403f6a60`): live Settings tabs/rows backed by `StringVector_AssignFromArray` (`0x1401ba380`) + `OptionsMenuElement_SetTitle` (`0x14044e3e0`).

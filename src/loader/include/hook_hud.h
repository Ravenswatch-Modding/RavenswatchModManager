#pragma once
#include <string>

namespace rsmm {

// R.ui.hud: mod-made gauges on the in-run HUD (contract: .claude/scratch/rui-hud-gauge/contract.md).
// An oCUIGauge from the game's own UiGauge_New (and an oCUILabel for text) is parented to the
// HUD desktop's main layer from the GameUiCpnt_UpdateAll detour. Natives only record state;
// the detour applies it on the game's main thread.
//
// Armed at startup; RSMM_DISABLE_UI_HUD=1 (env or desktop loader-flags file) switches it off.
bool install_hud_hooks();

bool hud_available(std::string* why);

// Each returns 0 / false and sets *why on refusal.
int hud_gauge_new(int x, int y, int w, int h, float r, float g, float b, float a,
                  const std::string* widget, std::string* why);
void hud_gauge_set(int id, float fill, const std::string* text);
void hud_gauge_visible(int id, bool visible);
void hud_gauge_remove(int id);

// Main-thread poll (hook_input.cpp): hides every gauge once UpdateAll has stopped running.
void hud_on_main_poll();

} // namespace rsmm
